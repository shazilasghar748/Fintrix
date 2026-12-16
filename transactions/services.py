"""Transfer engine, risk rules and ledger consistency check.

Secure design (for the hardened build): run the transfer in one database transaction, lock both wallet rows
with SELECT ... FOR UPDATE, read balances after the lock, and use an idempotency key. The planted weaknesses
are marked VULN-V11 below.
"""
import time
from datetime import timedelta

from django.conf import settings
from django.db import transaction as db_transaction
from django.db.models import F, Sum
from django.utils import timezone

from investigations.models import Alert
from wallets.models import Wallet
from .models import LedgerEntry, RiskLimit, Transaction, new_reference


class TransferError(Exception):
    pass


def risk_findings(sender_wallet, receiver_wallet, amount_paisa):
    """Return (title, severity, details) for each risk rule the transfer triggers (Phase 0 rules 1-3)."""
    findings = []
    limits = RiskLimit.current()
    if amount_paisa > limits.high_amount_paisa:
        findings.append(("High-value transfer", Alert.Severity.HIGH,
                         f"The transfer of PKR {amount_paisa / 100:,.2f} is above the PKR "
                         f"{limits.high_amount_paisa / 100:,.2f} review limit."))
    window_start = timezone.now() - timedelta(minutes=limits.velocity_window_minutes)
    recent = Transaction.objects.filter(sender_wallet=sender_wallet, created_at__gte=window_start).count()
    if recent >= limits.velocity_count:
        findings.append(("Transfer velocity", Alert.Severity.MEDIUM,
                         f"{recent + 1} transfers from this wallet within {limits.velocity_window_minutes} minutes."))
    seen_before = Transaction.objects.filter(sender_wallet=sender_wallet, receiver_wallet=receiver_wallet).exists()
    if not seen_before and amount_paisa > limits.new_recipient_paisa:
        findings.append(("First transfer to a new recipient", Alert.Severity.MEDIUM,
                         f"The first transfer to this recipient is PKR {amount_paisa / 100:,.2f}."))
    return findings


def post_transfer(sender_wallet, receiver_wallet, amount_paisa, description=""):
    if sender_wallet.pk == receiver_wallet.pk:
        raise TransferError("Sender and receiver must be different wallets.")
    if amount_paisa <= 0:
        raise TransferError("Amount must be a positive number of paisa.")
    if sender_wallet.status != Wallet.Status.ACTIVE or receiver_wallet.status != Wallet.Status.ACTIVE:
        raise TransferError("Both wallets must be ACTIVE to transfer.")

    findings = risk_findings(sender_wallet, receiver_wallet, amount_paisa)
    time.sleep(settings.FRAUD_CHECK_SECONDS)  # simulated external fraud check (kept outside the row locks)

    status = Transaction.Status.FLAGGED if findings else Transaction.Status.COMPLETED
    risk_score = min(100, 30 * len(findings))
    with db_transaction.atomic():
        # Hardened (V11): lock both wallet rows in a fixed order (lowest id first, so two transfers cannot
        # deadlock), then read the balances only after the lock is held.
        locked = {w.pk: w for w in Wallet.objects.select_for_update()
                  .filter(pk__in=[sender_wallet.pk, receiver_wallet.pk]).order_by("pk")}
        sender = locked[sender_wallet.pk]
        receiver = locked[receiver_wallet.pk]
        if sender.status != Wallet.Status.ACTIVE or receiver.status != Wallet.Status.ACTIVE:
            raise TransferError("Both wallets must be ACTIVE to transfer.")
        if sender.balance_paisa < amount_paisa:  # new control: no overdraft through the transfer engine
            raise TransferError("Insufficient balance for this transfer.")
        tx = Transaction.objects.create(
            sender_wallet=sender, receiver_wallet=receiver, amount_paisa=amount_paisa,
            reference=new_reference(), description=description[:240], status=status, risk_score=risk_score,
        )
        # Relative updates (F expressions) are applied to the locked rows, so no concurrent write is lost.
        Wallet.objects.filter(pk=sender.pk).update(balance_paisa=F("balance_paisa") - amount_paisa)
        Wallet.objects.filter(pk=receiver.pk).update(balance_paisa=F("balance_paisa") + amount_paisa)
        LedgerEntry.objects.create(wallet=sender, transaction=tx, reference=tx.reference,
                                   kind=LedgerEntry.Kind.TRANSFER, direction=LedgerEntry.Direction.DEBIT,
                                   amount_paisa=amount_paisa)
        LedgerEntry.objects.create(wallet=receiver, transaction=tx, reference=tx.reference,
                                   kind=LedgerEntry.Kind.TRANSFER, direction=LedgerEntry.Direction.CREDIT,
                                   amount_paisa=amount_paisa)
        for title, severity, details in findings:
            Alert.objects.create(transaction=tx, title=title, details=details, severity=severity)
    return tx

def signed_total(wallet):
    credit = LedgerEntry.objects.filter(wallet=wallet, direction=LedgerEntry.Direction.CREDIT).aggregate(
        s=Sum("amount_paisa"))["s"] or 0
    debit = LedgerEntry.objects.filter(wallet=wallet, direction=LedgerEntry.Direction.DEBIT).aggregate(
        s=Sum("amount_paisa"))["s"] or 0
    return credit - debit


def check_ledger():
    """Return a list of consistency problems (empty when the ledger is consistent)."""
    issues = []
    for wallet in Wallet.objects.all():
        total = signed_total(wallet)
        if total != wallet.balance_paisa:
            issues.append(f"BALANCE MISMATCH wallet {wallet.id} ({wallet.owner.username}): "
                          f"balance {wallet.balance_paisa} != ledger {total}")
    for tx in Transaction.objects.all():
        legs = LedgerEntry.objects.filter(transaction=tx, kind=LedgerEntry.Kind.TRANSFER)
        if legs.exists() and tx.status in (Transaction.Status.COMPLETED, Transaction.Status.FLAGGED):
            debit = legs.filter(direction=LedgerEntry.Direction.DEBIT).aggregate(s=Sum("amount_paisa"))["s"] or 0
            credit = legs.filter(direction=LedgerEntry.Direction.CREDIT).aggregate(s=Sum("amount_paisa"))["s"] or 0
            if debit != credit:
                issues.append(f"UNBALANCED POSTING {tx.reference}: debit {debit} != credit {credit}")
        refunded = LedgerEntry.objects.filter(transaction=tx, kind=LedgerEntry.Kind.REFUND,
                                              direction=LedgerEntry.Direction.CREDIT).aggregate(
            s=Sum("amount_paisa"))["s"] or 0
        if refunded > tx.amount_paisa:
            issues.append(f"REFUND EXCEEDS TRANSFER {tx.reference}: refunded {refunded} > transfer {tx.amount_paisa}")
    for entry in LedgerEntry.objects.filter(amount_paisa=0):
        issues.append(f"ZERO-VALUE LEG {entry.reference}")
    return issues
