"""
Migration 0016: V7 Plan System Upgrades
Adds idempotent additive columns for:
  - users.referral_code
  - payment_invoices.original_amount / discount_amount / proration_credit_amount / promo_code / billing_action
  - user_subscriptions.grace_until / scheduled_plan_id / scheduled_change_at / last_reminder_stage / last_reminder_period_key
  - promo_codes, promo_redemptions, and referral_attributions tables
Supports both SQLite and PostgreSQL safely.
"""
import logging
from sqlalchemy import inspect, text

from taikry.database.models import Base

logger = logging.getLogger("taikry.database.migrate_plan_system_v7")


def _add_columns_if_missing(connection, inspector, table_name: str, column_defs: dict) -> None:
    if not inspector.has_table(table_name):
        return
    existing = {col["name"] for col in inspector.get_columns(table_name)}
    for name, ddl in column_defs.items():
        if name not in existing:
            connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {name} {ddl}"))
            logger.info("Added %s.%s", table_name, name)


def run_migration(engine=None) -> None:
    from taikry.database.session import engine as default_engine

    target_engine = engine or default_engine
    Base.metadata.create_all(bind=target_engine)
    dialect = target_engine.dialect.name

    with target_engine.begin() as connection:
        inspector = inspect(connection)

        _add_columns_if_missing(
            connection,
            inspector,
            "users",
            {"referral_code": "VARCHAR(32) NULL"},
        )
        if inspector.has_table("users"):
            connection.execute(
                text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_referral_code ON users (referral_code)")
            )

        _add_columns_if_missing(
            connection,
            inspector,
            "payment_invoices",
            {
                "original_amount": "NUMERIC(12, 2) NULL",
                "discount_amount": "NUMERIC(12, 2) NOT NULL DEFAULT 0",
                "proration_credit_amount": "NUMERIC(12, 2) NOT NULL DEFAULT 0",
                "promo_code": "VARCHAR(40) NULL",
                "billing_action": "VARCHAR(24) NOT NULL DEFAULT 'NEW'",
            },
        )
        if inspector.has_table("payment_invoices"):
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_payment_invoices_promo_code ON payment_invoices (promo_code)")
            )

        ts_type = "DATETIME NULL" if dialect == "sqlite" else "TIMESTAMP NULL"
        _add_columns_if_missing(
            connection,
            inspector,
            "user_subscriptions",
            {
                "grace_until": ts_type,
                "scheduled_plan_id": "VARCHAR(30) NULL",
                "scheduled_change_at": ts_type,
                "last_reminder_stage": "VARCHAR(24) NULL",
                "last_reminder_period_key": "VARCHAR(40) NULL",
            },
        )
        if inspector.has_table("user_subscriptions"):
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_user_subscriptions_grace_until ON user_subscriptions (grace_until)")
            )

    logger.info("V7 Plan System database migration completed.")
