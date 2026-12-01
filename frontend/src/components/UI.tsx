import React from "react";
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from "lucide-react";

export const StatusBadge: React.FC<{
  label: string;
  tone?: "critical" | "warning" | "verified" | "info" | "neutral" | "demo";
}> = ({ label, tone = "neutral" }) => {
  const styles: Record<string, string> = {
    critical: "bg-red-500/15 text-red-300 border-red-500/40",
    warning: "bg-amber-500/15 text-amber-300 border-amber-500/40",
    verified: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
    info: "bg-cyan-500/15 text-cyan-300 border-cyan-500/40",
    demo: "bg-purple-500/20 text-purple-200 border-purple-400/50",
    neutral: "bg-slate-800 text-slate-300 border-slate-700",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${styles[tone] || styles.neutral}`}
    >
      {label}
    </span>
  );
};

export const MetricCard: React.FC<{
  label: string;
  value: string | number;
  subtext?: string;
  icon: React.ReactNode;
  accent?: "cyan" | "red" | "amber" | "emerald" | "blue";
}> = ({ label, value, subtext, icon, accent = "cyan" }) => {
  const accentMap: Record<string, string> = {
    cyan: "border-cyan-500/30 text-cyan-300",
    red: "border-red-500/35 text-red-400",
    amber: "border-amber-500/35 text-amber-300",
    emerald: "border-emerald-500/35 text-emerald-300",
    blue: "border-blue-500/35 text-blue-300",
  };
  return (
    <div className="rounded-xl bg-[#0b1220] border border-slate-800 p-4 hover:border-slate-700 transition-colors">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</p>
          <p className="text-2xl font-bold text-slate-100 mt-1 font-mono">{value}</p>
          {subtext && <p className="text-xs text-slate-400 mt-1">{subtext}</p>}
        </div>
        <div className={`p-2.5 rounded-lg bg-slate-900/90 border ${accentMap[accent]}`}>{icon}</div>
      </div>
    </div>
  );
};

export const AlertBanner: React.FC<{
  tone?: "warning" | "info" | "critical" | "verified";
  title?: string;
  children: React.ReactNode;
}> = ({ tone = "info", title, children }) => {
  const palette: Record<string, string> = {
    warning: "bg-amber-950/40 border-amber-500/40 text-amber-200",
    critical: "bg-red-950/40 border-red-500/40 text-red-200",
    verified: "bg-emerald-950/40 border-emerald-500/40 text-emerald-200",
    info: "bg-cyan-950/35 border-cyan-500/35 text-cyan-100",
  };
  const Icon =
    tone === "warning"
      ? AlertTriangle
      : tone === "critical"
      ? ShieldAlert
      : tone === "verified"
      ? CheckCircle2
      : Info;
  return (
    <div role="status" className={`flex items-start gap-3 rounded-xl border p-3.5 text-sm ${palette[tone]}`}>
      <Icon className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
      <div className="space-y-0.5">
        {title && <p className="font-semibold">{title}</p>}
        <div className="text-xs leading-relaxed opacity-90">{children}</div>
      </div>
    </div>
  );
};

export const SectionHeader: React.FC<{
  title: string;
  subtitle: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, actions }) => (
  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-4 border-b border-slate-800/80">
    <div>
      <h1 className="text-xl sm:text-2xl font-bold text-slate-100 tracking-tight">{title}</h1>
      <p className="text-sm text-slate-400 mt-0.5">{subtitle}</p>
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <div className="rounded-xl border border-dashed border-slate-700 bg-[#0b1220]/70 p-8 text-center">
    <h2 className="text-base font-semibold text-slate-200">{title}</h2>
    <p className="text-sm text-slate-400 mt-1 max-w-md mx-auto">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);
