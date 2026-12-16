"""Shared fixtures for the Phase 2 test modules (synthetic users, wallets and ledger openings)."""
from accounts.models import User
from transactions.models import LedgerEntry
from wallets.models import Wallet

PASSWORD = "ValidPass#12345"
TRANSFER_PIN = "1234"


def make_users():
    users = {
        "customer": User.objects.create_user("alice", password=PASSWORD, role=User.Role.CUSTOMER),
        "other": User.objects.create_user("bob", password=PASSWORD, role=User.Role.CUSTOMER),
        "third": User.objects.create_user("carol", password=PASSWORD, role=User.Role.CUSTOMER),
        "investigator": User.objects.create_user("investigator", password=PASSWORD, role=User.Role.INVESTIGATOR),
        "admin": User.objects.create_user("admin", password=PASSWORD, role=User.Role.ADMIN),
    }
    for key in ("customer", "other", "third"):
        users[key].set_transfer_pin(TRANSFER_PIN)
        users[key].save(update_fields=["transfer_pin"])
    return users


def make_wallet(owner, balance):
    wallet = Wallet.objects.create(owner=owner, balance_paisa=balance)
    if balance:  # a zero opening balance has no ledger leg (check_ledger would flag a zero-value leg)
        LedgerEntry.objects.create(wallet=wallet, transaction=None, reference=f"OPENING-{wallet.id}",
                                   kind=LedgerEntry.Kind.OPENING, direction=LedgerEntry.Direction.CREDIT,
                                   amount_paisa=balance)
    return wallet
