"""V12: refund abuse (uncapped and repeatable refunds on a dispute)."""
import sys

from common import Lab, json_of, login, require_server, transfer

TITLE = "Refund abuse: uncapped and repeatable refunds"


def run() -> int:
    require_server()
    lab = Lab("V12", TITLE)

    payer, _ = login(lab, "shazil", label="login-payer-shazil")
    investigator, _ = login(lab, "areeba", label="login-investigator-areeba")

    tx = json_of(transfer(lab, payer, "rayyan", 100, "Payment for order", label="payer-sends-100-paisa"))
    dispute = json_of(lab.api(payer, "POST", "/api/disputes", "payer-opens-dispute-on-100-paisa",
                              json_body={"transaction_id": str((tx or {}).get("id", "")), "reason": "PoC refund"})) or {}
    dispute_id = dispute.get("id", "")

    first = lab.api(investigator, "POST", f"/api/disputes/{dispute_id}/approve", "investigator-approves-500000-refund",
                    json_body={"amount_paisa": 500_000})
    refunded = (json_of(first) or {}).get("refunded_amount_paisa")
    lab.check("refund of 500000 paisa is accepted against a 100 paisa transfer",
              first.status_code == 200 and refunded == 500_000, f"refunded {refunded}")

    second = lab.api(investigator, "POST", f"/api/disputes/{dispute_id}/approve", "same-dispute-approved-again")
    total = (json_of(second) or {}).get("refunded_amount_paisa")
    lab.check("the same dispute is refunded a second time", second.status_code == 200 and total == 500_100,
              f"refunded total now {total}")

    return lab.finish("The approve endpoint takes the refund amount from the request, does not cap it at the transfer "
                      "amount, and does not stop a second refund against the same dispute.")


if __name__ == "__main__":
    sys.exit(run())
