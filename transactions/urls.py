from django.urls import path
from .views import TransactionListAPIView, TransactionDetailAPIView
urlpatterns = [
    path("transactions", TransactionListAPIView.as_view(), name="transactions-list"),
    path("transactions/<uuid:id>", TransactionDetailAPIView.as_view(), name="transaction-detail"),
]
