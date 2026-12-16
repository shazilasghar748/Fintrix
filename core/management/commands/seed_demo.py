from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import User
from wallets.models import Wallet
from transactions.models import Transaction
from investigations.models import Alert


class Command(BaseCommand):
    help = "Create synthetic FINTRIX people, wallets, transactions and investigation alerts."

    @transaction.atomic
    def handle(self, *args, **options):
        # All records are fictional. Roles are internal authorization attributes;
        # the product UI presents people's names rather than role labels.
        password = "FintrixDemo!2026"
        demo_people = [
            ("shazil", "Shazil Asghar", "shazil@fintrix.local", User.Role.CUSTOMER),
            ("umamah", "Umamah Syed", "umamah@fintrix.local", User.Role.CUSTOMER),
            ("rayyan", "rayyan Malik", "rayyan@fintrix.local", User.Role.CUSTOMER),
            ("areeba", "Areeba Khan", "areeba@fintrix.local", User.Role.INVESTIGATOR),
            ("hamza", "Hamza Siddiqui", "hamza@fintrix.local", User.Role.ADMIN),
        ]
        users = {}
        for username, display_name, email, role in demo_people:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": email, "role": role, "display_name": display_name,
                       "first_name": display_name.split()[0], "last_name": " ".join(display_name.split()[1:])},
            )
            if created:
                user.set_password(password)
                user.save()
            else:
                # Keep an existing account's password and personal edits intact,
                # but ensure the named demo fixture has its documented role/name.
                changed = False
                if user.role != role:
                    user.role = role; changed = True
                if not user.display_name:
                    user.display_name = display_name; changed = True
                if changed:
                    user.save(update_fields=["role", "display_name"])
            users[username] = user

        wallet_specs = [
            ("shazil", 1_285_450),
            ("umamah", 842_300),
            ("rayyan", 2_410_000),
        ]
        wallets = {}
        for username, balance in wallet_specs:
            wallet, _ = Wallet.objects.get_or_create(
                owner=users[username],
                defaults={"balance_paisa": balance, "currency": "PKR", "status": Wallet.Status.ACTIVE},
            )
            wallets[username] = wallet

        transaction_specs = [
            ("FTX-DEMO-1001", "shazil", "umamah", 18_500, Transaction.Status.COMPLETED, "Coffee House · Islamabad"),
            ("FTX-DEMO-1002", "umamah", "rayyan", 125_000, Transaction.Status.COMPLETED, "Online purchase · Demo Store"),
            ("FTX-DEMO-1003", "rayyan", "shazil", 42_000, Transaction.Status.PENDING, "Utility payment · Demo"),
            ("FTX-DEMO-1004", "shazil", "rayyan", 315_000, Transaction.Status.FLAGGED, "Unusual activity · Synthetic review"),
            ("FTX-DEMO-1005", "umamah", "shazil", 7_500, Transaction.Status.COMPLETED, "Cafe payment · Islamabad"),
            ("FTX-DEMO-1006", "rayyan", "umamah", 65_000, Transaction.Status.FAILED, "Merchant payment · Demo"),
        ]
        flagged = None
        for ref, sender, receiver, amount, status, description in transaction_specs:
            tx, _ = Transaction.objects.get_or_create(
                reference=ref,
                defaults={"sender_wallet": wallets[sender], "receiver_wallet": wallets[receiver],
                          "amount_paisa": amount, "status": status, "description": description},
            )
            if ref == "FTX-DEMO-1004":
                flagged = tx

        if flagged:
            Alert.objects.get_or_create(
                transaction=flagged,
                title="Unusual transaction pattern",
                defaults={"details": "Synthetic demonstration alert. Review the transaction context; no real funds or customer activity are involved.",
                          "severity": Alert.Severity.HIGH, "created_by": users["areeba"]},
            )
        self.stdout.write(self.style.SUCCESS(
            "FINTRIX demo data ready: Shazil, Umamah, Rayyan, Areeba and Hamza. "
            "Existing records were not overwritten."
        ))
