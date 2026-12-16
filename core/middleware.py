from django.conf import settings
from django.http import HttpResponse


class CorsMiddleware:
    """Cross-origin policy for the /api/ routes.

    Hardened (V9): an Origin is reflected only when it is on the CORS_ALLOWED_ORIGINS list. Other origins get no
    Access-Control-Allow-* headers, so the browser refuses to expose their responses to the other site.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        if not (request.path.startswith("/api/") and origin):
            return self.get_response(request)
        allowed = origin in getattr(settings, "CORS_ALLOWED_ORIGINS", [])
        if request.method == "OPTIONS":
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Credentials"] = "true"
            response["Access-Control-Allow-Headers"] = "Content-Type, X-CSRFToken"
            response["Access-Control-Allow-Methods"] = "GET, POST, PATCH, OPTIONS"
        response["Vary"] = "Origin"
        return response