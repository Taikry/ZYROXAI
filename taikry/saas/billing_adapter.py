"""
Payment Provider & Billing Adapter for ZYROX AI SaaS Platform.
Supports:
- NBC Bakong Open API & KHQR dynamic payment checkout
- Instant Base64 QR code rendering & Bakong mobile app deeplinks
- Idempotent transaction verification via POST /v1/check_transaction_by_md5
- Automated subscription activation and audit ledger persistence
- Strict rule: Never activates paid tier without verified provider confirmation
"""

import os
import uuid
import datetime
from decimal import Decimal
from typing import Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text

from taikry.database.models import SubscriptionPlan, PaymentInvoice, UserSubscription
from taikry.saas.bakong_service import bakong_service


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _normalize_utc(value: Optional[datetime.datetime]) -> Optional[datetime.datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=datetime.timezone.utc)
    return value.astimezone(datetime.timezone.utc)


class BillingAdapter:
    """Central Billing & Checkout Adapter."""

    @staticmethod
    def is_gateway_configured() -> bool:
        """Returns True if a valid payment gateway (e.g. Bakong Open API) is configured."""
        return bakong_service.is_configured()

    @staticmethod
    def get_provider_status() -> Dict[str, Any]:
        """Returns provider status information."""
        return bakong_service.get_status()

    @staticmethod
    def create_checkout_session(
        db: Session,
        user_id: int,
        plan_id: str,
        return_url: str = "/dashboard/billing.html",
        currency: str = "USD",
        promo_code: Optional[str] = None,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Creates a payment checkout session with proration, promo discount, and dual-currency KHQR support.
        If Bakong Open API is configured, generates an EMVCo dynamic KHQR code with MD5 hash.
        If not configured, returns clear setup guidance.
        """
        from taikry.saas.plan_service import calculate_checkout_quote

        plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == plan_id).first()
        if not plan or not plan.is_active:
            return False, "Selected plan not found.", {}

        plan_amount = float(plan.amount or 0)
        if plan_amount <= 0:
            return False, "This is a free plan; no payment required.", {
                "configured": True,
                "plan_id": plan_id,
                "price_usd": 0.0,
                "status": "FREE_PLAN"
            }

        target_currency = (currency or "USD").strip().upper()
        if target_currency not in ("USD", "KHR"):
            return False, f"Unsupported currency '{target_currency}'. Supported currencies: USD, KHR.", {}

        if not BillingAdapter.is_gateway_configured():
            status_info = bakong_service.get_status()
            missing = []
            if not status_info["has_account"]:
                missing.append("BAKONG_ACCOUNT_ID")
            if not status_info["has_token"]:
                missing.append("BAKONG_API_TOKEN")

            msg = f"Bakong Open API requires credentials ({', '.join(missing)}) to activate live checkout."
            return False, msg, {
                "configured": False,
                "provider": "bakong",
                "plan_id": plan_id,
                "plan_name": plan.name_en,
                "price_usd": plan_amount,
                "billing_interval": plan.billing_interval,
                "status": "PENDING_CREDENTIALS",
                "missing_configs": missing,
                "support_contact": "support@zyrox.ai"
            }

        quote_ok, quote_msg, quote = calculate_checkout_quote(
            db=db,
            user_id=user_id,
            plan_id=plan_id,
            currency=target_currency,
            promo_code=promo_code,
        )
        if not quote_ok:
            return False, quote_msg, {
                "configured": True,
                "plan_id": plan_id,
                **quote,
            }

        payable_decimal = Decimal(str(quote["payable_amount"])).quantize(Decimal("0.01"))
        orig_decimal = Decimal(str(quote["original_amount_usd"])).quantize(Decimal("0.01"))
        disc_decimal = Decimal(str(quote["discount_amount_usd"])).quantize(Decimal("0.01"))
        pror_decimal = Decimal(str(quote["proration_credit_usd"])).quantize(Decimal("0.01"))
        applied_promo = quote.get("promo_code")
        billing_action = quote.get("billing_action", "NEW")

        # Check for existing pending invoice for this user and plan
        now_utc = _utc_now()
        existing_invoice = (
            db.query(PaymentInvoice)
            .filter(
                PaymentInvoice.user_id == user_id,
                PaymentInvoice.plan_id == plan_id,
                PaymentInvoice.status == "PENDING"
            )
            .first()
        )

        # Expire stale or materially changed pending invoice (different currency, promo, or payable total)
        existing_expires = _normalize_utc(existing_invoice.expires_at) if existing_invoice else None
        if existing_invoice:
            is_expired = bool(existing_expires and existing_expires < now_utc)
            diff_terms = (
                str(existing_invoice.currency or "USD").upper() != target_currency
                or Decimal(str(existing_invoice.amount or 0)).quantize(Decimal("0.01")) != payable_decimal
                or (getattr(existing_invoice, "promo_code", None) or None) != (applied_promo or None)
                or getattr(existing_invoice, "billing_action", "NEW") != billing_action
            )
            if is_expired or diff_terms:
                existing_invoice.status = "EXPIRED"
                existing_invoice.updated_at = now_utc
                db.commit()
                existing_invoice = None

        if existing_invoice:
            invoice = existing_invoice
            khqr_data = bakong_service.create_khqr_payload(
                amount=float(invoice.amount),
                currency=invoice.currency,
                bill_number=invoice.invoice_number
            )
            if invoice.checkout_reference != khqr_data["md5_hash"] or invoice.provider != "bakong":
                invoice.provider = "bakong"
                invoice.checkout_reference = khqr_data["md5_hash"]
                invoice.updated_at = now_utc
                db.commit()
        else:
            invoice_num = f"ZYROX-{now_utc.strftime('%Y%m%d')}-{user_id}-{uuid.uuid4().hex[:6].upper()}"
            khqr_data = bakong_service.create_khqr_payload(
                amount=float(payable_decimal),
                currency=target_currency,
                bill_number=invoice_num
            )

            expires_at = now_utc + datetime.timedelta(minutes=15)
            invoice = PaymentInvoice(
                user_id=user_id,
                plan_id=plan_id,
                invoice_number=invoice_num,
                amount=payable_decimal,
                original_amount=orig_decimal,
                discount_amount=disc_decimal,
                proration_credit_amount=pror_decimal,
                promo_code=applied_promo,
                billing_action=billing_action,
                currency=target_currency,
                provider="bakong",
                status="PENDING",
                checkout_reference=khqr_data["md5_hash"],
                expires_at=expires_at,
                created_at=now_utc,
                updated_at=now_utc
            )
            db.add(invoice)
            db.commit()
            db.refresh(invoice)

        return True, "Bakong KHQR checkout generated successfully.", {
            "configured": True,
            "provider": "bakong",
            "plan_id": plan.id,
            "plan_name": plan.name_en,
            "plan_name_kh": plan.name_kh,
            "quote": quote,
            "invoice": {
                "id": invoice.id,
                "plan_id": invoice.plan_id,
                "invoice_number": invoice.invoice_number,
                "amount": float(invoice.amount),
                "original_amount": float(invoice.original_amount) if invoice.original_amount is not None else float(orig_decimal),
                "discount_amount": float(invoice.discount_amount or 0),
                "proration_credit_amount": float(invoice.proration_credit_amount or 0),
                "promo_code": invoice.promo_code,
                "billing_action": invoice.billing_action,
                "currency": invoice.currency,
                "status": invoice.status,
                "expires_at": invoice.expires_at.isoformat() if invoice.expires_at else None
            },
            "checkout": {
                "url": f"/api/v1/payments/verify/{invoice.id}",
                "provider": "bakong",
                "plan_id": plan.id,
                "plan_name": plan.name_en,
                "plan_name_kh": plan.name_kh,
                "khqr": khqr_data["khqr_string"],
                "md5": khqr_data["md5_hash"],
                "qr_image": khqr_data["qr_image_data"],
                "deeplink_web": khqr_data["deeplink_web"],
                "deeplink_app": khqr_data["deeplink_app"],
                "amount": float(invoice.amount),
                "currency": invoice.currency,
                "bill_number": invoice.invoice_number,
                "merchant_name": khqr_data["merchant_name"],
                "account_id": khqr_data["account_id"],
                "billing_action": invoice.billing_action,
                "proration_credit_usd": float(invoice.proration_credit_amount or 0),
                "discount_usd": float(invoice.discount_amount or 0),
                "promo_code": invoice.promo_code,
            }
        }

    @staticmethod
    def verify_invoice(
        db: Session,
        invoice_id: int,
        user_id: Optional[int] = None
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Verifies invoice payment status via Bakong Open API.
        """
        return bakong_service.verify_and_fulfill_invoice(db, invoice_id, user_id=user_id)

    @staticmethod
    def process_webhook_event(
        db: Session,
        payload_bytes: bytes,
        signature_header: str
    ) -> Tuple[bool, str]:
        """
        Processes verified incoming webhook from payment gateway.
        """
        import json
        try:
            payload = json.loads(payload_bytes.decode("utf-8"))
        except Exception:
            return False, "Invalid JSON payload"

        md5_hash = payload.get("md5") or payload.get("hash")
        if not md5_hash:
            return False, "Missing md5 or hash in webhook payload"

        invoice = db.query(PaymentInvoice).filter(PaymentInvoice.checkout_reference == md5_hash).first()
        if not invoice:
            return False, f"No pending invoice found for hash {md5_hash}"

        ok, msg, data = bakong_service.verify_and_fulfill_invoice(db, invoice.id)
        return ok, msg


billing_adapter = BillingAdapter()
