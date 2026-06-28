"""Users, broker accounts, and account-level metrics.

Broker credentials are encrypted at rest (app/core/security.py) and never
returned by the API. Adding an account clones the chosen strategy template onto
the new user/account, exactly like the legacy flow.
"""
from __future__ import annotations

from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.brokers.fyers_auth import token_status
from app.brokers.registry import broker_registry
from app.core.config import settings
from app.core.security import decrypt_dict, encrypt_dict
from app.db import models as m
from app.db.repositories import account_to_domain, trade_to_domain, user_to_domain
from app.domain.enums import StrategyStatus
from app.domain.schemas import AccountCreate, AccountCredentialsUpdate, AccountProfileUpdate

IST = ZoneInfo("Asia/Kolkata")


class AccountError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class AccountService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_users(self):
        return [user_to_domain(u) for u in self.db.scalars(select(m.UserModel)).all()]

    def list_brokers(self) -> list[dict]:
        brokers = [account_to_domain(a).model_dump() for a in self.db.scalars(select(m.BrokerAccountModel)).all()]
        fyers = token_status()
        brokers.append(
            {
                "id": "fyers-live", "user_id": "", "broker": "fyers", "display_name": "Fyers API",
                "paper_enabled": True, "live_enabled": False, "connected": fyers.get("available", False),
            }
        )
        indstocks_ready = bool(
            settings.indstocks_api_token and settings.indstocks_api_base_url and settings.indstocks_websocket_url
        )
        brokers.append(
            {
                "id": "indstocks-live", "user_id": "", "broker": "indstocks", "display_name": "INDstocks API",
                "paper_enabled": indstocks_ready, "live_enabled": False, "connected": False,
            }
        )
        return brokers

    def supported_brokers(self) -> list[str]:
        return broker_registry.supported()

    @staticmethod
    def _clone_template(template: m.StrategyModel, account_id: str, user_id: str, label: str) -> m.StrategyModel:
        """Clone a reusable template onto an account, inheriting the template's own
        symbol (reassign it later via Configure if needed)."""
        return m.StrategyModel(
            id=f"{template.id}-{uuid4().hex[:8]}", user_id=user_id, name=f"{template.name} - {label}",
            strategy_type=template.strategy_type, broker_account_id=account_id, symbol=template.symbol,
            timeframe=template.timeframe, mode=template.mode, status=StrategyStatus.STOPPED.value,
            capital=template.capital, config=dict(template.config or {}), is_template=False,
            template_id=template.template_id or template.id,
        )

    def create_account(self, payload: AccountCreate) -> dict:
        templates = []
        for strategy_id in payload.strategy_ids:
            template = self.db.get(m.StrategyModel, strategy_id)
            if not template:
                raise AccountError(f"Strategy '{strategy_id}' not found", status_code=404)
            templates.append(template)
        user_id = f"user-{uuid4().hex[:10]}"
        account_id = f"{payload.broker.lower()}-{uuid4().hex[:10]}"
        username = payload.username.strip()
        self.db.add(
            m.UserModel(
                id=user_id, name=username, mobile=payload.mobile.strip(),
                email=payload.email.strip(), active=True,
            )
        )
        credentials = {
            key: value.strip()
            for key, value in {
                "client_id": payload.client_id, "api_key": payload.api_key, "api_secret": payload.api_secret,
                "redirect_uri": payload.redirect_uri, "vendor_code": payload.vendor_code, "imei": payload.imei,
                "totp_secret": payload.totp_secret, "login_id": payload.login_id,
                "api_base_url": payload.api_base_url, "websocket_url": payload.websocket_url,
            }.items()
            if value.strip()
        }
        self.db.add(
            m.BrokerAccountModel(
                id=account_id, user_id=user_id, broker=payload.broker.strip().lower(),
                display_name=f"{username} - {payload.broker.strip()}",
                paper_enabled=True, live_enabled=False, connected=False,
                credentials_configured=bool(credentials),
                connection_note=(
                    "Credentials saved (encrypted); broker adapter connection is pending."
                    if credentials else "Paper account created without broker API credentials."
                ),
                encrypted_credentials=encrypt_dict(credentials) if credentials else "",
            )
        )
        clones = [self._clone_template(t, account_id, user_id, username) for t in templates]
        for clone in clones:
            self.db.add(clone)
        self.db.commit()
        return {
            "user": user_to_domain(self.db.get(m.UserModel, user_id)),
            "broker_account": account_to_domain(self.db.get(m.BrokerAccountModel, account_id)),
            "strategy_ids": [c.id for c in clones],
        }

    def assign_strategy(self, account_id: str, strategy_id: str) -> dict:
        """Clone one more reusable template onto an already-existing account."""
        account = self.db.get(m.BrokerAccountModel, account_id)
        if not account:
            raise AccountError("Broker account not found", status_code=404)
        template = self.db.get(m.StrategyModel, strategy_id)
        if not template:
            raise AccountError(f"Strategy '{strategy_id}' not found", status_code=404)
        user = self.db.get(m.UserModel, account.user_id)
        label = user.name if user else account.user_id
        clone = self._clone_template(template, account_id, account.user_id, label)
        self.db.add(clone)
        self.db.commit()
        return {"strategy_id": clone.id}

    def update_profile(self, account_id: str, payload: AccountProfileUpdate) -> dict:
        account = self.db.get(m.BrokerAccountModel, account_id)
        if not account:
            raise AccountError("Broker account not found", status_code=404)
        user = self.db.get(m.UserModel, account.user_id)
        if not user:
            raise AccountError("User not found for this account", status_code=404)
        if payload.username.strip():
            user.name = payload.username.strip()
        if payload.mobile.strip():
            user.mobile = payload.mobile.strip()
        if payload.email.strip():
            user.email = payload.email.strip()
        if payload.broker.strip():
            account.broker = payload.broker.strip().lower()
        if payload.username.strip() or payload.broker.strip():
            account.display_name = f"{user.name} - {account.broker}"
        self.db.commit()
        return user_to_domain(user).model_dump()

    def update_credentials(self, account_id: str, payload: AccountCredentialsUpdate) -> dict:
        account = self.db.get(m.BrokerAccountModel, account_id)
        if not account:
            raise AccountError("Broker account not found", status_code=404)
        # Merge onto the existing blob — a partial edit (e.g. just rotating the secret)
        # must not silently drop fields like redirect_uri that weren't resubmitted.
        existing = decrypt_dict(account.encrypted_credentials) if account.encrypted_credentials else {}
        updates = {k: v.strip() for k, v in payload.model_dump().items() if v and v.strip()}
        credentials = {**existing, **updates}
        account.encrypted_credentials = encrypt_dict(credentials) if credentials else ""
        account.credentials_configured = bool(credentials)
        account.connected = False  # must re-authenticate after a credential change
        account.connection_note = (
            "Credentials updated (encrypted); reconnect FYERS to authenticate."
            if credentials else "Credentials cleared."
        )
        self.db.commit()
        return account_to_domain(account).model_dump()

    def delete_account(self, account_id: str) -> dict:
        account = self.db.get(m.BrokerAccountModel, account_id)
        if not account:
            raise AccountError("Broker account not found", status_code=404)
        # Remove the account's deployments (templates stay shared).
        deployments = self.db.scalars(
            select(m.StrategyModel).where(
                m.StrategyModel.broker_account_id == account_id, m.StrategyModel.is_template.is_(False)
            )
        ).all()
        for dep in deployments:
            self.db.delete(dep)
        self.db.delete(account)
        self.db.commit()
        return {"deleted": account_id, "removed_deployments": len(deployments)}

    def account_metrics(self) -> list[dict]:
        today = datetime.now(IST).date()
        strategies = self.db.scalars(select(m.StrategyModel)).all()
        trades = [trade_to_domain(t) for t in self.db.scalars(select(m.TradeModel)).all()]
        rows = []
        for account in self.db.scalars(select(m.BrokerAccountModel)).all():
            user = self.db.get(m.UserModel, account.user_id)
            deployments = [s for s in strategies if s.broker_account_id == account.id and not s.is_template]
            deployment_ids = {s.id for s in deployments}
            today_pnl = overall_pnl = 0.0
            for t in trades:
                if t.strategy_id not in deployment_ids:
                    continue
                overall_pnl += t.pnl
                if t.exit_time.astimezone(IST).date() == today:
                    today_pnl += t.pnl
            rows.append(
                {
                    "account_id": account.id,
                    "username": user.name if user else account.user_id,
                    "mobile": user.mobile if user else "",
                    "email": user.email if user else "",
                    "broker": account.broker,
                    "connected": account.connected,
                    "strategies": ", ".join(d.name for d in deployments) or "-",
                    "today_pnl": round(today_pnl, 2),
                    "overall_pnl": round(overall_pnl, 2),
                    "current_pnl": 0.0,
                }
            )
        return rows
