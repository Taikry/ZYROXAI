"""
End-to-End Test Suite for ZYROX AI Smart AI Plan Upgrades:
  1. Tier-aware AI model routing & 403 gating (/api/v1/analyze, /api/v1/ai/chat)
  2. Real token & USD cost telemetry finalization in AIUsageRecord
  3. AI Plan Advisor (POST & GET /api/v1/plans/recommend) with telemetry & USD/KHR proration
  4. Smart contextual upgrade hints (>= 80% quota utilization) & Admin Revenue vs AI Cost Margin telemetry
  5. Complete Khmer UI localization and Edge Tools / Hygiene checks across billing, admin & terminal JS
"""
import datetime
import re
import uuid
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from taikry.api.app import app
from taikry.database.models import (
    AIUsageRecord,
    AuditLog,
    NotificationPreferences,
    PaymentInvoice,
    PaymentTransaction,
    PromoRedemption,
    ReferralAttribution,
    TelegramLink,
    TrialGrantRecord,
    User,
    UserRole,
    UserSubscription,
    UserWatchlist,
)
from taikry.database.session import SessionLocal, init_db
from taikry.saas.auth_service import login_user, sign_up_user
from taikry.saas.entitlement_service import (
    check_and_consume_quota,
    finalize_ai_usage_telemetry,
    init_default_plans,
)
from taikry.saas.plan_service import (
    check_ai_provider_access,
    estimate_llm_cost_usd,
    get_ai_routing_policy,
)

client = TestClient(app)


def _create_user_with_session(db, email_prefix: str, role: str = "user"):
    email = f"{email_prefix}_{uuid.uuid4().hex[:8]}@zyrox.test"
    ok, _msg, data = sign_up_user(db, email, "StrongPass123!@#", full_name="Smart AI Tester")
    assert ok is True
    user = db.query(User).filter(User.id == data["user_id"]).one()
    if role != "user":
        user.role = role
        db.add(UserRole(user_id=user.id, role_id=role))
        db.commit()
    _, _, login_data = login_user(db, email, "StrongPass123!@#")
    return user, login_data["session_token"]


def _cleanup_users(db, user_ids):
    if not user_ids:
        return
    inv_ids = [i.id for i in db.query(PaymentInvoice).filter(PaymentInvoice.user_id.in_(user_ids)).all()]
    if inv_ids:
        db.query(PromoRedemption).filter(PromoRedemption.invoice_id.in_(inv_ids)).delete(synchronize_session=False)
        db.query(PaymentTransaction).filter(PaymentTransaction.invoice_id.in_(inv_ids)).delete(synchronize_session=False)
    db.query(PromoRedemption).filter(PromoRedemption.user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(ReferralAttribution).filter(
        (ReferralAttribution.referrer_user_id.in_(user_ids)) | (ReferralAttribution.referred_user_id.in_(user_ids))
    ).delete(synchronize_session=False)
    db.query(UserWatchlist).filter(UserWatchlist.user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(AuditLog).filter(AuditLog.actor_user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(AIUsageRecord).filter(AIUsageRecord.user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(TrialGrantRecord).filter(TrialGrantRecord.user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(NotificationPreferences).filter(NotificationPreferences.user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(TelegramLink).filter(TelegramLink.user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(PaymentInvoice).filter(PaymentInvoice.user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(UserSubscription).filter(UserSubscription.user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(UserRole).filter(UserRole.user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
    db.commit()


@pytest.fixture(autouse=True)
def ensure_schema_seeded():
    init_db()
    with SessionLocal() as db:
        init_default_plans(db)


def test_smart_ai_provider_tier_routing_rules_and_gating():
    assert get_ai_routing_policy("free_trial")["default_auto_route"] == "freellmapi"
    assert get_ai_routing_policy("starter")["default_auto_route"] == "groq"
    assert get_ai_routing_policy("pro")["default_auto_route"] == "anyrouter"
    assert get_ai_routing_policy("premium")["default_auto_route"] == "ensemble"

    ok_starter_groq, _, _ = check_ai_provider_access("starter", "groq")
    assert ok_starter_groq is True

    ok_starter_claude, msg_claude, meta_claude = check_ai_provider_access("starter", "claude")
    assert ok_starter_claude is False
    assert meta_claude["required_plan"] == "pro"
    assert "/billing?plan=pro" in msg_claude

    ok_pro_claude, _, _ = check_ai_provider_access("pro", "claude")
    assert ok_pro_claude is True

    ok_pro_ens, msg_ens, meta_ens = check_ai_provider_access("pro", "ensemble")
    assert ok_pro_ens is False
    assert meta_ens["required_plan"] == "premium"
    assert "/billing?plan=premium" in msg_ens

    ok_admin_ens, _, _ = check_ai_provider_access("free_trial", "ensemble", role="admin")
    assert ok_admin_ens is True

    with SessionLocal() as db:
        user, token = _create_user_with_session(db, "tiergate")
        try:
            sub = db.query(UserSubscription).filter(UserSubscription.user_id == user.id).one()
            sub.plan_id = "starter"
            sub.status = "active_paid"
            sub.current_period_expires_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=20)
            db.commit()

            resp = client.post(
                "/api/v1/ai/chat",
                json={"query": "Analyze XAUUSD", "symbol": "XAUUSD", "provider": "claude"},
                headers={"Authorization": f"Bearer {token}"},
            )
            assert resp.status_code == 403
            assert "/billing?plan=pro" in resp.json()["detail"]

            # Verify rejected locked provider did NOT burn daily AI scan quota
            used_after = db.query(AIUsageRecord).filter(AIUsageRecord.user_id == user.id).count()
            assert used_after == 0
        finally:
            _cleanup_users(db, [user.id])


def test_ai_token_cost_accounting_and_telemetry_finalization():
    tok, cost = estimate_llm_cost_usd("claude-3-5-sonnet", tokens_used=2000)
    assert tok == 2000
    assert cost == pytest.approx(0.009, rel=1e-4)

    det_tok, det_cost = estimate_llm_cost_usd("python_technical_smc_macro_risk_agents", prompt_chars=1200)
    assert det_tok == 0
    assert det_cost == 0.0

    with SessionLocal() as db:
        user, token = _create_user_with_session(db, "telemetry")
        try:
            ok, _msg, ent = check_and_consume_quota(db, user.id, "standard_scan", symbol="XAUUSD", model_used="auto")
            assert ok is True
            rec_id = ent["usage_record_id"]
            fin = finalize_ai_usage_telemetry(
                db,
                usage_record_id=rec_id,
                model_used="openai/gpt-oss-120b",
                prompt_chars=1600,
                completion_chars=400,
            )
            assert fin is not None
            assert fin["tokens_used"] == 500
            assert fin["cost_usd"] > 0

            # Verify live /api/v1/ai/chat updates AIUsageRecord with real model + estimated cost
            fake_chat_res = {
                "status": "SUCCESS",
                "provider": "groq",
                "model": "openai/gpt-oss-120b",
                "smart_analysis": {
                    "synthesis_summary_en": "XAUUSD bullish displacement above H1 FVG.",
                    "synthesis_summary_kh": "XAUUSD មានសន្ទុះឡើងលើ H1 FVG។",
                },
                "trade_execution": {"action": "NONE"},
            }
            with patch("taikry.ai.llm_client.chat_with_real_ai", return_value=fake_chat_res):
                r = client.post(
                    "/api/v1/ai/chat",
                    json={"query": "Quick gold outlook please", "symbol": "XAUUSD", "provider": "groq"},
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert r.status_code == 200

            rows = (
                db.query(AIUsageRecord)
                .filter(AIUsageRecord.user_id == user.id)
                .order_by(AIUsageRecord.id.desc())
                .all()
            )
            assert len(rows) >= 2
            latest = rows[0]
            assert latest.model_used == "openai/gpt-oss-120b"
            assert latest.tokens_used > 0
            assert latest.cost_usd > 0
        finally:
            _cleanup_users(db, [user.id])


def test_ai_plan_advisor_anonymous_and_telemetry_prorated():
    # Anonymous high-frequency / debate request -> Premium Annual in KHR
    anon = client.post(
        "/api/v1/plans/recommend",
        json={
            "daily_scans": 40,
            "needs_debate": True,
            "billing_cycle": "annual",
            "currency": "KHR",
        },
    )
    assert anon.status_code == 200
    a_data = anon.json()
    assert a_data["recommended_plan_id"] == "premium_yearly"
    assert a_data["runner_up_plan_id"] == "pro_yearly"
    assert a_data["currency"] == "KHR"
    assert len(a_data["reasons_kh"]) >= 1
    assert len(a_data["reasons_en"]) >= 1

    with SessionLocal() as db:
        user, token = _create_user_with_session(db, "advisor")
        try:
            now = datetime.datetime.now(datetime.timezone.utc)
            sub = db.query(UserSubscription).filter(UserSubscription.user_id == user.id).one()
            sub.plan_id = "starter"
            sub.status = "active_paid"
            sub.current_period_started_at = now - datetime.timedelta(days=10)
            sub.current_period_expires_at = now + datetime.timedelta(days=20)
            db.commit()

            # Explicit intraday + backtest -> recommends Pro with prorated Starter credit
            res_pro = client.post(
                "/api/v1/plans/recommend",
                json={
                    "daily_scans": 20,
                    "needs_backtest": True,
                    "style": "intraday",
                    "currency": "USD",
                },
                headers={"Authorization": f"Bearer {token}"},
            )
            assert res_pro.status_code == 200
            p_data = res_pro.json()
            assert p_data["recommended_plan_id"] == "pro"
            assert p_data["quote"]["proration_credit_usd"] > 0

            # Seed high deep-analysis usage -> GET telemetry advisor recommends Premium
            for i in range(15):
                db.add(
                    AIUsageRecord(
                        user_id=user.id,
                        request_type="deep_analysis",
                        symbol="XAUUSD",
                        tokens_used=1000,
                        cost_usd=0.002,
                        model_used="7_agent_deep_analysis",
                        date_str=now.strftime("%Y-%m-%d"),
                    )
                )
            db.commit()

            res_tel = client.get("/api/v1/plans/recommend", headers={"Authorization": f"Bearer {token}"})
            assert res_tel.status_code == 200
            t_data = res_tel.json()
            assert t_data["recommended_plan_id"] == "premium"
            assert t_data["telemetry_used"]["observed_deep_7d"] >= 15
        finally:
            _cleanup_users(db, [user.id])


def test_smart_upgrade_hint_and_admin_margin_telemetry():
    with SessionLocal() as db:
        trader, trader_token = _create_user_with_session(db, "hinttrader")
        admin, admin_token = _create_user_with_session(db, "marginadmin", role="admin")
        try:
            now = datetime.datetime.now(datetime.timezone.utc)
            today_str = now.strftime("%Y-%m-%d")

            # Seed 9/10 scans on free_trial (90% -> smart_upgrade_hint triggers)
            for _ in range(9):
                db.add(
                    AIUsageRecord(
                        user_id=trader.id,
                        request_type="standard_scan",
                        symbol="XAUUSD",
                        tokens_used=800,
                        cost_usd=0.001,
                        model_used="openai/gpt-oss-120b",
                        date_str=today_str,
                    )
                )
            db.add(
                PaymentInvoice(
                    user_id=trader.id,
                    plan_id="starter",
                    invoice_number=f"INV-{uuid.uuid4().hex[:10].upper()}",
                    amount=Decimal("9.00"),
                    currency="USD",
                    provider="bakong_khqr",
                    status="PAID",
                    checkout_reference=f"CHK-{uuid.uuid4().hex[:10].upper()}",
                )
            )
            db.commit()

            me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {trader_token}"})
            assert me_res.status_code == 200
            ent = me_res.json()["entitlements"]
            assert ent["smart_upgrade_hint"] is not None
            assert ent["smart_upgrade_hint"]["utilization_pct"] >= 80.0
            assert ent["smart_upgrade_hint"]["recommended_plan_id"] == "starter"
            assert "claude" in (ent.get("ai_routing", {}).get("locked_providers") or {})

            an_res = client.get("/api/v1/admin/analytics", headers={"Authorization": f"Bearer {admin_token}"})
            assert an_res.status_code == 200
            an = an_res.json()
            assert "ai_margin_summary" in an
            assert an["ai_margin_summary"]["verified_revenue_usd"] >= 9.0
            assert an["ai_margin_summary"]["estimated_ai_cost_usd"] > 0
            tiers = {r["tier"]: r for r in an.get("tier_unit_economics", [])}
            assert set(["free_trial", "starter", "pro", "premium"]).issubset(set(tiers.keys()))
        finally:
            _cleanup_users(db, [trader.id, admin.id])


def test_khmer_localization_and_ui_hygiene_for_smart_ai_files():
    billing = Path("taikry/web/billing.html").read_text(encoding="utf-8")
    admin = Path("taikry/web/admin.html").read_text(encoding="utf-8")
    app_js = Path("taikry/web/app.js").read_text(encoding="utf-8")

    # Edge Tools zero inline style= attribute in static HTML
    assert re.search(r'\sstyle\s*=\s*"', billing) is None
    assert re.search(r'\sstyle\s*=\s*"', admin) is None

    # Smart AI Plan Advisor + 100% Khmer billing strings
    for marker in ("ai-plan-advisor", "runSmartPlanAdvisor", "advisor_title", "days_left", "grace_window", "scheduled_switch", "quota_reset"):
        assert marker in billing

    # Admin AI Margin + Khmer strings
    for marker in ("val-ai-spend", "val-ai-margin", "tier-econ-table-body", "kpi_ai_spend", "kpi_ai_margin", "tier_econ_title"):
        assert marker in admin

    # Dashboard smart nudge & provider tier gating
    for marker in ("syncLlmProviderOptionsByTier", "showSmartUpgradeNudge", "renderCachedAccountQuota", "ស្កេន AI ថ្ងៃនេះ"):
        assert marker in app_js
