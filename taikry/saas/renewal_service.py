"""
SaaS Subscription Lifecycle, Grace Period Transition, and Telegram Renewal Reminder Engine.
Because Bakong KHQR checkouts are one-time push transfers rather than auto-recurring cards,
this service transitions expiring trials/paid plans cleanly and dispatches idempotent
bilingual (EN + KH) renewal reminders with direct /billing?plan=... deep links.
"""
from __future__ import annotations

import datetime
import logging
import os
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from taikry.database.models import (
    AuditLog,
    NotificationPreferences,
    SubscriptionPlan,
    TelegramLink,
    User,
    UserSubscription,
)
from taikry.database.session import SessionLocal
from taikry.saas.plan_service import get_grace_hours

logger = logging.getLogger("taikry.saas.renewal_service")

REMINDER_STAGE_ORDER = {
    "7d": 1,
    "3d": 2,
    "24h": 3,
    "grace": 4,
    "expired": 5,
}


def _naive_utc(dt: Optional[datetime.datetime]) -> Optional[datetime.datetime]:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return dt


def _determine_reminder_stage(
    status: str,
    expires_at_naive: datetime.datetime,
    grace_until_naive: Optional[datetime.datetime],
    now_naive: datetime.datetime,
) -> Optional[str]:
    remaining = expires_at_naive - now_naive
    hours_left = remaining.total_seconds() / 3600.0

    if status == "grace_period":
        return "grace"
    if status in ("trial_expired", "past_due"):
        return "expired"
    if status in ("active_paid", "trial_active"):
        if hours_left <= 0:
            return "expired"
        if hours_left <= 24:
            return "24h"
        if hours_left <= 72:
            return "3d"
        if hours_left <= 168:
            return "7d"
    return None


def _build_reminder_message(
    stage: str,
    plan_name_en: str,
    plan_name_kh: str,
    plan_id: str,
    expires_at_naive: datetime.datetime,
    grace_until_naive: Optional[datetime.datetime],
    app_url: str,
    is_trial: bool,
) -> str:
    renew_plan = "pro" if is_trial or plan_id == "free_trial" else plan_id
    renew_url = f"{app_url}/billing?plan={renew_plan}"
    exp_kh = (expires_at_naive + datetime.timedelta(hours=7)).strftime("%Y-%m-%d %H:%M UTC+7")

    if stage == "grace":
        grace_str = (
            (grace_until_naive + datetime.timedelta(hours=7)).strftime("%Y-%m-%d %H:%M UTC+7")
            if grace_until_naive
            else exp_kh
        )
        return (
            "⏳ <b>ZYROX AI — GRACE PERIOD RENEWAL NOTICE</b>\n"
            "🇰🇭 <b>ការជូនដំណឹងបន្តគម្រោងក្នុងរយៈពេលអនុគ្រោះ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"Your <b>{plan_name_en}</b> period ended on <code>{exp_kh}</code>.\n"
            f"You have soft grace access until <code>{grace_str}</code> to scan your renewal Bakong KHQR.\n\n"
            f"គម្រោង <b>{plan_name_kh}</b> បានផុតកំណត់នៅ <code>{exp_kh}</code>។ សូមស្កេន Bakong KHQR មុន <code>{grace_str}</code> ដើម្បីរក្សាសិទ្ធិប្រើប្រាស់។\n"
            f"💳 Renew now / បន្តគម្រោងឥឡូវនេះ:\n{renew_url}"
        )
    if stage == "expired":
        return (
            "⚠️ <b>ZYROX AI — SUBSCRIPTION EXPIRED</b>\n"
            "🇰🇭 <b>គម្រោងជាវបានផុតកំណត់</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            f"Your <b>{plan_name_en}</b> ({plan_name_kh}) access expired at <code>{exp_kh}</code>.\n"
            "Scan Bakong KHQR anytime to reactivate AI scans, backtesting, and private Telegram signals:\n"
            f"👉 {renew_url}"
        )

    horizon_en = {"7d": "in under 7 days", "3d": "in under 3 days", "24h": "within 24 hours"}.get(stage, "soon")
    horizon_kh = {"7d": "ក្នុងរយៈពេលតិចជាង ៧ ថ្ងៃ", "3d": "ក្នុងរយៈពេលតិចជាង ៣ ថ្ងៃ", "24h": "ក្នុងរយៈពេល ២៤ ម៉ោង"}.get(stage, "ឆាប់ៗ")
    return (
        "🔔 <b>ZYROX AI — RENEWAL REMINDER</b>\n"
        "🇰🇭 <b>ការរំលឹកបន្តគម្រោងជាវ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💎 <b>Plan / គម្រោង:</b> {plan_name_en} ({plan_name_kh})\n"
        f"🕒 <b>Expires {horizon_en} / ផុតកំណត់{horizon_kh}:</b> <code>{exp_kh}</code>\n"
        "Bakong KHQR checkout is one-time (zero auto-charge). Renew before expiry for uninterrupted access:\n"
        f"👉 {renew_url}"
    )


def run_subscription_lifecycle_sweep(
    now_utc: Optional[datetime.datetime] = None,
    db_session: Optional[Session] = None,
) -> Dict[str, Any]:
    """
    Sweeps trial expirations, scheduled downgrades, paid grace windows, overdue lockouts,
    and dispatches idempotent bilingual Telegram renewal reminders.
    """
    now_naive = _naive_utc(now_utc) or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    own_session = db_session is None
    db = db_session or SessionLocal()
    grace_hours = get_grace_hours()
    app_url = os.getenv("PUBLIC_APP_URL", "https://taikry-ai-trading.onrender.com").strip().rstrip("/")

    stats = {
        "trials_expired": 0,
        "scheduled_switches": 0,
        "entered_grace": 0,
        "expired_past_due": 0,
        "reminders_sent": 0,
    }

    try:
        # 1. Expire finished trials
        trials = db.query(UserSubscription).filter(
            UserSubscription.status == "trial_active",
            UserSubscription.trial_expires_at.isnot(None),
            UserSubscription.trial_expires_at <= now_naive,
        ).all()
        for sub in trials:
            sub.status = "trial_expired"
            sub.updated_at = now_naive
            stats["trials_expired"] += 1

        # 2. Apply scheduled downgrades / plan switches whose change time arrived
        scheduled_subs = db.query(UserSubscription).filter(
            UserSubscription.scheduled_plan_id.isnot(None),
            UserSubscription.scheduled_change_at.isnot(None),
            UserSubscription.scheduled_change_at <= now_naive,
        ).all()
        for sub in scheduled_subs:
            exp = _naive_utc(sub.current_period_expires_at)
            if exp and exp > now_naive:
                sub.plan_id = sub.scheduled_plan_id
                sub.status = "active_paid"
            else:
                sub.plan_id = sub.scheduled_plan_id
                sub.status = "canceled" if sub.cancel_at_period_end else "past_due"
            sub.scheduled_plan_id = None
            sub.scheduled_change_at = None
            sub.updated_at = now_naive
            stats["scheduled_switches"] += 1

        # 3. Paid subscriptions -> soft grace or final past_due/canceled transition
        paid_subs = db.query(UserSubscription).filter(
            UserSubscription.status.in_(["active_paid", "grace_period"]),
            UserSubscription.plan_id != "free_trial",
            UserSubscription.current_period_expires_at.isnot(None),
            UserSubscription.current_period_expires_at <= now_naive,
        ).all()
        for sub in paid_subs:
            exp = _naive_utc(sub.current_period_expires_at)
            grace_end = _naive_utc(getattr(sub, "grace_until", None)) if not sub.cancel_at_period_end else None
            if not sub.cancel_at_period_end and grace_end and now_naive < grace_end:
                if sub.status != "grace_period":
                    sub.status = "grace_period"
                    sub.grace_until = grace_end
                    sub.updated_at = now_naive
                    stats["entered_grace"] += 1
            else:
                sub.status = "canceled" if sub.cancel_at_period_end else "past_due"
                sub.updated_at = now_naive
                # Clean up legacy premium_user RBAC drift if present when access fully lapses
                user = db.query(User).filter(User.id == sub.user_id).first()
                if user and str(user.role or "").lower() == "premium_user":
                    user.role = "user"
                stats["expired_past_due"] += 1

        db.commit()

        # 4. Dispatch idempotent bilingual Telegram renewal reminders
        try:
            from taikry.notifications.telegram_service import telegram_service
            tg_ready = bool(getattr(telegram_service, "enabled", False) and getattr(telegram_service, "token", None))
        except Exception:
            telegram_service = None
            tg_ready = False

        if tg_ready and telegram_service is not None:
            plans_by_id = {p.id: p for p in db.query(SubscriptionPlan).all()}
            candidates = db.query(UserSubscription, TelegramLink, NotificationPreferences).join(
                TelegramLink, TelegramLink.user_id == UserSubscription.user_id
            ).outerjoin(
                NotificationPreferences, NotificationPreferences.user_id == UserSubscription.user_id
            ).filter(
                TelegramLink.is_linked.is_(True),
                TelegramLink.telegram_chat_id.isnot(None),
                UserSubscription.status.in_(["active_paid", "grace_period", "trial_active", "trial_expired", "past_due"]),
            ).all()

            for sub, tg_link, prefs in candidates:
                if prefs and prefs.trial_expiration_reminders is False:
                    continue
                if sub.cancel_at_period_end and sub.status == "active_paid":
                    continue
                chat_id = str(tg_link.telegram_chat_id or "").strip()
                if not chat_id.isdigit() or int(chat_id) <= 0:
                    continue

                is_trial = sub.plan_id == "free_trial" or sub.status in ("trial_active", "trial_expired")
                exp_dt = _naive_utc(sub.trial_expires_at if is_trial else sub.current_period_expires_at)
                if not exp_dt:
                    continue
                stage = _determine_reminder_stage(
                    sub.status,
                    exp_dt,
                    _naive_utc(getattr(sub, "grace_until", None)),
                    now_naive,
                )
                if not stage:
                    continue

                period_key = exp_dt.strftime("%Y%m%d%H")
                prev_key = getattr(sub, "last_reminder_period_key", None)
                prev_stage = getattr(sub, "last_reminder_stage", None)
                if prev_key == period_key and prev_stage and REMINDER_STAGE_ORDER.get(prev_stage, 0) >= REMINDER_STAGE_ORDER.get(stage, 0):
                    continue

                plan = plans_by_id.get(sub.plan_id)
                msg = _build_reminder_message(
                    stage=stage,
                    plan_name_en=plan.name_en if plan else sub.plan_id,
                    plan_name_kh=plan.name_kh if plan else sub.plan_id,
                    plan_id=sub.plan_id,
                    expires_at_naive=exp_dt,
                    grace_until_naive=_naive_utc(getattr(sub, "grace_until", None)),
                    app_url=app_url,
                    is_trial=is_trial,
                )
                if telegram_service.send_message(msg, chat_id=chat_id, parse_mode="HTML"):
                    sub.last_reminder_stage = stage
                    sub.last_reminder_period_key = period_key
                    db.add(
                        AuditLog(
                            actor_user_id=sub.user_id,
                            action="RENEWAL_REMINDER_SENT",
                            target_type="user_subscription",
                            target_id=str(sub.user_id),
                            details={"stage": stage, "plan_id": sub.plan_id},
                        )
                    )
                    stats["reminders_sent"] += 1

            db.commit()

        return stats
    finally:
        if own_session:
            db.close()
