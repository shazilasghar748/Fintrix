"""Sign-in attempt limits (hardened build).

Failed password attempts are counted per username and per client address, in the Django cache.
  - 5 failures for one username lock that username for 15 minutes (stops guessing one account);
  - 20 failures from one client address lock that address for 15 minutes (stops spraying many accounts).
A successful sign-in clears the username's count.

Trade-offs (see the Phase 3 report): the cache is per process, so a restart clears the counts; a locked username
can be used by an attacker to block the real user for 15 minutes; the address limit is higher so that a shared
network address does not lock everyone behind it out. The client address is REMOTE_ADDR only: X-Forwarded-For
is not trusted, because a client can set it.
"""
from django.core.cache import cache

USER_MAX_FAILURES = 5
IP_MAX_FAILURES = 20
WINDOW_SECONDS = 15 * 60
LOCKED_MESSAGE = "Too many failed sign-in attempts. Try again in 15 minutes."


def _user_key(username):
    return f"login-fail:user:{(username or '').strip().lower()}"


def _ip_key(ip):
    return f"login-fail:ip:{ip or 'unknown'}"


def is_locked(username, ip):
    return (cache.get(_user_key(username)) or 0) >= USER_MAX_FAILURES or \
           (cache.get(_ip_key(ip)) or 0) >= IP_MAX_FAILURES


def _bump(key):
    cache.add(key, 0, WINDOW_SECONDS)
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, WINDOW_SECONDS)


def record_failure(username, ip):
    _bump(_user_key(username))
    _bump(_ip_key(ip))


def clear_user(username):
    cache.delete(_user_key(username))
