"""FYERS OAuth/session helpers.

Ported from legacy `brokers/fyers_auth.py`. The only change is that the token
file and credentials now come from the central `settings` (env-driven) and the
configured `data_dir`, rather than a hardcoded path.
"""
import hashlib
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.core.config import settings


def _token_file() -> Path:
    data_dir = Path(settings.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "fyers_token.json"


class FyersAuthError(Exception):
    pass


def _require_credentials():
    if not settings.fyers_client_id or not settings.fyers_secret_key:
        raise FyersAuthError("FYERS_CLIENT_ID or FYERS_SECRET_KEY missing in environment")
    return settings


def get_login_url() -> str:
    _require_credentials()
    query = urlencode(
        {
            "client_id": settings.fyers_client_id,
            "redirect_uri": settings.fyers_redirect_uri,
            "response_type": "code",
            "state": "sma_trading",
        }
    )
    return f"https://api-t1.fyers.in/api/v3/generate-authcode?{query}"


def exchange_auth_code(auth_code: str) -> dict:
    _require_credentials()
    app_id_hash = hashlib.sha256(
        f"{settings.fyers_client_id}:{settings.fyers_secret_key}".encode()
    ).hexdigest()
    payload = json.dumps(
        {
            "grant_type": "authorization_code",
            "appIdHash": app_id_hash,
            "code": auth_code,
        }
    ).encode("utf-8")
    request = Request(
        "https://api-t1.fyers.in/api/v3/validate-authcode",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "SMA-Trading-Co/1.0",
        },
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

    _token_file().write_text(json.dumps(response, indent=2), encoding="utf-8")
    return response


def token_status() -> dict:
    token_file = _token_file()
    if not token_file.exists():
        return {"available": False}
    try:
        data = json.loads(token_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"available": False, "error": "Token file is not valid JSON"}
    return {
        "available": bool(data.get("access_token")),
        "keys": sorted([key for key in data.keys() if key != "access_token"]),
    }


def load_access_token() -> str:
    _require_credentials()
    token_file = _token_file()
    if not token_file.exists():
        raise FyersAuthError("Fyers access token is not available. Login to Fyers again.")
    try:
        data = json.loads(token_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FyersAuthError("Fyers token file is not valid JSON") from exc
    access_token = data.get("access_token")
    if not access_token:
        raise FyersAuthError("Fyers access token is missing. Login to Fyers again.")
    return f"{settings.fyers_client_id}:{access_token}"
