import re
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Deque, Dict
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


# Magic byte signatures for supported media types
def validate_file_magic_bytes(raw_bytes: bytes, ext: str) -> bool:
    """Verify actual file content matches declared extension to prevent MIME spoofing."""
    if not raw_bytes:
        return False
    head = raw_bytes[:32]
    ext = ext.lower()
    if ext in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if ext == ".png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    if ext in (".mp4", ".mov"):
        # ISO Base Media / QuickTime ftyp or moov box
        return b"ftyp" in head[:16] or b"moov" in head[:16] or b"wide" in head[:16]
    if ext == ".avi":
        return head[:4] == b"RIFF" and head[8:12] == b"AVI "
    if ext == ".csv":
        # Printable UTF-8 text without null bytes
        return b"\x00" not in raw_bytes[:1024]
    if ext == ".geojson":
        stripped = raw_bytes.lstrip()
        return stripped.startswith(b"{") or stripped.startswith(b"[")
    return False


def safe_resolve_path(base_dir: Path, target_path: Path) -> Path:
    """Ensure resolved target_path stays strictly inside base_dir (prevents path traversal)."""
    resolved_base = base_dir.resolve()
    resolved_target = target_path.resolve()
    if not resolved_target.is_relative_to(resolved_base):
        raise ValueError("Access denied: path traversal detected")
    return resolved_target


def sanitize_text(value: str, max_len: int = 500) -> str:
    """Strip control characters and collapse dangerous whitespace."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value).strip()
    return cleaned[:max_len]


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple sliding-window per-IP rate limiter for API routes."""

    def __init__(self, app, max_requests: int = 300, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/api"):
            client_ip = request.client.host if request.client else "unknown"
            now = time.monotonic()
            q = self._hits[client_ip]
            cutoff = now - self.window_seconds
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please retry shortly."},
                )
            q.append(now)
        return await call_next(request)
