from django.urls import path
from .limits_api import RiskLimitAPIView
from .views import TransactionListAPIView, TransactionDetailAPIView, TransferAPIView, TransactionSearchAPIView

urlpatterns = [
    path("transactions", TransactionListAPIView.as_view(), name="transactions-list"),
    path("transactions/search", TransactionSearchAPIView.as_view(), name="transactions-search"),
    path("transactions/<uuid:id>", TransactionDetailAPIView.as_view(), name="transaction-detail"),
    path("transfers", TransferAPIView.as_view(), name="api-transfers"),
    path("admin/limits", RiskLimitAPIView.as_view(), name="api-admin-limits"),
]
