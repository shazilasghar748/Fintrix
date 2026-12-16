"""V17: insufficient logging. An investigator's customer lookup leaves no audit entry."""
import sys

from common import Lab, json_of, login, require_server

TITLE = "Insufficient logging of investigator customer lookups"


def run() -> int:
    require_server()
    lab = Lab("V17", TITLE)

    investigator, _ = login(lab, "areeba", label="login-investigator-areeba")
    before = json_of(lab.send(investigator, "GET", "/api/audit", "investigator-reads-audit-before")) or []
    before_ids = {event["id"] for event in before}

    sign_ins = [e for e in before if e.get("action") == "auth.login" and e.get("actor_username") == "areeba"]
    lab.check("control: the investigator's sign-in is written to the audit log", len(sign_ins) > 0,
              f"{len(sign_ins)} sign-in event(s) for areeba")

    lookup = lab.send(investigator, "GET", "/investigator/customers/?q=shazil", "investigator-searches-customer-shazil")
    lab.check("the lookup returns the customer's personal details",
              lookup.status_code == 200 and "shazil@fintrix.local" in lookup.text, f"status {lookup.status_code}")

    after = json_of(lab.send(investigator, "GET", "/api/audit", "investigator-reads-audit-after")) or []
    new_events = [e for e in after if e["id"] not in before_ids]
    lab.check("the lookup leaves no audit entry", len(new_events) == 0, f"{len(new_events)} new audit event(s)")

    return lab.finish("The customer lookup shows personal details and balances, but the search is not written to the "
                      "audit log. An investigator's access to customer data leaves no trace.")


if __name__ == "__main__":
    sys.exit(run())
