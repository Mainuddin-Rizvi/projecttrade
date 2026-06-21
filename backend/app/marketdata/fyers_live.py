"""FYERS live WebSocket feed (credential-gated).

Routes live ticks to the paper engine (`live_paper_engine.on_quote`). A real
connection requires (a) a valid FYERS access token and (b) the optional
`fyers-apiv3` SDK. Both are absent in a clean/offline install, so this manager
degrades gracefully and reports its status instead of crashing — paper trading via
the candle/simulator path remains fully functional without it.

When you later add credentials + the SDK, fill in `_open_socket` to subscribe to the
registered strategy symbols and call `live_paper_engine.on_quote(...)` per tick.
"""
from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock

from app.brokers.fyers_auth import token_status
from app.core.logging import get_logger

logger = get_logger(__name__)


class FyersLiveFeed:
    def __init__(self) -> None:
        self.lock = RLock()
        self.connected = False
        self.connecting = False
        self.subscribed: set[str] = set()
        self.error = ""
        self.last_error = ""
        self.started_at: datetime | None = None

    def _sdk_available(self) -> bool:
        try:
            import fyers_apiv3  # noqa: F401
            return True
        except Exception:
            return False

    def start(self) -> None:
        """Called on app startup. No-op unless a token + SDK are present."""
        if not token_status().get("available"):
            self.error = "Fyers login required (no access token)."
            return
        if not self._sdk_available():
            self.error = "fyers-apiv3 SDK not installed; live tick feed disabled (paper candle/simulator path still works)."
            return
        self.connect()

    def connect(self) -> None:
        with self.lock:
            if self.connecting or self.connected:
                return
            self.connecting = True
        try:
            self._open_socket()
            with self.lock:
                self.connected = True
                self.connecting = False
                self.started_at = datetime.now(timezone.utc)
                self.error = ""
        except NotImplementedError as exc:
            with self.lock:
                self.connecting = False
                self.error = str(exc)
        except Exception as exc:  # pragma: no cover
            with self.lock:
                self.connecting = False
                self.connected = False
                self.error = self.last_error = f"Fyers feed connect failed: {exc}"

    def _open_socket(self) -> None:
        # Placeholder for the credentialed FYERS websocket subscription. Implement
        # once `fyers-apiv3` + token are configured; route ticks to
        # live_paper_engine.on_quote(symbol, ltp, bid, ask, ts, volume).
        raise NotImplementedError(
            "Fyers websocket subscription is wired but credential-gated. "
            "Add fyers-apiv3 + a valid token to enable live ticks."
        )

    def force_reconnect(self) -> None:
        with self.lock:
            self.connected = False
            self.subscribed.clear()
        self.connect()

    async def stop(self) -> None:
        with self.lock:
            self.connected = False
            self.connecting = False
            self.subscribed.clear()

    def status(self) -> dict:
        avail = token_status().get("available", False)
        return {
            "token_available": avail,
            "connected": self.connected,
            "connecting": self.connecting,
            "subscribed": sorted(self.subscribed),
            "error": self.error or None,
            "last_error": self.last_error or None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
        }


fyers_live_feed = FyersLiveFeed()
