from decimal import Decimal

from django.db.models import Q, Sum

from bookings.models import Booking
from .models import Invoice, Payment


def sync_invoice_after_payment(invoice):
    """Synchronize totals and booking state while the caller holds the invoice lock."""
    totals = invoice.payments.aggregate(
        received=Sum("amount", filter=~Q(payment_type=Payment.PaymentType.REFUND)),
        refunded=Sum("amount", filter=Q(payment_type=Payment.PaymentType.REFUND)),
    )
    net_paid = (totals["received"] or Decimal("0")) - (totals["refunded"] or Decimal("0"))
    invoice.paid_amount = max(net_paid, Decimal("0"))
    invoice.is_deposit_paid = invoice.paid_amount >= invoice.deposit_required_amount

    booking = invoice.booking
    if invoice.status != Invoice.Status.CANCELLED:
        if invoice.total_amount > 0 and invoice.paid_amount >= invoice.total_amount:
            invoice.status = Invoice.Status.PAID
        elif invoice.paid_amount > 0:
            invoice.status = Invoice.Status.PARTIAL
        else:
            invoice.status = Invoice.Status.UNPAID
    invoice.save(update_fields=["paid_amount", "is_deposit_paid", "status", "updated_at"])

    if booking.status == Booking.Status.PENDING and invoice.is_deposit_paid:
        booking.status = Booking.Status.CONFIRMED
        booking.save(update_fields=["status", "updated_at"])
