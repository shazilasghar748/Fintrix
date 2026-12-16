import csv
from datetime import datetime

from django.contrib import messages
from django.contrib.auth import authenticate
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User
from accounts.serializers import RegisterSerializer
from accounts.session import sign_in, sign_out
from accounts.throttle import LOCKED_MESSAGE, clear_user, is_locked, record_failure
from audit.models import AuditEvent
from audit.services import record
from beneficiaries.models import Beneficiary
from disputes.models import Dispute
from documents.models import Document
from investigations.models import Alert, Report
from transactions.models import RiskLimit, Transaction
from wallets.models import Wallet


# ---------- role guards -------------------------------------------------------------------------------

def _is_investigator(user):
    return user.role == User.Role.INVESTIGATOR or user.is_superuser


def _is_admin(user):
    return user.role == User.Role.ADMIN or user.is_superuser


def _is_customer(user):
    return user.role == User.Role.CUSTOMER


# ---------- public and shared pages ------------------------------------------------------------------

def landing(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "core/landing.html")


def login_page(request):
    if request.method == "POST":
        username = request.POST.get("username", "")
        ip = request.META.get("REMOTE_ADDR")
        # Hardened: repeated failed sign-ins are limited per username and per client address.
        if is_locked(username, ip):
            messages.error(request, LOCKED_MESSAGE)
            return render(request, "core/login.html", status=429)
        user = authenticate(request, username=username, password=request.POST.get("password", ""))
        if user and user.is_active:
            clear_user(username)
            sign_in(request, user)  # VULN-V1 (see accounts/session.py)
            record(user, "auth.login", user.username, "HTML sign-in", request)
            return redirect("dashboard")
        record_failure(username, ip)
        messages.error(request, "We could not sign you in with those details. Please try again.")
    return render(request, "core/login.html")


def register_page(request):
    if request.method == "POST":
        data = {"username": request.POST.get("username", ""), "email": request.POST.get("email", ""),
                "display_name": request.POST.get("display_name", ""), "password": request.POST.get("password", "")}
        serializer = RegisterSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            messages.success(request, "Your account has been created. You can now sign in.")
            return redirect("login")
        for field, errors in serializer.errors.items():
            for error in errors:
                messages.error(request, f"{field}: {error}")
    return render(request, "core/register.html")


@login_required
def dashboard(request):
    user = request.user
    if user.role == User.Role.INVESTIGATOR:
        return redirect("investigator-dashboard")
    if user.role == User.Role.ADMIN or user.is_superuser:
        return redirect("admin-dashboard")
    wallets = Wallet.objects.filter(owner=user).order_by("-created_at")
    txs = Transaction.objects.filter(Q(sender_wallet__owner=user) | Q(receiver_wallet__owner=user)).select_related(
        "sender_wallet__owner", "receiver_wallet__owner").distinct().order_by("-created_at")
    now = timezone.localtime()
    return render(request, "core/customer_dashboard.html", {
        "wallets": wallets,
        "transactions": txs[:8],
        "completed_count": txs.filter(status=Transaction.Status.COMPLETED).count(),
        "greeting": "Good morning" if now.hour < 12 else "Good afternoon" if now.hour < 18 else "Good evening",
    })


@login_required
def profile_page(request):
    wallets = Wallet.objects.filter(owner=request.user).order_by("-created_at")
    return render(request, "accounts/profile.html", {"wallets": wallets})


@login_required
# Hardened (V13): no frame exemption, so X-Frame-Options: DENY applies.
def approve_page(request, id):
    """Refund approval page, opened by an administrator from the disputes list."""
    # Hardened (broken function-level authorization, found in the audit): administrators only.
    if not _is_admin(request.user):
        return redirect("dashboard")
    dispute = get_object_or_404(Dispute.objects.select_related("transaction", "requester"), pk=id)
    return render(request, "core/approve_page.html", {"dispute": dispute})


@require_POST
@login_required
def logout_page(request):
    return sign_out(request, redirect("landing"))  # VULN-V1 (see accounts/session.py)


# ---------- customer modules --------------------------------------------------------------------------

def _customer_or_redirect(request):
    if not _is_customer(request.user):
        return redirect("dashboard")
    return None


@login_required
# Hardened (V18): no frame exemption, so the Send money page cannot be framed.
def transfers_page(request):
    denied = _customer_or_redirect(request)
    if denied:
        return denied
    sent_and_received = Transaction.objects.filter(
        Q(sender_wallet__owner=request.user) | Q(receiver_wallet__owner=request.user)).select_related(
        "sender_wallet__owner", "receiver_wallet__owner").order_by("-created_at")[:25]
    return render(request, "core/transfers.html", {"transactions": sent_and_received})


@login_required
def disputes_page(request):
    denied = _customer_or_redirect(request)
    if denied:
        return denied
    sent = Transaction.objects.filter(sender_wallet__owner=request.user).order_by("-created_at")[:50]
    mine = Dispute.objects.filter(requester=request.user).select_related("transaction").order_by("-created_at")
    return render(request, "core/disputes.html", {"sent": sent, "disputes": mine})


@login_required
def documents_page(request):
    denied = _customer_or_redirect(request)
    if denied:
        return denied
    documents = Document.objects.filter(owner=request.user).order_by("-created_at")
    return render(request, "core/documents.html", {"documents": documents,
                                                  "doc_types": Document.DocType.choices})


def _statement_rows(request):
    """Transactions the customer sent or received, optionally limited by an inclusive YYYY-MM-DD range."""
    rows = Transaction.objects.filter(
        Q(sender_wallet__owner=request.user) | Q(receiver_wallet__owner=request.user)).select_related(
        "sender_wallet__owner", "receiver_wallet__owner").order_by("-created_at")
    try:
        if request.GET.get("from"):
            rows = rows.filter(created_at__date__gte=datetime.strptime(request.GET["from"], "%Y-%m-%d").date())
        if request.GET.get("to"):
            rows = rows.filter(created_at__date__lte=datetime.strptime(request.GET["to"], "%Y-%m-%d").date())
    except ValueError:
        pass  # an unreadable date is ignored and the full history is shown
    return rows


@login_required
def statements_page(request):
    denied = _customer_or_redirect(request)
    if denied:
        return denied
    rows = _statement_rows(request)
    return render(request, "core/statements.html", {
        "rows": rows[:200], "date_from": request.GET.get("from", ""), "date_to": request.GET.get("to", ""),
    })


def _csv_safe(value):
    # Hardened (V14): a cell that starts with a formula character is stored as text, not as a formula.
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@login_required
def statements_export(request):
    denied = _customer_or_redirect(request)
    if denied:
        return denied
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="fintrix-statement.csv"'
    writer = csv.writer(response)
    writer.writerow(["Date", "Reference", "Direction", "Counterparty", "Amount (PKR)", "Status", "Description"])
    for tx in _statement_rows(request):
        sent = tx.sender_wallet.owner_id == request.user.id
        counterparty = tx.receiver_wallet.owner.username if sent else tx.sender_wallet.owner.username
        # VULN-V14 (CSV injection): the description is written exactly as the sender typed it. A description
        # that starts with = + - or @ is run as a formula when the statement is opened in a spreadsheet.
        # The secure version prefixes such cells with an apostrophe before writing them.
        writer.writerow([
            tx.created_at.strftime("%Y-%m-%d %H:%M"), tx.reference, "Debit" if sent else "Credit", counterparty,
            f"{tx.amount_paisa / 100:.2f}", tx.get_status_display(), _csv_safe(tx.description),
        ])
    return response


@login_required
def beneficiaries_page(request):
    denied = _customer_or_redirect(request)
    if denied:
        return denied
    saved = Beneficiary.objects.filter(owner=request.user)
    return render(request, "core/beneficiaries.html", {"saved": saved})


# ---------- investigator modules ----------------------------------------------------------------------

@login_required
def investigator_dashboard(request):
    if not _is_investigator(request.user):
        return redirect("dashboard")
    # VULN-V7 (stored XSS): transaction notes are customer-controlled and rendered without escaping in
    # templates/core/investigator_dashboard.html.
    return render(request, "core/investigator_dashboard.html", {
        "open_alert_count": Alert.objects.filter(is_resolved=False).count(),
        "high_alert_count": Alert.objects.filter(is_resolved=False, severity=Alert.Severity.HIGH).count(),
        "open_dispute_count": Dispute.objects.filter(status__in=[Dispute.Status.OPEN, Dispute.Status.RECOMMENDED]).count(),
        "pending_document_count": Document.objects.filter(status=Document.Status.PENDING).count(),
        "notes": Transaction.objects.select_related("sender_wallet__owner", "receiver_wallet__owner")
                                     .order_by("-created_at")[:30],
    })


@login_required
def investigator_alerts(request):
    if not _is_investigator(request.user):
        return redirect("dashboard")
    alerts = Alert.objects.select_related("transaction").order_by("is_resolved", "-created_at")[:100]
    return render(request, "core/investigator_alerts.html", {"alerts": alerts})


@login_required
def investigator_disputes(request):
    if not _is_investigator(request.user):
        return redirect("dashboard")
    disputes = Dispute.objects.select_related("transaction", "requester").order_by("-created_at")[:100]
    return render(request, "core/investigator_disputes.html", {"disputes": disputes})


@login_required
def investigator_documents(request):
    if not _is_investigator(request.user):
        return redirect("dashboard")
    documents = Document.objects.select_related("owner").order_by("-created_at")[:100]
    return render(request, "core/investigator_documents.html", {"documents": documents})


def _risk_snapshot():
    """The items behind the risk counts, copied into plain values so they stay the same after the report is sent."""
    alerts = list(Alert.objects.filter(is_resolved=False).select_related("transaction").order_by("-created_at"))
    flagged = list(Transaction.objects.filter(status=Transaction.Status.FLAGGED)
                   .select_related("sender_wallet__owner", "receiver_wallet__owner").order_by("-created_at"))
    disputes = list(Dispute.objects.filter(status__in=[Dispute.Status.OPEN, Dispute.Status.RECOMMENDED])
                    .select_related("transaction", "requester").order_by("-created_at"))
    documents = list(Document.objects.filter(status=Document.Status.PENDING).select_related("owner")
                     .order_by("-created_at"))
    def stamp(moment):
        return timezone.localtime(moment).strftime("%Y-%m-%d %H:%M")

    return {
        "alerts": [{"reference": a.transaction.reference, "title": a.title, "details": a.details,
                    "severity": a.get_severity_display(), "recorded": stamp(a.created_at)} for a in alerts],
        "flagged_transfers": [{"reference": t.reference, "from": t.sender_wallet.owner.username,
                               "to": t.receiver_wallet.owner.username, "amount_paisa": t.amount_paisa,
                               "description": t.description, "recorded": stamp(t.created_at)} for t in flagged],
        "disputes": [{"reference": d.transaction.reference, "requester": d.requester.username,
                      "amount_paisa": d.transaction.amount_paisa, "status": d.get_status_display(),
                      "reason": d.reason, "recorded": stamp(d.created_at)} for d in disputes],
        "documents": [{"owner": d.owner.username, "doc_type": d.get_doc_type_display(),
                       "file_name": d.original_name, "recorded": stamp(d.created_at)} for d in documents],
    }


@login_required
def investigator_reports(request):
    if not _is_investigator(request.user):
        return redirect("dashboard")
    if request.method == "POST":
        title = (request.POST.get("title") or "").strip()[:120] or "Review report"
        notes = (request.POST.get("notes") or "").strip()[:4000]
        snapshot = _risk_snapshot()
        report = Report.objects.create(
            author=request.user, title=title, notes=notes, snapshot=snapshot,
            open_alerts=len(snapshot["alerts"]),
            high_alerts=sum(1 for a in snapshot["alerts"] if a["severity"] == Alert.Severity.HIGH.label),
            open_disputes=len(snapshot["disputes"]),
            pending_documents=len(snapshot["documents"]),
            flagged_transfers=len(snapshot["flagged_transfers"]),
        )
        record(request.user, "report.send", report.title, f"report {report.id} sent to administrators", request)
        messages.success(request, "Report sent to the administrators.")
        return redirect("investigator-reports")
    mine = Report.objects.filter(author=request.user)[:50]
    return render(request, "core/investigator_reports.html", {"reports": mine})


@login_required
def investigator_customers(request):
    if not _is_investigator(request.user):
        return redirect("dashboard")
    query = (request.GET.get("q") or "").strip()[:80]
    customers = User.objects.filter(role=User.Role.CUSTOMER)
    if query:
        customers = customers.filter(Q(username__icontains=query) | Q(display_name__icontains=query)
                                     | Q(email__icontains=query))
    # VULN-V17 (insufficient logging): a customer lookup, which shows personal details and balances, is not
    # written to the audit log. The secure version records each search with its query and the investigator.
    rows = [{"customer": c, "wallets": Wallet.objects.filter(owner=c)} for c in customers.order_by("username")[:50]]
    # Hardened (V17): each customer search is written to the audit log with the query and the investigator.
    record(request.user, "customer.search", query or "(all customers)", f"{len(rows)} customer(s) shown", request)
    return render(request, "core/investigator_customers.html", {"rows": rows, "query": query})


# ---------- administrator modules ---------------------------------------------------------------------

@login_required
def admin_dashboard(request):
    if not _is_admin(request.user):
        return redirect("dashboard")
    return render(request, "core/admin_dashboard.html", {
        "user_count": User.objects.count(),
        "active_user_count": User.objects.filter(is_active=True).count(),
        "open_dispute_count": Dispute.objects.filter(status__in=[Dispute.Status.OPEN, Dispute.Status.RECOMMENDED]).count(),
        "open_alert_count": Alert.objects.filter(is_resolved=False).count(),
        "frozen_wallet_count": Wallet.objects.filter(status=Wallet.Status.FROZEN).count(),
        "report_count": Report.objects.count(),
        "recent_audit": AuditEvent.objects.all()[:10],
    })


@login_required
def admin_users(request):
    if not _is_admin(request.user):
        return redirect("dashboard")
    return render(request, "core/admin_users.html", {
        "users": User.objects.all().order_by("id"),
        "role_choices": User.Role.choices,
    })


@login_required
def admin_wallets(request):
    if not _is_admin(request.user):
        return redirect("dashboard")
    return render(request, "core/admin_wallets.html", {
        "wallets": Wallet.objects.select_related("owner").order_by("owner__username"),
        "status_choices": Wallet.Status.choices,
    })


@login_required
def admin_disputes(request):
    if not _is_admin(request.user):
        return redirect("dashboard")
    disputes = Dispute.objects.select_related("transaction", "requester").order_by("-created_at")[:100]
    return render(request, "core/admin_disputes.html", {"disputes": disputes})


@login_required
def admin_alerts(request):
    if not _is_admin(request.user):
        return redirect("dashboard")
    alerts = Alert.objects.select_related("transaction").order_by("is_resolved", "-created_at")[:100]
    return render(request, "core/admin_alerts.html", {"alerts": alerts})


@login_required
def admin_reports(request):
    if not _is_admin(request.user):
        return redirect("dashboard")
    reports = Report.objects.select_related("author").order_by("-created_at")[:100]
    return render(request, "core/admin_reports.html", {"reports": reports})


def _csv_cell(value):
    """Text that starts with = + - or @ is prefixed so a spreadsheet shows it as text, not as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def _counts_from_snapshot(snapshot):
    alerts = snapshot.get("alerts", [])
    return {
        "open_alerts": len(alerts),
        "high_alerts": sum(1 for a in alerts if a["severity"] == Alert.Severity.HIGH.label),
        "open_disputes": len(snapshot.get("disputes", [])),
        "pending_documents": len(snapshot.get("documents", [])),
        "flagged_transfers": len(snapshot.get("flagged_transfers", [])),
    }


def _risk_report_html(request, *, title, author, notes, when, snapshot, counts, live, filename):
    """A printable risk report. Django escapes every value, so customer-typed text is shown as plain text."""
    response = render(request, "core/risk_report.html", {
        "title": title, "author": author, "notes": notes, "when": when, "snapshot": snapshot,
        "counts": counts, "live": live, "has_snapshot": bool(snapshot),
    })
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@login_required
def investigator_risk_report(request):
    """The current risk report, built from the figures as they are now (not yet sent to administrators)."""
    if not (_is_investigator(request.user) or _is_admin(request.user)):
        return redirect("dashboard")
    snapshot = _risk_snapshot()
    now = timezone.localtime()
    return _risk_report_html(
        request, title="Current risk report", author=request.user.username, notes="", when=now,
        snapshot=snapshot, counts=_counts_from_snapshot(snapshot), live=True,
        filename=f"fintrix-risk-report-{now:%Y%m%d-%H%M}.html")


@login_required
def investigator_document(request, id):
    """Lets an investigator open an uploaded file, check it, and approve or reject it."""
    if not _is_investigator(request.user):
        return redirect("dashboard")
    document = get_object_or_404(Document.objects.select_related("owner", "reviewed_by"), pk=id)
    name = document.original_name.lower()
    if name.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
        preview = "image"
    elif name.endswith(".pdf"):
        preview = "pdf"
    else:
        preview = ""  # other types are not shown inline; the investigator opens them in a new tab
    return render(request, "core/investigator_document.html", {"document": document, "preview": preview})


@login_required
def report_download(request, id):
    report = get_object_or_404(Report.objects.select_related("author"), pk=id)
    if report.author_id != request.user.id and not _is_admin(request.user):
        return redirect("dashboard")
    snapshot = report.snapshot or {}
    if request.GET.get("format") != "csv":
        return _risk_report_html(
            request, title=report.title, author=report.author.username, notes=report.notes,
            when=timezone.localtime(report.created_at), snapshot=snapshot, live=False,
            counts={"open_alerts": report.open_alerts, "high_alerts": report.high_alerts,
                    "open_disputes": report.open_disputes, "pending_documents": report.pending_documents,
                    "flagged_transfers": report.flagged_transfers},
            filename=f"fintrix-risk-report-{report.id}.html")
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="fintrix-risk-report-{report.id}.csv"'
    writer = csv.writer(response)
    writer.writerow(["Section", "Item", "Reference", "Party", "Amount (PKR)", "Status", "Details", "Recorded"])
    sent = timezone.localtime(report.created_at).strftime("%d %b %Y %H:%M")
    writer.writerow(["Summary", "Report", "", report.author.username, "", "", _csv_cell(report.title), sent])
    writer.writerow(["Summary", "Notes", "", "", "", "", _csv_cell(report.notes), sent])
    for label, count in [("Open alerts", report.open_alerts), ("High alerts", report.high_alerts),
                         ("Open disputes", report.open_disputes), ("Pending documents", report.pending_documents),
                         ("Flagged transfers", report.flagged_transfers)]:
        writer.writerow(["Summary", label, "", "", "", "", count, sent])
    if not snapshot:
        writer.writerow(["Note", "No item list", "", "", "", "",
                         "This report was sent before item lists were recorded.", ""])
    for item in snapshot.get("alerts", []):
        writer.writerow(["Alert", _csv_cell(item["title"]), _csv_cell(item["reference"]), "",
                         "", _csv_cell(item["severity"]), _csv_cell(item["details"]), item["recorded"]])
    for item in snapshot.get("flagged_transfers", []):
        writer.writerow(["Flagged transfer", _csv_cell(item["description"]), _csv_cell(item["reference"]),
                         _csv_cell(f'{item["from"]} to {item["to"]}'), f'{item["amount_paisa"] / 100:.2f}',
                         "Flagged", "", item["recorded"]])
    for item in snapshot.get("disputes", []):
        writer.writerow(["Dispute", _csv_cell(item["reason"]), _csv_cell(item["reference"]),
                         _csv_cell(item["requester"]), f'{item["amount_paisa"] / 100:.2f}',
                         _csv_cell(item["status"]), "", item["recorded"]])
    for item in snapshot.get("documents", []):
        writer.writerow(["Document", _csv_cell(item["file_name"]), "", _csv_cell(item["owner"]), "",
                         "Pending", _csv_cell(item["doc_type"]), item["recorded"]])
    return response


@login_required
def admin_audit(request):
    if not _is_admin(request.user):
        return redirect("dashboard")
    return render(request, "core/admin_audit.html", {"events": AuditEvent.objects.all()[:200]})


@login_required
def admin_limits(request):
    if not _is_admin(request.user):
        return redirect("dashboard")
    limits = RiskLimit.current()
    return render(request, "core/admin_limits.html", {
        "limits": limits,
        "high_pkr": f"{limits.high_amount_paisa / 100:.2f}",
        "new_pkr": f"{limits.new_recipient_paisa / 100:.2f}",
    })
