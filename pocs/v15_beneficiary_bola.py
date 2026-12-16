"""V15: broken object-level authorization on beneficiary deletion."""
import sys

import requests

from common import Lab, json_of, login, require_server

TITLE = "Broken object-level authorization on beneficiary deletion"
PAYEE_NAME = "Umamah rent"


def run() -> int:
    require_server()
    lab = Lab("V15", TITLE)

    owner, _ = login(lab, "shazil", label="login-owner-shazil")
    other, _ = login(lab, "rayyan", label="login-other-rayyan")

    created = lab.api(owner, "POST", "/api/beneficiaries", "owner-saves-payee",
                      json_body={"name": PAYEE_NAME, "recipient_username": "umamah"})
    payee_id = (json_of(created) or {}).get("id")
    lab.check("the owner saves a beneficiary", created.status_code == 201 and payee_id is not None,
              f"status {created.status_code}, id {payee_id}")

    other_list = json_of(lab.send(other, "GET", "/api/beneficiaries", "other-lists-own-payees")) or []
    lab.check("control: the other customer cannot see the owner's payee in their list",
              PAYEE_NAME not in [p["name"] for p in other_list], f"{len(other_list)} payee(s) on their list")

    deleted = lab.api(other, "DELETE", f"/api/beneficiaries/{payee_id}", "other-deletes-owner-payee")
    lab.check("another customer deletes the owner's beneficiary", deleted.status_code == 204,
              f"status {deleted.status_code}")

    owner_list = json_of(lab.send(owner, "GET", "/api/beneficiaries", "owner-lists-after-delete")) or []
    lab.check("the owner's saved payee is gone", PAYEE_NAME not in [p["name"] for p in owner_list],
              f"{len(owner_list)} payee(s) left")

    anonymous = lab.api(requests.Session(), "DELETE", f"/api/beneficiaries/{payee_id}", "anonymous-deletes-payee")
    lab.check("control: an anonymous delete is refused", anonymous.status_code in (401, 403),
              f"status {anonymous.status_code}")

    return lab.finish("The beneficiary delete endpoint looks the payee up by id only. Any signed-in customer can remove "
                      "another customer's saved payee.")


if __name__ == "__main__":
    sys.exit(run())
