"""V11: race condition in the transfer engine (lost update from a stale balance snapshot).

Five transfers start together. Each reads the sender balance, waits for the fraud check, then writes an absolute
value. Concurrent writes overwrite each other, so the wallet is debited less than the total sent. Up to three rounds
are run because the overlap depends on timing. check_ledger then reports the mismatch.
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import requests

from common import BASE, Lab, balance, get_cookie, login, manage, require_server

TITLE = "Race condition in the transfer engine (lost update)"
PARALLEL = 5
AMOUNT = 10_000


def _send_one(session_cookies: dict, csrf: str) -> int:
    resp = requests.post(BASE + "/api/transfers", cookies=session_cookies,
                         headers={"X-CSRFToken": csrf, "Referer": BASE + "/"},
                         json={"receiver_username": "shazil", "amount_paisa": AMOUNT, "description": "Monthly savings",
                               "pin": "1234"},
                         timeout=60)
    return resp.status_code


def run() -> int:
    require_server()
    lab = Lab("V11", TITLE)

    sender, _ = login(lab, "rayyan", label="login-sender-rayyan")
    csrf = get_cookie(sender, "csrftoken")
    cookies = {"sessionid": get_cookie(sender, "sessionid"), "csrftoken": csrf}  # the token must match the cookie

    statuses, debited, sent_total = [], 0, PARALLEL * AMOUNT
    for rnd in range(1, 4):
        before = balance(lab, sender, f"round{rnd}-balance-before")
        with ThreadPoolExecutor(max_workers=PARALLEL) as pool:
            statuses = list(pool.map(lambda _: _send_one(cookies, csrf), range(PARALLEL)))
        after = balance(lab, sender, f"round{rnd}-balance-after")
        debited = before - after
        if debited < sent_total:
            break

    lab.check(f"all {PARALLEL} concurrent transfers are reported successful",
              all(code == 201 for code in statuses), f"statuses {statuses}")
    lab.check("concurrent debits are lost (wallet is debited less than the total sent)",
              debited < sent_total, f"debited {debited} of {sent_total} sent")

    ledger = manage("check_ledger")
    issue_line = (ledger.stderr or ledger.stdout).strip().splitlines()[-1] if (ledger.stderr or ledger.stdout) else ""
    lab.check("ledger no longer agrees with the wallet balance", ledger.returncode != 0, issue_line or "no output")

    return lab.finish("Each transfer reads the sender balance, waits for the fraud check, then writes an absolute "
                      "value. Concurrent transfers overwrite one another and the ledger no longer matches the balance.")


if __name__ == "__main__":
    sys.exit(run())
