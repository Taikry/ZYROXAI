"""
Bakong Open API & KHQR Subscription Billing Service for ZYROX AI
================================================================
Implements:
1. EMVCo KHQR Standard (Cambodia National Payment Network) dynamic QR generation
2. CRC16-CCITT-FALSE checksum calculation
3. MD5 transaction hash computation
4. Offline Base64 QR code image rendering (no external dependency or CDN needed)
5. Bakong Open API `/v1/check_transaction_by_md5` verification
6. Subscription entitlement activation and idempotent audit logging
"""

import os
import io
import time
import base64
import hashlib
import logging
import datetime
import urllib.parse
from decimal import Decimal
from typing import Dict, Any, Tuple, Optional
import requests
from sqlalchemy.orm import Session
from sqlalchemy import text

from taikry.config import (
    BAKONG_KHQR_ACCOUNT,
    APP_NAME
)
from taikry.database.models import (
    User,
    UserRole,
    UserSubscription,
    SubscriptionPlan,
    PaymentInvoice,
    PaymentTransaction,
    PaymentWebhookEvent,
    TelegramLink
)

logger = logging.getLogger("taikry.saas.bakong_service")

# Configuration from environment variables
BAKONG_API_URL = os.getenv("BAKONG_API_URL", "https://api-bakong.nbc.gov.kh").strip().rstrip("/")
BAKONG_API_TOKEN = os.getenv("BAKONG_API_TOKEN", os.getenv("BAKONG_DEVELOPER_TOKEN", "")).strip()
BAKONG_ACCOUNT_ID = os.getenv("BAKONG_ACCOUNT_ID", os.getenv("BAKONG_KHQR_ACCOUNT", "")).strip()
BAKONG_MERCHANT_NAME = os.getenv("BAKONG_MERCHANT_NAME", "ZYROX AI").strip()
BAKONG_MERCHANT_CITY = os.getenv("BAKONG_MERCHANT_CITY", "Phnom Penh").strip()
BAKONG_CURRENCY = os.getenv("BAKONG_CURRENCY", "USD").strip().upper()
BAKONG_TIMEOUT_SECONDS = int(os.getenv("BAKONG_TIMEOUT_SECONDS", "10"))


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _normalize_utc(value: Optional[datetime.datetime]) -> Optional[datetime.datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=datetime.timezone.utc)
    return value.astimezone(datetime.timezone.utc)


def _clean_env_credential(name: str, default: str = "") -> str:
    """Ignore copied .env.example placeholder strings so unconfigured vars stay disabled."""
    value = os.getenv(name, default).strip()
    lowered = value.lower()
    if any(marker in lowered for marker in ("your_", "_here", "change-this", "change_this", "placeholder", "replace_me")):
        return ""
    return value


def calculate_crc16_ccitt(payload: str) -> str:
    """
    Calculates EMVCo CRC16-CCITT-FALSE checksum.
    Polynomial: 0x1021, Initial: 0xFFFF.
    Calculated over the entire payload ending with '6304'.
    """
    crc = 0xFFFF
    for char in payload:
        crc ^= ord(char) << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc = crc << 1
            crc &= 0xFFFF
    return f"{crc:04X}"


def format_tlv(tag: str, value: str) -> str:
    """Formats Tag-Length-Value with 2-digit length."""
    return f"{tag}{len(value):02d}{value}"


class BakongService:
    """National Bank of Cambodia (NBC) Bakong Open API & KHQR Engine."""

    @staticmethod
    def is_configured() -> bool:
        """Returns True if merchant account ID and API token are provided."""
        account = _clean_env_credential("BAKONG_ACCOUNT_ID") or _clean_env_credential("BAKONG_KHQR_ACCOUNT")
        token = _clean_env_credential("BAKONG_API_TOKEN") or _clean_env_credential("BAKONG_DEVELOPER_TOKEN")
        return bool(account and token)

    @staticmethod
    def get_status() -> Dict[str, Any]:
        """Returns live status of the Bakong Open API integration."""
        account = _clean_env_credential("BAKONG_ACCOUNT_ID") or _clean_env_credential("BAKONG_KHQR_ACCOUNT")
        token = _clean_env_credential("BAKONG_API_TOKEN") or _clean_env_credential("BAKONG_DEVELOPER_TOKEN")
        api_url = os.getenv("BAKONG_API_URL", "https://api-bakong.nbc.gov.kh").strip().rstrip("/")
        env = "sandbox" if "sandbox" in api_url.lower() or "sit-" in api_url.lower() or "dev" in api_url.lower() else "production"

        return {
            "provider": "bakong",
            "name": "Bakong Open API (KHQR)",
            "checkout_available": bool(account and token),
            "environment": env,
            "api_url": api_url,
            "account_id": account,
            "merchant_name": os.getenv("BAKONG_MERCHANT_NAME", "ZYROX AI").strip(),
            "merchant_city": os.getenv("BAKONG_MERCHANT_CITY", "Phnom Penh").strip(),
            "currency": os.getenv("BAKONG_CURRENCY", "USD").strip().upper(),
            "has_token": bool(token),
            "has_account": bool(account)
        }

    @staticmethod
    def generate_khqr_string(
        account_id: str,
        amount: float,
        currency: str = "USD",
        bill_number: str = "INV-001",
        merchant_name: str = "ZYROX AI",
        merchant_city: str = "Phnom Penh",
        store_label: str = "ZYROX AI",
        terminal_label: str = "Web",
        account_type: Optional[str] = None,
        merchant_id: Optional[str] = None,
        acquiring_bank: Optional[str] = None,
        expiration_days: int = 1,
        timestamp_ms: Optional[int] = None,
    ) -> str:
        """
        Generates dynamic EMVCo KHQR string according to NBC Bakong specification.
        Uses Tag 29 for individual Bakong IDs (e.g. user@bkrt) and Tag 30 only
        when merchant account mode is explicitly requested.
        """
        resolved_type = (account_type or os.getenv("BAKONG_ACCOUNT_TYPE", "individual")).strip().lower()
        resolved_merchant_id = (merchant_id or os.getenv("BAKONG_MERCHANT_ID", "")).strip()
        resolved_bank = (acquiring_bank or os.getenv("BAKONG_ACQUIRING_BANK", "")).strip()

        if resolved_type == "merchant" or (resolved_merchant_id and resolved_bank):
            sub_fields = format_tlv("00", account_id) + format_tlv("01", resolved_merchant_id or account_id)
            if resolved_bank:
                sub_fields += format_tlv("02", resolved_bank[:32])
            account_tag = format_tlv("30", sub_fields)
        else:
            # Tag 29: Individual Bakong Account Information
            account_tag = format_tlv("29", format_tlv("00", account_id))

        payload_indicator = format_tlv("00", "01")
        point_of_init = format_tlv("01", "12")  # 12 = Dynamic QR (with transaction amount)
        mcc = format_tlv("52", "5999")  # 5999 = Miscellaneous & Specialty Retail / Software
        curr_upper = currency.strip().upper()
        curr_code = "840" if curr_upper == "USD" else "116"
        currency_field = format_tlv("53", curr_code)
        amount_str = str(int(round(float(amount)))) if curr_code == "116" else f"{float(amount):.2f}"
        amount_field = format_tlv("54", amount_str)
        country = format_tlv("58", "KH")
        name = format_tlv("59", (merchant_name or "ZYROX AI")[:25])
        city = format_tlv("60", (merchant_city or "Phnom Penh")[:15])

        # Tag 62: Additional Data Field Template (01=bill, 03=store, 07=terminal)
        sub_bill = format_tlv("01", bill_number[:25])
        sub_store = format_tlv("03", (store_label or "ZYROX AI")[:25])
        sub_term = format_tlv("07", (terminal_label or "Web")[:25])
        tag_62 = format_tlv("62", sub_bill + sub_store + sub_term)

        # Tag 99: Dynamic KHQR creation and expiration timestamps in epoch milliseconds
        now_ms = int(timestamp_ms if timestamp_ms is not None else time.time() * 1000)
        exp_ms = now_ms + max(1, int(expiration_days)) * 86_400_000
        tag_99 = format_tlv("99", format_tlv("00", str(now_ms)) + format_tlv("01", str(exp_ms)))

        # Base payload ending with Tag 63 identifier '6304'
        base_payload = (
            payload_indicator
            + point_of_init
            + account_tag
            + mcc
            + currency_field
            + amount_field
            + country
            + name
            + city
            + tag_62
            + tag_99
            + "6304"
        )

        checksum = calculate_crc16_ccitt(base_payload)
        return base_payload + checksum

    @staticmethod
    def render_qr_data_url(khqr_string: str) -> str:
        """Renders KHQR string into a crisp base64 PNG data URL."""
        try:
            import qrcode
            qr = qrcode.QRCode(
                version=None,
                error_correction=qrcode.constants.ERROR_CORRECT_M,
                box_size=8,
                border=2,
            )
            qr.add_data(khqr_string)
            qr.make(fit=True)
            img = qr.make_image(fill_color="#000000", back_color="#ffffff")
            buf = io.BytesIO()
            img.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/png;base64,{b64}"
        except Exception as e:
            logger.error(f"Failed to render QR code image: {e}")
            return ""

    @classmethod
    def create_khqr_payload(
        cls,
        amount: float,
        currency: str = "USD",
        bill_number: str = "INV-001",
        account_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Creates full dynamic KHQR package including string, MD5, image Data URL, and mobile deeplinks.
        """
        acc = (account_id or _clean_env_credential("BAKONG_ACCOUNT_ID") or _clean_env_credential("BAKONG_KHQR_ACCOUNT")).strip()
        m_name = os.getenv("BAKONG_MERCHANT_NAME", "ZYROX AI").strip()
        m_city = os.getenv("BAKONG_MERCHANT_CITY", "Phnom Penh").strip()
        curr = (currency or os.getenv("BAKONG_CURRENCY", "USD")).strip().upper()

        khqr_str = cls.generate_khqr_string(
            account_id=acc,
            amount=amount,
            currency=curr,
            bill_number=bill_number,
            merchant_name=m_name,
            merchant_city=m_city
        )

        md5_hash = hashlib.md5(khqr_str.encode("utf-8")).hexdigest()
        qr_image = cls.render_qr_data_url(khqr_str)
        quoted_qr = urllib.parse.quote(khqr_str)

        return {
            "khqr_string": khqr_str,
            "md5_hash": md5_hash,
            "qr_image_data": qr_image,
            "deeplink_web": f"https://bakong.nbc.gov.kh/pay?qr={quoted_qr}",
            "deeplink_app": f"bakong://pay?qr={quoted_qr}",
            "amount": float(amount),
            "currency": curr,
            "bill_number": bill_number,
            "account_id": acc,
            "merchant_name": m_name,
            "merchant_city": m_city
        }

    @staticmethod
    def check_transaction_by_md5(md5_hash: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Calls Bakong Open API: POST /v1/check_transaction_by_md5
        Returns (is_paid, message, transaction_data).
        """
        api_url = os.getenv("BAKONG_API_URL", "https://api-bakong.nbc.gov.kh").strip().rstrip("/")
        token = _clean_env_credential("BAKONG_API_TOKEN") or _clean_env_credential("BAKONG_DEVELOPER_TOKEN")

        if not token:
            return False, "Bakong Open API token is not configured on the server.", None

        endpoint = f"{api_url}/v1/check_transaction_by_md5"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        payload = {"md5": md5_hash}

        try:
            resp = requests.post(
                endpoint,
                json=payload,
                headers=headers,
                timeout=BAKONG_TIMEOUT_SECONDS
            )
            try:
                data = resp.json() if resp.content else {}
            except ValueError:
                data = {}

            # responseCode == 0 indicates success / transaction completed on Bakong switch
            if resp.status_code == 200 and data.get("responseCode") == 0:
                tx_data = data.get("data") or {}
                return True, "Transaction completed successfully.", tx_data

            if resp.status_code == 401:
                return False, "Bakong Open API token is invalid or expired.", None
            if resp.status_code == 403:
                return False, "Bakong Open API request was blocked (HTTP 403). Check IP or token access.", None

            # responseCode == 1 or 404 indicates pending / transaction not found yet
            msg = data.get("responseMessage") or f"Transaction is pending or not yet scanned (HTTP {resp.status_code})."
            return False, msg, None

        except requests.exceptions.Timeout:
            logger.warning(f"Bakong Open API timed out checking MD5 {md5_hash}")
            return False, "Bakong Open API connection timed out. Please try verifying again in a moment.", None
        except Exception as e:
            logger.error(f"Bakong Open API check failed: {e}")
            return False, f"Bakong Open API check error: {str(e)}", None

    @classmethod
    def verify_and_fulfill_invoice(
        cls,
        db: Session,
        invoice_id: int,
        user_id: Optional[int] = None
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Idempotently verifies an invoice with the Bakong Open API and activates user subscription upon payment.
        """
        query = db.query(PaymentInvoice).filter(PaymentInvoice.id == invoice_id)
        if user_id:
            query = query.filter(PaymentInvoice.user_id == user_id)
        invoice = query.first()

        if not invoice:
            return False, "Invoice not found or unauthorized.", {}

        # If already paid, return idempotently
        if invoice.status == "PAID":
            sub = db.query(UserSubscription).filter(UserSubscription.user_id == invoice.user_id).first()
            return True, "Invoice is already paid and subscription is active.", {
                "invoice_id": invoice.id,
                "status": "PAID",
                "paid_at": invoice.paid_at.isoformat() if invoice.paid_at else None,
                "plan_id": invoice.plan_id,
                "subscription_status": sub.status if sub else "active_paid"
            }

        # Check transaction with Bakong Open API
        md5_hash = invoice.checkout_reference
        if not md5_hash:
            return False, "Invoice is missing checkout hash reference.", {}

        is_paid, msg, tx_data = cls.check_transaction_by_md5(md5_hash)

        if not is_paid or not tx_data:
            return False, msg, {
                "invoice_id": invoice.id,
                "status": "PENDING",
                "message": msg
            }

        # Validate paid amount and strict currency match
        paid_amount = Decimal(str(tx_data.get("amount") or 0)).quantize(Decimal("0.01"))
        expected_amount = Decimal(str(invoice.amount or 0)).quantize(Decimal("0.01"))
        expected_currency = str(invoice.currency or "USD").strip().upper()
        paid_currency = str(tx_data.get("currency") or expected_currency).strip().upper()

        if paid_currency != expected_currency:
            logger.error(
                f"Currency mismatch detected for invoice {invoice.id}: expected {expected_currency}, received {paid_currency}"
            )
            invoice.status = "REVIEW"
            invoice.updated_at = _utc_now()
            db.commit()
            return False, f"Currency mismatch: expected {expected_currency}, received {paid_currency}", {
                "invoice_id": invoice.id,
                "status": "REVIEW",
                "expected_currency": expected_currency,
                "paid_currency": paid_currency,
                "paid_amount": float(paid_amount),
            }

        if paid_amount < expected_amount:
            logger.error(
                f"Underpayment detected for invoice {invoice.id}: expected {expected_amount} {expected_currency}, received {paid_amount} {paid_currency}"
            )
            invoice.status = "REVIEW"
            invoice.updated_at = _utc_now()
            db.commit()
            return False, f"Underpayment: expected {expected_amount} {expected_currency}, received {paid_amount} {paid_currency}", {
                "invoice_id": invoice.id,
                "status": "REVIEW",
                "paid_amount": float(paid_amount),
                "paid_currency": paid_currency,
            }

        # 1. Update PaymentInvoice
        now_utc = _utc_now()
        tx_hash = str(tx_data.get("hash") or f"BAKONG-{int(time.time())}")[:64]
        invoice.status = "PAID"
        invoice.paid_at = now_utc
        invoice.provider_transaction_id = tx_hash

        # 2. Record PaymentTransaction audit ledger
        existing_tx = db.query(PaymentTransaction).filter_by(
            provider="bakong",
            provider_transaction_id=tx_hash
        ).first()

        if not existing_tx:
            pt = PaymentTransaction(
                invoice_id=invoice.id,
                provider="bakong",
                provider_transaction_id=tx_hash,
                provider_reference=tx_data.get("fromAccountId") or invoice.checkout_reference,
                amount=Decimal(str(paid_amount)).quantize(Decimal("0.01")),
                currency=paid_currency,
                status="PAID",
                verification_status="VERIFIED",
                raw_response_redacted=tx_data,
                created_at=now_utc
            )
            db.add(pt)

        # 3. Activate, Upgrade, Extend, or Schedule Plan Change cleanly
        from taikry.saas.plan_service import (
            apply_promo_redemption_on_paid,
            get_grace_hours,
            get_plan_duration_days,
            reward_referrer_on_paid_conversion,
        )

        plan = db.query(SubscriptionPlan).filter_by(id=invoice.plan_id).first()
        duration_days = get_plan_duration_days(plan)
        grace_hours = get_grace_hours()
        billing_action = str(getattr(invoice, "billing_action", "NEW") or "NEW").upper()
        expires_utc = now_utc + datetime.timedelta(days=duration_days)

        sub = db.query(UserSubscription).filter(UserSubscription.user_id == invoice.user_id).first()
        if not sub:
            sub = UserSubscription(
                user_id=invoice.user_id,
                plan_id=invoice.plan_id,
                status="active_paid",
                current_period_starts_at=now_utc,
                current_period_expires_at=expires_utc,
                grace_until=expires_utc + datetime.timedelta(hours=grace_hours),
                cancel_at_period_end=False,
                invoice_id=invoice.id,
                created_at=now_utc,
                updated_at=now_utc
            )
            db.add(sub)
        else:
            current_exp = _normalize_utc(sub.current_period_expires_at)
            has_unexpired_paid = bool(
                sub.status == "active_paid"
                and sub.plan_id != "free_trial"
                and current_exp
                and current_exp > now_utc
            )

            if billing_action == "SCHEDULE_DOWNGRADE" and has_unexpired_paid:
                # Preserve current higher tier until current_exp; schedule lower tier right after
                sub.scheduled_plan_id = invoice.plan_id
                sub.scheduled_change_at = current_exp
                expires_utc = current_exp + datetime.timedelta(days=duration_days)
                sub.current_period_expires_at = expires_utc
                sub.grace_until = expires_utc + datetime.timedelta(hours=grace_hours)
            elif billing_action == "EXTEND" and has_unexpired_paid:
                sub.plan_id = invoice.plan_id
                expires_utc = current_exp + datetime.timedelta(days=duration_days)
                sub.current_period_expires_at = expires_utc
                sub.grace_until = expires_utc + datetime.timedelta(hours=grace_hours)
            else:
                # NEW, RENEW, or immediate UPGRADE (starts clean full cycle with proration already credited)
                sub.plan_id = invoice.plan_id
                sub.scheduled_plan_id = None
                sub.scheduled_change_at = None
                sub.current_period_starts_at = now_utc
                sub.current_period_expires_at = expires_utc
                sub.grace_until = expires_utc + datetime.timedelta(hours=grace_hours)

            sub.status = "active_paid"
            sub.cancel_at_period_end = False
            sub.last_reminder_stage = None
            sub.last_reminder_period_key = None
            sub.invoice_id = invoice.id
            sub.updated_at = now_utc

        # 4. Record promo redemption if used (RBAC User.role stays cleanly untouched!)
        apply_promo_redemption_on_paid(db, invoice)
        user = db.query(User).filter(User.id == invoice.user_id).first()

        db.commit()

        # Best-effort referrer bonus attribution on first paid conversion
        try:
            reward_referrer_on_paid_conversion(db, invoice)
        except Exception as exc:
            logger.warning(f"Non-fatal referral reward error for invoice {invoice.id}: {exc}")

        receipt_sent = cls._send_bakong_payment_receipt(
            db=db,
            user=user,
            invoice=invoice,
            plan=plan,
            expires_utc=expires_utc,
            tx_hash=tx_hash,
            paid_amount=float(paid_amount),
            paid_currency=paid_currency,
        )

        logger.info(
            f"Successfully activated subscription for user {invoice.user_id} on plan {invoice.plan_id} via Bakong"
        )

        return True, "Payment verified successfully! Your subscription is now ACTIVE.", {
            "invoice_id": invoice.id,
            "invoice_number": invoice.invoice_number,
            "status": "PAID",
            "paid_at": invoice.paid_at.isoformat(),
            "plan_id": invoice.plan_id,
            "subscription_status": "active_paid",
            "expires_at": expires_utc.isoformat(),
            "transaction_hash": tx_hash,
            "telegram_receipt_sent": receipt_sent,
        }

    @staticmethod
    def _send_bakong_payment_receipt(
        db: Session,
        user: Optional[User],
        invoice: PaymentInvoice,
        plan: Optional[SubscriptionPlan],
        expires_utc: datetime.datetime,
        tx_hash: str,
        paid_amount: float,
        paid_currency: str,
    ) -> bool:
        """Best-effort bilingual EN+KH Telegram payment receipt after verified Bakong checkout."""
        if not user:
            return False
        try:
            chat_id: Optional[str] = None
            tg_link = (
                db.query(TelegramLink)
                .filter(
                    TelegramLink.user_id == user.id,
                    TelegramLink.is_linked.is_(True),
                    TelegramLink.telegram_chat_id.isnot(None),
                )
                .first()
            )
            if tg_link and tg_link.telegram_chat_id:
                raw_cid = str(tg_link.telegram_chat_id).strip()
                if raw_cid.isdigit() and int(raw_cid) > 0:
                    chat_id = raw_cid
            if not chat_id and user.telegram_user_id:
                raw_uid = str(user.telegram_user_id).strip()
                if raw_uid.isdigit() and int(raw_uid) > 0:
                    chat_id = raw_uid
            if not chat_id:
                return False

            from taikry.notifications.telegram_service import telegram_service
            if not getattr(telegram_service, "enabled", False) or not getattr(telegram_service, "token", None):
                return False

            cambodia_tz = datetime.timezone(datetime.timedelta(hours=7))
            paid_at_kh = (
                _normalize_utc(invoice.paid_at) or _utc_now()
            ).astimezone(cambodia_tz).strftime("%Y-%m-%d %H:%M UTC+7")
            exp_kh = _normalize_utc(expires_utc).astimezone(cambodia_tz).strftime("%Y-%m-%d %H:%M UTC+7")
            plan_en = (plan.name_en if plan else invoice.plan_id) or invoice.plan_id
            plan_kh = (plan.name_kh if plan else plan_en) or plan_en
            app_url = os.getenv("PUBLIC_APP_URL", "https://taikry-ai-trading.onrender.com").strip().rstrip("/")
            short_hash = f"{tx_hash[:16]}...{tx_hash[-6:]}" if len(tx_hash) > 24 else tx_hash

            amount_display = (
                f"{int(round(paid_amount)):,} ៛ KHR"
                if paid_currency.upper() == "KHR"
                else f"${paid_amount:.2f} {paid_currency}"
            )
            receipt_text = (
                "🧾 <b>ZYROX AI — BAKONG KHQR RECEIPT</b>\n"
                "🇰🇭 <b>វិក្កយបត្របញ្ជាក់ការទូទាត់ Bakong KHQR</b>\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                f"✅ <b>Status / ស្ថានភាព:</b> PAID · សមាជិកភាពសកម្ម\n"
                f"💎 <b>Plan / គម្រោង:</b> {plan_en} ({plan_kh})\n"
                f"💵 <b>Amount / ចំនួនទឹកប្រាក់:</b> {amount_display}\n"
                f"🧾 <b>Invoice / វិក្កយបត្រ:</b> <code>{invoice.invoice_number}</code>\n"
                f"🔐 <b>Bakong Ref:</b> <code>{short_hash}</code>\n"
                f"🕒 <b>Paid At / ម៉ោងទូទាត់:</b> {paid_at_kh}\n"
                f"📅 <b>Valid Until / សុពលភាពដល់:</b> {exp_kh}\n"
                "━━━━━━━━━━━━━━━━━━━━━━\n"
                f"🚀 Open Terminal / បើកផ្ទាំងវិភាគ:\n{app_url}/dashboard/"
            )
            return bool(telegram_service.send_message(receipt_text, chat_id=chat_id, parse_mode="HTML"))
        except Exception as exc:
            logger.warning(f"Non-fatal error sending Bakong Telegram receipt for invoice {invoice.id}: {exc}")
            return False


bakong_service = BakongService()

