"""V14: CSV formula injection in the statement export."""
import csv
import io
import sys

from common import Lab, json_of, login, require_server, transfer

TITLE = "CSV formula injection in the statement export"
PAYLOAD = "=1+1"  # harmless formula; a real attack would use a formula that reaches another sheet or a URL


def run() -> int:
    require_server()
    lab = Lab("V14", TITLE)

    payer, _ = login(lab, "shazil", label="login-payer-shazil")
    tx = transfer(lab, payer, "umamah", 100, PAYLOAD, label="payer-sends-formula-description")
    lab.check("a transfer whose description starts with = is accepted", tx.status_code == 201,
              f"status {tx.status_code}")

    export = lab.send(payer, "GET", "/statements/export.csv", "payer-downloads-statement-csv")
    lab.check("the statement is served as a CSV attachment",
              export.status_code == 200 and "text/csv" in export.headers.get("Content-Type", ""),
              f"status {export.status_code}, type {export.headers.get('Content-Type', '')}")

    rows = list(csv.reader(io.StringIO(export.text)))
    descriptions = [row[-1] for row in rows[1:] if row]
    lab.check("control: an ordinary description is written as plain text",
              "Coffee House, Islamabad" in descriptions, "seeded transaction FTX-DEMO-1001")
    lab.check("the formula is written to the file unchanged, so a spreadsheet evaluates it",
              PAYLOAD in descriptions, f"{sum(d.startswith('=') for d in descriptions)} formula cell(s) in the export")

    return lab.finish("The statement export writes transaction descriptions without escaping. A description that starts "
                      "with = is saved as a formula and runs when the statement is opened in a spreadsheet.")


if __name__ == "__main__":
    sys.exit(run())
