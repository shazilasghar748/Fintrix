"""V19: no rate limiting or lockout on the 4-digit transfer PIN. A guesser can try PINs without limit."""
import sys

from common import Lab, balance, json_of, login, require_server

TITLE = "No rate limiting or lockout on the transfer PIN"
TRUE_PIN = "1234"  # seeded transfer PIN of shazil (demo data)
COMMON_PINS = ["0000", "1111", "1212", "2222", "3333", "4444", "5555", "6666", "7777", "8888", "9999",
               "1004", "2000", "2001", "1122", "1010", "4321", "2580", "6969", "1234"]  # 1234 is the 20th guess
MISSING_RECIPIENT = "no-such-customer-poc"


def attempt(lab: Lab, session, pin: str, label: str):
    body = {"receiver_username": MISSING_RECIPIENT, "amount_paisa": 100, "description": "PIN probe", "pin": pin}
    return lab.api(session, "POST", "/api/transfers", label, json_body=body)


def run() -> int:
    require_server()
    lab = Lab("V19", TITLE)

    sender, _ = login(lab, "shazil", label="login-shazil")
    before = balance(lab, sender, label="balance-before-guessing")

    control = attempt(lab, sender, "9876", "control-wrong-pin")
    lab.check("control: a wrong PIN is refused with 400 'Incorrect transfer PIN'",
              control.status_code == 400 and "Incorrect transfer PIN" in (control.text or ""),
              f"status {control.status_code}")

    statuses = []
    found_at = None
    for i, pin in enumerate(COMMON_PINS, start=1):
        resp = attempt(lab, sender, pin, f"guess-{i:02d}")
        statuses.append(resp.status_code)
        if pin == TRUE_PIN:
            found_at = i
            break
    wrong = statuses[:-1] if found_at else statuses
    lab.check(f"{len(wrong)} wrong PIN guesses in a row are all answered normally (no lockout, no 429)",
              all(code == 400 for code in wrong) and all(code != 429 for code in statuses),
              f"statuses {sorted(set(statuses))}")

    right = json_of(attempt(lab, sender, TRUE_PIN, "guess-correct-pin")) or {}
    pin_accepted = "Incorrect transfer PIN" not in str(right) and "PIN" not in str(right.get("detail", ""))
    lab.check(f"the correct PIN is found on guess {found_at} from a short common-PIN list",
              found_at is not None and pin_accepted,
              f"correct PIN accepted, error was '{right.get('detail', '')}'")

    after = balance(lab, sender, label="balance-after-guessing")
    lab.check("no money moved during the guessing (probes target a missing recipient)",
              after == before, f"balance before {before}, after {after} paisa")

    return lab.finish("The transfer PIN is 4 digits and the endpoint has no attempt limit, lockout or delay. "
                      "An attacker with a session can guess the PIN from a short list of common values.")


if __name__ == "__main__":
    sys.exit(run())
