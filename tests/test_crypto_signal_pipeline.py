"""
Regression test suite for ZYROX AI Crypto Analysis, Signal, Risk, V6, and Execution fixes.
"""
import datetime
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from taikry.config import (
    CRYPTO_ROUNDTRIP_FEE_RATE,
    WATCHLIST,
    compute_commission_per_unit,
    compute_position_sizing,
    get_price_decimals,
    get_symbol_config,
    is_crypto_symbol,
)
from taikry.data import providers
from taikry.data.validator import is_market_open
from taikry.agents import consensus_engine as consensus_module
from taikry.agents.consensus_engine import AIConsensusEngine
from taikry.agents.data_quality_agent import data_quality_agent
from taikry.agents.execution_simulation_agent import execution_simulation_agent
from taikry.agents.orderflow_sentiment_analyst import orderflow_sentiment_agent
from taikry.agents.registry import agent_registry
from taikry.database.models import PaperTrade
from taikry.database.session import SessionLocal
from taikry.indicators.smt_silver_bullet import get_smt_peer_specs
from taikry.learning.self_trainer import agent_self_trainer
from taikry.risk.models import (
    NewsRiskAssessment,
    PortfolioExposureSummary,
    RiskDecision,
    SignalQualityBreakdown,
)
from taikry.risk.service import risk_intelligence_service
from taikry.trading.backtester import BacktestEngine
from taikry.trading.paper_trading import paper_trading_engine
from taikry.trading.risk_reward_gate import validate_signal_risk_reward
from taikry.v6.models import ConceptDetectionResult, ConceptCategory, V6MarketRegime
from taikry.v6.scanner import v6_scanner
from taikry.v6.trade_levels import v6_trade_levels_engine


def _make_ohlcv(start_price: float = 0.0467, periods: int = 80, trend_step: float = 0.0001) -> pd.DataFrame:
    now = datetime.datetime.now(datetime.timezone.utc)
    timestamps = [now - datetime.timedelta(minutes=15 * (periods - i)) for i in range(periods)]
    closes = [start_price + (i * trend_step) for i in range(periods)]
    opens = [c - (trend_step * 0.5) for c in closes]
    spread_w = max(abs(start_price) * 0.004, 1e-8)
    highs = [max(o, c) + spread_w for o, c in zip(opens, closes)]
    lows = [min(o, c) - spread_w for o, c in zip(opens, closes)]
    vols = [1000.0 + (i * 25.0) for i in range(periods)]
    return pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": vols,
    })


def test_circuit_breaker_starts_healthy_and_binance_vision_failover(monkeypatch):
    breaker = providers.FeedCircuitBreaker()
    assert breaker.can_try_binance() is True
    assert breaker.binance_failing is False

    # Single failure should not trip breaker immediately (requires 3)
    breaker.record_failure("binance")
    assert breaker.can_try_binance() is True
    breaker.record_failure("binance")
    assert breaker.can_try_binance() is True
    breaker.record_failure("binance")
    assert breaker.binance_failing is True

    # BinanceDataProvider fails over across mirrors when first host times out
    called_urls = []

    class _Resp:
        def __init__(self, status_code, payload=None):
            self.status_code = status_code
            self._payload = payload or {}

        def json(self):
            return self._payload

    def _fake_get(url, params=None, timeout=None):
        called_urls.append(url)
        if "data-api.binance.vision" in url:
            raise TimeoutError("simulated primary mirror timeout")
        if "api.binance.com" in url:
            return _Resp(200, {"symbol": "DOGEUSDT", "bidPrice": "0.04673", "askPrice": "0.04674"})
        return _Resp(451, {})

    provider = providers.BinanceDataProvider()
    monkeypatch.setattr(providers.circuit_breaker, "can_try_binance", lambda: True)
    monkeypatch.setattr(providers.circuit_breaker, "record_success", lambda _name: None)
    monkeypatch.setattr(providers.circuit_breaker, "record_failure", lambda _name: None)
    monkeypatch.setattr(providers.requests, "get", _fake_get)

    quote = provider.get_latest_quote("DOGEUSDT")
    assert quote is not None
    assert quote["bid"] == pytest.approx(0.04673)
    assert quote["ask"] == pytest.approx(0.04674)
    assert any("data-api.binance.vision" in u for u in called_urls)
    assert any("api.binance.com" in u for u in called_urls)


def test_crypto_aliases_and_unlisted_pairs_resolve_24_7_with_full_precision():
    sunday_utc = datetime.datetime(2026, 12, 6, 12, 0, tzinfo=datetime.timezone.utc)

    for sym in ("BTCUSD", "ETHUSD", "SOLUSD", "DOGEUSD", "PEPEUSDT", "SHIBUSDT", "TONUSDT"):
        cfg = get_symbol_config(sym)
        assert cfg["category"] == "Crypto", f"{sym} should be Crypto"
        assert is_crypto_symbol(sym) is True
        assert cfg["binance_symbol"] is not None
        assert cfg["ticker_yahoo"].endswith("-USD")
        assert cfg["lot_size"] == 1
        open_now, _ = is_market_open(sym, check_time=sunday_utc)
        assert open_now is True, f"{sym} must remain open 24/7 on Sunday"

    # All watchlist cryptos must have normalized lot_size=1
    for item in WATCHLIST:
        if item.get("category") == "Crypto":
            assert item["lot_size"] == 1

    # Sub-cent precision preserved in build_quote_record
    now = datetime.datetime.now(datetime.timezone.utc)
    pepe_quote = providers.build_quote_record(
        symbol="PEPEUSDT",
        provider="Binance Spot",
        bid=0.00000811,
        ask=0.00000813,
        source_timestamp=now,
        source="BINANCE_SPOT",
    )
    assert pepe_quote["bid"] == pytest.approx(0.00000811)
    assert pepe_quote["ask"] == pytest.approx(0.00000813)
    assert pepe_quote["spread"] == pytest.approx(0.00000002)
    assert get_price_decimals("DOGEUSDT", 0.0467) >= 5


def test_execution_simulation_and_rr_gate_approve_altcoins_without_fake_floor():
    test_cases = [
        ("BTCUSDT", 45000.0, 44550.0, 45495.0, 0.10),
        ("SOLUSDT", 60.0, 59.4, 60.66, 0.01),
        ("XRPUSDT", 0.75, 0.7425, 0.75825, 0.0002),
        ("DOGEUSDT", 0.0467, 0.04623, 0.04722, 0.00001),
        ("ADAUSDT", 0.1244, 0.12316, 0.12576, 0.00005),
        ("SUIUSDT", 0.574, 0.56826, 0.58031, 0.0001),
        ("PEPEUSDT", 0.00000812, 0.00000796, 0.00000830, 0.00000001),
    ]
    for sym, entry, sl, tp1, spread in test_cases:
        res = execution_simulation_agent.simulate_execution(
            symbol=sym,
            direction="BUY",
            entry_price=entry,
            stop_loss=sl,
            take_profit_1=tp1,
            current_spread_points=spread,
            min_viable_rr=1.0,
        )
        assert res["is_execution_viable"] is True, f"{sym} failed: {res}"
        assert res["net_risk_reward"] >= 0.85

        rr = validate_signal_risk_reward(
            symbol=sym,
            direction="BUY",
            entry=entry,
            stop_loss=sl,
            take_profit_1=entry + (entry - sl) * 1.15,
            bid=entry - spread / 2.0,
            ask=entry + spread / 2.0,
            spread=spread,
        )
        assert rr.is_approved is True, f"{sym} rr gate failed: {rr}"
        assert rr.commission_per_unit == pytest.approx(entry * CRYPTO_ROUNDTRIP_FEE_RATE)

    # Preserve exact XAUUSD legacy commission per oz
    assert compute_commission_per_unit("XAUUSD", entry_price=2700.0, commission_per_lot=7.0, lot_size=100.0) == pytest.approx(0.07)

    # Sub-cent bad trade where friction > gross reward must NOT report fake positive $0.01 net reward
    bad_doge = execution_simulation_agent.simulate_execution(
        symbol="DOGEUSDT",
        direction="BUY",
        entry_price=0.0467,
        stop_loss=0.0460,
        take_profit_1=0.0468,
        current_spread_points=0.0005,
        min_viable_rr=1.0,
    )
    assert bad_doge["is_execution_viable"] is False
    assert bad_doge["net_risk_reward"] == 0.0


def test_consensus_neutral_abstention_allows_strong_directional_crypto_and_fails_closed(monkeypatch):
    df = _make_ohlcv(start_price=0.74, periods=40, trend_step=0.0002)
    snapshot = {tf: df for tf in ("W1", "D1", "H4", "H1", "M15", "M5")}
    now = datetime.datetime.now(datetime.timezone.utc)

    monkeypatch.setattr(consensus_module.market_data_engine, "get_multi_timeframe_candles", lambda *_args: snapshot)
    monkeypatch.setattr(consensus_module.market_data_engine, "get_verified_price", lambda _s: (0.748, "BINANCE_SPOT", now))
    monkeypatch.setattr(consensus_module, "validate_dataframe", lambda *_args, **_kwargs: {"valid": True, "reason": None})
    monkeypatch.setattr(consensus_module, "check_data_freshness", lambda *_args, **_kwargs: {"fresh": True, "age_seconds": 5})
    monkeypatch.setattr(agent_self_trainer, "get_current_agent_weights", lambda _s: {})
    monkeypatch.setattr(consensus_module, "translate_to_khmer", lambda _r: "Khmer summary")
    monkeypatch.setattr(consensus_module, "get_llm_status", lambda: {"status": "NOT_PROBED"})
    from taikry.data.economic_calendar import economic_calendar_provider
    monkeypatch.setattr(economic_calendar_provider, "check_news_blackout", lambda *_args, **_kwargs: {"is_blackout": False, "status": "CLEAR"})
    monkeypatch.setattr(consensus_module, "is_market_open", lambda _s: (True, "OPEN"), raising=False)

    class StubAdapter:
        def __init__(self, agent_id, result):
            self.metadata = SimpleNamespace(agent_id=agent_id)
            self.result = result

        def execute(self, *args, **kwargs):
            return dict(self.result)

    # Case 1: Core agents BULLISH (~78%), quant/ML abstain NEUTRAL -> should reach >= 68 and APPROVE
    reports = {
        "data_quality_agent": {"feed_status": "HEALTHY", "is_fresh": True, "spread_points": 0.0001, "bid_price": 0.74795, "ask_price": 0.74805},
        "technical_analyst": {"bias": "BULLISH", "confidence": 78, "key_price_levels": {"atr": 0.003}, "evidence": []},
        "ict_smc_analyst": {"bias": "BULLISH", "confidence": 76, "key_price_zones": {}, "evidence": []},
        "macro_analyst": {"bias": "BULLISH", "confidence": 74, "evidence": [], "high_impact_events": []},
        "orderflow_sentiment_analyst": {"bias": "BULLISH", "confidence": 76, "evidence": []},
        "fractal_mtf_analyst": {"overall_direction": "NEUTRAL", "confidence": 50, "trap_detected": False, "evidence": []},
        "regime_detection_agent": {"regime": "BULLISH_EXPANSION", "volatility_state": "NORMAL_LIQUIDITY", "evidence": []},
        "quantitative_research_agent": {"bias": "NEUTRAL", "mean_reversion_probability": 50, "evidence": []},
        "ml_forecast_agent": {"predicted_direction": "NEUTRAL", "confidence": 50, "evidence": []},
        "concept_recommender": {"status": "CONCEPT_QUALIFIED", "top_concept": {"concept_id": "test"}, "evidence": []},
        "risk_validator": {
            "decision": "APPROVE", "proposed_direction": "LONG", "entry_price": 0.748,
            "stop_loss": 0.740, "take_profit_1": 0.758, "take_profit_2": 0.766,
            "calculated_rr": "1:1.25", "reasons": [],
        },
        "counter_analysis_agent": {"critique_stance": "CHALLENGE_CLEARED", "fragility_score": 20},
        "portfolio_analysis_agent": {"is_approved": True, "projected_risk_pct": 0.5},
        "execution_simulation_agent": {"is_execution_viable": True, "net_risk_reward": 1.2},
    }
    adapters = {aid: StubAdapter(aid, res) for aid, res in reports.items()}
    monkeypatch.setattr(agent_registry, "get_adapter", lambda aid: adapters.get(aid))

    monkeypatch.setattr(
        risk_intelligence_service,
        "evaluate_trade_candidate",
        lambda **_kw: SimpleNamespace(
            decision=RiskDecision.APPROVED,
            calculated_rr="1:1.25",
            take_profit_3=0.774,
            veto_reasons=[],
            advisory_notes=[],
            sizing=SimpleNamespace(
                lot_size=500.0,
                risk_amount_usd=500.0,
                risk_percentage=0.5,
                stop_distance=0.008,
            ),
            model_dump=lambda: {"decision": "APPROVED"},
        ),
    )

    res = AIConsensusEngine().analyze_symbol("XRPUSDT", preferred_llm="quant", force_refresh=True, risk_mode="BALANCED")
    assert res["setup_status"] == "APPROVE"
    assert res["ai_score"] >= 68

    # Case 2: All NEUTRAL -> ai_score must be 0 and fail closed
    for k in ("technical_analyst", "ict_smc_analyst", "macro_analyst", "orderflow_sentiment_analyst"):
        reports[k]["bias"] = "NEUTRAL"
        reports[k]["confidence"] = 50
    reports["regime_detection_agent"]["regime"] = "SIDEWAYS_RANGING"
    adapters_neutral = {aid: StubAdapter(aid, res) for aid, res in reports.items()}
    monkeypatch.setattr(agent_registry, "get_adapter", lambda aid: adapters_neutral.get(aid))
    res_neutral = AIConsensusEngine().analyze_symbol("XRPUSDT", preferred_llm="quant", force_refresh=True, risk_mode="BALANCED")
    assert res_neutral["ai_score"] == 0
    assert res_neutral["setup_status"] != "APPROVE"


def test_v6_trade_levels_precision_and_v6_scanner_filters():
    df_doge = _make_ohlcv(start_price=0.0467, periods=60, trend_step=0.0001)
    swings = ConceptDetectionResult(
        concept_id="struct_swings",
        name="Swings",
        category=ConceptCategory.MARKET_STRUCTURE,
        detected=True,
        confidence=80,
        bias="BULLISH",
        levels={"swing_high": 0.0535, "swing_low": 0.0458},
    )
    plan_doge = v6_trade_levels_engine.calculate_levels(
        symbol="DOGEUSDT",
        direction="BUY",
        strategy_id="BREAKOUT_CONFIRMATION",
        regime=V6MarketRegime.TREND_BULLISH_STRONG,
        df=df_doge,
        concepts=[swings],
    )
    assert plan_doge.entry_price > 0.045
    assert plan_doge.stop_loss > 0.040, f"DOGE SL rounded corruptly to {plan_doge.stop_loss}"
    assert plan_doge.stop_loss < plan_doge.entry_price < plan_doge.tp1 < plan_doge.tp2 < plan_doge.tp3

    crypto_targets = v6_scanner.get_symbols_for_filter("CRYPTO")
    forex_targets = v6_scanner.get_symbols_for_filter("FOREX")
    xau_targets = v6_scanner.get_symbols_for_filter("XAUUSD")
    assert len(crypto_targets) >= 10
    assert all(item["category"] == "Crypto" for item in crypto_targets)
    assert len(forex_targets) > 0
    assert len(xau_targets) >= 2


def test_backtester_and_paper_trading_and_v3_risk_crypto_sizing(monkeypatch):
    # Backtest DOGEUSDT with winning/realistic moves must NOT lose $35/trade commission
    df_doge = _make_ohlcv(start_price=0.0467, periods=90, trend_step=0.00015)
    bt_engine = BacktestEngine()
    monkeypatch.setattr(
        bt_engine,
        "_evaluate_strategy_signal",
        lambda **_kw: {
            "signal": "BUY",
            "entry": float(_kw["curr_close"]),
            "sl": float(_kw["curr_close"]) * 0.99,
            "tp": float(_kw["curr_close"]) * 1.015,
            "sl_dist": float(_kw["curr_close"]) * 0.01,
        },
    )
    bt_res = bt_engine.run_backtest(
        symbol="DOGEUSDT",
        timeframe="M15",
        candles_df=df_doge,
        initial_balance=10000.0,
    )
    assert bt_res["total_trades"] > 0
    assert bt_res["net_profit"] > 0, f"Crypto backtest unexpectedly unprofitable due to fees: {bt_res}"

    # Crypto sizing on small account allows fractional BTCUSDT (< 0.01 BTC) and large DOGEUSDT coin count (> 10)
    btc_sizing = compute_position_sizing("BTCUSDT", risk_amount_usd=25.0, risk_distance=3000.0, entry_price=45000.0, account_equity=5000.0)
    assert btc_sizing["below_minimum"] is False
    assert btc_sizing["lots"] == pytest.approx(0.0083)

    doge_sizing = compute_position_sizing("DOGEUSDT", risk_amount_usd=25.0, risk_distance=0.0005, entry_price=0.0467, account_equity=5000.0)
    assert doge_sizing["below_minimum"] is False
    assert doge_sizing["lots"] == 50000.0
    assert doge_sizing["est_commission_usd"] == pytest.approx(0.93, abs=0.05)

    # Paper trading open_trade & place_limit_order charge realistic bps commission for DOGEUSDT
    test_uid = 999901
    with SessionLocal() as db:
        db.query(PaperTrade).filter(PaperTrade.user_id == test_uid).delete(synchronize_session=False)
        db.commit()

    created_ids = []
    try:
        open_res = paper_trading_engine.open_trade(
            symbol="DOGEUSDT",
            direction="BUY",
            entry_price=0.0467,
            stop_loss=0.0460,
            take_profit_1=0.0478,
            risk_percentage=0.5,
            user_id=test_uid,
        )
        assert open_res["success"] is True, open_res
        created_ids.append(open_res["trade_id"])
        assert open_res["lot_size"] > 100
        expected_open_comm = round(open_res["lot_size"] * open_res["entry_price"] * CRYPTO_ROUNDTRIP_FEE_RATE, 2)
        assert open_res["commission"] == pytest.approx(expected_open_comm, abs=0.05)

        limit_res = paper_trading_engine.place_limit_order(
            symbol="DOGEUSDT",
            order_type="BUY_LIMIT",
            limit_price=0.0465,
            stop_loss=0.0458,
            take_profit_1=0.0476,
            risk_percentage=0.5,
            user_id=test_uid,
        )
        assert limit_res["success"] is True, limit_res
        created_ids.append(limit_res["trade_id"])
        assert limit_res["lot_size"] > 100
        expected_limit_comm = round(limit_res["lot_size"] * limit_res["limit_price"] * CRYPTO_ROUNDTRIP_FEE_RATE, 2)

        with SessionLocal() as db:
            limit_row = db.query(PaperTrade).filter(PaperTrade.id == limit_res["trade_id"]).first()
            assert limit_row is not None
            assert limit_row.trade_log["commission_usd"] == pytest.approx(expected_limit_comm, abs=0.05)
    finally:
        if created_ids:
            with SessionLocal() as db:
                db.query(PaperTrade).filter(PaperTrade.id.in_(created_ids)).delete(synchronize_session=False)
                db.commit()

    # V3 Risk Service allows can_publish_telegram=True for high-score Crypto when portfolio & news are clear
    monkeypatch.setattr(
        risk_intelligence_service.portfolio_engine,
        "evaluate_portfolio",
        lambda **_kw: PortfolioExposureSummary(
            total_open_positions=0,
            total_allocated_risk_pct=0.0,
            max_portfolio_risk_pct=5.0,
            is_capacity_available=True,
            net_usd_exposure=0.0,
            net_crypto_exposure=0.5,
            net_metal_exposure=0.0,
            active_symbols=[],
            correlated_group_counts={},
            drawdown_pct=0.0,
            is_drawdown_limit_breached=False,
            daily_loss_pct=0.0,
            weekly_loss_pct=0.0,
            monthly_loss_pct=0.0,
            is_loss_limit_breached=False,
            warnings=[],
        ),
    )
    monkeypatch.setattr(
        risk_intelligence_service.news_engine,
        "evaluate_news_risk",
        lambda *_a, **_kw: NewsRiskAssessment(
            news_status="CLEAR",
            is_blackout=False,
            event_name=None,
            currency="USD",
            minutes_until_event=None,
        ),
    )
    monkeypatch.setattr(
        risk_intelligence_service.quality_scorer,
        "calculate_score",
        lambda **_kw: SignalQualityBreakdown(
            total_score=86,
            grade="A",
            classification="HIGH_PROBABILITY",
            trend_score=15,
            structure_score=15,
            momentum_score=11,
            volatility_score=10,
            entry_score=10,
            risk_reward_score=15,
            news_score=5,
            data_quality_score=5,
            explanation="Verified DOGEUSDT trend setup",
        ),
    )
    v3_crypto = risk_intelligence_service.evaluate_trade_candidate(
        symbol="DOGEUSDT",
        direction="BUY",
        entry_price=0.0467,
        stop_loss=0.0462,
        take_profit_1=0.0475,
        account_equity=5000.0,
        candle_df=df_doge,
        timeframe="M15",
        persist_log=False,
    )
    assert v3_crypto.decision == RiskDecision.APPROVED
    assert v3_crypto.can_publish_telegram is True
    assert v3_crypto.sizing.lot_size == 50000.0


def test_orderflow_precision_data_quality_and_smt_crypto_aliases(monkeypatch):
    df_doge = _make_ohlcv(start_price=0.0467, periods=30, trend_step=0.0001)
    of_res = orderflow_sentiment_agent.analyze(symbol="DOGEUSDT", df_m15=df_doge, verified_price=0.0496)
    assert of_res.liquidity_clusters["buy_side_pool"] != 0.05
    assert of_res.liquidity_clusters["sell_side_pool"] < 0.05

    # SMT aliases map Crypto *USD pairs to Crypto peers instead of EURUSD
    sol_peers = get_smt_peer_specs("SOLUSD")
    assert any(p["symbol"] in ("BTCUSDT", "ETHUSDT") for p in sol_peers)
    xrp_peers = get_smt_peer_specs("XRPUSD")
    assert any(p["symbol"] in ("BTCUSDT", "ETHUSDT") for p in xrp_peers)
    pepe_peers = get_smt_peer_specs("PEPEUSDT")
    assert pepe_peers[0]["symbol"] == "BTCUSDT"

    # Data quality preserves > 2 decimal divergence precision for sub-dollar crypto
    monkeypatch.setattr(
        providers.market_data_engine,
        "get_verified_quote",
        lambda _s: {
            "bid": 0.04671,
            "ask": 0.04673,
            "price": 0.04672,
            "spread": 0.00002,
            "source": "BINANCE_SPOT",
            "provider": "Binance Spot",
        },
    )
    dq = data_quality_agent.analyze(
        symbol="DOGEUSDT",
        timeframe="M15",
        market_snapshot={
            "verified_price": 0.04685,
            "price_source": "BINANCE_SPOT",
            "price_timestamp": datetime.datetime.now(datetime.timezone.utc),
            "multi_tf_data": {"M15": df_doge},
        },
    )
    assert dq["feed_status"] == "HEALTHY"
    assert dq["quote_divergence_points"] == pytest.approx(0.00013)


def test_calculate_lots_route_supports_crypto_usd_aliases():
    from fastapi.testclient import TestClient
    from taikry.api.app import app

    client = TestClient(app)
    res_sol = client.post(
        "/api/v1/trade/calculate-lots",
        json={
            "symbol": "SOLUSD",
            "direction": "BUY",
            "entry_price": 60.0,
            "stop_loss": 58.5,
            "take_profit_1": 63.0,
            "balance": 10000.0,
            "risk_percentage": 1.0,
        },
    )
    assert res_sol.status_code == 200
    body = res_sol.json()
    assert body["status"] == "SUCCESS"
    assert body["units_label"] == "Coins"
    assert "SOL" in body["calculated_lot_size"]


def test_sub_dollar_pepe_consensus_precision_and_xauusd_orderbook_smc(monkeypatch):
    from taikry.api.market_routes import _build_l2_orderbook_levels

    # XAUUSD must stay on SMC_LIQUIDITY_PROFILE even when Binance circuit breaker is healthy
    df_xau = _make_ohlcv(start_price=2650.0, periods=40, trend_step=0.5)
    monkeypatch.setattr(providers.circuit_breaker, "can_try_binance", lambda: True)
    ob_xau = _build_l2_orderbook_levels(
        "XAUUSD",
        df_xau["open"].tolist(),
        df_xau["high"].tolist(),
        df_xau["low"].tolist(),
        df_xau["close"].tolist(),
        df_xau["volume"].tolist(),
        2,
    )
    assert ob_xau["depth_source"] == "SMC_LIQUIDITY_PROFILE"

    # Sub-$0.0001 PEPEUSDT must not get rounded to 0.0 inside consensus_engine
    df_pepe = _make_ohlcv(start_price=0.00000320, periods=40, trend_step=0.00000001)
    snapshot = {tf: df_pepe for tf in ("W1", "D1", "H4", "H1", "M15", "M5")}
    now = datetime.datetime.now(datetime.timezone.utc)
    monkeypatch.setattr(consensus_module.market_data_engine, "get_multi_timeframe_candles", lambda *_args: snapshot)
    monkeypatch.setattr(consensus_module.market_data_engine, "get_verified_price", lambda _s: (0.00000322, "BINANCE_SPOT", now))
    monkeypatch.setattr(consensus_module, "validate_dataframe", lambda *_args, **_kwargs: {"valid": True, "reason": None})
    monkeypatch.setattr(consensus_module, "check_data_freshness", lambda *_args, **_kwargs: {"fresh": True, "age_seconds": 5})

    res_pepe = AIConsensusEngine().analyze_symbol("PEPEUSDT", preferred_llm="quant", force_refresh=True)
    assert res_pepe["verified_price"] == pytest.approx(0.00000322)
    assert res_pepe["verified_price"] > 0
    assert res_pepe.get("market_bias") != "NO TRADE" or "Data unavailable" not in str(res_pepe.get("error", ""))


def test_oanda_weekend_stale_crypto_bypass_and_kraken_l2_fallback(monkeypatch):
    from taikry.api.market_routes import _build_l2_orderbook_levels
    import requests as _requests

    # 1. BTCUSDT must prioritize 24/7 Binance/Yahoo over stale Friday OANDA candles
    stale_time = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=40)
    stale_oanda_df = _make_ohlcv(start_price=47000.0, periods=20, trend_step=1.0)
    stale_oanda_df["timestamp"] = [stale_time - datetime.timedelta(minutes=15 * i) for i in range(20)]
    stale_oanda_df["source"] = "oanda_v20:BTC_USD"

    fresh_yahoo_df = _make_ohlcv(start_price=47500.0, periods=20, trend_step=2.0)
    fresh_yahoo_df["source"] = "yahoo_finance:BTC-USD"

    engine = providers.MultiProviderMarketData()
    class _StaleOanda:
        configured = True
        def fetch_ohlcv(self, *_a, **_kw):
            return stale_oanda_df
        def get_latest_quote(self, *_a, **_kw):
            return {"price": 47000.0, "bid": 46995.0, "ask": 47005.0, "timestamp": stale_time, "source": "OANDA_V20"}

    engine.oanda = _StaleOanda()
    monkeypatch.setattr(providers.mt5_receiver, "get_candles", lambda *_a, **_kw: pd.DataFrame())
    monkeypatch.setattr(providers.circuit_breaker, "can_try_binance", lambda: False)
    monkeypatch.setattr(providers.circuit_breaker, "can_try_yahoo", lambda: True)
    monkeypatch.setattr(engine.yahoo, "fetch_ohlcv", lambda *_a, **_kw: fresh_yahoo_df)

    btc_df = engine.get_candles("BTCUSDT", timeframe="M15", limit=20)
    assert btc_df.iloc[-1]["source"] == "yahoo_finance:BTC-USD"

    # 2. Crypto L2 Orderbook falls back to KRAKEN_L2_DEPTH when Binance fails
    monkeypatch.setattr(providers.circuit_breaker, "can_try_binance", lambda: True)

    class _MockResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    def _fake_requests_get(url, *args, **kwargs):
        if "api.kraken.com" in url:
            return _MockResp(
                200,
                {
                    "error": [],
                    "result": {
                        "XDGUSDT": {
                            "bids": [["0.04885", "1000.0"], ["0.04884", "500.0"]],
                            "asks": [["0.04887", "900.0"], ["0.04888", "400.0"]],
                        }
                    },
                },
            )
        raise ConnectionError("simulated binance geo-block")

    monkeypatch.setattr(_requests, "get", _fake_requests_get)
    df_doge = _make_ohlcv(start_price=0.04886, periods=30, trend_step=0.00001)
    ob = _build_l2_orderbook_levels(
        "DOGEUSDT",
        df_doge["open"].tolist(),
        df_doge["high"].tolist(),
        df_doge["low"].tolist(),
        df_doge["close"].tolist(),
        df_doge["volume"].tolist(),
        5,
    )
    assert ob["depth_source"] == "KRAKEN_L2_DEPTH"
    assert ob["best_bid"] == pytest.approx(0.04885)
    assert ob["best_ask"] == pytest.approx(0.04887)


def test_consensus_no_unbound_local_error_with_auto_llm(monkeypatch):
    df = _make_ohlcv(start_price=0.0488, periods=40, trend_step=0.00005)
    snapshot = {tf: df for tf in ("W1", "D1", "H4", "H1", "M15", "M5")}
    now = datetime.datetime.now(datetime.timezone.utc)
    monkeypatch.setattr(consensus_module.market_data_engine, "get_multi_timeframe_candles", lambda *_args: snapshot)
    monkeypatch.setattr(consensus_module.market_data_engine, "get_verified_price", lambda _s: (0.0490, "YAHOO_FALLBACK:DOGE-USD", now))
    monkeypatch.setattr(consensus_module, "validate_dataframe", lambda *_args, **_kwargs: {"valid": True, "reason": None})
    monkeypatch.setattr(consensus_module, "check_data_freshness", lambda *_args, **_kwargs: {"fresh": True, "age_seconds": 5})

    class _FakeLLM:
        def analyze(self, cfg, tf, metrics, preferred_provider=None):
            assert cfg["symbol"] == "DOGEUSDT"
            return {
                "smart_analysis": {"synthesis_summary_en": "OK", "synthesis_summary_kh": "ល្អ"},
                "_llm_meta": {"provider": "groq", "status": "SUCCESS"},
            }

    monkeypatch.setattr(consensus_module, "llm_orchestrator", _FakeLLM())
    res = AIConsensusEngine().analyze_symbol("DOGEUSDT", preferred_llm="auto", force_refresh=True)
    llm_meta = (res.get("smart_analysis") or {}).get("llm_meta") or {}
    assert llm_meta.get("error_type") != "UnboundLocalError"
    assert llm_meta.get("status") == "SUCCESS"


def test_market_explorer_pepe_deep_research_scenarios_and_chat_symbol_extract():
    from taikry.markets.registry import market_catalog, resolve_market_symbol
    from taikry.agents.deep_research_engine import deep_research_engine
    from taikry.ai.llm_client import _extract_explicit_symbol_from_query

    # 1. PEPEUSDT resolves dynamically in Market Explorer even without Binance exchangeInfo DB rows
    catalog_pepe = market_catalog(query="PEPEUSDT", asset_class="ALL", limit=20, discover=False)
    assert any(item["symbol"] == "PEPEUSDT" and item["asset_class"] == "CRYPTO" for item in catalog_pepe)
    resolved = resolve_market_symbol("PEPEUSDT")
    assert resolved is not None and resolved["symbol"] == "PEPEUSDT"

    # 2. Deep Research scenarios on sub-dollar SUIUSDT / DOGEUSDT preserve decimals and never turn negative
    df_sui = _make_ohlcv(start_price=0.59, periods=40, trend_step=0.0005)
    tech = deep_research_engine.run_agent_7_technical_smc("SUIUSDT", df_sui, 0.60)
    assert tech["atr_14"] > 0
    scen = deep_research_engine.run_agent_8_scenarios(0.60, {"atr_14": 0.0}, None, asset="SUIUSDT")
    assert scen["bullish_scenario"]["stop_loss"] > 0
    assert scen["bearish_scenario"]["target_1"] > 0
    assert scen["bearish_scenario"]["target_2"] > 0

    # 3. Chat extracts explicitly requested symbol over UI active terminal symbol
    assert _extract_explicit_symbol_from_query("Analyze DOGEUSDT", "SUIUSDT") == "DOGEUSDT"
    assert _extract_explicit_symbol_from_query("What do you think of Bitcoin setup?", "XAUUSD") == "BTCUSDT"
    assert _extract_explicit_symbol_from_query("hello", "SUIUSDT") == "SUIUSDT"


def test_frontend_js_syntax_check_after_precision_updates():
    import shutil
    import subprocess
    from pathlib import Path

    node_bin = shutil.which("node")
    root = Path(__file__).resolve().parents[1]
    if node_bin:
        for rel in ("taikry/web/app.js", "taikry/web/chart.js"):
            proc = subprocess.run([node_bin, "--check", str(root / rel)], capture_output=True, text=True, check=False)
            assert proc.returncode == 0, f"{rel} syntax error:\n{proc.stderr}"

    chart_js = (root / "taikry" / "web" / "chart.js").read_text(encoding="utf-8")
    app_js = (root / "taikry" / "web" / "app.js").read_text(encoding="utf-8")
    assert "CRYPTOCOM_L2_DEPTH" in chart_js
    assert "GATE_L2_DEPTH" in chart_js
    assert "KRAKEN_L2_DEPTH" in chart_js
    assert "resolvedSymbol" in app_js and "escapeHtml(resolvedSymbol)" in app_js


def test_singapore_exchange_l2_orderbook_fallbacks(monkeypatch):
    from taikry.api.market_routes import _build_l2_orderbook_levels
    import requests as _requests

    class _MockResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    df_doge = _make_ohlcv(start_price=0.04800, periods=30, trend_step=0.00001)
    monkeypatch.setattr(providers.circuit_breaker, "can_try_binance", lambda: True)

    # 1. Crypto.com L2 depth fallback when Binance fails
    def _fake_cryptocom(url, *args, **kwargs):
        if "api.crypto.com" in url:
            return _MockResp(
                200,
                {
                    "code": 0,
                    "result": {
                        "data": [
                            {
                                "bids": [["0.04796", "1525", "1"]],
                                "asks": [["0.04797", "1525", "1"]],
                            }
                        ]
                    },
                },
            )
        raise ConnectionError("simulated binance geo-block")

    monkeypatch.setattr(_requests, "get", _fake_cryptocom)
    ob_cdc = _build_l2_orderbook_levels(
        "DOGEUSDT",
        df_doge["open"].tolist(),
        df_doge["high"].tolist(),
        df_doge["low"].tolist(),
        df_doge["close"].tolist(),
        df_doge["volume"].tolist(),
        5,
    )
    assert ob_cdc["depth_source"] == "CRYPTOCOM_L2_DEPTH"
    assert ob_cdc["best_bid"] == pytest.approx(0.04796)
    assert ob_cdc["best_ask"] == pytest.approx(0.04797)

    # 2. Gate.io L2 depth fallback when both Binance and Crypto.com fail
    def _fake_gate(url, *args, **kwargs):
        if "api.gateio.ws" in url:
            return _MockResp(
                200,
                {
                    "bids": [["0.04792", "5000"]],
                    "asks": [["0.04794", "4200"]],
                },
            )
        raise ConnectionError("simulated upstream timeout")

    monkeypatch.setattr(_requests, "get", _fake_gate)
    ob_gate = _build_l2_orderbook_levels(
        "DOGEUSDT",
        df_doge["open"].tolist(),
        df_doge["high"].tolist(),
        df_doge["low"].tolist(),
        df_doge["close"].tolist(),
        df_doge["volume"].tolist(),
        5,
    )
    assert ob_gate["depth_source"] == "GATE_L2_DEPTH"
    assert ob_gate["best_bid"] == pytest.approx(0.04792)
    assert ob_gate["best_ask"] == pytest.approx(0.04794)


def test_realtime_journal_limit_fills_crypto_pnl_and_mobile_ui():
    from pathlib import Path

    # 1. PaperTradingEngine evaluate_pending_orders + update_open_trades preserve precision & bps fee
    uid = 999902
    with SessionLocal() as db:
        db.query(PaperTrade).filter(PaperTrade.user_id == uid).delete(synchronize_session=False)
        db.commit()

    created_id = None
    try:
        lim = paper_trading_engine.place_limit_order(
            symbol="DOGEUSDT",
            order_type="BUY_LIMIT",
            limit_price=0.04752,
            stop_loss=0.04680,
            take_profit_1=0.04850,
            risk_percentage=0.5,
            user_id=uid,
        )
        assert lim["success"] is True, lim
        created_id = lim["trade_id"]

        fills = paper_trading_engine.evaluate_pending_orders({"DOGEUSDT": 0.04750}, user_id=uid)
        assert any(ev["trade_id"] == created_id and ev["event"] == "FILLED" for ev in fills)
        assert fills[0]["fill_price"] == pytest.approx(0.04752)

        closures = paper_trading_engine.update_open_trades({"DOGEUSDT": 0.04860}, user_id=uid)
        assert any(ev["trade_id"] == created_id and ev["exit_reason"] == "HIT_TP1" for ev in closures)
        assert closures[0]["net_pnl"] > 0
    finally:
        if created_id is not None:
            with SessionLocal() as db:
                db.query(PaperTrade).filter(PaperTrade.id == created_id).delete(synchronize_session=False)
                db.commit()

    # 2. Frontend auto-refresh polling, crypto units/decimals, and mobile responsive header CSS
    root = Path(__file__).resolve().parents[1]
    app_js = (root / "taikry" / "web" / "app.js").read_text(encoding="utf-8")
    styles_css = (root / "taikry" / "web" / "styles.css").read_text(encoding="utf-8")
    engine_py = (root / "taikry" / "monitoring" / "engine.py").read_text(encoding="utf-8")

    assert "_journalAutoRefreshTimer" in app_js
    assert "_formatJournalPrice" in app_js
    assert "_isJournalCryptoSymbol" in app_js
    assert "evaluate_pending_orders" in engine_py
    assert "@media (max-width: 640px)" in styles_css and ".journal-modal-header" in styles_css
