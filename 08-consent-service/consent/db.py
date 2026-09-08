import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

DATABASE_PATH = "./data/consent.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS purposes (
  key             TEXT PRIMARY KEY,
  display_name     TEXT NOT NULL, 
  description        TEXT NOT NULL,
  lawful_basis TEXT NOT NULL,      -- consent | contract | legitimate_interest
  optional         INTEGER NOT NULL      -- 1 = member may decline; 0 = service message, not consent-gated

);

CREATE TABLE IF NOT EXISTS consent_records (
  id             TEXT PRIMARY KEY,   -- uuid4
  subject_id     TEXT NOT NULL,      -- OIDC sub or member number
  purpose TEXT NOT NULL REFERENCES purposes(key), -- prevents consents to be registered with invalid purpose values
  granted        INTEGER NOT NULL,   -- 1 grant / 0 withdrawal
  notice_version TEXT NOT NULL,      -- e.g. "2026-09-01"
  source         TEXT NOT NULL,      -- registration | preference_center | support_agent | import
  actor          TEXT NOT NULL,      -- "self" or agent id
  created_at     TEXT NOT NULL       -- ISO 8601 UTC
);

CREATE INDEX IF NOT EXISTS idx_consent_subject_purpose
  ON consent_records (subject_id, purpose, created_at DESC);
"""

#Query for inserting a consent record
insert_consent_query = """
    INSERT INTO consent_records
      (id, subject_id, purpose, granted, notice_version, source, actor, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()

#Connection to the database, either via a specified path or the default path
def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    path = Path(db_path or DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    conn.commit()
    return conn

def init_db(db_path: str | None = None) -> None:
    with get_connection(db_path) as conn:
        seed_purposes(conn)


SEED_PURPOSES = [
    ("marketing_email", "Marketing emails", "Offers, promotions and rewards news", "consent", 1),
    ("marketing_sms", "Marketing SMS", "Offers and rewards by text message", "consent", 1),
    ("profiling", "Personalisation", "Building a profile to tailor offers", "consent", 1),
    ("partner_sharing", "Partner sharing", "Sharing data with retail partners", "consent", 1),
    ("service_notifications", "Service notifications", "Account and order messages", "contract", 0),
    ("fraud_prevention", "Fraud prevention", "Detecting and preventing fraud", "legitimate_interest", 0),
]

def seed_purposes(conn) -> None:
    conn.executemany(
        "INSERT OR IGNORE INTO purposes "
        "(key, display_name, description, lawful_basis, optional) VALUES (?, ?, ?, ?, ?)",
        SEED_PURPOSES,
    )
    conn.commit()

#List purposes catalog with lawful basis
def list_purposes(conn) -> list[dict]:
    cursor = conn.execute("SELECT * FROM purposes ORDER BY display_name")
    return [dict(row) for row in cursor.fetchall()]

#Get purpose by key
def get_purpose(conn, key: str) -> dict | None:
    cursor = conn.execute(
        "SELECT * FROM purposes WHERE key = ?",
        (key,),
    )
    row = cursor.fetchone()
    return dict(row) if row else None

#List consent history for a subject ID
def list_consent_history(conn, subject_id:str) -> list[dict]:
    cursor = conn.execute(
        "SELECT * FROM consent_records WHERE subject_id = ? ORDER BY created_at DESC",
        (subject_id,),
    )
    return [dict(row) for row in cursor.fetchall()]

#Get most recent consents
def get_current_consent(conn, subject_id: str) -> list[dict]:
    latest = {}
    for row in list_consent_history(conn, subject_id):
        if row["purpose"] not in latest:
            latest[row["purpose"]] = row
    return list(latest.values())

#Get most recent consents for specific subject ID and purpose
def get_current_consent_by_purpose(conn, subject_id: str, purpose: str) -> dict | None:
    cursor = conn.execute(
        """
        SELECT * FROM consent_records
        WHERE subject_id = ? AND purpose = ?
        ORDER BY created_at DESC
        LIMIT 1
        """,
        (subject_id, purpose),
    )
    row = cursor.fetchone()
    return dict(row) if row else None

def insert_consent_record(conn, row: dict) -> dict:
    record_id = str(uuid.uuid4())
    created_at = utc_now()
    granted = 1 if row["granted"] else 0
    conn.execute(insert_consent_query, (
        record_id,
        row["subject_id"],
        row["purpose"],
        granted,
        row["notice_version"],
        row["source"],
        row["actor"],
        created_at,
    ))
    conn.commit()
    return {
        "id": record_id,
        "subject_id": row["subject_id"],
        "purpose": row["purpose"],
        "granted": granted,
        "notice_version": row["notice_version"],
        "source": row["source"],
        "actor": row["actor"],
        "created_at": created_at,
    }