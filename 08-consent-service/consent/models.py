#Incoming JSON validation and outgoing response shapes

from typing import Literal
from pydantic import BaseModel

LawfulBasis = Literal["consent", "contract", "legitimate_interest"]
Source = Literal["registration", "preference_center", "support_agent", "import"]


#Purpose catalog entry, seeded in db.py
class Purpose(BaseModel):
    key: str
    display_name: str
    description: str
    lawful_basis: LawfulBasis
    optional: bool


#POST /consent body. Grant and withdrawal are the same shape, granted flips true/false
class ConsentDecision(BaseModel):
    subject_id: str
    purpose: str
    granted: bool
    notice_version: str
    source: Source
    actor: str                       # "self" or an agent id


#A stored consent_records row: POST 201, history, and current state
class ConsentRecord(BaseModel):
    id: str
    subject_id: str
    purpose: str
    granted: bool                    # SQLite stores 0/1, pydantic defines true or false
    notice_version: str
    source: Source
    actor: str
    created_at: str


#Derived answer for GET /consent/{subject_id}/{purpose}.
#Not a stored row: absence of a record is granted=False, not a 404
class ConsentCheck(BaseModel):
    subject_id: str
    purpose: str
    granted: bool
    notice_version: str | None = None
    as_of: str | None = None         # when this answer became true
    record_id: str | None = None


#POST /messages/marketing. No "consented" field, deliberately:
#the send path looks consent up itself instead of trusting the caller
class MarketingSendRequest(BaseModel):
    subject_id: str
    purpose: str = "marketing_email"
    body: str


class MarketingSendResponse(BaseModel):
    sent: bool
    consent_record_id: str | None = None
    reason: str | None = None
