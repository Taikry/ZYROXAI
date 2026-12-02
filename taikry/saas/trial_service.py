"""
Server-Enforced 14-Day Free Trial Engine for ZYROX AI SaaS Platform.
Guarantees:
- Strict UTC timestamps on backend.
- One 14-day trial per eligible account/email (deduplicated against trial_grants).
- States: pending_verification, trial_active, trial_expired, active_paid, past_due, canceled, suspended.
- Zero fake credit card requirement.
- Server-side expiration evaluation on every protected request.
"""

import datetime
from typing import Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session

from taikry.database.session import SessionLocal
from taikry.database.models import User, UserSubscription, TrialGrantRecord, SubscriptionPlan

TRIAL_DURATION_DAYS = 14


def grant_14_day_trial(db: Session, user: Any) -> Tuple[bool, str, Optional[TrialGrantRecord]]:
    """
    Grants a server-enforced 14-day free trial to a newly registered or verified user.
    Enforces one-trial-per-account policy by checking prior grants for this email.
    """
    if isinstance(user, int):
        user = db.query(User).filter(User.id == user).first()
    if not user:
        return False, "User not found.", None
    # 1. Check existing grants by email (case-insensitive)
    normalized_email = user.email.strip().lower()
    existing_grant = db.query(TrialGrantRecord).filter(
        TrialGrantRecord.email == normalized_email
    ).first()

    if existing_grant:
        return False, "This email address has already redeemed a 14-day free trial.", existing_grant

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    expires_utc = now_utc + datetime.timedelta(days=TRIAL_DURATION_DAYS)

    # 2. Record immutable trial grant
    grant = TrialGrantRecord(
        user_id=user.id,
        email=normalized_email,
        duration_days=TRIAL_DURATION_DAYS,
        starts_at=now_utc,
        expires_at=expires_utc,
        status="ACTIVE"
    )
    db.add(grant)

    # 3. Create or update UserSubscription
    sub = db.query(UserSubscription).filter(UserSubscription.user_id == user.id).first()
    if not sub:
        sub = UserSubscription(
            user_id=user.id,
            plan_id="free_trial",
            status="trial_active",
            trial_starts_at=now_utc,
            trial_expires_at=expires_utc,
            current_period_starts_at=now_utc,
            current_period_expires_at=expires_utc
        )
        db.add(sub)
    else:
        sub.plan_id = "free_trial"
        sub.status = "trial_active"
        sub.trial_starts_at = now_utc
        sub.trial_expires_at = expires_utc
        sub.current_period_starts_at = now_utc
        sub.current_period_expires_at = expires_utc

    db.commit()
    db.refresh(grant)
    return True, f"14-Day Free Trial activated successfully until {expires_utc.strftime('%Y-%m-%d %H:%M:%S UTC')}.", grant


def get_user_trial_status(db: Session, user_id: int) -> Dict[str, Any]:
    """
    Evaluates real-time trial state, days/hours remaining, and expiration.
    Automatically transitions status to 'trial_expired' on the server when time is up.
    """
    sub = db.query(UserSubscription).filter(UserSubscription.user_id == user_id).first()
    if not sub:
        return {
            "status": "unsubscribed",
            "has_trial": False,
            "is_active": False,
            "days_remaining": 0,
            "hours_remaining": 0,
            "progress_percent": 100.0,
            "message": "No active subscription or trial found."
        }

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    # Ensure timezone awareness
    trial_expires = sub.trial_expires_at
    if trial_expires and trial_expires.tzinfo is None:
        trial_expires = trial_expires.replace(tzinfo=datetime.timezone.utc)

    trial_starts = sub.trial_starts_at
    if trial_starts and trial_starts.tzinfo is None:
        trial_starts = trial_starts.replace(tzinfo=datetime.timezone.utc)

    from taikry.saas.plan_service import get_grace_hours

    # Check trial expiry, scheduled plan switch, and paid-period expiry / grace window.
    if sub.status == "trial_active" and trial_expires:
        if now_utc >= trial_expires:
            sub.status = "trial_expired"
            db.commit()

    scheduled_change_at = normalize_paid_date(getattr(sub, "scheduled_change_at", None))
    scheduled_plan = getattr(sub, "scheduled_plan_id", None)
    paid_period_expires = sub.current_period_expires_at
    if paid_period_expires and paid_period_expires.tzinfo is None:
        paid_period_expires = paid_period_expires.replace(tzinfo=datetime.timezone.utc)
    has_paid_period = sub.current_period_starts_at is not None and sub.plan_id != "free_trial"

    if scheduled_plan and scheduled_change_at and now_utc >= scheduled_change_at:
        if paid_period_expires and paid_period_expires > scheduled_change_at and now_utc < paid_period_expires:
            # Prepaid lower-tier period now takes effect cleanly after higher tier ends.
            sub.plan_id = scheduled_plan
            sub.status = "active_paid"
            sub.scheduled_plan_id = None
            sub.scheduled_change_at = None
            db.commit()
        elif not paid_period_expires or now_utc >= paid_period_expires:
            # Scheduled switch at unpaid expiry moves user cleanly to target plan on past_due status.
            sub.plan_id = scheduled_plan
            sub.scheduled_plan_id = None
            sub.scheduled_change_at = None
            sub.status = "canceled" if sub.cancel_at_period_end else "past_due"
            db.commit()

    explicit_grace = normalize_paid_date(getattr(sub, "grace_until", None))
    effective_grace_until = explicit_grace if not sub.cancel_at_period_end else None

    if has_paid_period and sub.status in ("active_paid", "grace_period") and paid_period_expires and now_utc >= paid_period_expires:
        if (
            not sub.cancel_at_period_end
            and effective_grace_until is not None
            and now_utc < effective_grace_until
        ):
            if sub.status != "grace_period":
                sub.status = "grace_period"
                if getattr(sub, "grace_until", None) is None:
                    sub.grace_until = effective_grace_until
                db.commit()
        else:
            sub.status = "canceled" if sub.cancel_at_period_end else "past_due"
            db.commit()

    is_active = sub.status in ("trial_active", "active_paid", "grace_period")
    in_grace_period = sub.status == "grace_period"
    days_rem = 0
    hours_rem = 0
    grace_hours_remaining = 0
    progress_pct = 100.0

    if has_paid_period:
        period_starts = normalize_paid_date(sub.current_period_starts_at)
        period_expires = normalize_paid_date(sub.current_period_expires_at)
    else:
        period_starts = trial_starts
        period_expires = trial_expires

    if in_grace_period and effective_grace_until and effective_grace_until > now_utc:
        grace_hours_remaining = max(1, int((effective_grace_until - now_utc).total_seconds() // 3600))

    if period_expires and period_starts:
        total_seconds = max(1, (period_expires - period_starts).total_seconds())
        remaining_seconds = (period_expires - now_utc).total_seconds()
        if remaining_seconds > 0:
            days_rem = int(remaining_seconds // 86400)
            hours_rem = int((remaining_seconds % 86400) // 3600)
            elapsed_seconds = total_seconds - remaining_seconds
            progress_pct = round(min(100.0, max(0.0, (elapsed_seconds / total_seconds) * 100.0)), 1)
        else:
            days_rem = 0
            hours_rem = 0
            progress_pct = 100.0

    return {
        "status": sub.status,
        "plan_id": sub.plan_id,
        "has_trial": sub.trial_starts_at is not None,
        "is_active": is_active,
        "in_grace_period": in_grace_period,
        "grace_expires_at_utc": effective_grace_until.isoformat() if (has_paid_period and effective_grace_until) else None,
        "grace_hours_remaining": grace_hours_remaining,
        "scheduled_plan_id": getattr(sub, "scheduled_plan_id", None),
        "scheduled_change_at_utc": scheduled_change_at.isoformat() if scheduled_change_at else None,
        "trial_starts_at_utc": trial_starts.isoformat() if trial_starts else None,
        "trial_expires_at_utc": trial_expires.isoformat() if trial_expires else None,
        "current_period_starts_at_utc": period_starts.isoformat() if has_paid_period and period_starts else None,
        "current_period_expires_at_utc": period_expires.isoformat() if has_paid_period and period_expires else None,
        "days_remaining": days_rem,
        "hours_remaining": hours_rem,
        "progress_percent": progress_pct,
        "cancel_at_period_end": sub.cancel_at_period_end
    }


def normalize_paid_date(value: Optional[datetime.datetime]) -> Optional[datetime.datetime]:
    """Normalize legacy timezone-naive database values to UTC for comparisons."""
    if value and value.tzinfo is None:
        return value.replace(tzinfo=datetime.timezone.utc)
    return value.astimezone(datetime.timezone.utc) if value else None
