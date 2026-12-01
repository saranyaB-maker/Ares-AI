import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle2, FileVideo, Image as ImageIcon, MapPin, Play, UploadCloud } from "lucide-react";
import { AlertBanner, EmptyState, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { api, mediaUrl } from "../services/api";
import type { EvidenceFile } from "../types/ares";

export const EvidenceCentrePage: React.FC = () => {
  const { activeIncidentId, activeIncident, announce } = useIncidentContext();
  const navigate = useNavigate();

  const [evidence, setEvidence] = useState<EvidenceFile[]>([]);
  const [category, setCategory] = useState("drone_photo");
  const [source, setSource] = useState("UAV Sortie Upload");
  const [uploading, setUploading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [runningAgents, setRunningAgents] = useState(false);

  const loadEvidence = useCallback(async () => {
    if (!activeIncidentId) return;
    try {
      const list = await api.listEvidence(activeIncidentId);
      setEvidence(list);
    } catch {
      // ignore
    }
  }, [activeIncidentId]);

  useEffect(() => {
    loadEvidence();
  }, [loadEvidence]);

  // Poll when any video is processing
  useEffect(() => {
    const hasPendingVideo = evidence.some(
      (e) => e.file_type === "video" && ["uploaded", "queued", "processing"].includes(e.processing_status)
    );
    if (!hasPendingVideo) return;
    const timer = setInterval(loadEvidence, 2500);
    return () => clearInterval(timer);
  }, [evidence, loadEvidence]);

  const handleFiles = async (files: FileList | null) => {
    if (!files || files.length === 0 || !activeIncidentId) return;
    setUploading(true);
    setError(null);
    const fd = new FormData();
    fd.append("incident_id", activeIncidentId);
    fd.append("category", category);
    fd.append("source", source);
    fd.append("auto_process_video", "true");
    Array.from(files).forEach((f) => fd.append("files", f));
    try {
      await api.uploadEvidence(fd);
      await loadEvidence();
      announce(`${files.length} evidence file(s) uploaded.`);
    } catch (err: any) {
      setError(err.message || "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleRunPipeline = async () => {
    if (!activeIncidentId) return;
    setRunningAgents(true);
    setError(null);
    try {
      await api.startAnalysis(activeIncidentId);
      await loadEvidence();
      announce("Multi-agent AI analysis completed.");
      navigate("/app/uav");
    } catch (err: any) {
      setError(err.message || "Pipeline execution failed");
    } finally {
      setRunningAgents(false);
    }
  };

  const assignIncidentCenterAsCoverage = async (ev: EvidenceFile) => {
    if (!activeIncident?.latitude || !activeIncident?.longitude) return;
    await api.setEvidenceCoverage(ev.id, activeIncident.latitude, activeIncident.longitude, {
      type: "UserProvidedCenter",
      note: "Assigned incident reference area because EXIF GPS was absent",
    });
    await loadEvidence();
  };

  if (!activeIncidentId) {
    return (
      <EmptyState
        title="No Active Incident"
        description="Please activate a disaster incident before uploading UAV photos, videos, or flight logs."
        action={
          <button
            type="button"
            onClick={() => navigate("/app/activate")}
            className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950"
          >
            Go to Activate Disaster
          </button>
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <SectionHeader
        title="UAV & Multi-Source Evidence Centre"
        subtitle="Upload drone photos, videos (MP4/MOV/AVI), satellite scenes, flight logs (CSV), or GeoJSON. EXIF metadata is extracted without fabricating GPS."
        actions={
          <button
            type="button"
            disabled={runningAgents || evidence.length === 0}
            onClick={handleRunPipeline}
            className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2 text-xs font-bold text-slate-950 disabled:opacity-40"
          >
            <Play className="w-3.5 h-3.5" />
            {runningAgents ? "Running 7-Agent Analysis..." : "Run AI Vision & Multi-Agent Pipeline"}
          </button>
        }
      />

      {error && <AlertBanner tone="critical" title="Upload / Processing Error">{error}</AlertBanner>}

      {/* Upload Config + Dropzone */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="ev-category" className="block text-xs font-medium text-slate-300 mb-1">
              Evidence Category
            </label>
            <select
              id="ev-category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100"
            >
              <option value="drone_photo">Drone Photograph</option>
              <option value="drone_video">Drone Video</option>
              <option value="satellite_image">Satellite Image</option>
              <option value="historical_photo">Historical Photograph</option>
              <option value="flight_log">UAV Flight Log (CSV)</option>
              <option value="geo_data">Geographic Data (GeoJSON)</option>
            </select>
          </div>
          <div>
            <label htmlFor="ev-source" className="block text-xs font-medium text-slate-300 mb-1">
              Source Label
            </label>
            <input
              id="ev-source"
              type="text"
              value={source}
              onChange={(e) => setSource(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100"
            />
          </div>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            handleFiles(e.dataTransfer.files);
          }}
          className={`rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
            dragOver ? "border-cyan-400 bg-cyan-500/10" : "border-slate-700 bg-slate-950/60"
          }`}
        >
          <UploadCloud className="w-10 h-10 text-cyan-400 mx-auto mb-2" aria-hidden="true" />
          <p className="text-sm font-semibold text-slate-200">
            Drag &amp; drop disaster evidence files here
          </p>
          <p className="text-xs text-slate-400 mt-1">
            Supported: JPG, JPEG, PNG, WEBP, MP4, MOV, AVI, CSV, GeoJSON
          </p>
          <label className="mt-4 inline-flex items-center gap-2 rounded-lg bg-slate-800 border border-slate-600 px-4 py-2 text-xs font-semibold text-cyan-200 cursor-pointer hover:bg-slate-700">
            <span>{uploading ? "Uploading & Extracting EXIF..." : "Browse Files"}</span>
            <input
              type="file"
              multiple
              accept=".jpg,.jpeg,.png,.webp,.mp4,.mov,.avi,.csv,.geojson"
              onChange={(e) => handleFiles(e.target.files)}
              className="sr-only"
            />
          </label>
        </div>
      </section>

      {/* Evidence Records Table */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-3">
        <h2 className="text-sm font-bold text-slate-100">Uploaded Evidence Records ({evidence.length})</h2>
        {evidence.length === 0 ? (
          <p className="text-xs text-slate-400">No evidence uploaded for this incident yet.</p>
        ) : (
          <div className="space-y-3">
            {evidence.map((ev) => (
              <div
                key={ev.id}
                className="rounded-xl bg-slate-950/70 border border-slate-800 p-4 flex flex-col md:flex-row md:items-center justify-between gap-4"
              >
                <div className="flex items-start gap-3">
                  {ev.file_type === "video" ? (
                    <FileVideo className="w-8 h-8 text-blue-400 shrink-0" />
                  ) : (
                    <ImageIcon className="w-8 h-8 text-cyan-400 shrink-0" />
                  )}
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-100">{ev.original_filename}</span>
                      <StatusBadge label={ev.category} tone="info" />
                      <StatusBadge
                        label={ev.processing_status}
                        tone={ev.processing_status === "completed" ? "verified" : ev.processing_status === "failed" ? "critical" : "warning"}
                      />
                      <StatusBadge
                        label={`Metadata: ${ev.metadata_status}`}
                        tone={ev.metadata_status === "verified_exif" ? "verified" : "warning"}
                      />
                    </div>
                    <div className="text-xs text-slate-400 font-mono flex flex-wrap gap-x-4 gap-y-1">
                      <span>Dims: {ev.width && ev.height ? `${ev.width}×${ev.height}` : "N/A"}</span>
                      <span>
                        GPS: {ev.gps_lat !== null && ev.gps_lon !== null ? `${ev.gps_lat}, ${ev.gps_lon}` : "Unavailable"}
                      </span>
                      <span>Alt: {ev.altitude_m !== null ? `${ev.altitude_m}m` : "N/A"}</span>
                      <span>Camera: {ev.camera_model || ev.camera_make || "Unavailable"}</span>
                    </div>
                    {ev.file_type === "video" && ev.processing_status === "processing" && (
                      <div className="w-56 bg-slate-800 rounded-full h-1.5 mt-1">
                        <div
                          className="bg-cyan-400 h-1.5 rounded-full transition-all"
                          style={{ width: `${ev.processing_progress}%` }}
                        />
                      </div>
                    )}
                    {ev.error_message && <p className="text-xs text-amber-300">{ev.error_message}</p>}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {ev.gps_lat === null && activeIncident?.latitude !== null && (
                    <button
                      type="button"
                      onClick={() => assignIncidentCenterAsCoverage(ev)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-[11px] text-slate-200 hover:border-cyan-500/50"
                    >
                      <MapPin className="w-3 h-3 text-cyan-400" />
                      Assign Incident Coverage Area
                    </button>
                  )}
                  {ev.annotated_path && (
                    <a
                      href={mediaUrl(ev.annotated_path)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-500/15 border border-emerald-500/40 px-2.5 py-1.5 text-[11px] text-emerald-300"
                    >
                      <CheckCircle2 className="w-3 h-3" />
                      View Annotated
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
