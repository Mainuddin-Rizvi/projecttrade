"""FYERS live WebSocket feed (credential-gated, SDK optional).

Routes live ticks to the paper engine (`live_paper_engine.on_quote`). Market data is
**account-agnostic** — any one connected FYERS account's token can stream ticks for
any symbol — so this is a single shared feed, not one per account; per-account
identity only matters for order placement (`app/brokers/fyers.py`).

A real connection needs (a) at least one *connected* FYERS broker account in the DB
and (b) the optional `fyers-apiv3` SDK. The SDK is deliberately **not** in the base
`requirements.txt`: it pins an old `aiohttp` and pulls in unrelated AWS packages, so
forcing it on every install would destabilize the base image. Operators who want
live ticks run `pip install fyers-apiv3` inside the backend container (or add it to
a local override). Without it (or without any connected account), this degrades
gracefully and reports its status — paper trading via the candle/simulator path
remains fully functional either way.
"""
from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock, Thread

from app.core.db import SessionLocal
from app.core.logging import get_logger
from app.db import models as m

logger = get_logger(__name__)

DEFAULT_SYMBOLS = ["NSE:NIFTY50-INDEX"]


class FyersLiveFeed:
    def __init__(self) -> None:
        self.lock = RLock()
        self.connected = False
        self.connecting = False
        self.subscribed: set[str] = set()
        self.error = ""
        self.last_error = ""
        self.started_at: datetime | None = None
        self._socket = None
        self._thread: Thread | None = None

    def _sdk_available(self) -> bool:
        try:
            import fyers_apiv3  # noqa: F401
            return True
        except Exception:
            return False

    def _find_connected_authorization(self) -> str | None:
        """Any one connected FYERS account's `client_id:token` — ticks are the same
        market feed regardless of which account's token requested them."""
        from app.brokers import fyers_sessions
        from app.brokers.fyers_auth import FyersAuthError

        with SessionLocal() as db:
            accounts = (
                db.query(m.BrokerAccountModel)
                .filter(m.BrokerAccountModel.broker == "fyers", m.BrokerAccountModel.connected.is_(True))
                .all()
            )
            for account in accounts:
                try:
                    return fyers_sessions.authorization(db, account.id)
                except FyersAuthError:
                    continue
        return None

    def start(self) -> None:
        """Called on app startup. No-op unless a connected account + SDK are present."""
        if not self._find_connected_authorization():
            self.error = "No connected Fyers broker account yet (connect one from Brokers & Users)."
            return
        if not self._sdk_available():
            self.error = (
                "fyers-apiv3 SDK not installed; live tick feed disabled "
                "(paper candle/simulator path still works)."
            )
            return
        self.connect()

    def ensure_subscribed(self, symbols: set[str]) -> None:
        """Add symbols to the live subscription (called when a paper strategy with a
        real symbol starts). Brings the feed up if it isn't connected yet."""
        symbols = {s for s in symbols if s}
        new = symbols - self.subscribed
        with self.lock:
            self.subscribed |= symbols
        if not self.connected and not self.connecting:
            self.connect()
        elif new and self._socket is not None:
            try:
                self._socket.subscribe(symbols=sorted(new), data_type="SymbolUpdate")
            except Exception as exc:  # pragma: no cover
                with self.lock:
                    self.last_error = f"Fyers feed subscribe failed: {exc}"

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
        if not self._sdk_available():
            raise NotImplementedError(
                "fyers-apiv3 is not installed. `pip install fyers-apiv3` in the backend "
                "container to enable live ticks; paper trading via the candle/simulator "
                "path works without it."
            )
        authorization = self._find_connected_authorization()
        if not authorization:
            raise NotImplementedError("No connected Fyers broker account. Connect one from Brokers & Users.")

        from fyers_apiv3.FyersWebsocket import data_ws

        symbols = sorted(self.subscribed) or DEFAULT_SYMBOLS

        def _on_message(message: dict) -> None:
            self._route_tick(message)

        def _on_error(message) -> None:
            with self.lock:
                self.last_error = f"Fyers feed error: {message}"

        def _on_close(message) -> None:
            with self.lock:
                self.connected = False

        def _on_open() -> None:
            try:
                self._socket.subscribe(symbols=symbols, data_type="SymbolUpdate")
            except Exception as exc:  # pragma: no cover
                with self.lock:
                    self.last_error = f"Fyers feed subscribe failed: {exc}"

        self._socket = data_ws.FyersDataSocket(
            access_token=authorization,
            log_path="",
            litemode=False,
            write_to_file=False,
            reconnect=True,
            on_connect=_on_open,
            on_close=_on_close,
            on_error=_on_error,
            on_message=_on_message,
        )
        # The SDK's connect() runs its own receive loop; isolate it in a daemon
        # thread so it never blocks the caller (app startup / the reconnect route).
        self._thread = Thread(target=self._socket.connect, daemon=True, name="fyers-live-feed")
        self._thread.start()

    def _route_tick(self, message: dict) -> None:
        """Map a Fyers `SymbolUpdate` tick to `live_paper_engine.on_quote`.

        Field names follow the documented v3 SymbolUpdate payload (`symbol`, `ltp`,
        `bid_price`/`ask_price`, `vol_traded_today`, `last_traded_time`); guarded with
        `.get()` since this can't be live-verified without real credentials.
        """
        try:
            symbol = message.get("symbol")
            ltp = message.get("ltp")
            if not symbol or not ltp:
                return
            ts = message.get("last_traded_time") or message.get("exch_feed_time")
            timestamp = datetime.fromtimestamp(int(ts), tz=timezone.utc) if ts else datetime.now(timezone.utc)
            from app.execution.paper_live import live_paper_engine

            live_paper_engine.on_quote(
                symbol,
                float(ltp),
                float(message.get("bid_price") or 0.0),
                float(message.get("ask_price") or 0.0),
                timestamp,
                float(message.get("vol_traded_today") or 0),
            )
        except Exception as exc:  # pragma: no cover
            with self.lock:
                self.last_error = f"Fyers tick routing failed: {exc}"

    def force_reconnect(self) -> None:
        with self.lock:
            self.connected = False
            self._socket = None
        self.connect()

    async def stop(self) -> None:
        with self.lock:
            self.connected = False
            self.connecting = False
            self.subscribed.clear()
            self._socket = None

    def status(self) -> dict:
        with self.lock:
            return {
                "token_available": self._find_connected_authorization() is not None,
                "connected": self.connected,
                "connecting": self.connecting,
                "subscribed": sorted(self.subscribed),
                "error": self.error or None,
                "last_error": self.last_error or None,
                "started_at": self.started_at.isoformat() if self.started_at else None,
            }


fyers_live_feed = FyersLiveFeed()
