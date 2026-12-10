from decimal import Decimal, InvalidOperation
from uuid import uuid4
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import Booking
from .models import Invoice, Payment
from .services import sync_invoice_after_payment
from .vnpay import vnpay_service


class CreateVNPayDepositView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        booking_code = str(request.data.get("booking_code", "")).strip()
        booking = get_object_or_404(Booking.objects.select_related("customer"), booking_code=booking_code)
        invoice = get_object_or_404(Invoice, booking=booking)
        if booking.status != Booking.Status.PENDING:
            return Response({"error": "Booking is no longer pending deposit."}, status=status.HTTP_400_BAD_REQUEST)
        amount = invoice.deposit_required_amount - invoice.paid_amount
        if amount <= 0:
            return Response({"error": "Required deposit has already been paid."}, status=status.HTTP_400_BAD_REQUEST)

        payment_url = vnpay_service.build_payment_url(
            order_id=uuid4().hex[:24].upper(),
            amount=int(amount),
            order_desc=f"DEPOSIT:{invoice.invoice_code}",
            ip_address=request.META.get("REMOTE_ADDR", "127.0.0.1"),
        )
        return Response({"payment_url": payment_url, "amount": amount, "booking_code": booking.booking_code})


class VNPayReturnView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        params = request.data
        if not vnpay_service.validate_response(params):
            return Response({"error": "Invalid VNPay signature."}, status=status.HTTP_400_BAD_REQUEST)

        txn_ref = str(params.get("vnp_TxnRef", ""))
        order_info = str(params.get("vnp_OrderInfo", ""))
        order_parts = order_info.split(":")
        is_checkout = order_info.startswith("CHECKOUT:")
        if order_info.startswith("DEPOSIT:") and len(order_parts) >= 2:
            invoice_code = order_parts[1]
        elif is_checkout and len(order_parts) >= 3:
            invoice_code = order_parts[1]
        elif is_checkout and len(order_parts) == 2:
            # Backward compatibility for checkout links issued before transaction refs were unique.
            invoice = get_object_or_404(Invoice, booking__booking_code=order_parts[1])
            invoice_code = invoice.invoice_code
        else:
            # Backward compatibility for older deposit links that used invoice_code as TxnRef.
            invoice_code = txn_ref
        transaction_ref = str(params.get("vnp_TransactionNo", "") or txn_ref)
        try:
            paid_amount = Decimal(str(params.get("vnp_Amount", "0"))) / Decimal("100")
        except (InvalidOperation, TypeError, ValueError):
            return Response({"error": "Invalid VNPay amount."}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            # Every writer takes the invoice lock first. Duplicate VNPay callbacks then
            # observe the payment committed by the first request instead of racing it.
            invoice = get_object_or_404(
                Invoice.objects.select_for_update().select_related("booking"),
                invoice_code=invoice_code,
            )
            booking = invoice.booking
            is_checkout = order_info.startswith("CHECKOUT:")
            payment = Payment.objects.filter(invoice=invoice, reference_no=transaction_ref).first()
            if payment:
                if payment.amount != paid_amount or payment.payment_method != Payment.Method.VNPAY:
                    return Response({"error": "Transaction reference was already used with different details."},
                                    status=status.HTTP_400_BAD_REQUEST)
                if is_checkout:
                    self._request_checkout_confirmation(booking)
                return self._success(
                    invoice, payment.amount, transaction_ref, params,
                    is_deposit=payment.payment_type == Payment.PaymentType.DEPOSIT,
                    already_recorded=True,
                )

            expected_amount = (
                invoice.total_amount - invoice.paid_amount
                if is_checkout
                else invoice.deposit_required_amount - invoice.paid_amount
            )
            paid = (
                params.get("vnp_ResponseCode") == "00"
                and params.get("vnp_TransactionStatus") == "00"
                and paid_amount == expected_amount
                and expected_amount > 0
            )
            if not paid:
                if booking.status == Booking.Status.PENDING:
                    has_payment = invoice.payments.exclude(payment_type=Payment.PaymentType.REFUND).exists()
                    if not has_payment:
                        booking.status = Booking.Status.CANCELLED
                        booking.save(update_fields=["status", "updated_at"])
                        booking.details.update(status="cancelled")
                        invoice.status = Invoice.Status.CANCELLED
                        invoice.save(update_fields=["status", "updated_at"])
                return Response({
                    "success": False,
                    "is_deposit": not is_checkout,
                    "message": "Checkout balance payment was unsuccessful or cancelled." if is_checkout else "Deposit transaction was unsuccessful or cancelled.",
                    "booking_code": booking.booking_code,
                    "amount": paid_amount,
                })

            Payment.objects.create(
                invoice=invoice,
                reference_no=transaction_ref,
                payment_method=Payment.Method.VNPAY,
                amount=paid_amount,
                payment_type=Payment.PaymentType.FULL if is_checkout else Payment.PaymentType.DEPOSIT,
                note="Remaining balance via VNPay checkout" if is_checkout else "25% deposit via VNPay",
            )
            sync_invoice_after_payment(invoice)
            if is_checkout:
                self._request_checkout_confirmation(booking)
            return self._success(invoice, paid_amount, transaction_ref, params, is_deposit=not is_checkout)

    @staticmethod
    def _request_checkout_confirmation(booking):
        if booking.status != Booking.Status.CHECKED_IN:
            return
        now = timezone.now()
        booking.checkout_requested = True
        booking.checkout_request_time = now
        booking.checkout_note = "[checkout_payment_method=vnpay] VNPay payment received; awaiting receptionist approval."
        booking.save(update_fields=["checkout_requested", "checkout_request_time", "checkout_note", "updated_at"])

    @staticmethod
    def _success(invoice, amount, transaction_ref, params, is_deposit=True, already_recorded=False):
        return Response({
            "success": True,
            "is_deposit": is_deposit,
            "checkout_completed": not is_deposit and invoice.booking.status == Booking.Status.CHECKED_OUT,
            "checkout_pending_confirmation": (
                not is_deposit
                and invoice.booking.status == Booking.Status.CHECKED_IN
                and invoice.booking.checkout_requested
            ),
            "message": (
                "Payment was already recorded." if already_recorded
                else "Checkout balance payment received." if not is_deposit
                else "Deposit payment received."
            ),
            "booking_code": invoice.booking.booking_code,
            "invoice_code": invoice.invoice_code,
            "amount": amount,
            "transaction_no": transaction_ref,
            "bank_code": params.get("vnp_BankCode", "VNPAY"),
            "pay_date": params.get("vnp_PayDate", ""),
        })
