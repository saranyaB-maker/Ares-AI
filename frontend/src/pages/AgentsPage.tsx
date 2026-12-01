import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bot, CheckCircle2, Clock, FileCheck2, Play, ShieldAlert } from "lucide-react";
import { EmptyState, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { api } from "../services/api";
import type { AgentExecution, LedgerEntry } from "../types/ares";

export const AgentsPage: React.FC = () => {
  const { activeIncidentId, announce } = useIncidentContext();
  const navigate = useNavigate();

  const [agents, setAgents] = useState<AgentExecution[]>([]);
  const [ledger, setLedger] = useState<LedgerEntry[]>([]);
  const [running, setRunning] = useState(false);

  const loadData = useCallback(async () => {
    if (!activeIncidentId) return;
    const [a, l] = await Promise.all([
      api.listAgents(activeIncidentId),
      api.listLedger(activeIncidentId),
    ]);
    setAgents(a);
    setLedger(l);
  }, [activeIncidentId]);

  useEffect(() => {
    loadData().catch(() => {});
  }, [loadData]);

  const handleRunOrchestrator = async () => {
    if (!activeIncidentId) return;
    setRunning(true);
    try {
      await api.startAnalysis(activeIncidentId);
      await loadData();
      announce("All 7 specialist AI agents finished executing.");
    } finally {
      setRunning(false);
    }
  };

  if (!activeIncidentId) {
    return (
      <EmptyState
        title="No Active Incident"
        description="Activate a disaster or launch Demonstration Mode to run the 7-Agent Command System."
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

  const commander = agents.find((a) => a.agent_name === "Mission Commander");

  return (
    <div className="space-y-6">
      <SectionHeader
        title="Multi-Agent AI Command System & Evidence Confidence Ledger"
        subtitle="Seven independent Python specialist modules coordinated with deterministic calculations, Gemini reasoning, and full provenance."
        actions={
          <button
            type="button"
            disabled={running}
            onClick={handleRunOrchestrator}
            className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2 text-xs font-bold text-slate-950 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? "Executing 7 Agents..." : "Execute All 7 Agents"}
          </button>
        }
      />

      {/* Consolidated Mission Commander Briefing */}
      {commander?.output_json?.situation_briefing && (
        <section className="rounded-xl bg-gradient-to-br from-[#0b1220] to-[#0f1c32] border border-cyan-500/40 p-5 space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-cyan-300 flex items-center gap-2">
              <Bot className="w-4 h-4" />
              Consolidated Mission Commander Situation Briefing
            </h2>
            <StatusBadge label={`Mode: ${commander.output_json.briefing_mode}`} tone="info" />
          </div>
          <p className="text-xs sm:text-sm text-slate-100 leading-relaxed whitespace-pre-wrap">
            {commander.output_json.situation_briefing}
          </p>
        </section>
      )}

      {/* 7-Agent Execution Panel */}
      <section className="space-y-3">
        <h2 className="text-sm font-bold text-slate-100">Specialist Agent Execution Pipeline ({agents.length}/7)</h2>
        {agents.length === 0 ? (
          <p className="text-xs text-slate-400">Click "Execute All 7 Agents" to run the multi-agent orchestration pipeline.</p>
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {agents.map((ag) => (
              <article
                key={ag.id}
                className="rounded-xl bg-[#0b1220] border border-slate-800 p-4 space-y-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-[10px] font-mono text-cyan-400">AGENT 0{ag.step_order}</span>
                    <h3 className="text-sm font-bold text-slate-100">{ag.agent_name}</h3>
                    <p className="text-xs text-slate-400">{ag.agent_role}</p>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <StatusBadge
                      label={ag.status.toUpperCase()}
                      tone={ag.status === "completed" ? "verified" : ag.status === "failed" ? "critical" : "warning"}
                    />
                    <span className="text-[11px] font-mono text-slate-400 flex items-center gap-1">
                      <Clock className="w-3 h-3" /> {ag.processing_time_ms} ms
                    </span>
                  </div>
                </div>

                <div className="rounded-lg bg-slate-950 border border-slate-800 p-2.5 text-[11px] font-mono text-slate-300 space-y-1">
                  {ag.logs_json?.map((line, i) => (
                    <div key={i} className="flex items-start gap-1.5">
                      <CheckCircle2 className="w-3 h-3 text-emerald-400 shrink-0 mt-0.5" />
                      <span>{line}</span>
                    </div>
                  ))}
                </div>

                {ag.limitations && (
                  <p className="text-[11px] text-amber-200/90 bg-amber-950/30 border border-amber-500/25 rounded-lg p-2 flex items-start gap-1.5">
                    <ShieldAlert className="w-3.5 h-3.5 shrink-0 mt-0.5 text-amber-400" />
                    <span>{ag.limitations}</span>
                  </p>
                )}

                {ag.error_message && (
                  <p className="text-[11px] text-red-300 bg-red-950/30 border border-red-500/30 rounded-lg p-2">
                    Error: {ag.error_message}
                  </p>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      {/* Evidence Confidence Ledger (PART 15) */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
            <FileCheck2 className="w-4 h-4 text-emerald-400" />
            Evidence Confidence Ledger ({ledger.length} Traceable Records)
          </h2>
        </div>
        {ledger.length === 0 ? (
          <p className="text-xs text-slate-400">No ledger entries recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400 uppercase font-mono text-[11px]">
                <tr>
                  <th className="py-2 pr-3">Classification</th>
                  <th className="py-2 pr-3">Observation</th>
                  <th className="py-2 pr-3">Source &amp; Method</th>
                  <th className="py-2 pr-3">Model Conf</th>
                  <th className="py-2 pr-3">Location Quality</th>
                  <th className="py-2 pr-3">Verification Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {ledger.slice(0, 40).map((entry) => (
                  <tr key={entry.id} className="text-slate-200 align-top">
                    <td className="py-2.5 pr-3">
                      <StatusBadge
                        label={entry.classification}
                        tone={
                          entry.classification === "VERIFIED"
                            ? "verified"
                            : entry.classification === "REQUIRES VERIFICATION"
                            ? "warning"
                            : "info"
                        }
                      />
                    </td>
                    <td className="py-2.5 pr-3 font-medium">{entry.observation}</td>
                    <td className="py-2.5 pr-3 text-slate-400">
                      <div>{entry.source}</div>
                      <div className="text-[11px] font-mono text-slate-500">{entry.method}</div>
                    </td>
                    <td className="py-2.5 pr-3 font-mono">
                      {entry.model_confidence !== null ? `${(entry.model_confidence * 100).toFixed(0)}%` : "N/A"}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-[11px]">{entry.location_quality}</td>
                    <td className="py-2.5 pr-3 text-amber-200/90 text-[11px]">{entry.verification_status}</td>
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
