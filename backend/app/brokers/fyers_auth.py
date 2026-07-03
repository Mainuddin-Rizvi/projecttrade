"""FYERS OAuth/session helpers — credential-parameterized for multi-account support.

Every broker account connects its own FYERS app (its own client_id/secret/redirect),
supplied by the caller (resolved from the DB by `fyers_sessions.py`), and gets its own
access-token file (`fyers_token__{account_id}.json`). There is no app-wide default
identity — `.env` holds no FYERS credentials.

When the account's encrypted credentials include the trading `pin`, an expired
access token is renewed automatically through the FYERS refresh-token flow
(refresh tokens stay valid ~15 days), so day-to-day re-authentication needs no
interactive login at all.
"""
import base64
import hashlib
import hmac
import json
import struct
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlparse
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
    if not redirect_uri:
        raise FyersAuthError("FYERS redirect_uri not configured for this account")
    query = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "state": state,
        }
    )
    return f"https://api-t1.fyers.in/api/v3/generate-authcode?{query}"


def _post_json(url: str, body: dict, bearer: str | None = None) -> dict:
    payload = json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "SMA-Trading-Co/1.0"}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    request = Request(url, data=payload, headers=headers, method="POST")
    try:
        with urlopen(request, timeout=20) as response_obj:
            return json.loads(response_obj.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8")
        except Exception:
            detail = ""
        raise FyersAuthError(f"Fyers token request failed: HTTP {exc.code}. Response: {detail}") from exc
    except Exception as exc:
        raise FyersAuthError(f"Fyers token request failed: {exc}") from exc


def exchange_auth_code(auth_code: str, client_id: str, secret: str, account_id: str | None = None) -> dict:
    _require(client_id, secret)
    app_id_hash = hashlib.sha256(f"{client_id}:{secret}".encode()).hexdigest()
    response = _post_json(
        "https://api-t1.fyers.in/api/v3/validate-authcode",
        {"grant_type": "authorization_code", "appIdHash": app_id_hash, "code": auth_code},
    )
    if not isinstance(response, dict) or "access_token" not in response:
        raise FyersAuthError(f"Fyers token exchange failed: {response}")

    _token_file(account_id).write_text(json.dumps(response, indent=2), encoding="utf-8")
    return response


def refresh_access_token(client_id: str, secret: str, pin: str, account_id: str | None = None) -> dict:
    """Renew the access token via the FYERS refresh-token flow (needs the trading PIN).

    Keeps the stored refresh_token (FYERS does not always rotate it) and rewrites
    the token file with the fresh access token.
    """
    _require(client_id, secret)
    if not pin:
        raise FyersAuthError("FYERS trading PIN not stored for this account; cannot auto-refresh")
    token_file = _token_file(account_id)
    if not token_file.exists():
        raise FyersAuthError("No stored FYERS token to refresh. Login to Fyers once.")
    try:
        stored = json.loads(token_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FyersAuthError("Fyers token file is not valid JSON") from exc
    refresh_token = stored.get("refresh_token")
    if not refresh_token:
        raise FyersAuthError("Stored FYERS token has no refresh_token. Login to Fyers once.")

    app_id_hash = hashlib.sha256(f"{client_id}:{secret}".encode()).hexdigest()
    response = _post_json(
        "https://api-t1.fyers.in/api/v3/validate-refresh-token",
        {
            "grant_type": "refresh_token",
            "appIdHash": app_id_hash,
            "refresh_token": refresh_token,
            "pin": str(pin),
        },
    )
    if not isinstance(response, dict) or not response.get("access_token"):
        raise FyersAuthError(f"Fyers token refresh failed: {response}")

    merged = {**stored, **response}
    merged.setdefault("refresh_token", refresh_token)
    token_file.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return merged


def _totp_now(secret: str) -> str:
    """RFC-6238 TOTP (30s window, 6 digits) — no external dependency."""
    normalized = secret.replace(" ", "").upper()
    key = base64.b32decode(normalized + "=" * (-len(normalized) % 8))
    counter = struct.pack(">Q", int(time.time() // 30))
    digest = hmac.new(key, counter, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 10**6
    return f"{code:06d}"


def _vagator_ok(response: dict, step: str) -> dict:
    if not isinstance(response, dict) or response.get("s") not in {"ok", "OK"}:
        raise FyersAuthError(f"Fyers auto-login failed at {step}: {response}")
    return response


def auto_login(
    client_id: str,
    secret: str,
    redirect_uri: str,
    login_id: str,
    pin: str,
    totp_secret: str,
    account_id: str | None = None,
) -> dict:
    """Fully automatic FYERS login: OTP request → TOTP verify → PIN verify →
    auth-code issue → token exchange. Needs login_id (FY id), trading PIN and the
    TOTP secret (the base32 code from FYERS external-2FA setup) on file.
    """
    _require(client_id, secret)
    if not (login_id and pin and totp_secret):
        raise FyersAuthError(
            "Auto-login needs login_id, pin and totp_secret stored in this account's credentials"
        )
    fy_id_b64 = base64.b64encode(login_id.strip().upper().encode()).decode()
    step1 = _vagator_ok(
        _post_json("https://api-t2.fyers.in/vagator/v2/send_login_otp_v2",
                   {"fy_id": fy_id_b64, "app_id": "2"}),
        "send_login_otp",
    )
    # If the TOTP window is about to roll over, wait for a fresh code.
    if int(time.time()) % 30 > 27:
        time.sleep(3)
    step2 = _vagator_ok(
        _post_json("https://api-t2.fyers.in/vagator/v2/verify_otp",
                   {"request_key": step1["request_key"], "otp": _totp_now(totp_secret)}),
        "verify_totp",
    )
    pin_b64 = base64.b64encode(str(pin).encode()).decode()
    step3 = _vagator_ok(
        _post_json("https://api-t2.fyers.in/vagator/v2/verify_pin_v2",
                   {"request_key": step2["request_key"], "identity_type": "pin", "identifier": pin_b64}),
        "verify_pin",
    )
    bearer = (step3.get("data") or {}).get("access_token")
    if not bearer:
        raise FyersAuthError(f"Fyers auto-login: PIN step returned no session token: {step3}")

    app_id, app_type = client_id.rsplit("-", 1) if "-" in client_id else (client_id, "100")
    step4 = _post_json(
        "https://api-t1.fyers.in/api/v3/token",
        {
            "fyers_id": login_id.strip().upper(),
            "app_id": app_id,
            "redirect_uri": redirect_uri,
            "appType": app_type,
            "code_challenge": "",
            "state": "sma_auto_login",
            "scope": "",
            "nonce": "",
            "response_type": "code",
            "create_cookie": True,
        },
        bearer=bearer,
    )
    url = step4.get("Url") or step4.get("url") or ""
    auth_code = parse_qs(urlparse(url).query).get("auth_code", [""])[0]
    if not auth_code:
        raise FyersAuthError(f"Fyers auto-login: no auth_code issued: {step4}")
    return exchange_auth_code(auth_code, client_id, secret, account_id=account_id)


def access_token_expired(access_token: str, leeway_seconds: int = 120) -> bool:
    """True when the JWT access token is past (or within `leeway_seconds` of) its exp."""
    try:
        payload_b64 = access_token.split(".")[1]
        payload_b64 += "=" * (-len(payload_b64) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload_b64))
        return float(claims["exp"]) <= time.time() + leeway_seconds
    except Exception:
        # Not a decodable JWT — assume live and let the API call surface errors.
        return False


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
