import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Camera, Check, Compass, Download, ShieldAlert, Video } from "lucide-react";
import { AlertBanner, EmptyState, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { api, mediaUrl } from "../services/api";
import type { DamageAssessment, EvidenceFile, UAVDetection } from "../types/ares";

export const UAVIntelligencePage: React.FC = () => {
  const { activeIncidentId } = useIncidentContext();
  const navigate = useNavigate();

  const [evidence, setEvidence] = useState<EvidenceFile[]>([]);
  const [detections, setDetections] = useState<UAVDetection[]>([]);
  const [damages, setDamages] = useState<DamageAssessment[]>([]);
  const [classFilter, setClassFilter] = useState("all");

  // Georeferencing Accuracy Evaluator state
  const [geoInput, setGeoInput] = useState({
    uav_lat: 26.1874,
    uav_lon: 91.744,
    altitude_m: 85,
    pitch_deg: -90,
    roll_deg: 0,
    yaw_deg: 0,
    focal_length_mm: 24,
    sensor_width_mm: 36,
    image_width: 1280,
    image_height: 720,
    bbox_cx: 320,
    bbox_cy: 165,
    ground_truth_lat: 26.18765,
    ground_truth_lon: 91.74375,
  });
  const [geoResult, setGeoResult] = useState<any>(null);

  const loadAll = useCallback(async () => {
    if (!activeIncidentId) return;
    const [ev, dets, dmgs] = await Promise.all([
      api.listEvidence(activeIncidentId),
      api.listDetections(activeIncidentId, classFilter),
      api.listDamage(activeIncidentId),
    ]);
    setEvidence(ev);
    setDetections(dets);
    setDamages(dmgs);
  }, [activeIncidentId, classFilter]);

  useEffect(() => {
    loadAll().catch(() => {});
  }, [loadAll]);

  const handleReviewDamage = async (dmg: DamageAssessment, newSeverity: string) => {
    await api.reviewDamage(dmg.id, newSeverity, "Verified via UAV visual inspection panel");
    await loadAll();
  };

  const handleRunGeorefEval = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await api.projectGeoref(geoInput);
    setGeoResult(res);
  };

  if (!activeIncidentId) {
    return (
      <EmptyState
        title="No Active Incident"
        description="Activate a disaster or launch Demonstration Mode to inspect UAV vision detections and damage assessments."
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

  const images = evidence.filter((e) => e.file_type === "image");
  const videos = evidence.filter((e) => e.file_type === "video");
  const uniqueClasses = Array.from(new Set(detections.map((d) => d.object_class)));

  return (
    <div className="space-y-6">
      <SectionHeader
        title="UAV Computer Vision, Annotated Video & Georeferencing"
        subtitle="YOLO detections, preliminary structural damage human-review queue, annotated video playback, and pinhole ground projection accuracy."
      />

      {/* Annotated Images */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
            <Camera className="w-4 h-4 text-cyan-400" />
            Annotated UAV Imagery ({images.length})
          </h2>
          <div className="flex items-center gap-2">
            <label htmlFor="det-class-filter" className="text-xs text-slate-400">Filter Class:</label>
            <select
              id="det-class-filter"
              value={classFilter}
              onChange={(e) => setClassFilter(e.target.value)}
              className="rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-100"
            >
              <option value="all">All Classes</option>
              {["person", "car", "truck", "bus", "motorcycle", "bicycle", ...uniqueClasses]
                .filter((v, i, a) => a.indexOf(v) === i)
                .map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
            </select>
          </div>
        </div>

        {images.length === 0 ? (
          <p className="text-xs text-slate-400">No UAV images uploaded yet. Visit Evidence Centre to upload imagery.</p>
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {images.map((im) => (
              <div key={im.id} className="rounded-xl bg-slate-950 border border-slate-800 p-3 space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-200">{im.original_filename}</span>
                  <StatusBadge label={im.annotated_path ? "Annotated" : im.processing_status} tone="info" />
                </div>
                <img
                  src={mediaUrl(im.annotated_path || im.file_path)}
                  alt={`UAV frame ${im.original_filename}`}
                  className="w-full h-56 object-contain rounded bg-black"
                />
                <div className="text-[11px] font-mono text-slate-400">
                  Metadata: {im.metadata_status} | GPS: {im.gps_lat ? `${im.gps_lat}, ${im.gps_lon}` : "Unavailable"} | Alt: {im.altitude_m ?? "N/A"}m
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Annotated Videos */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
        <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
          <Video className="w-4 h-4 text-blue-400" />
          Annotated UAV Videos ({videos.length})
        </h2>
        {videos.length === 0 ? (
          <p className="text-xs text-slate-400">No UAV videos uploaded yet. Upload MP4/MOV/AVI in Evidence Centre.</p>
        ) : (
          <div className="space-y-4">
            {videos.map((v) => (
              <div key={v.id} className="rounded-xl bg-slate-950 border border-slate-800 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-slate-100">{v.original_filename}</span>
                  <div className="flex items-center gap-2">
                    <StatusBadge label={`${v.processing_status} (${v.processing_progress}%)`} tone={v.processing_status === "completed" ? "verified" : "warning"} />
                    {v.annotated_path && (
                      <a
                        href={mediaUrl(v.annotated_path)}
                        download={`annotated_${v.original_filename}.mp4`}
                        className="inline-flex items-center gap-1 rounded-lg bg-cyan-500 px-3 py-1.5 text-xs font-bold text-slate-950"
                      >
                        <Download className="w-3.5 h-3.5" /> Download Annotated Video
                      </a>
                    )}
                  </div>
                </div>
                <div className="grid md:grid-cols-2 gap-4">
                  <div>
                    <p className="text-xs text-slate-400 mb-1">Original Video</p>
                    <video controls src={mediaUrl(v.file_path)} className="w-full rounded-lg bg-black max-h-60" />
                  </div>
                  <div>
                    <p className="text-xs text-slate-400 mb-1">Annotated Output (YOLO + Timestamps)</p>
                    {v.annotated_path ? (
                      <video controls src={mediaUrl(v.annotated_path)} className="w-full rounded-lg bg-black max-h-60" />
                    ) : (
                      <p className="text-xs text-amber-300 pt-10">Processing video frames...</p>
                    )}
                  </div>
                </div>
                {v.detection_timeline_json?.length > 0 && (
                  <div className="text-[11px] font-mono text-slate-300 bg-slate-900 rounded-lg p-2.5 overflow-x-auto">
                    Detection Timeline: {v.detection_timeline_json.slice(0, 8).map((t) => `[${t.timestamp_sec}s: ${t.total_objects}]`).join("  ")}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Detections Table */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-3">
        <h2 className="text-sm font-bold text-slate-100">Detected Objects ({detections.length})</h2>
        {detections.length === 0 ? (
          <p className="text-xs text-slate-400">No detections matched the current filter.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400 uppercase font-mono text-[11px]">
                <tr>
                  <th className="py-2 pr-3">Class</th>
                  <th className="py-2 pr-3">Conf</th>
                  <th className="py-2 pr-3">Frame/Time</th>
                  <th className="py-2 pr-3">Coordinates</th>
                  <th className="py-2 pr-3">Location Quality</th>
                  <th className="py-2 pr-3">Model / Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {detections.slice(0, 40).map((d) => (
                  <tr key={d.id} className="text-slate-200">
                    <td className="py-2 pr-3 font-semibold uppercase">{d.object_class}</td>
                    <td className="py-2 pr-3 font-mono">{(d.confidence * 100).toFixed(1)}%</td>
                    <td className="py-2 pr-3 font-mono">F{d.frame_number} ({d.timestamp_sec}s)</td>
                    <td className="py-2 pr-3 font-mono">
                      {d.latitude !== null ? `${d.latitude.toFixed(5)}, ${d.longitude?.toFixed(5)}` : "Unavailable"}
                    </td>
                    <td className="py-2 pr-3">
                      <StatusBadge
                        label={d.location_quality}
                        tone={d.location_quality === "Verified Metadata" ? "verified" : d.location_quality === "Location Unavailable" ? "warning" : "info"}
                      />
                    </td>
                    <td className="py-2 pr-3 text-slate-400">{d.model_name} • {d.source_file}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Building Damage Assessment + Human Review */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-amber-400" />
            Building &amp; Infrastructure Damage Assessment (Separate Service)
          </h2>
        </div>
        <AlertBanner tone="warning" title="Preliminary Classifier Disclosure">
          Generic YOLO object detection is NOT used as a structural damage classifier. Unverified observations are marked preliminary and require operator verification.
        </AlertBanner>
        {damages.length === 0 ? (
          <p className="text-xs text-slate-400">Run Multi-Agent Pipeline on uploaded images to generate preliminary damage observations.</p>
        ) : (
          <div className="space-y-2.5">
            {damages.map((dm) => (
              <div key={dm.id} className="rounded-lg bg-slate-950 border border-slate-800 p-3 flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-bold text-slate-100">{dm.target_label}</span>
                    <StatusBadge
                      label={dm.severity}
                      tone={dm.severity.includes("Severe") || dm.severity.includes("collapse") ? "critical" : dm.severity.includes("Minor") ? "warning" : "neutral"}
                    />
                    <StatusBadge
                      label={dm.human_verified ? "Human Verified" : "Preliminary — Needs Review"}
                      tone={dm.human_verified ? "verified" : "warning"}
                    />
                  </div>
                  <p className="text-[11px] text-slate-400">{dm.provenance}</p>
                </div>
                <div className="flex items-center gap-2">
                  <select
                    aria-label={`Verify damage severity for ${dm.target_label}`}
                    defaultValue={dm.severity}
                    onChange={(e) => handleReviewDamage(dm, e.target.value)}
                    className="rounded-lg bg-slate-900 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-200"
                  >
                    <option value="No visible damage">No visible damage</option>
                    <option value="Minor visible damage">Minor visible damage</option>
                    <option value="Severe visible damage">Severe visible damage</option>
                    <option value="Possible structural collapse">Possible structural collapse</option>
                    <option value="Uncertain">Uncertain</option>
                  </select>
                  <button
                    type="button"
                    onClick={() => handleReviewDamage(dm, dm.severity)}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-500/20 border border-emerald-500/40 px-2.5 py-1.5 text-xs text-emerald-300 hover:bg-emerald-500/30"
                  >
                    <Check className="w-3.5 h-3.5" /> Verify
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Pinhole Georeferencing & 10m Accuracy Evaluator */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-4">
        <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
          <Compass className="w-4 h-4 text-cyan-400" />
          Georeferencing Engine &amp; 10-Metre Accuracy Validation
        </h2>
        <form onSubmit={handleRunGeorefEval} className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          {[
            { k: "uav_lat", label: "UAV Latitude" },
            { k: "uav_lon", label: "UAV Longitude" },
            { k: "altitude_m", label: "Altitude (m)" },
            { k: "pitch_deg", label: "Camera Pitch (deg)" },
            { k: "yaw_deg", label: "Camera Yaw (deg)" },
            { k: "focal_length_mm", label: "Focal Length (mm)" },
            { k: "bbox_cx", label: "BBox Center X (px)" },
            { k: "bbox_cy", label: "BBox Center Y (px)" },
            { k: "ground_truth_lat", label: "Ground Truth Lat" },
            { k: "ground_truth_lon", label: "Ground Truth Lon" },
          ].map((f) => (
            <div key={f.k}>
              <label htmlFor={`geo-${f.k}`} className="block text-[11px] text-slate-400 mb-1">{f.label}</label>
              <input
                id={`geo-${f.k}`}
                type="number"
                step="any"
                value={(geoInput as any)[f.k]}
                onChange={(e) => setGeoInput({ ...geoInput, [f.k]: Number(e.target.value) })}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-100 font-mono"
              />
            </div>
          ))}
          <div className="col-span-2 flex items-end">
            <button
              type="submit"
              className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-cyan-400"
            >
              Project &amp; Evaluate Haversine Error
            </button>
          </div>
        </form>

        {geoResult && (
          <div className="rounded-lg bg-slate-950 border border-slate-800 p-3 text-xs font-mono space-y-1 text-slate-200">
            <div>
              Projected: ({geoResult.projection.latitude}, {geoResult.projection.longitude}) | Quality: {geoResult.projection.location_quality} | Offset N/E: {geoResult.projection.offset_north_m}m / {geoResult.projection.offset_east_m}m
            </div>
            {geoResult.accuracy_evaluation && (
              <div className={geoResult.accuracy_evaluation.meets_10m_target ? "text-emerald-300" : "text-amber-300"}>
                Haversine Error: {geoResult.accuracy_evaluation.mean_error_m} m — {geoResult.accuracy_evaluation.note}
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
};
