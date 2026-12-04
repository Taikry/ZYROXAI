"""
Migration 0017: Limit Order AI Agent Schema Extensions
Adds idempotent additive columns on paper_trades:
  - order_type (MARKET, BUY_LIMIT, SELL_LIMIT)
  - limit_price
  - expires_at
  - filled_at
  - ai_rationale
Supports both SQLite and PostgreSQL safely.
"""
import logging
from sqlalchemy import inspect, text

from taikry.database.models import Base

logger = logging.getLogger("taikry.database.migrate_limit_orders_v7")


def run_migration(engine=None) -> None:
    from taikry.database.session import engine as default_engine

    target_engine = engine or default_engine
    Base.metadata.create_all(bind=target_engine)
    dialect = target_engine.dialect.name
    ts_type = "DATETIME NULL" if dialect == "sqlite" else "TIMESTAMP NULL"

    with target_engine.begin() as connection:
        inspector = inspect(connection)
        if not inspector.has_table("paper_trades"):
            return
        existing = {col["name"] for col in inspector.get_columns("paper_trades")}
        columns = {
            "order_type": "VARCHAR(20) NOT NULL DEFAULT 'MARKET'",
            "limit_price": "FLOAT NULL",
            "expires_at": ts_type,
            "filled_at": ts_type,
            "ai_rationale": "TEXT NULL",
        }
        for col_name, ddl in columns.items():
            if col_name not in existing:
                connection.execute(text(f"ALTER TABLE paper_trades ADD COLUMN {col_name} {ddl}"))
                logger.info("Added paper_trades.%s", col_name)

        connection.execute(
            text("CREATE INDEX IF NOT EXISTS ix_paper_trades_order_type ON paper_trades (order_type)")
        )
        connection.execute(
            text("CREATE INDEX IF NOT EXISTS ix_paper_trades_expires_at ON paper_trades (expires_at)")
        )

    logger.info("Limit Order AI database migration completed.")
