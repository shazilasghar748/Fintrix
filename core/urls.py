from django.urls import path
from . import views

urlpatterns = [
    # public and shared
    path("", views.landing, name="landing"),
    path("login/", views.login_page, name="login"),
    path("register/", views.register_page, name="register"),
    path("logout/", views.logout_page, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("profile/", views.profile_page, name="profile"),
    # customer
    path("transfers/", views.transfers_page, name="transfers"),
    path("disputes/", views.disputes_page, name="disputes"),
    path("documents/", views.documents_page, name="documents"),
    path("statements/", views.statements_page, name="statements"),
    path("statements/export.csv", views.statements_export, name="statements-export"),
    path("beneficiaries/", views.beneficiaries_page, name="beneficiaries"),
    # investigator
    path("investigator/", views.investigator_dashboard, name="investigator-dashboard"),
    path("investigator/alerts/", views.investigator_alerts, name="investigator-alerts"),
    path("investigator/disputes/", views.investigator_disputes, name="investigator-disputes"),
    path("investigator/documents/", views.investigator_documents, name="investigator-documents"),
    path("investigator/reports/", views.investigator_reports, name="investigator-reports"),
    path("investigator/risk-report/", views.investigator_risk_report, name="investigator-risk-report"),
    path("investigator/documents/<int:id>/", views.investigator_document, name="investigator-document"),
    path("investigator/customers/", views.investigator_customers, name="investigator-customers"),
    # administrator
    path("admin-dashboard/", views.admin_dashboard, name="admin-dashboard"),
    path("admin/users/", views.admin_users, name="admin-users"),
    path("admin/wallets/", views.admin_wallets, name="admin-wallets"),
    path("admin/disputes/", views.admin_disputes, name="admin-disputes"),
    path("admin/disputes/<int:id>/approve-page/", views.approve_page, name="approve-page"),
    path("admin/alerts/", views.admin_alerts, name="admin-alerts"),
    path("admin/reports/", views.admin_reports, name="admin-reports"),
    path("reports/<int:id>/download/", views.report_download, name="report-download"),
    path("admin/audit/", views.admin_audit, name="admin-audit"),
    path("admin/limits/", views.admin_limits, name="admin-limits"),
]
