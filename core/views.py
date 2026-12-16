from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.models import User
from wallets.models import Wallet
from transactions.models import Transaction
from investigations.models import Alert


def landing(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "core/landing.html")


def login_page(request):
    from django.contrib.auth import authenticate, login
    if request.method == "POST":
        user = authenticate(request, username=request.POST.get("username", ""), password=request.POST.get("password", ""))
        if user and user.is_active:
            login(request, user)
            return redirect("dashboard")
        messages.error(request, "We couldn't sign you in with those details. Please try again.")
    return render(request, "core/login.html")


def register_page(request):
    from accounts.serializers import RegisterSerializer
    if request.method == "POST":
        data = {"username": request.POST.get("username", ""), "email": request.POST.get("email", ""),
                "display_name": request.POST.get("display_name", ""), "password": request.POST.get("password", "")}
        serializer = RegisterSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            messages.success(request, "Your personal account has been created. You can now sign in.")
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
        "wallets": wallets, "transactions": txs[:10], "transaction_count": txs.count(),
        "completed_count": txs.filter(status=Transaction.Status.COMPLETED).count(),
        "greeting": "morning" if now.hour < 12 else "afternoon" if now.hour < 18 else "evening",
    })


@login_required
def investigator_dashboard(request):
    if request.user.role != User.Role.INVESTIGATOR and not request.user.is_superuser:
        return redirect("dashboard")
    alerts = Alert.objects.select_related("transaction").order_by("-created_at")[:20]
    return render(request, "core/investigator_dashboard.html", {
        "alerts": alerts,
        "open_alert_count": Alert.objects.filter(is_resolved=False).count(),
        "high_alert_count": Alert.objects.filter(is_resolved=False, severity=Alert.Severity.HIGH).count(),
    })


@login_required
def admin_dashboard(request):
    if request.user.role != User.Role.ADMIN and not request.user.is_superuser:
        return redirect("dashboard")
    users = User.objects.all().order_by("-date_joined")[:30]
    return render(request, "core/admin_dashboard.html", {
        "users": users, "active_count": User.objects.filter(is_active=True).count(),
    })


@require_POST
@login_required
def logout_page(request):
    logout(request)
    return redirect("landing")
