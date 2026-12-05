"""
Regression & Integration Tests for Chat AI Agent & Market Copilot Upgrades.
Covers:
  - call_claude / call_openai fallback ordering without UnboundLocalError
  - _extract_and_standardize_agents recursion guard
  - classify_chat_intent watchlist tickers + SMT / Silver Bullet routing
  - _build_conversational_response cascading fallback (Groq fail -> Gemini) & clean chips
  - chat_with_real_ai provider routing, SSE progress callbacks, photo preview, FX formatting
  - SSE streaming endpoint + image MIME validation
  - Frontend Copilot CSS/JS hygiene & tier synchronization
"""
import datetime
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from taikry.ai import llm_client
from taikry.api.app import app
from taikry.database.models import (
    AIUsageRecord,
    AuditLog,
    NotificationPreferences,
    TrialGrantRecord,
    User,
    UserRole,
    UserSubscription,
)
from taikry.database.session import SessionLocal, init_db
from taikry.saas.auth_service import login_user, sign_up_user
from taikry.saas.entitlement_service import init_default_plans


def test_call_claude_and_openai_fallback_without_direct_keys(monkeypatch):
    monkeypatch.setattr(llm_client, "CLAUDE_API_KEY", None)
    monkeypatch.setattr(llm_client, "OPENAI_API_KEY", None)
    monkeypatch.setattr(llm_client, "OPENROUTER_API_KEY", "or-mock-key")

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{
            "message": {
                "content": '{"smart_analysis":{"synthesis_summary_en":"Fallback ok","synthesis_summary_kh":"ល្អ"},"trade_execution":{"action":"HOLD"}}'
            }
        }]
    }
    with patch("taikry.ai.llm_client.requests.post", return_value=mock_resp) as mock_post:
        res_c = llm_client.call_claude({"symbol": "XAUUSD", "name": "Gold"}, "M15", {"rsi": 55})
        res_o = llm_client.call_openai({"symbol": "EURUSD", "name": "EUR/USD"}, "M15", {"rsi": 48})

    assert res_c is not None and "openrouter" in res_c["_llm_meta"]["provider"]
    assert res_o is not None and "openrouter" in res_o["_llm_meta"]["provider"]
    assert mock_post.call_count == 2


def test_extract_agents_recursion_guard(monkeypatch):
    from taikry.trading import xauusd_signal_engine

    calls = []

    def fake_live(**_kwargs):
        calls.append(1)
        return {"all_agents": [], "agents": {}}

    monkeypatch.setattr(xauusd_signal_engine.xauusd_signal_engine, "get_live_realtime_analysis", fake_live)
    out = llm_client._extract_and_standardize_agents({}, symbol="XAUUSD", trade_style="INTRADAY")
    assert out == []
    assert len(calls) == 1


def test_intent_classification_watchlist_and_smc_concepts():
    assert llm_client.classify_chat_intent("Is SOLUSDT bullish?", "XAUUSD")[0] == "MARKET_ANALYSIS"
    assert llm_client.classify_chat_intent("Check Silver Bullet active now", "XAUUSD")[0] == "MARKET_ANALYSIS"
    assert llm_client.classify_chat_intent("SMT divergence on EURJPY", "EURJPY")[0] == "MARKET_ANALYSIS"

    assert llm_client.classify_chat_intent("what is silver bullet?") == ("CONVERSATIONAL", "CONCEPT_EDUCATION")
    assert llm_client.classify_chat_intent("តើ smt ជាអ្វី?") == ("CONVERSATIONAL", "CONCEPT_EDUCATION")


def test_conversational_falls_back_to_gemini_when_groq_fails(monkeypatch):
    monkeypatch.setattr(llm_client, "GROQ_API_KEY", "groq-test")
    monkeypatch.setattr(llm_client, "GEMINI_API_KEY", "gemini-test")
    monkeypatch.setattr(llm_client, "OPENROUTER_API_KEY", None)

    def fake_post(url, **_kwargs):
        if "groq.com" in url:
            raise RuntimeError("Groq temporary outage")
        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": '{"smart_analysis":{"synthesis_summary_kh":"សួស្តីពី Gemini","synthesis_summary_en":"Hello from Gemini fallback"}}'
                    }]
                }
            }]
        }
        return resp

    monkeypatch.setattr(llm_client.requests, "post", fake_post)
    res = llm_client._build_conversational_response(
        query="hello",
        category="GREETING",
        symbol="XAUUSD",
        timeframe="15m",
        provider="auto",
        history_context="",
        t_start=llm_client.time.time(),
    )
    assert res["provider"] == "gemini"
    assert res["smart_analysis"]["synthesis_summary_en"] == "Hello from Gemini fallback"
    for chip in res["suggested_chips"]:
        assert not any(ord(ch) > 0x2600 and ord(ch) < 0x1FB00 and not ("\u1780" <= ch <= "\u17FF") for ch in chip["label_en"])


def test_fx_price_formatting_and_orchestrator_skip_duplicate(monkeypatch):
    assert llm_client._format_price_for_symbol(1.08425, "EURUSD") == "1.08425"
    assert llm_client._format_price_for_symbol(150.125, "USDJPY") == "150.125"
    assert llm_client._format_price_for_symbol(1.36420, "USDCAD") == "1.36420"
    assert llm_client._format_price_for_symbol(2750.5, "XAUUSD") == "$2,750.50"
    assert llm_client._format_price_for_symbol(0.21450, "DOGEUSDT") == "$0.21450"

    orch = llm_client.LLMOrchestrator()
    orch.update_routing_policy({"priority_order": ["groq", "gemini"]})
    calls = []
    monkeypatch.setattr(llm_client, "call_groq", lambda *_args: calls.append("groq") or None)
    monkeypatch.setattr(
        llm_client,
        "call_gemini",
        lambda *_args: calls.append("gemini") or {"smart_analysis": {}, "trade_execution": {"action": "HOLD"}, "_llm_meta": {"provider": "gemini", "model": "gemini-flash"}},
    )
    out = orch.analyze({"symbol": "XAUUSD"}, "M15", {"rsi": 50}, preferred_provider="groq")
    assert out is not None
    assert calls == ["groq", "gemini"]


def test_chat_with_real_ai_supports_pro_provider_and_progress(monkeypatch):
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    monkeypatch.setattr(
        llm_client,
        "_get_chat_consensus",
        lambda *_args: ({
            "timestamp_utc": now_utc.isoformat(),
            "setup_timeframe": "M15",
            "setup_status": "NO TRADE",
            "data_quality": {"freshness": {"fresh": True}},
        }, False, "INTRADAY"),
    )
    monkeypatch.setattr(llm_client, "_get_chat_research", lambda *_args, **_kw: (None, "UNAVAILABLE"))

    from taikry.data import providers, validator
    monkeypatch.setattr(providers.market_data_engine, "get_verified_price", lambda _sym: (1.08425, "OANDA_V20", now_utc))
    monkeypatch.setattr(validator, "check_data_freshness", lambda *_args: {"fresh": True, "status": "LIVE_FRESH", "age_minutes": 0.0})

    called_provider = {}

    def fake_dispatch(pname, sym, tf, prompt, metrics, timeout_sec):
        called_provider["name"] = pname
        return {
            "smart_analysis": {
                "synthesis_summary_en": "EURUSD institutional structure check",
                "synthesis_summary_kh": "ការវិភាគ EURUSD តាមស្ថាប័ន",
            },
            "trade_execution": {"action": "HOLD"},
            "_llm_meta": {"provider": "claude", "model": "claude-3-7-sonnet", "latency_ms": 120, "tokens_used": 320},
        }

    monkeypatch.setattr(llm_client, "_dispatch_chat_provider_call", fake_dispatch)
    progress_events = []
    res = llm_client.chat_with_real_ai(
        query="Analyze EURUSD",
        symbol="EURUSD",
        timeframe="15m",
        provider="claude",
        progress_callback=progress_events.append,
    )
    assert called_provider["name"] == "claude"
    assert res["status"] == "SUCCESS"
    assert res["provider"] == "claude"
    assert res["tokens_used"] == 320
    assert any(ev["step"] == "llm" for ev in progress_events)


def test_sse_stream_endpoint_and_image_mime_validation(monkeypatch):
    init_db()
    email = f"sse_test_{uuid.uuid4().hex[:8]}@zyrox.test"
    user_id = None
    with SessionLocal() as db:
        init_default_plans(db)
        ok_su, _, su_data = sign_up_user(db, email, "StrongPass123!@#", "SSE Tester")
        assert ok_su
        user_id = su_data["user_id"]
        ok_li, _, li_data = login_user(db, email, "StrongPass123!@#")
        assert ok_li
        token = li_data["session_token"]

    client = TestClient(app)
    try:
        bad_img = client.post(
            "/api/v1/ai/chat/stream",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "query": "Analyze chart",
                "symbol": "XAUUSD",
                "image_base64": "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
            },
        )
        assert bad_img.status_code == 400

        def fake_chat(**kwargs):
            import pandas as pd
            cb = kwargs.get("progress_callback")
            if cb:
                cb({"step": "market_data", "title": "Market Data", "title_kh": "ទិន្នន័យ", "status": "COMPLETED"})
            return {
                "status": "SUCCESS",
                "ai_status": "SUCCESS",
                "provider": "groq",
                "model": "openai/gpt-oss-120b",
                "tokens_used": 250,
                "smart_analysis": {"synthesis_summary_en": "OK", "synthesis_summary_kh": "ល្អ"},
                "trade_execution": {"action": "HOLD"},
                "deep_research": {"generated_at": pd.Timestamp("2026-12-04T15:00:00Z")},
            }

        monkeypatch.setattr(llm_client, "chat_with_real_ai", fake_chat)
        stream_res = client.post(
            "/api/v1/ai/chat/stream",
            headers={"Authorization": f"Bearer {token}"},
            json={"query": "Analyze XAUUSD", "symbol": "XAUUSD", "provider": "auto"},
        )
        assert stream_res.status_code == 200
        body = stream_res.text
        assert "event: progress" in body
        assert "event: result" in body
        assert "event: done" in body
    finally:
        if user_id is not None:
            with SessionLocal() as db:
                db.query(AuditLog).filter(AuditLog.actor_user_id == user_id).delete(synchronize_session=False)
                db.query(AIUsageRecord).filter(AIUsageRecord.user_id == user_id).delete(synchronize_session=False)
                db.query(TrialGrantRecord).filter(TrialGrantRecord.user_id == user_id).delete(synchronize_session=False)
                db.query(NotificationPreferences).filter(NotificationPreferences.user_id == user_id).delete(synchronize_session=False)
                db.query(UserSubscription).filter(UserSubscription.user_id == user_id).delete(synchronize_session=False)
                db.query(UserRole).filter(UserRole.user_id == user_id).delete(synchronize_session=False)
                db.query(User).filter(User.id == user_id).delete(synchronize_session=False)
                db.commit()


def test_frontend_copilot_ui_hygiene():
    app_js = Path("taikry/web/app.js").read_text(encoding="utf-8")
    styles_css = Path("taikry/web/styles.css").read_text(encoding="utf-8")
    index_html = Path("taikry/web/index.html").read_text(encoding="utf-8")

    assert "?? '102.3'" not in app_js
    assert "onclick=\"copySetupToClipboard('" not in app_js
    assert '"ai-chat-provider-select"' in app_js
    assert "formatChatPrice(" in app_js
    assert "clearChatHistory(" in app_js
    assert "white-space: pre-line;" in styles_css
    assert 'id="btn-chat-clear"' in index_html
    assert 'onchange="onChatProviderChange(this.value)"' in index_html
