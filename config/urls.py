from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", include("core.urls")),
    path("api/auth/", include("accounts.api_urls")),
    path("api/", include("accounts.profile_urls")),
    path("api/", include("accounts.admin_urls")),
    path("api/", include("wallets.urls")),
    path("api/", include("transactions.urls")),
    path("api/", include("investigations.urls")),
    path("api/", include("disputes.urls")),
    path("api/", include("documents.urls")),
    path("api/", include("audit.urls")),
    path("api/", include("beneficiaries.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    # Hardened (V10): no public /media/ route. Documents are served only by /api/documents/{id}/file.
]
