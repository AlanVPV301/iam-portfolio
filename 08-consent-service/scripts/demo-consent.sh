#!/usr/bin/env bash
# FinFlow Rewards consent demo: grant → send → withdraw → refused → audit trail
#
# Prerequisites:
#   uvicorn consent.main:app --reload --port 8005
#   export TOKEN="$(grep '^CONSENT_BEARER_TOKEN=' .env | cut -d= -f2-)"
#
# Usage (fresh DB optional: rm -rf data/):
#   ./scripts/demo-consent.sh

set -euo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8005}"
AUTH=(-H "Authorization: Bearer ${TOKEN:?Set TOKEN from .env CONSENT_BEARER_TOKEN}")
SUBJECT="mem_42"
NOTICE="2026-09-01"

decide() {
  local label="$1"
  local purpose="$2"
  local granted="$3"
  echo "=== ${label} ==="
  curl -sS -w "\nHTTP %{http_code}\n" -X POST "${BASE_URL}/consent" \
    "${AUTH[@]}" \
    -H "Content-Type: application/json" \
    -d "{
      \"subject_id\": \"${SUBJECT}\",
      \"purpose\": \"${purpose}\",
      \"granted\": ${granted},
      \"notice_version\": \"${NOTICE}\",
      \"source\": \"preference_center\",
      \"actor\": \"self\"
    }"
  echo
}

send_marketing() {
  local label="$1"
  echo "=== ${label} ==="
  curl -sS -w "\nHTTP %{http_code}\n" -X POST "${BASE_URL}/messages/marketing" \
    "${AUTH[@]}" \
    -H "Content-Type: application/json" \
    -d "{ \"subject_id\": \"${SUBJECT}\", \"body\": \"20% off this weekend\" }"
  echo
}

echo "=== Purpose catalog (lawful basis per purpose) ==="
curl -sS "${BASE_URL}/purposes" "${AUTH[@]}" | python3 -m json.tool
echo

decide "POST /consent — grant marketing_email" "marketing_email" true

echo "=== GET /consent/${SUBJECT} — current state ==="
curl -sS "${BASE_URL}/consent/${SUBJECT}" "${AUTH[@]}" | python3 -m json.tool
echo

send_marketing "POST /messages/marketing — consent granted (expect 200 sent)"

decide "POST /consent — withdraw, same endpoint (WITHDRAWAL)" "marketing_email" false

# No code changed between the two sends. Only the consent record did.
send_marketing "POST /messages/marketing — consent withdrawn (expect 403 refused)"

echo "=== GET /consent/${SUBJECT}?history=true — append-only trail ==="
curl -sS "${BASE_URL}/consent/${SUBJECT}?history=true" "${AUTH[@]}" | python3 -m json.tool
echo

decide "POST /consent — fraud_prevention (expect 400, not consent-based)" "fraud_prevention" false

# The trail lives in the service's own SQLite file, so this step only works
# when the service is running locally.
if [[ "${BASE_URL}" == *localhost* || "${BASE_URL}" == *127.0.0.1* ]]; then
  echo "=== SQLite check — nothing was overwritten ==="
  sqlite3 data/consent.db \
    "SELECT purpose, granted, notice_version, created_at FROM consent_records ORDER BY created_at;"
else
  echo "=== SQLite check — skipped, ${BASE_URL} is remote ==="
  echo "(the ?history=true output above is the same trail, read over HTTP)"
fi
