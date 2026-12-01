import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Deque, Dict, Optional
from fastapi import Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware
from app.config.settings import settings


SAFE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{3,64}$")
_bearer_scheme = HTTPBearer(auto_error=False)


def validate_safe_id(value: str, field_name: str = "id") -> str:
    """Reject path separators or special characters in identifiers used for file paths."""
    if not value or not SAFE_ID_PATTERN.match(value):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {field_name} format.",
        )
    return value


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal components and unsafe characters from uploaded filenames."""
    base = Path(filename or "upload.bin").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:120] or "upload.bin"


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
        return b"ftyp" in head[:16] or b"moov" in head[:16] or b"wide" in head[:16]
    if ext == ".avi":
        return head[:4] == b"RIFF" and head[8:12] == b"AVI "
    if ext == ".csv":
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
    """Strip control characters, angle brackets/script tags, and collapse unsafe whitespace."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value)
    cleaned = re.sub(r"<[^>]*>", "", cleaned).strip()
    return cleaned[:max_len]


# ---------- Password Hashing & HMAC-SHA256 Token Auth ----------
def hash_password(password: str, salt_hex: Optional[str] = None) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, digest_hex = stored_hash.split(":", 1)
        candidate = hash_password(password, salt_hex=salt_hex)
        return hmac.compare_digest(candidate, f"{salt_hex}:{digest_hex}")
    except Exception:
        return False


def create_access_token(subject: str, role: str = "commander", ttl_seconds: int = 3600) -> str:
    header = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()).rstrip(b"=")
    payload_obj = {"sub": subject, "role": role, "exp": int(time.time()) + ttl_seconds}
    payload = base64.urlsafe_b64encode(json.dumps(payload_obj).encode()).rstrip(b"=")
    signing_input = header + b"." + payload
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).rstrip(b"=")
    return (signing_input + b"." + sig_b64).decode("ascii")


def verify_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
        expected_sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest()
        padded_sig = parts[2] + "=" * ((4 - len(parts[2]) % 4) % 4)
        actual_sig = base64.urlsafe_b64decode(padded_sig)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        padded_payload = parts[1] + "=" * ((4 - len(parts[1]) % 4) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded_payload).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return data
    except Exception:
        return None


def require_operator_auth(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> Dict[str, Any]:
    """
    Enforces Bearer JWT authentication when REQUIRE_AUTH=true.
    When REQUIRE_AUTH=false (hackathon preview default), returns anonymous preview operator
    unless a token is explicitly supplied (in which case it validates the token).
    """
    if credentials and credentials.credentials:
        claims = verify_access_token(credentials.credentials)
        if not claims:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired operator token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return claims

    if settings.REQUIRE_AUTH:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"sub": "preview-operator", "role": "commander"}


# ---------- Security Middleware ----------
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach OWASP-recommended security headers on all HTTP responses."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(self), camera=(), microphone=()"
        response.headers["X-XSS-Protection"] = "0"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        if request.url.scheme == "https" or settings.APP_ENV == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window per-IP rate limiter for API routes."""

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
