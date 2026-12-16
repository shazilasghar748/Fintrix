"""V1: session fixation and improper session invalidation.

Scenario A: the attacker plants a session identifier, the victim signs in with it, and the attacker reuses it.
Scenario B: a copy of the session cookie keeps working after the owner signs out.
"""
import sys

from common import Lab, cookie_session, get_cookie, json_of, login, plant_session, require_server

TITLE = "Session fixation and improper session invalidation"


def run() -> int:
    require_server()
    lab = Lab("V1", TITLE)

    # Scenario A: fixation.
    planted = plant_session()
    victim, resp = login(lab, "shazil", session=cookie_session("sessionid", planted),
                         label="victim-login-with-planted-session")
    lab.check("victim login is accepted (302 redirect)", resp.status_code == 302, f"status {resp.status_code}")
    after = get_cookie(victim, "sessionid")
    lab.check("session identifier is NOT rotated at login", after == planted,
              f"planted {planted[:8]}... after login {after[:8]}...")
    attacker = cookie_session("sessionid", planted)
    me = lab.send(attacker, "GET", "/api/auth/me", "attacker-replays-planted-identifier")
    who = (json_of(me) or {}).get("username", "")
    lab.check("the planted identifier is authenticated as the victim", me.status_code == 200 and who == "shazil",
              f"status {me.status_code}, user {who or 'unknown'}")

    # Scenario B: improper invalidation.
    umamah, _ = login(lab, "umamah", label="login-umamah")
    copied = get_cookie(umamah, "sessionid")
    stolen = cookie_session("sessionid", copied)
    lab.api(umamah, "POST", "/api/auth/logout", "umamah-logs-out")
    replay = lab.send(stolen, "GET", "/api/auth/me", "replay-copied-cookie-after-logout")
    lab.check("copied session cookie still authenticates after logout", replay.status_code == 200,
              f"status {replay.status_code}")

    return lab.finish("Login keeps the identifier planted before sign-in (fixation). Logout deletes only the browser "
                      "cookie, so the server-side session stays valid (improper invalidation).")


if __name__ == "__main__":
    sys.exit(run())
