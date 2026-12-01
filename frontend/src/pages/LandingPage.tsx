import React from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Bot,
  Camera,
  Cpu,
  FileCheck2,
  Layers,
  MapPin,
  Play,
  Radar,
  Satellite,
  ShieldAlert,
} from "lucide-react";
import { AresLogo } from "../components/AresLogo";
import { StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";

const WORKFLOW_STEPS = [
  { step: "01", title: "1-Minute Activation", desc: "Enter location & disaster type. Auto-resolves coordinates, weather & nearby facilities." },
  { step: "02", title: "Satellite & Temporal", desc: "Compare pre/post imagery with NDWI water-index & difference heatmaps." },
  { step: "03", title: "UAV Vision & Video", desc: "Run YOLO object detection, EXIF extraction, video annotation & pinhole georeferencing." },
  { step: "04", title: "7-Agent Reasoning", desc: "Seven independent Python agents + Gemini consolidate risk, damage & response plans." },
  { step: "05", title: "Priority & Gap Radar", desc: "Transparent 0–100 zone scoring, Rescue Gap detection & What-If resource simulation." },
  { step: "06", title: "Actionable Exports", desc: "Generate verifiable PDF briefings, CSV detection logs & valid GeoJSON layers." },
];

const TECH_STACK = [
  "React 18 + TypeScript",
  "Tailwind CSS + Framer Motion",
  "Leaflet + Google Maps API",
  "FastAPI + SQLAlchemy",
  "OpenCV + Ultralytics YOLO",
  "Google Earth Engine + NDWI",
  "Google Gemini AI",
  "ReportLab PDF + GeoJSON",
];

export const LandingPage: React.FC = () => {
  const navigate = useNavigate();
  const { launchDemo, demoBusy } = useIncidentContext();

  const handleDemo = async () => {
    const id = await launchDemo();
    if (id) navigate("/app/overview");
  };

  return (
    <div className="min-h-screen bg-[#060b14] text-slate-100 flex flex-col">
      <header className="border-b border-slate-800/80 bg-[#0b1220]/90 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3.5 flex items-center justify-between gap-4">
          <AresLogo showTagline />
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={handleDemo}
              disabled={demoBusy}
              className="hidden sm:inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-3.5 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/20 disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" aria-hidden="true" />
              {demoBusy ? "Launching..." : "Launch Demo"}
            </button>
            <button
              type="button"
              onClick={() => navigate("/app/overview")}
              className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2 text-xs font-bold text-slate-950 hover:from-cyan-400 hover:to-blue-500"
            >
              Enter Command Centre
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="relative overflow-hidden border-b border-slate-800/70">
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(34,211,238,0.12),transparent_45%),radial-gradient(circle_at_bottom_left,rgba(59,130,246,0.12),transparent_45%)] pointer-events-none" />
          <div className="max-w-7xl mx-auto px-4 sm:px-6 py-14 sm:py-20 grid lg:grid-cols-12 gap-10 items-center relative">
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45 }}
              className="lg:col-span-7 space-y-6"
            >
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge label="PROMPTWARS × TECHSPARK PROTOTYPE" tone="info" />
                <StatusBadge label="DECISION-SUPPORT SYSTEM" tone="verified" />
              </div>

              <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-white leading-tight">
                From Disaster Evidence to{" "}
                <span className="text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 to-blue-500">
                  Intelligent Rescue.
                </span>
              </h1>

              <p className="text-base sm:text-lg text-slate-300 max-w-2xl leading-relaxed">
                <strong>ARES AI (Agentic Rescue &amp; Emergency Intelligence System)</strong> fuses satellite
                imagery, UAV drone photos/videos, computer vision, pinhole georeferencing, and a 7-agent AI
                command pipeline to pinpoint high-priority rescue zones and uncover coverage gaps.
              </p>

              <div className="flex flex-wrap gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => navigate("/app/activate")}
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-6 py-3.5 text-sm font-bold text-slate-950 shadow-lg shadow-cyan-500/20 hover:from-cyan-400 hover:to-blue-500"
                >
                  Enter Command Centre
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={handleDemo}
                  disabled={demoBusy}
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900/90 px-6 py-3.5 text-sm font-semibold text-slate-100 hover:border-cyan-500/50 hover:bg-slate-800 disabled:opacity-50"
                >
                  <Play className="w-4 h-4 text-cyan-400" aria-hidden="true" />
                  {demoBusy ? "Initializing Flood Demo..." : "Launch Live Demonstration"}
                </button>
              </div>
            </motion.div>

            {/* System Overview Card (Accurately Labelled) */}
            <motion.div
              initial={{ opacity: 0, scale: 0.98 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.45, delay: 0.1 }}
              className="lg:col-span-5 rounded-2xl bg-[#0b1220] border border-slate-800 p-5 space-y-4 shadow-2xl"
            >
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <span className="text-xs font-mono uppercase tracking-wider text-cyan-300">
                  Architecture Telemetry (Illustrative Pipeline)
                </span>
                <StatusBadge label="7 Agents Ready" tone="verified" />
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-lg bg-slate-950/70 border border-slate-800 p-3">
                  <div className="text-slate-400 flex items-center gap-1.5">
                    <Satellite className="w-3.5 h-3.5 text-cyan-400" /> Satellite Layer
                  </div>
                  <div className="text-sm font-bold text-slate-100 mt-1">Sentinel-2 / NDWI</div>
                  <div className="text-[11px] text-slate-400">Earth Engine + Optical fallback</div>
                </div>
                <div className="rounded-lg bg-slate-950/70 border border-slate-800 p-3">
                  <div className="text-slate-400 flex items-center gap-1.5">
                    <Camera className="w-3.5 h-3.5 text-blue-400" /> UAV Vision
                  </div>
                  <div className="text-sm font-bold text-slate-100 mt-1">YOLO + Pinhole Geo</div>
                  <div className="text-[11px] text-slate-400">EXIF + Annotated MP4</div>
                </div>
                <div className="rounded-lg bg-slate-950/70 border border-slate-800 p-3">
                  <div className="text-slate-400 flex items-center gap-1.5">
                    <Radar className="w-3.5 h-3.5 text-red-400" /> Priority Radar
                  </div>
                  <div className="text-sm font-bold text-slate-100 mt-1">0–100 Risk Scoring</div>
                  <div className="text-[11px] text-slate-400">Missing-factor disclosure</div>
                </div>
                <div className="rounded-lg bg-slate-950/70 border border-slate-800 p-3">
                  <div className="text-slate-400 flex items-center gap-1.5">
                    <ShieldAlert className="w-3.5 h-3.5 text-amber-400" /> Rescue Gap Radar
                  </div>
                  <div className="text-sm font-bold text-slate-100 mt-1">Coverage Deficit</div>
                  <div className="text-[11px] text-slate-400">Facility &amp; route audit</div>
                </div>
              </div>

              <div className="rounded-lg bg-amber-950/30 border border-amber-500/30 p-3 text-[11px] text-amber-200">
                Transparency Guarantee: ARES AI never fabricates GPS coordinates, hospital capacity, or verified damage claims. Every insight traces to its source in the Evidence Confidence Ledger.
              </div>
            </motion.div>
          </div>
        </section>

        {/* How It Works */}
        <section className="max-w-7xl mx-auto px-4 sm:px-6 py-14 space-y-8">
          <div>
            <h2 className="text-2xl font-bold text-white">How ARES AI Works</h2>
            <p className="text-sm text-slate-400 mt-1">
              End-to-end evidence-to-rescue orchestration designed for rapid emergency assessment.
            </p>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {WORKFLOW_STEPS.map((w) => (
              <div key={w.step} className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-2">
                <span className="text-xs font-mono font-bold text-cyan-400">STAGE {w.step}</span>
                <h3 className="text-base font-semibold text-slate-100">{w.title}</h3>
                <p className="text-xs text-slate-400 leading-relaxed">{w.desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Capabilities & Stack */}
        <section className="border-t border-slate-800/80 bg-[#0b1220]/50">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 py-12 grid md:grid-cols-2 gap-8">
            <div className="space-y-4">
              <h2 className="text-xl font-bold text-white flex items-center gap-2">
                <Cpu className="w-5 h-5 text-cyan-400" /> Key Capabilities
              </h2>
              <ul className="space-y-2.5 text-sm text-slate-300">
                <li className="flex items-start gap-2">
                  <MapPin className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
                  <span>Supports Floods, Earthquakes, Cyclones, Landslides, Urban Fires &amp; Infrastructure Collapse.</span>
                </li>
                <li className="flex items-start gap-2">
                  <Bot className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
                  <span>7 genuinely separate Python AI agents with Gemini reasoning &amp; deterministic calculations.</span>
                </li>
                <li className="flex items-start gap-2">
                  <Layers className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
                  <span>What-If Rescue Simulator comparing priority-first, gap-first, and accessibility strategies.</span>
                </li>
                <li className="flex items-start gap-2">
                  <FileCheck2 className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
                  <span>Evidence Confidence Ledger &amp; downloadable PDF, CSV, GeoJSON, and annotated MP4 outputs.</span>
                </li>
              </ul>
            </div>

            <div className="space-y-4">
              <h2 className="text-xl font-bold text-white">Integrated Technology Stack</h2>
              <div className="flex flex-wrap gap-2">
                {TECH_STACK.map((t) => (
                  <span
                    key={t}
                    className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-800 text-xs font-mono text-cyan-200"
                  >
                    {t}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-800 px-6 py-4 text-center text-xs text-slate-500">
        ARES AI Decision-Support Prototype • Always verify AI observations with trained emergency responders.
      </footer>
    </div>
  );
};
