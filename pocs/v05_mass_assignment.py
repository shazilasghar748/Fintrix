"""V5: mass assignment on the profile endpoint, and an over-exposed transaction payload."""
import sys

from common import Lab, json_of, login, register_customer

FID = "V5"
TITLE = "Mass assignment on profile update and excessive data exposure"


def run() -> int:
    lab = Lab(FID, TITLE)

    # Scenario A: a customer sets their own role to ADMIN through the profile form.
    name = register_customer(lab, "pocr")
    s, _ = login(lab, name, label="new-customer-login")
    r = lab.api(s, "PATCH", "/api/profile", "patch-profile-role-ADMIN", json_body={"role": "ADMIN"})
    me = json_of(lab.send(s, "GET", "/api/auth/me", "me-after-role-patch")) or {}
    lab.check("customer escalates their own role to ADMIN", r.status_code == 200 and me.get("role") == "ADMIN",
              f"role now {me.get('role')}")

    # Scenario B: a customer sets the superuser flag and reaches an administrator-only endpoint.
    name2 = register_customer(lab, "pocs")
    s2, _ = login(lab, name2, label="second-customer-login")
    lab.api(s2, "PATCH", "/api/profile", "patch-profile-is_superuser", json_body={"is_superuser": True})
    admin_api = lab.send(s2, "GET", "/api/admin/users", "superuser-flag-reaches-admin-api")
    lab.check("customer sets is_superuser and reaches the administrator user list",
              admin_api.status_code == 200, f"status {admin_api.status_code}")

    # Scenario C: excessive exposure. The internal risk score is returned to the customer.
    shazil, _ = login(lab, "shazil", label="shazil-login")
    rows = json_of(lab.send(shazil, "GET", "/api/transactions", "shazil-lists-transactions")) or []
    lab.check("transaction payload includes the internal risk_score field",
              bool(rows) and all("risk_score" in row for row in rows), f"{len(rows)} rows returned")

    return lab.finish("The profile serializer writes every submitted field (role and is_superuser included), and the "
                      "transaction serializer exposes the internal risk score to the customer.")


if __name__ == "__main__":
    sys.exit(run())
