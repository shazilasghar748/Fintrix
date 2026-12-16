from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from .models import User
from wallets.models import Wallet
from transactions.models import Transaction
from investigations.models import Alert

class FINTRIXAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = User.objects.create_user("alice", password="ValidPass#12345", role=User.Role.CUSTOMER)
        self.other = User.objects.create_user("bob", password="ValidPass#12345", role=User.Role.CUSTOMER)
        self.investigator = User.objects.create_user("investigator", password="ValidPass#12345", role=User.Role.INVESTIGATOR)
        self.admin = User.objects.create_user("admin", password="ValidPass#12345", role=User.Role.ADMIN)
        self.w1 = Wallet.objects.create(owner=self.customer, balance_paisa=10000)
        self.w2 = Wallet.objects.create(owner=self.other, balance_paisa=20000)
        self.tx = Transaction.objects.create(sender_wallet=self.w1, receiver_wallet=self.w2, amount_paisa=1000, reference="TEST-REF-1")
        self.alert = Alert.objects.create(transaction=self.tx, title="Test alert", details="Synthetic")

    def test_registration_creates_customer_and_hashes_password(self):
        response = self.client.post("/api/auth/register", {"username":"newuser","email":"n@example.test","password":"NewStrong#Password9"}, format="json")
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username="newuser")
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertNotEqual(user.password, "NewStrong#Password9")
        self.assertTrue(user.check_password("NewStrong#Password9"))

    def test_login_and_logout(self):
        response = self.client.post("/api/auth/login", {"username":"alice","password":"ValidPass#12345"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.wsgi_request.user.is_authenticated)
        response = self.client.post("/api/auth/logout", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 403)

    def test_registration_ignores_submitted_privileged_role(self):
        response = self.client.post("/api/auth/register", {
            "username": "roleattack", "email": "role@example.test",
            "password": "AnotherStrong#123", "role": "ADMIN",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get(username="roleattack").role, User.Role.CUSTOMER)

    def test_profile_requires_authentication_and_returns_current_user(self):
        response = self.client.get("/api/auth/me")
        self.assertEqual(response.status_code, 403)
        self.client.force_authenticate(self.customer)
        response = self.client.get("/api/auth/me")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["username"], self.customer.username)
        self.assertEqual(response.data["role"], User.Role.CUSTOMER)

    def test_customer_cannot_list_all_transactions(self):
        self.client.force_authenticate(self.customer)
        response = self.client.get("/api/transactions")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

    def test_anonymous_wallet_access_is_denied(self):
        response = self.client.get("/api/wallets/me")
        self.assertIn(response.status_code, (401, 403))

    def test_api_login_requires_csrf_token(self):
        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_client.get("/login/")
        response = csrf_client.post("/api/auth/login", {
            "username": "alice", "password": "ValidPass#12345"
        }, format="json")
        self.assertEqual(response.status_code, 403)
        token = csrf_client.cookies["csrftoken"].value
        response = csrf_client.post("/api/auth/login", {
            "username": "alice", "password": "ValidPass#12345"
        }, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)

    def test_password_is_hashed(self):
        self.assertTrue(self.customer.password.startswith("pbkdf2_"))
        self.assertTrue(self.customer.check_password("ValidPass#12345"))

    def test_customer_can_list_own_wallet(self):
        self.client.force_authenticate(self.customer)
        response = self.client.get("/api/wallets/me")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(str(response.data[0]["id"]), str(self.w1.id))

    def test_customer_cannot_read_other_wallet(self):
        self.client.force_authenticate(self.customer)
        response = self.client.get(f"/api/wallets/{self.w2.id}")
        self.assertEqual(response.status_code, 404)

    def test_investigator_can_read_alerts(self):
        self.client.force_authenticate(self.investigator)
        response = self.client.get("/api/alerts")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

    def test_customer_blocked_from_alerts(self):
        self.client.force_authenticate(self.customer)
        response = self.client.get("/api/alerts")
        self.assertEqual(response.status_code, 403)

    def test_admin_can_read_admin_users(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get("/api/admin/users")
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(len(response.data), 4)

    def test_investigator_cannot_read_admin_users(self):
        self.client.force_authenticate(self.investigator)
        self.assertEqual(self.client.get("/api/admin/users").status_code, 403)

    def test_admin_and_investigator_can_read_all_transactions(self):
        for privileged_user in (self.admin, self.investigator):
            self.client.force_authenticate(privileged_user)
            response = self.client.get("/api/transactions")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.data), 1)

    def test_customer_is_redirected_from_investigator_and_admin_dashboards(self):
        self.client.force_login(self.customer)
        response = self.client.get("/investigator/")
        self.assertEqual(response.status_code, 302)
        response = self.client.get("/admin-dashboard/")
        self.assertEqual(response.status_code, 302)

    def test_customer_cannot_retrieve_unrelated_transaction(self):
        unrelated = Transaction.objects.create(
            sender_wallet=self.w2, receiver_wallet=self.w2,
            amount_paisa=500, reference="TEST-REF-OTHER",
        )
        self.client.force_authenticate(self.customer)
        response = self.client.get(f"/api/transactions/{unrelated.id}")
        self.assertEqual(response.status_code, 404)

    def test_html_registration_creates_customer_only(self):
        response = self.client.post("/register/", {
            "username": "htmlnew", "email": "html@example.test",
            "display_name": "HTML New", "password": "StrongHtml#Password2026",
            "role": "ADMIN",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(User.objects.get(username="htmlnew").role, User.Role.CUSTOMER)

    def test_html_login_and_post_logout(self):
        response = self.client.post("/login/", {
            "username": "alice", "password": "ValidPass#12345",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)
        response = self.client.post("/logout/")
        self.assertEqual(response.status_code, 302)
        self.assertIn(self.client.get("/api/auth/me").status_code, (401, 403))

    def test_role_dashboard_access(self):
        self.client.force_login(self.investigator)
        self.assertEqual(self.client.get("/investigator/").status_code, 200)
        self.assertEqual(self.client.get("/admin-dashboard/").status_code, 302)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/admin-dashboard/").status_code, 200)
        self.assertEqual(self.client.get("/investigator/").status_code, 302)

    def test_transaction_api_includes_display_names(self):
        self.customer.display_name = "Alice Example"
        self.customer.save(update_fields=["display_name"])
        self.other.display_name = "Bob Example"
        self.other.save(update_fields=["display_name"])
        self.client.force_authenticate(self.customer)
        response = self.client.get("/api/transactions")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["sender_name"], "Alice Example")
        self.assertEqual(response.data[0]["receiver_name"], "Bob Example")

    def test_model_relationships(self):
        self.assertEqual(self.w1.owner, self.customer)
        self.assertEqual(self.tx.sender_wallet, self.w1)
        self.assertEqual(self.tx.receiver_wallet, self.w2)
        self.assertEqual(self.alert.transaction, self.tx)


class DemoSeedTests(TestCase):
    def test_seed_command_creates_named_demo_people_and_synthetic_activity(self):
        from django.core.management import call_command
        call_command("seed_demo", verbosity=0)
        expected = {
            "shazil": User.Role.CUSTOMER,
            "umamah": User.Role.CUSTOMER,
            "rayyan": User.Role.CUSTOMER,
            "areeba": User.Role.INVESTIGATOR,
            "hamza": User.Role.ADMIN,
        }
        for username, role in expected.items():
            person = User.objects.get(username=username)
            self.assertEqual(person.role, role)
            self.assertTrue(person.display_name)
            self.assertTrue(person.check_password("FintrixDemo!2026"))
        self.assertEqual(Wallet.objects.filter(owner__username__in=["shazil", "umamah", "rayyan"]).count(), 3)
        self.assertGreaterEqual(Transaction.objects.filter(reference__startswith="FTX-DEMO-").count(), 6)
        self.assertTrue(Alert.objects.filter(transaction__reference="FTX-DEMO-1004").exists())
