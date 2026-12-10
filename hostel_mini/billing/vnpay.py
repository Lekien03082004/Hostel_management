import hashlib
import hmac
import urllib.parse
from datetime import timedelta
from django.conf import settings
from django.utils import timezone


class VNPayService:
    

    def __init__(self):
        self.tmn_code = getattr(settings, "VNPAY_TMN_CODE", "E51STF6O")
        self.hash_secret = getattr(settings, "VNPAY_HASH_SECRET", "GZNRBXIQQFHNVYTDLYGFIAYUEYIHNMDR")
        self.payment_url = getattr(
            settings, "VNPAY_PAYMENT_URL", "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"
        )
        self.return_url = getattr(
            settings, "VNPAY_RETURN_URL", "http://localhost:5173/payment/vnpay-return"
        )

    def build_payment_url(
        self,
        order_id: str,
        amount: int,
        order_desc: str,
        ip_address: str = "127.0.0.1",
        bank_code: str = None,
        language: str = "vn",
    ) -> str:
        """
        Tạo URL thanh toán chuyển hướng sang cổng VNPAY.

        :param order_id: Mã đơn giao dịch tham chiếu (vnp_TxnRef), VD: "INV20261116001"
        :param amount: Số tiền (VNĐ). Lưu ý: VNPAY quy định nhân 100 (VD: 250,000đ -> 25000000)
        :param order_desc: Nội dung thanh toán (vnp_OrderInfo)
        :param ip_address: Địa chỉ IP của khách thực hiện thanh toán
        :param bank_code: Mã ngân hàng nếu muốn chọn thẳng (VD: "NCB", "VNPAYQR"), để None nếu để khách tự chọn
        :param language: Ngôn ngữ hiển thị ("vn" hoặc "en")
        :return: Đường link URL đầy đủ để redirect khách sang VNPAY
        """
        now = timezone.localtime()
        create_date = now.strftime("%Y%m%d%H%M%S")
        expire_date = (now + timedelta(minutes=15)).strftime("%Y%m%d%H%M%S")

        # Số tiền nhân 100 theo quy định của VNPAY
        vnp_amount = int(amount) * 100

        vnp_params = {
            "vnp_Version": "2.1.0",
            "vnp_Command": "pay",
            "vnp_TmnCode": self.tmn_code,
            "vnp_Amount": str(vnp_amount),
            "vnp_CurrCode": "VND",
            "vnp_TxnRef": str(order_id),
            "vnp_OrderInfo": str(order_desc),
            "vnp_OrderType": "billpayment",
            "vnp_Locale": language if language in ("vn", "en") else "vn",
            "vnp_ReturnUrl": self.return_url,
            "vnp_IpAddr": ip_address or "127.0.0.1",
            "vnp_CreateDate": create_date,
            "vnp_ExpireDate": expire_date,
        }

        if bank_code:
            vnp_params["vnp_BankCode"] = bank_code

        # Sắp xếp các tham số theo thứ tự a-z theo quy định của VNPAY
        sorted_params = sorted(vnp_params.items())

        # Tạo chuỗi hash data (URL encoded)
        hash_data_parts = []
        for key, val in sorted_params:
            if val is not None and str(val) != "":
                hash_data_parts.append(
                    f"{urllib.parse.quote_plus(str(key))}={urllib.parse.quote_plus(str(val))}"
                )
        hash_data = "&".join(hash_data_parts)

        # Ký HMAC-SHA512 với secret key
        secure_hash = hmac.new(
            self.hash_secret.encode("utf-8"),
            hash_data.encode("utf-8"),
            hashlib.sha512,
        ).hexdigest()

        # Tạo URL thanh toán hoàn chỉnh
        payment_url = f"{self.payment_url}?{hash_data}&vnp_SecureHash={secure_hash}"
        return payment_url

    def validate_response(self, query_dict: dict) -> bool:
        """
        Xác thực chữ ký số (Checksum) của dữ liệu trả về từ VNPAY.

        :param query_dict: Dict chứa các tham số GET nhận từ VNPAY (vnp_*)
        :return: True nếu chữ ký hợp lệ, False nếu dữ liệu bị giả mạo hoặc sai chữ ký
        """
        received_hash = query_dict.get("vnp_SecureHash", "")
        if not received_hash:
            return False

        # Lọc bỏ vnp_SecureHash và vnp_SecureHashType để tạo chuỗi dữ liệu gốc
        clean_params = {}
        for key, val in query_dict.items():
            if key not in ("vnp_SecureHash", "vnp_SecureHashType") and key.startswith("vnp_"):
                # Trường hợp param là list (do request.GET có thể trả về list), lấy phần tử đầu tiên
                value_str = val[0] if isinstance(val, (list, tuple)) else str(val)
                if value_str:
                    clean_params[key] = value_str

        # Sắp xếp a-z
        sorted_params = sorted(clean_params.items())

        # Tạo hash_data
        hash_data_parts = []
        for key, val in sorted_params:
            hash_data_parts.append(
                f"{urllib.parse.quote_plus(str(key))}={urllib.parse.quote_plus(str(val))}"
            )
        hash_data = "&".join(hash_data_parts)

        # Tính toán lại chữ ký HMAC-SHA512
        calculated_hash = hmac.new(
            self.hash_secret.encode("utf-8"),
            hash_data.encode("utf-8"),
            hashlib.sha512,
        ).hexdigest()

        return calculated_hash.lower() == received_hash.lower()


# Singleton instance để sử dụng thuận tiện
vnpay_service = VNPayService()
