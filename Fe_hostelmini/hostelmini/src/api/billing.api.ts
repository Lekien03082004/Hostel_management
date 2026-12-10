import apiClient from './client';
import type { Invoice, Payment } from '../types';

export interface InvoiceQueryParams {
  booking?: number | string;
  status?: string;
  search?: string;
}

export interface PaymentPayload {
  invoice: number;
  payment_method: 'cash' | 'bank_transfer' | 'credit_card' | 'e_wallet' | 'vnpay' | 'other' | string;
  payment_type: 'deposit' | 'partial' | 'full' | 'refund' | string;
  amount: number;
  reference_no?: string;
  note?: string;
}

export interface VNPayReturnResponse {
  success: boolean;
  is_deposit?: boolean;
  checkout_completed?: boolean;
  checkout_pending_confirmation?: boolean;
  message?: string;
  booking_code?: string;
  invoice_code?: string;
  amount?: number | string;
  transaction_no?: string;
  bank_code?: string;
  pay_date?: string;
}

export interface BranchRevenueReport {
  branch_id: number;
  branch_name: string;
  branch_code: string;
  total_revenue: number;
  room_revenue: number;
  service_revenue: number;
  paid_amount: number;
  remaining_amount: number;
  invoices_count: number;
  percentage: number;
}

export interface MonthlyTrendItem {
  month: number;
  label: string;
  total_revenue: number;
  room_revenue: number;
  service_revenue: number;
  paid_amount: number;
  invoices_count: number;
  by_branch: Record<string, number>;
}

export interface ServiceCategoryRevenue {
  category: string;
  category_name: string;
  amount: number;
}

export interface PaymentMethodRevenue {
  method: string;
  method_name: string;
  amount: number;
}

export interface RevenueAnalyticsResponse {
  year: number;
  month: string | number;
  branch_id: string | number;
  total_revenue: number;
  room_revenue: number;
  service_revenue: number;
  paid_amount: number;
  remaining_amount: number;
  invoices_count: number;
  branch_reports: BranchRevenueReport[];
  monthly_trend: MonthlyTrendItem[];
  service_categories: ServiceCategoryRevenue[];
  payment_methods: PaymentMethodRevenue[];
  invoices_by_status: Array<{ status: string; label: string; count: number }>;
}

export interface RevenueAnalyticsParams {
  year?: number | string;
  month?: number | string;
  branch_id?: number | string;
}

export const billingApi = {
  // === INVOICES (Hóa đơn) ===
  getInvoices: (params?: InvoiceQueryParams) =>
    apiClient.get<Invoice[]>('/billing/invoices/', { params }),

  getInvoiceById: (id: number | string) =>
    apiClient.get<Invoice>(`/billing/invoices/${id}/`),

  updateInvoice: (id: number | string, data: { discount_amount: number; tax_amount: number }) =>
    apiClient.patch<Invoice>(`/billing/invoices/${id}/`, data),

  deleteInvoice: (id: number | string) =>
    apiClient.delete(`/billing/invoices/${id}/`),

  recalculateInvoice: (id: number | string) =>
    apiClient.post<Invoice>(`/billing/invoices/${id}/recalculate/`),

  // === REVENUE ANALYTICS & REPORTS (Báo cáo doanh thu chuỗi chi nhánh) ===
  getAnalytics: (params?: RevenueAnalyticsParams) =>
    apiClient.get<RevenueAnalyticsResponse>('/billing/invoices/analytics/', { params }),

  // === PAYMENTS (Thanh toán & Thu tiền) ===
  getPayments: (params?: { invoice?: number | string }) =>
    apiClient.get<Payment[]>('/billing/payments/', { params }),

  createPayment: (data: PaymentPayload) =>
    apiClient.post<Payment>('/billing/payments/', data),

  createVNPayDeposit: (booking_code: string) =>
    apiClient.post<{ payment_url: string; amount: number | string; booking_code: string }>(
      '/billing/vnpay/deposit/',
      { booking_code }
    ),

  verifyVNPayReturn: (params: Record<string, string>) =>
    apiClient.post<VNPayReturnResponse>('/billing/vnpay/return/', params),
};

export default billingApi;
