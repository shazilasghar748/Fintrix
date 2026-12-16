"""V18: clickjacking. The Send money page sends no X-Frame-Options header, so any site can frame it."""
import sys

from common import Lab, login, require_server

TITLE = "Clickjacking: Send money page can be framed"


def run() -> int:
    require_server()
    lab = Lab("V18", TITLE)

    customer, _ = login(lab, "shazil", label="login-customer-shazil")

    page = lab.send(customer, "GET", "/transfers/", "customer-opens-send-money-page")
    lab.check("Send money page loads for the customer", page.status_code == 200, f"status {page.status_code}")
    xfo = page.headers.get("X-Frame-Options")
    lab.check("Send money page sends no X-Frame-Options header (may be framed by any site)", xfo is None,
              f"X-Frame-Options={xfo}")

    other = lab.send(customer, "GET", "/dashboard/", "control-dashboard-frame-policy")
    other_xfo = other.headers.get("X-Frame-Options")
    lab.check("control: other pages send X-Frame-Options: DENY", other_xfo == "DENY",
              f"X-Frame-Options={other_xfo}")

    return lab.finish("The Send money page is marked xframe_options_exempt, so no X-Frame-Options header is sent and a "
                      "hostile page can overlay the transfer form in an iframe to trick a customer's click.")


if __name__ == "__main__":
    sys.exit(run())
