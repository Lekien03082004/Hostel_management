import { billingApi, bookingsApi } from '../api';

export const PENDING_VNPAY_STORAGE_KEY = 'ah_pending_vnpay_booking';

export interface PendingVNPayRecord {
  bookingId: number;
  bookingCode: string;
  invoiceId: number;
  cancelToken: string;
  createdAt: number;
}

export interface PendingVNPayCleanupResult {
  cancelled: boolean;
  paid?: boolean;
  bookingCode?: string;
}

let inFlightCleanup: Promise<PendingVNPayCleanupResult> | null = null;

export const savePendingVNPay = (record: Omit<PendingVNPayRecord, 'createdAt'>): void => {
  try {
    const payload: PendingVNPayRecord = {
      ...record,
      createdAt: Date.now(),
    };
    sessionStorage.setItem(PENDING_VNPAY_STORAGE_KEY, JSON.stringify(payload));
  } catch {
    // Bỏ qua nếu trình duyệt chặn sessionStorage
  }
};

export const clearPendingVNPay = (): void => {
  try {
    sessionStorage.removeItem(PENDING_VNPAY_STORAGE_KEY);
  } catch {
    // Bỏ qua
  }
};

/**
 * Kiểm tra xem trước đó người dùng có rời sang cổng VNPAY nhưng quay lại (Back)
 * mà chưa đi qua /payment/vnpay-return hay chưa. Nếu hóa đơn vẫn chưa thanh toán cọc,
 * tự động hủy đơn tạm để giải phóng phòng và tránh báo "Đã đặt phòng" trong Admin.
 */
export const cleanupPendingVNPay = (): Promise<PendingVNPayCleanupResult> => {
  if (inFlightCleanup) return inFlightCleanup;

  inFlightCleanup = (async (): Promise<PendingVNPayCleanupResult> => {
    try {
      if (typeof window === 'undefined') return { cancelled: false };
      if (window.location.pathname === '/payment/vnpay-return') {
        return { cancelled: false };
      }

      const raw = sessionStorage.getItem(PENDING_VNPAY_STORAGE_KEY);
      if (!raw) return { cancelled: false };

      let record: PendingVNPayRecord | null = null;
      try {
        record = JSON.parse(raw);
      } catch {
        clearPendingVNPay();
        return { cancelled: false };
      }

      if (!record?.bookingId || !record?.invoiceId || !record?.cancelToken) {
        clearPendingVNPay();
        return { cancelled: false };
      }

      try {
        const invRes = await billingApi.getInvoiceById(record.invoiceId);
        if (invRes.data?.is_deposit_paid || invRes.data?.status === 'cancelled') {
          clearPendingVNPay();
          return {
            cancelled: false,
            paid: Boolean(invRes.data?.is_deposit_paid),
            bookingCode: record.bookingCode,
          };
        }
      } catch {
        // Nếu không kiểm tra được hóa đơn thì tiếp tục thử hủy đơn tạm
      }

      try {
        await bookingsApi.cancelPending(record.cancelToken);
        clearPendingVNPay();
        return { cancelled: true, bookingCode: record.bookingCode };
      } catch {
        // Giữ cancel token để thử lại khi trình duyệt quay lại hoặc mở ứng dụng.
        return { cancelled: false };
      }
    } finally {
      inFlightCleanup = null;
    }
  })();

  return inFlightCleanup;
};
