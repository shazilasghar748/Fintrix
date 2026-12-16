"""V13: clickjacking. The refund approval page sends no X-Frame-Options header, so any site can frame it."""
import sys

from common import Lab, json_of, login, open_dispute, require_server, transfer

TITLE = "Clickjacking: approval page can be framed"


def run() -> int:
    require_server()
    lab = Lab("V13", TITLE)

    sender, _ = login(lab, "shazil", label="login-sender-shazil")
    admin, _ = login(lab, "hamza", label="login-admin-hamza")

    tx = json_of(transfer(lab, sender, "umamah", 100, "Pocket money", label="sender-transfer"))
    dispute = json_of(open_dispute(lab, sender, (tx or {}).get("id", ""), label="sender-opens-dispute")) or {}

    page = lab.send(admin, "GET", f"/admin/disputes/{dispute.get('id', '')}/approve-page/",
                    "admin-opens-approve-page")
    lab.check("approval page loads for the administrator", page.status_code == 200, f"status {page.status_code}")
    xfo = page.headers.get("X-Frame-Options")
    lab.check("approval page sends no X-Frame-Options header (may be framed by any site)", xfo is None,
              f"X-Frame-Options={xfo}")

    other = lab.send(admin, "GET", "/dashboard/", "control-dashboard-frame-policy")
    other_xfo = other.headers.get("X-Frame-Options")
    lab.check("control: other pages send X-Frame-Options: DENY", other_xfo == "DENY",
              f"X-Frame-Options={other_xfo}")

    return lab.finish("The refund approval page is marked xframe_options_exempt, so no X-Frame-Options header is sent "
                      "and a hostile page can overlay it in an iframe to trick an administrator's click.")


if __name__ == "__main__":
    sys.exit(run())
