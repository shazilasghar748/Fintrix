from .models import AuditEvent


def _client_ip(request):
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    return (forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")) or None


def record(actor, action, target="", detail="", request=None):
    """Append one audit event. Events are never edited or deleted by the application."""
    username = getattr(actor, "username", "") or "anonymous"
    return AuditEvent.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        actor_username=username,
        action=action,
        target=str(target)[:120],
        detail=str(detail)[:500],
        ip_address=_client_ip(request),
    )
