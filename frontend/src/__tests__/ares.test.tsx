import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { LandingPage } from "../pages/LandingPage";
import { ActivateDisasterPage } from "../pages/ActivateDisasterPage";
import { PriorityRadarPage } from "../pages/PriorityRadarPage";
import { WhatIfSimulatorPage } from "../pages/WhatIfSimulatorPage";
import { EvidenceCentrePage } from "../pages/EvidenceCentrePage";
import { ReportsPage } from "../pages/ReportsPage";
import { CommandLayout } from "../layouts/CommandLayout";
import { IncidentProvider } from "../hooks/useIncidentContext";
import { api } from "../services/api";

// Mock Leaflet MapContainer to avoid canvas/SVG layout errors in test DOM
vi.mock("react-leaflet", () => ({
  MapContainer: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="leaflet-map">{children}</div>
  ),
  TileLayer: () => <div />,
  Marker: () => <div />,
  Popup: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Circle: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  GeoJSON: () => <div />,
  Polyline: () => <div />,
  useMapEvents: () => null,
  useMap: () => ({ setView: vi.fn(), invalidateSize: vi.fn(), addLayer: vi.fn(), removeLayer: vi.fn() }),
}));

describe("ARES AI Frontend Tests (Components, Forms, Navigation, Accessibility)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    vi.spyOn(api, "searchLocations").mockResolvedValue([]);
    vi.spyOn(api, "listIncidents").mockResolvedValue([
      {
        id: "INC-TEST01",
        title: "Flood — Test City",
        disaster_type: "flood",
        location_name: "Test City",
        latitude: 26.185,
        longitude: 91.745,
        geocoding_source: "Mocked",
        status: "active",
        activation_stage: "INCIDENT REGISTERED",
        timeline_json: [{ stage: "INCIDENT REGISTERED", status: "completed" }],
        weather_json: {},
        is_demo: false,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
    ]);
  });

  it("renders Landing Page with accessible heading hierarchy and Command Centre CTA", async () => {
    render(
      <IncidentProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </IncidentProvider>
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/From Disaster Evidence/i);
    expect(screen.getAllByRole("button", { name: /Enter Command Centre/i }).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: /Launch Live Demonstration/i })).toBeInTheDocument();
    await waitFor(() => expect(api.listIncidents).toHaveBeenCalled());
  });

  it("renders CommandLayout with all 13 sidebar navigation links and skip-to-content accessibility link", async () => {
    render(
      <IncidentProvider>
        <MemoryRouter initialEntries={["/app/overview"]}>
          <Routes>
            <Route path="/app" element={<CommandLayout />}>
              <Route path="overview" element={<div>Overview Mock</div>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </IncidentProvider>
    );
    const navLabels = [
      "Overview",
      "Activate Disaster",
      "Evidence Centre",
      "Satellite Intelligence",
      "UAV Intelligence",
      "AI Agent Command",
      "Geospatial Command Map",
      "Rescue Priority Radar",
      "Rescue Gap Intelligence",
      "Resource Deployment",
      "What-If Simulator",
      "Mission Reports",
      "Settings",
    ];
    for (const label of navLabels) {
      expect(screen.getByRole("link", { name: label })).toBeInTheDocument();
    }
    expect(screen.getByText(/Skip to main content/i)).toHaveAttribute("href", "#main-content");
    expect(screen.getByRole("main")).toBeInTheDocument();
    await waitFor(() => expect(api.listIncidents).toHaveBeenCalled());
  });

  it("validates and submits One-Minute Disaster Activation with only location and disaster type", async () => {
    const createSpy = vi.spyOn(api, "createIncident").mockResolvedValue({
      id: "INC-NEW01",
      title: "Cyclone — Puri Coast",
      disaster_type: "cyclone",
      location_name: "Puri Coast",
      latitude: 19.81,
      longitude: 85.83,
      geocoding_source: "Mocked",
      status: "active",
      activation_stage: "GEOGRAPHIC ANALYSIS",
      timeline_json: [],
      weather_json: {},
      is_demo: false,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    });

    render(
      <IncidentProvider>
        <MemoryRouter>
          <ActivateDisasterPage />
        </MemoryRouter>
      </IncidentProvider>
    );

    const locInput = screen.getByLabelText(/Location Name, City, Address, or Landmark/i);
    expect(locInput).toBeRequired();
    fireEvent.change(locInput, { target: { value: "Puri Coast" } });

    const cycloneRadio = screen.getByRole("radio", { name: /Cyclone/i });
    fireEvent.click(cycloneRadio);
    expect(cycloneRadio).toHaveAttribute("aria-checked", "true");

    fireEvent.click(screen.getByRole("button", { name: /ACTIVATE AI RESPONSE/i }));

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          location_name: "Puri Coast",
          disaster_type: "cyclone",
        })
      );
    });
  });

  it("renders Evidence Centre with accessible category/source controls and metadata status", async () => {
    localStorage.setItem("ares_active_incident", "INC-TEST01");
    vi.spyOn(api, "listEvidence").mockResolvedValue([
      {
        id: "EVD-1",
        incident_id: "INC-TEST01",
        filename: "sample.jpg",
        original_filename: "drone_frame_01.jpg",
        file_path: "uploads/sample.jpg",
        annotated_path: null,
        file_type: "image",
        category: "drone_photo",
        source: "UAV Upload",
        file_size_bytes: 1024,
        processing_status: "completed",
        metadata_status: "dimensions_only",
        exif_json: {},
        width: 1280,
        height: 720,
        duration_sec: null,
        fps: null,
        gps_lat: null,
        gps_lon: null,
        altitude_m: null,
        camera_make: null,
        camera_model: null,
        capture_timestamp: null,
        coverage_polygon_json: null,
        detection_timeline_json: [],
        processing_progress: 100,
        error_message: null,
        is_demo: false,
        uploaded_at: new Date().toISOString(),
      },
    ]);

    render(
      <IncidentProvider>
        <MemoryRouter>
          <EvidenceCentrePage />
        </MemoryRouter>
      </IncidentProvider>
    );

    expect(await screen.findByText("drone_frame_01.jpg")).toBeInTheDocument();
    expect(screen.getByLabelText(/Evidence Category/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Source Label/i)).toBeInTheDocument();
    expect(screen.getByText(/GPS: Unavailable/i)).toBeInTheDocument();
  });

  it("renders Priority Radar and invokes WHY THIS AREA FIRST explanation", async () => {
    localStorage.setItem("ares_active_incident", "INC-TEST01");
    vi.spyOn(api, "listPriorityZones").mockResolvedValue([
      {
        id: "RSK-1",
        incident_id: "INC-TEST01",
        zone_code: "ZONE-A",
        zone_name: "Sector 1",
        latitude: 26.185,
        longitude: 91.745,
        radius_m: 350,
        priority_score: 86.5,
        risk_category: "CRITICAL",
        weights_json: {},
        factors_json: {
          human_presence: {
            raw_score: 90,
            configured_weight: 0.25,
            effective_weight: 0.5,
            contribution: 45,
            status: "Available",
          },
        },
        missing_factors_json: ["population_exposure"],
        detected_people: 3,
        damage_observations: 1,
        accessibility_status: "Unverified",
        recommended_action: "Dispatch boat team",
        confidence_score: 88,
        explanation_text: null,
        supporting_evidence_json: ["demo_uav.jpg"],
        is_demo: false,
      },
    ]);
    const explainSpy = vi.spyOn(api, "explainPriorityZone").mockResolvedValue({
      zone_id: "RSK-1",
      mode: "deterministic",
      explanation: "Priority Score 86.5/100 due to 3 detected people.",
    });

    render(
      <IncidentProvider>
        <MemoryRouter>
          <PriorityRadarPage />
        </MemoryRouter>
      </IncidentProvider>
    );

    const btn = await screen.findByRole("button", { name: /WHY THIS AREA FIRST\?/i });
    fireEvent.click(btn);

    await waitFor(() => {
      expect(explainSpy).toHaveBeenCalledWith("RSK-1");
      expect(screen.getByText(/Priority Score 86\.5\/100 due to 3 detected people/i)).toBeInTheDocument();
    });
  });

  it("runs What-If Simulator and displays RECOMMENDED PLAN, ALTERNATIVE PLAN, and UNADDRESSED NEEDS", async () => {
    localStorage.setItem("ares_active_incident", "INC-TEST01");
    vi.spyOn(api, "runSimulator").mockResolvedValue({
      disclaimer: "PLANNING SIMULATION ONLY",
      explanation: "Priority First covers 82% priority weight.",
      recommended_plan: {
        strategy: "priority_first",
        strategy_label: "Scenario A: Highest Priority First",
        zones_covered: 1,
        total_estimated_route_km: 2.4,
        priority_weighted_coverage_pct: 82,
        allocations: [{ zone_code: "ZONE-A", coverage_status: "Full", teams_assigned: 2, ambulances_assigned: 1, supply_units_assigned: 1 }],
      },
      alternative_plan: {
        strategy: "rescue_gap_first",
        strategy_label: "Scenario B: Largest Rescue Gap First",
        zones_covered: 1,
        total_estimated_route_km: 3.1,
        priority_weighted_coverage_pct: 70,
        allocations: [],
      },
      unaddressed_needs: [{ zone_code: "ZONE-B", priority_score: 62, reason: "Teams exhausted" }],
      selected_plan: { bottlenecks: [] },
      scenario_comparison: [
        { strategy_label: "Scenario A", priority_weighted_coverage_pct: 82, resource_utilisation_pct: 90, uncovered_count: 1 },
      ],
    });

    render(
      <IncidentProvider>
        <MemoryRouter>
          <WhatIfSimulatorPage />
        </MemoryRouter>
      </IncidentProvider>
    );

    const runBtn = await screen.findByRole("button", { name: /Run Scenario Comparison/i });
    fireEvent.click(runBtn);

    await waitFor(() => {
      expect(screen.getByText("RECOMMENDED PLAN")).toBeInTheDocument();
      expect(screen.getByText("ALTERNATIVE PLAN")).toBeInTheDocument();
      expect(screen.getByText("UNADDRESSED NEEDS")).toBeInTheDocument();
    });
  });

  it("renders ReportsPage with PDF, CSV, and GeoJSON download links", async () => {
    localStorage.setItem("ares_active_incident", "INC-TEST01");
    vi.spyOn(api, "listReports").mockResolvedValue([
      {
        id: "RPT-1",
        incident_id: "INC-TEST01",
        title: "Mission Intelligence Report — Test City",
        summary_json: { detections_count: 5, priority_zones_count: 2, geojson_features: 8 },
        is_demo: false,
        created_at: new Date().toISOString(),
      },
    ]);

    render(
      <IncidentProvider>
        <MemoryRouter>
          <ReportsPage />
        </MemoryRouter>
      </IncidentProvider>
    );

    expect(await screen.findByRole("link", { name: /Download PDF/i })).toHaveAttribute(
      "href",
      expect.stringContaining("format=pdf")
    );
    expect(screen.getByRole("link", { name: /Download CSV/i })).toHaveAttribute(
      "href",
      expect.stringContaining("format=csv")
    );
    expect(screen.getByRole("link", { name: /Download GeoJSON/i })).toHaveAttribute(
      "href",
      expect.stringContaining("format=geojson")
    );
  });
});
