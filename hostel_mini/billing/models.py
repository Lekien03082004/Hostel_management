from django.db import models

from bookings.models import Booking
from staff.models import Employee


class Invoice(models.Model):
    class Status(models.TextChoices):
        UNPAID = "unpaid", "ChÆ°a thanh toÃ¡n"
        PARTIAL = "partial", "Thanh toÃ¡n má»™t pháº§n"
        PAID = "paid", "ÄÃ£ thanh toÃ¡n"
        REFUNDED = "refunded", "ÄÃ£ hoÃ n tiá»n"
        CANCELLED = "cancelled", "ÄÃ£ há»§y"

    id = models.BigAutoField(primary_key=True)
    invoice_code = models.CharField(max_length=30, unique=True)
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT, related_name="invoices")
    subtotal_rooms = models.DecimalField(max_digits=14, decimal_places=2, default=0, help_text="Tá»•ng tiá»n phÃ²ng")
    subtotal_services = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, help_text="Tá»•ng tiá»n dá»‹ch vá»¥"
    )
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0,
        help_text="Tá»•ng pháº£i thu = subtotal_rooms + subtotal_services - discount + tax",
    )
    paid_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, help_text="Tá»•ng Ä‘Ã£ thu, cáº­p nháº­t tá»« báº£ng payments"
    )
    deposit_required_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, help_text="Tiá»n cá»c yÃªu cáº§u (25% tiá»n phÃ²ng)"
    )
    # Má»šI: field nÃ y Ä‘Ã£ cÃ³ trong migration/DB, giá»¯ láº¡i Ä‘á»ƒ khÃ´ng bá»‹ lá»—i 1364
    is_deposit_paid = models.BooleanField(default=False, help_text="ÄÃ£ Ä‘á»§ tiá»n cá»c")
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.UNPAID)
    issued_at = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "invoices"
        indexes = [
            models.Index(fields=["status"], name="idx_invoices_status"),
        ]
        verbose_name = "HÃ³a Ä‘Æ¡n"
        verbose_name_plural = "HÃ³a Ä‘Æ¡n"

    def __str__(self):
        return self.invoice_code


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Tiá»n máº·t"
        BANK_TRANSFER = "bank_transfer", "Chuyá»ƒn khoáº£n"
        CREDIT_CARD = "credit_card", "Tháº» tÃ­n dá»¥ng"
        E_WALLET = "e_wallet", "VÃ­ Ä‘iá»‡n tá»­"
        VNPAY = "vnpay", "VNPAY"
        OTHER = "other", "KhÃ¡c"

    class PaymentType(models.TextChoices):
        DEPOSIT = "deposit", "Äáº·t cá»c"
        PARTIAL = "partial", "Thanh toÃ¡n má»™t pháº§n"
        FULL = "full", "Thanh toÃ¡n Ä‘á»§"
        REFUND = "refund", "HoÃ n tiá»n"

    id = models.BigAutoField(primary_key=True)
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments")
    payment_method = models.CharField(max_length=15, choices=Method.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_type = models.CharField(max_length=10, choices=PaymentType.choices, default=PaymentType.PARTIAL)
    received_by_employee = models.ForeignKey(
        Employee, on_delete=models.SET_NULL, related_name="received_payments", null=True, blank=True
    )
    paid_at = models.DateTimeField(auto_now_add=True)
    reference_no = models.CharField(
        max_length=100, null=True, blank=True, help_text="MÃ£ giao dá»‹ch/chuyá»ƒn khoáº£n náº¿u cÃ³"
    )
    note = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "payments"
        indexes = [
            models.Index(fields=["invoice"], name="idx_payments_invoice"),
        ]
        verbose_name = "Thanh toÃ¡n"
        verbose_name_plural = "Thanh toÃ¡n"

    def __str__(self):
        return f"{self.invoice.invoice_code} - {self.amount}"


# Tá»± xÃ¡c nháº­n booking khi Ä‘Ã£ thu Ä‘á»§ tiá»n cá»c
