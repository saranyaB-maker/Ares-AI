import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Layers, Satellite, SplitSquareHorizontal, Upload } from "lucide-react";
import { AlertBanner, EmptyState, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { api, mediaUrl } from "../services/api";
import type { SatelliteAnalysis } from "../types/ares";

export const SatelliteIntelligencePage: React.FC = () => {
  const { activeIncidentId, activeIncident } = useIncidentContext();
  const navigate = useNavigate();

  const [analyses, setAnalyses] = useState<SatelliteAnalysis[]>([]);
  const [selected, setSelected] = useState<SatelliteAnalysis | null>(null);
  const [swipePct, setSwipePct] = useState(50);
  const [beforeFile, setBeforeFile] = useState<File | null>(null);
  const [afterFile, setAfterFile] = useState<File | null>(null);
  const [preDate, setPreDate] = useState("2026-09-15");
  const [postDate, setPostDate] = useState("2026-11-28");
  const [dataset, setDataset] = useState("Sentinel-2 L2A");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!activeIncidentId) return;
    const list = await api.listSatelliteAnalyses(activeIncidentId);
    setAnalyses(list);
    if (list.length > 0) setSelected(list[0]);
    else setSelected(null);
  }, [activeIncidentId]);

  useEffect(() => {
    loadData().catch(() => {});
  }, [loadData]);

  const handleRunEarthEngine = async () => {
    if (!activeIncidentId) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.runSatelliteAnalysis({
        incident_id: activeIncidentId,
        pre_acquisition_date: preDate,
        post_acquisition_date: postDate,
        dataset,
      });
      await loadData();
      setSelected(res);
    } catch (err: any) {
      setError(err.message || "Satellite query failed");
    } finally {
      setBusy(false);
    }
  };

  const handleUploadCompare = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeIncidentId || !beforeFile || !afterFile) {
      setError("Select both a pre-disaster and post-disaster image.");
      return;
    }
    setBusy(true);
    setError(null);
    const fd = new FormData();
    fd.append("incident_id", activeIncidentId);
    fd.append("pre_acquisition_date", preDate);
    fd.append("post_acquisition_date", postDate);
    fd.append("dataset", dataset);
    fd.append("before_file", beforeFile);
    fd.append("after_file", afterFile);
    try {
      const res = await api.compareSatelliteUpload(fd);
      await loadData();
      setSelected(res);
    } catch (err: any) {
      setError(err.message || "Comparison failed");
    } finally {
      setBusy(false);
    }
  };

  if (!activeIncidentId) {
    return (
      <EmptyState
        title="No Active Incident"
        description="Activate a disaster or launch Demonstration Mode to run Satellite-to-Rescue Intelligence."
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
        title="Satellite-to-Rescue & Multi-Temporal Change Intelligence"
        subtitle="Pre/post disaster comparison, NDWI water-index analysis, difference heatmaps, and transparent uncertainty disclosures."
        actions={
          <button
            type="button"
            disabled={busy}
            onClick={handleRunEarthEngine}
            className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            <Satellite className="w-4 h-4" />
            {busy ? "Querying..." : "Query Earth Engine AOI"}
          </button>
        }
      />

      <AlertBanner tone="info" title="Scientific Integrity Disclosure">
        Historical satellite acquisitions are explicitly dated and never labelled as live feeds. Visual or spectral change indicates candidate surface alteration and does not prove structural damage without field verification.
      </AlertBanner>

      {error && <AlertBanner tone="critical" title="Satellite Error">{error}</AlertBanner>}

      {/* Upload Before / After Comparison Form */}
      <form onSubmit={handleUploadCompare} className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
        <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
          <Upload className="w-4 h-4 text-cyan-400" />
          Pre-Disaster vs Post-Disaster Imagery Comparison
        </h2>
        <div className="grid sm:grid-cols-3 gap-3">
          <div>
            <label htmlFor="sat-dataset" className="block text-xs text-slate-300 mb-1">Dataset / Source</label>
            <select
              id="sat-dataset"
              value={dataset}
              onChange={(e) => setDataset(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100"
            >
              <option value="Sentinel-2 L2A">Sentinel-2 L2A (NDWI B3/B8)</option>
              <option value="Landsat 8/9 OLI">Landsat 8/9 OLI</option>
              <option value="UAV / Optical Pair">Uploaded Optical / Aerial Pair</option>
            </select>
          </div>
          <div>
            <label htmlFor="sat-pre-date" className="block text-xs text-slate-300 mb-1">Pre-Disaster Acquisition Date</label>
            <input
              id="sat-pre-date"
              type="date"
              value={preDate}
              onChange={(e) => setPreDate(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100"
            />
          </div>
          <div>
            <label htmlFor="sat-post-date" className="block text-xs text-slate-300 mb-1">Post-Disaster Acquisition Date</label>
            <input
              id="sat-post-date"
              type="date"
              value={postDate}
              onChange={(e) => setPostDate(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100"
            />
          </div>
        </div>

        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="sat-before-file" className="block text-xs text-slate-300 mb-1">Pre-Disaster Image</label>
            <input
              id="sat-before-file"
              type="file"
              accept=".jpg,.jpeg,.png,.webp"
              onChange={(e) => setBeforeFile(e.target.files?.[0] || null)}
              className="w-full text-xs text-slate-300 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-800 file:px-3 file:py-2 file:text-xs file:text-cyan-200"
            />
          </div>
          <div>
            <label htmlFor="sat-after-file" className="block text-xs text-slate-300 mb-1">Post-Disaster Image</label>
            <input
              id="sat-after-file"
              type="file"
              accept=".jpg,.jpeg,.png,.webp"
              onChange={(e) => setAfterFile(e.target.files?.[0] || null)}
              className="w-full text-xs text-slate-300 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-800 file:px-3 file:py-2 file:text-xs file:text-cyan-200"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={busy || !beforeFile || !afterFile}
          className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-bold text-white hover:bg-blue-500 disabled:opacity-40"
        >
          {busy ? "Aligning & Computing Change..." : "Run Multi-Temporal Change & Water-Index Analysis"}
        </button>
      </form>

      {/* Active Analysis Viewer */}
      {selected && (
        <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-100">{selected.dataset}</h2>
              <p className="text-xs text-slate-400 font-mono">
                Pre: {selected.pre_acquisition_date} | Post: {selected.post_acquisition_date} | Historical: {String(selected.is_historical)}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <StatusBadge label={`Change: ${selected.change_percentage}%`} tone="warning" />
              <StatusBadge label={`Est. Area: ${selected.affected_area_sqkm} sq km`} tone="info" />
              <StatusBadge label={`Alignment: ${selected.alignment_status}`} tone={selected.alignment_status.includes("aligned") ? "verified" : "warning"} />
            </div>
          </div>

          <p className="text-xs text-slate-300 bg-slate-950/70 border border-slate-800 rounded-lg p-3">
            <strong>Method:</strong> {selected.index_method} <br />
            <strong>Disclosure:</strong> {selected.uncertainty_note}
          </p>

          {selected.pre_image_path && selected.post_image_path ? (
            <>
              {/* Interactive Swipe Comparison */}
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs text-slate-300">
                  <span className="flex items-center gap-1.5 font-semibold">
                    <SplitSquareHorizontal className="w-4 h-4 text-cyan-400" />
                    Interactive Pre / Post Swipe Comparison
                  </span>
                  <span className="font-mono text-cyan-300">Split: {swipePct}%</span>
                </div>
                <div className="relative w-full max-w-3xl mx-auto h-72 sm:h-96 rounded-xl overflow-hidden border border-slate-700 bg-black select-none">
                  <img
                    src={mediaUrl(selected.post_image_path)}
                    alt={`Post-disaster view acquired ${selected.post_acquisition_date}`}
                    className="absolute inset-0 w-full h-full object-contain"
                  />
                  <div
                    className="absolute inset-0 overflow-hidden"
                    style={{ clipPath: `inset(0 ${100 - swipePct}% 0 0)` }}
                  >
                    <img
                      src={mediaUrl(selected.pre_image_path)}
                      alt={`Pre-disaster view acquired ${selected.pre_acquisition_date}`}
                      className="w-full h-full object-contain"
                    />
                  </div>
                  <div
                    className="absolute top-0 bottom-0 w-0.5 bg-cyan-400 shadow-[0_0_8px_#22d3ee]"
                    style={{ left: `${swipePct}%` }}
                  />
                  <span className="absolute top-2 left-2 bg-black/70 text-[10px] font-mono px-2 py-0.5 rounded text-emerald-300">
                    PRE: {selected.pre_acquisition_date}
                  </span>
                  <span className="absolute top-2 right-2 bg-black/70 text-[10px] font-mono px-2 py-0.5 rounded text-red-300">
                    POST: {selected.post_acquisition_date}
                  </span>
                </div>
                <label htmlFor="swipe-range" className="sr-only">Swipe comparison position</label>
                <input
                  id="swipe-range"
                  type="range"
                  min={0}
                  max={100}
                  value={swipePct}
                  onChange={(e) => setSwipePct(Number(e.target.value))}
                  className="w-full max-w-3xl mx-auto block accent-cyan-400"
                />
              </div>

              {/* 4-Panel View: Pre, Post, Difference Heatmap, Flood/Change Overlay */}
              <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {[
                  { label: "Pre-Disaster Scene", path: selected.pre_image_path },
                  { label: "Post-Disaster Scene", path: selected.post_image_path },
                  { label: "Difference Heatmap", path: selected.diff_heatmap_path },
                  {
                    label: activeIncident?.disaster_type === "flood" ? "Flood / Water Index Overlay" : "Changed Regions Highlight",
                    path: selected.flood_overlay_path,
                  },
                ].map(
                  (panel) =>
                    panel.path && (
                      <figure key={panel.label} className="rounded-lg bg-slate-950 border border-slate-800 p-2 space-y-1.5">
                        <img
                          src={mediaUrl(panel.path)}
                          alt={panel.label}
                          className="w-full h-40 object-cover rounded"
                        />
                        <figcaption className="text-[11px] font-medium text-slate-300 flex items-center gap-1">
                          <Layers className="w-3 h-3 text-cyan-400" />
                          {panel.label}
                        </figcaption>
                      </figure>
                    )
                )}
              </div>
            </>
          ) : (
            <p className="text-xs text-amber-300">
              No imagery rendered for this run ({selected.status}). Upload a pre/post scene pair above or connect Earth Engine.
            </p>
          )}
        </section>
      )}

      {analyses.length > 1 && (
        <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-4 space-y-2">
          <h2 className="text-xs font-bold uppercase text-slate-400">Previous Satellite Runs</h2>
          <div className="flex flex-wrap gap-2">
            {analyses.map((a) => (
              <button
                key={a.id}
                type="button"
                onClick={() => setSelected(a)}
                className={`px-3 py-1.5 rounded-lg text-xs border ${
                  selected?.id === a.id
                    ? "bg-cyan-500/20 border-cyan-400 text-cyan-200"
                    : "bg-slate-950 border-slate-800 text-slate-300"
                }`}
              >
                {a.dataset} ({a.change_percentage}%)
              </button>
            ))}
          </div>
        </section>
      )}
    </div>
  );
};
