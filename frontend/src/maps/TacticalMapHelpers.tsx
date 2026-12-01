import React, { useEffect } from "react";
import { useMap } from "react-leaflet";
import L from "leaflet";

export type BasemapStyle = "osm" | "dark" | "satellite" | "offline_grid";

export const BASEMAP_OPTIONS: Array<{ id: BasemapStyle; label: string; url?: string; attribution: string }> = [
  {
    id: "osm",
    label: "OpenStreetMap (No Key)",
    url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution: "&copy; OpenStreetMap contributors",
  },
  {
    id: "dark",
    label: "Dark Command (CartoDB)",
    url: "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
    attribution: "&copy; OpenStreetMap &copy; CARTO",
  },
  {
    id: "satellite",
    label: "Satellite Imagery (Esri)",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attribution: "&copy; Esri World Imagery",
  },
  {
    id: "offline_grid",
    label: "Offline Tactical Grid",
    attribution: "ARES AI Offline Coordinate Grid",
  },
];

/**
 * Ensures Leaflet re-centers cleanly when incident coordinates resolve or change,
 * and calls invalidateSize() so the map never renders blank after route transitions.
 */
export const MapViewSync: React.FC<{ center: [number, number]; zoom?: number }> = ({
  center,
  zoom = 13,
}) => {
  const map = useMap();

  useEffect(() => {
    map.invalidateSize();
    map.setView(center, zoom, { animate: true });
  }, [map, center[0], center[1], zoom]);

  return null;
};

/**
 * Procedural HTML5 Canvas GridLayer that draws lat/lon graticules as an offline fallback
 * whenever external tile servers are unreachable or Offline Tactical Grid mode is selected.
 */
export const OfflineGridLayer: React.FC = () => {
  const map = useMap();

  useEffect(() => {
    const GridClass = L.GridLayer.extend({
      createTile(coords: L.Coords) {
        const tile = document.createElement("canvas");
        const size = this.getTileSize();
        tile.width = size.x;
        tile.height = size.y;
        const ctx = tile.getContext("2d");
        if (ctx) {
          ctx.fillStyle = "#08101e";
          ctx.fillRect(0, 0, size.x, size.y);
          ctx.strokeStyle = "#162642";
          ctx.lineWidth = 1;
          for (let i = 0; i <= size.x; i += 64) {
            ctx.beginPath();
            ctx.moveTo(i, 0);
            ctx.lineTo(i, size.y);
            ctx.stroke();
            ctx.beginPath();
            ctx.moveTo(0, i);
            ctx.lineTo(size.x, i);
            ctx.stroke();
          }
          ctx.strokeStyle = "#1e3a5f";
          ctx.strokeRect(0, 0, size.x, size.y);
          ctx.fillStyle = "#38bdf8";
          ctx.globalAlpha = 0.35;
          ctx.font = "10px monospace";
          ctx.fillText(`Z${coords.z} (${coords.x},${coords.y})`, 8, 16);
        }
        return tile;
      },
    });

    if (typeof (map as any).addLayer !== "function") return;
    const layer = new (GridClass as any)({ zIndex: 0 });
    layer.addTo(map);
    return () => {
      map.removeLayer(layer);
    };
  }, [map]);

  return null;
};
