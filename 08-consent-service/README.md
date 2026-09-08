# Project 8 — Consent & Preference Service

Purpose-based consent store with an enforcement read path. Bearer-authenticated REST API: record a decision, check a purpose, and refuse to act when consent is absent or withdrawn.

**Client:** FinFlow Rewards (loyalty program) · **Stack:** Python 3.12, FastAPI, SQLite

---

## Scope

- `GET /healthz` — unauthenticated sanity check
- `GET /purposes` — purpose catalog with lawful basis
- `POST /consent` — record a decision; grant **and** withdrawal are the same endpoint
- `GET /consent/{subject_id}` — current derived state; `?history=true` for the full trail
- `GET /consent/{subject_id}/{purpose}` — single check, what enforcement calls
- `POST /messages/marketing` — simulated send, gated on consent

**Not the same thing as OAuth consent.** This is per-purpose privacy consent: what the business may do with a member's data, recorded against the notice they saw.

---

## Data model

Two tables. `purposes` is a seeded catalog; `consent_records` is **append-only** — no `UPDATE`, no `DELETE`, only an insert helper exists.

Current state is *derived* (latest row per `subject_id` + `purpose`), never stored. One table then answers both questions:

| Question | Call |
| -------- | ---- |
| What may I do now? | `GET /consent/{subject_id}` |
| What was true on a given date? | `GET /consent/{subject_id}?history=true` |

Records carry `notice_version`, `source` and `actor`, so an agent-made change is distinguishable from a member's own in an audit. `purpose` is a foreign key to the catalog: a typo can never become a permanent orphan row in a table nothing can delete from.

`idx_consent_subject_purpose (subject_id, purpose, created_at DESC)` is what keeps deriving state cheap as the trail grows.

---

## Purpose catalog

| Purpose | Lawful basis | Optional |
| ------- | ------------ | -------- |
| `marketing_email` | consent | yes |
| `marketing_sms` | consent | yes |
| `profiling` | consent | yes |
| `partner_sharing` | consent | yes |
| `service_notifications` | contract | no |
| `fraud_prevention` | legitimate interest | no |

Consent is not the lawful basis for every purpose. `POST /consent` on a non-optional purpose returns `400` — you cannot consent to, or withdraw from, something that never rested on consent.

---

## Enforcement: the read path

`POST /messages/marketing` resolves consent **itself** and has no `consented` field in its request model. A caller cannot assert consent as a parameter.

```python
if not row or not row["granted"]:
    response.status_code = status.HTTP_403_FORBIDDEN
    return MarketingSendResponse(sent=False, reason=...)
```

Absence and withdrawal are treated identically: no record means `granted: false`, never a 404. Absence of a grant is not a grant.

Consent with no read path is just a checkbox — the read path is the control.

---

## Quick start

```bash
cd 08-consent-service
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # set CONSENT_BEARER_TOKEN
uvicorn consent.main:app --reload --port 8005
```

On fish: `source .venv/bin/activate.fish`.

- Health: [http://127.0.0.1:8005/healthz](http://127.0.0.1:8005/healthz)
- Swagger API docs: [http://127.0.0.1:8005/docs](http://127.0.0.1:8005/docs)

Port **8005** keeps clear of the orchestrator on **8000** and the SCIM server on **8001**.

---

## Demo

```bash
export TOKEN="$(grep '^CONSENT_BEARER_TOKEN=' .env | cut -d= -f2-)"
rm -rf data/                  # restart uvicorn after delete
./scripts/demo-consent.sh
```

On fish, set the token with `set -x TOKEN (grep '^CONSENT_BEARER_TOKEN=' .env | cut -d= -f2-)`.

The arc: grant → send **200** → withdraw → send **403**. No code changes between the two sends, only the consent record.

---

## Layout

```
08-consent-service/
├── consent/
│   ├── main.py       # routes
│   ├── models.py     # request / response shapes
│   ├── db.py         # schema, catalog seed, queries
│   └── auth.py       # bearer dependency
├── scripts/demo-consent.sh
└── data/             # gitignored
```

---

## Design notes

- **Notice versioning.** Each record stores the notice version the member saw. A material change to the notice means re-consent or re-notice at next login; a cosmetic one does not invalidate prior grants. Old records are never repointed at a new version.
- **Withdrawal parity.** Withdrawing is the same endpoint with `granted: false` — no separate flow, no extra friction. Withdrawal has to be as easy as granting.
- **Consent is not a token claim.** It is volatile and load-bearing for a decision, so it resolves at the resource server's read time instead of being frozen into a signed snapshot that stays stale until the token expires.
- **Retiring a purpose.** The foreign key blocks deleting a catalog entry that has consent history, which is correct — add a retired flag instead, or the audit trail points at nothing.

---

## Not in scope

Not a consent management platform. No cookie or tag consent, no geo-specific rule engine, no DSAR automation, no notice hosting, no preference-center UI, no IdP integration. Single tenant, SQLite, simulated sends.

The point of the project is the data model and the enforcement path, not feature coverage.
