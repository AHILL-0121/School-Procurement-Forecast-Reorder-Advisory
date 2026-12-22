import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { useAuth } from './context/AuthContext';
import { AppLayout } from './layouts/AppLayout';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { InventoryPage } from './pages/InventoryPage';
import { CataloguePage } from './pages/CataloguePage';
import { SuppliersPage } from './pages/SuppliersPage';
import { UsageImportPage } from './pages/UsageImportPage';
import { CalendarPage } from './pages/CalendarPage';
import { PurchaseRequestsPage } from './pages/PurchaseRequestsPage';
import { QuotationsPage } from './pages/QuotationsPage';
import { ForecastingPage } from './pages/ForecastingPage';
import { ReorderAdvisoryPage } from './pages/ReorderAdvisoryPage';
import { PurchaseOrdersPage } from './pages/PurchaseOrdersPage';
import { GoodsReceivingPage } from './pages/GoodsReceivingPage';
import { ReportsAssistantPage } from './pages/ReportsAssistantPage';
import { UsersSettingsPage } from './pages/UsersSettingsPage';
import { LoadingState } from './components/ui';

const ProtectedRoute: React.FC<{ roles?: string[]; children: React.ReactNode }> = ({ roles, children }) => {
  const { user, loading } = useAuth();
  if (loading) return <LoadingState label="Authenticating..." />;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/dashboard" replace />;
  return <>{children}</>;
};

export default function App() {
  const { user, loading } = useAuth();

  if (loading) return <LoadingState label="Starting workbench..." />;

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/dashboard" replace /> : <LoginPage />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="inventory" element={<InventoryPage />} />
        <Route path="catalogue" element={<CataloguePage />} />
        <Route
          path="suppliers"
          element={
            <ProtectedRoute roles={['admin', 'purchase_officer', 'principal']}>
              <SuppliersPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="usage-import"
          element={
            <ProtectedRoute roles={['admin', 'purchase_officer']}>
              <UsageImportPage />
            </ProtectedRoute>
          }
        />
        <Route path="calendar" element={<CalendarPage />} />
        <Route
          path="purchase-requests"
          element={
            <ProtectedRoute roles={['admin', 'purchase_officer']}>
              <PurchaseRequestsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="quotations"
          element={
            <ProtectedRoute roles={['admin', 'purchase_officer', 'principal']}>
              <QuotationsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="forecasting"
          element={
            <ProtectedRoute roles={['admin', 'purchase_officer', 'principal']}>
              <ForecastingPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="reorder-advisory"
          element={
            <ProtectedRoute roles={['admin', 'purchase_officer', 'principal']}>
              <ReorderAdvisoryPage />
            </ProtectedRoute>
          }
        />
        <Route path="purchase-orders" element={<PurchaseOrdersPage />} />
        <Route
          path="goods-receiving"
          element={
            <ProtectedRoute roles={['admin', 'purchase_officer', 'store_keeper']}>
              <GoodsReceivingPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="reports"
          element={
            <ProtectedRoute roles={['admin', 'purchase_officer', 'principal']}>
              <ReportsAssistantPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="users"
          element={
            <ProtectedRoute roles={['admin']}>
              <UsersSettingsPage />
            </ProtectedRoute>
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
