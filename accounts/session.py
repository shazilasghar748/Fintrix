"""Sign-in and sign-out helpers shared by the HTML pages and the API.

The secure Django equivalents are django.contrib.auth.login() and logout(). They are kept here in
comments so the planted differences are easy to compare.
"""
from django.conf import settings
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY
from django.contrib.auth.signals import user_logged_in


def sign_in(request, user):
    """Start an authenticated session for ``user``.

    # VULN-V1 (session fixation): django.contrib.auth.login() calls request.session.cycle_key() so the
    # session identifier changes at login. This helper writes the auth keys into the EXISTING session,
    # so a session identifier fixed before login (by a planted cookie) is authenticated after login.
    """
    # Hardened (V1): a new session key is issued at login, so a pre-login cookie cannot be reused.
    request.session.cycle_key()
    request.session[SESSION_KEY] = user._meta.pk.value_to_string(user)
    request.session[BACKEND_SESSION_KEY] = "django.contrib.auth.backends.ModelBackend"
    request.session[HASH_SESSION_KEY] = user.get_session_auth_hash()
    request.user = user
    user_logged_in.send(sender=user.__class__, request=request, user=user)


def sign_out(request, response):
    """End the browser session and return the response.

    # VULN-V1 (improper invalidation): django.contrib.auth.logout() flushes the session row on the server.
    # This helper only removes the cookie from the browser. The old session key stays valid on the server,
    # so a copy of the cookie still authenticates after logout.
    """
    # Hardened (V1): flush the server-side session row, so a copied cookie stops working at logout.
    from django.contrib.auth import logout
    logout(request)
    response.delete_cookie(settings.SESSION_COOKIE_NAME)
    return response
