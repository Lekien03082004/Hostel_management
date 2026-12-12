import React, { useEffect, useRef, useState } from 'react';
import { useSearchParams, useNavigate, Link } from 'react-router-dom';
import {
  CheckCircle2,
  XCircle,
  Loader2,
  Receipt,
  Building2,
  RefreshCw,
  Home,
  ShieldCheck,
  AlertTriangle,
} from 'lucide-react';
import { PublicHeader } from '../components/layout/PublicHeader';
import { PublicFooter } from '../components/layout/PublicFooter';
import { billingApi } from '../api';
import type { VNPayReturnResponse } from '../api/billing.api';
import { clearPendingVNPay, PENDING_VNPAY_STORAGE_KEY } from '../utils/pendingVnpay';

export const VNPayReturnPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const autoVerificationStarted = useRef(false);

  const [loading, setLoading] = useState(true);
  const [result, setResult] = useState<VNPayReturnResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState('');
  const [verificationUnknown, setVerificationUnknown] = useState(false);
  const [pendingBookingCode, setPendingBookingCode] = useState(() => {
    try {
      return JSON.parse(sessionStorage.getItem(PENDING_VNPAY_STORAGE_KEY) || 'null')?.bookingCode || '';
    } catch {
      return '';
    }
  });

  useEffect(() => {
    if (autoVerificationStarted.current) return;
    autoVerificationStarted.current = true;
    verifyPayment();
  }, [searchParams]);

  const verifyPayment = async () => {
    try {
      setLoading(true);
      setErrorMsg('');
      setVerificationUnknown(false);

      // Gom toàn bộ params mà VNPAY truyền về
      const params: Record<string, string> = {};
      searchParams.forEach((val, key) => {
        params[key] = val;
      });

      if (!params['vnp_SecureHash'] || !params['vnp_TxnRef']) {
        setErrorMsg('Thiếu tham số xác thực từ cổng thanh toán VNPAY.');
        setVerificationUnknown(true);
        setResult(null);
        clearPendingVNPay();
        setLoading(false);
        return;
      }

      // Gọi backend verify chữ ký và cập nhật DB
      const res = await billingApi.verifyVNPayReturn(params);
      setResult(res.data);
      clearPendingVNPay();
    } catch (err: any) {
      const responseData = err.response?.data;
      const firstFieldError = responseData && typeof responseData === 'object'
        ? Object.values(responseData).flat()[0]
        : undefined;
      setErrorMsg(
        responseData?.error || responseData?.message || responseData?.detail ||
          (typeof firstFieldError === 'string' ? firstFieldError : undefined) ||
          (err.response?.status
            ? `Máy chủ không xác minh được giao dịch (HTTP ${err.response.status}).`
            : 'Không kết nối được máy chủ để xác minh giao dịch.')
      );
      try {
        const pending = JSON.parse(sessionStorage.getItem(PENDING_VNPAY_STORAGE_KEY) || 'null');
        if (pending?.bookingCode) setPendingBookingCode(pending.bookingCode);
      } catch {
        // Keep the result unknown if local storage is unavailable.
      }
      // A server/network error does not prove the bank payment failed. Keep the
      // token so the app can retry status lookup or cancel the unpaid hold when
      // the customer returns to the site.
      setVerificationUnknown(true);
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  const formatCurrency = (val?: number | string | null) => {
    if (!val) return '0 đ';
    return Number(val).toLocaleString('vi-VN') + ' đ';
  };

  const formatVnpDate = (dateStr?: string) => {
    if (!dateStr || dateStr.length < 14) return 'Vừa xong';
    const y = dateStr.slice(0, 4);
    const m = dateStr.slice(4, 6);
    const d = dateStr.slice(6, 8);
    const h = dateStr.slice(8, 10);
    const min = dateStr.slice(10, 12);
    const sec = dateStr.slice(12, 14);
    return `${h}:${min}:${sec} ngày ${d}/${m}/${y}`;
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#F7F5F0] text-stone-900 font-sans selection:bg-amber-400 selection:text-stone-950">
      <PublicHeader />

      <main className="flex-1 flex items-center justify-center py-12 px-4 sm:px-6">
        <div className="w-full max-w-xl">
          {loading ? (
            <div className="rounded-3xl border border-[#EDE7DD] bg-white p-10 text-center shadow-lg space-y-4">
              <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-amber-100 text-amber-800">
                <Loader2 className="h-8 w-8 animate-spin" />
              </div>
              <h2 className="font-serif text-2xl font-bold text-stone-900">
                Đang Xác Thực Giao Dịch VNPAY...
              </h2>
              <p className="text-xs text-stone-500 font-light">
                Hệ thống đang kiểm tra chữ ký số an toàn và cập nhật trạng thái đơn đặt phòng của bạn. Vui lòng không đóng trình duyệt.
              </p>
            </div>
          ) : result?.success ? (
            /* ================= GIAO DỊCH THÀNH CÔNG (CỌC HOẶC THANH TOÁN NỐT) ================= */
            <div className="rounded-3xl border border-emerald-200 bg-white p-8 sm:p-10 text-center shadow-xl space-y-6 animate-fade-in">
              <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-full bg-emerald-100 text-emerald-600 border-4 border-emerald-200">
                <CheckCircle2 className="h-10 w-10" />
              </div>

              <div className="space-y-1.5">
                <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 text-emerald-800 text-[11px] font-bold border border-emerald-200">
                  <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                  <span>
                    {result.checkout_pending_confirmation
                      ? 'ĐÃ THANH TOÁN - CHỜ LỄ TÂN XÁC NHẬN CHECK-OUT'
                      : result.checkout_completed
                      ? 'THANH TOÁN VÀ CHECK-OUT THÀNH CÔNG'
                      : result.is_deposit === false
                      ? 'QUYẾT TOÁN HÓA ĐƠN THÀNH CÔNG'
                      : 'ĐÃ XÁC NHẬN CỌC 25% THÀNH CÔNG'}
                  </span>
                </div>
                <h1 className="font-serif text-2xl sm:text-3xl font-bold text-stone-900">
                  {result.checkout_pending_confirmation
                    ? 'Đã Thanh Toán, Chờ Lễ Tân Xác Nhận Check-out'
                    : result.checkout_completed
                    ? 'Đã Thanh Toán Và Check-out Thành Công!'
                    : result.is_deposit === false
                    ? 'Thanh Toán Nốt Hóa Đơn Hoàn Tất!'
                    : 'Chúc Mừng Quý Khách Đã Đặt Phòng Thành Công!'}
                </h1>
                <p className="text-xs text-stone-500 font-light max-w-md mx-auto">
                  {result.checkout_pending_confirmation
                    ? 'VNPay đã xác nhận khoản thanh toán. Yêu cầu Check-out đã được gửi tới lễ tân; đơn sẽ hoàn tất sau khi lễ tân kiểm tra và xác nhận.'
                    : result.checkout_completed
                    ? 'VNPay đã xác nhận thanh toán số dư. Hệ thống đã hoàn tất Check-out và chuyển phòng sang trạng thái chờ dọn.'
                    : result.is_deposit === false
                    ? 'Hệ thống đã nhận đủ số tiền còn lại qua VNPay. Hóa đơn dịch vụ và tiền phòng của bạn đã được quyết toán hoàn tất.'
                    : 'Hệ thống đã nhận được khoản cọc 25% và tự động xác nhận đơn đặt phòng. Lễ tân khách sạn sẽ đón tiếp quý khách chu đáo nhất.'}
                </p>
              </div>

              {/* Thông tin biên nhận thanh toán */}
              <div className="rounded-2xl bg-[#FAF8F5] p-5 border border-stone-200 text-left space-y-3 text-xs">
                <div className="flex items-center justify-between border-b border-stone-200 pb-2.5">
                  <span className="text-stone-500 font-medium">Mã đặt phòng:</span>
                  <span className="font-mono text-base font-bold text-amber-900 bg-amber-100 px-3 py-1 rounded-lg border border-amber-300">
                    #{result.booking_code}
                  </span>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-stone-500">Mã hóa đơn:</span>
                  <strong className="font-mono text-stone-900">{result.invoice_code}</strong>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-stone-500">
                    {result.is_deposit === false ? 'Số tiền thanh toán nốt:' : 'Số tiền cọc đã thanh toán (25%):'}
                  </span>
                  <strong className="font-serif text-base font-bold text-emerald-700">
                    {formatCurrency(result.amount)}
                  </strong>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-stone-500">Mã giao dịch VNPAY:</span>
                  <span className="font-mono font-medium text-stone-700">{result.transaction_no || '—'}</span>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-stone-500">Ngân hàng / Kênh thanh toán:</span>
                  <span className="font-semibold text-stone-800 uppercase">{result.bank_code || 'VNPAY'}</span>
                </div>

                <div className="flex items-center justify-between border-t border-stone-200 pt-2 text-[11px] text-stone-400">
                  <span>Thời gian thanh toán:</span>
                  <span>{formatVnpDate(result.pay_date || searchParams.get('vnp_PayDate') || '')}</span>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => navigate('/profile')}
                  className="w-full py-3 rounded-xl bg-amber-400 hover:bg-amber-300 text-stone-950 text-xs font-bold uppercase tracking-wider transition-all shadow-md flex items-center justify-center gap-2 cursor-pointer"
                >
                  <Building2 className="h-4 w-4" />
                  <span>Vào Trang Cá Nhân Xem Phòng</span>
                </button>
                <button
                  type="button"
                  onClick={() => navigate('/my-bookings')}
                  className="w-full py-3 rounded-xl bg-stone-950 hover:bg-stone-800 text-amber-300 text-xs font-bold uppercase tracking-wider transition-all shadow-md flex items-center justify-center gap-2 cursor-pointer"
                >
                  <Receipt className="h-4 w-4" />
                  <span>Xem Chi Tiết Đơn Đặt</span>
                </button>
              </div>

              <div className="pt-2 text-center">
                <Link
                  to="/"
                  className="inline-flex items-center gap-1.5 text-xs text-stone-500 hover:text-stone-900 transition-colors"
                >
                  <Home className="h-3.5 w-3.5" />
                  <span>Trở về Trang chủ</span>
                </Link>
              </div>
            </div>
          ) : (
            /* ================= GIAO DỊCH THẤT BẠI HOẶC BỊ HỦY ================= */
            <div className="rounded-3xl border border-rose-200 bg-white p-8 sm:p-10 text-center shadow-xl space-y-6 animate-fade-in">
              <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-full bg-rose-100 text-rose-600 border-4 border-rose-200">
                <XCircle className="h-10 w-10" />
              </div>

              <div className="space-y-2">
                <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-rose-50 text-rose-800 text-[11px] font-bold border border-rose-200">
                  <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
                  <span>
                    {verificationUnknown
                      ? 'CHƯA XÁC MINH ĐƯỢC GIAO DỊCH'
                      : result?.is_deposit === false
                      ? 'THANH TOÁN NỐT CHƯA HOÀN TẤT'
                      : 'ĐẶT PHÒNG KHÔNG THÀNH CÔNG'}
                  </span>
                </div>
                <h1 className="font-serif text-2xl sm:text-3xl font-bold text-stone-900">
                  {verificationUnknown
                    ? 'Chưa Xác Minh Được Tiền Cọc'
                    : result?.is_deposit === false
                    ? 'Chưa Hoàn Tất Thanh Toán Nốt Hóa Đơn'
                    : 'Chưa Hoàn Tất Thanh Toán Tiền Cọc 25%'}
                </h1>
                <p className="text-xs text-stone-600 font-light max-w-md mx-auto leading-relaxed">
                  {verificationUnknown
                    ? 'Máy chủ chưa xác nhận được kết quả VNPay. Đơn vẫn được giữ để đối soát; vui lòng không thanh toán lại ngay. Hãy kiểm tra đơn với quản trị viên.'
                    : result?.is_deposit === false
                    ? 'Giao dịch thanh toán nốt qua VNPay không thành công hoặc đã bị hủy. Đơn đặt phòng vẫn được giữ để bạn thanh toán lại tại quầy lễ tân khi trả phòng.'
                    : result?.message || 'Giao dịch cọc qua VNPay không thành công hoặc đã bị hủy; đơn chờ cọc đã được hủy.'}
                </p>
              </div>

              {errorMsg && (
                <div className="rounded-2xl bg-rose-50 border border-rose-200 p-3.5 text-xs text-rose-700 font-medium">
                  {errorMsg}
                </div>
              )}

              {(result?.booking_code || pendingBookingCode) && (
                <div className="rounded-xl bg-[#FAF8F5] p-3 text-xs text-stone-600 border border-stone-200">
                  Mã đơn tham chiếu: <strong className="font-mono text-stone-900 font-bold">#{result?.booking_code || pendingBookingCode}</strong>
                  {verificationUnknown ? ' (Trạng thái: Chờ đối soát)' : result?.is_deposit !== false && ' (Trạng thái: Đã hủy)'}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                {verificationUnknown ? (
                  <>
                    <button
                      type="button"
                      onClick={() => void verifyPayment()}
                      disabled={loading}
                      className="w-full py-3 rounded-xl bg-amber-400 hover:bg-amber-300 text-stone-950 text-xs font-bold uppercase tracking-wider transition-all shadow-md flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                    >
                      <RefreshCw className="h-4 w-4" />
                      <span>Thử xác minh lại</span>
                    </button>
                    <Link to="/" className="w-full py-3 rounded-xl border border-stone-300 hover:bg-stone-100 text-stone-700 text-xs font-bold uppercase tracking-wider transition-all flex items-center justify-center gap-2">
                      <Home className="h-4 w-4" />
                      <span>Về trang chủ</span>
                    </Link>
                  </>
                ) : result?.is_deposit === false ? (
                  <>
                    <button
                      type="button"
                      onClick={() => navigate('/profile')}
                      className="w-full py-3 rounded-xl bg-amber-400 hover:bg-amber-300 text-stone-950 text-xs font-bold uppercase tracking-wider transition-all shadow-md flex items-center justify-center gap-2 cursor-pointer"
                    >
                      <Building2 className="h-4 w-4" />
                      <span>Về Phòng Của Tôi</span>
                    </button>
                    <Link
                      to="/"
                      className="w-full py-3 rounded-xl border border-stone-300 hover:bg-stone-100 text-stone-700 text-xs font-bold uppercase tracking-wider transition-all flex items-center justify-center gap-2"
                    >
                      <Home className="h-4 w-4" />
                      <span>Về Trang Chủ</span>
                    </Link>
                  </>
                ) : (
                  <>
                    <Link
                      to="/rooms"
                      className="w-full py-3 rounded-xl bg-stone-950 hover:bg-stone-800 text-amber-300 text-xs font-bold uppercase tracking-wider transition-all shadow-md flex items-center justify-center gap-2"
                    >
                      <RefreshCw className="h-4 w-4" />
                      <span>Chọn & Đặt Lại Phòng</span>
                    </Link>
                    <Link
                      to="/"
                      className="w-full py-3 rounded-xl border border-stone-300 hover:bg-stone-100 text-stone-700 text-xs font-bold uppercase tracking-wider transition-all flex items-center justify-center gap-2"
                    >
                      <Home className="h-4 w-4" />
                      <span>Về Trang Chủ</span>
                    </Link>
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </main>

      <PublicFooter />
    </div>
  );
};

export default VNPayReturnPage;
