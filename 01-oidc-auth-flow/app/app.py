import base64
import hashlib
import json
import os
import secrets
import time
from functools import wraps
from pathlib import Path
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, session

load_dotenv(os.environ.get("DOTENV_FILE", ".env"))

app = Flask(__name__)

#Initially these env variables were hardcoded in Entra specific format, but as I decided to add Okta as a second IDP, they were changed to be dynamic and work with both
app.secret_key = os.environ["FLASK_SECRET_KEY"]
OIDC_ISSUER = os.environ["OIDC_ISSUER"].rstrip("/")
CLIENT_ID = os.environ["OIDC_CLIENT_ID"]
CLIENT_SECRET = os.environ["OIDC_CLIENT_SECRET"]
REDIRECT_URI = os.environ["REDIRECT_URI"]


def _default_post_logout_redirect_uri(redirect_uri: str) -> str:
    base = redirect_uri.removesuffix("/callback").rstrip("/")
    return f"{base}/"


POST_LOGOUT_REDIRECT_URI = os.environ.get(
    "POST_LOGOUT_REDIRECT_URI",
    _default_post_logout_redirect_uri(REDIRECT_URI),
)


def _oidc_discovery(issuer: str) -> dict:
    url = f"{issuer}/.well-known/openid-configuration"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise RuntimeError(
            f"OIDC discovery failed for issuer {issuer!r} ({url}): {exc}"
        ) from exc


_oidc = _oidc_discovery(OIDC_ISSUER)
AUTHORIZATION_ENDPOINT = _oidc["authorization_endpoint"]
TOKEN_ENDPOINT = _oidc["token_endpoint"]
END_SESSION_ENDPOINT = _oidc.get("end_session_endpoint")


def generate_pkce_pair():
    code_verifier = secrets.token_urlsafe(96)

    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = (
        base64.urlsafe_b64encode(digest)
        .rstrip(b"=")
        .decode("ascii")
    )

    return code_verifier, code_challenge


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/login")
def login():
    code_verifier, code_challenge = generate_pkce_pair()
    state = secrets.token_urlsafe(32)

    session["pkce_verifier"] = code_verifier
    session["oauth_state"] = state

    params = {
        "client_id":             CLIENT_ID,
        "response_type":         "code",
        "redirect_uri":          REDIRECT_URI,
        "scope":                 "openid profile email offline_access",
        "state":                 state,
        "code_challenge":        code_challenge,
        "code_challenge_method": "S256",
        "response_mode":         "query",
    }

    return redirect(f"{AUTHORIZATION_ENDPOINT}?{urlencode(params)}")


@app.route("/callback")
def callback():
    # ── Step 1: CSRF check ────────────────────────────────────────────────────
    if request.args.get("state") != session.get("oauth_state"):
        return "State mismatch — possible CSRF attack.", 400

    # ── Step 2: Check for errors from the IdP ─────────────────────────────────
    if "error" in request.args:
        return f"Auth error: {request.args['error']} — {request.args.get('error_description')}", 400

    code = request.args["code"]
    code_verifier = session["pkce_verifier"]

    # ── Step 3: Exchange code for tokens ─────────────────────────────────────
    response = requests.post(TOKEN_ENDPOINT, data={
        "grant_type":    "authorization_code",
        "code":          code,
        "redirect_uri":  REDIRECT_URI,
        "client_id":     CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code_verifier": code_verifier,
    }, timeout=10)

    tokens = response.json()

    if "error" in tokens:
        return f"Token error: {tokens['error']} — {tokens.get('error_description')}", 400

    # ── Step 4: Decode the id_token payload ───────────────────────────────────
    # A JWT is three base64url segments: header.payload.signature
    # We decode the payload to read claims.
    # NOTE: we are NOT validating the signature here — that comes in Stage 3.
    id_token = tokens["id_token"]
    payload_segment = id_token.split(".")[1]

    # base64url may be missing padding — add it back before decoding
    padding = 4 - len(payload_segment) % 4
    payload_segment += "=" * (padding % 4)
    claims = json.loads(base64.b64decode(payload_segment))

    # sub is the OIDC subject (logged-in signal). oid is Entra-only.
    session["id_token"] = id_token
    session["refresh_token"] = tokens.get("refresh_token")
    session["expires_at"] = time.time() + tokens["expires_in"]
    session["sub"] = claims["sub"]
    if claims.get("oid"):
        session["oid"] = claims["oid"]
    session["name"] = claims.get("name")
    session["email"] = claims.get("email") or claims.get("preferred_username")

    return render_template("claims.html", claims=claims)


def refresh_access_token():
    response = requests.post(TOKEN_ENDPOINT, data={
        "grant_type":    "refresh_token",
        "refresh_token": session["refresh_token"],
        "client_id":     CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "scope":         "openid profile email offline_access",
    }, timeout=10)

    tokens = response.json()

    if "error" in tokens:
        return False

    session["expires_at"] = time.time() + tokens["expires_in"]
    if tokens.get("refresh_token"):
        session["refresh_token"] = tokens["refresh_token"]
    if tokens.get("id_token"):
        session["id_token"] = tokens["id_token"]

    return True


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "sub" not in session:
            return redirect("/login")

        if time.time() > session.get("expires_at", 0):
            if not session.get("refresh_token") or not refresh_access_token():
                session.clear()
                return redirect("/login")

        return f(*args, **kwargs)
    return decorated


@app.route("/profile")
@login_required
def profile():
    return render_template(
        "profile.html",
        name=session.get("name"),
        email=session.get("email"),
        sub=session["sub"],
        oid=session.get("oid"),
        expires_at=time.strftime(
            "%Y-%m-%d %H:%M:%S UTC",
            time.gmtime(session["expires_at"]),
        ),
    )


@app.route("/logout")
def logout():
    id_token = session.get("id_token")
    session.clear()
    if not END_SESSION_ENDPOINT:
        return redirect("/")
    params = {"post_logout_redirect_uri": POST_LOGOUT_REDIRECT_URI}
    if id_token:
        params["id_token_hint"] = id_token
    return redirect(f"{END_SESSION_ENDPOINT}?{urlencode(params)}")


if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG") == "1",
    )
