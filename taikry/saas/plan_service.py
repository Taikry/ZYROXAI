"""
Unified Plan Pricing, Proration, Promo Code, Dual-Currency & Referral Engine.
"""
from __future__ import annotations

import datetime
import logging
import os
import secrets
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional, Tuple

from sqlalchemy.orm import Session

from taikry.database.models import (
    AuditLog,
    PaymentInvoice,
    PromoCode,
    PromoRedemption,
    ReferralAttribution,
    SubscriptionPlan,
    TelegramLink,
    User,
    UserSubscription,
)

logger = logging.getLogger("taikry.saas.plan_service")

PLAN_TIER_RANK: Dict[str, int] = {
    "free_trial": 0,
    "starter": 1,
    "starter_yearly": 1,
    "pro": 2,
    "pro_yearly": 2,
    "premium": 3,
    "premium_yearly": 3,
}

DEFAULT_KHR_RATE = 4050.0
DEFAULT_GRACE_HOURS = 48
MIN_PAID_USD_FLOOR = Decimal("1.00")


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _normalize_utc(value: Optional[datetime.datetime]) -> Optional[datetime.datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=datetime.timezone.utc)
    return value.astimezone(datetime.timezone.utc)


def get_plan_rank(plan_id: Optional[str]) -> int:
    key = str(plan_id or "free_trial").strip().lower()
    if key in PLAN_TIER_RANK:
        return PLAN_TIER_RANK[key]
    if "premium" in key or "institutional" in key:
        return 3
    if "pro" in key:
        return 2
    if "starter" in key:
        return 1
    return 0


def get_plan_duration_days(plan: Optional[SubscriptionPlan]) -> int:
    if not plan:
        return 30
    interval = str(plan.billing_interval or "monthly").strip().lower()
    count = max(1, int(getattr(plan, "interval_count", 1) or 1))
    if interval == "yearly":
        return 365 * count
    if interval == "quarterly":
        return 90 * count
    if interval == "trial":
        return max(1, int(getattr(plan, "trial_days", 14) or 14))
    return 30 * count


def get_khr_exchange_rate() -> float:
    raw = os.getenv("BAKONG_KHR_RATE", str(DEFAULT_KHR_RATE)).strip()
    try:
        val = float(raw)
        return val if val >= 1000.0 else DEFAULT_KHR_RATE
    except ValueError:
        return DEFAULT_KHR_RATE


def get_grace_hours() -> int:
    raw = os.getenv("SUBSCRIPTION_GRACE_HOURS", str(DEFAULT_GRACE_HOURS)).strip()
    try:
        return max(0, min(168, int(raw)))
    except ValueError:
        return DEFAULT_GRACE_HOURS


def convert_usd_to_currency(amount_usd: Decimal, currency: str) -> Decimal:
    curr = (currency or "USD").strip().upper()
    if curr != "KHR":
        return Decimal(str(amount_usd)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    rate = Decimal(str(get_khr_exchange_rate()))
    raw_khr = (Decimal(str(amount_usd)) * rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    if raw_khr <= 0:
        return Decimal("0.00")
    rounded_hundreds = int(((raw_khr + Decimal("50")) // Decimal("100")) * Decimal("100"))
    rounded_hundreds = max(100, rounded_hundreds)
    return Decimal(str(rounded_hundreds)).quantize(Decimal("0.01"))


def validate_promo_code(
    db: Session,
    raw_code: Optional[str],
    user_id: int,
    plan_id: str,
) -> Tuple[bool, str, Optional[PromoCode]]:
    code = str(raw_code or "").strip().upper()
    if not code:
        return False, "No promo code provided.", None

    promo = db.query(PromoCode).filter(PromoCode.code == code).first()
    if not promo or not promo.is_active:
        return False, "Promo code is invalid or inactive.", None

    now_utc = _utc_now()
    starts = _normalize_utc(promo.starts_at)
    expires = _normalize_utc(promo.expires_at)
    if starts and now_utc < starts:
        return False, "Promo code is not active yet.", None
    if expires and now_utc >= expires:
        return False, "Promo code has expired.", None

    if promo.max_redemptions is not None and int(promo.redemptions_count or 0) >= int(promo.max_redemptions):
        return False, "Promo code redemption limit has been reached.", None

    if promo.applicable_plan_ids:
        allowed = {str(p).strip().lower() for p in promo.applicable_plan_ids}
        if plan_id.strip().lower() not in allowed:
            return False, f"Promo code does not apply to plan '{plan_id}'.", None

    existing_use = db.query(PromoRedemption).filter(
        PromoRedemption.promo_code_id == promo.id,
        PromoRedemption.user_id == user_id,
    ).first()
    if existing_use:
        return False, "You have already redeemed this promo code.", None

    return True, "Promo code is valid.", promo


def calculate_checkout_quote(
    db: Session,
    user_id: int,
    plan_id: str,
    currency: str = "USD",
    promo_code: Optional[str] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    curr = (currency or "USD").strip().upper()
    if curr not in ("USD", "KHR"):
        return False, f"Unsupported checkout currency '{curr}'. Use USD or KHR.", {}

    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == plan_id).first()
    if not plan or not plan.is_active:
        return False, "Selected plan not found or unavailable.", {}

    original_usd = Decimal(str(plan.amount or plan.price_usd or 0)).quantize(Decimal("0.01"))
    if original_usd <= 0:
        return False, "This is a free plan; no payment required.", {
            "configured": True,
            "plan_id": plan_id,
            "price_usd": 0.0,
            "status": "FREE_PLAN",
        }

    now_utc = _utc_now()
    sub = db.query(UserSubscription).filter(UserSubscription.user_id == user_id).first()
    current_plan = (
        db.query(SubscriptionPlan).filter(SubscriptionPlan.id == sub.plan_id).first()
        if sub and sub.plan_id
        else None
    )

    billing_action = "NEW"
    proration_credit_usd = Decimal("0.00")
    unused_days = 0
    current_exp_utc = _normalize_utc(sub.current_period_expires_at) if sub else None
    current_start_utc = _normalize_utc(sub.current_period_starts_at) if sub else None
    has_active_paid = bool(
        sub
        and sub.plan_id != "free_trial"
        and sub.status == "active_paid"
        and current_exp_utc
        and current_exp_utc > now_utc
    )

    duration_days = get_plan_duration_days(plan)
    estimated_expires = now_utc + datetime.timedelta(days=duration_days)

    if has_active_paid and current_plan:
        cur_rank = get_plan_rank(current_plan.id)
        tgt_rank = get_plan_rank(plan.id)
        cur_interval = str(current_plan.billing_interval or "monthly").lower()
        tgt_interval = str(plan.billing_interval or "monthly").lower()

        if plan.id == current_plan.id:
            billing_action = "EXTEND"
            estimated_expires = current_exp_utc + datetime.timedelta(days=duration_days)
        elif tgt_rank > cur_rank or (tgt_rank == cur_rank and cur_interval != "yearly" and tgt_interval == "yearly"):
            billing_action = "UPGRADE"
            total_secs = max(86400.0, (current_exp_utc - (current_start_utc or now_utc)).total_seconds())
            rem_secs = max(0.0, (current_exp_utc - now_utc).total_seconds())
            unused_days = int(rem_secs // 86400)
            fraction = Decimal(str(min(1.0, rem_secs / total_secs)))
            cur_amount = Decimal(str(current_plan.amount or current_plan.price_usd or 0))
            raw_credit = (cur_amount * fraction).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            max_credit = max(Decimal("0.00"), original_usd - MIN_PAID_USD_FLOOR)
            proration_credit_usd = min(raw_credit, max_credit)
            estimated_expires = now_utc + datetime.timedelta(days=duration_days)
        else:
            billing_action = "SCHEDULE_DOWNGRADE"
            estimated_expires = current_exp_utc + datetime.timedelta(days=duration_days)
    elif sub and sub.plan_id != "free_trial":
        billing_action = "RENEW"

    after_proration = max(MIN_PAID_USD_FLOOR, original_usd - proration_credit_usd)

    discount_usd = Decimal("0.00")
    promo_applied: Optional[str] = None
    promo_message = ""
    if promo_code and str(promo_code).strip():
        p_ok, p_msg, promo_obj = validate_promo_code(db, promo_code, user_id, plan.id)
        if not p_ok or not promo_obj:
            return False, p_msg, {"promo_error": p_msg}
        promo_applied = promo_obj.code
        promo_message = p_msg
        if promo_obj.discount_type == "fixed_usd":
            discount_usd = Decimal(str(promo_obj.discount_value or 0)).quantize(Decimal("0.01"))
        else:
            pct = min(Decimal("95"), max(Decimal("0"), Decimal(str(promo_obj.discount_value or 0))))
            discount_usd = (after_proration * pct / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        max_disc = max(Decimal("0.00"), after_proration - MIN_PAID_USD_FLOOR)
        discount_usd = min(discount_usd, max_disc)

    final_usd = max(MIN_PAID_USD_FLOOR, after_proration - discount_usd).quantize(Decimal("0.01"))
    payable_amount = convert_usd_to_currency(final_usd, curr)

    return True, "Quote calculated cleanly.", {
        "plan_id": plan.id,
        "plan_name_en": plan.name_en,
        "plan_name_kh": plan.name_kh,
        "billing_interval": plan.billing_interval,
        "duration_days": duration_days,
        "billing_action": billing_action,
        "current_plan_id": sub.plan_id if sub else "free_trial",
        "current_plan_name_en": current_plan.name_en if current_plan else None,
        "current_expires_at": current_exp_utc.isoformat() if current_exp_utc else None,
        "estimated_expires_at": estimated_expires.isoformat(),
        "unused_days_credited": unused_days,
        "original_amount_usd": float(original_usd),
        "proration_credit_usd": float(proration_credit_usd),
        "discount_amount_usd": float(discount_usd),
        "final_amount_usd": float(final_usd),
        "currency": curr,
        "khr_rate": get_khr_exchange_rate(),
        "payable_amount": float(payable_amount),
        "promo_code": promo_applied,
        "promo_message": promo_message,
        "can_schedule_free_downgrade": billing_action == "SCHEDULE_DOWNGRADE",
    }


def apply_promo_redemption_on_paid(db: Session, invoice: PaymentInvoice) -> None:
    if not getattr(invoice, "promo_code", None):
        return
    promo = db.query(PromoCode).filter(PromoCode.code == invoice.promo_code).first()
    if not promo:
        return
    exists = db.query(PromoRedemption).filter(
        PromoRedemption.promo_code_id == promo.id,
        PromoRedemption.user_id == invoice.user_id,
    ).first()
    if exists:
        return
    db.add(
        PromoRedemption(
            promo_code_id=promo.id,
            user_id=invoice.user_id,
            invoice_id=invoice.id,
            discount_applied_usd=Decimal(str(invoice.discount_amount or 0)).quantize(Decimal("0.01")),
        )
    )
    promo.redemptions_count = int(promo.redemptions_count or 0) + 1


def generate_referral_code_for_user(db: Session, user: User) -> str:
    if getattr(user, "referral_code", None):
        return user.referral_code
    for _ in range(5):
        candidate = f"ZYX-{int(user.id)}{secrets.token_hex(2).upper()}"
        clash = db.query(User.id).filter(User.referral_code == candidate).first()
        if not clash:
            user.referral_code = candidate
            db.commit()
            return candidate
    fallback = f"ZYX-{int(user.id)}-{secrets.token_hex(3).upper()}"
    user.referral_code = fallback
    db.commit()
    return fallback


def record_referral_on_signup(
    db: Session,
    new_user: User,
    referral_code: Optional[str],
    bonus_trial_days: int = 3,
) -> Tuple[bool, str, int]:
    code = str(referral_code or "").strip().upper()
    if not code:
        return False, "No referral code supplied.", 0

    referrer = db.query(User).filter(User.referral_code == code, User.deleted_at.is_(None)).first()
    if not referrer or referrer.id == new_user.id:
        return False, "Invalid referral code.", 0

    already = db.query(ReferralAttribution).filter(ReferralAttribution.referred_user_id == new_user.id).first()
    if already:
        return False, "User already attributed.", 0

    awarded = max(0, int(bonus_trial_days))
    if awarded > 0:
        sub = db.query(UserSubscription).filter(UserSubscription.user_id == new_user.id).first()
        if sub and sub.status == "trial_active" and sub.trial_expires_at:
            exp = _normalize_utc(sub.trial_expires_at)
            new_exp = exp + datetime.timedelta(days=awarded)
            sub.trial_expires_at = new_exp
            sub.current_period_expires_at = new_exp

    db.add(
        ReferralAttribution(
            referrer_user_id=referrer.id,
            referred_user_id=new_user.id,
            referral_code=code,
            reward_days_granted=0,
        )
    )
    db.add(
        AuditLog(
            actor_user_id=new_user.id,
            action="REFERRAL_ATTRIBUTED",
            target_type="user",
            target_id=str(referrer.id),
            details={"referral_code": code, "bonus_trial_days": awarded},
        )
    )
    db.commit()
    return True, f"Referral code {code} applied (+{awarded} bonus trial days).", awarded


def reward_referrer_on_paid_conversion(
    db: Session,
    invoice: PaymentInvoice,
    reward_days: int = 7,
) -> Optional[Dict[str, Any]]:
    attr = db.query(ReferralAttribution).filter(
        ReferralAttribution.referred_user_id == invoice.user_id,
        ReferralAttribution.converted_invoice_id.is_(None),
    ).first()
    if not attr:
        return None

    now_utc = _utc_now()
    attr.converted_invoice_id = invoice.id
    attr.reward_days_granted = int(reward_days)
    attr.rewarded_at = now_utc

    ref_sub = db.query(UserSubscription).filter(UserSubscription.user_id == attr.referrer_user_id).first()
    if ref_sub:
        if ref_sub.status == "active_paid" and ref_sub.current_period_expires_at:
            base = max(now_utc, _normalize_utc(ref_sub.current_period_expires_at))
            ref_sub.current_period_expires_at = base + datetime.timedelta(days=reward_days)
            ref_sub.grace_until = ref_sub.current_period_expires_at + datetime.timedelta(hours=get_grace_hours())
        elif ref_sub.status == "trial_active" and ref_sub.trial_expires_at:
            base = max(now_utc, _normalize_utc(ref_sub.trial_expires_at))
            ref_sub.trial_expires_at = base + datetime.timedelta(days=reward_days)
            ref_sub.current_period_expires_at = ref_sub.trial_expires_at
        else:
            ref_sub.plan_id = "starter"
            ref_sub.status = "active_paid"
            ref_sub.current_period_starts_at = now_utc
            ref_sub.current_period_expires_at = now_utc + datetime.timedelta(days=reward_days)
            ref_sub.grace_until = ref_sub.current_period_expires_at + datetime.timedelta(hours=get_grace_hours())
        ref_sub.updated_at = now_utc

    db.add(
        AuditLog(
            actor_user_id=attr.referrer_user_id,
            action="REFERRAL_REWARD_GRANTED",
            target_type="payment_invoice",
            target_id=str(invoice.id),
            details={"referred_user_id": invoice.user_id, "reward_days": reward_days},
        )
    )
    db.commit()

    # Best-effort Telegram notice to referrer
    try:
        tg = db.query(TelegramLink).filter(
            TelegramLink.user_id == attr.referrer_user_id,
            TelegramLink.is_linked.is_(True),
            TelegramLink.telegram_chat_id.isnot(None),
        ).first()
        if tg and str(tg.telegram_chat_id).isdigit():
            from taikry.notifications.telegram_service import telegram_service
            if getattr(telegram_service, "enabled", False) and getattr(telegram_service, "token", None):
                msg = (
                    "🎁 <b>ZYROX AI — REFERRAL BONUS AWARDED</b>\n"
                    f"🎉 អ្នកទទួលបាន <b>+{reward_days} ថ្ងៃឥតគិតថ្លៃ</b> ដោយសារមិត្តភក្តិរបស់អ្នកបានជាវគម្រោង!\n"
                    f"✨ You earned <b>+{reward_days} bonus days</b> from a referred trader upgrade."
                )
                telegram_service.send_message(msg, chat_id=str(tg.telegram_chat_id), parse_mode="HTML")
    except Exception as exc:
        logger.debug("Non-fatal referral Telegram notice error: %s", exc)

    return {"referrer_user_id": attr.referrer_user_id, "reward_days": reward_days}
