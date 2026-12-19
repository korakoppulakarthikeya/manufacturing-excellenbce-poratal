import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { AuthProvider, useAuth } from './context/AuthContext';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import CustomersPage from './pages/lifecycle/CustomersPage';
import { ProjectsPage, ProjectDetailPage } from './pages/lifecycle/ProjectsPage';
import EngineeringPage from './pages/lifecycle/EngineeringPage';
import NpiPage from './pages/lifecycle/NpiPage';
import ProductionPage from './pages/lifecycle/ProductionPage';
import ManufacturingPage from './pages/lifecycle/ManufacturingPage';
import QualityPage from './pages/quality/QualityPage';
import CompliancePage from './pages/quality/CompliancePage';
import ProcurementPage from './pages/supplychain/ProcurementPage';
import InventoryPage from './pages/supplychain/InventoryPage';
import ShipmentsPage from './pages/supplychain/ShipmentsPage';
import ServicePage from './pages/service/ServicePage';
import CollaborationPage from './pages/collab/CollaborationPage';
import NotificationsPage from './pages/collab/NotificationsPage';
import SearchPage from './pages/collab/SearchPage';
import ExportsPage from './pages/collab/ExportsPage';
import ReportsPage from './pages/collab/ReportsPage';
import AdminUsersPage from './pages/admin/AdminUsersPage';
import AdminRolesPage from './pages/admin/AdminRolesPage';
import AuditLogsPage from './pages/admin/AuditLogsPage';

function Unauthorized() {
  return (
    <div className="card p-10 text-center max-w-md mx-auto mt-10">
      <ShieldAlert className="w-10 h-10 text-rose-500 mx-auto mb-3" />
      <h2 className="text-lg font-semibold">Access Denied</h2>
      <p className="text-xs text-slate-500 mt-1">
        Your assigned role does not have permission to view this module. Contact your administrator to request access.
      </p>
    </div>
  );
}

function ProtectedRoute({ children, module, action = 'view' }) {
  const { user, loading, hasPermission } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 text-sm text-slate-500">
        Loading Enterprise Portal…
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (module && !hasPermission(module, action)) return <Unauthorized />;
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <Layout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="customers" element={<ProtectedRoute module="customers"><CustomersPage /></ProtectedRoute>} />
            <Route path="projects" element={<ProtectedRoute module="projects"><ProjectsPage /></ProtectedRoute>} />
            <Route path="projects/:id" element={<ProtectedRoute module="projects"><ProjectDetailPage /></ProtectedRoute>} />
            <Route path="engineering" element={<ProtectedRoute module="engineering"><EngineeringPage /></ProtectedRoute>} />
            <Route path="npi" element={<ProtectedRoute module="npi"><NpiPage /></ProtectedRoute>} />
            <Route path="production" element={<ProtectedRoute module="production"><ProductionPage /></ProtectedRoute>} />
            <Route path="manufacturing" element={<ProtectedRoute module="manufacturing"><ManufacturingPage /></ProtectedRoute>} />
            <Route path="quality" element={<ProtectedRoute module="quality"><QualityPage /></ProtectedRoute>} />
            <Route path="compliance" element={<ProtectedRoute module="compliance"><CompliancePage /></ProtectedRoute>} />
            <Route path="procurement" element={<ProtectedRoute module="procurement"><ProcurementPage /></ProtectedRoute>} />
            <Route path="inventory" element={<ProtectedRoute module="inventory"><InventoryPage /></ProtectedRoute>} />
            <Route path="shipments" element={<ProtectedRoute module="shipments"><ShipmentsPage /></ProtectedRoute>} />
            <Route path="service" element={<ProtectedRoute module="service"><ServicePage /></ProtectedRoute>} />
            <Route path="collaboration" element={<CollaborationPage />} />
            <Route path="notifications" element={<NotificationsPage />} />
            <Route path="search" element={<SearchPage />} />
            <Route path="exports" element={<ProtectedRoute module="exports"><ExportsPage /></ProtectedRoute>} />
            <Route path="reports" element={<ProtectedRoute module="reports"><ReportsPage /></ProtectedRoute>} />
            <Route path="admin/users" element={<ProtectedRoute module="admin"><AdminUsersPage /></ProtectedRoute>} />
            <Route path="admin/roles" element={<ProtectedRoute module="admin"><AdminRolesPage /></ProtectedRoute>} />
            <Route path="audit" element={<ProtectedRoute module="audit"><AuditLogsPage /></ProtectedRoute>} />
          </Route>
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
