"""
Regression & E2E Test Suite for Analysis Approval Gates and Risk Management 1:1 / 1:2 / 1:3 TP Ladder:
  1. RiskValidatorAgent calibrates TP1=1:1, TP2=1:2, TP3=1:3 from executable Bid/Ask entry & SL without spread-drift self-rejection.
  2. V3 RiskIntelligenceService isolates explicit risk_mode from stale BALANCED overrides and avoids over-blocking LOW_VOLATILITY / ADVISORY_APPROACHING.
  3. ExecutionSimulationAgent evaluates net R:R against configured TP1 target floor instead of hardcoded 1.80 while still rejecting excessive friction.
  4. AIConsensusEngine.analyze_symbol approves valid BALANCED / AGGRESSIVE setups with TP1=1:1, TP2=1:2, TP3=1:3 and APPROVED rr_validation.
  5. Paper trading & frontend Risk Floor / TP3 UI contracts align cleanly.
"""
import datetime
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from taikry.agents import consensus_engine as consensus_module
from taikry.agents.consensus_engine import AIConsensusEngine
from taikry.agents.execution_simulation_agent import execution_simulation_agent
from taikry.agents.registry import agent_registry
from taikry.agents import risk_validator as risk_validator_module
from taikry.agents.risk_validator import risk_validator_agent
from taikry.config import RISK_PROFILES, TP1_RISK_REWARD_RATIO, TP2_RISK_REWARD_RATIO, TP3_RISK_REWARD_RATIO
from taikry.database.models import PaperTrade
from taikry.database.session import SessionLocal, init_db
from taikry.learning.self_trainer import agent_self_trainer
from taikry.risk.models import MarketRegimeType, NewsRiskAssessment, RegimeClassificationResult, RiskDecision
from taikry.risk.service import risk_intelligence_service
from taikry.trading.paper_trading import paper_trading_engine


def _trending_candles(base: float = 2700.0, count: int = 80, step: float = 0.6) -> pd.DataFrame:
    now = datetime.datetime.now(datetime.timezone.utc)
    rows = []
    px = base
    for i in range(count):
        wave = float(np.sin(i / 5.0) * 0.4)
        open_p = px
        close_p = px + step + wave
        high_p = max(open_p, close_p) + 1.1
        low_p = min(open_p, close_p) - 0.9
        rows.append(
            {
                "timestamp": now - datetime.timedelta(minutes=15 * (count - i)),
                "open": round(open_p, 2),
                "high": round(high_p, 2),
                "low": round(low_p, 2),
                "close": round(close_p, 2),
                "volume": 1200.0 + i * 10.0,
            }
        )
        px = close_p
    return pd.DataFrame(rows)


@pytest.fixture(autouse=True)
def ensure_db():
    init_db()


def test_risk_validator_builds_1_2_3_ladder_without_spread_drift(monkeypatch):
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    monkeypatch.setattr(risk_validator_module, "is_market_open", lambda _s: (True, "OPEN"))
    monkeypatch.setattr(
        risk_validator_module,
        "check_data_freshness",
        lambda *_args, **_kwargs: {"fresh": True, "status": "LIVE_FRESH", "age_minutes": 0.1},
    )
    monkeypatch.setattr(
        risk_validator_module.economic_calendar_provider,
        "check_news_blackout",
        lambda *_args, **_kwargs: {"is_blackout": False, "status": "CLEAR"},
    )
    # Midpoint technical levels before Bid/Ask spread offset previously drifted R:R from 2.0 to 1.97 and self-rejected.
    agent1_buy = {
        "bias": "BULLISH",
        "confidence": 82,
        "setup_eligible": True,
        "multi_timeframe_alignment": {"D1": "BULLISH", "H4": "BULLISH", "H1": "BULLISH", "M15": "BULLISH"},
        "key_price_levels": {
            "suggested_entry": 2700.0,
            "suggested_stop_loss": 2690.0,
            "take_profit_1": 2720.0,
            "take_profit_2": 2730.0,
            "atr": 5.0,
        },
    }
    agent2_buy = {"bias": "BULLISH", "confidence": 80, "key_price_zones": {}}
    agent3_ok = {"bias": "BULLISH", "news_blackout": {"is_blackout": False, "status": "CLEAR"}}

    long_res = risk_validator_agent.validate(
        symbol="XAUUSD",
        verified_price=2700.0,
        price_timestamp=now_iso,
        agent1_report=agent1_buy,
        agent2_report=agent2_buy,
        agent3_report=agent3_ok,
        open_positions_count=0,
        bid_price=2699.80,
        ask_price=2700.20,
        spread_price=0.40,
        risk_mode="BALANCED",
    )
    assert long_res["decision"] == "APPROVE"
    assert long_res["entry_price"] == 2700.20
    assert long_res["stop_loss"] == 2690.00
    risk_long = long_res["entry_price"] - long_res["stop_loss"]  # 10.20
    assert long_res["take_profit_1"] == pytest.approx(round(2700.20 + risk_long * TP1_RISK_REWARD_RATIO, 2))
    assert long_res["take_profit_2"] == pytest.approx(round(2700.20 + risk_long * TP2_RISK_REWARD_RATIO, 2))
    assert long_res["take_profit_3"] == pytest.approx(round(2700.20 + risk_long * TP3_RISK_REWARD_RATIO, 2))
    assert long_res["stop_loss"] < long_res["entry_price"] < long_res["take_profit_1"] < long_res["take_profit_2"] < long_res["take_profit_3"]
    assert long_res["risk_reward_1"] == "1:1.00"
    assert long_res["risk_reward_2"] == "1:2.00"
    assert long_res["risk_reward_3"] == "1:3.00"

    # SHORT spread side (Bid entry)
    agent1_sell = {
        "bias": "BEARISH",
        "confidence": 82,
        "setup_eligible": True,
        "multi_timeframe_alignment": {"D1": "BEARISH", "H4": "BEARISH", "H1": "BEARISH", "M15": "BEARISH"},
        "key_price_levels": {"suggested_stop_loss": 2710.0, "atr": 5.0},
    }
    short_res = risk_validator_agent.validate(
        symbol="XAUUSD",
        verified_price=2700.0,
        price_timestamp=now_iso,
        agent1_report=agent1_sell,
        agent2_report={"bias": "BEARISH", "confidence": 80, "key_price_zones": {}},
        agent3_report={"bias": "BEARISH", "news_blackout": {"is_blackout": False, "status": "CLEAR"}},
        open_positions_count=0,
        bid_price=2699.80,
        ask_price=2700.20,
        spread_price=0.40,
        risk_mode="AGGRESSIVE",
    )
    assert short_res["decision"] == "APPROVE"
    assert short_res["entry_price"] == 2699.80
    assert short_res["stop_loss"] > short_res["entry_price"] > short_res["take_profit_1"] > short_res["take_profit_2"] > short_res["take_profit_3"]
    assert short_res["risk_reward_1"] == "1:1.00"
    assert short_res["risk_reward_2"] == "1:2.00"
    assert short_res["risk_reward_3"] == "1:3.00"

    # Explicit sub-1:1 candidate levels must still REJECT cleanly
    bad_res = risk_validator_agent.validate(
        symbol="XAUUSD",
        verified_price=2700.0,
        price_timestamp=now_iso,
        agent1_report=agent1_buy,
        agent2_report=agent2_buy,
        agent3_report=agent3_ok,
        open_positions_count=0,
        candidate_levels={"stop_loss": 2690.0, "take_profit_1": 2705.0},
    )
    assert bad_res["decision"] == "REJECT"


def test_risk_v3_profile_isolation_and_low_vol_advisory_approval(monkeypatch):
    fake_user_settings = {
        "risk_mode": "BALANCED",
        "risk_per_trade_percent": 0.5,
        "min_risk_reward_ratio": 2.0,
        "max_daily_loss_percent": 2.5,
        "max_weekly_loss_percent": 5.0,
        "max_monthly_loss_percent": 10.0,
        "max_drawdown_percent": 8.0,
        "max_simultaneous_positions": 3,
        "max_portfolio_risk_percent": 5.0,
        "max_correlated_positions": 2,
        "news_filter_mode": "STANDARD",
    }
    monkeypatch.setattr(risk_intelligence_service, "get_user_risk_settings", lambda _uid: dict(fake_user_settings))
    monkeypatch.setattr(
        risk_intelligence_service.regime_engine,
        "classify_regime",
        lambda *_args, **_kwargs: RegimeClassificationResult(
            regime=MarketRegimeType.LOW_VOLATILITY,
            volatility_state="LOW_VOLATILITY",
            hurst_exponent=0.52,
            adx_value=22.0,
            atr_14=4.5,
            bb_width_pct=1.2,
            evidence=["Quiet consolidation band"],
            is_confirmed=True,
            rationale="Confirmed low-volatility regime",
        ),
    )
    monkeypatch.setattr(
        risk_intelligence_service.news_engine,
        "evaluate_news_risk",
        lambda *_args, **_kwargs: NewsRiskAssessment(
            news_status="ADVISORY_APPROACHING",
            event_name="US ISM Services",
            impact_level="HIGH",
            minutes_until_event=50.0,
            is_blackout=False,
        ),
    )

    # Choosing AGGRESSIVE must not inherit saved BALANCED min_risk_reward_ratio=2.0
    res = risk_intelligence_service.evaluate_trade_candidate(
        symbol="XAUUSD",
        direction="BUY",
        entry_price=2700.0,
        stop_loss=2690.0,
        take_profit_1=2710.0,  # Exact 1:1.0
        risk_mode="AGGRESSIVE",
        persist_log=False,
    )
    assert res.min_required_rr == pytest.approx(RISK_PROFILES["AGGRESSIVE"]["min_risk_reward_ratio"])
    assert res.decision == RiskDecision.APPROVED_WITH_REDUCED_RISK
    assert res.can_execute_paper is True
    assert res.take_profit_1 == 2710.0
    assert res.take_profit_2 == 2720.0
    assert res.take_profit_3 == 2730.0
    assert res.rr_tp1 == pytest.approx(1.0)
    assert res.rr_tp2 == pytest.approx(2.0)
    assert res.rr_tp3 == pytest.approx(3.0)

    # High-impact active blackout must still REJECT unconditionally
    monkeypatch.setattr(
        risk_intelligence_service.news_engine,
        "evaluate_news_risk",
        lambda *_args, **_kwargs: NewsRiskAssessment(
            news_status="BLACKOUT_ACTIVE",
            event_name="FOMC Rate Decision",
            impact_level="HIGH",
            minutes_until_event=5.0,
            is_blackout=True,
        ),
    )
    blocked = risk_intelligence_service.evaluate_trade_candidate(
        symbol="XAUUSD",
        direction="BUY",
        entry_price=2700.0,
        stop_loss=2690.0,
        take_profit_1=2710.0,
        risk_mode="AGGRESSIVE",
        persist_log=False,
    )
    assert blocked.decision == RiskDecision.REJECTED
    assert blocked.can_execute_paper is False


def test_execution_simulation_supports_1_to_1_tp1_and_blocks_excessive_spread():
    viable = execution_simulation_agent.simulate_execution(
        symbol="XAUUSD",
        direction="BUY",
        entry_price=2700.0,
        stop_loss=2690.0,
        take_profit_1=2710.0,
        take_profit_2=2720.0,
        take_profit_3=2730.0,
        current_spread_points=0.25,
        min_viable_rr=1.0,
    )
    assert viable["is_execution_viable"] is True
    assert viable["net_risk_reward"] >= 0.85
    assert viable["net_risk_reward_tp2"] >= 1.5
    assert viable["net_risk_reward_tp3"] >= 2.0

    bad_spread = execution_simulation_agent.simulate_execution(
        symbol="XAUUSD",
        direction="BUY",
        entry_price=2700.0,
        stop_loss=2690.0,
        take_profit_1=2710.0,
        current_spread_points=5.5,
        min_viable_rr=1.0,
    )
    assert bad_spread["is_execution_viable"] is False


def test_consensus_engine_approves_with_tp_1_2_3_ladder_on_balanced_and_aggressive(monkeypatch):
    df = _trending_candles()
    snapshot = {tf: df for tf in ("W1", "D1", "H4", "H1", "M15", "M5")}
    now = datetime.datetime.now(datetime.timezone.utc)

    monkeypatch.setattr(consensus_module.market_data_engine, "get_multi_timeframe_candles", lambda *_args: snapshot)
    monkeypatch.setattr(consensus_module.market_data_engine, "get_verified_price", lambda _s: (2745.0, "MOCK_BROKER", now))
    monkeypatch.setattr(consensus_module, "validate_dataframe", lambda *_args, **_kwargs: {"valid": True, "reason": None})
    monkeypatch.setattr(consensus_module, "check_data_freshness", lambda *_args, **_kwargs: {"fresh": True, "age_seconds": 15})
    monkeypatch.setattr(agent_self_trainer, "get_current_agent_weights", lambda _s: {})
    monkeypatch.setattr(consensus_module, "translate_to_khmer", lambda _r: "Khmer summary")
    monkeypatch.setattr(consensus_module, "get_llm_status", lambda: {"status": "NOT_PROBED"})
    from taikry.data.economic_calendar import economic_calendar_provider
    monkeypatch.setattr(economic_calendar_provider, "check_news_blackout", lambda *_args, **_kwargs: {"is_blackout": False, "status": "CLEAR"})
    monkeypatch.setattr(consensus_module, "is_market_open", lambda _s: (True, "OPEN"), raising=False)
    monkeypatch.setattr(risk_validator_module, "is_market_open", lambda _s: (True, "OPEN"))
    monkeypatch.setattr(
        risk_validator_module,
        "check_data_freshness",
        lambda *_args, **_kwargs: {"fresh": True, "status": "LIVE_FRESH", "age_minutes": 0.1},
    )

    class PassthroughAdapter:
        def __init__(self, agent_id, fn_or_dict):
            self.metadata = SimpleNamespace(agent_id=agent_id)
            self.target = fn_or_dict

        def execute(self, *args, **kwargs):
            if callable(self.target):
                return self.target(*args, **kwargs)
            return dict(self.target)

    voters = {
        "data_quality_agent": {"feed_status": "HEALTHY", "is_fresh": True, "spread_points": 0.25, "spread_price": 0.25, "bid_price": 2744.88, "ask_price": 2745.12},
        "technical_analyst": {"bias": "BULLISH", "confidence": 71, "setup_eligible": True, "multi_timeframe_alignment": {"D1": "BULLISH", "H4": "BULLISH", "H1": "BULLISH", "M15": "BULLISH"}, "key_price_levels": {"suggested_stop_loss": 2735.0, "atr": 4.0}, "evidence": []},
        "ict_smc_analyst": {"bias": "BULLISH", "confidence": 71, "structure_confirmed": True, "key_price_zones": {}, "evidence": []},
        "macro_analyst": {"bias": "BULLISH", "confidence": 71, "evidence": [], "high_impact_events": [], "news_blackout": {"is_blackout": False, "status": "CLEAR"}},
        "orderflow_sentiment_analyst": {"bias": "BULLISH", "confidence": 71, "evidence": []},
        "fractal_mtf_analyst": {"overall_direction": "BUY", "confidence": 71, "trap_detected": False, "evidence": []},
        "regime_detection_agent": {"regime": "TRENDING_BULLISH", "volatility_state": "NORMAL_LIQUIDITY", "evidence": []},
        "quantitative_research_agent": {"bias": "LONG", "mean_reversion_probability": 71, "evidence": []},
        "ml_forecast_agent": {"predicted_direction": "BULLISH", "confidence": 71, "evidence": []},
        "concept_recommender": {"status": "CONCEPT_QUALIFIED", "top_concept": {"concept_id": "test"}, "evidence": []},
        "risk_validator": lambda *a, **kw: risk_validator_agent.validate(
            *a, **({**kw, "open_positions_count": 0} if len(a) < 9 else kw)
        ),
        "counter_analysis_agent": {"critique_stance": "CHALLENGE_CLEARED", "fragility_score": 18},
        "portfolio_analysis_agent": {"is_approved": True, "projected_risk_pct": 0.5},
        "execution_simulation_agent": execution_simulation_agent.simulate_execution,
    }
    adapters = {k: PassthroughAdapter(k, v) for k, v in voters.items()}
    monkeypatch.setattr(agent_registry, "get_adapter", lambda aid: adapters.get(aid))

    for mode in ("BALANCED", "AGGRESSIVE"):
        res = AIConsensusEngine().analyze_symbol("XAUUSD", preferred_llm="quant", force_refresh=True, risk_mode=mode)
        assert res["setup_status"] == "APPROVE", f"{mode} unexpected status: {res.get('agents', {}).get('agent_4_risk', {}).get('reasons')}"
        assert res["proposed_direction"] == "LONG"
        assert res["risk_reward_1"] == "1:1.00"
        assert res["risk_reward_2"] == "1:2.00"
        assert res["risk_reward_3"] == "1:3.00"
        assert res["stop_loss"] < res["entry_price"] < res["take_profit_1"] < res["take_profit_2"] < res["take_profit_3"]
        rrv = res["rr_validation"]
        assert rrv is not None
        assert rrv["status"] == "APPROVED"
        assert rrv["is_approved"] is True
        assert rrv["rr_tp1"] == pytest.approx(1.0, abs=0.05)
        assert rrv["rr_tp2"] == pytest.approx(2.0, abs=0.05)
        assert rrv["rr_tp3"] == pytest.approx(3.0, abs=0.05)


def test_paper_trading_and_frontend_tp_ladder_contracts():
    # Paper trade with TP1 = 1:1 executes cleanly and can be cleaned up without polluting DB
    trade_res = paper_trading_engine.open_trade(
        symbol="XAUUSD",
        direction="BUY",
        entry_price=2700.0,
        stop_loss=2690.0,
        take_profit_1=2710.0,
        take_profit_2=2720.0,
        risk_percentage=0.5,
    )
    assert trade_res["success"] is True
    trade_id = trade_res["trade_id"]
    with SessionLocal() as db:
        db.query(PaperTrade).filter(PaperTrade.id == trade_id).delete(synchronize_session=False)
        db.commit()

    # Frontend HTML / JS / Chart contracts
    root = Path(__file__).resolve().parents[1]
    index_html = (root / "taikry" / "web" / "index.html").read_text(encoding="utf-8")
    app_js = (root / "taikry" / "web" / "app.js").read_text(encoding="utf-8")
    chart_js = (root / "taikry" / "web" / "chart.js").read_text(encoding="utf-8")

    styles_css = (root / "taikry" / "web" / "styles.css").read_text(encoding="utf-8")

    assert 'id="exec-tp3"' in index_html
    assert 'id="t-tp3-label"' in index_html
    assert 'id="zyrox-top-signal-popup"' in index_html
    assert 'triggerScan({ showTopPopup: true })' in index_html
    assert '<option value="1.0">' in index_html
    assert 'localStorage.getItem("zyrox_risk_floor") || "1.0"' in app_js
    assert 'document.getElementById("exec-tp3")' in app_js
    assert "function showTopSignalPopup(" in app_js
    assert "function closeTopSignalPopup()" in app_js
    assert "function toggleV6ConceptOnChart(" in app_js
    assert "function refreshDedicatedJournalData(" in app_js
    assert 'targetCardId: "v6-setup-card"' in app_js
    assert "sig.take_profit_3" in chart_js
    assert ".zyrox-top-signal-popup" in styles_css

    # Regression guard: validate vanilla frontend scripts pass Node syntax check when Node is available
    node_bin = shutil.which("node")
    if node_bin:
        for script_rel in ("taikry/web/app.js", "taikry/web/chart.js", "taikry/web/ui-kit.js"):
            proc = subprocess.run(
                [node_bin, "--check", str(root / script_rel)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, f"{script_rel} JS syntax error:\n{proc.stderr}"
