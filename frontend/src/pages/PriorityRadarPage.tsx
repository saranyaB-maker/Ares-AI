import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { HelpCircle, Radar, RefreshCw, Sliders } from "lucide-react";
import { AlertBanner, EmptyState, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { api } from "../services/api";
import type { PriorityZone } from "../types/ares";

const DEFAULT_WEIGHTS = {
  human_presence: 0.25,
  damage_severity: 0.25,
  critical_facility_exposure: 0.20,
  population_exposure: 0.15,
  road_accessibility: 0.10,
  evidence_confidence: 0.05,
};

export const PriorityRadarPage: React.FC = () => {
  const { activeIncidentId } = useIncidentContext();
  const navigate = useNavigate();

  const [zones, setZones] = useState<PriorityZone[]>([]);
  const [weights, setWeights] = useState<Record<string, number>>(DEFAULT_WEIGHTS);
  const [explanations, setExplanations] = useState<Record<string, { text: string; mode: string }>>({});
  const [busy, setBusy] = useState(false);

  const loadZones = useCallback(async () => {
    if (!activeIncidentId) return;
    const list = await api.listPriorityZones(activeIncidentId);
    setZones(list);
  }, [activeIncidentId]);

  useEffect(() => {
    loadZones().catch(() => {});
  }, [loadZones]);

  const handleRecalculate = async () => {
    if (!activeIncidentId) return;
    setBusy(true);
    try {
      const updated = await api.recalculatePriority(activeIncidentId, weights);
      setZones(updated);
    } finally {
      setBusy(false);
    }
  };

  const handleExplain = async (zoneId: string) => {
    const res = await api.explainPriorityZone(zoneId);
    setExplanations((prev) => ({ ...prev, [zoneId]: { text: res.explanation, mode: res.mode } }));
  };

  if (!activeIncidentId) {
    return (
      <EmptyState
        title="No Active Incident"
        description="Activate a disaster or launch Demonstration Mode to view Rescue Priority Radar."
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
        title="Rescue Priority Radar (0–100 Transparent Scoring)"
        subtitle="Identifies which geographic sectors need immediate attention first. Missing factors are excluded & disclosed, never assumed safe."
      />

      {/* Configurable Weights */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
            <Sliders className="w-4 h-4 text-cyan-400" /> Configurable Priority Weights
          </h2>
          <button
            type="button"
            disabled={busy}
            onClick={handleRecalculate}
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-3.5 py-2 text-xs font-bold text-slate-950 disabled:opacity-50"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            {busy ? "Recalculating..." : "Recalculate Priority Scores"}
          </button>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
          {Object.entries(weights).map(([key, val]) => (
            <div key={key} className="space-y-1">
              <div className="flex justify-between">
                <label htmlFor={`w-${key}`} className="text-slate-300 capitalize">
                  {key.replace(/_/g, " ")}
                </label>
                <span className="font-mono text-cyan-300">{(val * 100).toFixed(0)}%</span>
              </div>
              <input
                id={`w-${key}`}
                type="range"
                min={0}
                max={0.6}
                step={0.05}
                value={val}
                onChange={(e) => setWeights({ ...weights, [key]: Number(e.target.value) })}
                className="w-full accent-cyan-400"
              />
            </div>
          ))}
        </div>
      </section>

      {/* Priority Zones List */}
      {zones.length === 0 ? (
        <AlertBanner tone="info" title="No Scored Zones Yet">
          Run Multi-Agent AI Command to evaluate priority zones from uploaded evidence and incident coordinates.
        </AlertBanner>
      ) : (
        <div className="space-y-4">
          {zones.map((z) => {
            const tone =
              z.risk_category === "CRITICAL"
                ? "critical"
                : z.risk_category === "HIGH"
                ? "warning"
                : z.risk_category === "MODERATE"
                ? "info"
                : "verified";
            const exp = explanations[z.id] || (z.explanation_text ? { text: z.explanation_text, mode: "saved" } : null);

            return (
              <article key={z.id} className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Radar className="w-4 h-4 text-red-400" />
                      <h3 className="text-base font-bold text-white">
                        {z.zone_code} — {z.zone_name}
                      </h3>
                      <StatusBadge label={`${z.priority_score}/100 • ${z.risk_category}`} tone={tone} />
                    </div>
                    <p className="text-xs text-slate-400 font-mono mt-1">
                      Coords: ({z.latitude}, {z.longitude}) | Detected People: {z.detected_people} | Damage Obs: {z.damage_observations} | Confidence: {z.confidence_score}%
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleExplain(z.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-cyan-500/20 to-blue-600/20 border border-cyan-400/50 px-3.5 py-2 text-xs font-bold text-cyan-200 hover:bg-cyan-500/30"
                  >
                    <HelpCircle className="w-4 h-4" />
                    WHY THIS AREA FIRST?
                  </button>
                </div>

                {/* Factor Contributions */}
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2 text-[11px]">
                  {Object.entries(z.factors_json || {}).map(([fk, fv]) => (
                    <div key={fk} className="rounded-lg bg-slate-950 border border-slate-800 p-2">
                      <div className="text-slate-400 truncate capitalize">{fk.replace(/_/g, " ")}</div>
                      {fv.raw_score !== null ? (
                        <div className="font-mono font-bold text-cyan-300 mt-0.5">
                          {fv.raw_score}/100 (+{fv.contribution})
                        </div>
                      ) : (
                        <div className="font-mono text-amber-300 mt-0.5">Unavailable</div>
                      )}
                    </div>
                  ))}
                </div>

                <div className="text-xs text-slate-300 flex flex-wrap justify-between gap-2">
                  <span><strong>Recommended Action:</strong> {z.recommended_action}</span>
                  <span className="text-amber-300">
                    Missing Factors: {z.missing_factors_json?.length ? z.missing_factors_json.join(", ") : "None"}
                  </span>
                </div>

                {exp && (
                  <div className="rounded-lg bg-slate-950 border border-cyan-500/35 p-3.5 text-xs text-slate-200 whitespace-pre-wrap leading-relaxed">
                    <div className="text-[10px] font-mono uppercase text-cyan-400 mb-1">
                      Evidence-Grounded Ranking Explanation ({exp.mode})
                    </div>
                    {exp.text}
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};
