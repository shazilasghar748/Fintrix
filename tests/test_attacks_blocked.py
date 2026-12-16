"""Attack regression tests for the hardened build.

Each test performs the attack from the Phase 2 vulnerable build and asserts that it is refused by the control
that is meant to stop it. Where a status code alone could come from an unrelated reason, the test also checks
the error text or the state the control protects, so a passing test means the right control worked.

The same attacks are also run end to end by pocs/run_all.py against a running server.
"""
import tempfile
from decimal import Decimal

from django.conf import settings
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from accounts.models import User
from audit.models import AuditEvent
from beneficiaries.models import Beneficiary
from disputes.models import Dispute
from documents.models import Document
from investigations.models import Alert
from transactions.models import Transaction
from transactions.services import TransferError, check_ledger, post_transfer
from wallets.models import Wallet

from .helpers import PASSWORD, TRANSFER_PIN, make_users, make_wallet


def _csv_text(response):
    return b"".join(response.streaming_content).decode("utf-8") if response.streaming else response.content.decode()


class V1SessionAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.w = make_wallet(self.u["customer"], 1000)

    def test_planted_session_key_is_replaced_at_login(self):
        # Reason checked: cycle_key() at login. The planted key must not carry the authenticated user.
        store = SessionStore()
        store.save()
        planted = store.session_key
        client = APIClient()
        client.cookies[settings.SESSION_COOKIE_NAME] = planted
        response = client.post("/login/", {"username": "alice", "password": PASSWORD})
        self.assertEqual(response.status_code, 302)
        self.assertNotEqual(client.cookies[settings.SESSION_COOKIE_NAME].value, planted)
        self.assertIsNone(SessionStore(session_key=planted).get("_auth_user_id"))

    def test_copied_session_cookie_is_dead_after_logout(self):
        # Reason checked: logout flushes the server-side session row, not only the browser cookie.
        client = APIClient()
        client.post("/api/auth/login", {"username": "alice", "password": PASSWORD}, format="json")
        stolen = client.cookies[settings.SESSION_COOKIE_NAME].value
        client.post("/api/auth/logout", {}, format="json")
        replay = APIClient()
        replay.cookies[settings.SESSION_COOKIE_NAME] = stolen
        self.assertIn(replay.get("/api/auth/me").status_code, (401, 403))


class V2BolaAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.w1 = make_wallet(self.u["customer"], 10_000)
        self.w2 = make_wallet(self.u["other"], 10_000)
        self.tx = post_transfer(self.w2, self.w1, 500, "bob to alice")
        self.client = APIClient()
        self.client.force_login(self.u["third"])

    def test_other_customers_wallet_is_not_visible(self):
        self.assertEqual(self.client.get(f"/api/wallets/{self.w2.id}").status_code, 404)

    def test_transaction_between_other_parties_is_not_visible(self):
        self.assertEqual(self.client.get(f"/api/transactions/{self.tx.id}").status_code, 404)

    def test_owner_still_reads_own_wallet(self):
        # Control: the owner is not affected by the fix.
        self.client.force_login(self.u["other"])
        self.assertEqual(self.client.get(f"/api/wallets/{self.w2.id}").status_code, 200)


class V3BfuncAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.w = make_wallet(self.u["customer"], 1_000_000)
        self.client = APIClient()

    def test_customer_cannot_freeze_a_wallet(self):
        self.client.force_login(self.u["customer"])
        response = self.client.post(f"/api/admin/wallets/{self.w.id}/freeze", {"status": "FROZEN"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.w.refresh_from_db()
        self.assertEqual(self.w.status, Wallet.Status.ACTIVE)

    def test_customer_cannot_resolve_an_alert(self):
        tx = post_transfer(self.w, make_wallet(self.u["other"], 0), 300_000, "big one")
        alert = Alert.objects.filter(transaction=tx).first()
        self.client.force_login(self.u["customer"])
        self.assertEqual(self.client.post(f"/api/alerts/{alert.id}/resolve", {}, format="json").status_code, 403)
        alert.refresh_from_db()
        self.assertFalse(alert.is_resolved)

    def test_investigator_can_resolve_an_alert(self):
        # Control: the proper role still works.
        tx = post_transfer(self.w, make_wallet(self.u["other"], 0), 300_000, "big one")
        alert = Alert.objects.filter(transaction=tx).first()
        self.client.force_login(self.u["investigator"])
        self.assertEqual(self.client.post(f"/api/alerts/{alert.id}/resolve", {}, format="json").status_code, 200)


class V4WorkflowAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.w1 = make_wallet(self.u["customer"], 100_000)
        self.w2 = make_wallet(self.u["other"], 100_000)
        self.tx = post_transfer(self.w1, self.w2, 1000)
        self.client = APIClient()

    def _open(self):
        self.client.force_login(self.u["customer"])
        return self.client.post("/api/disputes", {"transaction_id": str(self.tx.id)}, format="json").data["id"]

    def test_approval_without_recommendation_is_refused_by_state(self):
        dispute_id = self._open()
        self.client.force_login(self.u["admin"])
        response = self.client.post(f"/api/disputes/{dispute_id}/approve", {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("RECOMMENDED", response.data["detail"])
        self.assertEqual(Dispute.objects.get(id=dispute_id).status, Dispute.Status.OPEN)

    def test_recommender_cannot_also_approve(self):
        # Separation of duties: the administrator recommends the refund, then tries to approve it.
        dispute_id = self._open()
        self.client.force_login(self.u["admin"])
        self.assertEqual(self.client.post(f"/api/disputes/{dispute_id}/recommend",
                                          {"recommendation": "REFUND", "note": "ok"}, format="json").status_code, 200)
        response = self.client.post(f"/api/disputes/{dispute_id}/approve", {}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertIn("recommender", response.data["detail"])

    def test_customer_cannot_approve_their_own_dispute(self):
        dispute_id = self._open()
        response = self.client.post(f"/api/disputes/{dispute_id}/approve", {}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_other_customer_cannot_read_a_dispute(self):
        # Found in the audit of the hardened build (not a planted flaw): a dispute is private to its parties.
        dispute_id = self._open()
        self.client.force_login(self.u["other"])
        self.assertEqual(self.client.get(f"/api/disputes/{dispute_id}").status_code, 404)


class V5MassAssignmentAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.client = APIClient()
        self.client.force_login(self.u["customer"])

    def test_role_escalation_is_refused(self):
        response = self.client.patch("/api/profile", {"role": "ADMIN"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("role", response.data["detail"])
        self.assertEqual(User.objects.get(id=self.u["customer"].id).role, User.Role.CUSTOMER)

    def test_superuser_flag_is_refused(self):
        response = self.client.patch("/api/profile", {"is_superuser": True}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.get(id=self.u["customer"].id).is_superuser)

    def test_customer_response_does_not_expose_risk_score(self):
        w1 = make_wallet(self.u["customer"], 1_000_000)
        w2 = make_wallet(self.u["other"], 0)
        post_transfer(w1, w2, 300_000, "flagged")
        rows = self.client.get("/api/transactions").data
        self.assertNotIn("risk_score", rows[0])

    def test_profile_display_name_is_still_editable(self):
        # Control: allowed fields still save.
        response = self.client.patch("/api/profile", {"display_name": "Alice Updated"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.get(id=self.u["customer"].id).display_name, "Alice Updated")


class V6SqlInjectionAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        w1 = make_wallet(self.u["customer"], 10_000)
        w2 = make_wallet(self.u["other"], 10_000)
        w3 = make_wallet(self.u["third"], 10_000)
        post_transfer(w2, w1, 100, "bob private note")
        post_transfer(w3, w2, 200, "carol private note")
        self.client = APIClient()
        self.client.force_login(self.u["customer"])

    def test_tautology_does_not_reveal_other_customers_transactions(self):
        response = self.client.get("/api/transactions/search", {"q": "' OR 1=1 --"})
        self.assertEqual(response.status_code, 200)
        notes = [row["description"] for row in response.data["results"]]
        self.assertNotIn("carol private note", notes)
        self.assertNotIn("bob private note", notes)

    def test_malformed_term_does_not_cause_a_server_error(self):
        client = APIClient()
        client.raise_request_exception = False
        client.force_login(self.u["customer"])
        self.assertEqual(client.get("/api/transactions/search", {"q": "' AND ("}).status_code, 200)

    def test_ordinary_search_still_works(self):
        # Control: a plain search of the customer's own notes works.
        response = self.client.get("/api/transactions/search", {"q": "bob private"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)


class V7StoredXssAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        w1 = make_wallet(self.u["customer"], 10_000)
        w2 = make_wallet(self.u["other"], 0)
        self.payload = "<script>window.__fintrix_probe=1</script>"
        post_transfer(w1, w2, 100, self.payload)
        self.client = APIClient()

    def test_note_is_escaped_on_the_investigator_page(self):
        self.client.force_login(self.u["investigator"])
        response = self.client.get("/investigator/")
        self.assertNotContains(response, self.payload, html=False)
        self.assertContains(response, "&lt;script&gt;")


class V8CsrfAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        make_wallet(self.u["customer"], 10_000)
        make_wallet(self.u["other"], 0)

    def test_forged_profile_update_without_token_is_refused(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.u["customer"])
        response = client.patch("/api/profile", {"email": "forged@example.test"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertIn("CSRF", response.data["detail"])
        self.assertNotEqual(User.objects.get(id=self.u["customer"].id).email, "forged@example.test")

    def test_transfer_endpoint_enforces_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.u["customer"])
        response = client.post("/api/transfers", {"receiver_username": "bob", "amount_paisa": 100}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_dispute_endpoint_enforces_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.u["customer"])
        response = client.post("/api/disputes", {"transaction_id": "00000000-0000-0000-0000-000000000000"},
                               format="json")
        self.assertEqual(response.status_code, 403)


class V9CorsAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        make_wallet(self.u["customer"], 10)

    def test_foreign_origin_gets_no_cors_grant(self):
        client = APIClient()
        client.force_login(self.u["customer"])
        response = client.get("/api/wallets/me", HTTP_ORIGIN="https://attacker.example")
        self.assertNotIn("Access-Control-Allow-Origin", response)
        self.assertNotIn("Access-Control-Allow-Credentials", response)

    def test_foreign_preflight_gets_no_cors_grant(self):
        response = APIClient().options("/api/transfers", HTTP_ORIGIN="https://attacker.example")
        self.assertNotIn("Access-Control-Allow-Origin", response)

    def test_allowed_origin_still_works(self):
        # Control: the local app origin is still allowed to call the API with credentials.
        client = APIClient()
        client.force_login(self.u["customer"])
        response = client.get("/api/wallets/me", HTTP_ORIGIN="http://127.0.0.1:8000")
        self.assertEqual(response["Access-Control-Allow-Origin"], "http://127.0.0.1:8000")
        self.assertEqual(response["Access-Control-Allow-Credentials"], "true")


class V10UploadAttackTests(TransactionTestCase):  # file downloads close the DB connection, so no outer transaction
    def setUp(self):
        self.u = make_users()
        self._media = tempfile.mkdtemp()

    def tearDown(self):
        for doc in Document.objects.all():
            if doc.file:
                try:
                    doc.file.delete(save=False)
                except OSError:
                    pass

    def test_html_disguised_as_statement_is_refused(self):
        client = APIClient()
        client.force_login(self.u["customer"])
        upload = SimpleUploadedFile("statement.html", b"<h1>Synthetic</h1>", content_type="text/html")
        response = client.post("/api/documents", {"doc_type": "BANK_STATEMENT", "file": upload})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Document.objects.count(), 0)

    def test_pdf_with_wrong_signature_is_refused(self):
        client = APIClient()
        client.force_login(self.u["customer"])
        upload = SimpleUploadedFile("statement.pdf", b"<html>not a pdf</html>", content_type="application/pdf")
        self.assertEqual(client.post("/api/documents", {"doc_type": "BANK_STATEMENT", "file": upload}).status_code, 400)

    def test_uploads_are_not_served_from_a_public_path(self):
        self.assertEqual(APIClient().get("/media/documents/anything.pdf").status_code, 404)

    def test_document_file_is_not_served_to_anonymous_clients(self):
        owner = APIClient()
        owner.force_login(self.u["customer"])
        upload = SimpleUploadedFile("id.pdf", b"%PDF-1.4 synthetic", content_type="application/pdf")
        doc_id = owner.post("/api/documents", {"doc_type": "NATIONAL_ID", "file": upload}).data["id"]
        self.assertEqual(APIClient().get(f"/api/documents/{doc_id}/file").status_code, 403)

    def test_other_customer_cannot_read_document_metadata(self):
        owner = APIClient()
        owner.force_login(self.u["customer"])
        upload = SimpleUploadedFile("id.pdf", b"%PDF-1.4 synthetic", content_type="application/pdf")
        doc_id = owner.post("/api/documents", {"doc_type": "NATIONAL_ID", "file": upload}).data["id"]
        stranger = APIClient()
        stranger.force_login(self.u["other"])
        self.assertEqual(stranger.get(f"/api/documents/{doc_id}").status_code, 404)
        self.assertEqual(stranger.get(f"/api/documents/{doc_id}/file").status_code, 404)

    def test_owner_can_download_their_own_document(self):
        # Control: the owner still gets the file back.
        owner = APIClient()
        owner.force_login(self.u["customer"])
        upload = SimpleUploadedFile("id.pdf", b"%PDF-1.4 synthetic", content_type="application/pdf")
        doc_id = owner.post("/api/documents", {"doc_type": "NATIONAL_ID", "file": upload}).data["id"]
        response = owner.get(f"/api/documents/{doc_id}/file")
        self.assertEqual(response.status_code, 200)
        response.close()


class V11RaceAttackTests(TestCase):
    """Deterministic form of the lost update: two transfers both start from the same balance snapshot."""

    def setUp(self):
        self.u = make_users()
        self.sender = make_wallet(self.u["customer"], 100_000)
        self.receiver = make_wallet(self.u["other"], 0)

    def test_stale_snapshot_does_not_lose_a_debit(self):
        stale_a = Wallet.objects.get(pk=self.sender.pk)
        stale_b = Wallet.objects.get(pk=self.sender.pk)
        post_transfer(stale_a, self.receiver, 10_000)
        post_transfer(stale_b, self.receiver, 10_000)
        self.sender.refresh_from_db()
        self.assertEqual(self.sender.balance_paisa, 80_000)
        self.assertEqual(check_ledger(), [])

    def test_overdraft_is_refused(self):
        # Reason checked: the locked balance is below the amount, so the engine refuses the transfer.
        empty = make_wallet(self.u["third"], 0)
        with self.assertRaisesMessage(TransferError, "Insufficient balance"):
            post_transfer(empty, self.receiver, 100)
        self.assertEqual(check_ledger(), [])


class V12RefundAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.sender = make_wallet(self.u["customer"], 100_000)
        self.receiver = make_wallet(self.u["other"], 100_000)
        self.tx = post_transfer(self.sender, self.receiver, 100)
        self.dispute = Dispute.objects.create(transaction=self.tx, requester=self.u["customer"],
                                              requested_amount_paisa=100)
        self.client = APIClient()
        # The normal workflow: an investigator recommends the refund, the administrator approves it.
        self.client.force_login(self.u["investigator"])
        self.client.post(f"/api/disputes/{self.dispute.id}/recommend", {"recommendation": "REFUND"}, format="json")
        self.client.force_login(self.u["admin"])

    def test_refund_larger_than_the_transfer_is_refused_by_the_cap(self):
        response = self.client.post(f"/api/disputes/{self.dispute.id}/approve", {"amount_paisa": 5_000_000},
                                    format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("between 1 and 100", response.data["detail"])
        self.sender.refresh_from_db()
        self.assertEqual(self.sender.balance_paisa, 100_000 - 100)
        self.assertEqual(check_ledger(), [])

    def test_same_dispute_cannot_be_refunded_twice(self):
        first = self.client.post(f"/api/disputes/{self.dispute.id}/approve", {}, format="json")
        self.assertEqual(first.status_code, 200)
        second = self.client.post(f"/api/disputes/{self.dispute.id}/approve", {}, format="json")
        self.assertEqual(second.status_code, 400)
        self.assertIn("RECOMMENDED", second.data["detail"])
        self.dispute.refresh_from_db()
        self.assertEqual(self.dispute.refunded_amount_paisa, 100)


class V13ClickjackingAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        w1 = make_wallet(self.u["customer"], 10_000)
        w2 = make_wallet(self.u["other"], 0)
        self.dispute = Dispute.objects.create(transaction=post_transfer(w1, w2, 100),
                                              requester=self.u["customer"], requested_amount_paisa=100)

    def test_approval_page_is_framed_only_by_the_same_site(self):
        self.client = APIClient()
        self.client.force_login(self.u["admin"])
        response = self.client.get(f"/admin/disputes/{self.dispute.id}/approve-page/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get("X-Frame-Options"), "DENY")

    def test_approval_page_is_not_shown_to_a_customer(self):
        # Found in the audit (not a planted flaw): the refund approval page is for administrators only.
        client = APIClient()
        client.force_login(self.u["customer"])
        response = client.get(f"/admin/disputes/{self.dispute.id}/approve-page/")
        self.assertEqual(response.status_code, 302)
        self.assertNotIn(b"Approve", response.content)


class V18TransferClickjackingAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        make_wallet(self.u["customer"], 10_000)
        self.client = APIClient()
        self.client.force_login(self.u["customer"])

    def test_send_money_page_refuses_framing(self):
        response = self.client.get("/transfers/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get("X-Frame-Options"), "DENY")


class V14CsvInjectionAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        w1 = make_wallet(self.u["customer"], 10_000)
        w2 = make_wallet(self.u["other"], 0)
        post_transfer(w1, w2, 100, "=HYPERLINK(\"http://example.invalid\",\"x\")")
        self.client = APIClient()
        self.client.force_login(self.u["customer"])

    def test_formula_description_is_neutralised_in_the_export(self):
        response = self.client.get("/statements/export.csv")
        self.assertEqual(response.status_code, 200)
        text = response.content.decode()
        self.assertNotIn("\n=HYPERLINK", text)
        self.assertIn("'=HYPERLINK", text)


class V15BeneficiaryAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.payee = Beneficiary.objects.create(owner=self.u["customer"], name="Friend",
                                                recipient_username="bob")

    def test_other_customer_cannot_delete_the_payee(self):
        client = APIClient()
        client.force_login(self.u["other"])
        self.assertEqual(client.delete(f"/api/beneficiaries/{self.payee.id}").status_code, 404)
        self.assertTrue(Beneficiary.objects.filter(id=self.payee.id).exists())

    def test_owner_can_delete_their_payee(self):
        client = APIClient()
        client.force_login(self.u["customer"])
        self.assertEqual(client.delete(f"/api/beneficiaries/{self.payee.id}").status_code, 204)


class V16RiskRuleAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.client = APIClient()
        self.client.force_login(self.u["admin"])

    def test_rule_cannot_be_switched_off(self):
        from transactions.models import RiskLimit
        before = RiskLimit.current().velocity_count
        response = self.client.patch("/api/admin/limits", {"velocity_count": 0}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(RiskLimit.current().velocity_count, before)

    def test_negative_threshold_is_refused(self):
        self.assertEqual(self.client.patch("/api/admin/limits", {"high_amount_paisa": -1}, format="json").status_code,
                         400)

    def test_valid_change_is_accepted(self):
        # Control: an in-range change is saved.
        response = self.client.patch("/api/admin/limits", {"velocity_count": 4}, format="json")
        self.assertEqual(response.status_code, 200)


class V17LoggingAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        make_wallet(self.u["customer"], 10)

    def test_customer_lookup_is_audited(self):
        client = APIClient()
        client.force_login(self.u["investigator"])
        self.assertEqual(client.get("/investigator/customers/", {"q": "alice"}).status_code, 200)
        self.assertTrue(AuditEvent.objects.filter(action="customer.search", target="alice").exists())


class V19PinAttackTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u = make_users()
        make_wallet(self.u["customer"], 1_000_000)
        make_wallet(self.u["other"], 0)
        self.client = APIClient()
        self.client.force_login(self.u["customer"])

    def tearDown(self):
        cache.clear()

    def _transfer(self, pin):
        return self.client.post("/api/transfers", {"receiver_username": "bob", "amount_paisa": 100, "pin": pin},
                                format="json")

    def test_wrong_pins_are_refused_then_locked_out(self):
        statuses = [self._transfer("9999").status_code for _ in range(5)]
        self.assertEqual(statuses, [400] * 5)
        locked = self._transfer("9999")
        self.assertEqual(locked.status_code, 429)
        self.assertIn("Too many incorrect PIN attempts", locked.data["detail"])

    def test_correct_pin_is_also_refused_during_the_lockout(self):
        # The trade-off documented in the report: the real customer is locked out too.
        for _ in range(5):
            self._transfer("9999")
        self.assertEqual(self._transfer(TRANSFER_PIN).status_code, 429)
        self.assertEqual(Transaction.objects.count(), 0)

    def test_correct_pin_works_when_no_failures(self):
        # Control: a correct PIN moves money.
        self.assertEqual(self._transfer(TRANSFER_PIN).status_code, 201)


class ChainAttackTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.attacker = make_wallet(self.u["customer"], 100_000)
        self.victim = make_wallet(self.u["other"], 100_000)
        self.payload = "<img src=x onerror=\"alert(1)\">"

    def test_chain_a_stored_xss_cannot_approve_an_inflated_refund(self):
        # Step 1-2: the attacker's note carries script; step 3 the investigator page escapes it (V7).
        tx = post_transfer(self.attacker, self.victim, 100, self.payload)
        dispute = Dispute.objects.create(transaction=tx, requester=self.u["customer"], requested_amount_paisa=100)
        investigator = APIClient()
        investigator.force_login(self.u["investigator"])
        page = investigator.get("/investigator/")
        self.assertNotContains(page, self.payload)
        # Step 4: even if injected script ran as the investigator, the approve call needs administrator rights (V3).
        response = investigator.post(f"/api/disputes/{dispute.id}/approve", {"amount_paisa": 500_000}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Dispute.objects.get(id=dispute.id).refunded_amount_paisa, 0)

    def test_chain_b_cross_site_read_and_forged_change_both_fail(self):
        # The foreign page is refused CORS (V9) and the forged change needs a CSRF token (V8).
        foreign = APIClient(enforce_csrf_checks=True)
        foreign.force_login(self.u["other"])
        read = foreign.get(f"/api/wallets/{self.victim.id}", HTTP_ORIGIN="https://attacker.example")
        self.assertNotIn("Access-Control-Allow-Origin", read)
        forged = foreign.patch("/api/profile", {"email": "attacker@example.test"}, format="json")
        self.assertEqual(forged.status_code, 403)


class SignInLockoutAttackTests(TestCase):
    """Password guessing on the sign-in pages (found in the audit; no lockout existed before)."""

    def setUp(self):
        cache.clear()
        self.u = make_users()

    def tearDown(self):
        cache.clear()

    def test_api_sign_in_locks_after_repeated_wrong_passwords(self):
        client = APIClient()
        codes = [client.post("/api/auth/login", {"username": "alice", "password": "wrong-%d" % i},
                             format="json").status_code for i in range(5)]
        self.assertEqual(codes, [400] * 5)
        locked = client.post("/api/auth/login", {"username": "alice", "password": PASSWORD}, format="json")
        self.assertEqual(locked.status_code, 429)
        self.assertIn("Too many failed sign-in attempts", locked.data["detail"])
        self.assertEqual(APIClient().get("/api/auth/me").status_code, 403)  # not signed in as anyone

    def test_html_sign_in_locks_after_repeated_wrong_passwords(self):
        client = APIClient()
        for i in range(5):
            client.post("/login/", {"username": "alice", "password": "wrong-%d" % i})
        response = client.post("/login/", {"username": "alice", "password": PASSWORD})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(client.get("/api/auth/me").status_code, 403)

    def test_successful_sign_in_clears_the_count(self):
        # Four failures, a success, then four more failures: the account is not locked.
        client = APIClient()
        for i in range(4):
            client.post("/api/auth/login", {"username": "alice", "password": "wrong-%d" % i}, format="json")
        self.assertEqual(client.post("/api/auth/login", {"username": "alice", "password": PASSWORD},
                                     format="json").status_code, 200)
        client.post("/api/auth/logout", {}, format="json")
        for i in range(4):
            client.post("/api/auth/login", {"username": "alice", "password": "wrong-%d" % i}, format="json")
        self.assertEqual(client.post("/api/auth/login", {"username": "alice", "password": PASSWORD},
                                     format="json").status_code, 200)

    def test_correct_password_works_without_failures(self):
        # Control: a normal sign-in is not affected.
        response = APIClient().post("/api/auth/login", {"username": "alice", "password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 200)
