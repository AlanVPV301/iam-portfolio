import os
from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Response, status

from consent import db
from consent.auth import verify_token
from consent.models import (
    ConsentCheck,
    ConsentDecision,
    ConsentRecord,
    MarketingSendRequest,
    MarketingSendResponse,
    Purpose,
)

load_dotenv()

DATABASE_PATH = os.getenv("DATABASE_PATH", db.DATABASE_PATH)
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8005").rstrip("/")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Creates the schema and seeds the purpose catalog. The catalog has to
    # exist before any consent insert, since purpose is a foreign key.
    db.init_db(DATABASE_PATH)
    yield


app = FastAPI(
    title="FinFlow Rewards",
    description="Consent/Loyalty app for FinFlow",
    version="0.1.0",
    lifespan=lifespan,
)


# Health check endpoint, not protected, no authentication required
@app.get("/healthz")
def health():
    return {
        "status": "ok",
        "database_exists": Path(DATABASE_PATH).exists(),
    }


# The purpose catalog, including the purposes that do not rest on consent
@app.get("/purposes", response_model=list[Purpose])
def get_purposes(token: str = Depends(verify_token)):
    with db.get_connection(DATABASE_PATH) as conn:
        return db.list_purposes(conn)


# Grant and withdrawal are the same endpoint, granted flips.
# Withdrawing has to be as easy as granting.
@app.post("/consent", status_code=201, response_model=ConsentRecord)
def record_consent(decision: ConsentDecision, token: str = Depends(verify_token)):
    with db.get_connection(DATABASE_PATH) as conn:
        purpose = db.get_purpose(conn, decision.purpose)
        if not purpose:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown purpose: {decision.purpose}",
            )
        if not purpose["optional"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Purpose {decision.purpose} rests on "
                    f"{purpose['lawful_basis']}, not consent"
                ),
            )

        row = db.insert_consent_record(conn, decision.model_dump())

    return ConsentRecord(**row)


# Current state by default, full append-only trail with ?history=true
@app.get("/consent/{subject_id}", response_model=list[ConsentRecord])
def get_consent(
    subject_id: str,
    history: bool = False,
    token: str = Depends(verify_token),
):
    with db.get_connection(DATABASE_PATH) as conn:
        if history:
            return db.list_consent_history(conn, subject_id)
        return db.get_current_consent(conn, subject_id)


# Single check. No record at all means granted false, never a 404:
# absence of a grant is not a grant.
@app.get("/consent/{subject_id}/{purpose}", response_model=ConsentCheck)
def check_consent(subject_id: str, purpose: str, token: str = Depends(verify_token)):
    with db.get_connection(DATABASE_PATH) as conn:
        row = db.get_current_consent_by_purpose(conn, subject_id, purpose)

    if not row:
        return ConsentCheck(subject_id=subject_id, purpose=purpose, granted=False)

    return ConsentCheck(
        subject_id=row["subject_id"],
        purpose=row["purpose"],
        granted=bool(row["granted"]),
        notice_version=row["notice_version"],
        as_of=row["created_at"],
        record_id=row["id"],
    )


# The enforcement read path. The caller cannot pass consent in, this looks
# it up itself, so consent is a control rather than a checkbox.
@app.post("/messages/marketing", response_model=MarketingSendResponse)
def send_marketing(
    request: MarketingSendRequest,
    response: Response,
    token: str = Depends(verify_token),
):
    with db.get_connection(DATABASE_PATH) as conn:
        row = db.get_current_consent_by_purpose(
            conn, request.subject_id, request.purpose
        )

    # No record and a withdrawal are treated identically
    if not row or not row["granted"]:
        response.status_code = status.HTTP_403_FORBIDDEN
        return MarketingSendResponse(
            sent=False,
            reason=f"no active consent for purpose {request.purpose}",
        )

    print(f"[marketing] sent to {request.subject_id}: {request.body}")
    return MarketingSendResponse(sent=True, consent_record_id=row["id"])
