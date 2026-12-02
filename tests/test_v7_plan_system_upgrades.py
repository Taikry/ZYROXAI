"""
End-to-End Test Suite for ZYROX AI V7 Plan System Upgrades (Items 1-10):
  1. Strict Bakong currency verification (rejects KHR satisfying USD invoice)
  2. Fix for deep-analysis quota tuple unpack + backend gating for backtesting & debate
  3. Complete Annual tier (starter_yearly) + USD/KHR checkout quote & KHQR Riel flow
  4. Prorated mid-cycle upgrade credit + scheduled downgrade protection
  5. Soft 48h grace period, idempotent Telegram renewal reminders, and /subscriptions/resume
  6. Promo codes (percent/fixed + 1-use-per-user) & referral signup + conversion bonus rewards
  7. Quota reset countdowns + clean decoupling of User.role from paid tier entitlements
"""
import datetime
import os
import uuid
from decimal import Decimal
from unittest.mock import patch

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from taikry.api.app import app
from taikry.database.models import (
    AIUsageRecord,
    AuditLog,
    NotificationPreferences,
    PaymentInvoice,
    PaymentTransaction,
    PromoCode,
    PromoRedemption,
    ReferralAttribution,
    TelegramLink,
    TrialGrantRecord,
    User,
    UserRole,
    UserSubscription,
)
from taikry.database.session import SessionLocal, init_db
from taikry.saas.auth_service import login_user, sign_up_user
from taikry.saas.bakong_service import BakongService
from taikry.saas.entitlement_service import init_default_plans
from taikry.saas.plan_service import calculate_checkout_quote
from taikry.saas.renewal_service import run_subscription_lifecycle_sweep
from taikry.saas.security import get_user_permissions, hash_password
from taikry.saas.trial_service import get_user_trial_status

client = TestClient(app)


def _create_user_with_session(db, email_prefix: str, role: str = "user"):
    email = f"{email_prefix}_{uuid.uuid4().hex[:8]}@zyrox.test"
    ok, _msg, data = sign_up_user(db, email, "StrongPass123!@#", full_name="Plan Tester")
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


def test_plans_include_starter_yearly_and_khr_estimates():
    res = client.get("/api/v1/payments/plans")
    assert res.status_code == 200
    body = res.json()
    plans_by_id = {p["id"]: p for p in body["plans"]}
    assert "starter_yearly" in plans_by_id
    sy = plans_by_id["starter_yearly"]
    assert sy["amount"] == 86.0
    assert sy["billing_interval"] == "yearly"
    assert sy["khr_amount"] >= 100_000
    assert sy["tier_rank"] == 1


def test_currency_mismatch_is_blocked_and_khr_checkout_succeeds():
    db = SessionLocal()
    created_ids = []
    try:
        user, token = _create_user_with_session(db, "v7_curr")
        created_ids.append(user.id)
        headers = {"Authorization": f"Bearer {token}"}

        with patch.object(BakongService, "is_configured", return_value=True), \
             patch.dict(os.environ, {"BAKONG_ACCOUNT_ID": "test@bkrt", "BAKONG_API_TOKEN": "tok", "BAKONG_KHR_RATE": "4000"}):
            # 1. Create USD Pro checkout -> attempt verification with KHR payload -> REVIEW
            res_usd = client.post("/api/v1/payments/checkout", json={"plan_id": "pro", "currency": "USD"}, headers=headers)
            assert res_usd.status_code == 200
            inv_usd_id = res_usd.json()["invoice"]["id"]

            bad_khr_tx = (True, "Completed", {"hash": "c" * 64, "currency": "KHR", "amount": 29.0})
            with patch.object(BakongService, "check_transaction_by_md5", return_value=bad_khr_tx):
                res_bad = client.post(f"/api/v1/payments/verify/{inv_usd_id}", headers=headers)
                assert res_bad.status_code == 200
                assert res_bad.json()["status"] == "REVIEW"

            # Verify subscription stayed trial_active and did NOT activate Pro
            sub = db.query(UserSubscription).filter(UserSubscription.user_id == user.id).one()
            db.refresh(sub)
            assert sub.plan_id == "free_trial"

            # 2. Checkout in KHR for Starter ($9 * 4000 = 36,000 KHR) and pay in KHR
            res_khr = client.post("/api/v1/payments/checkout", json={"plan_id": "starter", "currency": "KHR"}, headers=headers)
            assert res_khr.status_code == 200
            co_khr = res_khr.json()
            assert co_khr["invoice"]["currency"] == "KHR"
            assert co_khr["invoice"]["amount"] == 36000.0
            assert "5303116" in co_khr["checkout"]["khqr"]

            ok_khr_tx = (True, "Completed", {"hash": "d" * 64, "currency": "KHR", "amount": 36000})
            with patch.object(BakongService, "check_transaction_by_md5", return_value=ok_khr_tx):
                res_ok = client.post(f"/api/v1/payments/verify/{co_khr['invoice']['id']}", headers=headers)
                assert res_ok.status_code == 200
                assert res_ok.json()["status"] == "PAID"
    finally:
        _cleanup_users(db, created_ids)
        db.close()


def test_prorated_upgrade_scheduled_downgrade_and_role_decoupling():
    db = SessionLocal()
    created_ids = []
    try:
        user, token = _create_user_with_session(db, "v7_prorate")
        created_ids.append(user.id)
        headers = {"Authorization": f"Bearer {token}"}

        # Seed active Starter ($9/mo) halfway through 30-day cycle (15 days left -> ~$4.50 credit)
        now_utc = datetime.datetime.now(datetime.timezone.utc)
        sub = db.query(UserSubscription).filter(UserSubscription.user_id == user.id).one()
        sub.plan_id = "starter"
        sub.status = "active_paid"
        sub.current_period_starts_at = now_utc - datetime.timedelta(days=15)
        sub.current_period_expires_at = now_utc + datetime.timedelta(days=15)
        db.commit()

        # Preview upgrade Starter -> Pro ($29 - ~$4.50 credit)
        res_prev = client.get("/api/v1/payments/preview-change?plan_id=pro&currency=USD", headers=headers)
        assert res_prev.status_code == 200
        quote = res_prev.json()["quote"]
        assert quote["billing_action"] == "UPGRADE"
        assert quote["proration_credit_usd"] > 3.5
        assert quote["final_amount_usd"] < 26.0

        with patch.object(BakongService, "is_configured", return_value=True), \
             patch.dict(os.environ, {"BAKONG_ACCOUNT_ID": "test@bkrt", "BAKONG_API_TOKEN": "tok"}):
            res_up = client.post("/api/v1/payments/checkout", json={"plan_id": "pro"}, headers=headers)
            assert res_up.status_code == 200
            inv_id = res_up.json()["invoice"]["id"]
            net_usd = res_up.json()["invoice"]["amount"]

            ok_tx = (True, "OK", {"hash": "e" * 64, "currency": "USD", "amount": net_usd})
            with patch.object(BakongService, "check_transaction_by_md5", return_value=ok_tx):
                res_ver = client.post(f"/api/v1/payments/verify/{inv_id}", headers=headers)
                assert res_ver.status_code == 200
                assert res_ver.json()["status"] == "PAID"

        # Verify RBAC User.role stayed 'user' while tier permissions unlocked dynamically!
        db.expire_all()
        refreshed_user = db.query(User).filter(User.id == user.id).one()
        assert refreshed_user.role == "user"
        perms = get_user_permissions(db, user.id)
        assert "signals.read" in perms
        assert "analysis.deep_research" in perms

        # Downgrade Pro -> Starter previews as SCHEDULE_DOWNGRADE & schedule-change leaves Pro active
        res_down_prev = client.get("/api/v1/payments/preview-change?plan_id=starter", headers=headers)
        assert res_down_prev.status_code == 200
        assert res_down_prev.json()["quote"]["can_schedule_free_downgrade"] is True

        res_sched = client.post("/api/v1/subscriptions/schedule-change", json={"plan_id": "starter"}, headers=headers)
        assert res_sched.status_code == 200
        assert res_sched.json()["scheduled_plan_id"] == "starter"

        me_res = client.get("/api/v1/subscriptions/me", headers=headers)
        assert me_res.status_code == 200
        me_json = me_res.json()
        assert me_json["subscription"]["plan_id"] == "pro"
        assert me_json["subscription"]["scheduled_plan_id"] == "starter"
        assert me_json["quotas"]["resets_in_seconds"] > 0
        assert "quota_resets_at_utc" in me_json["quotas"]
    finally:
        _cleanup_users(db, created_ids)
        db.close()


def test_grace_period_resume_and_renewal_reminder_sweep():
    db = SessionLocal()
    created_ids = []
    try:
        user, token = _create_user_with_session(db, "v7_grace")
        created_ids.append(user.id)
        headers = {"Authorization": f"Bearer {token}"}

        now_utc = datetime.datetime.now(datetime.timezone.utc)
        sub = db.query(UserSubscription).filter(UserSubscription.user_id == user.id).one()
        sub.plan_id = "pro"
        sub.status = "active_paid"
        sub.current_period_starts_at = now_utc - datetime.timedelta(days=31)
        # Expired 10 hours ago (within 48h soft grace window!)
        sub.current_period_expires_at = now_utc - datetime.timedelta(hours=10)
        sub.grace_until = sub.current_period_expires_at + datetime.timedelta(hours=48)
        db.commit()

        st_grace = get_user_trial_status(db, user.id)
        assert st_grace["status"] == "grace_period"
        assert st_grace["in_grace_period"] is True
        assert st_grace["is_active"] is True
        assert st_grace["grace_hours_remaining"] >= 30

        # Test /cancel then /resume while active in grace window
        r_can = client.post("/api/v1/subscriptions/cancel", headers=headers)
        assert r_can.status_code == 200
        r_res = client.post("/api/v1/subscriptions/resume", headers=headers)
        assert r_res.status_code == 200
        assert r_res.json()["success"] is True

        # Reset period to expire in 2 days -> test idempotent Telegram reminder sweep
        sub.status = "active_paid"
        sub.cancel_at_period_end = False
        sub.current_period_expires_at = now_utc + datetime.timedelta(days=2)
        sub.grace_until = sub.current_period_expires_at + datetime.timedelta(hours=48)
        sub.last_reminder_stage = None
        sub.last_reminder_period_key = None
        db.add(TelegramLink(user_id=user.id, telegram_chat_id="554433221", telegram_username="grace_u", is_linked=True))
        db.commit()

        with patch("taikry.notifications.telegram_service.telegram_service") as mock_tg:
            mock_tg.enabled = True
            mock_tg.token = "bot_tok"
            mock_tg.send_message.return_value = True

            sweep1 = run_subscription_lifecycle_sweep(now_utc=now_utc, db_session=db)
            assert sweep1["reminders_sent"] >= 1
            sent_after_1 = mock_tg.send_message.call_count

            sweep2 = run_subscription_lifecycle_sweep(now_utc=now_utc, db_session=db)
            assert mock_tg.send_message.call_count == sent_after_1  # No duplicate spam!
    finally:
        _cleanup_users(db, created_ids)
        db.close()


def test_promo_codes_and_referral_conversion_bonus():
    db = SessionLocal()
    created_ids = []
    promo_code_str = f"SAVE20_{uuid.uuid4().hex[:5].upper()}"
    try:
        referrer, ref_token = _create_user_with_session(db, "v7_referrer")
        admin, admin_token = _create_user_with_session(db, "v7_adm", role="admin")
        created_ids.extend([referrer.id, admin.id])

        # Fetch referrer's invite code
        ref_res = client.get("/api/v1/referrals/me", headers={"Authorization": f"Bearer {ref_token}"})
        assert ref_res.status_code == 200
        ref_code = ref_res.json()["referral_code"]

        # New user signs up using referral code -> gets +3 bonus trial days
        new_email = f"v7_referred_{uuid.uuid4().hex[:6]}@zyrox.test"
        r_sign = client.post("/api/v1/auth/signup", json={
            "email": new_email,
            "password": "StrongPass123!@#",
            "full_name": "Referred Trader",
            "referral_code": ref_code,
        })
        assert r_sign.status_code == 200
        s_data = r_sign.json()["data"]
        referred_id = s_data["user_id"]
        referred_token = s_data["session_token"]
        created_ids.append(referred_id)
        assert s_data["referral_applied"] is True
        assert s_data["bonus_trial_days"] == 3

        ref_trial = get_user_trial_status(db, referred_id)
        assert ref_trial["days_remaining"] >= 16

        # Admin creates promo code via API
        p_res = client.post(
            "/api/v1/admin/promos",
            json={"code": promo_code_str, "discount_type": "percent", "discount_value": 20, "max_redemptions": 5},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert p_res.status_code == 200

        ref_before_exp = db.query(UserSubscription).filter(UserSubscription.user_id == referrer.id).one().trial_expires_at

        # Referred user checks out Pro ($29 - 20% = $23.20) with promo code and pays
        with patch.object(BakongService, "is_configured", return_value=True), \
             patch.dict(os.environ, {"BAKONG_ACCOUNT_ID": "test@bkrt", "BAKONG_API_TOKEN": "tok"}):
            co = client.post(
                "/api/v1/payments/checkout",
                json={"plan_id": "pro", "currency": "USD", "promo_code": promo_code_str},
                headers={"Authorization": f"Bearer {referred_token}"},
            )
            assert co.status_code == 200
            inv = co.json()["invoice"]
            assert inv["promo_code"] == promo_code_str
            assert inv["discount_amount"] == 5.8
            assert inv["amount"] == 23.2

            paid_tx = (True, "OK", {"hash": "f" * 64, "currency": "USD", "amount": 23.2})
            with patch.object(BakongService, "check_transaction_by_md5", return_value=paid_tx):
                ver = client.post(f"/api/v1/payments/verify/{inv['id']}", headers={"Authorization": f"Bearer {referred_token}"})
                assert ver.status_code == 200
                assert ver.json()["status"] == "PAID"

            # Same user cannot reuse same promo code again
            co_reuse = client.post(
                "/api/v1/payments/checkout",
                json={"plan_id": "pro", "currency": "USD", "promo_code": promo_code_str},
                headers={"Authorization": f"Bearer {referred_token}"},
            )
            assert co_reuse.status_code == 400
            assert "already redeemed" in co_reuse.json()["detail"].lower()

        # Verify referrer earned +7 bonus days!
        db.expire_all()
        ref_after_exp = db.query(UserSubscription).filter(UserSubscription.user_id == referrer.id).one().trial_expires_at
        assert (ref_after_exp - ref_before_exp) >= datetime.timedelta(days=6)
    finally:
        db.query(PromoCode).filter(PromoCode.code == promo_code_str).delete(synchronize_session=False)
        db.commit()
        _cleanup_users(db, created_ids)
        db.close()


def test_feature_gates_and_deep_analysis_quota_tuple_fix():
    db = SessionLocal()
    created_ids = []
    try:
        trial_u, trial_tok = _create_user_with_session(db, "v7_gate_trial")
        pro_u, pro_tok = _create_user_with_session(db, "v7_gate_pro")
        created_ids.extend([trial_u.id, pro_u.id])

        now_utc = datetime.datetime.now(datetime.timezone.utc)
        pro_sub = db.query(UserSubscription).filter(UserSubscription.user_id == pro_u.id).one()
        pro_sub.plan_id = "pro"
        pro_sub.status = "active_paid"
        pro_sub.current_period_starts_at = now_utc
        pro_sub.current_period_expires_at = now_utc + datetime.timedelta(days=30)
        db.commit()

        # 1. Backtesting blocked for free_trial (403) and allowed for Pro (200)
        r_bt_trial = client.post(
            "/api/v1/backtests/run",
            json={"symbol": "XAUUSD", "timeframe": "M15", "candle_limit": 80},
            headers={"Authorization": f"Bearer {trial_tok}"},
        )
        assert r_bt_trial.status_code == 403
        assert "starter" in r_bt_trial.json()["detail"].lower()

        dummy_df = pd.DataFrame([
            {"time": i, "open": 2700 + i * 0.1, "high": 2702 + i * 0.1, "low": 2699 + i * 0.1, "close": 2701 + i * 0.1, "volume": 100}
            for i in range(80)
        ])
        with patch("taikry.api.routes.market_data_engine.get_candles", return_value=dummy_df), \
             patch("taikry.api.routes.backtest_engine.run_backtest", return_value={"status": "COMPLETED", "win_rate_percent": 65.0}):
            r_bt_pro = client.post(
                "/api/v1/backtests/run",
                json={"symbol": "XAUUSD", "timeframe": "M15", "candle_limit": 80},
                headers={"Authorization": f"Bearer {pro_tok}"},
            )
            assert r_bt_pro.status_code == 200
            assert r_bt_pro.json()["status"] == "COMPLETED"

        # 2. Agents debate gated on agent_debate_enabled (free_trial -> 403, pro -> 200)
        r_deb_trial = client.get("/api/v1/agents/debate?symbol=XAUUSD", headers={"Authorization": f"Bearer {trial_tok}"})
        assert r_deb_trial.status_code == 403

        with patch("taikry.agents.debate_engine.agent_debate_engine.conduct_debate", return_value={"symbol": "XAUUSD", "status": "COMPLETED"}):
            r_deb_pro = client.get("/api/v1/agents/debate?symbol=XAUUSD", headers={"Authorization": f"Bearer {pro_tok}"})
            assert r_deb_pro.status_code == 200

        # 3. Deep-analysis quota check unpacks tuple properly (doesn't raise AttributeError!)
        fake_trace = type("Trace", (), {"model_dump": lambda self: {"request_id": "ok-1", "overall_status": "COMPLETED"}})()
        with patch("taikry.agents.orchestration_layer.multi_agent_orchestrator.run_deep_analysis", return_value=fake_trace):
            for _ in range(3):
                r_ok = client.post(
                    "/api/v1/agents/deep-analysis",
                    json={"symbol": "XAUUSD"},
                    headers={"Authorization": f"Bearer {trial_tok}"},
                )
                assert r_ok.status_code == 200
            r_cap = client.post(
                "/api/v1/agents/deep-analysis",
                json={"symbol": "XAUUSD"},
                headers={"Authorization": f"Bearer {trial_tok}"},
            )
            assert r_cap.status_code == 403
            assert "quota reached" in r_cap.json()["detail"].lower()
    finally:
        _cleanup_users(db, created_ids)
        db.close()
