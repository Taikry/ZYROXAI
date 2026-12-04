"""
Tests for TapeDelta kline-orderbook-chart (14-Day Watermarked Trial) integration,
/api/v1/market/orderbook-heatmap endpoint, and UX/telemetry QA fixes.
"""
import datetime
import math
import re
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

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

client = TestClient(app)
REPO_ROOT = Path(__file__).resolve().parent.parent


def _sample_candles(base: float = 2650.0, count: int = 75, trend: float = 0.4) -> pd.DataFrame:
    rows = []
    px = base
    t0 = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=15 * count)
    for i in range(count):
        wave = math.sin(i / 3.5) * 1.6
        open_p = px
        close_p = px + trend + wave
        high_p = max(open_p, close_p) + 1.5
        low_p = min(open_p, close_p) - 1.3
        rows.append(
            {
                "timestamp": (t0 + datetime.timedelta(minutes=15 * i)).isoformat(),
                "open": round(open_p, 2),
                "high": round(high_p, 2),
                "low": round(low_p, 2),
                "close": round(close_p, 2),
                "volume": 1100.0 + (i * 12.5),
                "source": "QA Mock Candles",
            }
        )
        px = close_p
    return pd.DataFrame(rows)


def _create_user_session(db):
    email = f"orderbook_{uuid.uuid4().hex[:8]}@zyrox.test"
    ok, _msg, data = sign_up_user(db, email, "StrongPass123!@#", full_name="Orderbook Tester")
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


def test_orderbook_heatmap_endpoint_smc_and_binance_depth():
    xau_df = _sample_candles(base=2650.0, count=72, trend=0.5)
    with patch("taikry.data.providers.market_data_engine.get_candles", return_value=xau_df):
        r = client.get("/api/v1/market/orderbook-heatmap?symbol=XAUUSD&timeframe=M15&limit=72&rows=40")
        assert r.status_code == 200
        body = r.json()
        assert body["success"] is True
        assert body["symbol"] == "XAUUSD"
        assert body["interval_seconds"] == 900
        assert body["depth_source"] == "SMC_LIQUIDITY_PROFILE"

        kl = body["klines"]
        n_cols = len(kl["timestamps"])
        assert n_cols == 72
        for key in ("opens", "highs", "lows", "closes", "volumes"):
            assert len(kl[key]) == n_cols
            assert all(math.isfinite(float(x)) for x in kl[key])

        hm = body["heatmap"]
        assert hm["rows"] == 40
        assert hm["cols"] == n_cols
        assert len(hm["data"]) == 40 * n_cols
        assert all(math.isfinite(float(v)) and v >= 0.0 for v in hm["data"])
        assert any(v > 0.0 for v in hm["data"])

        ob = body["orderbook"]
        assert ob["best_bid"] > 0 and ob["best_ask"] >= ob["best_bid"]
        assert len(ob["bids"]) == 20 and len(ob["asks"]) == 20

    # Verify Crypto Binance L2 Depth parsing when Binance depth responds
    btc_df = _sample_candles(base=95000.0, count=60, trend=15.0)
    mock_depth_resp = MagicMock()
    mock_depth_resp.status_code = 200
    mock_depth_resp.json.return_value = {
        "bids": [["95880.50", "1.85"], ["95870.00", "3.40"]],
        "asks": [["95890.00", "2.10"], ["95905.50", "4.20"]],
    }
    with (
        patch("taikry.data.providers.market_data_engine.get_candles", return_value=btc_df),
        patch("taikry.data.providers.circuit_breaker.can_try_binance", return_value=True),
        patch("requests.get", return_value=mock_depth_resp),
    ):
        rb = client.get("/api/v1/market/orderbook-heatmap?symbol=BTCUSDT&timeframe=H1&limit=60&rows=36")
        assert rb.status_code == 200
        bbody = rb.json()
        assert bbody["success"] is True
        assert bbody["interval_seconds"] == 3600
        assert bbody["depth_source"] == "BINANCE_L2_DEPTH"
        assert bbody["orderbook"]["best_bid"] == pytest.approx(95880.5, abs=0.1)
        assert bbody["orderbook"]["best_ask"] == pytest.approx(95890.0, abs=0.1)


def test_orderbook_heatmap_includes_authenticated_pending_limit_orders():
    df = _sample_candles(base=3600.0, count=50, trend=0.4)
    with SessionLocal() as db:
        user, token = _create_user_session(db)
        try:
            trade = PaperTrade(
                user_id=user.id,
                symbol="XAUUSD",
                direction="BUY",
                order_type="BUY_LIMIT",
                entry_price=3605.5,
                limit_price=3605.5,
                stop_loss=3595.0,
                take_profit_1=3626.5,
                take_profit_2=3635.0,
                lot_size=0.5,
                risk_amount=100.0,
                balance_before=10000.0,
                status="PENDING_LIMIT",
                ai_rationale="ICT FVG pullback",
            )
            db.add(trade)
            db.commit()

            with patch("taikry.data.providers.market_data_engine.get_candles", return_value=df):
                r = client.get(
                    "/api/v1/market/orderbook-heatmap?symbol=XAUUSD&timeframe=M15",
                    headers={"Authorization": f"Bearer {token}"},
                )
            assert r.status_code == 200
            pending = r.json()["pending_limit_orders"]
            assert len(pending) == 1
            assert pending[0]["order_type"] == "BUY_LIMIT"
            assert pending[0]["limit_price"] == pytest.approx(3605.5, abs=0.01)
        finally:
            _cleanup_user(db, user.id)


def test_vendor_kline_orderbook_chart_mount_and_frontend_wiring():
    dist_dir = REPO_ROOT / "node_modules" / "kline-orderbook-chart" / "dist"
    if dist_dir.exists():
        r_mjs = client.get("/dashboard/vendor/kline-orderbook-chart/chart-engine.mjs")
        assert r_mjs.status_code == 200
        assert "javascript" in r_mjs.headers.get("content-type", "").lower()
        assert "createChartBridge" in r_mjs.text

        r_wasm = client.get("/dashboard/vendor/kline-orderbook-chart/chart_engine_bg.wasm")
        assert r_wasm.status_code == 200
        assert "wasm" in r_wasm.headers.get("content-type", "").lower()
        assert r_wasm.content[:4] == b"\x00asm"

    chart_js = (REPO_ROOT / "taikry" / "web" / "chart.js").read_text(encoding="utf-8")
    assert "orderbook_pro" in chart_js
    assert 'licenseKey' in chart_js and '"trial"' in chart_js
    assert "/dashboard/vendor/kline-orderbook-chart/chart-engine.mjs" in chart_js
    assert "/api/v1/market/orderbook-heatmap" in chart_js
    assert "setKlines(" in chart_js
    assert "setHeatmap(" in chart_js

    # Ensure newly added chart buttons never contain Unicode emojis
    for m in re.finditer(r'<button[^>]*id="btn-(?:engine-orderbook|ob-[^"]+)"[^>]*>([\s\S]*?)</button>', chart_js):
        assert not re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", m.group(1)), f"Emoji found in button: {m.group(0)}"

    # Ensure app.js guards /api/v1/router/policy cleanly for admin role only
    app_js = (REPO_ROOT / "taikry" / "web" / "app.js").read_text(encoding="utf-8")
    assert 'isAdmin ? fetch(`${API_BASE}/api/v1/router/policy`)' in app_js

    # Ensure billing.html fixed table layout and styles.css mobile topbar guard exist
    billing_html = (REPO_ROOT / "taikry" / "web" / "billing.html").read_text(encoding="utf-8")
    assert "#invoice-list table { width: 100%; table-layout: fixed; }" in billing_html
    styles_css = (REPO_ROOT / "taikry" / "web" / "styles.css").read_text(encoding="utf-8")
    assert ".orderbook-trial-wrapper" in styles_css
    assert "Prevent mobile topbar overlaps at 375px" in styles_css

    # Ensure selectSymbol / setTimeframe preserve orderbook_pro engine without overwriting #tradingview-container
    assert 'if (window.taikryChart.currentEngineMode === "tv_cloud")' in app_js
    assert 'window.taikryChart.currentEngineMode === "orderbook_pro"' in app_js

    # Ensure paintSMCOverlays safely guards mitigated_index === null / undefined
    assert "mIdx !== undefined && mIdx !== null && mIdx >= 0" in chart_js
    assert "if (!startCandle || !endCandle) return;" in chart_js
