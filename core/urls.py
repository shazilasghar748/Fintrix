from django.urls import path
from . import views
urlpatterns = [
    path("", views.landing, name="landing"),
    path("login/", views.login_page, name="login"),
    path("register/", views.register_page, name="register"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("investigator/", views.investigator_dashboard, name="investigator-dashboard"),
    path("admin-dashboard/", views.admin_dashboard, name="admin-dashboard"),
    path("logout/", views.logout_page, name="logout"),
]
