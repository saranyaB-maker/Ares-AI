import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Hospital, ShieldAlert } from "lucide-react";
import { AlertBanner, EmptyState, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { api } from "../services/api";
import type { EmergencyFacility, RescueGap } from "../types/ares";

export const RescueGapPage: React.FC = () => {
  const { activeIncidentId } = useIncidentContext();
  const navigate = useNavigate();
  const [gaps, setGaps] = useState<RescueGap[]>([]);
  const [facilities, setFacilities] = useState<EmergencyFacility[]>([]);

  useEffect(() => {
    if (!activeIncidentId) return;
    Promise.all([
      api.listRescueGaps(activeIncidentId),
      api.listFacilities(activeIncidentId),
    ]).then(([g, f]) => {
      setGaps(g);
      setFacilities(f);
    }).catch(() => {});
  }, [activeIncidentId]);

  if (!activeIncidentId) {
    return (
      <EmptyState
        title="No Active Incident"
        description="Activate a disaster or launch Demonstration Mode to inspect Rescue Gap Intelligence."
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
        title="Rescue Gap Radar Intelligence"
        subtitle="Detects high-risk zones poorly covered by nearby hospitals, fire stations, shelters, accessible roads, or staged rescue resources."
      />

      <AlertBanner tone="warning" title="Facility Availability Disclosure">
        A hospital or fire station's geographic existence does NOT verify bed capacity, ambulances, or active rescue crews.
      </AlertBanner>

      <section className="space-y-3">
        <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-amber-400" />
          Flagged Coverage Gaps ({gaps.length})
        </h2>
        {gaps.length === 0 ? (
          <p className="text-xs text-slate-400">Run Multi-Agent Command to compute Rescue Gap Radar scores.</p>
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {gaps.map((g) => (
              <article key={g.id} className="rounded-xl bg-[#0b1220] border border-slate-800 p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-slate-100">{g.zone_name}</h3>
                    <p className="text-xs font-mono text-slate-400">
                      Nearest Facility: {g.nearest_facility_name || "None mapped"} ({g.nearest_facility_km ?? "N/A"} km)
                    </p>
                  </div>
                  <StatusBadge
                    label={`${g.gap_score}/100 • ${g.gap_category}`}
                    tone={g.gap_category.includes("SEVERE") ? "critical" : g.gap_category.includes("ELEVATED") ? "warning" : "info"}
                  />
                </div>
                <ul className="space-y-1 text-xs text-amber-200">
                  {g.flags_json?.map((fl, i) => (
                    <li key={i}>• {fl}</li>
                  ))}
                </ul>
                <p className="text-xs text-slate-300">{g.rationale}</p>
                <p className="text-[11px] text-slate-500 italic">{g.availability_disclaimer}</p>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-3">
        <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
          <Hospital className="w-4 h-4 text-emerald-400" />
          Mapped Nearby Emergency Facilities ({facilities.length})
        </h2>
        {facilities.length === 0 ? (
          <p className="text-xs text-slate-400">No emergency facilities mapped within search radius yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400 font-mono text-[11px] uppercase">
                <tr>
                  <th className="py-2 pr-3">Name</th>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">Distance</th>
                  <th className="py-2 pr-3">Source</th>
                  <th className="py-2 pr-3">Availability Note</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {facilities.map((f) => (
                  <tr key={f.id} className="text-slate-200">
                    <td className="py-2 pr-3 font-medium">{f.name}</td>
                    <td className="py-2 pr-3 uppercase font-mono">{f.facility_type}</td>
                    <td className="py-2 pr-3 font-mono">{f.distance_km ?? "?"} km</td>
                    <td className="py-2 pr-3 text-slate-400">{f.source}</td>
                    <td className="py-2 pr-3 text-amber-300/90 text-[11px]">{f.availability_note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
