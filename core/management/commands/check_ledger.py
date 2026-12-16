from django.core.management.base import BaseCommand, CommandError

from transactions.models import LedgerEntry, Transaction
from transactions.services import check_ledger
from wallets.models import Wallet


class Command(BaseCommand):
    help = "Verify balances against the double-entry ledger and report refunds that exceed their transfer."

    def handle(self, *args, **options):
        issues = check_ledger()
        if issues:
            for issue in issues:
                self.stdout.write(issue)
            raise CommandError(f"{len(issues)} ledger issue(s) found.")
        self.stdout.write(self.style.SUCCESS(
            f"Ledger consistent: {Wallet.objects.count()} wallets, {Transaction.objects.count()} transactions, "
            f"{LedgerEntry.objects.count()} ledger legs."
        ))
