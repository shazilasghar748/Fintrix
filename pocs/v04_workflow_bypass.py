"""V4: dispute workflow bypass (approval without a recommendation, and self-approval)."""
import sys

from common import Lab, json_of, login, require_server, transfer

TITLE = "Dispute workflow bypass: approval without recommendation and self-approval"


def run() -> int:
    require_server()
    lab = Lab("V4", TITLE)

    sender, _ = login(lab, "shazil", label="login-sender-shazil")
    hamza, _ = login(lab, "hamza", label="login-admin-hamza")

    tx_a = json_of(transfer(lab, sender, "umamah", 1000, "Lunch", label="sender-transfer-A"))
    d1 = json_of(lab.api(sender, "POST", "/api/disputes", "sender-opens-dispute-A",
                         json_body={"transaction_id": str((tx_a or {}).get("id", "")), "reason": "PoC workflow"}))
    lab.check("dispute starts OPEN with no recommendation",
              (d1 or {}).get("status") == "OPEN" and not (d1 or {}).get("recommendation"),
              f"status {(d1 or {}).get('status')}")

    approved = lab.api(hamza, "POST", f"/api/disputes/{(d1 or {}).get('id', '')}/approve",
                       "admin-approves-without-recommendation")
    lab.check("approval succeeds without a recommendation (step skipped)", approved.status_code == 200,
              f"status {approved.status_code}, status now {(json_of(approved) or {}).get('status')}")

    tx_b = json_of(transfer(lab, sender, "umamah", 1000, "Taxi fare", label="sender-transfer-B"))
    d2 = json_of(lab.api(sender, "POST", "/api/disputes", "sender-opens-dispute-B",
                         json_body={"transaction_id": str((tx_b or {}).get("id", "")), "reason": "PoC self-approval"}))
    self_approved = lab.api(sender, "POST", f"/api/disputes/{(d2 or {}).get('id', '')}/approve",
                            "requester-approves-own-dispute")
    lab.check("requester approves their own dispute (no separation of duties)", self_approved.status_code == 200,
              f"status {self_approved.status_code}")

    return lab.finish("The approve endpoint does not require a RECOMMENDED dispute and does not stop the requester "
                      "from approving their own dispute.")


if __name__ == "__main__":
    sys.exit(run())
