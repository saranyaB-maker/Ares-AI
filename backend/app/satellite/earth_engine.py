from typing import Any, Dict, Optional
from app.config.settings import settings


class EarthEngineAdapter:
    """
    Google Earth Engine integration adapter.
    Supports service-account or project authentication when EARTH_ENGINE_ENABLED=true.
    """

    def __init__(self) -> None:
        self.ee = None
        self.initialized = False
        self.last_error: Optional[str] = None

    def test_connection(self) -> Dict[str, Any]:
        if not settings.EARTH_ENGINE_ENABLED:
            return {
                "configured": False,
                "connected": False,
                "status_message": "Disabled (EARTH_ENGINE_ENABLED=false)",
            }

        try:
            import ee
            if settings.GOOGLE_APPLICATION_CREDENTIALS:
                credentials = ee.ServiceAccountCredentials(
                    email=None,
                    key_file=settings.GOOGLE_APPLICATION_CREDENTIALS,
                )
                ee.Initialize(credentials=credentials, project=settings.GOOGLE_CLOUD_PROJECT or None)
            elif settings.GOOGLE_CLOUD_PROJECT:
                ee.Initialize(project=settings.GOOGLE_CLOUD_PROJECT)
            else:
                ee.Initialize()

            # Light verification call
            _ = ee.Number(1).getInfo()
            self.ee = ee
            self.initialized = True
            self.last_error = None
            return {
                "configured": True,
                "connected": True,
                "status_message": f"Connected to Google Earth Engine (project: {settings.GOOGLE_CLOUD_PROJECT or 'default'})",
            }
        except Exception as exc:
            self.initialized = False
            self.last_error = str(exc)
            return {
                "configured": bool(settings.GOOGLE_CLOUD_PROJECT or settings.GOOGLE_APPLICATION_CREDENTIALS),
                "connected": False,
                "status_message": f"Earth Engine unavailable: {exc}",
            }

    def query_sentinel2_ndwi(
        self,
        lat: float,
        lon: float,
        pre_start: str,
        pre_end: str,
        post_start: str,
        post_end: str,
        aoi_radius_km: float = 3.0,
    ) -> Dict[str, Any]:
        status = self.test_connection()
        if not status["connected"] or self.ee is None:
            return {"available": False, "error": status["status_message"]}

        ee = self.ee
        try:
            point = ee.Geometry.Point([lon, lat])
            aoi = point.buffer(aoi_radius_km * 1000.0).bounds()

            col = (
                ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                .filterBounds(aoi)
                .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 35))
            )

            pre_col = col.filterDate(pre_start, pre_end).sort("CLOUDY_PIXEL_PERCENTAGE")
            post_col = col.filterDate(post_start, post_end).sort("system:time_start", False)

            pre_img = pre_col.first()
            post_img = post_col.first()

            if pre_img is None or post_img is None:
                return {"available": False, "error": "No cloud-free Sentinel-2 scenes found in date window."}

            pre_date = ee.Date(pre_img.get("system:time_start")).format("YYYY-MM-dd").getInfo()
            post_date = ee.Date(post_img.get("system:time_start")).format("YYYY-MM-dd").getInfo()

            # NDWI = (Green B3 - NIR B8) / (Green B3 + NIR B8)
            pre_ndwi = pre_img.normalizedDifference(["B3", "B8"]).rename("NDWI")
            post_ndwi = post_img.normalizedDifference(["B3", "B8"]).rename("NDWI")
            ndwi_delta = post_ndwi.subtract(pre_ndwi).rename("NDWI_DELTA")

            flooded_mask = post_ndwi.gt(0.15).And(ndwi_delta.gt(0.12))
            pixel_area = flooded_mask.multiply(ee.Image.pixelArea())
            stats = pixel_area.reduceRegion(
                reducer=ee.Reducer.sum(),
                geometry=aoi,
                scale=20,
                maxPixels=1e8,
            ).getInfo()

            flooded_sqm = float(stats.get("NDWI", 0.0) or 0.0)
            flooded_sqkm = round(flooded_sqm / 1e6, 3)

            pre_thumb = pre_img.getThumbURL({"bands": ["B4", "B3", "B2"], "min": 0, "max": 3000, "region": aoi, "dimensions": 640})
            post_thumb = post_img.getThumbURL({"bands": ["B4", "B3", "B2"], "min": 0, "max": 3000, "region": aoi, "dimensions": 640})

            return {
                "available": True,
                "dataset": "Google Earth Engine: COPERNICUS/S2_SR_HARMONIZED",
                "pre_acquisition_date": pre_date,
                "post_acquisition_date": post_date,
                "is_historical": True,
                "index_method": "Sentinel-2 NDWI = (B3 - B8) / (B3 + B8)",
                "affected_area_sqkm": flooded_sqkm,
                "pre_thumb_url": pre_thumb,
                "post_thumb_url": post_thumb,
            }
        except Exception as exc:
            return {"available": False, "error": str(exc)}


earth_engine_adapter = EarthEngineAdapter()
