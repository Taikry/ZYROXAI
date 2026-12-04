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


# ---------------------------------------------------------------------------
# Smart AI Plan Upgrades: Tier Model Routing, Cost Accounting & Plan Advisor
# ---------------------------------------------------------------------------

TIER0_AI_PROVIDERS = [
    "auto",
    "freellmapi",
    "groq",
    "gemini",
    "deepseek",
    "openrouter",
    "quant",
    "math",
    "fast",
]
PRO_AI_PROVIDERS = ["claude", "openai", "anyrouter", "orcarouter", "manus"]
PREMIUM_AI_PROVIDERS = ["ensemble"]

AI_PROVIDER_MIN_TIER = {p: "pro" for p in PRO_AI_PROVIDERS}
AI_PROVIDER_MIN_TIER.update({p: "premium" for p in PREMIUM_AI_PROVIDERS})

_MODEL_COST_PER_1M_USD = (
    ("claude", 4.50),
    ("manus", 3.00),
    ("openai", 2.50),
    ("gpt-4", 2.50),
    ("deepseek", 0.55),
    ("gemini", 0.35),
    ("gpt-oss", 0.20),
    ("groq", 0.20),
    ("qwen", 0.20),
    ("llama", 0.20),
    ("freellmapi", 0.15),
    ("orcarouter", 0.45),
    ("anyrouter", 0.45),
)
_ZERO_COST_MODEL_TOKENS = (
    "quant",
    "deterministic",
    "python_technical",
    "institutional_14_agent_engine",
    "unavailable",
    "market_assistant",
    "multi_agent_fleet",
)


def get_ai_routing_policy(plan_id: Optional[str], role: str = "trader") -> Dict[str, Any]:
    """
    Returns tier-aware AI model access rules and recommended default route.
    Admins bypass subscription tier gating for operational diagnostics.
    """
    role_norm = str(role or "trader").strip().lower()
    is_admin = role_norm in ("admin", "super_admin")
    rank = 99 if is_admin else get_plan_rank(plan_id)

    allowed = list(TIER0_AI_PROVIDERS)
    if rank >= 2:
        allowed.extend(PRO_AI_PROVIDERS)
    if rank >= 3:
        allowed.extend(PREMIUM_AI_PROVIDERS)

    locked: Dict[str, str] = {}
    for prov, min_tier in AI_PROVIDER_MIN_TIER.items():
        if prov not in allowed:
            locked[prov] = min_tier

    if rank >= 3:
        default_route = "ensemble"
    elif rank == 2:
        default_route = "anyrouter"
    elif rank == 1:
        default_route = "groq"
    else:
        default_route = "freellmapi"

    return {
        "tier_rank": rank,
        "is_admin_bypass": is_admin,
        "allowed_providers": allowed,
        "locked_providers": locked,
        "default_auto_route": default_route,
    }


def check_ai_provider_access(
    plan_id: Optional[str],
    requested_provider: Optional[str],
    role: str = "trader",
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Validates whether the user's current plan permits the requested AI engine.
    Returns (allowed, reason_message, metadata_dict).
    """
    prov = str(requested_provider or "auto").strip().lower() or "auto"
    policy = get_ai_routing_policy(plan_id, role=role)

    if policy["is_admin_bypass"] or prov in policy["allowed_providers"]:
        effective = prov
        return True, "AI provider permitted.", {
            "requested_provider": prov,
            "effective_provider": effective,
            "policy": policy,
        }

    # Unknown custom labels fall back safely unless explicitly listed as locked
    if prov not in AI_PROVIDER_MIN_TIER:
        return True, "AI provider permitted.", {
            "requested_provider": prov,
            "effective_provider": "auto",
            "policy": policy,
        }

    min_tier = AI_PROVIDER_MIN_TIER[prov]
    min_tier_en = "Institutional Elite" if min_tier == "premium" else "Pro Trader"
    min_tier_kh = "Institutional Elite" if min_tier == "premium" else "Pro Trader"
    reason = (
        f"AI engine '{prov}' requires the {min_tier_en} plan or higher "
        f"(ម៉ាស៊ីន AI '{prov}' ត្រូវការគម្រោង {min_tier_kh} ឡើងទៅ) — upgrade at /billing?plan={min_tier}."
    )
    return False, reason, {
        "requested_provider": prov,
        "required_plan": min_tier,
        "upgrade_url": f"/billing?plan={min_tier}",
        "policy": policy,
    }


def estimate_llm_cost_usd(
    model_used: Optional[str],
    tokens_used: int = 0,
    prompt_chars: int = 0,
    completion_chars: int = 0,
) -> Tuple[int, float]:
    """
    Normalizes token count (from explicit telemetry or char-length fallback) and
    estimates USD cost using conservative model-family pricing.
    Deterministic quantitative engines record $0.00 AI spend.
    """
    model_low = str(model_used or "").strip().lower()
    if any(z in model_low for z in _ZERO_COST_MODEL_TOKENS):
        return 0, 0.0

    tok = max(0, int(tokens_used or 0))
    if tok == 0 and (prompt_chars > 0 or completion_chars > 0):
        tok = max(1, (max(0, int(prompt_chars)) + max(0, int(completion_chars))) // 4)
    if tok == 0:
        return 0, 0.0

    rate_per_1m = 0.50
    for key, rate in _MODEL_COST_PER_1M_USD:
        if key in model_low:
            rate_per_1m = rate
            break

    cost_usd = (tok / 1_000_000.0) * rate_per_1m
    return tok, round(cost_usd, 6)


def compute_smart_upgrade_hint(entitlements: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Produces a contextual, non-intrusive upgrade hint when a trader approaches
    daily quota limits (>= 80%) or nears the end of a free trial.
    """
    plan = entitlements.get("plan") or {}
    plan_id = str(plan.get("id") or "free_trial")
    rank = get_plan_rank(plan_id)
    if rank >= 3:
        return None

    quotas = entitlements.get("quotas") or {}
    scans_max = max(1, int(quotas.get("max_ai_scans_per_day") or 1))
    scans_used = max(0, int(quotas.get("standard_scans_used_today") or 0))
    deep_max = max(1, int(quotas.get("max_deep_analysis_per_day") or 1))
    deep_used = max(0, int(quotas.get("deep_analysis_used_today") or 0))

    scan_pct = round((scans_used / scans_max) * 100.0, 1)
    deep_pct = round((deep_used / deep_max) * 100.0, 1) if quotas.get("max_deep_analysis_per_day", 0) > 0 else 0.0
    max_pct = min(100.0, max(scan_pct, deep_pct))
    days_left = quotas.get("days_remaining")

    next_plan = "starter" if rank == 0 else ("pro" if rank == 1 else "premium")
    next_name_en = {"starter": "Starter Trader", "pro": "Pro Trader", "premium": "Institutional Elite"}[next_plan]
    next_name_kh = next_name_en

    if max_pct >= 100.0:
        trigger = "quota_exhausted"
    elif max_pct >= 80.0:
        trigger = "quota_near_limit"
    elif plan_id == "free_trial" and (max_pct >= 50.0 or (days_left is not None and int(days_left) <= 3)):
        trigger = "trial_conversion"
    else:
        return None

    return {
        "trigger": trigger,
        "utilization_pct": max_pct,
        "recommended_plan_id": next_plan,
        "recommended_plan_name_en": next_name_en,
        "recommended_plan_name_kh": next_name_kh,
        "upgrade_url": f"/billing?plan={next_plan}",
        "message_en": (
            f"You have used {int(max_pct)}% of today's AI capacity. "
            f"Upgrade to {next_name_en} to unlock higher limits and deeper AI engines."
        ),
        "message_kh": (
            f"អ្នកបានប្រើប្រាស់ {int(max_pct)}% នៃកូតា AI ថ្ងៃនេះហើយ។ "
            f"ដំឡើងទៅគម្រោង {next_name_kh} ដើម្បីបង្កើនកូតា និងម៉ាស៊ីន AI កម្រិតខ្ពស់។"
        ),
    }


def _serialize_plan_option(plan: SubscriptionPlan, currency: str) -> Dict[str, Any]:
    cur = "KHR" if str(currency or "USD").upper() == "KHR" else "USD"
    return {
        "id": plan.id,
        "name_en": plan.name_en,
        "name_kh": plan.name_kh,
        "price_usd": round(float(plan.amount or 0.0), 2),
        "price_display": float(convert_usd_to_currency(Decimal(str(plan.amount or 0.0)), cur)),
        "currency": cur,
        "billing_interval": plan.billing_interval,
        "max_ai_scans_per_day": plan.max_ai_scans_per_day,
        "max_deep_analysis_per_day": plan.max_deep_analysis_per_day,
        "backtesting_enabled": bool(plan.backtesting_enabled),
        "agent_debate_enabled": bool(plan.agent_debate_enabled),
        "telegram_alerts_enabled": bool(plan.telegram_alerts_enabled),
    }


def recommend_best_plan(
    db: Session,
    user_id: Optional[int] = None,
    daily_scans: Optional[int] = None,
    needs_backtest: Optional[bool] = None,
    needs_debate: Optional[bool] = None,
    style: Optional[str] = None,
    billing_cycle: str = "monthly",
    currency: str = "USD",
    promo_code: Optional[str] = None,
) -> Dict[str, Any]:
    """
    AI Plan Advisor: evaluates either live user telemetry (AIUsageRecord + Watchlists)
    or explicit trader workflow criteria to recommend the best ZYROX plan + runner-up,
    complete with bilingual EN/KH rationale and prorated USD/KHR quote.
    """
    from taikry.database.models import AIUsageRecord, UserWatchlist

    now = datetime.datetime.now(datetime.timezone.utc)
    cutoff_7d = now - datetime.timedelta(days=7)

    observed_scans_7d = 0
    observed_deep_7d = 0
    observed_watchlists = 0
    current_plan_id = None

    if user_id:
        observed_scans_7d = (
            db.query(AIUsageRecord)
            .filter(AIUsageRecord.user_id == user_id, AIUsageRecord.created_at >= cutoff_7d)
            .count()
        )
        observed_deep_7d = (
            db.query(AIUsageRecord)
            .filter(
                AIUsageRecord.user_id == user_id,
                AIUsageRecord.request_type == "deep_analysis",
                AIUsageRecord.created_at >= cutoff_7d,
            )
            .count()
        )
        observed_watchlists = db.query(UserWatchlist).filter(UserWatchlist.user_id == user_id).count()
        sub = (
            db.query(UserSubscription)
            .filter(UserSubscription.user_id == user_id)
            .order_by(UserSubscription.id.desc())
            .first()
        )
        if sub:
            current_plan_id = sub.plan_id

    observed_avg_daily = int(round(observed_scans_7d / 7.0)) if observed_scans_7d > 0 else 0
    effective_scans = int(daily_scans) if daily_scans is not None else max(observed_avg_daily, 6)
    style_low = str(style or "").strip().lower()
    want_debate = bool(needs_debate) if needs_debate is not None else (observed_deep_7d >= 10)
    want_backtest = bool(needs_backtest) if needs_backtest is not None else False
    cycle = "annual" if str(billing_cycle or "monthly").strip().lower() in ("annual", "yearly", "year") else "monthly"
    norm_currency = "KHR" if str(currency or "USD").strip().upper() == "KHR" else "USD"

    if want_debate or effective_scans >= 30 or observed_deep_7d >= 14 or style_low in ("institutional", "elite", "desk", "heavy"):
        rec_base, runner_base = "premium", "pro"
    elif want_backtest or effective_scans >= 12 or observed_watchlists >= 2 or style_low in ("intraday", "active", "pro", "swing"):
        rec_base, runner_base = "pro", "starter"
    else:
        rec_base, runner_base = "starter", "pro"

    rec_id = f"{rec_base}_yearly" if cycle == "annual" else rec_base
    runner_id = f"{runner_base}_yearly" if cycle == "annual" else runner_base

    plans_by_id = {
        p.id: p
        for p in db.query(SubscriptionPlan).filter(SubscriptionPlan.id.in_([rec_id, runner_id, rec_base, runner_base])).all()
    }
    rec_plan = plans_by_id.get(rec_id) or plans_by_id.get(rec_base)
    runner_plan = plans_by_id.get(runner_id) or plans_by_id.get(runner_base)

    quote: Optional[Dict[str, Any]] = None
    if rec_plan and user_id:
        ok, _, q = calculate_checkout_quote(db, user_id, rec_plan.id, currency=norm_currency, promo_code=promo_code)
        if ok:
            quote = q
    if rec_plan and not quote:
        gross_usd = round(float(rec_plan.amount or 0.0), 2)
        disp = float(convert_usd_to_currency(Decimal(str(gross_usd)), norm_currency))
        quote = {
            "plan_id": rec_plan.id,
            "plan_name_en": rec_plan.name_en,
            "plan_name_kh": rec_plan.name_kh,
            "billing_action": "NEW",
            "currency": norm_currency,
            "gross_amount_usd": gross_usd,
            "final_amount_usd": gross_usd,
            "payable_amount": disp,
            "final_amount_display": disp,
            "proration_credit_usd": 0.0,
            "discount_amount_usd": 0.0,
        }

    reasons_en = []
    reasons_kh = []
    if rec_base == "premium":
        reasons_en.append(f"Supports {effective_scans}+ daily scans, Multi-Agent Debate, and configured frontier ensemble routing.")
        reasons_kh.append(f"គាំទ្រការស្កេន {effective_scans}+ ដង/ថ្ងៃ ការពិភាក្សា Multi-Agent និងម៉ាស៊ីន AI Ensemble កម្រិតខ្ពស់។")
    elif rec_base == "pro":
        reasons_en.append(f"Fits {effective_scans} daily scans with Strategy Backtesting and Claude / OpenAI / AnyRouter engines.")
        reasons_kh.append(f"សមស្របសម្រាប់ការស្កេន {effective_scans} ដង/ថ្ងៃ ជាមួយមុខងារ Backtest និងម៉ាស៊ីន AI Claude / OpenAI / AnyRouter។")
    else:
        reasons_en.append(f"Cost-efficient entry plan for {effective_scans} daily scans with Strategy Backtesting and Telegram alerts.")
        reasons_kh.append(f"គម្រោងសន្សំសំចៃសម្រាប់ការស្កេន {effective_scans} ដង/ថ្ងៃ រួមទាំង Backtest និង Telegram alerts។")

    if cycle == "annual":
        reasons_en.append("Annual billing saves ~20% vs monthly renewals.")
        reasons_kh.append("ការបង់ប្រចាំឆ្នាំជួយសន្សំប្រមាណ 20% ធៀបនឹងការបង់ប្រចាំខែ។")
    if quote and float(quote.get("proration_credit_usd") or 0) > 0:
        credit_usd = float(quote["proration_credit_usd"])
        if norm_currency == "KHR":
            credit_khr = int(convert_usd_to_currency(Decimal(str(credit_usd)), "KHR"))
            reasons_en.append(f"Includes -${credit_usd:.2f} USD (-{credit_khr:,} ៛ KHR) credit from your active plan.")
            reasons_kh.append(f"រួមបញ្ចូលការកាត់បន្ថយឥណទាន -${credit_usd:.2f} USD (-{credit_khr:,} ៛) ពីគម្រោងបច្ចុប្បន្ន។")
        else:
            reasons_en.append(f"Includes -${credit_usd:.2f} USD credit from your active plan.")
            reasons_kh.append(f"រួមបញ្ចូលការកាត់បន្ថយឥណទាន -${credit_usd:.2f} USD ពីគម្រោងបច្ចុប្បន្ន។")

    return {
        "recommended_plan_id": rec_plan.id if rec_plan else rec_id,
        "runner_up_plan_id": runner_plan.id if runner_plan else runner_id,
        "current_plan_id": current_plan_id,
        "billing_cycle": cycle,
        "currency": norm_currency,
        "recommended_plan": _serialize_plan_option(rec_plan, norm_currency) if rec_plan else None,
        "runner_up_plan": _serialize_plan_option(runner_plan, norm_currency) if runner_plan else None,
        "telemetry_used": {
            "observed_scans_7d": observed_scans_7d,
            "observed_deep_7d": observed_deep_7d,
            "observed_watchlists": observed_watchlists,
            "effective_daily_scans": effective_scans,
            "needs_backtest": want_backtest,
            "needs_debate": want_debate,
        },
        "reasons_en": reasons_en,
        "reasons_kh": reasons_kh,
        "quote": quote,
    }

