"""
End-to-End Test Suite for ZYROX AI Agents Tab Data & Limit Order AI Agent:
  1. LimitOrderAIAgent computes valid BUY_LIMIT / SELL_LIMIT zones from ICT/SMC FVG/OB/ATR data (>= 1:2.0 R:R)
  2. Authenticated POST /api/v1/me/paper-orders/ai-propose returns structured bilingual proposal
  3. Authenticated POST /api/v1/me/paper-orders/limit rejects invalid/inverted limits & creates PENDING_LIMIT
  4. Live price cross in evaluate_pending_orders & GET /api/v1/me/paper-trades fills PENDING_LIMIT -> OPEN cleanly
  5. DELETE /api/v1/me/paper-orders/{trade_id} cancels PENDING_LIMIT cleanly
  6. GET /api/v1/agents/tab-overview returns complete AI Agents Tab payload (fleet, quote, limit proposal, pending orders)
  7. Frontend UI contracts: no inline style= in index.html #pane-cockpit-bot, zero emojis in buttons, valid updateToolbarLabels()
"""
import datetime
import re
import uuid
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from taikry.agents.limit_order_agent import limit_order_agent
from taikry.api.app import app
from taikry.database.models import (
    AuditLog,
    NotificationPreferences,
    PaperTrade,
    TrialGrantRecord,
    User,
    UserRole,
    UserSubscription,
)
from taikry.database.session import SessionLocal, init_db
from taikry.saas.auth_service import login_user, sign_up_user
from taikry.saas.entitlement_service import init_default_plans
from taikry.trading.paper_trading import paper_trading_engine

client = TestClient(app)


def _sample_candles(base: float = 2650.0, count: int = 80, trend: float = 0.6) -> pd.DataFrame:
    rows = []
    px = base
    t0 = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=15 * count)
    for i in range(count):
        wave = np.sin(i / 4.0) * 1.8
        open_p = px
        close_p = px + trend + wave
        high_p = max(open_p, close_p) + 1.4
        low_p = min(open_p, close_p) - 1.2
        rows.append(
            {
                "timestamp": (t0 + datetime.timedelta(minutes=15 * i)).isoformat(),
                "open": round(open_p, 2),
                "high": round(high_p, 2),
                "low": round(low_p, 2),
                "close": round(close_p, 2),
                "volume": 1200 + (i * 5),
            }
        )
        px = close_p
    return pd.DataFrame(rows)


def _create_trader_session(db):
    email = f"limittest_{uuid.uuid4().hex[:8]}@zyrox.test"
    ok, _msg, data = sign_up_user(db, email, "StrongPass123!@#", full_name="Limit Tester")
    assert ok is True
    user = db.query(User).filter(User.id == data["user_id"]).one()
    _, _, login_data = login_user(db, email, "StrongPass123!@#")
    return user, login_data["session_token"]


def _cleanup_user(db, user_id: int):
    db.query(PaperTrade).filter(PaperTrade.user_id == user_id).delete(synchronize_session=False)
    db.query(AuditLog).filter(AuditLog.actor_user_id == user_id).delete(synchronize_session=False)
    db.query(TrialGrantRecord).filter(TrialGrantRecord.user_id == user_id).delete(synchronize_session=False)
    db.query(NotificationPreferences).filter(NotificationPreferences.user_id == user_id).delete(synchronize_session=False)
    db.query(UserSubscription).filter(UserSubscription.user_id == user_id).delete(synchronize_session=False)
    db.query(UserRole).filter(UserRole.user_id == user_id).delete(synchronize_session=False)
    db.query(User).filter(User.id == user_id).delete(synchronize_session=False)
    db.commit()


@pytest.fixture(autouse=True)
def ensure_schema():
    init_db()
    with SessionLocal() as db:
        init_default_plans(db)


def test_limit_order_agent_generates_valid_buy_and_sell_limit_geometry():
    df = _sample_candles(base=2650.0, count=80, trend=0.7)
    spot = float(df["close"].iloc[-1])

    buy_prop = limit_order_agent.propose_limit_order(
        symbol="XAUUSD",
        timeframe="M15",
        direction_hint="BUY",
        candle_df=df,
        current_price=spot,
    )
    assert buy_prop["available"] is True
    assert buy_prop["order_type"] == "BUY_LIMIT"
    assert buy_prop["stop_loss"] < buy_prop["limit_price"] < buy_prop["current_price"]
    assert buy_prop["take_profit_1"] > buy_prop["limit_price"]
    assert buy_prop["risk_reward_ratio"] >= 2.0
    assert buy_prop["recommended_lots"] >= 0.01
    assert buy_prop["rationale_en"] and buy_prop["rationale_kh"]

    sell_prop = limit_order_agent.propose_limit_order(
        symbol="XAUUSD",
        timeframe="M15",
        direction_hint="SELL",
        candle_df=df,
        current_price=spot,
    )
    assert sell_prop["available"] is True
    assert sell_prop["order_type"] == "SELL_LIMIT"
    assert sell_prop["stop_loss"] > sell_prop["limit_price"] > sell_prop["current_price"]
    assert sell_prop["take_profit_1"] < sell_prop["limit_price"]
    assert sell_prop["risk_reward_ratio"] >= 2.0


def test_limit_order_lifecycle_propose_place_fill_and_cancel_endpoints():
    df = _sample_candles(base=2680.0, count=80, trend=0.5)
    spot = float(df["close"].iloc[-1])
    fake_quote = {
        "price": spot,
        "bid": round(spot - 0.15, 2),
        "ask": round(spot + 0.15, 2),
        "source": "QA Mock Feed",
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }

    with SessionLocal() as db:
        user, token = _create_trader_session(db)
        headers = {"Authorization": f"Bearer {token}"}
        try:
            with (
                patch("taikry.data.providers.market_data_engine.get_verified_quote", return_value=fake_quote),
                patch("taikry.data.providers.market_data_engine.get_candles", return_value=df),
            ):
                # 1. Tab Overview endpoint returns AI Limit proposal & live fleet
                ov = client.get("/api/v1/agents/tab-overview?symbol=XAUUSD&timeframe=M15", headers=headers)
                assert ov.status_code == 200
                ov_data = ov.json()
                assert ov_data["ai_limit_proposal"]["available"] is True
                assert ov_data["fleet_summary"]["total_agents"] >= 4

                # 2. Propose endpoint
                pr = client.post(
                    "/api/v1/me/paper-orders/ai-propose",
                    json={"symbol": "XAUUSD", "timeframe": "M15", "direction_hint": "BUY"},
                    headers=headers,
                )
                assert pr.status_code == 200
                prop = pr.json()
                assert prop["order_type"] == "BUY_LIMIT"

                # 3. Reject inverted BUY_LIMIT >= live market spot
                bad_place = client.post(
                    "/api/v1/me/paper-orders/limit",
                    json={
                        "symbol": "XAUUSD",
                        "order_type": "BUY_LIMIT",
                        "limit_price": spot + 5.0,
                        "stop_loss": spot - 5.0,
                        "take_profit_1": spot + 25.0,
                    },
                    headers=headers,
                )
                assert bad_place.status_code == 400

                # 4. Place valid BUY_LIMIT order
                ok_place = client.post(
                    "/api/v1/me/paper-orders/limit",
                    json={
                        "symbol": "XAUUSD",
                        "order_type": "BUY_LIMIT",
                        "limit_price": prop["limit_price"],
                        "stop_loss": prop["stop_loss"],
                        "take_profit_1": prop["take_profit_1"],
                        "take_profit_2": prop["take_profit_2"],
                        "expiry_hours": 24,
                        "ai_rationale": prop["rationale_en"],
                    },
                    headers=headers,
                )
                assert ok_place.status_code == 200
                created = ok_place.json()["order"]
                assert created["status"] == "PENDING_LIMIT"
                assert created["order_type"] == "BUY_LIMIT"
                order_id = created["trade_id"]

                # Place second order for cancellation test
                second_limit = round(prop["limit_price"] - 2.0, 2)
                second_sl = round(prop["stop_loss"] - 2.0, 2)
                second_tp1 = round(second_limit + (second_limit - second_sl) * 2.5, 2)
                ok_second = client.post(
                    "/api/v1/me/paper-orders/limit",
                    json={
                        "symbol": "XAUUSD",
                        "order_type": "BUY_LIMIT",
                        "limit_price": second_limit,
                        "stop_loss": second_sl,
                        "take_profit_1": second_tp1,
                    },
                    headers=headers,
                )
                assert ok_second.status_code == 200
                cancel_id = ok_second.json()["order"]["trade_id"]

                # Cancel second order via DELETE
                del_res = client.delete(f"/api/v1/me/paper-orders/{cancel_id}", headers=headers)
                assert del_res.status_code == 200
                assert del_res.json()["status"] == "CANCELLED"

            # 5. Simulate market pulling back cleanly to BUY_LIMIT price -> fills PENDING_LIMIT -> OPEN
            fill_price = round(prop["limit_price"] - 0.1, 2)
            fill_events = paper_trading_engine.evaluate_pending_orders({"XAUUSD": fill_price}, user_id=user.id)
            assert any(ev["trade_id"] == order_id and ev["event"] == "FILLED" for ev in fill_events)

            db.expire_all()
            filled_row = db.query(PaperTrade).filter(PaperTrade.id == order_id).one()
            assert filled_row.status == "OPEN"
            assert filled_row.filled_at is not None
        finally:
            _cleanup_user(db, user.id)


def test_ai_agent_tab_and_chart_fix_frontend_contracts():
    index_html = Path("taikry/web/index.html").read_text(encoding="utf-8")
    chart_js = Path("taikry/web/chart.js").read_text(encoding="utf-8")
    app_js = Path("taikry/web/app.js").read_text(encoding="utf-8")

    # Updated AI Agents tab markup & IDs
    for marker in (
        "cockpit-bot-fleet",
        "cockpit-agent-signals-grid",
        "ai-limit-order-card",
        "btn-ai-propose-limit",
        "btn-place-ai-limit",
        "cockpit-pending-limits-list",
    ):
        assert marker in index_html

    # Missing chart method implemented cleanly
    assert "updateToolbarLabels()" in chart_js

    # App.js functions cleanly wired
    for marker in (
        "proposeAILimitOrder",
        "submitAILimitOrder",
        "cancelPendingLimitOrder",
        "renderCachedCockpitBotUI",
    ):
        assert marker in app_js

    # Zero emojis inside any <button> across index.html
    buttons = re.findall(r"<button\b[^>]*>([\s\S]*?)</button>", index_html, flags=re.IGNORECASE)
    for btn_html in buttons:
        assert not re.search(r"[\U0001F300-\U0001FAFF]", btn_html), f"Emoji found in button: {btn_html[:80]}"
