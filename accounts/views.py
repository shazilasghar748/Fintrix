from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from .models import User

def role_home(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if request.user.role == User.Role.INVESTIGATOR:
        return redirect("investigator-dashboard")
    if request.user.role == User.Role.ADMIN or request.user.is_superuser:
        return redirect("admin-dashboard")
    return redirect("customer-dashboard")

@login_required
def profile(request):
    return render(request, "accounts/profile.html")
