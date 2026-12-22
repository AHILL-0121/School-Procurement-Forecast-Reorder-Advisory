import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Boxes,
  Package,
  Truck,
  Upload,
  CalendarDays,
  ClipboardList,
  FileText,
  TrendingUp,
  AlertTriangle,
  ShoppingCart,
  PackageCheck,
  BarChart3,
  Users,
  LogOut,
  Menu,
  X,
  Building2,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  roles: string[];
}

const NAV_ITEMS: NavItem[] = [
  { to: '/dashboard', label: 'Dashboard', icon: <LayoutDashboard className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'store_keeper', 'principal'] },
  { to: '/inventory', label: 'Inventory', icon: <Boxes className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'store_keeper', 'principal'] },
  { to: '/catalogue', label: 'Item Catalogue', icon: <Package className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'store_keeper', 'principal'] },
  { to: '/suppliers', label: 'Suppliers', icon: <Truck className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'principal'] },
  { to: '/usage-import', label: 'Usage Import', icon: <Upload className="w-4 h-4" />, roles: ['admin', 'purchase_officer'] },
  { to: '/calendar', label: 'School Calendar', icon: <CalendarDays className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'principal', 'store_keeper'] },
  { to: '/purchase-requests', label: 'Purchase Requests', icon: <ClipboardList className="w-4 h-4" />, roles: ['admin', 'purchase_officer'] },
  { to: '/quotations', label: 'Quotations & OCR', icon: <FileText className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'principal'] },
  { to: '/forecasting', label: 'AI Forecasting', icon: <TrendingUp className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'principal'] },
  { to: '/reorder-advisory', label: 'Reorder Advisory', icon: <AlertTriangle className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'principal'] },
  { to: '/purchase-orders', label: 'Purchase Orders', icon: <ShoppingCart className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'principal', 'store_keeper'] },
  { to: '/goods-receiving', label: 'Goods Receiving', icon: <PackageCheck className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'store_keeper'] },
  { to: '/reports', label: 'Reports & Assistant', icon: <BarChart3 className="w-4 h-4" />, roles: ['admin', 'purchase_officer', 'principal'] },
  { to: '/users', label: 'Users & Settings', icon: <Users className="w-4 h-4" />, roles: ['admin'] },
];

export const AppLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const visibleNav = NAV_ITEMS.filter((n) => user && n.roles.includes(user.role));

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 lg:hidden no-print"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen w-64 bg-navy-900 text-slate-100 flex flex-col transition-transform duration-200 no-print ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-navy-800">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-blue-500 flex items-center justify-center shrink-0">
              <Sparkles className="w-4 h-4 text-white" />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-bold leading-tight truncate text-white">ProcureAI</p>
              <p className="text-[10px] text-navy-300 truncate">School Procurement Workbench</p>
            </div>
          </div>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden text-navy-300 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto sidebar-scroll px-3 py-3 space-y-0.5">
          {visibleNav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${
                  isActive
                    ? 'bg-blue-600 text-white shadow-sm'
                    : 'text-navy-200 hover:bg-navy-800 hover:text-white'
                }`
              }
            >
              {item.icon}
              <span className="truncate">{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t border-navy-800">
          <div className="px-3 py-2 rounded-lg bg-navy-800/70 mb-2">
            <p className="text-xs font-semibold text-white truncate">{user?.full_name}</p>
            <p className="text-[11px] text-blue-300 capitalize">{user?.role_display_name}</p>
            <p className="text-[10px] text-navy-300 flex items-center gap-1 mt-1 truncate">
              <Building2 className="w-3 h-3 shrink-0" />
              {user?.assigned_school_name || 'All 3 Schools (Central Office)'}
            </p>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-navy-200 hover:bg-navy-800 hover:text-white transition"
          >
            <LogOut className="w-4 h-4" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-20 bg-white border-b border-slate-200 px-4 lg:px-6 h-14 flex items-center justify-between no-print">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-1.5 rounded-md text-slate-600 hover:bg-slate-100"
            >
              <Menu className="w-5 h-5" />
            </button>
            <span className="text-sm font-semibold text-slate-800 truncate">
              School Procurement Forecast &amp; Reorder Advisory Workbench
            </span>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-navy-50 text-navy-700 text-xs font-medium">
              <Building2 className="w-3.5 h-3.5" />
              {user?.assigned_school_code || 'ALL SCHOOLS'}
            </span>
            <span className="text-xs px-2.5 py-1 rounded-full bg-blue-50 text-blue-700 font-medium">
              {user?.role_display_name}
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
