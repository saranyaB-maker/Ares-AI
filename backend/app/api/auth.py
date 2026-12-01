from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from app.config.settings import settings
from app.services.security import (
    create_access_token,
    hash_password,
    require_operator_auth,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class TokenRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


@router.post("/token")
def issue_token(payload: TokenRequest):
    expected_user = settings.OPERATOR_USERNAME
    if payload.username != expected_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    stored_hash = settings.OPERATOR_PASSWORD_HASH
    if not stored_hash:
        # Only allow non-production preview login if OPERATOR_PASSWORD_HASH is unset and APP_ENV != production
        if settings.APP_ENV == "production":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Operator login disabled until OPERATOR_PASSWORD_HASH is configured")
        stored_hash = hash_password(payload.password)

    if not verify_password(payload.password, stored_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_access_token(subject=payload.username, role="commander")
    return {"access_token": token, "token_type": "bearer", "expires_in": 3600}


@router.get("/me")
def get_current_operator(claims: dict = Depends(require_operator_auth)):
    return {"operator": claims.get("sub"), "role": claims.get("role")}
