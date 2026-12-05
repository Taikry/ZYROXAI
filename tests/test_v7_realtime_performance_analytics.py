"""
Unit & E2E Tests for Real-Time Analysis Signal Saving and TP1/TP2/TP3/SL Performance Analytics:
  1. Approved AI analysis (/api/v1/analyze, /api/v1/best-setup, V6 best-setup) persists into signal_lifecycles.
  2. Real-time market price updates via /api/v1/prices/realtime and grade_active_signals_realtime
     transition WAIT -> ACTIVE -> TP1_HIT -> TP2_HIT -> TP3_HIT (CLOSED) or SL_HIT (STOP_HIT).
  3. /api/v1/signals/performance accurately counts Total, Active, Wins, Losses, Win Rate %, TP1/TP2/TP3 Hit Rates,
     SL Hit Rate, Profit Factor, Expectancy R, and symbol/TF breakdown across datasets (ALL, PAPER, BROKER_LIVE).
"""
import datetime
from pathlib import Path
import shutil
import subprocess
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from taikry.api.app import app
from taikry.database.models import PaperTrade, SignalLifecycleEventModel, SignalLifecycleModel
from taikry.database.session import SessionLocal, init_db
from taikry.trading.lifecycle import SignalState, signal_lifecycle_manager
from taikry.trading.performance_analytics import (
    compute_unified_performance_metrics,
    grade_active_signals_realtime,
)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    init_db()


@pytest.fixture(autouse=True)
def isolate_analytics_tables(monkeypatch):
    import taikry.api.routes as api_routes
    import taikry.trading.performance_analytics as pa_mod

    monkeypatch.setattr(signal_lifecycle_manager, "_notify_transition", lambda *args, **kwargs: None)
    api_routes._PRICE_CACHE.clear()
    pa_mod._LAST_GRADE_TS = 0.0
    db = SessionLocal()
    try:
        db.query(SignalLifecycleEventModel).delete()
        db.query(SignalLifecycleModel).delete()
        db.query(PaperTrade).filter(PaperTrade.ai_rationale == "__RT_ANALYTICS_TEST__").delete()
        db.commit()
    finally:
        db.close()
    yield
    api_routes._PRICE_CACHE.clear()
    pa_mod._LAST_GRADE_TS = 0.0
    db = SessionLocal()
    try:
        db.query(SignalLifecycleEventModel).delete()
        db.query(SignalLifecycleModel).delete()
        db.query(PaperTrade).filter(PaperTrade.ai_rationale == "__RT_ANALYTICS_TEST__").delete()
        db.commit()
    finally:
        db.close()


def test_record_analysis_signal_and_realtime_tp_sl_winrate_counting():
    """
    Saves approved XAUUSD & BTCUSDT setups after analysis, simulates real-time prices
    hitting TP1->TP2->TP3 on XAUUSD and SL on BTCUSDT, and verifies exact Win Rate & TP/SL rates.
    """
    # Non-approved WAIT setup must not pollute verified performance metrics
    skipped = signal_lifecycle_manager.record_analysis_signal({
        "symbol": "EURUSD",
        "setup_status": "WAIT",
        "proposed_direction": "NONE",
        "entry_price": 1.1000,
        "stop_loss": 1.0950,
        "take_profit_1": 1.1050,
    })
    assert skipped is None

    # 1. Save approved XAUUSD BUY (market entry near verified_price -> immediately ACTIVE)
    xau = signal_lifecycle_manager.record_analysis_signal({
        "symbol": "XAUUSD",
        "setup_timeframe": "M15",
        "trade_style": "INTRADAY",
        "setup_status": "APPROVE",
        "proposed_direction": "LONG",
        "entry_method": "MARKET",
        "verified_price": 3000.0,
        "entry_price": 3000.0,
        "stop_loss": 2990.0,
        "take_profit_1": 3010.0,
        "take_profit_2": 3020.0,
        "take_profit_3": 3030.0,
        "risk_reward_ratio": "1:1.00",
        "ai_score": 84,
    }, source_label="ANALYZE_V1")
    assert xau is not None
    assert xau["current_state"] == SignalState.ACTIVE.value
    assert xau["take_profit_3"] == 3030.0

    # Immediately visible in analytics as 1 active signal, "--" win rate (zero fabricated numbers)
    snap0 = compute_unified_performance_metrics(dataset="ALL")
    assert snap0["total_signals"] >= 1
    assert snap0["total_active_signals"] >= 1
    assert snap0["win_rate_percent"] is None
    assert snap0["tp1_hit_rate"] is None
    assert snap0["sl_hit_rate"] is None

    # 2. Save approved BTCUSDT SELL limit pullback setup (WAITING_CONFIRMATION)
    btc = signal_lifecycle_manager.record_analysis_signal({
        "symbol": "BTCUSDT",
        "setup_timeframe": "H1",
        "trade_style": "SWING",
        "setup_status": "APPROVE",
        "proposed_direction": "SHORT",
        "entry_method": "LIMIT",
        "verified_price": 84500.0,
        "entry_price": 85000.0,
        "stop_loss": 85500.0,
        "take_profit_1": 84500.0,
        "take_profit_2": 84000.0,
        "take_profit_3": 83500.0,
        "ai_score": 81,
    }, source_label="BEST_SETUP_SCAN")
    assert btc is not None
    assert btc["current_state"] == SignalState.WAITING_CONFIRMATION.value

    # Real-time price hits XAUUSD TP1 and fills BTCUSDT entry
    grade_active_signals_realtime(cached_prices={"XAUUSD": 3011.0, "BTCUSDT": 85000.0})
    snap_tp1 = compute_unified_performance_metrics(dataset="ALL")
    assert snap_tp1["total_wins"] == 1
    assert snap_tp1["total_losses"] == 0
    assert snap_tp1["win_rate_percent"] == 100.0
    assert snap_tp1["tp1_hits"] == 1
    assert snap_tp1["tp1_hit_rate"] == 100.0
    assert snap_tp1["tp2_hits"] == 0
    assert snap_tp1["sl_hit_rate"] == 0.0

    # Real-time price pushes XAUUSD to TP2 then TP3, and reverses BTCUSDT to SL
    grade_active_signals_realtime(cached_prices={"XAUUSD": 3021.0, "BTCUSDT": 84800.0})
    grade_active_signals_realtime(cached_prices={"XAUUSD": 3032.0, "BTCUSDT": 85550.0})

    final = compute_unified_performance_metrics(dataset="ALL")
    assert final["total_signals"] >= 2
    assert final["total_wins"] == 1
    assert final["total_losses"] == 1
    assert final["total_closed"] == 2
    assert final["win_rate_percent"] == 50.0
    assert final["tp1_hits"] == 1
    assert final["tp2_hits"] == 1
    assert final["tp3_hits"] == 1
    assert final["sl_hits"] == 1
    assert final["tp1_hit_rate"] == 50.0
    assert final["tp2_hit_rate"] == 50.0
    assert final["tp3_hit_rate"] == 50.0
    assert final["sl_hit_rate"] == 50.0
    assert final["profit_factor"] == 3.0  # +3.0R win / 1.0R loss
    assert final["expectancy_r"] == 1.0   # (0.5 * 3.0) - (0.5 * 1.0)
    assert any(row["symbol"] == "XAUUSD" and row["wins"] == 1 for row in final["breakdown"])
    assert any(row["symbol"] == "BTCUSDT" and row["losses"] == 1 for row in final["breakdown"])


def test_analyze_endpoint_and_performance_api_e2e():
    """
    Verifies POST /api/v1/analyze automatically saves APPROVE setup to lifecycle ledger,
    and GET /api/v1/signals/performance grades live ticks and supports dataset filters.
    """
    client = TestClient(app)
    mock_result = {
        "symbol": "XAUUSD",
        "trade_style": "INTRADAY",
        "setup_timeframe": "M15",
        "verified_price": 3100.0,
        "setup_status": "APPROVE",
        "proposed_direction": "LONG",
        "entry_method": "MARKET",
        "entry_price": 3100.0,
        "stop_loss": 3090.0,
        "take_profit_1": 3110.0,
        "take_profit_2": 3120.0,
        "take_profit_3": 3130.0,
        "risk_reward_ratio": "1:1.00",
        "ai_score": 86,
        "smart_analysis": {},
    }

    with patch("taikry.api.routes.ai_consensus_engine.analyze_symbol", return_value=mock_result):
        r_ana = client.post("/api/v1/analyze", json={"symbol": "XAUUSD", "timeframe": "M15"})
    assert r_ana.status_code == 200
    body = r_ana.json()
    assert body.get("lifecycle_signal_id", "").startswith("SIG-")

    # Initial analytics reflects the saved ACTIVE signal immediately
    r_perf1 = client.get("/api/v1/signals/performance?dataset=ALL")
    assert r_perf1.status_code == 200
    p1 = r_perf1.json()
    assert p1["total_signals"] >= 1
    assert p1["total_active_signals"] >= 1

    # Simulate live price hitting TP2 -> TP1 & TP2 both recorded automatically
    grade_active_signals_realtime(cached_prices={"XAUUSD": 3122.0})
    r_perf2 = client.get("/api/v1/signals/performance?dataset=ALL")
    assert r_perf2.status_code == 200
    p2 = r_perf2.json()
    assert p2["total_wins"] >= 1
    assert p2["tp1_hit_rate"] == 100.0
    assert p2["tp2_hit_rate"] == 100.0
    assert p2["sl_hit_rate"] == 0.0

    # Paper dataset counts PaperTrade rows cleanly; BROKER_LIVE & BACKTEST stay 0 / None
    db = SessionLocal()
    try:
        db.add(PaperTrade(
            symbol="XAUUSD",
            direction="BUY",
            entry_price=3000.0,
            stop_loss=2990.0,
            take_profit_1=3010.0,
            take_profit_2=3020.0,
            lot_size=0.1,
            risk_amount=100.0,
            balance_before=10000.0,
            status="CLOSED",
            order_type="MARKET",
            ai_rationale="__RT_ANALYTICS_TEST__",
            exit_price=3020.0,
            pnl=200.0,
            r_multiple=2.0,
            exit_reason="HIT_TP2",
        ))
        db.commit()
    finally:
        db.close()

    r_paper = client.get("/api/v1/signals/performance?dataset=PAPER")
    assert r_paper.status_code == 200
    pp = r_paper.json()
    assert pp["total_wins"] >= 1
    assert pp["tp2_hits"] >= 1

    for empty_ds in ("BROKER_LIVE", "BACKTEST"):
        r_empty = client.get(f"/api/v1/signals/performance?dataset={empty_ds}")
        assert r_empty.status_code == 200
        pe = r_empty.json()
        assert pe["total_signals"] == 0
        assert pe["win_rate_percent"] is None


def test_section7_frontend_contracts_and_js_syntax():
    root = Path(__file__).resolve().parents[1]
    index_html = (root / "taikry" / "web" / "index.html").read_text(encoding="utf-8")
    app_js = (root / "taikry" / "web" / "app.js").read_text(encoding="utf-8")

    assert 'id="stat-sl-rate"' in index_html
    assert "analyticsRefreshTimer" in app_js
    assert "loadPerformanceAnalyticsData()" in app_js
    assert 'setVal("stat-sl-rate"' in app_js

    node_bin = shutil.which("node")
    if node_bin:
        proc = subprocess.run(
            [node_bin, "--check", str(root / "taikry" / "web" / "app.js")],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"app.js JS syntax error:\n{proc.stderr}"
