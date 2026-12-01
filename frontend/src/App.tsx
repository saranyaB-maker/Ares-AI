import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { IncidentProvider } from "./hooks/useIncidentContext";
import { CommandLayout } from "./layouts/CommandLayout";
import { LandingPage } from "./pages/LandingPage";

// Lazy-load command workspace pages for fast initial bundle & performance
const OverviewPage = lazy(() => import("./pages/OverviewPage").then((m) => ({ default: m.OverviewPage })));
const ActivateDisasterPage = lazy(() => import("./pages/ActivateDisasterPage").then((m) => ({ default: m.ActivateDisasterPage })));
const EvidenceCentrePage = lazy(() => import("./pages/EvidenceCentrePage").then((m) => ({ default: m.EvidenceCentrePage })));
const SatelliteIntelligencePage = lazy(() => import("./pages/SatelliteIntelligencePage").then((m) => ({ default: m.SatelliteIntelligencePage })));
const UAVIntelligencePage = lazy(() => import("./pages/UAVIntelligencePage").then((m) => ({ default: m.UAVIntelligencePage })));
const AgentsPage = lazy(() => import("./pages/AgentsPage").then((m) => ({ default: m.AgentsPage })));
const GeospatialMapPage = lazy(() => import("./pages/GeospatialMapPage").then((m) => ({ default: m.GeospatialMapPage })));
const PriorityRadarPage = lazy(() => import("./pages/PriorityRadarPage").then((m) => ({ default: m.PriorityRadarPage })));
const RescueGapPage = lazy(() => import("./pages/RescueGapPage").then((m) => ({ default: m.RescueGapPage })));
const ResourceDeploymentPage = lazy(() => import("./pages/ResourceDeploymentPage").then((m) => ({ default: m.ResourceDeploymentPage })));
const WhatIfSimulatorPage = lazy(() => import("./pages/WhatIfSimulatorPage").then((m) => ({ default: m.WhatIfSimulatorPage })));
const ReportsPage = lazy(() => import("./pages/ReportsPage").then((m) => ({ default: m.ReportsPage })));
const SettingsPage = lazy(() => import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage })));

const PageLoader = () => (
  <div role="status" className="p-8 text-center text-xs font-mono text-cyan-300 animate-pulse">
    Loading Command Module...
  </div>
);

export const AppRoutes: React.FC = () => (
  <Suspense fallback={<PageLoader />}>
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/app" element={<CommandLayout />}>
        <Route index element={<Navigate to="/app/overview" replace />} />
        <Route path="overview" element={<OverviewPage />} />
        <Route path="activate" element={<ActivateDisasterPage />} />
        <Route path="evidence" element={<EvidenceCentrePage />} />
        <Route path="satellite" element={<SatelliteIntelligencePage />} />
        <Route path="uav" element={<UAVIntelligencePage />} />
        <Route path="agents" element={<AgentsPage />} />
        <Route path="map" element={<GeospatialMapPage />} />
        <Route path="priority" element={<PriorityRadarPage />} />
        <Route path="gaps" element={<RescueGapPage />} />
        <Route path="resources" element={<ResourceDeploymentPage />} />
        <Route path="simulator" element={<WhatIfSimulatorPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  </Suspense>
);

export function App() {
  return (
    <IncidentProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </IncidentProvider>
  );
}

export default App;
