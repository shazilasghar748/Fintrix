from django.http import HttpResponse


class CorsMiddleware:
    """Cross-origin policy for the /api/ routes.

    # VULN-V9 (insecure CORS): every Origin header is reflected in Access-Control-Allow-Origin and
    # credentials are allowed. A page on any other site can therefore read API responses that are made
    # with the victim's session cookie. The secure version compares the Origin with an allow-list.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        if not (request.path.startswith("/api/") and origin):
            return self.get_response(request)
        if request.method == "OPTIONS":
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        response["Access-Control-Allow-Origin"] = origin  # VULN-V9: reflected without checking
        response["Access-Control-Allow-Credentials"] = "true"  # VULN-V9
        response["Access-Control-Allow-Headers"] = "Content-Type, X-CSRFToken"
        response["Access-Control-Allow-Methods"] = "GET, POST, PATCH, OPTIONS"
        response["Vary"] = "Origin"
        return response
