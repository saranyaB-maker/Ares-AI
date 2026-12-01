import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Check, Plus, Truck, XCircle } from "lucide-react";
import { AlertBanner, EmptyState, SectionHeader, StatusBadge } from "../components/UI";
import { useIncidentContext } from "../hooks/useIncidentContext";
import { api } from "../services/api";
import type { PriorityZone, ResourceAssignment, ResourceItem } from "../types/ares";

const RESOURCE_CATEGORIES = [
  "ambulance",
  "rescue_team",
  "fire_team",
  "medical_supply",
  "boat",
  "emergency_food",
  "water_supply",
  "rescue_equipment",
];

export const ResourceDeploymentPage: React.FC = () => {
  const { activeIncidentId } = useIncidentContext();
  const navigate = useNavigate();

  const [resources, setResources] = useState<ResourceItem[]>([]);
  const [assignments, setAssignments] = useState<ResourceAssignment[]>([]);
  const [zones, setZones] = useState<PriorityZone[]>([]);

  const [newRes, setNewRes] = useState({
    name: "",
    category: "rescue_team",
    quantity: 2,
    unit: "teams",
    base_location: "Central Staging Depot",
  });
  const [assignForm, setAssignForm] = useState({ resource_id: "", zone_id: "", quantity_assigned: 1 });

  const loadData = useCallback(async () => {
    if (!activeIncidentId) return;
    const [r, a, z] = await Promise.all([
      api.listResources(activeIncidentId),
      api.listAssignments(activeIncidentId),
      api.listPriorityZones(activeIncidentId),
    ]);
    setResources(r);
    setAssignments(a);
    setZones(z);
    if (r.length > 0 && !assignForm.resource_id) {
      setAssignForm((prev) => ({ ...prev, resource_id: r[0].id }));
    }
    if (z.length > 0 && !assignForm.zone_id) {
      setAssignForm((prev) => ({ ...prev, zone_id: z[0].id }));
    }
  }, [activeIncidentId, assignForm.resource_id, assignForm.zone_id]);

  useEffect(() => {
    loadData().catch(() => {});
  }, [loadData]);

  const handleAddResource = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeIncidentId || !newRes.name.trim()) return;
    await api.createResource({ ...newRes, incident_id: activeIncidentId });
    setNewRes({ ...newRes, name: "" });
    await loadData();
  };

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeIncidentId || !assignForm.resource_id || !assignForm.zone_id) return;
    const zone = zones.find((z) => z.id === assignForm.zone_id);
    await api.assignResource({
      incident_id: activeIncidentId,
      resource_id: assignForm.resource_id,
      zone_id: assignForm.zone_id,
      zone_name: zone?.zone_name || "Selected Zone",
      quantity_assigned: assignForm.quantity_assigned,
    });
    await loadData();
  };

  const handleStatusChange = async (id: string, status: string) => {
    await api.updateAssignment(id, status);
    await loadData();
  };

  if (!activeIncidentId) {
    return (
      <EmptyState
        title="No Active Incident"
        description="Activate a disaster or launch Demonstration Mode to plan resource deployments."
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
        title="Emergency Resource Deployment Centre"
        subtitle="Log available response assets, generate priority-based deployment plans, and approve or reassign allocations manually."
      />

      <AlertBanner tone="warning" title="Prototype Planning Notice">
        ARES AI does not automatically dispatch real emergency services. All allocations and routes are prototype planning recommendations requiring human approval.
      </AlertBanner>

      <div className="grid lg:grid-cols-2 gap-5">
        {/* Add Resource */}
        <form onSubmit={handleAddResource} className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-3">
          <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
            <Plus className="w-4 h-4 text-cyan-400" /> Log Available Emergency Resource
          </h2>
          <div className="grid sm:grid-cols-2 gap-3 text-xs">
            <div>
              <label htmlFor="res-name" className="block text-slate-400 mb-1">Resource Name</label>
              <input
                id="res-name"
                required
                value={newRes.name}
                onChange={(e) => setNewRes({ ...newRes, name: e.target.value })}
                placeholder="e.g. Swift-Water Boat Team 2"
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="res-cat" className="block text-slate-400 mb-1">Category</label>
              <select
                id="res-cat"
                value={newRes.category}
                onChange={(e) => setNewRes({ ...newRes, category: e.target.value })}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-slate-100"
              >
                {RESOURCE_CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c.replace(/_/g, " ")}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="res-qty" className="block text-slate-400 mb-1">Quantity</label>
              <input
                id="res-qty"
                type="number"
                min={1}
                value={newRes.quantity}
                onChange={(e) => setNewRes({ ...newRes, quantity: Number(e.target.value) })}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="res-loc" className="block text-slate-400 mb-1">Base Staging Location</label>
              <input
                id="res-loc"
                required
                value={newRes.base_location}
                onChange={(e) => setNewRes({ ...newRes, base_location: e.target.value })}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-slate-100"
              />
            </div>
          </div>
          <button type="submit" className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950">
            Add Resource to Pool
          </button>
        </form>

        {/* Manual Assignment */}
        <form onSubmit={handleAssign} className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-3">
          <h2 className="text-sm font-bold text-slate-100 flex items-center gap-2">
            <Truck className="w-4 h-4 text-blue-400" /> Assign Resource to Priority Zone
          </h2>
          <div className="space-y-3 text-xs">
            <div>
              <label htmlFor="asn-res" className="block text-slate-400 mb-1">Select Resource</label>
              <select
                id="asn-res"
                value={assignForm.resource_id}
                onChange={(e) => setAssignForm({ ...assignForm, resource_id: e.target.value })}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-slate-100"
              >
                {resources.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} ({r.available_quantity}/{r.quantity} {r.unit} available)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="asn-zone" className="block text-slate-400 mb-1">Destination Priority Zone</label>
              <select
                id="asn-zone"
                value={assignForm.zone_id}
                onChange={(e) => setAssignForm({ ...assignForm, zone_id: e.target.value })}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-slate-100"
              >
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.zone_code} — {z.zone_name} ({z.priority_score}/100)
                  </option>
                ))}
              </select>
            </div>
          </div>
          <button
            type="submit"
            disabled={!resources.length || !zones.length}
            className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-40"
          >
            Create Deployment Plan + Route
          </button>
        </form>
      </div>

      {/* Resource Inventory */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-3">
        <h2 className="text-sm font-bold text-slate-100">Resource Inventory ({resources.length})</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {resources.map((r) => (
            <div key={r.id} className="rounded-lg bg-slate-950 border border-slate-800 p-3 text-xs space-y-1">
              <div className="font-bold text-slate-100">{r.name}</div>
              <div className="text-slate-400 capitalize">{r.category.replace(/_/g, " ")} • {r.base_location}</div>
              <div className="font-mono text-cyan-300">
                Available: {r.available_quantity} / {r.quantity} {r.unit}
              </div>
              <StatusBadge label={r.status.toUpperCase()} tone={r.available_quantity > 0 ? "verified" : "warning"} />
            </div>
          ))}
        </div>
      </section>

      {/* Deployment Assignments */}
      <section className="rounded-xl bg-[#0b1220] border border-slate-800 p-5 space-y-3">
        <h2 className="text-sm font-bold text-slate-100">Deployment Recommendations &amp; Approvals ({assignments.length})</h2>
        {assignments.length === 0 ? (
          <p className="text-xs text-slate-400">No deployment plans created yet.</p>
        ) : (
          <div className="space-y-3">
            {assignments.map((a) => (
              <div key={a.id} className="rounded-lg bg-slate-950 border border-slate-800 p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-100">{a.zone_name}</span>
                    <StatusBadge
                      label={a.status.toUpperCase()}
                      tone={a.status === "approved" ? "verified" : a.status === "cancelled" ? "critical" : "warning"}
                    />
                  </div>
                  <p className="text-slate-300">{a.rationale}</p>
                  <p className="font-mono text-[11px] text-slate-400">
                    Route: {a.route_distance_km ?? "N/A"} km (~{a.route_duration_min ?? "N/A"} min) via {a.route_source}
                  </p>
                  <p className="text-[11px] text-amber-300/90">{a.route_safety_note}</p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleStatusChange(a.id, "approved")}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-500/20 border border-emerald-500/40 px-3 py-1.5 text-emerald-300 hover:bg-emerald-500/30"
                  >
                    <Check className="w-3.5 h-3.5" /> Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => handleStatusChange(a.id, "cancelled")}
                    className="inline-flex items-center gap-1 rounded-lg bg-red-500/15 border border-red-500/35 px-3 py-1.5 text-red-300 hover:bg-red-500/25"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Cancel
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
