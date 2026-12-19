import React, { useState, useEffect, useMemo } from 'react';
import { NavLink, useLocation, useNavigate, Outlet } from 'react-router-dom';
import {
  LayoutDashboard, Users, FolderKanban, Cpu, Rocket, Factory, Activity,
  ShieldCheck, FileCheck2, ShoppingCart, Boxes, Truck, Wrench, MessageSquare,
  Bell, Search, Package, BarChart3, History, UserCog, Shield, Sun, Moon,
  ChevronLeft, ChevronRight, LogOut, Menu, X, Wifi, WifiOff, ChevronDown
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import api from '../api/client';

const NAV_GROUPS = [
  {
    label: 'Overview',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, always: true },
      { to: '/search', label: 'Historical Search', icon: Search, always: true },
      { to: '/notifications', label: 'Notifications', icon: Bell, always: true, badge: true },
    ],
  },
  {
    label: 'Customer & Lifecycle',
    items: [
      { to: '/customers', label: 'Customers', icon: Users, perm: ['customers', 'view'] },
      { to: '/projects', label: 'Projects & Tasks', icon: FolderKanban, perm: ['projects', 'view'] },
      { to: '/engineering', label: 'R&D / Engineering', icon: Cpu, perm: ['engineering', 'view'] },
      { to: '/npi', label: 'NPI Stage-Gate', icon: Rocket, perm: ['npi', 'view'] },
    ],
  },
  {
    label: 'Operations & Quality',
    items: [
      { to: '/production', label: 'Production Planning', icon: Factory, perm: ['production', 'view'] },
      { to: '/manufacturing', label: 'Manufacturing Ops', icon: Activity, perm: ['manufacturing', 'view'] },
      { to: '/quality', label: 'Quality & CAPA', icon: ShieldCheck, perm: ['quality', 'view'] },
      { to: '/compliance', label: 'Compliance Docs', icon: FileCheck2, perm: ['compliance', 'view'] },
    ],
  },
  {
    label: 'Supply Chain & Service',
    items: [
      { to: '/procurement', label: 'Procurement & POs', icon: ShoppingCart, perm: ['procurement', 'view'] },
      { to: '/inventory', label: 'Inventory', icon: Boxes, perm: ['inventory', 'view'] },
      { to: '/shipments', label: 'Logistics & Shipments', icon: Truck, perm: ['shipments', 'view'] },
      { to: '/service', label: 'After-Sales & RMA', icon: Wrench, perm: ['service', 'view'] },
    ],
  },
  {
    label: 'Collaboration & Data',
    items: [
      { to: '/collaboration', label: 'Collab & Knowledge', icon: MessageSquare, always: true },
      { to: '/exports', label: 'Bulk ZIP Packages', icon: Package, perm: ['exports', 'view'] },
      { to: '/reports', label: 'Reports & Analytics', icon: BarChart3, perm: ['reports', 'view'] },
    ],
  },
  {
    label: 'Administration',
    items: [
      { to: '/admin/users', label: 'Users & Tenant Access', icon: UserCog, perm: ['admin', 'view'] },
      { to: '/admin/roles', label: 'Roles & Permissions', icon: Shield, perm: ['admin', 'view'] },
      { to: '/audit', label: 'Audit Logs', icon: History, perm: ['audit', 'view'] },
    ],
  },
];

export default function Layout() {
  const { user, hasPermission, logout, darkMode, setDarkMode, unreadCount, setUnreadCount, socketConnected } = useAuth();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [quickQuery, setQuickQuery] = useState('');
  const [showProfile, setShowProfile] = useState(false);
  const [showNotifs, setShowNotifs] = useState(false);
  const [recentNotifs, setRecentNotifs] = useState([]);
  const location = useLocation();
  const navigate = useNavigate();

  // Dynamically filter navigation based strictly on backend-issued permissions
  const filteredGroups = useMemo(() => {
    return NAV_GROUPS.map((group) => ({
      ...group,
      items: group.items.filter((item) => item.always || (item.perm && hasPermission(item.perm[0], item.perm[1]))),
    })).filter((g) => g.items.length > 0);
  }, [hasPermission]);

  // Breadcrumbs
  const crumbs = useMemo(() => {
    const parts = location.pathname.split('/').filter(Boolean);
    return parts.map((p, idx) => ({
      label: p.replace(/-/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
      path: '/' + parts.slice(0, idx + 1).join('/'),
    }));
  }, [location.pathname]);

  useEffect(() => {
    setMobileOpen(false);
    setShowProfile(false);
    setShowNotifs(false);
  }, [location.pathname]);

  const openNotifs = async () => {
    const next = !showNotifs;
    setShowNotifs(next);
    if (next) {
      try {
        const res = await api.get('/notifications?per_page=8');
        setRecentNotifs(res.data.items || []);
        setUnreadCount(res.data.unread_count || 0);
      } catch {}
    }
  };

  const handleNotifClick = async (n) => {
    if (!n.is_read) {
      try {
        await api.post(`/notifications/${n.id}/read`);
        setUnreadCount((c) => Math.max(0, c - 1));
      } catch {}
    }
    setShowNotifs(false);
    if (n.link_path) navigate(n.link_path);
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    if (quickQuery.trim()) {
      navigate(`/search?q=${encodeURIComponent(quickQuery.trim())}`);
    } else {
      navigate('/search');
    }
  };

  const portalLabel =
    user?.portal_type === 'admin'
      ? 'Admin Portal'
      : user?.portal_type === 'customer'
      ? 'Customer Portal'
      : 'Internal Ops Portal';

  const SidebarBody = () => (
    <div className="flex flex-col h-full bg-navy-900 text-slate-200">
      {/* Brand */}
      <div className="h-14 px-3.5 flex items-center justify-between border-b border-navy-800 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-sky-600 flex items-center justify-center font-bold text-white text-sm shrink-0">
            EL
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <p className="text-sm font-semibold text-white truncate leading-tight">ELCP Portal</p>
              <p className="text-[10px] text-sky-300 uppercase tracking-wider truncate">{portalLabel}</p>
            </div>
          )}
        </div>
        <button
          onClick={() => setCollapsed((c) => !c)}
          className="hidden lg:inline-flex p-1 rounded text-slate-400 hover:text-white hover:bg-navy-800"
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>
      </div>

      {/* Customer Tenant Banner */}
      {!collapsed && user?.portal_type === 'customer' && (
        <div className="mx-3 mt-3 px-2.5 py-2 rounded-lg bg-navy-800/80 border border-navy-700 text-[11px]">
          <p className="text-slate-400 uppercase tracking-wider text-[10px]">Tenant Scope</p>
          <p className="font-semibold text-white truncate">{user.primary_customer_name}</p>
          <p className="text-sky-300 text-[10px]">{user.primary_customer_code}</p>
        </div>
      )}

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-4">
        {filteredGroups.map((group) => (
          <div key={group.label}>
            {!collapsed && (
              <p className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                {group.label}
              </p>
            )}
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    title={collapsed ? item.label : undefined}
                    className={({ isActive }) =>
                      `flex items-center justify-between gap-2.5 px-2.5 py-2 rounded-lg text-[13px] font-medium transition-colors ${
                        isActive
                          ? 'bg-sky-600 text-white shadow-sm'
                          : 'text-slate-300 hover:bg-navy-800 hover:text-white'
                      }`
                    }
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <Icon className="w-4 h-4 shrink-0" />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </span>
                    {!collapsed && item.badge && unreadCount > 0 && (
                      <span className="px-1.5 py-0.5 text-[10px] font-bold bg-rose-500 text-white rounded-full">
                        {unreadCount > 99 ? '99+' : unreadCount}
                      </span>
                    )}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Connection status */}
      {!collapsed && (
        <div className="px-3.5 py-2.5 border-t border-navy-800 flex items-center justify-between text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1.5">
            {socketConnected ? (
              <>
                <Wifi className="w-3.5 h-3.5 text-emerald-400" />
                <span className="text-emerald-300">Live Sync Active</span>
              </>
            ) : (
              <>
                <WifiOff className="w-3.5 h-3.5 text-amber-400" />
                <span>Reconnecting…</span>
              </>
            )}
          </span>
          <span className="text-[10px] text-slate-500">v2.0</span>
        </div>
      )}
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950">
      {/* Desktop Sidebar */}
      <aside className={`hidden lg:flex flex-col shrink-0 transition-all duration-200 sticky top-0 h-screen ${collapsed ? 'w-[68px]' : 'w-60'}`}>
        <SidebarBody />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 h-full shadow-2xl">
            <SidebarBody />
          </div>
          <div className="flex-1 bg-slate-950/50" onClick={() => setMobileOpen(false)}>
            <button className="m-3 p-2 bg-white rounded-full shadow">
              <X className="w-4 h-4 text-slate-700" />
            </button>
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="h-14 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 sticky top-0 z-30 px-4 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button onClick={() => setMobileOpen(true)} className="lg:hidden p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
              <Menu className="w-5 h-5" />
            </button>
            <div className="hidden sm:flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400 truncate">
              <NavLink to="/dashboard" className="hover:text-slate-900 dark:hover:text-white font-medium">ELCP</NavLink>
              {crumbs.map((c) => (
                <React.Fragment key={c.path}>
                  <span>/</span>
                  <NavLink to={c.path} className="hover:text-slate-900 dark:hover:text-white last:text-slate-900 dark:last:text-white last:font-semibold">
                    {c.label}
                  </NavLink>
                </React.Fragment>
              ))}
            </div>
          </div>

          <form onSubmit={handleSearchSubmit} className="flex-1 max-w-md hidden md:block">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={quickQuery}
                onChange={(e) => setQuickQuery(e.target.value)}
                placeholder="Global search projects, ECOs, POs, NCRs, RMAs..."
                className="input-field pl-9 py-1.5 text-xs bg-slate-50 dark:bg-slate-800"
              />
            </div>
          </form>

          <div className="flex items-center gap-2">
            {/* Theme toggle */}
            <button
              onClick={() => setDarkMode((d) => !d)}
              className="p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              title="Toggle light/dark theme"
            >
              {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            {/* Notifications */}
            <div className="relative">
              <button
                onClick={openNotifs}
                className="p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 relative"
                title="Notifications"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 text-[10px] font-bold bg-rose-600 text-white rounded-full flex items-center justify-center">
                    {unreadCount > 99 ? '99+' : unreadCount}
                  </span>
                )}
              </button>
              {showNotifs && (
                <div className="absolute right-0 top-11 w-80 card shadow-xl z-40 overflow-hidden">
                  <div className="px-3.5 py-2.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
                    <span className="text-xs font-semibold">Notifications</span>
                    <button onClick={() => { setShowNotifs(false); navigate('/notifications'); }} className="text-[11px] text-sky-600 hover:underline">
                      View all
                    </button>
                  </div>
                  <div className="max-h-80 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
                    {recentNotifs.length === 0 ? (
                      <p className="p-4 text-xs text-slate-500 text-center">No notifications</p>
                    ) : (
                      recentNotifs.map((n) => (
                        <button
                          key={n.id}
                          onClick={() => handleNotifClick(n)}
                          className={`w-full text-left p-3 hover:bg-slate-50 dark:hover:bg-slate-800/60 ${!n.is_read ? 'bg-sky-50/60 dark:bg-sky-950/20' : ''}`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-slate-900 dark:text-white truncate">{n.title}</span>
                            {!n.is_read && <span className="w-2 h-2 rounded-full bg-sky-600 shrink-0" />}
                          </div>
                          <p className="text-[11px] text-slate-500 mt-0.5 line-clamp-2">{n.message}</p>
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Profile Dropdown */}
            <div className="relative">
              <button
                onClick={() => setShowProfile((p) => !p)}
                className="flex items-center gap-2 pl-2 pr-1.5 py-1 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <div className="w-7 h-7 rounded-full bg-navy-800 dark:bg-sky-600 text-white text-xs font-semibold flex items-center justify-center">
                  {(user?.full_name || 'U').split(' ').map((s) => s[0]).join('').slice(0, 2)}
                </div>
                <div className="hidden md:block text-left leading-tight">
                  <p className="text-xs font-semibold text-slate-900 dark:text-white">{user?.full_name}</p>
                  <p className="text-[10px] text-slate-500">{user?.roles?.[0]?.display_name || user?.department}</p>
                </div>
                <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
              </button>
              {showProfile && (
                <div className="absolute right-0 top-11 w-60 card shadow-xl z-40 p-2">
                  <div className="px-2.5 py-2 border-b border-slate-100 dark:border-slate-800 mb-1">
                    <p className="text-xs font-semibold truncate">{user?.full_name}</p>
                    <p className="text-[11px] text-slate-500 truncate">{user?.email}</p>
                    <span className="inline-block mt-1.5 px-2 py-0.5 text-[10px] font-semibold uppercase rounded bg-navy-50 text-navy-800 dark:bg-sky-950 dark:text-sky-300">
                      {portalLabel}
                    </span>
                  </div>
                  <button
                    onClick={async () => { await logout(); navigate('/login'); }}
                    className="w-full flex items-center gap-2 px-2.5 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded-lg"
                  >
                    <LogOut className="w-3.5 h-3.5" /> Sign out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Page View */}
        <main className="flex-1 p-4 md:p-6 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
