from decimal import Decimal, ROUND_HALF_UP
import uuid
from django.core import signing
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from branches.models import Branch
from customers.models import Customer
from customers.serializers import CustomerSerializer
from rooms.models import Room, RoomPrice
from .models import BookingSource, Booking, BookingDetail, Service, BookingService

# Tỷ lệ đặt cọc bắt buộc: 25% tiền phòng
DEPOSIT_RATE = Decimal("0.25")


class BookingSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingSource
        fields = ["id", "name", "source_type", "commission_rate", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class ServiceSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Service
        fields = [
            "id",
            "branch",
            "branch_name",
            "category",
            "category_display",
            "name",
            "unit",
            "price",
            "description",
            "image_url",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class BookingServiceSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True)
    service_unit = serializers.CharField(source="service.unit", read_only=True)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = BookingService
        fields = ["id", "booking_detail", "service", "service_name", "service_unit", "quantity", "unit_price", "total_price", "used_at"]
        read_only_fields = ["id", "used_at"]

    def get_total_price(self, obj):
        return obj.quantity * obj.unit_price


class BookingDetailSerializer(serializers.ModelSerializer):
    room_number = serializers.CharField(source="room.room_number", read_only=True)
    room_type_name = serializers.CharField(source="room.room_type.name", read_only=True)
    services_used = BookingServiceSerializer(many=True, read_only=True)

    class Meta:
        model = BookingDetail
        fields = [
            "id",
            "booking",
            "room",
            "room_number",
            "room_type_name",
            "rate_type",
            "check_in_planned",
            "check_out_planned",
            "check_in_actual",
            "check_out_actual",
            "unit_price",
            "adults",
            "children",
            "status",
            "services_used",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class BookingSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    branch_code = serializers.CharField(source="branch.code", read_only=True)
    customer = CustomerSerializer(read_only=True)
    booking_source_name = serializers.CharField(source="booking_source.name", read_only=True)
    created_by_name = serializers.CharField(source="created_by_employee.full_name", read_only=True)
    details = BookingDetailSerializer(many=True, read_only=True)
    checkout_note = serializers.SerializerMethodField()
    checkout_payment_method = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            "id",
            "booking_code",
            "branch",
            "branch_code",
            "branch_name",
            "customer",
            "booking_source",
            "booking_source_name",
            "created_by_employee",
            "created_by_name",
            "status",
            "booked_at",
            "note",
            "checkin_requested",
            "checkin_request_time",
            "checkin_note",
            "checkout_requested",
            "checkout_request_time",
            "checkout_note",
            "checkout_payment_method",
            "details",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "booking_code", "booked_at", "created_at", "updated_at"]

    def get_checkout_note(self, obj):
        note = obj.checkout_note or ""
        prefix = "[checkout_payment_method="
        if note.startswith(prefix) and "]" in note:
            return note.split("]", 1)[1].lstrip()
        return note

    def get_checkout_payment_method(self, obj):
        note = obj.checkout_note or ""
        prefix = "[checkout_payment_method="
        if not note.startswith(prefix) or "]" not in note:
            return ""
        value = note[len(prefix):].split("]", 1)[0]
        return value if value in {"cash", "bank_transfer", "vnpay"} else ""


class BookingDetailCreateInputSerializer(serializers.Serializer):
    room = serializers.PrimaryKeyRelatedField(queryset=Room.objects.filter(is_active=True))
    rate_type = serializers.ChoiceField(choices=BookingDetail.RateType.choices, default=BookingDetail.RateType.DAILY)
    check_in_planned = serializers.DateTimeField()
    check_out_planned = serializers.DateTimeField()
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    adults = serializers.IntegerField(default=1, min_value=1)
    children = serializers.IntegerField(default=0, min_value=0)

    def validate(self, data):
        if data["check_out_planned"] <= data["check_in_planned"]:
            raise serializers.ValidationError({"check_out_planned": "check_out phải lớn hơn check_in."})
        return data


class BookingCustomerCreateSerializer(CustomerSerializer):
    """Allow booking creation to resolve an existing customer by ID card."""

    id_card_number = serializers.CharField(
        max_length=30,
        required=False,
        allow_null=True,
        allow_blank=True,
        validators=[],
    )


class BookingCreateSerializer(serializers.Serializer):
    branch = serializers.PrimaryKeyRelatedField(queryset=Branch.objects.filter(is_active=True))
    booking_source = serializers.PrimaryKeyRelatedField(queryset=BookingSource.objects.filter(is_active=True))
    customer_id = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.all(), required=False, allow_null=True)
    customer_data = BookingCustomerCreateSerializer(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, default="")
    details = BookingDetailCreateInputSerializer(many=True)

    # MỚI: thông tin tiền cọc, bắt buộc phải có khi đặt phòng
    deposit_amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0, required=False)
    deposit_payment_method = serializers.ChoiceField(
        choices=["cash", "bank_transfer", "credit_card", "e_wallet", "other"], default="cash"
    )
    deposit_reference_no = serializers.CharField(required=False, allow_blank=True, default="", max_length=100)
    online_payment = serializers.BooleanField(required=False, default=False)

    def validate(self, data):
        if not data.get("customer_id") and not data.get("customer_data"):
            raise serializers.ValidationError("Cần cung cấp customer_id (khách có sẵn) hoặc customer_data (khách mới).")
        if not data.get("details"):
            raise serializers.ValidationError({"details": "Đơn đặt phòng cần ít nhất 1 chi tiết phòng."})

        # Reuse the existing customer record when staff enters an ID card that
        # is already registered. This still creates a new booking; it only avoids
        # attempting to create a duplicate customer profile.
        customer_data = data.get("customer_data")
        id_card_number = (customer_data or {}).get("id_card_number")
        if not data.get("customer_id") and id_card_number:
            existing_customer = Customer.objects.filter(id_card_number=id_card_number).first()
            if existing_customer:
                data["customer_id"] = existing_customer
                data["customer_data"] = None

        request = self.context.get("request")
        if request:
            from staff.permissions import get_branch_manager_branch_id
            manager_branch_id = get_branch_manager_branch_id(request.user)
            if manager_branch_id:
                if data["branch"].id != manager_branch_id:
                    raise serializers.ValidationError({"branch": "Chỉ được tạo đơn tại chi nhánh được phân công."})
                if any(item["room"].branch_id != manager_branch_id for item in data["details"]):
                    raise serializers.ValidationError({"details": "Phòng phải thuộc chi nhánh được phân công."})
        return data

    def create(self, validated_data):
        from billing.models import Invoice, Payment

        branch = validated_data["branch"]
        booking_source = validated_data["booking_source"]
        customer = validated_data.get("customer_id")
        customer_data = validated_data.get("customer_data")
        note = validated_data.get("note", "")
        details_data = validated_data["details"]
        deposit_amount = validated_data.get("deposit_amount")
        deposit_method = validated_data["deposit_payment_method"]
        deposit_ref = validated_data.get("deposit_reference_no", "")

        request = self.context.get("request")
        employee = None
        if request and hasattr(request.user, "employee_profile"):
            employee = request.user.employee_profile
        # Public website bookings must wait for verified payment even when a staff
        # member is currently signed in to preview or book through the public site.
        is_staff_booking = (
            employee is not None
            and request.user.is_authenticated
            and not validated_data.get("online_payment", False)
        )

        # Nếu có lỗi (kể cả thiếu cọc) thì toàn bộ khối này được hoàn tác, không tạo gì cả
        with transaction.atomic():
            if not customer and customer_data:
                phone = customer_data.get("phone")
                if phone:
                    customer = Customer.objects.filter(phone=phone).first()
                if not customer:
                    customer = Customer.objects.create(**customer_data)

            # Sinh mã đặt phòng duy nhất: BK + YYYYMMDD + 4 ký tự ngẫu nhiên
            today_str = timezone.now().strftime("%Y%m%d")
            code_suffix = uuid.uuid4().hex[:4].upper()
            booking_code = f"BK{today_str}{code_suffix}"

            booking = Booking.objects.create(
                booking_code=booking_code,
                branch=branch,
                customer=customer,
                booking_source=booking_source,
                created_by_employee=employee,
                status=Booking.Status.PENDING,
                note=note,
            )

            total_room_cost = Decimal("0")
            for detail_item in details_data:
                room = detail_item["room"]
                if room.branch_id != branch.id:
                    raise serializers.ValidationError({
                        "details": "Phòng được chọn không thuộc cơ sở đã chọn."
                    })
                Room.objects.select_for_update().get(pk=room.pk)
                rate_type = detail_item["rate_type"]
                check_in = detail_item["check_in_planned"]
                check_out = detail_item["check_out_planned"]
                # Use a locking read after locking the room row. On MySQL this makes
                # the overlap check see a concurrent booking committed while we waited.
                is_occupied = BookingDetail.objects.select_for_update().filter(
                    room=room,
                    status__in=[BookingDetail.Status.BOOKED, BookingDetail.Status.CHECKED_IN],
                    booking__status__in=[
                        Booking.Status.PENDING,
                        Booking.Status.CONFIRMED,
                        Booking.Status.CHECKED_IN,
                    ],
                    check_in_planned__lt=check_out,
                    check_out_planned__gt=check_in,
                ).exists()
                if is_occupied:
                    raise serializers.ValidationError({
                        "details": "Phòng vừa được đặt trong khoảng thời gian này. Vui lòng chọn phòng khác."
                    })
                unit_price = detail_item.get("unit_price")

                if unit_price is None or not is_staff_booking:
                    # Tra cứu giá mặc định từ RoomPrice nếu không truyền đơn giá
                    active_price = RoomPrice.objects.filter(
                        branch=branch,
                        room_type=room.room_type,
                        rate_type=rate_type,
                        is_active=True,
                    ).order_by("-season__priority", "-created_at").first()
                    unit_price = active_price.price if active_price else Decimal("0")

                BookingDetail.objects.create(
                    booking=booking,
                    room=room,
                    rate_type=rate_type,
                    check_in_planned=check_in,
                    check_out_planned=check_out,
                    unit_price=unit_price,
                    adults=detail_item.get("adults", 1),
                    children=detail_item.get("children", 0),
                    status=BookingDetail.Status.BOOKED,
                )

                # Tính tổng tiền phòng dựa theo số ngày / giờ ước tính
                duration = check_out - check_in
                if rate_type == BookingDetail.RateType.DAILY:
                    days = max(1, duration.days)
                    total_room_cost += unit_price * Decimal(days)
                elif rate_type == BookingDetail.RateType.HOURLY:
                    hours = max(1, int(duration.total_seconds() // 3600))
                    total_room_cost += unit_price * Decimal(hours)
                else:
                    total_room_cost += unit_price

            if total_room_cost <= 0:
                raise serializers.ValidationError({
                    "details": "Không thể tạo booking khi tổng tiền phòng chưa hợp lệ."
                })

            # MỚI: kiểm tra tiền cọc, thiếu cọc thì từ chối và hoàn tác toàn bộ
            deposit_required = (total_room_cost * DEPOSIT_RATE).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
            if is_staff_booking and deposit_amount is not None and deposit_amount < deposit_required:
                raise serializers.ValidationError({
                    "deposit_amount": (
                        f"Phải đặt cọc tối thiểu 25% tiền phòng "
                        f"({int(deposit_required):,} đ) mới được đặt phòng."
                    )
                })
            if is_staff_booking and deposit_amount is not None and deposit_amount > total_room_cost:
                raise serializers.ValidationError({
                    "deposit_amount": "Số tiền cọc không được lớn hơn tổng tiền phòng."
                })

            # Tạo hóa đơn, đã ghi nhận tiền cọc
            invoice_code = f"INV{today_str}{code_suffix}"
            # Public bookings stay pending until VNPay confirms the deposit.
            # Staff bookings with a recorded deposit can be confirmed immediately.
            can_record_deposit = is_staff_booking and deposit_amount is not None and deposit_method != "vnpay"
            recorded_amount = deposit_amount if can_record_deposit else Decimal("0")
            fully_paid = total_room_cost > 0 and recorded_amount >= total_room_cost
            invoice = Invoice.objects.create(
                invoice_code=invoice_code,
                booking=booking,
                subtotal_rooms=total_room_cost,
                subtotal_services=Decimal("0"),
                discount_amount=Decimal("0"),
                tax_amount=Decimal("0"),
                total_amount=total_room_cost,
                paid_amount=recorded_amount,
                deposit_required_amount=deposit_required,
                is_deposit_paid=can_record_deposit,
                status=(
                    Invoice.Status.PAID if fully_paid
                    else Invoice.Status.PARTIAL if recorded_amount > 0
                    else Invoice.Status.UNPAID
                ),
            )

            if recorded_amount > 0:
                Payment.objects.create(
                    invoice=invoice,
                    payment_method=deposit_method,
                    amount=recorded_amount,
                    payment_type=(
                        Payment.PaymentType.FULL if fully_paid else Payment.PaymentType.DEPOSIT
                    ),
                    received_by_employee=employee,
                    reference_no=deposit_ref or None,
                    note="Đặt cọc khi tạo đơn đặt phòng",
                )

            if can_record_deposit:
                booking.status = Booking.Status.CONFIRMED
                booking.save(update_fields=["status", "updated_at"])
            elif is_staff_booking and deposit_amount is None:
                # Nhân viên xác nhận đặt phòng trực tiếp theo quy trình tiếp tân.
                booking.status = Booking.Status.CONFIRMED
                booking.save(update_fields=["status", "updated_at"])

            return booking

    def to_representation(self, instance):
        data = BookingSerializer(instance, context=self.context).data
        data["cancel_token"] = signing.dumps(instance.pk, salt="pending-booking-cancel", compress=True)
        data["invoice_id"] = instance.invoices.order_by("-issued_at").values_list("id", flat=True).first()
        return data
