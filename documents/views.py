from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomer, IsInvestigatorOrAdmin
from audit.services import record
from .models import Document


class DocumentSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = ["id", "owner_username", "doc_type", "original_name", "status", "file_url", "created_at"]
        read_only_fields = fields

    def get_file_url(self, obj):
        return obj.file.url if obj.file else None


class DocumentUploadAPIView(APIView):
    """POST /api/documents (multipart): a customer uploads a verification document."""
    permission_classes = [IsAuthenticated, IsCustomer]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            return Response({"detail": "A file is required."}, status=400)
        doc_type = request.data.get("doc_type", Document.DocType.NATIONAL_ID)
        # VULN-V10 (insecure upload): the file type and size are not checked, and the original file name is
        # used in the stored path. The secure version allow-lists PDF and PNG/JPEG, caps the size, and stores
        # a random name outside the web root.
        document = Document.objects.create(owner=request.user, doc_type=doc_type, original_name=upload.name)
        document.file.save(f"doc-{document.id}-{upload.name}", upload, save=True)
        record(request.user, "document.upload", document.original_name, doc_type, request)
        return Response(DocumentSerializer(document).data, status=status.HTTP_201_CREATED)


class DocumentDetailAPIView(APIView):
    """GET /api/documents/{id}: metadata and file link."""
    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        document = get_object_or_404(Document.objects.select_related("owner"), id=id)
        # VULN-V10: no ownership check. The secure version returns 404 unless the requester owns the document
        # or is an investigator or administrator.
        return Response(DocumentSerializer(document).data)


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
