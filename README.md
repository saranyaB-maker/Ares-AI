# ARES AI — Agentic Rescue & Emergency Intelligence System

**Tagline:** *From Disaster Evidence to Intelligent Rescue.*
**Competition:** PROMPTWARS × TECHSPARK

> **PROTOTYPE DISCLAIMER:** ARES AI is a decision-support prototype and is **not** a replacement for trained emergency responders or official emergency coordination. Facility presence does not verify bed, ambulance, or crew availability, and suggested routes are not independently verified safe.

---

## Key Features

1. **One-Minute Disaster Activation**: Register an incident with only **Location** and **Disaster Type**. Automatically resolves coordinates (Google Geocoding / OSM Nominatim fallback), weather (OpenWeatherMap / Open-Meteo), and nearby emergency facilities (Google Places / OSM Overpass).
2. **Satellite-to-Rescue & Multi-Temporal Change Intelligence**: Google Earth Engine Sentinel-2 NDWI adapter + uploaded before/after optical alignment (ORB homography), RGB water-index proxy, difference heatmaps, swipe comparison, and strict historical-date / uncertainty disclosures.
3. **UAV Evidence & Computer Vision Pipeline**: Multi-file drag-and-drop upload (`JPG`, `PNG`, `WEBP`, `MP4`, `MOV`, `AVI`, `CSV`, `GeoJSON`), real Pillow EXIF GPS/altitude/camera extraction, Ultralytics YOLO object detection, frame-by-frame annotated MP4 generation, and a separate preliminary structural damage assessment service with human review.
4. **Pinhole Camera Georeferencing Engine**: Ground-plane projection using UAV GNSS, altitude, pitch/roll/yaw, focal length, and bounding-box center, enforcing a 4-tier location quality hierarchy (`Verified Metadata`, `Estimated Projection`, `User-Provided Reference`, `Location Unavailable`) + Haversine 10-metre accuracy evaluation.
5. **7-Agent AI Command System**: Seven independent Python modules (`Evidence Analyst`, `Object Detection Agent`, `Damage Assessment Agent`, `GEOINT Agent`, `Risk Prioritisation Agent`, `Emergency Response Agent`, `Mission Commander`) coordinated with deterministic calculations and Google Gemini reasoning.
6. **Rescue Priority Radar & Rescue Gap Intelligence**: Configurable 0–100 priority scoring that excludes & discloses unavailable factors rather than assuming safe defaults, `"WHY THIS AREA FIRST?"` evidence-grounded explanation, and Rescue Gap Radar identifying underserved high-risk zones.
7. **What-If Rescue Simulator & Resource Deployment**: Compare `Priority First`, `Rescue Gap First`, and `Difficult Accessibility` strategies; plan and approve resource assignments with Google Routes / OSRM fallback.
8. **Evidence Confidence Ledger & Exports**: Source trail for every AI output plus downloadable **PDF**, **CSV**, and **GeoJSON (`[lon, lat]`)** mission reports.
9. **Offline Demonstration Mode**: One-click **"LAUNCH LIVE DEMONSTRATION"** creates an isolated synthetic flood scenario without requiring external API keys.

---

## Project Structure

```
ARES-AI/
├── frontend/          # React + Vite + TypeScript + Tailwind + Leaflet + Recharts
├── backend/           # FastAPI + SQLAlchemy + OpenCV + ReportLab + 7 AI Agents
├── ARES_AI_QUALITY_AUDIT.md
└── README.md
```

---

## Local Setup

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Optional for real YOLO weights: pip install ultralytics
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

---

## Automated Tests

```bash
# Backend
cd backend
.venv\Scripts\python.exe -m pytest -v --cov=app

# Frontend
cd frontend
npm test
```

---

## Deployment Notes

- **Frontend (Vercel)**: Set Root Directory to `frontend`, Build Command `npm run build`, Output Directory `dist`, and environment variable `VITE_API_BASE_URL=https://your-render-backend.onrender.com`.
- **Backend (Render)**: Set Root Directory to `backend`, Build Command `pip install -r requirements.txt`, Start Command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, and configure `CORS_ORIGINS`, `DATABASE_URL` (PostgreSQL/PostGIS supported), `GEMINI_API_KEY`, `GOOGLE_MAPS_API_KEY`, and Earth Engine credentials as Render environment variables.
