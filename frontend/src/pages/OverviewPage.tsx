import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Bot,
  Building2,
  FileSearch,
  Hospital,
  Play,
  PlusCircle,
  Radar,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertBanner, EmptyState, MetricCard, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { api } from "../services/api";

const CHART_COLORS = ["#22d3ee", "#3b82f6", "#ef4444", "#f59e0b", "#10b981", "#a855f7"];

export const OverviewPage: React.FC = () => {
  const { activeIncidentId, activeIncident, launchDemo, demoBusy, setActiveIncidentId } = useIncidentContext();
  const navigate = useNavigate();
  const [overview, setOverview] = useState<any>(null);
  const [analytics, setAnalytics] = useState<any>(null);
  const [includeDemo, setIncludeDemo] = useState(true);

  useEffect(() => {
    api.getOverview(includeDemo).then(setOverview).catch(() => {});
  }, [includeDemo, activeIncidentId]);

  useEffect(() => {
    if (activeIncidentId) {
      api.getIncidentAnalytics(activeIncidentId).then(setAnalytics).catch(() => {});
    } else {
      setAnalytics(null);
    }
  }, [activeIncidentId]);

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Command Centre Overview"
        subtitle="Real-time operational telemetry derived strictly from persisted database records."
        actions={
          <>
            <label className="flex items-center gap-2 text-xs text-slate-300 bg-slate-900 border border-slate-700 px-3 py-2 rounded-lg cursor-pointer">
              <input
                type="checkbox"
                checked={includeDemo}
                onChange={(e) => setIncludeDemo(e.target.checked)}
                className="accent-cyan-400"
              />
              Include Demo Records
            </label>
            <button
              type="button"
              onClick={() => navigate("/app/activate")}
              className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-3.5 py-2 text-xs font-bold text-slate-950 hover:bg-cyan-400"
            >
              <PlusCircle className="w-4 h-4" aria-hidden="true" />
              Activate Disaster
            </button>
          </>
        }
      />

      {activeIncident?.is_demo && (
        <AlertBanner tone="warning" title="DEMONSTRATION MODE ACTIVE">
          You are currently viewing clearly labelled synthetic flood disaster data. Real operational incidents remain isolated.
        </AlertBanner>
      )}

      {/* 8 Required Dashboard KPIs */}
      <section aria-label="Operational Metrics" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="Active Incidents"
          value={overview?.total_active_incidents ?? 0}
          icon={<Activity className="w-5 h-5" />}
          accent="cyan"
        />
        <MetricCard
          label="Critical Priority Zones"
          value={overview?.critical_priority_zones ?? 0}
          icon={<Radar className="w-5 h-5" />}
          accent="red"
        />
        <MetricCard
          label="Detected People"
          value={overview?.detected_people ?? 0}
          subtext="Requires field verification"
          icon={<Users className="w-5 h-5" />}
          accent="red"
        />
        <MetricCard
          label="Damaged Infrastructure"
          value={overview?.damaged_infrastructure ?? 0}
          subtext="Preliminary + verified obs."
          icon={<Building2 className="w-5 h-5" />}
          accent="amber"
        />
        <MetricCard
          label="Evidence Processed"
          value={overview?.evidence_processed ?? 0}
          icon={<FileSearch className="w-5 h-5" />}
          accent="blue"
        />
        <MetricCard
          label="Emergency Facilities"
          value={overview?.available_facilities ?? 0}
          subtext="Presence only; capacity unverified"
          icon={<Hospital className="w-5 h-5" />}
          accent="emerald"
        />
        <MetricCard
          label="Pending Agent Tasks"
          value={overview?.pending_agent_tasks ?? 0}
          icon={<Bot className="w-5 h-5" />}
          accent="amber"
        />
        <MetricCard
          label="Active Incident Stage"
          value={activeIncident ? activeIncident.activation_stage.split(" ")[0] : "NONE"}
          subtext={activeIncident ? activeIncident.activation_stage : "No incident selected"}
          icon={<AlertTriangle className="w-5 h-5" />}
          accent="cyan"
        />
      </section>

      {!activeIncident ? (
        <EmptyState
          title="No Active Disaster Incident Selected"
          description="Activate a new disaster in under 60 seconds using just location and disaster type, or launch the interactive flood demonstration."
          action={
            <div className="flex flex-wrap justify-center gap-3">
              <button
                type="button"
                onClick={() => navigate("/app/activate")}
                className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-cyan-400"
              >
                Activate Disaster
              </button>
              <button
                type="button"
                onClick={launchDemo}
                disabled={demoBusy}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2 text-xs font-semibold text-slate-100 hover:bg-slate-800"
              >
                <Play className="w-3.5 h-3.5 text-cyan-400" />
                {demoBusy ? "Launching..." : "Launch Live Demonstration"}
              </button>
            </div>
          }
        />
      ) : (
        <>
          {/* Interactive Analytics Charts (PART 20) */}
          <section aria-label="Incident Analytics Charts" className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="rounded-xl bg-[#0b1220] border border-slate-800 p-4 space-y-3">
              <h2 className="text-sm font-semibold text-slate-100">Object Detection Distribution</h2>
              <div className="h-60">
                {analytics?.detection_distribution?.length ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={analytics.detection_distribution}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }} />
                      <Bar dataKey="value" fill="#22d3ee" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <p className="text-xs text-slate-500 pt-20 text-center">No object detections recorded yet.</p>
                )}
              </div>
            </div>

            <div className="rounded-xl bg-[#0b1220] border border-slate-800 p-4 space-y-3">
              <h2 className="text-sm font-semibold text-slate-100">Priority &amp; Damage Severity Breakdown</h2>
              <div className="h-60 grid grid-cols-2 gap-2">
                <div>
                  <p className="text-[11px] text-slate-400 text-center mb-1">Priority Zones</p>
                  {analytics?.priority_distribution?.length ? (
                    <ResponsiveContainer width="100%" height="90%">
                      <PieChart>
                        <Pie data={analytics.priority_distribution} dataKey="value" nameKey="name" innerRadius={32} outerRadius={60}>
                          {analytics.priority_distribution.map((_: any, idx: number) => (
                            <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 11 }} />
                      </PieChart>
                    </ResponsiveContainer>
                  ) : (
                    <p className="text-xs text-slate-500 pt-16 text-center">No zones</p>
                  )}
                </div>
                <div>
                  <p className="text-[11px] text-slate-400 text-center mb-1">Damage Observations</p>
                  {analytics?.damage_distribution?.length ? (
                    <ResponsiveContainer width="100%" height="90%">
                      <PieChart>
                        <Pie data={analytics.damage_distribution} dataKey="value" nameKey="name" innerRadius={32} outerRadius={60}>
                          {analytics.damage_distribution.map((_: any, idx: number) => (
                            <Cell key={idx} fill={CHART_COLORS[(idx + 2) % CHART_COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 11 }} />
                      </PieChart>
                    </ResponsiveContainer>
                  ) : (
                    <p className="text-xs text-slate-500 pt-16 text-center">No damage obs.</p>
                  )}
                </div>
              </div>
            </div>

            <div className="rounded-xl bg-[#0b1220] border border-slate-800 p-4 space-y-3">
              <h2 className="text-sm font-semibold text-slate-100">Multi-Agent Execution Time (ms)</h2>
              <div className="h-56">
                {analytics?.agent_execution?.length ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={analytics.agent_execution} layout="vertical">
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis type="number" stroke="#94a3b8" fontSize={11} />
                      <YAxis dataKey="agent" type="category" stroke="#94a3b8" fontSize={10} width={125} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }} />
                      <Bar dataKey="ms" fill="#3b82f6" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <p className="text-xs text-slate-500 pt-16 text-center">Run Multi-Agent Command to capture metrics.</p>
                )}
              </div>
            </div>

            <div className="rounded-xl bg-[#0b1220] border border-slate-800 p-4 space-y-3">
              <h2 className="text-sm font-semibold text-slate-100">Resource Allocation &amp; Geographic Risk</h2>
              <div className="h-56">
                {analytics?.geographic_risk?.length ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={analytics.geographic_risk}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="zone" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} domain={[0, 100]} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }} />
                      <Bar dataKey="priority" name="Priority Score" fill="#ef4444" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <p className="text-xs text-slate-500 pt-16 text-center">No scored priority zones yet.</p>
                )}
              </div>
            </div>
          </section>
        </>
      )}

      {/* Latest Incident Updates */}
      <section aria-label="Latest Incident Updates" className="rounded-xl bg-[#0b1220] border border-slate-800 p-4 space-y-3">
        <h2 className="text-sm font-semibold text-slate-100">Latest Incident Updates</h2>
        {overview?.latest_updates?.length ? (
          <div className="divide-y divide-slate-800">
            {overview.latest_updates.map((u: any) => (
              <div key={u.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setActiveIncidentId(u.id)}
                    className="font-mono text-cyan-300 hover:underline font-semibold"
                  >
                    {u.id}
                  </button>
                  <span className="text-slate-200 font-medium">{u.title}</span>
                  {u.is_demo && <StatusBadge label="DEMO" tone="demo" />}
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge label={u.disaster_type.toUpperCase()} tone="warning" />
                  <StatusBadge label={u.activation_stage} tone="info" />
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-400">No incident updates yet.</p>
        )}
      </section>
    </div>
  );
};
