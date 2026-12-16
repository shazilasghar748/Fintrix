"""V16: unvalidated risk configuration. An administrator's edit can switch off the fraud rules."""
import sys

from common import Lab, json_of, login, require_server, transfer

TITLE = "Unvalidated risk configuration: fraud rules can be switched off"
DEFAULTS = {"high_amount_paisa": 200_000, "velocity_count": 5, "velocity_window_minutes": 10,
            "new_recipient_paisa": 50_000}
LARGE = 300_000  # PKR 3,000, above the default high-value limit


def run() -> int:
    require_server()
    lab = Lab("V16", TITLE)

    admin, _ = login(lab, "hamza", label="login-admin-hamza")
    sender, _ = login(lab, "shazil", label="login-sender-shazil")

    current = lab.send(admin, "GET", "/api/admin/limits", "admin-reads-limits")
    lab.check("the administrator reads the current thresholds", current.status_code == 200,
              f"status {current.status_code}")

    control = json_of(transfer(lab, sender, "umamah", LARGE, "Control transfer", label="control-large-transfer")) or {}
    lab.check("control: a PKR 3,000 transfer is flagged under the default limits", control.get("status") == "FLAGGED",
              f"status {control.get('status')}")

    try:
        changed = lab.api(admin, "PATCH", "/api/admin/limits", "admin-raises-high-value-limit",
                          json_body={"high_amount_paisa": 10**12, "velocity_count": 1000})
        lab.check("the change is accepted with no range check and no second approver",
                  changed.status_code == 200 and (json_of(changed) or {}).get("high_amount_paisa") == 10**12,
                  f"status {changed.status_code}")

        negative = lab.api(admin, "PATCH", "/api/admin/limits", "admin-sets-negative-threshold",
                           json_body={"new_recipient_paisa": -1})
        lab.check("a negative threshold is accepted", negative.status_code == 200,
                  f"status {negative.status_code}")

        bypass = json_of(transfer(lab, sender, "umamah", LARGE, "Large transfer after the change",
                                  label="large-transfer-after-change")) or {}
        lab.check("the same PKR 3,000 transfer is no longer flagged", bypass.get("status") == "COMPLETED",
                  f"status {bypass.get('status')}")
    finally:
        # Put the default thresholds back so the other PoCs and the next run start from the seeded rules.
        lab.api(admin, "PATCH", "/api/admin/limits", "admin-restores-default-limits", json_body=DEFAULTS)

    return lab.finish("The risk-limit endpoint stores any value an administrator sends. One edit can raise the "
                      "high-value limit so high that the rule never fires, and a negative value is accepted.")


if __name__ == "__main__":
    sys.exit(run())
