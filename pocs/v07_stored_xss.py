"""V7: stored cross-site scripting in the investigator view (transfer note rendered unescaped)."""
import sys

from common import Lab, login, transfer

FID = "V7"
TITLE = "Stored XSS in the investigator dashboard"
PAYLOAD = '<img src=x onerror="window.fintrixProbe=1">'


def run() -> int:
    lab = Lab(FID, TITLE)
    sender, _ = login(lab, "shazil", label="sender-login")
    sent = transfer(lab, sender, "umamah", 100, PAYLOAD, label="sender-transfer-with-html-note")
    lab.check("transfer with an HTML note is accepted", sent.status_code == 201, f"status {sent.status_code}")

    investigator, _ = login(lab, "areeba", label="investigator-login")
    page = lab.send(investigator, "GET", "/investigator/", "investigator-opens-dashboard")
    lab.check("note is rendered into the investigator page as raw, executable HTML",
              page.status_code == 200 and PAYLOAD in page.text, f"status {page.status_code}")

    return lab.finish("The investigator dashboard marks the transfer note as safe HTML. A customer's note is "
                      "stored and executed in the browser of any investigator who opens the page.")


if __name__ == "__main__":
    sys.exit(run())
