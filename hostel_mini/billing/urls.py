from rest_framework.routers import DefaultRouter
from django.urls import path
from .views import InvoiceViewSet, PaymentViewSet
from .vnpay_views import CreateVNPayDepositView, VNPayReturnView

app_name = "billing"

router = DefaultRouter()
router.register(r"invoices", InvoiceViewSet, basename="invoice")
router.register(r"payments", PaymentViewSet, basename="payment")

urlpatterns = [
    *router.urls,
    path("vnpay/deposit/", CreateVNPayDepositView.as_view(), name="vnpay-deposit"),
    path("vnpay/return/", VNPayReturnView.as_view(), name="vnpay-return"),
]
