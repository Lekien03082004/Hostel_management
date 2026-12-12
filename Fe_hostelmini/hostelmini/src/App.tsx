import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { useEffect } from 'react';
import { AuthProvider } from './context/AuthContext';
import { ProtectedRoute } from './components/common/ProtectedRoute';
import { AppLayout, PublicLayout } from './components/layout';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { HomePage } from './pages/HomePage';
import { PublicRoomsPage } from './pages/PublicRoomsPage';
import { PublicBranchesPage } from './pages/PublicBranchesPage';
import { BranchesPage } from './pages/BranchesPage';
import { CustomersPage } from './pages/CustomersPage';
import { RoomsPage } from './pages/RoomsPage';
import { BookingsPage } from './pages/BookingsPage';
import { AdminProfilePage } from './pages/AdminProfilePage';
import { UsersPage } from './pages/UsersPage';
import { UserProfilePage } from './pages/UserProfilePage';
import { PublicServicesPage } from './pages/PublicServicesPage';
import { AdminServicesPage } from './pages/AdminServicesPage';
import { AdminRevenuePage } from './pages/AdminRevenuePage';
import { VNPayReturnPage } from './pages/VNPayReturnPage';
import { cleanupPendingVNPay } from './utils/pendingVnpay';

function PendingBookingCleanup() {
  const location = useLocation();
  useEffect(() => {
    void cleanupPendingVNPay();
  }, [location.pathname]);
  useEffect(() => {
    const handlePageShow = () => {
      void cleanupPendingVNPay();
    };
    window.addEventListener('pageshow', handlePageShow);
    return () => window.removeEventListener('pageshow', handlePageShow);
  }, []);
  return null;
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <PendingBookingCleanup />
        <Routes>
          {/* Public Routes with Shared Layout (Auto-inherits PublicHeader & PublicFooter) */}
          <Route element={<PublicLayout />}>
            <Route path="/" element={<HomePage />} />
            <Route path="/rooms" element={<PublicRoomsPage />} />
            <Route path="/branches" element={<PublicBranchesPage />} />
            <Route path="/services" element={<PublicServicesPage />} />
            <Route path="/profile" element={<UserProfilePage />} />
            <Route path="/my-bookings" element={<UserProfilePage />} />
          </Route>

          <Route path="/payment/vnpay-return" element={<VNPayReturnPage />} />

          {/* Standalone Authentication Routes */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* Protected Application & Admin Management Routes */}
          <Route
            element={
              <ProtectedRoute>
                <AppLayout />
              </ProtectedRoute>
            }
          >
            {/* Admin Management Endpoints */}
            <Route path="/admin" element={<Navigate to="/admin/bookings" replace />} />
            <Route path="/admin/revenue" element={<ProtectedRoute allowedRoles={['admin']}><AdminRevenuePage /></ProtectedRoute>} />
            <Route path="/admin/bookings" element={<ProtectedRoute allowedRoles={['admin', 'receptionist', 'manager']}><BookingsPage /></ProtectedRoute>} />
            <Route path="/admin/rooms" element={<ProtectedRoute allowedRoles={['admin', 'receptionist', 'manager']}><RoomsPage /></ProtectedRoute>} />
            <Route path="/admin/services" element={<ProtectedRoute allowedRoles={['admin', 'receptionist', 'manager']}><AdminServicesPage /></ProtectedRoute>} />
            <Route path="/admin/branches" element={<ProtectedRoute allowedRoles={['admin']}><BranchesPage /></ProtectedRoute>} />
            <Route path="/admin/customers" element={<ProtectedRoute allowedRoles={['admin', 'receptionist', 'manager']}><CustomersPage /></ProtectedRoute>} />
            <Route path="/admin/users" element={<ProtectedRoute allowedRoles={['admin']}><UsersPage /></ProtectedRoute>} />
            <Route path="/admin/profile" element={<ProtectedRoute allowedRoles={['admin']}><AdminProfilePage /></ProtectedRoute>} />

            {/* Backward-compatibility Redirects */}
            <Route path="/revenue" element={<Navigate to="/admin/revenue" replace />} />
            <Route path="/bookings" element={<Navigate to="/admin/bookings" replace />} />
            <Route path="/customers" element={<Navigate to="/admin/customers" replace />} />
            <Route path="/users" element={<Navigate to="/admin/users" replace />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
