from typing import Any, Dict, Optional
import httpx
from app.config.settings import settings


class GeminiService:
    """
    Modular Google Gemini integration service using the Gemini Generative Language REST API.
    Never claims connection without testing; degrades gracefully to deterministic summaries when offline.
    """

    def is_configured(self) -> bool:
        return bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip())

    async def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "configured": False,
                "connected": False,
                "status_message": "Not configured (GEMINI_API_KEY missing)",
            }
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.get(url, headers={"x-goog-api-key": settings.GEMINI_API_KEY})
                if r.status_code == 200:
                    return {
                        "configured": True,
                        "connected": True,
                        "status_message": f"Connected ({settings.GEMINI_MODEL})",
                    }
                return {
                    "configured": True,
                    "connected": False,
                    "status_message": f"Gemini API returned HTTP {r.status_code}",
                }
        except Exception as exc:
            return {
                "configured": True,
                "connected": False,
                "status_message": f"Gemini connection error: {exc}",
            }

    async def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
    ) -> Dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "text": None, "error": "GEMINI_API_KEY not configured"}

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
        payload: Dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": 900},
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    url,
                    headers={"x-goog-api-key": settings.GEMINI_API_KEY},
                    json=payload,
                )
                if resp.status_code != 200:
                    return {"ok": False, "text": None, "error": f"HTTP {resp.status_code}: {resp.text[:200]}"}
                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    return {"ok": False, "text": None, "error": "No candidates returned by Gemini"}
                parts = candidates[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts).strip()
                return {"ok": True, "text": text, "error": None}
        except Exception as exc:
            return {"ok": False, "text": None, "error": str(exc)}


gemini_service = GeminiService()
