from django.urls import path
from .views import DocumentUploadAPIView, DocumentDetailAPIView, DocumentFileAPIView, DocumentReviewAPIView

urlpatterns = [
    path("documents", DocumentUploadAPIView.as_view(), name="documents-upload"),
    path("documents/<int:id>", DocumentDetailAPIView.as_view(), name="document-detail"),
    path("documents/<int:id>/file", DocumentFileAPIView.as_view(), name="document-file"),
    path("documents/<int:id>/review", DocumentReviewAPIView.as_view(), name="document-review"),
]
