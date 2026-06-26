"""FYERS OAuth/session helpers — credential-parameterized for multi-account support.

Each broker account connects its own FYERS app (its own client_id/secret/redirect) and
gets its own access-token file (`fyers_token__{account_id}.json`). Passing no account_id
uses the global credentials from settings + `fyers_token.json` (single-account default,
preserves the original behaviour).
"""
import hashlib
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.core.config import settings


def _token_file(account_id: str | None = None) -> Path:
    data_dir = Path(settings.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    name = f"fyers_token__{account_id}.json" if account_id else "fyers_token.json"
    return data_dir / name


class FyersAuthError(Exception):
    pass


def _require(client_id: str, secret: str):
    if not client_id or not secret:
        raise FyersAuthError("FYERS client_id / secret not configured for this account")


def get_login_url(client_id: str, secret: str, redirect_uri: str, state: str = "sma_trading") -> str:
    _require(client_id, secret)
    query = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri or settings.fyers_redirect_uri,
            "response_type": "code",
            "state": state,
        }
    )
    return f"https://api-t1.fyers.in/api/v3/generate-authcode?{query}"


def exchange_auth_code(auth_code: str, client_id: str, secret: str, account_id: str | None = None) -> dict:
    _require(client_id, secret)
    app_id_hash = hashlib.sha256(f"{client_id}:{secret}".encode()).hexdigest()
    payload = json.dumps(
        {"grant_type": "authorization_code", "appIdHash": app_id_hash, "code": auth_code}
    ).encode("utf-8")
    request = Request(
        "https://api-t1.fyers.in/api/v3/validate-authcode",
        data=payload,
        headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "SMA-Trading-Co/1.0"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response_obj:
            response = json.loads(response_obj.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            body = exc.read().decode("utf-8")
        except Exception:
            body = ""
        raise FyersAuthError(f"Fyers token request failed: HTTP {exc.code}. Response: {body}") from exc
    except Exception as exc:
        raise FyersAuthError(f"Fyers token request failed: {exc}") from exc

    if not isinstance(response, dict) or "access_token" not in response:
        raise FyersAuthError(f"Fyers token exchange failed: {response}")

    _token_file(account_id).write_text(json.dumps(response, indent=2), encoding="utf-8")
    return response


def token_status(account_id: str | None = None) -> dict:
    token_file = _token_file(account_id)
    if not token_file.exists():
        return {"available": False}
    try:
        data = json.loads(token_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"available": False, "error": "Token file is not valid JSON"}
    return {
        "available": bool(data.get("access_token")),
        "keys": sorted(k for k in data.keys() if k != "access_token"),
    }


def load_access_token(client_id: str, account_id: str | None = None) -> str:
    """Return the `client_id:access_token` authorization string for FYERS REST/WS."""
    if not client_id:
        raise FyersAuthError("FYERS client_id not configured for this account")
    token_file = _token_file(account_id)
    if not token_file.exists():
        raise FyersAuthError("Fyers access token is not available. Login to Fyers again.")
    try:
        data = json.loads(token_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FyersAuthError("Fyers token file is not valid JSON") from exc
    access_token = data.get("access_token")
    if not access_token:
        raise FyersAuthError("Fyers access token is missing. Login to Fyers again.")
    return f"{client_id}:{access_token}"


# ---- Global (single-account) convenience wrappers, backed by settings ----
def global_login_url() -> str:
    return get_login_url(settings.fyers_client_id, settings.fyers_secret_key, settings.fyers_redirect_uri)


def global_exchange(auth_code: str) -> dict:
    return exchange_auth_code(auth_code, settings.fyers_client_id, settings.fyers_secret_key)


def global_authorization() -> str:
    return load_access_token(settings.fyers_client_id)
