"""V2: broken object-level authorization (IDOR) on wallet and transaction detail endpoints."""
import sys

import requests

from common import BASE, Lab, balance, json_of, login, require_server, transfer

TITLE = "Broken object-level authorization (IDOR) on wallet and transaction detail"


def run() -> int:
    require_server()
    lab = Lab("V2", TITLE)

    owner, _ = login(lab, "shazil", label="login-owner-shazil")
    tx = json_of(transfer(lab, owner, "umamah", 100, "Groceries", label="owner-creates-transfer"))
    wallets = json_of(lab.send(owner, "GET", "/api/wallets/me", "owner-reads-own-wallet")) or []
    wallet_id = wallets[0]["id"] if wallets else ""

    other, _ = login(lab, "rayyan", label="login-other-rayyan")
    wallet = lab.send(other, "GET", f"/api/wallets/{wallet_id}", "other-customer-reads-wallet-by-uuid")
    owner_name = (json_of(wallet) or {}).get("owner_username", "")
    lab.check("non-owner reads another customer's wallet by UUID",
              wallet.status_code == 200 and owner_name == "shazil",
              f"status {wallet.status_code}, owner_username {owner_name or 'unknown'}")

    tx_id = (tx or {}).get("id", "")
    detail = lab.send(other, "GET", f"/api/transactions/{tx_id}", "non-party-reads-transaction")
    lab.check("non-party reads a transaction they were not part of", detail.status_code == 200,
              f"status {detail.status_code}")

    anon = lab.send(requests.Session(), "GET", f"/api/wallets/{wallet_id}", "control-anonymous-wallet-read")
    lab.check("control: anonymous request is refused", anon.status_code in (401, 403),
              f"status {anon.status_code}")

    return lab.finish("shazil reads their own wallet. rayyan, who is not the owner, reads the same wallet and a "
                      "transaction that shazil sent, because the detail endpoints do not filter by owner.")


if __name__ == "__main__":
    sys.exit(run())
