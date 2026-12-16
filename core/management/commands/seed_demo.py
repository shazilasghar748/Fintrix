from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from audit.models import AuditEvent
from disputes.models import Dispute
from documents.models import Document
from investigations.models import Alert
from transactions.models import LedgerEntry, Transaction
from wallets.models import Wallet


DEMO_TRANSFER_PIN = "1234"


class Command(BaseCommand):
    help = "Create synthetic FINTRIX people, wallets, transactions, ledger, disputes, documents and alerts."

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
                    user.role = role
                    changed = True
                if not user.display_name:
                    user.display_name = display_name
                    changed = True
                if changed:
                    user.save(update_fields=["role", "display_name"])
            if role == User.Role.CUSTOMER and not user.transfer_pin:
                # Demo transfer PIN for customers. Documented in README.md; change it in a real deployment.
                user.set_transfer_pin(DEMO_TRANSFER_PIN)
                user.save(update_fields=["transfer_pin"])
            users[username] = user

        wallet_specs = [("shazil", 1_285_450), ("umamah", 842_300), ("rayyan", 2_410_000)]
        wallets = {}
        for username, balance in wallet_specs:
            wallet, _ = Wallet.objects.get_or_create(
                owner=users[username],
                defaults={"balance_paisa": balance, "currency": "PKR", "status": Wallet.Status.ACTIVE},
            )
            wallets[username] = wallet

        transaction_specs = [
            ("FTX-DEMO-1001", "shazil", "umamah", 18_500, Transaction.Status.COMPLETED, "Coffee House, Islamabad"),
            ("FTX-DEMO-1002", "umamah", "rayyan", 125_000, Transaction.Status.COMPLETED, "Online purchase, Demo Store"),
            ("FTX-DEMO-1003", "rayyan", "shazil", 42_000, Transaction.Status.PENDING, "Utility payment, Demo"),
            ("FTX-DEMO-1004", "shazil", "rayyan", 315_000, Transaction.Status.FLAGGED, "Large transfer held for review"),
            ("FTX-DEMO-1005", "umamah", "shazil", 7_500, Transaction.Status.COMPLETED, "Cafe payment, Islamabad"),
            ("FTX-DEMO-1006", "rayyan", "umamah", 65_000, Transaction.Status.FAILED, "Merchant payment, Demo"),
        ]
        txs = {}
        for ref, sender, receiver, amount, status, description in transaction_specs:
            tx, _ = Transaction.objects.get_or_create(
                reference=ref,
                defaults={"sender_wallet": wallets[sender], "receiver_wallet": wallets[receiver],
                          "amount_paisa": amount, "status": status, "description": description,
                          "risk_score": 30 if status == Transaction.Status.FLAGGED else 0},
            )
            txs[ref] = tx

        self._post_opening_ledger(wallet_specs, wallets, txs)

        flagged = txs["FTX-DEMO-1004"]
        high_alert, _ = Alert.objects.get_or_create(
            transaction=flagged,
            title="Unusual transaction pattern",
            defaults={"details": "The amount is above the review limit. Check the transaction history before deciding.",
                      "severity": Alert.Severity.HIGH, "created_by": users["areeba"]},
        )

        dispute, _ = Dispute.objects.get_or_create(
            transaction=flagged, requester=users["shazil"],
            defaults={"reason": "The transfer was sent in error.",
                      "requested_amount_paisa": 315_000, "status": Dispute.Status.RECOMMENDED,
                      "recommendation": Dispute.Recommendation.REFUND,
                      "recommendation_note": "Transfer history checked. Refund recommended.", "recommended_by": users["areeba"]},
        )

        if not Document.objects.filter(owner=users["umamah"]).exists():
            document = Document.objects.create(owner=users["umamah"], doc_type=Document.DocType.PROOF_OF_ADDRESS,
                                               original_name="utility-bill.txt")
            document.file.save(f"doc-{document.id}-utility-bill.txt",
                               ContentFile(b"Synthetic utility bill for demonstration only. No real person or address."),
                               save=True)

        if not AuditEvent.objects.filter(action="seed.load").exists():
            AuditEvent.objects.create(actor=None, actor_username="seed_demo", action="seed.load",
                                      target="FINTRIX demo data", detail="Synthetic records created.")

        self.stdout.write(self.style.SUCCESS(
            "FINTRIX demo data ready: Shazil, Umamah, Rayyan, Areeba and Hamza. "
            "Existing records were not overwritten."
        ))

    def _post_opening_ledger(self, wallet_specs, wallets, txs):
        """Give each seeded wallet a ledger that matches its stored balance.

        Settled seed transactions (COMPLETED and FLAGGED) get their TRANSFER legs. An OPENING leg then
        carries the rest, so that balance == sum(ledger) holds for every wallet.
        """
        settled = [t for t in txs.values() if t.status in (Transaction.Status.COMPLETED, Transaction.Status.FLAGGED)]
        for tx in settled:
            if LedgerEntry.objects.filter(transaction=tx).exists():
                continue
            LedgerEntry.objects.create(wallet=tx.sender_wallet, transaction=tx, reference=tx.reference,
                                       kind=LedgerEntry.Kind.TRANSFER, direction=LedgerEntry.Direction.DEBIT,
                                       amount_paisa=tx.amount_paisa)
            LedgerEntry.objects.create(wallet=tx.receiver_wallet, transaction=tx, reference=tx.reference,
                                       kind=LedgerEntry.Kind.TRANSFER, direction=LedgerEntry.Direction.CREDIT,
                                       amount_paisa=tx.amount_paisa)
        for username, balance in wallet_specs:
            wallet = wallets[username]
            if LedgerEntry.objects.filter(wallet=wallet, kind=LedgerEntry.Kind.OPENING).exists():
                continue
            from transactions.services import signed_total
            opening = wallet.balance_paisa - signed_total(wallet)
            if opening == 0:
                continue
            direction = LedgerEntry.Direction.CREDIT if opening > 0 else LedgerEntry.Direction.DEBIT
            LedgerEntry.objects.create(wallet=wallet, transaction=None, reference=f"OPENING-{wallet.id}",
                                       kind=LedgerEntry.Kind.OPENING, direction=direction,
                                       amount_paisa=abs(opening))
