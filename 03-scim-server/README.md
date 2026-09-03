# Project 3 — SCIM 2.0 Provisioning Endpoint

Inbound SCIM 2.0 server for FinFlow Ltd custom apps. Bearer-authenticated REST API for user provisioning.

**Client:** FinFlow Ltd · **Stack:** Python 3.12, FastAPI, SQLite

---

## Scope

- `GET /health` — unauthenticated sanity check
- `GET /scim/v2/ServiceProviderConfig` — discovery
- `POST /scim/v2/Users` — create (server assigns `id` + `meta`)
- `GET /scim/v2/Users/{id}` — read by SCIM id
- `GET /scim/v2/Users?filter=...` — Entra-style lookup (`userName`, `externalId`)
- `PATCH /scim/v2/Users/{id}` — PatchOp (`replace` on `active`, `name`, `userName`, `roles`). Okta may omit `path` and send `value: { "active": false }`.

**Consumed by:** [Project 4 orchestrator](../04-lifecycle-orchestrator/) SCIM connector (`:8000` → `:8001`); **Okta** SCIM 2.0 Test App (Header Auth) → `https://scim.alanvpv.dev`.

**Next:** `emails` PATCH support. Entra enterprise app provisioning still optional.

---

## Quick start

```bash
cd 03-scim-server
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn scim.main:app --reload --port 8001
```

On fish: `source .venv/bin/activate.fish`.

- Health: [http://127.0.0.1:8001/health](http://127.0.0.1:8001/health)
- Swagger API docs: [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs)

Use port **8001** when running alongside the orchestrator on **8000**.

---

## Demo

```bash
export TOKEN="$(grep '^SCIM_BEARER_TOKEN=' .env | cut -d= -f2-)"
rm -f data/scim.db          # restart uvicorn after delete
./scripts/demo-scim.sh
```

On fish, set the token with `set -x TOKEN (grep '^SCIM_BEARER_TOKEN=' .env | cut -d= -f2-)`.

---

## Deploy — the store is disposable

On a Render **free** instance the filesystem is ephemeral and the service spins
down after 15 minutes idle, so `data/scim.db` is empty on every wake. I used this to simulate a daily sync/aggregation system, and its state is rebuilt from the source of record on demand.

The durable source of record is `hr/demo-events.csv` in Project 4, which lives
in git. To rebuild:

```bash
cd ../04-lifecycle-orchestrator
export ORCH_TOKEN="..." SCIM_TOKEN="..."
./scripts/prime-demo.sh
```

That wakes both services, replays the CSV through the orchestrator so JML detection and entitlement planning actually run, and prints the resulting user list. 

---

## Layout

```
03-scim-server/
├── scim/
│   ├── main.py
│   ├── models.py
│   ├── db.py
│   ├── patch.py
│   └── filter.py
├── scripts/demo-scim.sh
└── data/             # gitignored, and ephemeral on Render free
```

---

## SailPoint mapping


| This project     | SailPoint equivalent                  |
| ---------------- | ------------------------------------- |
| `/scim/v2/Users` | Target account API                    |
| Bearer token     | Application credential                |
| `externalId`     | Correlation ID (HR `employee_id`)     |
| `filter` lookup  | Connector search before create/update |


## Okta Workforce SCIM (create / deactivate)

Same public endpoint Auth0 already uses. Catalog app **SCIM 2.0 Test App (Header Auth)** labeled SCIM LAB SaaS — not the Flask OIDC app.

- **Joiner:** assign `okta@alanvpv.dev` → `POST /scim/v2/Users`. Okta sets `externalId` to the Okta user id (`00u…`), not `employeeNumber`.
- **Leaver:** unassign → `PATCH` with `value: { "active": false }` (no `path`) → GET `"active": false`.

![Okta — user assigned to SCIM LAB SaaS](../docs/assets/scim/okta-scim-assign.png)

![Okta — unassign (deprovision)](../docs/assets/scim/okta-scim-unassign.png)

![Okta System Log — push deactivation SUCCESS](../docs/assets/scim/okta-scim-deprovision-log.png)

![SCIM GET — `active: false`](../docs/assets/scim/scim-user-deactivated.png)

---

