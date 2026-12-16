from django.conf import settings
from django.contrib import admin
from django.urls import path, include, re_path
from django.views.static import serve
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
    # VULN-V10: uploaded documents are served from /media/ with no authentication and no ownership check.
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]
