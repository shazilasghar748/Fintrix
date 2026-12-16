import os
import uuid

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsCustomer, IsInvestigatorOrAdmin
from audit.services import record
from .models import Document

# Hardened (V10): allow-list, size cap and signature check on every upload.
ALLOWED_EXTENSIONS = {".pdf": b"%PDF", ".png": b"\x89PNG", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff"}
ALLOWED_CONTENT_TYPES = {"application/pdf", "image/png", "image/jpeg"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def _can_read(user, document):
    """Owners, investigators and administrators may read a document. Everyone else gets a 404."""
    return document.owner_id == user.id or user.role in (User.Role.INVESTIGATOR, User.Role.ADMIN) or user.is_superuser


class DocumentSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = ["id", "owner_username", "doc_type", "original_name", "status", "file_url", "created_at"]
        read_only_fields = fields

    def get_file_url(self, obj):
        # Hardened (V10): files are never served from a public /media/ path. The link goes through an access check.
        return f"/api/documents/{obj.id}/file" if obj.file else None


class DocumentUploadAPIView(APIView):
    """POST /api/documents (multipart): a customer uploads a verification document."""
    permission_classes = [IsAuthenticated, IsCustomer]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            return Response({"detail": "A file is required."}, status=400)
        doc_type = request.data.get("doc_type", Document.DocType.NATIONAL_ID)
        if doc_type not in Document.DocType.values:
            return Response({"detail": "Unknown document type."}, status=400)
        if upload.size > MAX_UPLOAD_BYTES:
            return Response({"detail": "The file is larger than 5 MB."}, status=400)
        base_name = os.path.basename(upload.name or "document")  # Hardened (V10): no directory parts
        ext = os.path.splitext(base_name)[1].lower()
        if ext not in ALLOWED_EXTENSIONS or upload.content_type not in ALLOWED_CONTENT_TYPES:
            return Response({"detail": "Only PDF, PNG and JPEG files are accepted."}, status=400)
        head = upload.read(8)
        upload.seek(0)
        if not head.startswith(ALLOWED_EXTENSIONS[ext]):  # the bytes must match the claimed type
            return Response({"detail": "The file content does not match its type."}, status=400)
        document = Document.objects.create(owner=request.user, doc_type=doc_type, original_name=base_name[:255])
        # Random storage name: the user-supplied name is never used in the path.
        document.file.save(f"{uuid.uuid4().hex}{ext}", upload, save=True)
        record(request.user, "document.upload", document.original_name, doc_type, request)
        return Response(DocumentSerializer(document).data, status=status.HTTP_201_CREATED)


class DocumentDetailAPIView(APIView):
    """GET /api/documents/{id}: metadata and file link."""
    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        document = get_object_or_404(Document.objects.select_related("owner"), id=id)
        if not _can_read(request.user, document):  # Hardened (V10): owner, investigator or administrator only
            return Response({"detail": "Not found."}, status=404)
        return Response(DocumentSerializer(document).data)


class DocumentFileAPIView(APIView):
    """GET /api/documents/{id}/file: the file itself, with the same access check."""
    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        document = get_object_or_404(Document.objects.select_related("owner"), id=id)
        if not _can_read(request.user, document) or not document.file:
            return Response({"detail": "Not found."}, status=404)
        response = FileResponse(document.file.open("rb"), as_attachment=True, filename=document.original_name)
        response["X-Content-Type-Options"] = "nosniff"
        return response


class DocumentReviewAPIView(APIView):
    """POST /api/documents/{id}/review: investigator or administrator approves or rejects a document."""
    permission_classes = [IsAuthenticated, IsInvestigatorOrAdmin]

    def post(self, request, id):
        document = get_object_or_404(Document, id=id)
        new_status = request.data.get("status")
        if new_status not in (Document.Status.APPROVED, Document.Status.REJECTED):
            return Response({"detail": "status must be APPROVED or REJECTED."}, status=400)
        document.status = new_status
        document.reviewed_by = request.user
        document.save(update_fields=["status", "reviewed_by"])
        record(request.user, "document.review", document.original_name, new_status, request)
        return Response(DocumentSerializer(document).data)