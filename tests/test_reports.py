"""Investigator risk reports (printable HTML and CSV) and investigator review of uploaded documents."""
from django.test import Client, TestCase

from core.views import _csv_cell
from documents.models import Document
from investigations.models import Report
from tests.helpers import make_users


class RiskReportDownloadTests(TestCase):
    def setUp(self):
        self.users = make_users()
        self.investigator = Client(HTTP_HOST="127.0.0.1")
        self.investigator.force_login(self.users["investigator"])
        self.admin = Client(HTTP_HOST="127.0.0.1")
        self.admin.force_login(self.users["admin"])
        self.customer = Client(HTTP_HOST="127.0.0.1")
        self.customer.force_login(self.users["customer"])

    def _send_report(self, title="Weekly review"):
        response = self.investigator.post("/investigator/reports/", {"title": title, "notes": "All quiet."})
        self.assertEqual(response.status_code, 302)
        return Report.objects.get(title=title)

    def test_sent_report_stores_item_snapshot(self):
        report = self._send_report()
        self.assertEqual(set(report.snapshot), {"alerts", "flagged_transfers", "disputes", "documents"})
        self.assertEqual(report.open_alerts, len(report.snapshot["alerts"]))

    def test_author_can_download_csv(self):
        report = self._send_report()
        response = self.investigator.get(f"/reports/{report.id}/download/?format=csv")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn(f"fintrix-risk-report-{report.id}.csv", response["Content-Disposition"])
        body = response.content.decode()
        self.assertTrue(body.startswith("Section,Item,Reference"))
        self.assertIn("Weekly review", body)

    def test_admin_can_download_any_report(self):
        report = self._send_report()
        self.assertEqual(self.admin.get(f"/reports/{report.id}/download/").status_code, 200)

    def test_customer_cannot_download(self):
        report = self._send_report()
        response = self.customer.get(f"/reports/{report.id}/download/")
        self.assertEqual(response.status_code, 302)
        self.assertNotEqual(response.get("Content-Type"), "text/csv")

    def test_formula_text_is_neutralised(self):
        self.assertEqual(_csv_cell("=HYPERLINK(1)"), "'=HYPERLINK(1)")
        self.assertEqual(_csv_cell("@sum"), "'@sum")
        self.assertEqual(_csv_cell("plain"), "plain")

    def test_current_risk_report_is_a_printable_html_download(self):
        response = self.investigator.get("/investigator/risk-report/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response["Content-Type"])
        self.assertIn("attachment; filename=\"fintrix-risk-report-", response["Content-Disposition"])
        self.assertContains(response, "Current risk report")
        self.assertContains(response, "Open risk alerts")

    def test_current_risk_report_is_closed_to_customers(self):
        response = self.customer.get("/investigator/risk-report/")
        self.assertEqual(response.status_code, 302)

    def test_sent_report_downloads_as_html_by_default_and_csv_on_request(self):
        report = self._send_report("Html default")
        html = self.investigator.get(f"/reports/{report.id}/download/")
        self.assertIn("text/html", html["Content-Type"])
        self.assertContains(html, "Html default")
        csv_response = self.investigator.get(f"/reports/{report.id}/download/?format=csv")
        self.assertEqual(csv_response["Content-Type"], "text/csv")


class InvestigatorDocumentReviewTests(TestCase):
    def setUp(self):
        self.users = make_users()
        self.investigator = Client(HTTP_HOST="127.0.0.1")
        self.investigator.force_login(self.users["investigator"])
        self.customer = Client(HTTP_HOST="127.0.0.1")
        self.customer.force_login(self.users["customer"])

    def _document(self, name):
        return Document.objects.create(owner=self.users["customer"], doc_type=Document.DocType.NATIONAL_ID,
                                       original_name=name, file=f"documents/{name}")

    def test_investigator_can_open_a_document_with_a_link_to_the_file(self):
        document = self._document("id-card.pdf")
        response = self.investigator.get(f"/investigator/documents/{document.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "id-card.pdf")
        self.assertContains(response, f"/media/documents/id-card.pdf")

    def test_pdf_is_previewed_inline_and_images_as_pictures(self):
        pdf = self._document("statement.pdf")
        image = self._document("passport.png")
        self.assertContains(self.investigator.get(f"/investigator/documents/{pdf.id}/"), "<iframe")
        self.assertContains(self.investigator.get(f"/investigator/documents/{image.id}/"), "<img")

    def test_customer_cannot_open_the_investigator_review_page(self):
        document = self._document("id-card.pdf")
        response = self.customer.get(f"/investigator/documents/{document.id}/")
        self.assertEqual(response.status_code, 302)
