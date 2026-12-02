"""
End-to-End UI Route Contracts, Khmer i18n, Printable Invoice & Bakong Telegram Receipt Tests
============================================================================================
Verifies:
1. Unauthenticated redirects on /dashboard/, /billing?plan=pro, /admin, and /super-admin
   preserve safe return_to URLs targeting /?auth=signin&return_to=...
2. Authenticated session access & RBAC separation across /dashboard/, /billing, /admin, /super-admin.
3. Static & post-login HTML/JS contracts (Bakong Copy KHQR button, Printable Receipt modal,
   Admin Bakong Payments tab, Khmer toggles, zero stale checkout/personal placeholders).
4. Paid Bakong KHQR verification triggers a bilingual EN+KH Telegram payment receipt
   for linked Telegram accounts while remaining non-blocking if Telegram delivery fails.
5. /api/v1/subscriptions/me returns receipt metadata (plan_id, plan_name_en, plan_name_kh,
   paid_at, provider_transaction_id) on paid invoices.
"""

import os
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from taikry.api.app import app
from taikry.database.session import SessionLocal
from taikry.database.models import (
    PaymentInvoice,
    PaymentTransaction,
    TelegramLink,
    User,
    UserRole,
    UserSubscription,
)
from taikry.saas.auth_service import login_user
from taikry.saas.security import hash_password

ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)


@pytest.fixture()
def e2e_accounts():
    """Creates clean trader + linked Telegram trader + admin accounts for E2E tests."""
    db = SessionLocal()
    emails = [
        "e2e_trader@zyrox.ai",
        "e2e_tg_trader@zyrox.ai",
        "e2e_admin@zyrox.ai",
    ]
    try:
        existing = db.query(User).filter(User.email.in_(emails)).all()
        ids = [u.id for u in existing]
        if ids:
            inv_ids = [i.id for i in db.query(PaymentInvoice).filter(PaymentInvoice.user_id.in_(ids)).all()]
            if inv_ids:
                db.query(PaymentTransaction).filter(PaymentTransaction.invoice_id.in_(inv_ids)).delete(synchronize_session=False)
            db.query(PaymentInvoice).filter(PaymentInvoice.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(TelegramLink).filter(TelegramLink.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(UserSubscription).filter(UserSubscription.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(UserRole).filter(UserRole.user_id.in_(ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
            db.commit()

        hp_u, salt_u = hash_password("E2eTraderPass123!")
        trader = User(
            email="e2e_trader@zyrox.ai",
            hashed_password=hp_u,
            salt=salt_u,
            full_name="E2E Trader",
            role="user",
            is_active=True,
            is_verified=True,
        )
        hp_t, salt_t = hash_password("E2eTgPass123!")
        tg_trader = User(
            email="e2e_tg_trader@zyrox.ai",
            hashed_password=hp_t,
            salt=salt_t,
            full_name="KHQR Telegram Trader",
            role="user",
            is_active=True,
            is_verified=True,
        )
        hp_a, salt_a = hash_password("E2eAdminPass123!")
        admin = User(
            email="e2e_admin@zyrox.ai",
            hashed_password=hp_a,
            salt=salt_a,
            full_name="E2E Admin",
            role="admin",
            is_active=True,
            is_verified=True,
        )
        db.add_all([trader, tg_trader, admin])
        db.commit()
        db.refresh(trader)
        db.refresh(tg_trader)
        db.refresh(admin)

        db.add_all([
            UserRole(user_id=trader.id, role_id="user"),
            UserRole(user_id=tg_trader.id, role_id="user"),
            UserRole(user_id=admin.id, role_id="admin"),
            TelegramLink(
                user_id=tg_trader.id,
                telegram_chat_id="998877665",
                telegram_username="e2e_khqr_user",
                is_linked=True,
            ),
        ])
        db.commit()

        _, _, u_login = login_user(db, "e2e_trader@zyrox.ai", "E2eTraderPass123!")
        _, _, t_login = login_user(db, "e2e_tg_trader@zyrox.ai", "E2eTgPass123!")
        _, _, a_login = login_user(db, "e2e_admin@zyrox.ai", "E2eAdminPass123!")

        yield {
            "trader_id": trader.id,
            "trader_token": u_login["session_token"],
            "tg_trader_id": tg_trader.id,
            "tg_trader_token": t_login["session_token"],
            "admin_id": admin.id,
            "admin_token": a_login["session_token"],
        }
    finally:
        cleanup = db.query(User).filter(User.email.in_(emails)).all()
        c_ids = [u.id for u in cleanup]
        if c_ids:
            inv_ids = [i.id for i in db.query(PaymentInvoice).filter(PaymentInvoice.user_id.in_(c_ids)).all()]
            if inv_ids:
                db.query(PaymentTransaction).filter(PaymentTransaction.invoice_id.in_(inv_ids)).delete(synchronize_session=False)
            db.query(PaymentInvoice).filter(PaymentInvoice.user_id.in_(c_ids)).delete(synchronize_session=False)
            db.query(TelegramLink).filter(TelegramLink.user_id.in_(c_ids)).delete(synchronize_session=False)
            db.query(UserSubscription).filter(UserSubscription.user_id.in_(c_ids)).delete(synchronize_session=False)
            db.query(UserRole).filter(UserRole.user_id.in_(c_ids)).delete(synchronize_session=False)
            db.query(User).filter(User.id.in_(c_ids)).delete(synchronize_session=False)
            db.commit()
        db.close()


def test_unauthenticated_ui_redirects_preserve_return_to():
    client.cookies.clear()
    for path, expected_fragment in [
        ("/dashboard/", "return_to=/dashboard/"),
        ("/billing", "return_to=/billing"),
        ("/billing?plan=pro", "return_to=/billing%3Fplan%3Dpro"),
        ("/admin", "return_to=/admin"),
        ("/super-admin", "return_to=/super-admin"),
    ]:
        res = client.get(path, follow_redirects=False)
        assert res.status_code == 303
        loc = res.headers.get("location", "")
        assert loc.startswith("/?auth=signin&")
        assert expected_fragment in loc

    res_plans = client.get("/plans", follow_redirects=False)
    assert res_plans.status_code == 307
    assert res_plans.headers.get("location") == "/billing"

    res_plans_pro = client.get("/plans?plan=pro", follow_redirects=False)
    assert res_plans_pro.status_code == 307
    assert res_plans_pro.headers.get("location") == "/billing?plan=pro"


def test_authenticated_ui_routes_and_rbac_gates(e2e_accounts):
    # Regular trader can access /dashboard/ and /billing, redirected away from /admin
    client.cookies.set("zyrox_session", e2e_accounts["trader_token"])
    assert client.get("/dashboard/").status_code == 200
    assert client.get("/billing").status_code == 200

    res_non_admin = client.get("/admin", follow_redirects=False)
    assert res_non_admin.status_code == 303
    assert res_non_admin.headers.get("location") == "/dashboard/"

    # Admin can access /admin HTML and admin payments summary endpoint
    client.cookies.set("zyrox_session", e2e_accounts["admin_token"])
    res_admin_page = client.get("/admin")
    assert res_admin_page.status_code == 200
    assert "tab-payments" in res_admin_page.text
    assert "toggleAdminLanguage" in res_admin_page.text

    res_pay_summary = client.get("/api/v1/admin/payments/summary")
    assert res_pay_summary.status_code == 200
    assert "verified_revenue" in res_pay_summary.json()
    client.cookies.clear()


def test_web_ui_files_contracts_and_no_stale_placeholders():
    index_html = (ROOT / "taikry" / "web" / "index.html").read_text(encoding="utf-8")
    billing_html = (ROOT / "taikry" / "web" / "billing.html").read_text(encoding="utf-8")
    admin_html = (ROOT / "taikry" / "web" / "admin.html").read_text(encoding="utf-8")
    super_admin_html = (ROOT / "taikry" / "web" / "super_admin.html").read_text(encoding="utf-8")

    # Dashboard upgrades
    assert 'id="top-btn-billing"' in index_html
    assert "Paid checkout is not connected" not in index_html
    assert "Do not send funds using this dashboard" not in index_html
    assert "hengtaikry@gmail.com" not in index_html
    assert "175.100.52.54" not in index_html
    assert "zyroxaitrading.onrender.com" not in index_html
    assert 'id="prof-bell-badge" hidden' in index_html

    # Billing upgrades: Copy KHQR + Printable Receipt
    assert 'id="khqr-copy-btn"' in billing_html
    assert 'id="receipt-modal"' in billing_html
    assert 'id="receipt-print-btn"' in billing_html
    assert "zyrox_lang" in billing_html

    # Admin & Super-Admin upgrades: Khmer toggles & Bakong payments tab
    assert 'id="admin-lang-btn"' in admin_html
    assert "tab-payments" in admin_html
    assert 'id="super-lang-btn"' in super_admin_html

    # Vector SVG icon library & zero emoji icons inside static HTML <button> elements
    import re
    landing_html = (ROOT / "taikry" / "web" / "landing.html").read_text(encoding="utf-8")
    emoji_re = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF]")
    for fname, content in [
        ("index.html", index_html),
        ("billing.html", billing_html),
        ("admin.html", admin_html),
        ("super_admin.html", super_admin_html),
        ("landing.html", landing_html),
    ]:
        assert "/dashboard/assets/icons/zyrox-icons.svg#ico-" in content, f"{fname} missing vector sprite icons"
        for m in re.finditer(r"<button\b[^>]*>.*?</button>", content, re.S | re.I):
            assert not emoji_re.search(m.group(0)), f"Emoji found in button in {fname}: {m.group(0)[:120]}"


def test_svg_icon_assets_are_served():
    for asset in [
        "/dashboard/assets/icons/zyrox-icons.svg",
        "/dashboard/assets/icons/icons.js",
        "/dashboard/assets/icons/zap.svg",
        "/dashboard/assets/icons/receipt.svg",
        "/dashboard/assets/icons/printer.svg",
        "/dashboard/assets/icons/shield.svg",
    ]:
        res = client.get(asset)
        assert res.status_code == 200, f"Expected 200 for {asset}, got {res.status_code}"
        assert len(res.text) > 50


def test_bakong_payment_sends_telegram_receipt_and_populates_invoice_metadata(e2e_accounts):
    client.cookies.clear()
    headers = {"Authorization": f"Bearer {e2e_accounts['tg_trader_token']}"}

    with patch.dict(os.environ, {
        "BAKONG_ACCOUNT_ID": "heng_taikry@bkrt",
        "BAKONG_API_TOKEN": "live_test_token_123",
        "PUBLIC_APP_URL": "https://taikry-ai-trading.onrender.com",
    }):
        res_co = client.post("/api/v1/payments/checkout", json={"plan_id": "starter"}, headers=headers)
        assert res_co.status_code == 200
        invoice_id = res_co.json()["invoice"]["id"]

        mock_paid = (True, "Transaction completed successfully.", {
            "hash": "a" * 64,
            "fromAccountId": "abaakhppxxx@abaa",
            "toAccountId": "heng_taikry@bkrt",
            "currency": "USD",
            "amount": 9.0,
        })
        with patch("taikry.saas.bakong_service.BakongService.check_transaction_by_md5", return_value=mock_paid), \
             patch("taikry.notifications.telegram_service.telegram_service") as mock_tg:
            mock_tg.enabled = True
            mock_tg.token = "bot_test_token"
            mock_tg.send_message.return_value = True

            res_ver = client.post(f"/api/v1/payments/verify/{invoice_id}", headers=headers)
            assert res_ver.status_code == 200
            ver_body = res_ver.json()
            assert ver_body["status"] == "PAID"
            assert ver_body["invoice"]["telegram_receipt_sent"] is True

            mock_tg.send_message.assert_called_once()
            sent_text = mock_tg.send_message.call_args.args[0]
            sent_chat_id = mock_tg.send_message.call_args.kwargs.get("chat_id")
            assert sent_chat_id == "998877665"
            assert "BAKONG KHQR RECEIPT" in sent_text
            assert "$9.00 USD" in sent_text
            assert ver_body["invoice"]["invoice_number"] in sent_text

    # Verify /api/v1/subscriptions/me exposes full receipt fields
    res_me = client.get("/api/v1/subscriptions/me", headers=headers)
    assert res_me.status_code == 200
    me_body = res_me.json()
    assert me_body["subscription"]["plan_id"] == "starter"
    assert me_body["subscription"]["plan_name_kh"]
    paid_inv = next(inv for inv in me_body["invoices"] if inv["id"] == invoice_id)
    assert paid_inv["plan_id"] == "starter"
    assert paid_inv["plan_name_en"]
    assert paid_inv["paid_at"] is not None
    assert paid_inv["provider_transaction_id"] == "a" * 64


def test_telegram_receipt_failure_never_blocks_subscription_activation(e2e_accounts):
    client.cookies.clear()
    headers = {"Authorization": f"Bearer {e2e_accounts['tg_trader_token']}"}

    with patch.dict(os.environ, {
        "BAKONG_ACCOUNT_ID": "heng_taikry@bkrt",
        "BAKONG_API_TOKEN": "live_test_token_123",
    }):
        res_co = client.post("/api/v1/payments/checkout", json={"plan_id": "pro"}, headers=headers)
        assert res_co.status_code == 200
        invoice_id = res_co.json()["invoice"]["id"]

        mock_paid = (True, "Transaction completed successfully.", {
            "hash": "b" * 64,
            "fromAccountId": "acledaxxx@aclb",
            "toAccountId": "heng_taikry@bkrt",
            "currency": "USD",
            "amount": 29.0,
        })
        with patch("taikry.saas.bakong_service.BakongService.check_transaction_by_md5", return_value=mock_paid), \
             patch("taikry.notifications.telegram_service.telegram_service") as mock_tg:
            mock_tg.enabled = True
            mock_tg.token = "bot_test_token"
            mock_tg.send_message.side_effect = RuntimeError("Telegram API timeout")

            res_ver = client.post(f"/api/v1/payments/verify/{invoice_id}", headers=headers)
            assert res_ver.status_code == 200
            ver_body = res_ver.json()
            assert ver_body["status"] == "PAID"
            assert ver_body["subscription"] == "active_paid"
            assert ver_body["invoice"]["telegram_receipt_sent"] is False


def test_zero_native_browser_dialogs_across_frontend():
    """All web views use ZyroxUI/ZyroxToast dialogs instead of native browser popups."""
    import re
    native_dialog_re = re.compile(r"(?<!\.)\b(alert|confirm|prompt)\s*\(")
    web_root = os.path.join(os.path.dirname(os.path.dirname(__file__)), "taikry", "web")
    for fname in [
        "index.html", "billing.html", "admin.html", "super_admin.html",
        "landing.html", "app.js", "schema_designer.js", "tutorial.js", "chart.js",
    ]:
        with open(os.path.join(web_root, fname), "r", encoding="utf-8") as fh:
            text = fh.read()
        assert not native_dialog_re.search(text), f"Found native browser dialog call in {fname}"

    r_kit = client.get("/dashboard/ui-kit.js")
    assert r_kit.status_code == 200
    assert "promptForm" in r_kit.text
    assert "confirm: confirmDialog" in r_kit.text


def test_wave1_command_palette_and_billing_ux_elements_served(e2e_accounts):
    """Dashboard Command Palette and Billing cycle switcher + KHQR stepper render cleanly."""
    headers = {"Authorization": f"Bearer {e2e_accounts['trader_token']}"}
    r_dash = client.get("/dashboard/index.html", headers=headers)
    assert r_dash.status_code == 200
    assert 'id="btn-open-cmd-palette"' in r_dash.text
    assert 'id="zyrox-cmd-backdrop"' in r_dash.text
    assert 'id="zyrox-cmd-input"' in r_dash.text

    r_app = client.get("/dashboard/app.js", headers=headers)
    assert r_app.status_code == 200
    assert "function openCommandPalette" in r_app.text

    r_plans = client.get("/plans", headers=headers)
    assert r_plans.status_code == 200
    assert 'data-cycle-filter="annual"' in r_plans.text
    assert 'id="khqr-stepper"' in r_plans.text
    assert 'id="khqr-copy-btn"' in r_plans.text
    assert 'id="receipt-modal"' in r_plans.text
