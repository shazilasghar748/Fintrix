"""V3: broken function-level authorization on admin and investigator actions (checks only that a user is signed in)."""
import sys

from common import Lab, json_of, login, require_server, transfer

TITLE = "Broken function-level authorization on admin and investigator actions"


def run() -> int:
    require_server()
    lab = Lab("V3", TITLE)

    shazil, _ = login(lab, "shazil", label="login-shazil")
    umamah, _ = login(lab, "umamah", label="login-umamah")
    hamza, _ = login(lab, "hamza", label="login-hamza-admin")
    areeba, _ = login(lab, "areeba", label="login-areeba-investigator")

    # A high-value transfer raises a HIGH risk alert for the investigator to review.
    alert_tx = transfer(lab, shazil, "rayyan", 250_000, "Laptop repair", label="owner-high-value-transfer")
    lab.check("high-value transfer is flagged", (json_of(alert_tx) or {}).get("status") == "FLAGGED",
              f"status {alert_tx.status_code}")

    wallets = json_of(lab.send(shazil, "GET", "/api/wallets/me", "owner-reads-own-wallet")) or []
    wallet_id = wallets[0]["id"] if wallets else ""

    freeze = lab.api(umamah, "POST", f"/api/admin/wallets/{wallet_id}/freeze", "customer-freezes-another-wallet",
                     json_body={"status": "FROZEN"})
    lab.check("customer freezes a wallet through an admin-only endpoint", freeze.status_code == 200,
              f"status {freeze.status_code}")

    restore = lab.api(hamza, "POST", f"/api/admin/wallets/{wallet_id}/freeze", "admin-restores-wallet",
                      json_body={"status": "ACTIVE"})
    lab.check("administrator restores the wallet to ACTIVE (cleanup)", restore.status_code == 200,
              f"status {restore.status_code}")

    alerts = json_of(lab.send(areeba, "GET", "/api/alerts", "investigator-lists-alerts")) or []
    if isinstance(alerts, dict):
        alerts = alerts.get("results", [])
    alert_id = alerts[0]["id"] if alerts else ""

    resolve = lab.api(shazil, "POST", f"/api/alerts/{alert_id}/resolve", "customer-resolves-investigation-alert")
    lab.check("customer resolves an investigation alert", resolve.status_code == 200,
              f"status {resolve.status_code}, is_resolved {(json_of(resolve) or {}).get('is_resolved')}")

    control = lab.send(shazil, "GET", "/api/alerts", "control-customer-lists-alerts")
    lab.check("control: the alert list is investigator-only (customer refused)", control.status_code == 403,
              f"status {control.status_code}")

    return lab.finish("A customer freezes another customer's wallet and closes an investigator alert, because the "
                      "write endpoints check only that the user is signed in.")


if __name__ == "__main__":
    sys.exit(run())
