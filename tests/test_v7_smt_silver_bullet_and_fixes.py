"""
Comprehensive regression & feature tests for:
- Phase 1: Custom chart overlays contract, V6 TP ladder ordering, Price Alerts DB + realtime + Telegram dispatch
- Phase 2: DST-aware ICT Silver Bullet (London, NY AM, NY PM), multi-asset SMT Divergence (positive/inverse/unavailable), A+ Unicorn confluence, V6 Strategy #15
- Phase 3: Multi-strategy Backtester, V6 AutoLearning persistence, SelfTrainer SignalLifecycle extension
"""

import datetime
import pathlib
import uuid
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from taikry.api.app import app
from taikry.database.session import init_db, SessionLocal
from taikry.database.models import (
    AgentOpinion,
    PriceAlert,
    SignalLifecycleModel,
    TelegramLink,
    User,
    UserSession,
)
from taikry.indicators.smt_silver_bullet import (
    analyze_smt_and_silver_bullet,
    detect_silver_bullet_setup,
    detect_smt_divergence,
    get_silver_bullet_timing,
)
from taikry.trading.backtester import BacktestEngine
from taikry.trading.performance_analytics import grade_active_signals_realtime
from taikry.v6.auto_learning import AutoLearningEngine
from taikry.v6.concepts.detector import V6ConceptsCoordinator
from taikry.v6.models import V6MarketRegime
from taikry.v6.trade_levels import TradeLevelsEngine


def _make_ohlc_series(closes, start_utc=None, spread=1.0, step_minutes=15):
    if start_utc is None:
        start_utc = datetime.datetime(2026, 6, 1, 10, 0, tzinfo=datetime.timezone.utc)
    rows = []
    for idx, c in enumerate(closes):
        prev = closes[idx - 1] if idx > 0 else c - 0.5
        ts = start_utc + datetime.timedelta(minutes=idx * step_minutes)
        hi = max(prev, c) + spread
        lo = min(prev, c) - spread
        rows.append({
            "timestamp": ts,
            "open": float(prev),
            "high": float(hi),
            "low": float(lo),
            "close": float(c),
            "volume": 1000.0 + idx * 10,
        })
    return pd.DataFrame(rows)


def _make_bullish_sb_and_smt_frames():
    """
    Constructs realistic primary + peer candles where:
    - Primary sweeps down to a Lower Low (swing low 1 = 2710, swing low 2 = 2700),
      followed by a strong bullish displacement creating an unmitigated Bullish FVG.
    - Peer holds a Higher Low at the exact synchronized timestamp (swing low 1 = 30.00, swing low 2 = 30.80).
    """
    start = datetime.datetime(2026, 6, 1, 10, 0, tzinfo=datetime.timezone.utc)
    # 30 bars @ 15m -> ends at 17:15 UTC = 13:15 EDT (customizable check_time for tests)
    p_rows = []
    c_rows = []
    # Base structure: bar 6 swing low = 2710 / peer = 30.00; bounce to bar 13; sweep low at bar 20 = 2700 / peer = 30.80
    p_closes = [
        2732, 2728, 2724, 2720, 2716, 2713, 2711, 2715, 2719, 2723,
        2726, 2728, 2725, 2721, 2717, 2713, 2709, 2705, 2702, 2701,
        2704, 2710, 2718, 2727, 2735, 2738, 2740, 2742, 2744, 2746,
    ]
    c_closes = [
        31.2, 31.0, 30.8, 30.6, 30.4, 30.2, 30.05, 30.25, 30.45, 30.7,
        30.9, 31.1, 31.2, 31.15, 31.05, 30.98, 30.92, 30.88, 30.85, 30.82,
        30.95, 31.15, 31.40, 31.65, 31.85, 31.95, 32.05, 32.15, 32.25, 32.35,
    ]
    for i in range(len(p_closes)):
        ts = start + datetime.timedelta(minutes=15 * i)
        po = p_closes[i - 1] if i > 0 else p_closes[0] + 1
        pc = p_closes[i]
        ph = max(po, pc) + 0.6
        pl = min(po, pc) - 0.6
        # Carve exact swings & bullish sweep + displacement FVG between bar 19 and bar 24
        if i == 6:
            pl = 2710.0
        elif i == 19:
            # Wick sweeps bar 6 low (2710.0) down to 2700.0 and closes back above 2711.5 (SSL sweep)
            pl = 2700.0
            pc = 2711.5
        elif i == 20:
            po, pc, pl, ph = 2711.5, 2712.5, 2710.8, 2713.0
        elif i == 21:
            # FVG gap candle c0 high capped at 2713.2
            po, pc, pl, ph = 2712.5, 2713.0, 2712.0, 2713.2
        elif i == 22:
            # Strong displacement impulse candle above prior highs
            po, pc, pl, ph = 2713.0, 2731.0, 2712.9, 2732.0
        elif i >= 23:
            # Stay cleanly above 2720.0 so FVG [2713.2 .. 2720.0] remains UNMITIGATED!
            po = max(p_closes[i - 1], 2724.0)
            pc = max(p_closes[i], 2726.0)
            pl = max(pl, 2720.0)
            ph = max(po, pc) + 0.8

        p_rows.append({"timestamp": ts, "open": po, "high": ph, "low": pl, "close": pc, "volume": 1200})

        co = c_closes[i - 1] if i > 0 else c_closes[0] + 0.05
        cc = c_closes[i]
        ch = max(co, cc) + 0.04
        cl = min(co, cc) - 0.04
        if i == 6:
            cl = 30.00
        elif i == 19:
            cl = 30.80
        c_rows.append({"timestamp": ts, "open": co, "high": ch, "low": cl, "close": cc, "volume": 900})

    p_df = pd.DataFrame(p_rows)
    c_df = pd.DataFrame(c_rows)
    p_df.attrs["source"] = "TEST_VERIFIED"
    c_df.attrs["source"] = "TEST_VERIFIED"
    return p_df, c_df


# -----------------------------------------------------------------------------
# PHASE 2: DST-AWARE SILVER BULLET + SMT DIVERGENCE + V6 STRATEGY #15
# -----------------------------------------------------------------------------

def test_dst_aware_silver_bullet_windows():
    # Winter EST (UTC-5): 03:30 NY = 08:30 UTC, 10:15 NY = 15:15 UTC, 14:20 NY = 19:20 UTC
    winter_london = get_silver_bullet_timing(datetime.datetime(2026, 1, 15, 8, 30, tzinfo=datetime.timezone.utc))
    winter_ny_am = get_silver_bullet_timing(datetime.datetime(2026, 1, 15, 15, 15, tzinfo=datetime.timezone.utc))
    winter_ny_pm = get_silver_bullet_timing(datetime.datetime(2026, 1, 15, 19, 20, tzinfo=datetime.timezone.utc))
    assert winter_london["is_silver_bullet"] is True and winter_london["active_window_id"] == "LONDON_SB"
    assert winter_london["is_dst"] is False
    assert winter_ny_am["is_silver_bullet"] is True and winter_ny_am["active_window_id"] == "NY_AM_SB"
    assert winter_ny_pm["is_silver_bullet"] is True and winter_ny_pm["active_window_id"] == "NY_PM_SB"

    # Summer EDT (UTC-4): 03:30 NY = 07:30 UTC, 10:15 NY = 14:15 UTC, 14:20 NY = 18:20 UTC
    summer_london = get_silver_bullet_timing(datetime.datetime(2026, 6, 15, 7, 30, tzinfo=datetime.timezone.utc))
    summer_ny_am = get_silver_bullet_timing(datetime.datetime(2026, 6, 15, 14, 15, tzinfo=datetime.timezone.utc))
    summer_ny_pm = get_silver_bullet_timing(datetime.datetime(2026, 6, 15, 18, 20, tzinfo=datetime.timezone.utc))
    assert summer_london["is_silver_bullet"] is True and summer_london["active_window_id"] == "LONDON_SB"
    assert summer_london["is_dst"] is True
    assert summer_ny_am["is_silver_bullet"] is True and summer_ny_am["active_window_id"] == "NY_AM_SB"
    assert summer_ny_pm["is_silver_bullet"] is True and summer_ny_pm["active_window_id"] == "NY_PM_SB"

    # Outside any Silver Bullet window (12:30 NY lunch = 16:30 UTC in June)
    off_win = get_silver_bullet_timing(datetime.datetime(2026, 6, 15, 16, 30, tzinfo=datetime.timezone.utc))
    assert off_win["is_silver_bullet"] is False
    assert off_win["active_window_id"] is None


def test_smt_divergence_positive_inverse_and_unavailable():
    p_df, c_df = _make_bullish_sb_and_smt_frames()

    # 1. Bullish Positive SMT (XAUUSD LL vs XAGUSD HL)
    res = detect_smt_divergence("XAUUSD", p_df, c_df, peer_symbol="XAGUSD", correlation_mode="POSITIVE")
    assert res["status"] == "DETECTED"
    assert res["detected"] is True
    assert res["direction"] == "BULLISH"
    assert res["chart_overlay"]["type"] == "smt_divergence"
    assert res["chart_overlay"]["swing1_ts"] is not None

    # 2. Bearish Positive SMT (Invert highs cleanly)
    bear_p = p_df.copy()
    bear_c = c_df.copy()
    for col in ("open", "high", "low", "close"):
        bear_p[col] = 5500.0 - p_df[col]
        bear_c[col] = 65.0 - c_df[col]
    # Swap high/low columns after reflection
    bear_p[["high", "low"]] = bear_p[["low", "high"]]
    bear_c[["high", "low"]] = bear_c[["low", "high"]]
    res_bear = detect_smt_divergence("EURUSD", bear_p, bear_c, peer_symbol="GBPUSD", correlation_mode="POSITIVE")
    assert res_bear["status"] == "DETECTED"
    assert res_bear["direction"] == "BEARISH"

    # 3. Inverse Correlation Bullish SMT (XAUUSD LL while inverted peer DXY prints Lower High)
    res_inv = detect_smt_divergence("XAUUSD", p_df, bear_c, peer_symbol="DXY", correlation_mode="INVERSE")
    assert res_inv["status"] == "DETECTED"
    assert res_inv["direction"] == "BULLISH"

    # 4. Symmetric swings => NO SMT
    sym_peer = p_df.copy()
    for col in ("open", "high", "low", "close"):
        sym_peer[col] = p_df[col] * 0.011
    res_sym = detect_smt_divergence("XAUUSD", p_df, sym_peer, peer_symbol="XAGUSD", correlation_mode="POSITIVE")
    assert res_sym["status"] == "NONE"
    assert res_sym["detected"] is False

    # 5. Missing / synthetic peer => honest PEER_UNAVAILABLE (zero fabrication)
    res_missing = detect_smt_divergence("XAUUSD", p_df, None, peer_symbol="XAGUSD")
    assert res_missing["status"] == "PEER_UNAVAILABLE"
    assert res_missing["detected"] is False

    synth_peer = c_df.copy()
    synth_peer.attrs["source"] = "SYNTHETIC_DEMO"
    res_synth = detect_smt_divergence("XAUUSD", p_df, synth_peer, peer_symbol="XAGUSD")
    assert res_synth["status"] == "PEER_UNAVAILABLE"


def test_silver_bullet_setup_and_unicorn_confluence_plus_v6_detector():
    p_df, c_df = _make_bullish_sb_and_smt_frames()
    ny_am_live = datetime.datetime(2026, 6, 15, 14, 20, tzinfo=datetime.timezone.utc)  # 10:20 EDT

    sb = detect_silver_bullet_setup(p_df, check_time=ny_am_live)
    assert sb["setup_formed"] is True
    assert sb["setup_ready"] is True
    assert sb["direction"] == "BULLISH"
    assert sb["stop_loss"] < sb["ce_50"] < sb["tp1"] < sb["tp2"] < sb["tp3"]

    combo = analyze_smt_and_silver_bullet(
        "XAUUSD", p_df, peer_df=c_df, peer_symbol="XAGUSD", correlation_mode="POSITIVE", check_time=ny_am_live
    )
    assert combo["unicorn_confluence"] is True
    assert combo["unicorn_direction"] == "BULLISH"
    assert combo["unicorn_grade"] == "A+"

    # V6 Concepts Coordinator detects liq_smt_bullish & sess_silver_bullet_setup
    det = V6ConceptsCoordinator()
    concepts = det.detect_all(
        p_df, timeframe="M15", symbol="XAUUSD", peer_df=c_df, peer_symbol="XAGUSD", correlation_mode="POSITIVE", check_time=ny_am_live
    )
    c_ids = {c.concept_id for c in concepts if c.detected}
    assert "liq_smt_bullish" in c_ids
    assert "sess_silver_bullet_setup" in c_ids
    assert "sess_smt_silver_bullet_unicorn" in c_ids

    # V6 TradeLevels monotonically orders BUY TP1 < TP2 < TP3 for SMT_SILVER_BULLET
    lvl_engine = TradeLevelsEngine()
    plan = lvl_engine.calculate_levels(
        symbol="XAUUSD",
        direction="BUY",
        strategy_id="SMT_SILVER_BULLET",
        regime=V6MarketRegime.TREND_BULLISH_STRONG,
        df=p_df,
        concepts=concepts,
    )
    assert plan.stop_loss < plan.entry_price < plan.tp1 < plan.tp2 < plan.tp3

    # V6 AutoStrategySelector promotes SMT_SILVER_BULLET when Unicorn/SB concepts align
    from taikry.v6.strategies.selector import v6_strategy_selector
    from taikry.v6.regime import v6_regime_engine
    reg = v6_regime_engine.analyze_regime("XAUUSD", p_df, timeframe="M15", news_context={"is_blackout": False})
    if reg.regime not in (V6MarketRegime.UNCERTAIN, V6MarketRegime.NEWS_VOLATILITY):
        sel = v6_strategy_selector.select_strategy("XAUUSD", reg, concepts)
        assert sel.top_strategy is not None
        assert sel.top_strategy.strategy_id == "SMT_SILVER_BULLET"


# -----------------------------------------------------------------------------
# PHASE 1: PRICE ALERTS DB + REALTIME GRADING + TELEGRAM DISPATCH + JS CONTRACT
# -----------------------------------------------------------------------------

def test_price_alerts_crud_realtime_trigger_and_telegram(monkeypatch):
    init_db()
    client = TestClient(app)

    # Unauthenticated access is blocked cleanly
    unauth = client.get("/api/v1/me/price-alerts")
    assert unauth.status_code == 401

    db = SessionLocal()
    sent_messages = []
    try:
        uid = uuid.uuid4().hex[:8]
        user = User(
            email=f"alert_user_{uid}@zyrox.test",
            hashed_password="hashed_pw_value",
            salt="test_salt_1234",
            full_name=f"Alert Tester {uid}",
            is_verified=True,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        token = f"zyrox_test_session_{uid}_{uuid.uuid4().hex[:12]}"
        sess = UserSession(
            user_id=user.id,
            token_hash=__import__("hashlib").sha256(token.encode()).hexdigest(),
            expires_at=datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=4),
        )
        link = TelegramLink(
            user_id=user.id,
            telegram_chat_id="987654321",
            telegram_username="alert_tester",
            is_linked=True,
        )
        db.add(sess)
        db.add(link)
        db.commit()

        import taikry.notifications.telegram_service as tg_mod
        monkeypatch.setattr(tg_mod.telegram_service, "enabled", True)
        monkeypatch.setattr(tg_mod.telegram_service, "token", "dummy_bot_token")
        monkeypatch.setattr(
            tg_mod.telegram_service,
            "send_message",
            lambda msg, chat_id=None, **kw: sent_messages.append((chat_id, msg)) or True,
        )

        # Create an ABOVE alert for XAUUSD @ 2760.0
        client.cookies.set("zyrox_session", token)
        create_res = client.post(
            "/api/v1/me/price-alerts",
            json={
                "symbol": "XAUUSD",
                "condition": "ABOVE",
                "target_price": 2760.0,
                "note": "Sweep BSL breakout",
                "notify_telegram": True,
            },
        )
        assert create_res.status_code == 200
        alert_id = create_res.json()["alert"]["id"]

        # Trigger via real-time grading pass
        grade_res = grade_active_signals_realtime(cached_prices={"XAUUSD": 2762.5}, fetch_missing=False)
        assert grade_res["price_alert_events"] >= 1
        assert len(sent_messages) == 1
        assert sent_messages[0][0] == "987654321"
        assert "XAUUSD" in sent_messages[0][1]

        # GET returns unacknowledged_triggered alert, then ACK marks it seen
        list_res = client.get("/api/v1/me/price-alerts?status=TRIGGERED")
        assert list_res.status_code == 200
        body = list_res.json()
        assert any(a["id"] == alert_id for a in body["unacknowledged_triggered"])

        ack_res = client.post("/api/v1/me/price-alerts/ack", json={"alert_ids": [alert_id]})
        assert ack_res.status_code == 200
        assert ack_res.json()["acknowledged_count"] >= 1

        # DELETE cleans up alert
        del_res = client.delete(f"/api/v1/me/price-alerts/{alert_id}")
        assert del_res.status_code == 200
    finally:
        # Cleanup test rows
        db.query(PriceAlert).delete()
        db.query(TelegramLink).delete()
        db.query(UserSession).delete()
        db.query(User).filter(User.email.like("alert_user_%")).delete()
        db.commit()
        db.close()


def test_chart_js_and_app_js_feature_contracts():
    chart_js = pathlib.Path("taikry/web/chart.js").read_text(encoding="utf-8")
    app_js = pathlib.Path("taikry/web/app.js").read_text(encoding="utf-8")
    for required in ("addCustomOverlay(", "removeCustomOverlay(", "clearCustomOverlays(", "smc_silver_bullet", "smc_smt"):
        assert required in chart_js, f"Missing {required} in chart.js"
    for required in ("hydrateSavedTerminalPreferences()", "getTradingViewSymbol(", "submitCreatePriceAlert", "/api/v1/me/price-alerts"):
        assert required in app_js, f"Missing {required} in app.js"


# -----------------------------------------------------------------------------
# PHASE 3: MULTI-STRATEGY BACKTESTER + V6 AUTO-LEARNING PERSISTENCE + SELFTRAINER
# -----------------------------------------------------------------------------

def test_multi_strategy_backtester_and_auto_learning_persistence():
    init_db()
    # 90-bar trending/swinging OHLC series for backtester strategies
    x = np.linspace(0, 6 * np.pi, 90)
    closes = [2700.0 + i * 0.4 + 6.0 * np.sin(x[i]) for i in range(90)]
    df = _make_ohlc_series(closes)

    engine = BacktestEngine()
    for strat in ("TECHNICAL_EMA_RSI", "ICT_SMC_FVG", "SILVER_BULLET"):
        res = engine.run_backtest(symbol="XAUUSD", timeframe="M15", candles_df=df, strategy=strat)
        assert res["status"] == "COMPLETED"
        assert res["strategy"] == strat
        assert "win_rate_percent" in res
        assert "total_trades" in res

    # V6 AutoLearning persists outcomes across fresh instance initialization
    e1 = AutoLearningEngine()
    e1.record_outcome("SMT_SILVER_BULLET", "sess_silver_bullet_setup", "XAUUSD", "M15", "TREND_BULLISH_STRONG", "WIN", 2.4, mode="BACKTEST")
    e2 = AutoLearningEngine()
    summary = e2.get_performance_summary("SMT_SILVER_BULLET", mode="BACKTEST")
    assert summary["sample_count"] >= 1
    assert summary["win_rate_pct"] >= 0.0


def test_self_trainer_evaluates_lifecycle_plus_agent_opinions():
    init_db()
    from taikry.learning.self_trainer import AgentSelfTrainer

    db = SessionLocal()
    sig_id = f"LC_TEST_{uuid.uuid4().hex[:8]}"
    now_dt = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    try:
        lc = SignalLifecycleModel(
            signal_id=sig_id,
            symbol="SOLUSDT",
            timeframe="M15",
            direction="BUY",
            current_state="TARGET_HIT",
            entry_price=150.0,
            stop_loss=145.0,
            take_profit_1=160.0,
            state_history=[{"from": "ACTIVE", "to": "TARGET_HIT"}],
            created_at=now_dt,
        )
        op = AgentOpinion(
            symbol="SOLUSDT",
            agent_id="ict_smc",
            agent_name="ICT/SMC",
            bias="BULLISH",
            confidence=84,
            setup_eligible=True,
            rationale="Bullish SMT + Silver Bullet FVG",
            timestamp_utc=now_dt,
        )
        db.add(lc)
        db.add(op)
        db.commit()

        trainer = AgentSelfTrainer()
        observed = trainer.evaluate_empirical_contributions("SOLUSDT")
        assert observed["ict_smc_analyst"]["win_count"] >= 1
        assert observed["ict_smc_analyst"]["total_evaluations"] >= 1
    finally:
        db.query(AgentOpinion).filter(AgentOpinion.symbol == "SOLUSDT").delete()
        db.query(SignalLifecycleModel).filter(SignalLifecycleModel.signal_id == sig_id).delete()
        db.commit()
        db.close()


def test_v6_best_setup_news_blackout_and_realtime_prices_partial_failure(monkeypatch):
    """
    Regression tests for two issues caught during live Chrome verification:
    1. POST /api/v6/best-setup must not raise AttributeError when NewsRiskAssessment.is_blackout is True.
    2. GET /api/v1/realtime-prices must not raise TypeError when one symbol fails to fetch a price.
    """
    from unittest.mock import patch
    from taikry.risk.models import NewsRiskAssessment

    client = TestClient(app)

    # 1. Simulate active news blackout during /api/v6/best-setup
    blackout = NewsRiskAssessment(
        news_status="BLACKOUT_ACTIVE",
        event_name="Non-Farm Payrolls (NFP)",
        currency="USD",
        impact_level="HIGH",
        minutes_until_event=5.0,
        is_blackout=True,
    )
    assert "Non-Farm Payrolls" in blackout.event_summary

    with patch("taikry.v6.service.news_risk_engine.evaluate_news_risk", return_value=blackout), patch(
        "taikry.v6.regime.news_risk_engine.evaluate_news_risk", return_value=blackout
    ):
        res_v6 = client.post("/api/v6/best-setup", json={"symbol": "XAUUSD", "timeframe": "M15"})
        assert res_v6.status_code == 200
        body_v6 = res_v6.json()
        assert body_v6["risk_manager"]["decision"] == "REJECTED"

    # 2. Simulate partial failure inside /api/v1/realtime-prices
    import taikry.api.routes as routes_mod
    routes_mod._PRICE_CACHE.clear()
    with patch("taikry.api.routes.market_data_engine.get_verified_price", side_effect=RuntimeError("feed timeout")):
        res_px = client.get("/api/v1/realtime-prices?symbols=XAUUSD,BTCUSDT")
        assert res_px.status_code == 200

