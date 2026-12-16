from django.db import transaction as db_transaction
from django.db.models import F

from transactions.models import LedgerEntry
from wallets.models import Wallet


def post_refund(dispute, amount_paisa):
    """Move ``amount_paisa`` back from the receiver to the requester (the original sender).

    # VULN-V12 (refund abuse): the amount is not capped at the original transfer, and a dispute can be
    # refunded more than once. The secure version checks both before posting any ledger leg.
    """
    tx = dispute.transaction
    unrefunded = tx.amount_paisa - (dispute.refunded_amount_paisa or 0)
    if amount_paisa <= 0 or amount_paisa > unrefunded:  # Hardened (V12): never refund more than what is left
        raise ValueError('refund exceeds the unrefunded transfer amount')
    with db_transaction.atomic():
        sender = Wallet.objects.select_for_update().get(pk=tx.sender_wallet_id)
        receiver = Wallet.objects.select_for_update().get(pk=tx.receiver_wallet_id)
        Wallet.objects.filter(pk=sender.pk).update(balance_paisa=F("balance_paisa") + amount_paisa)
        Wallet.objects.filter(pk=receiver.pk).update(balance_paisa=F("balance_paisa") - amount_paisa)
        LedgerEntry.objects.create(wallet=sender, transaction=tx, reference=f"REFUND-{dispute.id}",
                                   kind=LedgerEntry.Kind.REFUND, direction=LedgerEntry.Direction.CREDIT,
                                   amount_paisa=amount_paisa)
        LedgerEntry.objects.create(wallet=receiver, transaction=tx, reference=f"REFUND-{dispute.id}",
                                   kind=LedgerEntry.Kind.REFUND, direction=LedgerEntry.Direction.DEBIT,
                                   amount_paisa=amount_paisa)
        dispute.refunded_amount_paisa = (dispute.refunded_amount_paisa or 0) + amount_paisa
        dispute.save(update_fields=["refunded_amount_paisa"])
    return dispute
