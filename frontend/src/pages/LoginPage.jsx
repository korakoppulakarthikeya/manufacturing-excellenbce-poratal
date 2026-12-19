import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ShieldCheck, Lock, Mail, Building2, Layers, ArrowRight } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const DEMO_ACCOUNTS = [
  { group: 'Admin Portal', email: 'admin@elcp.com', label: 'System Admin', desc: 'All customers & RBAC' },
  { group: 'Customer A (Apex)', email: 'apex.pm@apexaero.com', label: 'Program Manager', desc: 'Apex Aerospace only' },
  { group: 'Customer A (Apex)', email: 'apex.eng@apexaero.com', label: 'Engineering', desc: 'ECO/BOM/Specs' },
  { group: 'Customer A (Apex)', email: 'apex.quality@apexaero.com', label: 'Quality Lead', desc: 'NCR/Compliance' },
  { group: 'Customer A (Apex)', email: 'apex.supply@apexaero.com', label: 'Supply Chain', desc: 'PO/Shipments' },
  { group: 'Customer B (Nova)', email: 'nova.pm@novaauto.com', label: 'Program Manager', desc: 'Nova Auto only' },
  { group: 'Internal Ops', email: 'csm@elcp.com', label: 'Account Team', desc: 'Apex & Nova assigned' },
  { group: 'Internal Ops', email: 'planning@elcp.com', label: 'Prod. Planning', desc: 'Orders & NPI' },
  { group: 'Internal Ops', email: 'quality@elcp.com', label: 'Quality Eng.', desc: 'SPC/CAPA/8D' },
  { group: 'Internal Ops', email: 'mfg@elcp.com', label: 'Manufacturing', desc: 'AOI/X-Ray/Lines' },
  { group: 'Internal Ops', email: 'logistics@elcp.com', label: 'Logistics', desc: 'Stock & Shipments' },
  { group: 'Internal Ops', email: 'tech@elcp.com', label: 'Repair Tech', desc: 'RMA & Repairs' },
];

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('admin@elcp.com');
  const [password, setPassword] = useState('Password@123');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(email, password);
      navigate('/dashboard');
    } catch (err) {
      setError(err.response?.data?.error || 'Sign-in failed. Please verify your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-12 bg-slate-50 dark:bg-slate-950">
      {/* Left Enterprise Brand Panel */}
      <div className="hidden lg:flex lg:col-span-5 bg-navy-900 text-white p-10 flex-col justify-between relative overflow-hidden">
        <div className="absolute inset-0 opacity-10 bg-[radial-gradient(circle_at_top_right,_#38bdf8,_transparent_55%)]" />
        <div className="relative">
          <div className="flex items-center gap-3 mb-10">
            <div className="w-10 h-10 rounded-xl bg-sky-600 flex items-center justify-center font-bold text-lg">
              EL
            </div>
            <div>
              <h1 className="text-lg font-semibold leading-tight">ELCP Enterprise</h1>
              <p className="text-xs text-sky-300">Lifecycle Management & Collaboration</p>
            </div>
          </div>

          <h2 className="text-3xl font-bold leading-tight tracking-tight">
            Unified Visibility Across Every Product Lifecycle Stage
          </h2>
          <p className="text-sm text-slate-300 mt-4 leading-relaxed">
            Connect R&D engineering, NPI stage-gates, production planning, quality compliance,
            supply chain logistics, and after-sales repair within a strictly segregated multi-tenant portal.
          </p>

          <div className="mt-8 space-y-4">
            <div className="flex items-start gap-3">
              <ShieldCheck className="w-5 h-5 text-sky-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-semibold">Strict Multi-Tenant Segregation</p>
                <p className="text-xs text-slate-400">Backend-enforced customer isolation and document visibility controls.</p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <Layers className="w-5 h-5 text-sky-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-semibold">Granular RBAC Authorization</p>
                <p className="text-xs text-slate-400">Module, action, department, and temporary access governance.</p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <Building2 className="w-5 h-5 text-sky-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-semibold">Real-Time Socket.IO Sync</p>
                <p className="text-xs text-slate-400">Live updates on ECOs, production runs, quality alerts, and shipments.</p>
              </div>
            </div>
          </div>
        </div>
        <p className="relative text-xs text-slate-400">
          AS9100 · IATF 16949 · ISO 9001 · FDA 21 CFR 820 Ready
        </p>
      </div>

      {/* Right Sign-in + Demo Selector */}
      <div className="lg:col-span-7 flex items-center justify-center p-6 md:p-10">
        <div className="w-full max-w-xl space-y-6">
          <div className="card p-6 md:p-8 shadow-md">
            <div className="mb-6">
              <h2 className="text-xl font-semibold text-slate-900 dark:text-white">Sign in to Portal</h2>
              <p className="text-xs text-slate-500 mt-1">
                Authenticate with your enterprise account. Permissions load dynamically from the server.
              </p>
            </div>

            {error && (
              <div className="mb-4 px-3.5 py-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="label">Work Email</label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="input-field pl-9"
                    placeholder="name@company.com"
                  />
                </div>
              </div>
              <div>
                <label className="label">Password</label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="input-field pl-9"
                  />
                </div>
              </div>
              <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
                {submitting ? 'Authenticating…' : 'Sign In'}
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>
          </div>

          {/* Demo Accounts Quick-Fill */}
          <div className="card p-4">
            <div className="flex items-center justify-between mb-2.5">
              <p className="text-xs font-semibold text-slate-700 dark:text-slate-300">Demo Accounts (Quick-Fill)</p>
              <span className="text-[11px] text-slate-500">Password: <code className="px-1.5 py-0.5 bg-slate-100 dark:bg-slate-800 rounded">Password@123</code></span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => { setEmail(acc.email); setPassword('Password@123'); setError(''); }}
                  className={`text-left p-2 rounded-lg border text-[11px] transition-colors ${
                    email === acc.email
                      ? 'border-sky-500 bg-sky-50 dark:bg-sky-950/40'
                      : 'border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700'
                  }`}
                >
                  <p className="font-semibold text-slate-900 dark:text-white truncate">{acc.label}</p>
                  <p className="text-[10px] text-sky-700 dark:text-sky-400 truncate">{acc.group}</p>
                  <p className="text-[10px] text-slate-500 truncate">{acc.desc}</p>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
