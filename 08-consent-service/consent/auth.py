#Bearer token dependency, applied to every route except /healthz

import os
import secrets
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

load_dotenv()

security_scheme = HTTPBearer()

API_BEARER_TOKEN = os.getenv("CONSENT_BEARER_TOKEN", "")
if not API_BEARER_TOKEN:
    raise RuntimeError("CONSENT_BEARER_TOKEN is missing from .env")


def verify_token(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
) -> str:
    # compare_digest instead of != so the check is constant time
    if not secrets.compare_digest(credentials.credentials, API_BEARER_TOKEN):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials
