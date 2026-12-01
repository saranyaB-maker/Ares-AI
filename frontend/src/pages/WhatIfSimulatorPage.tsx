import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { FlaskConical, Play } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertBanner, EmptyState, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { api } from "../services/api";

export const WhatIfSimulatorPage: React.FC = () => {
  const { activeIncidentId } = useIncidentContext();
  const navigate = useNavigate();

  const [teams, setTeams] = useState(4);
  const [ambulances, setAmbulances] = useState(3);
  const [supplies, setSupplies] = useState(5);
  const [strategy, setStrategy] = useState("priority_first");
  const [simResult, setSimResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeIncidentId) return;
    setBusy(true);
    try {
      const res = await api.runSimulator({
        incident_id: activeIncidentId,
        rescue_teams: teams,
        ambulances,
        supply_units: supplies,
        strategy,
      });
      setSimResult(res);
    } finally {
      setBusy(false);
    }
  };

  if (!activeIncidentId) {
    return (
      <EmptyState
        title="No Active Incident"
        description="Activate a disaster or launch Demonstration Mode to run What-If Rescue Simulations."
        action={
          <button
            type="button"
            onClick={() => navigate("/app/activate")}
            className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950"
          >
            Activate Disaster
          </button>
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title="What-If Rescue Deployment Simulator"
        subtitle="Compare alternative deployment strategies under adjustable team, ambulance, and supply constraints."
      />

      <AlertBanner tone="info" title="Planning Simulation Disclaimer">
        This simulator evaluates hypothetical resource allocations against scored priority and rescue-gap zones. It is a planning aid, not a guarantee of rescue outcomes or real-time team availability.
      </AlertBanner>

      <form onSubmit={handleRun} className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
          <div>
            <label htmlFor="sim-teams" className="block text-slate-300 mb-1">
              Rescue Teams: <span className="font-mono text-cyan-300">{teams}</span>
            </label>
            <input
              id="sim-teams"
              type="range"
              min={0}
              max={15}
              value={teams}
              onChange={(e) => setTeams(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
          </div>
          <div>
            <label htmlFor="sim-amb" className="block text-slate-300 mb-1">
              Ambulances: <span className="font-mono text-cyan-300">{ambulances}</span>
            </label>
            <input
              id="sim-amb"
              type="range"
              min={0}
              max={15}
              value={ambulances}
              onChange={(e) => setAmbulances(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
          </div>
          <div>
            <label htmlFor="sim-sup" className="block text-slate-300 mb-1">
              Supply Units: <span className="font-mono text-cyan-300">{supplies}</span>
            </label>
            <input
              id="sim-sup"
              type="range"
              min={0}
              max={20}
              value={supplies}
              onChange={(e) => setSupplies(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
          </div>
          <div>
            <label htmlFor="sim-strategy" className="block text-slate-300 mb-1">Primary Strategy</label>
            <select
              id="sim-strategy"
              value={strategy}
              onChange={(e) => setStrategy(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-slate-100"
            >
              <option value="priority_first">Scenario A: Highest Priority First</option>
              <option value="rescue_gap_first">Scenario B: Largest Rescue Gap First</option>
              <option value="accessibility_constrained">Scenario C: Difficult Accessibility First</option>
            </select>
          </div>
        </div>

        <button
          type="submit"
          disabled={busy}
          className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-2.5 text-xs font-bold text-slate-950 disabled:opacity-50"
        >
          <Play className="w-3.5 h-3.5" />
          {busy ? "Simulating..." : "Run Scenario Comparison"}
        </button>
      </form>

      {simResult && (
        <div className="space-y-5">
          {!simResult.recommended_plan ? (
            <AlertBanner tone="warning" title="Simulation Unavailable">
              {simResult.explanation}
            </AlertBanner>
          ) : (
            <>
              <div className="rounded-xl bg-[#0b1220] border border-cyan-500/35 p-4 text-xs text-slate-200">
                <strong className="text-cyan-300 flex items-center gap-1.5 mb-1">
                  <FlaskConical className="w-4 h-4" /> Simulation Insight
                </strong>
                {simResult.explanation}
              </div>

              {/* Chart Comparison */}
              <div className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-3">
                <h2 className="text-sm font-bold text-slate-100">Scenario Performance Comparison</h2>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={simResult.scenario_comparison}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="strategy_label" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", fontSize: 12 }} />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar dataKey="priority_weighted_coverage_pct" name="Priority Coverage (%)" fill="#22d3ee" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="resource_utilisation_pct" name="Utilisation (%)" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="uncovered_count" name="Uncovered Zones" fill="#ef4444" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Recommended / Alternative / Unaddressed Needs */}
              <div className="grid lg:grid-cols-3 gap-4">
                <div className="rounded-xl bg-[#0b1220] border border-emerald-500/40 p-4 space-y-2 text-xs">
                  <StatusBadge label="RECOMMENDED PLAN" tone="verified" />
                  <h3 className="font-bold text-slate-100">{simResult.recommended_plan.strategy_label}</h3>
                  <p className="text-slate-400">
                    Covered: {simResult.recommended_plan.zones_covered} | Route: {simResult.recommended_plan.total_estimated_route_km} km | Coverage: {simResult.recommended_plan.priority_weighted_coverage_pct}%
                  </p>
                  <div className="space-y-1.5 pt-1">
                    {simResult.recommended_plan.allocations.map((a: any, i: number) => (
                      <div key={i} className="rounded bg-slate-950 p-2 border border-slate-800">
                        <div className="font-semibold text-slate-200">{a.zone_code} ({a.coverage_status})</div>
                        <div className="text-slate-400">Teams: {a.teams_assigned} | Amb: {a.ambulances_assigned} | Supplies: {a.supply_units_assigned}</div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl bg-[#0b1220] border border-blue-500/40 p-4 space-y-2 text-xs">
                  <StatusBadge label="ALTERNATIVE PLAN" tone="info" />
                  <h3 className="font-bold text-slate-100">{simResult.alternative_plan.strategy_label}</h3>
                  <p className="text-slate-400">
                    Covered: {simResult.alternative_plan.zones_covered} | Route: {simResult.alternative_plan.total_estimated_route_km} km | Coverage: {simResult.alternative_plan.priority_weighted_coverage_pct}%
                  </p>
                  <div className="space-y-1.5 pt-1">
                    {simResult.alternative_plan.allocations.map((a: any, i: number) => (
                      <div key={i} className="rounded bg-slate-950 p-2 border border-slate-800">
                        <div className="font-semibold text-slate-200">{a.zone_code} ({a.coverage_status})</div>
                        <div className="text-slate-400">Teams: {a.teams_assigned} | Amb: {a.ambulances_assigned} | Supplies: {a.supply_units_assigned}</div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl bg-[#0b1220] border border-red-500/40 p-4 space-y-2 text-xs">
                  <StatusBadge label="UNADDRESSED NEEDS" tone="critical" />
                  <h3 className="font-bold text-slate-100">Selected Strategy Deficits</h3>
                  {simResult.unaddressed_needs.length === 0 ? (
                    <p className="text-emerald-300">All scored priority zones received initial allocation under selected assumptions.</p>
                  ) : (
                    simResult.unaddressed_needs.map((u: any, i: number) => (
                      <div key={i} className="rounded bg-red-950/30 p-2 border border-red-500/30 text-red-200">
                        <div className="font-semibold">{u.zone_code} — Score {u.priority_score}</div>
                        <div className="text-[11px]">{u.reason}</div>
                      </div>
                    ))
                  )}
                  {simResult.selected_plan?.bottlenecks?.length > 0 && (
                    <div className="pt-2 space-y-1">
                      <div className="font-semibold text-amber-300">Bottlenecks:</div>
                      {simResult.selected_plan.bottlenecks.map((b: string, i: number) => (
                        <div key={i} className="text-[11px] text-amber-200">• {b}</div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
};
