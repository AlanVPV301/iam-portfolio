# Project 1 — OIDC / OAuth 2.0 Authorization Code + PKCE Flow

A minimal Flask app implementing the full OIDC authorization code flow with PKCE from scratch. No SDKs involved, every step is explicit in the code.

Same relying party for **Entra ID** or **Okta**: endpoints come from OIDC discovery (`OIDC_ISSUER/.well-known/openid-configuration`). Switch IdP with `DOTENV_FILE`.

**Stack:** Python 3.12, Flask, OpenID Provider (Entra ID and/or Okta)

---

## What it does

1. User clicks "Sign in"
2. App generates a PKCE `code_verifier` + `code_challenge` and redirects to the IdP authorize endpoint (from discovery)
3. User authenticates at the IdP
4. IdP redirects back with an authorization code
5. App exchanges the code (+ verifier) for tokens server-to-server
6. `id_token` claims are decoded and displayed
7. Session is established (`sub` is the logged-in signal) — `/profile` is a protected route
8. Token refresh runs silently when the access token expires
9. Logout clears the local session and, when the IdP advertises it, the OP session (`end_session_endpoint`)

---

## Flow diagram

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Flask App
    participant E as IdP
    B->>F: GET /login
    F->>F: Generate code_verifier, code_challenge = SHA256(verifier)
    F->>F: Store verifier in signed session cookie
    F-->>B: 302 → OP /authorize?code_challenge=...
    B->>E: GET /authorize (user logs in)
    E-->>B: 302 → /callback?code=...&state=...
    B->>F: GET /callback?code=...&state=...
    F->>F: Verify state matches session (CSRF check)
    F->>E: POST /token — code + code_verifier + client_secret
    E->>E: SHA256(verifier) == stored challenge?
    E-->>F: access_token, id_token, refresh_token
    F->>F: Decode id_token payload, store session
    F-->>B: Render claims / redirect to /profile
```



---

## Design decisions

### Why PKCE? What attack does it prevent?

PKCE (RFC 7636) prevents the authorization code interception attack. Without it, the authorization code is the only secret in the flow — if a malicious app on the same device intercepts it (via a rogue browser extension, custom URI scheme hijacking on mobile, or a compromised redirect), it can exchange the code for tokens independently.

PKCE binds the code to a one-time `code_verifier` that only the legitimate client knows. The verifier never travels over the network until the token exchange — the IdP stores only its SHA-256 hash (the `code_challenge`). Intercepting the code is useless without also knowing the verifier.

**Why S256 and not plain?** The `plain` method sends the verifier as the challenge directly, so intercepting the `/authorize` request reveals it. `S256` sends only the hash — the verifier stays secret until the token POST.

### What's the difference between id_token and access_token?


|          | `id_token`                                                            | `access_token`                               |
| -------- | --------------------------------------------------------------------- | -------------------------------------------- |
| Purpose  | Authentication -> who is this user?                                   | Authorization -> what can this bearer do?    |
| Audience | Your application (`aud` = your client ID)                             | A resource server (an API)                   |
| Consumer | Your app validates and reads claims from it                           | Your app treats it as opaque and forwards it |
| Contains | User identity claims: `sub`, `name`, `email` (Entra also sends `oid`) | Scopes, roles, permissions                   |


**Which one do you validate?** The `id_token`. You verify its signature against the IdP's public keys (JWKS endpoint), check `iss` matches `OIDC_ISSUER`, check `aud` matches your client ID, and check `exp` hasn't passed. The `access_token` is validated by the API that receives it, not by your app.

`**sub` vs `oid`:** `sub` is the OIDC subject — the session key for any OP. `oid` is Entra’s directory object ID; Okta does not send it. Okta can also put mapped app-profile attributes in the ID token (see below).

Note: this app decodes the `id_token` payload without signature verification — acceptable for a local demo, not for production. See production notes below.

### Why store the code_verifier in the session and not elsewhere?

The verifier must survive the browser round-trip to the IdP and back, but must never travel over the network (that defeats PKCE). A server-signed Flask session cookie is the right transport: it stays in the browser, is tamper-evident (signed with `SECRET_KEY`), and is never visible in the URL.

**What if you stored it client-side (e.g. localStorage)?** A malicious script with XSS access to the page could read it. Combined with an intercepted authorization code, an attacker would have everything needed to complete the token exchange. Server-side storage (or a signed cookie) keeps the verifier out of reach of client-side scripts.

---

## What I'd do differently in production


| Issue                      | Demo approach                                        | Production approach                                                  |
| -------------------------- | ---------------------------------------------------- | -------------------------------------------------------------------- |
| Session storage            | Signed cookie — JWTs bloat it past 4KB browser limit | Flask-Session + Redis — cookie holds only a session ID               |
| Token signature validation | Not implemented                                      | Fetch OP JWKS, verify RS256 signature on every `id_token`            |
| `response_mode`            | `query` — code appears in URL and server logs        | `form_post` — code sent in POST body, never in logs                  |
| Client secret              | Loaded from `.env`                                   | Loaded from a secrets manager (Azure Key Vault, AWS Secrets Manager) |
| HTTPS                      | HTTP localhost                                       | TLS everywhere — cookies must be `Secure` flag in prod               |
| Error handling             | Bare string responses                                | Proper error pages, structured logging                               |


---

## How to run

Same app, two env files. Default `.env` is Entra. Okta is `.env.okta` (gitignored).

```bash
cd 01-oidc-auth-flow
python3 -m venv .venv
source .venv/bin/activate
# on fish: source .venv/bin/activate.fish
pip install -r requirements.txt
cp .env.example .env
# Edit .env: OIDC_ISSUER, OIDC_CLIENT_ID, OIDC_CLIENT_SECRET, REDIRECT_URI
python3 app/app.py
```

Entra:

```bash
python3 app/app.py
```

Okta:

```bash
DOTENV_FILE=.env.okta python3 app/app.py
```

Run from `01-oidc-auth-flow/` so `DOTENV_FILE` resolves next to `app.py`’s project root. Open [http://localhost:5000](http://localhost:5000) and click **Sign in**.

**Entra issuer:** `https://login.microsoftonline.com/{tenant-id}/v2.0`  
**Okta issuer:** Authorization Server → Issuer URI (usually `https://{org}.okta.com/oauth2/default`)

IdP app requirements (both):

- Redirect URI: `http://localhost:5000/callback`
- Post-logout redirect URI: `http://localhost:5000/`
- Client secret (web app)

Live host (`oidc.alanvpv.dev or okta-oidc.alanvpv.dev`) must use `OIDC_*` plus `OIDC_ISSUER`.

![Okta — Flask OIDC General (Web + PKCE + client secret)](../docs/assets/oidc/okta-flask-oidc-general.png)

![Okta — Flask OIDC assignment](../docs/assets/oidc/okta-flask-oidc-assignments.png)

## Okta profile mapping and ID token claims

Okta user (`department`, `employeeNumber`, custom `cost_center`) → Flask **app user** (`department`, `employee_id`, `cost_center`) → default Authorization Server claims from `appuser.`*  Flask decodes the `id_token` and displays all fields sent in the claim.

![Okta → Flask app user mappings](../docs/assets/oidc/okta-flask-profile-mappings.png)

![AS claims from `appuser.*`](../docs/assets/oidc/okta-as-claims-appuser.png)

![Flask claims — department, employee_ID, CC](../docs/assets/oidc/okta-flask-claims-mapped.png)

## Okta Terraform

Install the Terraform CLI and copy
[`terraform/okta.auto.tfvars.example`](terraform/okta.auto.tfvars.example) to
`terraform/okta.auto.tfvars`. Fill in the Okta org, the Terraform API Services
app's client ID, and the path to its private key PEM (absolute or relative to
`01-oidc-auth-flow/terraform/`). Terraform loads `okta.auto.tfvars`
automatically. Flask still reads its separate OIDC settings from `.env.okta`.

From `01-oidc-auth-flow/terraform/`:

```bash
terraform init
terraform plan
```

Keep `okta.auto.tfvars`, `.env.okta`, the PEM, and Terraform state out of Git.