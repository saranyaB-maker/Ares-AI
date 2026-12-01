import React, { useState } from "react";
import { Bot, Send, Sparkles, X } from "lucide-react";
import { api } from "../services/api";
import { useIncidentContext } from "../hooks/useIncidentContext";

const SUGGESTED_QUESTIONS = [
  "What is the most critical affected area?",
  "Where were people detected?",
  "Which buildings show severe visible damage?",
  "Which areas have poor emergency coverage?",
  "What resources should be deployed first?",
  "Which locations need field verification?",
  "Generate a disaster situation report.",
  "Explain the rescue allocation plan.",
];

export const MissionCommanderWidget: React.FC = () => {
  const { activeIncidentId, activeIncident } = useIncidentContext();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState<Array<{ role: "user" | "assistant"; text: string; mode?: string }>>([]);

  const ask = async (q: string) => {
    if (!activeIncidentId || !q.trim()) return;
    const text = q.trim();
    setMessages((prev) => [...prev, { role: "user", text }]);
    setInput("");
    setBusy(true);
    try {
      const res = await api.askCommander(activeIncidentId, text);
      setMessages((prev) => [...prev, { role: "assistant", text: res.answer, mode: res.mode }]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: `Error querying commander: ${err.message}`, mode: "error" },
      ]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-label="Toggle ARES Mission Commander AI Assistant"
        aria-expanded={open}
        className="fixed bottom-5 right-5 z-40 flex items-center gap-2 rounded-full bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-3 text-sm font-semibold text-slate-950 shadow-xl shadow-cyan-500/25 hover:from-cyan-400 hover:to-blue-500 transition-all"
      >
        <Bot className="w-5 h-5" aria-hidden="true" />
        <span className="hidden sm:inline">ARES Mission Commander</span>
      </button>

      {open && (
        <aside
          aria-label="ARES Mission Commander Assistant"
          className="fixed bottom-20 right-5 z-50 w-[92vw] max-w-md rounded-2xl border border-cyan-500/40 bg-[#0b1220] shadow-2xl flex flex-col max-h-[75vh]"
        >
          <div className="flex items-center justify-between px-4 py-3 border-b border-slate-800 bg-slate-900/70 rounded-t-2xl">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-cyan-400" aria-hidden="true" />
              <div>
                <h2 className="text-sm font-bold text-slate-100">ARES MISSION COMMANDER</h2>
                <p className="text-[11px] text-slate-400 truncate max-w-[230px]">
                  {activeIncident ? activeIncident.title : "No active incident selected"}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close Mission Commander"
              className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="p-3 overflow-y-auto flex-1 space-y-3">
            {!activeIncidentId ? (
              <p className="text-xs text-amber-300 bg-amber-950/40 border border-amber-500/30 rounded-lg p-3">
                Activate a disaster or launch Demonstration Mode first so Mission Commander has live database context.
              </p>
            ) : (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      disabled={busy}
                      onClick={() => ask(q)}
                      className="text-[11px] text-left px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-700 text-cyan-200 hover:border-cyan-500/50 hover:bg-slate-800 transition-colors"
                    >
                      {q}
                    </button>
                  ))}
                </div>

                <div className="space-y-2.5 pt-2">
                  {messages.map((m, i) => (
                    <div
                      key={i}
                      className={`rounded-xl p-3 text-xs whitespace-pre-wrap leading-relaxed ${
                        m.role === "user"
                          ? "bg-blue-600/20 border border-blue-500/30 text-slate-100 ml-6"
                          : "bg-slate-900/90 border border-slate-800 text-slate-200 mr-4"
                      }`}
                    >
                      {m.mode && (
                        <div className="text-[10px] font-mono uppercase text-cyan-400 mb-1">
                          [{m.mode === "gemini" ? "Gemini Context Grounded" : "Deterministic Offline Summary"}]
                        </div>
                      )}
                      {m.text}
                    </div>
                  ))}
                  {busy && <p className="text-xs text-cyan-300 animate-pulse">Analyzing database context...</p>}
                </div>
              </>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(input);
            }}
            className="p-3 border-t border-slate-800 flex gap-2"
          >
            <label htmlFor="commander-input" className="sr-only">
              Ask ARES Mission Commander
            </label>
            <input
              id="commander-input"
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={!activeIncidentId || busy}
              placeholder={activeIncidentId ? "Ask about priority zones, people, gaps..." : "Select incident first"}
              className="flex-1 rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500"
            />
            <button
              type="submit"
              disabled={!activeIncidentId || busy || !input.trim()}
              aria-label="Send question to Mission Commander"
              className="rounded-lg bg-cyan-500 px-3 py-2 text-slate-950 font-semibold disabled:opacity-40 hover:bg-cyan-400"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </aside>
      )}
    </>
  );
};
