from rest_framework.authentication import SessionAuthentication


class CsrfExemptSessionAuthentication(SessionAuthentication):
    # VULN-V8 (CSRF): DRF's SessionAuthentication enforces CSRF for session-authenticated writes. This
    # subclass skips that check, so a cross-site form post with the victim's cookie is accepted.
    # It is used by the profile endpoint (PATCH /api/profile). The transfer endpoint keeps the normal check
    # and relies on the transfer PIN instead.
    def enforce_csrf(self, request):
        return None
