"""
Persistent Price Alerts Service for ZYROX AI Market Intelligence.
Manages user-created target price triggers across all watchlist symbols,
evaluates active alerts in real time against verified market quotes, and
dispatches alerts both to the dashboard notification stream and to linked
private Telegram chats.
"""

from __future__ import annotations

import datetime
import html
import logging
from typing import Any, Dict, List, Optional, Set
from sqlalchemy.orm import Session

from taikry.database.models import PriceAlert, TelegramLink, NotificationPreferences

logger = logging.getLogger("taikry.price_alerts")


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def serialize_price_alert(alert: PriceAlert) -> Dict[str, Any]:
    return {
        "id": alert.id,
        "user_id": alert.user_id,
        "symbol": alert.symbol,
        "condition": alert.condition,
        "target_price": float(alert.target_price),
        "note": alert.note,
        "notify_telegram": bool(alert.notify_telegram),
        "status": alert.status,
        "triggered_price": float(alert.triggered_price) if alert.triggered_price is not None else None,
        "triggered_at": alert.triggered_at.isoformat() if alert.triggered_at else None,
        "acknowledged": bool(alert.acknowledged),
        "telegram_sent": bool(alert.telegram_sent),
        "created_at": alert.created_at.isoformat() if alert.created_at else None,
    }


def create_price_alert(
    db: Session,
    user_id: int,
    symbol: str,
    condition: str,
    target_price: float,
    note: Optional[str] = None,
    notify_telegram: bool = True,
) -> PriceAlert:
    clean_sym = str(symbol or "").strip().upper()
    if not clean_sym or len(clean_sym) > 20:
        raise ValueError("Invalid symbol for price alert.")

    clean_cond = str(condition or "").strip().upper()
    if clean_cond not in ("ABOVE", "BELOW"):
        raise ValueError("Condition must be ABOVE or BELOW.")

    price_val = float(target_price)
    if price_val <= 0:
        raise ValueError("Target price must be positive.")

    clean_note = note.strip()[:240] if isinstance(note, str) and note.strip() else None

    alert = PriceAlert(
        user_id=user_id,
        symbol=clean_sym,
        condition=clean_cond,
        target_price=price_val,
        note=clean_note,
        notify_telegram=bool(notify_telegram),
        status="ARMED",
        acknowledged=False,
        telegram_sent=False,
        created_at=_utc_now(),
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def list_price_alerts(
    db: Session,
    user_id: int,
    status_filter: Optional[str] = None,
    limit: int = 50,
) -> Dict[str, Any]:
    q = db.query(PriceAlert).filter(PriceAlert.user_id == user_id)
    if status_filter and status_filter.strip().upper() != "ALL":
        q = q.filter(PriceAlert.status == status_filter.strip().upper())
    rows = q.order_by(PriceAlert.created_at.desc(), PriceAlert.id.desc()).limit(max(1, min(limit, 100))).all()

    unack = (
        db.query(PriceAlert)
        .filter(
            PriceAlert.user_id == user_id,
            PriceAlert.status == "TRIGGERED",
            PriceAlert.acknowledged == False,
        )
        .order_by(PriceAlert.triggered_at.desc(), PriceAlert.id.desc())
        .all()
    )

    link_rec = db.query(TelegramLink).filter(
        TelegramLink.user_id == user_id,
        TelegramLink.is_linked == True,
        TelegramLink.telegram_chat_id.isnot(None),
    ).first()

    return {
        "status": "SUCCESS",
        "alerts": [serialize_price_alert(a) for a in rows],
        "unacknowledged_triggered": [serialize_price_alert(a) for a in unack],
        "telegram_linked": bool(link_rec),
        "armed_count": sum(1 for a in rows if a.status == "ARMED"),
    }


def delete_price_alert(db: Session, user_id: int, alert_id: int) -> bool:
    alert = db.query(PriceAlert).filter(
        PriceAlert.id == alert_id,
        PriceAlert.user_id == user_id,
    ).first()
    if not alert:
        return False
    db.delete(alert)
    db.commit()
    return True


def acknowledge_price_alerts(
    db: Session,
    user_id: int,
    alert_ids: Optional[List[int]] = None,
) -> int:
    q = db.query(PriceAlert).filter(
        PriceAlert.user_id == user_id,
        PriceAlert.status == "TRIGGERED",
        PriceAlert.acknowledged == False,
    )
    if alert_ids:
        q = q.filter(PriceAlert.id.in_(alert_ids))
    rows = q.all()
    for row in rows:
        row.acknowledged = True
    if rows:
        db.commit()
    return len(rows)


def get_open_alert_symbols(db: Session) -> Set[str]:
    rows = (
        db.query(PriceAlert.symbol)
        .filter(PriceAlert.status == "ARMED")
        .distinct()
        .all()
    )
    return {str(r[0]).strip().upper() for r in rows if r and r[0]}


def _dispatch_telegram_price_alert(db: Session, alert: PriceAlert, live_price: float) -> bool:
    """Sends triggered alert to user's verified linked Telegram chat when enabled."""
    if not alert.notify_telegram:
        return False

    link_rec = db.query(TelegramLink).filter(
        TelegramLink.user_id == alert.user_id,
        TelegramLink.is_linked == True,
        TelegramLink.telegram_chat_id.isnot(None),
    ).first()
    if not link_rec or not link_rec.telegram_chat_id:
        return False

    prefs = db.query(NotificationPreferences).filter(
        NotificationPreferences.user_id == alert.user_id
    ).first()
    if prefs and prefs.signal_generated is False:
        return False

    try:
        from taikry.notifications.telegram_service import telegram_service
        if not telegram_service.enabled or not telegram_service.token:
            return False

        sym_esc = html.escape(alert.symbol)
        cond_label = "Crossed ABOVE" if alert.condition == "ABOVE" else "Crossed BELOW"
        note_line = f"\n📝 <b>Note:</b> {html.escape(alert.note)}" if alert.note else ""
        msg = (
            f"🔔 <b>ZYROX PRICE ALERT TRIGGERED</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📊 <b>Symbol:</b> <code>{sym_esc}</code>\n"
            f"⚡ <b>Trigger:</b> {cond_label} <code>{alert.target_price:.6g}</code>\n"
            f"💵 <b>Live Price:</b> <code>{live_price:.6g}</code>"
            f"{note_line}\n"
            f"⏱️ <i>UTC: {_utc_now().strftime('%Y-%m-%d %H:%M:%S')}</i>"
        )
        return bool(telegram_service.send_message(msg, chat_id=str(link_rec.telegram_chat_id)))
    except Exception as exc:
        logger.warning("Price alert Telegram dispatch warning (alert_id=%s): %s", alert.id, exc)
        return False


def evaluate_price_alerts_against_prices(db: Session, live_prices: Dict[str, float]) -> int:
    """
    Evaluates all ARMED PriceAlerts against verified fresh live_prices.
    Marks matched alerts as TRIGGERED atomically and dispatches Telegram if linked.
    """
    if not live_prices:
        return 0

    norm_prices = {str(k).strip().upper(): float(v) for k, v in live_prices.items() if v and float(v) > 0}
    if not norm_prices:
        return 0

    armed_alerts = (
        db.query(PriceAlert)
        .filter(
            PriceAlert.status == "ARMED",
            PriceAlert.symbol.in_(list(norm_prices.keys())),
        )
        .all()
    )
    if not armed_alerts:
        return 0

    triggered_list: List[PriceAlert] = []
    now_utc = _utc_now()
    for alert in armed_alerts:
        live_px = norm_prices.get(str(alert.symbol).upper())
        if live_px is None or live_px <= 0:
            continue
        hit = (
            (alert.condition == "ABOVE" and live_px >= float(alert.target_price))
            or (alert.condition == "BELOW" and live_px <= float(alert.target_price))
        )
        if not hit:
            continue

        alert.status = "TRIGGERED"
        alert.triggered_price = round(float(live_px), 8)
        alert.triggered_at = now_utc
        alert.acknowledged = False
        triggered_list.append(alert)

    if not triggered_list:
        return 0

    db.commit()

    sent_any = False
    for alert in triggered_list:
        if _dispatch_telegram_price_alert(db, alert, float(alert.triggered_price or 0.0)):
            alert.telegram_sent = True
            sent_any = True
    if sent_any:
        db.commit()

    return len(triggered_list)
