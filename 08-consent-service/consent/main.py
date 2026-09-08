import asyncio
import json
import os
from pathlib import Path
import uuid
from datetime import datetime, timezone
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from scim import db, patch
from scim.filter import parse_filter
from scim.models import SCIMUser, ScimMeta, ScimPatchPayload


load_dotenv()

DATABASE_PATH = os.getenv("DATABASE_PATH", db.DATABASE_PATH)
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8005").rstrip("/")


app = FastAPI(
    title="FinFlow Rewards",
    description="Consent/Loyalty app for FinFlow",
    version="0.1.0",
)


@app.on_event("startup")
def startup() -> None:
    db.init_db(DATABASE_PATH)


# Health check endpoint, not protected, no authentication required
@app.get("/healthz")
def health():
    db_path = Path(DATABASE_PATH)
    return {
        "status": "ok",
        "database_path": str(db_path.resolve()),
        "database_exists": db_path.exists(),
    }