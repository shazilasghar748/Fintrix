"""Normal-functionality coverage: every page and API route of the hardened build is exercised by the role that
should use it, and refused to the roles that should not. These checks guard against a hardening change that
breaks an ordinary feature.
"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from accounts.models import User
from audit.models import AuditEvent
from beneficiaries.models import Beneficiary
from disputes.models import Dispute
from documents.models import Document
from investigations.models import Alert, Report
from transactions.models import RiskLimit
from transactions.services import post_transfer
from wallets.models import Wallet

from .helpers import PASSWORD, TRANSFER_PIN, make_users, make_wallet


class PublicPagesTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_landing_login_and_register_pages_load_anonymously(self):
        for path in ("/", "/login/", "/register/"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_register_creates_a_customer_and_can_sign_in(self):
        response = self.client.post("/api/auth/register", {
            "username": "dave", "email": "dave@example.test", "display_name": "Dave", "password": "Dave#Passphrase99",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get(username="dave").role, User.Role.CUSTOMER)
        login = self.client.post("/api/auth/login", {"username": "dave", "password": "Dave#Passphrase99"},
                                 format="json")
        self.assertEqual(login.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").data["username"], "dave")

    def test_weak_password_is_refused_at_registration(self):
        response = self.client.post("/api/auth/register", {"username": "eve", "password": "short"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username="eve").exists())

    def test_sign_in_page_loads_for_a_signed_in_user(self):
        u = make_users()
        make_wallet(u["customer"], 10)
        client = APIClient()
        client.force_login(u["customer"])
        self.assertEqual(client.get("/login/").status_code, 200)

    def test_logout_page_ends_the_session(self):
        u = make_users()
        client = APIClient()
        client.force_login(u["customer"])
        self.assertEqual(client.post("/logout/").status_code, 302)
        self.assertEqual(client.get("/api/auth/me").status_code, 403)


class CustomerFeatureTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.w1 = make_wallet(self.u["customer"], 1_000_000)
        self.w2 = make_wallet(self.u["other"], 500_000)
        self.tx = post_transfer(self.w2, self.w1, 2500, "Rent share")
        self.client = APIClient()
        self.client.force_login(self.u["customer"])

    def test_customer_pages_load(self):
        for path in ("/dashboard/", "/profile/", "/transfers/", "/disputes/", "/documents/", "/statements/",
                     "/beneficiaries/"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_customer_wallets_and_transactions(self):
        wallets = self.client.get("/api/wallets/me").data
        self.assertEqual(len(wallets), 1)
        self.assertEqual(self.client.get(f"/api/wallets/{self.w1.id}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/transactions/{self.tx.id}").status_code, 200)
        self.assertEqual(len(self.client.get("/api/transactions").data), 1)

    def test_statement_export_is_csv(self):
        response = self.client.get("/statements/export.csv")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("Rent share", response.content.decode())

    def test_profile_update_of_allowed_fields(self):
        response = self.client.patch("/api/profile", {"display_name": "Alice A.", "email": "a@example.test"},
                                     format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["display_name"], "Alice A.")

    def test_transfer_form_page_and_send_money_flow(self):
        self.assertEqual(self.client.get("/transfers/").status_code, 200)
        response = self.client.post("/api/transfers", {"receiver_username": "bob", "amount_paisa": 1000,
                                                       "description": "Lunch", "pin": TRANSFER_PIN}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "COMPLETED")

    def test_transfer_with_rupee_amount_from_the_form(self):
        response = self.client.post("/api/transfers", {"receiver_username": "bob", "amount_pkr": "12.50",
                                                       "pin": TRANSFER_PIN}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["amount_paisa"], 1250)

    def test_beneficiary_add_list_and_remove(self):
        added = self.client.post("/api/beneficiaries", {"name": "Bob", "recipient_username": "bob"}, format="json")
        self.assertEqual(added.status_code, 201)
        self.assertEqual(len(self.client.get("/api/beneficiaries").data), 1)
        self.assertEqual(self.client.delete(f"/api/beneficiaries/{added.data['id']}").status_code, 204)
        self.assertFalse(Beneficiary.objects.filter(owner=self.u["customer"]).exists())

    def test_dispute_open_and_read_by_requester(self):
        own = post_transfer(self.w1, self.w2, 700, "Paid twice")  # a transfer alice sent, so she may dispute it
        response = self.client.post("/api/disputes", {"transaction_id": str(own.id), "reason": "Paid twice"},
                                    format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "OPEN")
        self.assertEqual(self.client.get(f"/api/disputes/{response.data['id']}").status_code, 200)

    def test_customer_cannot_reach_investigator_or_admin_pages(self):
        for path in ("/investigator/", "/investigator/alerts/", "/admin-dashboard/", "/admin/users/",
                     "/admin/limits/", "/admin/audit/"):
            self.assertEqual(self.client.get(path).status_code, 302, path)


class DocumentFeatureTests(TransactionTestCase):
    """Uploads and downloads. A streamed download closes the DB connection, so this class is not a TestCase."""

    def setUp(self):
        self.u = make_users()
        self.client = APIClient()
        self.client.force_login(self.u["customer"])
    def test_document_upload_pdf_and_read_back(self):
        upload = SimpleUploadedFile("statement.pdf", b"%PDF-1.4 synthetic", content_type="application/pdf")
        response = self.client.post("/api/documents", {"doc_type": "BANK_STATEMENT", "file": upload})
        self.assertEqual(response.status_code, 201)
        doc_id = response.data["id"]
        self.assertEqual(response.data["file_url"], f"/api/documents/{doc_id}/file")
        self.assertEqual(self.client.get(f"/api/documents/{doc_id}").status_code, 200)
        served = self.client.get(f"/api/documents/{doc_id}/file")
        self.assertEqual(served.status_code, 200)
        self.assertEqual(served["X-Content-Type-Options"], "nosniff")
        served.close()
        for doc in Document.objects.all():
            if doc.file:
                try:
                    doc.file.delete(save=False)
                except OSError:
                    pass


class InvestigatorFeatureTests(TestCase):
    def setUp(self):
        self.u = make_users()
        w1 = make_wallet(self.u["customer"], 1_000_000)
        w2 = make_wallet(self.u["other"], 0)
        self.tx = post_transfer(w1, w2, 300_000, "Large transfer")  # flagged, creates an alert
        self.dispute = Dispute.objects.create(transaction=self.tx, requester=self.u["customer"],
                                              requested_amount_paisa=300_000)
        self.client = APIClient()
        self.client.force_login(self.u["investigator"])

    def test_investigator_pages_load(self):
        for path in ("/investigator/", "/investigator/alerts/", "/investigator/disputes/",
                     "/investigator/documents/", "/investigator/reports/", "/investigator/risk-report/",
                     "/investigator/customers/?q=alice"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_alert_list_and_resolve(self):
        alert = Alert.objects.filter(transaction=self.tx).first()
        self.assertEqual(self.client.get("/api/alerts").status_code, 200)
        self.assertEqual(self.client.post(f"/api/alerts/{alert.id}/resolve", {}, format="json").status_code, 200)
        alert.refresh_from_db()
        self.assertTrue(alert.is_resolved)

    def test_investigator_sends_a_report_to_administrators(self):
        response = self.client.post("/investigator/reports/", {"title": "Weekly review", "notes": "Looks fine"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Report.objects.filter(title="Weekly review").exists())

    def test_investigator_can_recommend_a_dispute(self):
        response = self.client.post(f"/api/disputes/{self.dispute.id}/recommend",
                                    {"recommendation": "REFUND", "note": "Checked history"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "RECOMMENDED")

    def test_investigator_reads_the_audit_trail(self):
        self.assertEqual(self.client.get("/api/audit").status_code, 200)

    def test_investigator_cannot_change_risk_rules_or_roles(self):
        self.assertEqual(self.client.patch("/api/admin/limits", {"velocity_count": 3}, format="json").status_code, 403)
        self.assertEqual(self.client.patch(f"/api/admin/users/{self.u['other'].id}", {"role": "ADMIN"},
                                           format="json").status_code, 403)


class AdministratorFeatureTests(TestCase):
    def setUp(self):
        self.u = make_users()
        self.w = make_wallet(self.u["customer"], 10_000)
        self.client = APIClient()
        self.client.force_login(self.u["admin"])

    def test_admin_pages_load(self):
        for path in ("/admin-dashboard/", "/admin/users/", "/admin/wallets/", "/admin/disputes/",
                     "/admin/alerts/", "/admin/reports/", "/admin/audit/", "/admin/limits/"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_admin_lists_and_updates_users(self):
        self.assertEqual(len(self.client.get("/api/admin/users").data), User.objects.count())
        response = self.client.patch(f"/api/admin/users/{self.u['other'].id}", {"is_active": False}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.get(id=self.u["other"].id).is_active)

    def test_admin_freezes_and_restores_a_wallet(self):
        self.assertEqual(self.client.post(f"/api/admin/wallets/{self.w.id}/freeze", {"status": "FROZEN"},
                                          format="json").status_code, 200)
        self.assertEqual(self.client.post(f"/api/admin/wallets/{self.w.id}/freeze", {"status": "ACTIVE"},
                                          format="json").status_code, 200)
        self.w.refresh_from_db()
        self.assertEqual(self.w.status, Wallet.Status.ACTIVE)

    def test_admin_reads_and_changes_risk_rules(self):
        self.assertEqual(self.client.get("/api/admin/limits").status_code, 200)
        self.assertEqual(self.client.patch("/api/admin/limits", {"velocity_count": 5}, format="json").status_code, 200)
        self.assertEqual(RiskLimit.current().velocity_count, 5)

    def test_admin_approval_page_is_available(self):
        dispute = Dispute.objects.create(transaction=post_transfer(self.w, make_wallet(self.u["other"], 0), 100),
                                         requester=self.u["customer"], requested_amount_paisa=100)
        response = self.client.get(f"/admin/disputes/{dispute.id}/approve-page/")
        self.assertEqual(response.status_code, 200)

    def test_admin_downloads_a_report_as_csv(self):
        report = Report.objects.create(author=self.u["investigator"], title="Review", notes="ok", snapshot={})
        response = self.client.get(f"/reports/{report.id}/download/?format=csv")
        self.assertEqual(response.status_code, 200)

    def test_admin_session_audit_contains_sign_in(self):
        self.client.post("/api/auth/login", {"username": "admin", "password": PASSWORD}, format="json")
        self.assertTrue(AuditEvent.objects.filter(action="auth.login").exists())
