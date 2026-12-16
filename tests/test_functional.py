"""Functional tests: the intended behaviour of every Phase 2 module.

These pass on the vulnerable build. They cover the paths that are not planted flaws, so the modules
work end to end. The planted flaws are asserted in tests/test_exploits.py.
"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
import tempfile

from audit.models import AuditEvent
from disputes.models import Dispute
from investigations.models import Alert
from transactions.models import Transaction
from transactions.services import check_ledger, post_transfer
from documents.models import Document
from .helpers import TRANSFER_PIN, make_users, make_wallet


class TransferFunctionalTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.w1 = make_wallet(self.u["customer"], 1_000_000)
        self.w2 = make_wallet(self.u["other"], 500_000)
        self.client = APIClient()
        self.client.force_login(self.u["customer"])

    def test_transfer_moves_money_and_writes_balanced_ledger(self):
        response = self.client.post("/api/transfers", {"receiver_username": "bob", "amount_paisa": 1000,
                                                       "description": "Lunch", "pin": TRANSFER_PIN}, format="json")
        self.assertEqual(response.status_code, 201)
        self.w1.refresh_from_db()
        self.w2.refresh_from_db()
        self.assertEqual(self.w1.balance_paisa, 999_000)
        self.assertEqual(self.w2.balance_paisa, 501_000)
        self.assertEqual(response.data["status"], "COMPLETED")
        self.assertEqual(check_ledger(), [])

    def test_transfer_accepts_rupee_amount_from_the_form(self):
        response = self.client.post("/api/transfers", {"receiver_username": "bob", "amount_pkr": "10.50",
                                                       "pin": TRANSFER_PIN}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["amount_paisa"], 1050)

    def test_transfer_needs_the_correct_pin(self):
        wrong = self.client.post("/api/transfers", {"receiver_username": "bob", "amount_paisa": 1000,
                                                    "pin": "0000"}, format="json")
        missing = self.client.post("/api/transfers", {"receiver_username": "bob", "amount_paisa": 1000},
                                   format="json")
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(missing.status_code, 400)
        self.w1.refresh_from_db()
        self.assertEqual(self.w1.balance_paisa, 1_000_000)  # nothing moved

    def test_transfer_is_refused_when_no_pin_is_set(self):
        self.u["customer"].transfer_pin = ""
        self.u["customer"].save(update_fields=["transfer_pin"])
        response = self.client.post("/api/transfers", {"receiver_username": "bob", "amount_paisa": 1000,
                                                       "pin": TRANSFER_PIN}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_transfer_rejects_zero_amount_and_self_transfer(self):
        self.assertEqual(self.client.post("/api/transfers", {"receiver_username": "bob", "amount_paisa": 0,
                                                             "pin": TRANSFER_PIN}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/transfers", {"receiver_username": "alice", "amount_paisa": 10,
                                                             "pin": TRANSFER_PIN}, format="json").status_code, 400)

    def test_high_value_transfer_is_flagged_and_alerted(self):
        response = self.client.post("/api/transfers", {"receiver_username": "bob", "amount_paisa": 250_000,
                                                       "pin": TRANSFER_PIN}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "FLAGGED")
        self.assertTrue(Alert.objects.filter(transaction__reference=response.data["reference"],
                                             title="High-value transfer").exists())

    def test_customer_sees_only_own_transactions_in_list(self):
        post_transfer(self.w2, self.w1, 100)  # bob to alice
        make_wallet(self.u["third"], 10)
        stranger = Transaction.objects.create(sender_wallet=self.w2, receiver_wallet=self.w2, amount_paisa=1,
                                              reference="FTX-OTHER-0001")
        response = self.client.get("/api/transactions")
        references = [row["reference"] for row in response.data]
        self.assertIn(Transaction.objects.get(sender_wallet=self.w2, receiver_wallet=self.w1).reference, references)
        self.assertNotIn(stranger.reference, references)


class DisputeFunctionalTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.w1 = make_wallet(self.u["customer"], 100_000)
        self.w2 = make_wallet(self.u["other"], 100_000)
        self.tx = post_transfer(self.w1, self.w2, 5_000, "Dispute me")
        self.client = APIClient()

    def _open(self):
        self.client.force_login(self.u["customer"])
        response = self.client.post("/api/disputes", {"transaction_id": str(self.tx.id), "reason": "wrong amount"},
                                    format="json")
        self.assertEqual(response.status_code, 201)
        return response.data["id"]

    def test_full_dispute_workflow_open_recommend_approve(self):
        dispute_id = self._open()
        self.client.force_login(self.u["investigator"])
        self.assertEqual(self.client.post(f"/api/disputes/{dispute_id}/recommend",
                                          {"recommendation": "REFUND", "note": "ok"}, format="json").status_code, 200)
        self.client.force_login(self.u["admin"])
        response = self.client.post(f"/api/disputes/{dispute_id}/approve", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "APPROVED")
        self.w1.refresh_from_db()
        self.assertEqual(self.w1.balance_paisa, 100_000)  # refund of the full 5,000 returns the money
        self.assertEqual(check_ledger(), [])

    def test_customer_cannot_dispute_a_transfer_they_did_not_send(self):
        self.client.force_login(self.u["third"])
        response = self.client.post("/api/disputes", {"transaction_id": str(self.tx.id)}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_customer_cannot_recommend(self):
        dispute_id = self._open()
        response = self.client.post(f"/api/disputes/{dispute_id}/recommend", {"recommendation": "REFUND"},
                                    format="json")
        self.assertEqual(response.status_code, 403)


class DocumentAndAuditFunctionalTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.client = APIClient()
        self._media = tempfile.mkdtemp()

    def test_upload_then_investigator_review(self):
        with override_settings(MEDIA_ROOT=self._media):
            self.client.force_login(self.u["customer"])
            upload = SimpleUploadedFile("id-card.pdf", b"%PDF-1.4 synthetic", content_type="application/pdf")  # Hardened: only PDF/PNG/JPEG accepted
            response = self.client.post("/api/documents", {"doc_type": "NATIONAL_ID", "file": upload})
            self.assertEqual(response.status_code, 201)
            doc_id = response.data["id"]
            self.client.force_login(self.u["customer"])
            self.assertEqual(self.client.post(f"/api/documents/{doc_id}/review", {"status": "APPROVED"},
                                              format="json").status_code, 403)
            self.client.force_login(self.u["investigator"])
            response = self.client.post(f"/api/documents/{doc_id}/review", {"status": "APPROVED"}, format="json")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(Document.objects.get(id=doc_id).status, "APPROVED")

    def test_audit_is_readable_by_investigator_not_customer(self):
        AuditEvent.objects.create(actor_username="seed", action="test.event", target="x", detail="y")
        self.client.force_login(self.u["customer"])
        self.assertEqual(self.client.get("/api/audit").status_code, 403)
        self.client.force_login(self.u["investigator"])
        self.assertEqual(self.client.get("/api/audit").status_code, 200)

    def test_admin_changes_role_and_investigator_cannot(self):
        self.client.force_login(self.u["investigator"])
        self.assertEqual(self.client.patch(f"/api/admin/users/{self.u['customer'].id}", {"role": "ADMIN"},
                                           format="json").status_code, 403)
        self.client.force_login(self.u["admin"])
        response = self.client.patch(f"/api/admin/users/{self.u['third'].id}", {"is_active": False}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.u["third"].__class__.objects.get(id=self.u["third"].id).is_active)


class SearchFunctionalTests(TestCase):
    def test_search_with_plain_term_returns_matching_own_transaction(self):
        u = make_users()
        w1 = make_wallet(u["customer"], 10_000)
        w2 = make_wallet(u["other"], 10_000)
        post_transfer(w1, w2, 100, "Coffee beans")
        client = APIClient()
        client.force_login(u["customer"])
        response = client.get("/api/transactions/search", {"q": "Coffee"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

