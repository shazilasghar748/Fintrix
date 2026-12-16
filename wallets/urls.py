from django.urls import path
from .views import MyWalletsAPIView, WalletDetailAPIView, WalletFreezeAPIView

urlpatterns = [
    path("wallets/me", MyWalletsAPIView.as_view(), name="wallets-me"),
    path("wallets/<uuid:id>", WalletDetailAPIView.as_view(), name="wallet-detail"),
    path("admin/wallets/<uuid:id>/freeze", WalletFreezeAPIView.as_view(), name="wallet-freeze"),
]
