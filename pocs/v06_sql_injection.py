"""V6: SQL injection in the transaction search endpoint."""
import sys
from urllib.parse import urlencode

from common import Lab, json_of, login

FID = "V6"
TITLE = "SQL injection in transaction search"


def search(lab, session, term, label):
    return lab.send(session, "GET", "/api/transactions/search?" + urlencode({"q": term}), label)


def run() -> int:
    lab = Lab(FID, TITLE)
    shazil, _ = login(lab, "shazil", label="shazil-login")

    control = search(lab, shazil, "FTX", "control-normal-search")
    lab.check("control: an ordinary search works", control.status_code == 200, f"status {control.status_code}")

    visible = {row["reference"] for row in (json_of(lab.send(shazil, "GET", "/api/transactions",
                                                              "shazil-lists-own-transactions")) or [])}

    # Tautology: closes the quoted string and comments out the rest of the query.
    injected = search(lab, shazil, "' OR 1=1 --", "inject-tautology")
    rows = (json_of(injected) or {}).get("results", [])
    others = [row for row in rows if row["reference"] not in visible]
    lab.check("injected search returns transactions shazil is not party to",
              injected.status_code == 200 and len(others) > 0,
              f"{len(rows)} rows, {len(others)} outside shazil's own list")

    # Error-based: an unbalanced parenthesis breaks the statement and the database error reaches the client.
    broken = search(lab, shazil, "' AND (", "inject-syntax-error")
    lab.check("malformed term causes a database error to be returned",
              broken.status_code == 500 and ("OperationalError" in broken.text or "syntax error" in broken.text.lower()),
              f"status {broken.status_code}")

    return lab.finish("The search term is concatenated into the SQL string. A customer reads other customers' "
                      "transactions with a tautology and gets database error text from a malformed term.")


if __name__ == "__main__":
    sys.exit(run())
