"""
Database Models for TAIKRY AI MARKET INTELLIGENCE PRO
SQLAlchemy 2.0 compliant
"""
import datetime
from enum import Enum
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Text, DateTime, JSON, ForeignKey,
    Numeric, UniqueConstraint, Index, text
)
from sqlalchemy.orm import declarative_base, relationship
from taikry.config import INITIAL_PAPER_BALANCE

Base = declarative_base()

class MarketSnapshot(Base):
    __tablename__ = "market_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), index=True, nullable=False)
    timeframe = Column(String(10), index=True, nullable=False)
    current_price = Column(Float, nullable=False)
    open_price = Column(Float, nullable=True)
    high_price = Column(Float, nullable=True)
    low_price = Column(Float, nullable=True)
    close_price = Column(Float, nullable=True)
    volume = Column(Float, nullable=True)
    source = Column(String(50), default="yahoo")
    metrics_json = Column(JSON, nullable=True)
    timestamp_utc = Column(DateTime, default=datetime.datetime.utcnow, index=True)

class AgentOpinion(Base):
    __tablename__ = "agent_opinions"

    id = Column(Integer, primary_key=True, index=True)
    consensus_id = Column(Integer, ForeignKey("consensus_reports.id"), nullable=True)
    symbol = Column(String(20), index=True, nullable=False)
    agent_id = Column(String(50), nullable=False) # technical_analyst, ict_smc, macro, risk_validator
    agent_name = Column(String(100), nullable=False)
    bias = Column(String(30), nullable=False) # STRONG BULLISH, BULLISH, NEUTRAL, BEARISH, STRONG BEARISH, WAIT, NO TRADE
    confidence = Column(Integer, default=50)
    setup_eligible = Column(Boolean, default=False)
    key_levels = Column(JSON, nullable=True)
    evidence = Column(JSON, nullable=True)
    rationale = Column(Text, nullable=False)
    timestamp_utc = Column(DateTime, default=datetime.datetime.utcnow)

class ConsensusReport(Base):
    __tablename__ = "consensus_reports"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), index=True, nullable=False)
    verified_price = Column(Float, nullable=False)
    price_source = Column(String(50), default="multi_provider")
    market_bias = Column(String(30), nullable=False)
    setup_status = Column(String(30), nullable=False) # APPROVED, REJECTED, WAIT, NO TRADE
    entry_price = Column(Float, nullable=True)
    stop_loss = Column(Float, nullable=True)
    take_profit_1 = Column(Float, nullable=True)
    take_profit_2 = Column(Float, nullable=True)
    take_profit_3 = Column(Float, nullable=True)
    risk_reward_ratio = Column(String(20), nullable=True)
    invalidation_rules = Column(Text, nullable=True)
    agent_agreement_summary = Column(JSON, nullable=True)
    dissenting_opinions = Column(JSON, nullable=True)
    report_english = Column(Text, nullable=False)
    report_khmer = Column(Text, nullable=False)
    telegram_dispatched = Column(Boolean, default=False)
    webhook_dispatched = Column(Boolean, default=False)
    timestamp_utc = Column(DateTime, default=datetime.datetime.utcnow, index=True)
    timestamp_cambodia = Column(String(50), nullable=True)

class PaperTrade(Base):
    __tablename__ = "paper_trades"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    symbol = Column(String(20), index=True, nullable=False)
    direction = Column(String(10), nullable=False) # BUY, SELL
    entry_price = Column(Float, nullable=False)
    stop_loss = Column(Float, nullable=False)
    take_profit_1 = Column(Float, nullable=False)
    take_profit_2 = Column(Float, nullable=True)
    take_profit_3 = Column(Float, nullable=True)
    lot_size = Column(Float, nullable=False)
    risk_amount = Column(Float, nullable=False)
    balance_before = Column(Float, nullable=False)
    status = Column(String(20), default="OPEN", index=True) # PENDING_LIMIT, OPEN, CLOSED, CANCELLED, EXPIRED
    order_type = Column(String(20), default="MARKET", nullable=False, index=True) # MARKET, BUY_LIMIT, SELL_LIMIT
    limit_price = Column(Float, nullable=True)
    expires_at = Column(DateTime, nullable=True, index=True)
    filled_at = Column(DateTime, nullable=True)
    ai_rationale = Column(Text, nullable=True)
    exit_price = Column(Float, nullable=True)
    exit_time = Column(DateTime, nullable=True)
    pnl = Column(Float, default=0.0)
    r_multiple = Column(Float, default=0.0)
    exit_reason = Column(String(50), nullable=True) # TP1, TP2, SL, TIMEOUT, MANUAL
    trade_log = Column(JSON, nullable=True)
    journal_notes = Column(Text, nullable=True)
    journal_tags = Column(JSON, nullable=True)
    emotion_tag = Column(String(40), nullable=True)
    mistake_tag = Column(String(40), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class PaperTradeAlert(Base):
    """Idempotency ledger for per-user TP/SL notifications."""
    __tablename__ = "paper_trade_alerts"

    id = Column(Integer, primary_key=True, index=True)
    event_key = Column(String(120), nullable=False, unique=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    paper_trade_id = Column(Integer, ForeignKey("paper_trades.id"), nullable=False, index=True)
    event_type = Column(String(40), nullable=False)
    status = Column(String(24), nullable=False, default="PENDING", index=True)
    channels = Column(JSON, nullable=True)
    error_summary = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

class BacktestJob(Base):
    __tablename__ = "backtest_jobs"

    id = Column(String(50), primary_key=True)
    symbol = Column(String(20), nullable=False)
    timeframe = Column(String(10), nullable=False)
    initial_balance = Column(Float, default=INITIAL_PAPER_BALANCE)
    total_trades = Column(Integer, default=0)
    win_rate = Column(Float, default=0.0)
    net_profit = Column(Float, default=0.0)
    profit_factor = Column(Float, default=0.0)
    max_drawdown = Column(Float, default=0.0)
    avg_r_multiple = Column(Float, default=0.0)
    status = Column(String(20), default="PENDING") # PENDING, RUNNING, COMPLETED, FAILED
    metrics_json = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

class NotificationAudit(Base):
    __tablename__ = "notification_audits"

    id = Column(Integer, primary_key=True, index=True)
    channel = Column(String(20), nullable=False) # telegram, webhook
    event_type = Column(String(50), nullable=False)
    payload_summary = Column(JSON, nullable=True)
    status = Column(String(20), default="PENDING")
    response_code = Column(Integer, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class TelegramNotification(Base):
    """Persistent delivery ledger for signal notifications sent through Telegram."""
    __tablename__ = "telegram_notifications"

    id = Column(Integer, primary_key=True, index=True)
    signal_id = Column(String(64), nullable=True, index=True)
    notification_type = Column(String(40), nullable=False, index=True)
    event_state = Column(String(40), nullable=True)
    idempotency_key = Column(String(160), nullable=False, unique=True, index=True)
    telegram_chat_id = Column(String(64), nullable=False, index=True)
    delivery_status = Column(String(30), nullable=False, default="PENDING", index=True)
    attempt_count = Column(Integer, nullable=False, default=0)
    claimed_at = Column(DateTime, nullable=True)
    next_attempt_at = Column(DateTime, nullable=True, index=True)
    telegram_message_id = Column(String(64), nullable=True)
    telegram_error = Column(Text, nullable=True)
    payload_summary = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    delivered_at = Column(DateTime, nullable=True)

class TelegramAnalysisRun(Base):
    """Audit record for one user-requested Telegram analysis progress message."""
    __tablename__ = "telegram_analysis_runs"

    run_id = Column(String(64), primary_key=True)
    symbol = Column(String(20), nullable=False, index=True)
    timeframe = Column(String(10), nullable=False, default="M15")
    signal_candidate_id = Column(String(64), nullable=True, index=True)
    telegram_chat_id = Column(String(64), nullable=False, index=True)
    telegram_message_id = Column(String(64), nullable=True)
    message_type = Column(String(20), nullable=False, default="text")
    status = Column(String(30), nullable=False, default="RUNNING", index=True)
    agent_statuses = Column(JSON, nullable=True)
    signal_id = Column(String(64), nullable=True, index=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

class TelegramMediaAsset(Base):
    """Telegram media registry; stores reusable bot file IDs and source checksums."""
    __tablename__ = "telegram_media_assets"

    asset_id = Column(String(160), primary_key=True)
    asset_name = Column(String(100), nullable=False, index=True)
    asset_type = Column(String(20), nullable=False)  # photo, animation, sticker
    source_file = Column(Text, nullable=False)
    telegram_file_id = Column(Text, nullable=True)
    format = Column(String(20), nullable=False)
    version = Column(String(40), nullable=False, default="1")
    checksum = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

class XAUUSDDailyQuotaReservation(Base):
    """Cross-process daily XAUUSD signal quota reservations (Cambodia date)."""
    __tablename__ = "xauusd_daily_quota_reservations"

    cambodia_date = Column(String(10), primary_key=True)
    reserved_count = Column(Integer, nullable=False, default=0)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)


class TelegramSignalDailyQuotaModel(Base):
    """Atomic per-user daily cap for new plan signal notifications."""
    __tablename__ = "telegram_signal_daily_quotas"
    __table_args__ = (
        UniqueConstraint("user_id", "cambodia_date", name="uq_telegram_signal_user_day"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    cambodia_date = Column(String(10), index=True, nullable=False)
    reserved_count = Column(Integer, nullable=False, default=0)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)


class TelegramSignalQuotaReservationModel(Base):
    """Idempotent claim so retrying one signal does not consume a second slot."""
    __tablename__ = "telegram_signal_quota_reservations"

    idempotency_key = Column(String(160), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    cambodia_date = Column(String(10), index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

class SystemHealthAudit(Base):
    __tablename__ = "system_health_audits"

    id = Column(Integer, primary_key=True, index=True)
    component = Column(String(50), nullable=False)
    status = Column(String(20), nullable=False) # HEALTHY, DEGRADED, UNHEALTHY
    latency_ms = Column(Float, default=0.0)
    details = Column(JSON, nullable=True)
    checked_at = Column(DateTime, default=datetime.datetime.utcnow)

class AgentDebateSession(Base):
    """Stores multi-turn conversational dialogue and adversarial challenges among the 4 AI agents."""
    __tablename__ = "agent_debate_sessions"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), index=True, nullable=False)
    timeframe = Column(String(10), default="M15")
    status = Column(String(30), default="CONSENSUS_REACHED") # CONSENSUS_REACHED, DISSENT_RESOLVED, RISK_VETOED
    dialogue_json = Column(JSON, nullable=False) # Array of dialogue turns
    consensus_summary_en = Column(Text, nullable=False)
    consensus_summary_kh = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, index=True)

class AgentLearningModel(Base):
    """Tracks continuous self-training, reinforcement weights, and accuracy metrics for each AI agent."""
    __tablename__ = "agent_learning_models"

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(String(50), index=True, nullable=False)
    symbol = Column(String(20), index=True, default="ALL")
    current_weight = Column(Float, default=0.25)
    accuracy_rate = Column(Float, default=75.0)
    win_trades_count = Column(Integer, default=0)
    loss_trades_count = Column(Integer, default=0)
    total_evaluations = Column(Integer, default=0)
    brier_score = Column(Float, default=0.18)
    learning_rate = Column(Float, default=0.05)
    training_version = Column(Integer, default=2, nullable=False)
    last_trained_at = Column(DateTime, default=datetime.datetime.utcnow)

class SystemAlertAutoFix(Base):
    """Records anomalies detected across subsystems and autonomous self-healing remediation actions taken."""
    __tablename__ = "system_alert_auto_fixes"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(String(50), unique=True, index=True, nullable=False)
    subsystem = Column(String(50), index=True, nullable=False) # DATA_FEED, REAL_LLM, DATABASE, RISK_GUARD, WEBHOOK
    severity = Column(String(20), default="WARNING") # CRITICAL, WARNING, INFO
    alert_title = Column(String(150), nullable=False)
    alert_description = Column(Text, nullable=False)
    auto_fix_action = Column(String(150), nullable=False)
    auto_fix_details = Column(JSON, nullable=True)
    status = Column(String(30), default="RESOLVED") # RESOLVED, AUTO_FIXING, REQUIRES_MANUAL
    resolved_at = Column(DateTime, default=datetime.datetime.utcnow)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, index=True)

class LifecycleEventType(str, Enum):
    SIGNAL_CREATED = "SIGNAL_CREATED"
    SIGNAL_UPDATED = "SIGNAL_UPDATED"
    ENTRY_ZONE_REACHED = "ENTRY_ZONE_REACHED"
    ENTRY_CONFIRMED = "ENTRY_CONFIRMED"
    TP1_HIT = "TP1_HIT"
    TP2_HIT = "TP2_HIT"
    TP3_HIT = "TP3_HIT"
    SL_HIT = "SL_HIT"
    SIGNAL_EXPIRED = "SIGNAL_EXPIRED"
    SIGNAL_CANCELLED = "SIGNAL_CANCELLED"
    SIGNAL_CLOSED = "SIGNAL_CLOSED"


class EventDeliveryStatus(str, Enum):
    PENDING = "PENDING"
    CLAIMED = "CLAIMED"
    SENT = "SENT"
    FAILED = "FAILED"
    UNCERTAIN_TIMEOUT = "UNCERTAIN_TIMEOUT"
    SUPPRESSED = "SUPPRESSED"


def _utc_now():
    return datetime.datetime.now(datetime.timezone.utc)


class SignalLifecycleModel(Base):
    """
    Persistent Signal Lifecycle State Machine Model for Institutional Market Surveillance.
    States: CANDIDATE, WAITING_CONFIRMATION, ACTIVE, TARGET_HIT, STOP_HIT, INVALIDATED, EXPIRED
    """
    __tablename__ = "signal_lifecycles"

    id = Column(Integer, primary_key=True, index=True)
    signal_id = Column(String(64), unique=True, index=True, nullable=False)
    symbol = Column(String(20), index=True, nullable=False)
    timeframe = Column(String(10), default="M15")
    direction = Column(String(10), nullable=False) # BUY, SELL
    current_state = Column(String(30), default="CANDIDATE", index=True, nullable=False)
    entry_price = Column(Float, nullable=False)
    stop_loss = Column(Float, nullable=False)
    take_profit_1 = Column(Float, nullable=False)
    take_profit_2 = Column(Float, nullable=True)
    take_profit_3 = Column(Float, nullable=True)
    risk_reward = Column(String(20), default="N/A")
    ai_score = Column(Integer, nullable=True)
    invalidation_reason_en = Column(Text, nullable=True)
    invalidation_reason_kh = Column(Text, nullable=True)
    state_history = Column(JSON, nullable=False) # List of transition objects
    telegram_message_id = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=_utc_now, index=True)
    updated_at = Column(DateTime, default=_utc_now)
    expires_at = Column(DateTime, nullable=True)


class SignalLifecycleEventModel(Base):
    """
    Persistent Signal Lifecycle Event Log with Unique Idempotency Keys.
    Guarantees strict at-most-once delivery across concurrent workers,
    application restarts, and transient network errors.
    """
    __tablename__ = "signal_lifecycle_events"

    id = Column(Integer, primary_key=True, index=True)
    signal_id = Column(String(64), index=True, nullable=False)
    event_type = Column(String(40), index=True, nullable=False)
    transition_index = Column(Integer, default=1, nullable=False)
    idempotency_key = Column(String(160), unique=True, index=True, nullable=False)
    symbol = Column(String(20), index=True, nullable=False)
    direction = Column(String(10), nullable=False)  # BUY, SELL
    timeframe = Column(String(10), default="M15")
    price = Column(Float, nullable=False)
    trigger_cause = Column(String(255), nullable=False)
    reason_en = Column(Text, nullable=True)
    reason_kh = Column(Text, nullable=True)
    from_state = Column(String(30), nullable=True)
    to_state = Column(String(30), nullable=False)

    delivery_status = Column(String(30), default=EventDeliveryStatus.PENDING.value, index=True, nullable=False)
    claimed_by_worker = Column(String(64), nullable=True)
    claimed_at = Column(DateTime, nullable=True)
    telegram_message_id = Column(String(64), nullable=True)
    telegram_chat_id = Column(String(64), nullable=True)
    telegram_sent_at = Column(DateTime, nullable=True)
    telegram_error = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)

    event_payload = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=_utc_now, index=True)
    updated_at = Column(DateTime, default=_utc_now)



class XAUUSDTelegramSignalModel(Base):
    """
    Dedicated persistent record for XAUUSD-only Telegram trading signals.
    Tracks generation, multi-agent consensus, atomic quota, Telegram delivery,
    real-time tick/candle lifecycle, and verified outcome calculation.
    """
    __tablename__ = "xauusd_telegram_signals"

    id = Column(Integer, primary_key=True, index=True)
    signal_id = Column(String(64), unique=True, index=True, nullable=False)
    canonical_symbol = Column(String(20), index=True, default="XAUUSD", nullable=False)
    direction = Column(String(10), index=True, nullable=False)  # BUY, SELL
    timeframes_analyzed = Column(JSON, nullable=False)  # e.g. ["D1", "H4", "H1", "M15", "M5"]

    # Price levels & Risk/Reward
    entry_price = Column(Float, nullable=False)
    entry_zone_low = Column(Float, nullable=True)
    entry_zone_high = Column(Float, nullable=True)
    stop_loss = Column(Float, nullable=False)
    take_profit_1 = Column(Float, nullable=False)
    take_profit_2 = Column(Float, nullable=True)
    take_profit_3 = Column(Float, nullable=True)
    risk_reward_1 = Column(Float, nullable=False, default=2.0)
    risk_reward_2 = Column(Float, nullable=True)
    risk_reward_3 = Column(Float, nullable=True)

    # Multi-Agent Consensus Details
    ai_confluence_score = Column(Integer, default=85)
    strategy_version = Column(String(50), default="ZYROX-SMC-V2.1")
    broker_source = Column(String(50), default="EXNESS_MT5")
    bid_price = Column(Float, nullable=True)
    ask_price = Column(Float, nullable=True)
    midpoint_price = Column(Float, nullable=True)
    quote_timestamp = Column(DateTime, nullable=True)
    setup_score_label = Column(String(100), default="Setup Score (out of 100, not win probability)")
    calibrated_probability = Column(Float, nullable=True)  # Distinct from setup score; only populated when statistically justified
    spread_points = Column(Float, nullable=True)  # Observed broker spread at inception; None when unverified
    estimated_trading_costs = Column(Float, default=0.0)  # Estimated round-turn transaction cost in pts/$
    execution_mode = Column(String(30), default="SHADOW_PAPER", index=True)  # SHADOW_PAPER, BACKTEST, VERIFIED_BROKER_EXECUTION
    consensus_summary = Column(Text, nullable=False)
    agent_opinions = Column(JSON, nullable=True)  # Dictionary of agent contributions
    eligible_agents_count = Column(Integer, default=0)
    participating_agents_count = Column(Integer, default=0)
    supporting_evidence = Column(JSON, nullable=True)  # List of supporting points
    invalidation_conditions_en = Column(Text, nullable=True)
    invalidation_conditions_kh = Column(Text, nullable=True)

    # Lifecycle & Telegram Delivery
    signal_status = Column(String(30), default="GENERATED", index=True, nullable=False)
    # GENERATED, VALIDATED, PENDING_DELIVERY, SENT, OPEN, TP1_HIT, TP2_HIT, TP3_HIT, SL_HIT, EXPIRED, CANCELLED, AMBIGUOUS
    telegram_delivery_status = Column(String(30), default="PENDING", index=True, nullable=False)
    # PENDING, SENDING, SENT, FAILED, DELIVERY_UNKNOWN
    telegram_message_id = Column(String(64), nullable=True)
    telegram_chat_id = Column(String(64), nullable=True)
    telegram_sent_at = Column(DateTime, nullable=True)
    telegram_error = Column(Text, nullable=True)
    idempotency_key = Column(String(128), unique=True, index=True, nullable=False)
    cambodia_date = Column(String(10), index=True, nullable=False)  # e.g. "2026-10-28" for atomic daily quota

    # Real-Time Outcome Tracking
    entry_reached = Column(Boolean, default=False)
    entry_reached_at = Column(DateTime, nullable=True)
    entry_reached_price = Column(Float, nullable=True)
    exit_price = Column(Float, nullable=True)
    exit_time = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)  # Explicit closed timestamp
    outcome = Column(String(20), default="PENDING", index=True, nullable=False)
    # PENDING, WIN, LOSS, EXPIRED_NO_ENTRY, CANCELLED, AMBIGUOUS
    outcome_policy_version = Column(String(30), default="TP1_CONSERVATIVE_V1")
    pnl_r_multiple = Column(Float, default=0.0)
    mfe_points = Column(Float, default=0.0)  # Max Favorable Excursion
    mae_points = Column(Float, default=0.0)  # Max Adverse Excursion

    # Audit Trail
    audit_history = Column(JSON, nullable=False)  # Array of state transitions
    created_at = Column(DateTime, default=_utc_now, index=True)
    updated_at = Column(DateTime, default=_utc_now)
    expires_at = Column(DateTime, nullable=True)


class XAUUSDDailyReportRecord(Base):
    """
    Persistent log of daily XAUUSD Telegram summary briefings to guarantee idempotency
    and prevent duplicate reports across scheduler restarts.
    """
    __tablename__ = "xauusd_daily_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_date = Column(String(10), unique=True, index=True, nullable=False)  # "YYYY-MM-DD" in Asia/Phnom_Penh
    idempotency_key = Column(String(128), unique=True, index=True, nullable=False)
    signals_sent_count = Column(Integer, default=0)
    wins_count = Column(Integer, default=0)
    losses_count = Column(Integer, default=0)
    unresolved_count = Column(Integer, default=0)
    expired_count = Column(Integer, default=0)
    ambiguous_count = Column(Integer, default=0)
    win_rate_percent = Column(Float, nullable=True)
    sample_size = Column(Integer, default=0)
    tp2_attainment_rate = Column(Float, nullable=True)
    tp3_attainment_rate = Column(Float, nullable=True)
    telegram_message_id = Column(String(64), nullable=True)
    dispatched_at = Column(DateTime, default=_utc_now)
    created_at = Column(DateTime, default=_utc_now)


class FifteenMinuteMarketReport(Base):
    """
    Persistent log of every scheduled 15-minute M15 candle close analysis cycle for XAUUSD Gold.
    Stores complete 100-point confluence breakdown, multi-agent reasons, and bilingual reports.
    Guarantees historical transparency including cycles where the decision is WAIT or HOLD.
    """
    __tablename__ = "fifteen_minute_market_reports"

    id = Column(Integer, primary_key=True, index=True)
    candle_close_utc = Column(String(32), unique=True, index=True, nullable=False)  # e.g. "2026-11-17 11:15:00 UTC"
    cycle_timestamp = Column(DateTime, default=_utc_now, index=True)
    symbol = Column(String(20), default="XAUUSD", index=True, nullable=False)
    timeframe = Column(String(10), default="M15", nullable=False)
    decision_status = Column(String(16), default="WAIT", index=True, nullable=False)  # WAIT, HOLD, BUY, SELL
    market_bias = Column(String(32), default="NEUTRAL")
    confluence_buy_score = Column(Integer, default=0)
    confluence_sell_score = Column(Integer, default=0)
    selected_score = Column(Integer, default=0)
    score_grade = Column(String(32), default="WEAK")
    is_actionable = Column(Boolean, default=False)
    market_price = Column(Float, nullable=True)
    spread = Column(Float, nullable=True)
    entry_price = Column(Float, nullable=True)
    stop_loss = Column(Float, nullable=True)
    take_profit_1 = Column(Float, nullable=True)
    take_profit_2 = Column(Float, nullable=True)
    take_profit_3 = Column(Float, nullable=True)
    risk_reward = Column(String(32), nullable=True)
    category_scores = Column(JSON, nullable=True)
    supporting_reasons = Column(JSON, nullable=True)
    contradicting_reasons = Column(JSON, nullable=True)
    missing_confirmations = Column(JSON, nullable=True)
    report_en = Column(Text, nullable=True)
    report_kh = Column(Text, nullable=True)
    telegram_dispatched = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_utc_now)


class VIPSubscriptionModel(Base):
    """
    Persistent model for Tiered VIP Telegram Subscriptions.
    Tracks membership tiers, personalized auto-expiring invite links,
    expiration timestamps, reminders, and payment tracking.
    """
    __tablename__ = "vip_subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(64), index=True, nullable=False)        # Telegram user ID (e.g. "123456789")
    username = Column(String(64), index=True, nullable=True)         # Telegram username (e.g. "john_trader")
    full_name = Column(String(128), nullable=True)                   # Telegram full name
    tier = Column(String(30), default="PRO", index=True, nullable=False)  # "FREE", "PRO", "VIP", "LIFETIME"
    status = Column(String(30), default="ACTIVE", index=True, nullable=False)  # "ACTIVE", "EXPIRED", "REVOKED", "PENDING_PAYMENT", "CANCELLED"
    channel_id = Column(String(64), index=True, nullable=False)     # Target Telegram VIP channel/group ID
    invite_link = Column(String(255), nullable=True)                 # Generated one-time expiring Telegram invite link
    invite_link_name = Column(String(64), nullable=True)
    member_limit = Column(Integer, default=1)
    duration_days = Column(Integer, default=30)
    is_lifetime = Column(Boolean, default=False)
    starts_at = Column(DateTime, default=_utc_now, nullable=False)
    expires_at = Column(DateTime, index=True, nullable=True)         # Null if is_lifetime=True
    last_reminded_at = Column(DateTime, nullable=True)               # Timestamp of last pre-expiry reminder
    payment_reference = Column(String(128), nullable=True)           # Bakong TxID / USDT TxHash / Admin Grant
    payment_amount = Column(Float, default=0.0)
    payment_currency = Column(String(10), default="USD")
    is_revoked = Column(Boolean, default=False)
    revoked_at = Column(DateTime, nullable=True)
    revoked_reason = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utc_now, index=True)
    updated_at = Column(DateTime, default=_utc_now)


class VIPInviteLinkRecord(Base):
    """
    Persistent log of generated Telegram VIP invite links with expiration dates
    and single-use member limits for auditability and revocation.
    """
    __tablename__ = "vip_invite_links"

    id = Column(Integer, primary_key=True, index=True)
    invite_link = Column(String(255), unique=True, index=True, nullable=False)
    channel_id = Column(String(64), index=True, nullable=False)
    user_id = Column(String(64), index=True, nullable=True)
    tier = Column(String(30), default="PRO", nullable=False)
    name = Column(String(64), nullable=True)
    expire_date_unix = Column(Integer, nullable=True)
    member_limit = Column(Integer, default=1)
    is_revoked = Column(Boolean, default=False)
    revoked_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utc_now, index=True)



# =============================================================================
# SAAS PLATFORM MODELS — USERS, TRIALS, SUBSCRIPTIONS, TELEGRAM, TICKETS, AUDIT
# =============================================================================

class User(Base):
    """
    Core User entity for ZYROX AI SaaS accounts.
    Secured with PBKDF2-HMAC-SHA256 password hashing.
    """
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    telegram_user_id = Column(String(64), unique=True, index=True, nullable=True)
    google_user_id = Column(String(64), unique=True, index=True, nullable=True)
    phone_number = Column(String(32), unique=True, index=True, nullable=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    salt = Column(String(64), nullable=False)
    full_name = Column(String(128), nullable=True)
    country = Column(String(64), nullable=True, default=None)
    role = Column(String(20), default="USER", index=True, nullable=False)  # "USER", "ADMIN"
    is_verified = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    language = Column(String(10), default="en", nullable=False)  # "en", "kh"
    timezone = Column(String(50), default="Asia/Phnom_Penh", nullable=False)
    onboarding_completed = Column(Boolean, default=False, nullable=False)
    onboarding_step = Column(Integer, default=1, nullable=False)
    onboarding_dismissed = Column(Boolean, default=False, nullable=False)
    tutorial_version = Column(String(20), default="v6.2.1", nullable=True)
    tutorial_last_seen_at = Column(DateTime, nullable=True)
    dashboard_preferences = Column(JSON, nullable=True, default=dict)
    referral_code = Column(String(32), unique=True, index=True, nullable=True)
    terms_accepted_at = Column(DateTime, nullable=True)
    terms_version = Column(String(20), default="v1.0")
    privacy_accepted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utc_now, index=True)
    updated_at = Column(DateTime, default=_utc_now)
    deleted_at = Column(DateTime, nullable=True)


class UserSession(Base):
    """
    Server-side session management. Stores SHA-256 hash of session token.
    Never exposes raw tokens in database.
    """
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(255), nullable=True)
    expires_at = Column(DateTime, index=True, nullable=False)
    created_at = Column(DateTime, default=_utc_now)
    last_seen_at = Column(DateTime, default=_utc_now)


class VerificationToken(Base):
    """
    Single-use tokens for email verification and secure password resets.
    """
    __tablename__ = "verification_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    token_type = Column(String(30), index=True, nullable=False)  # "EMAIL_VERIFICATION", "PASSWORD_RESET"
    expires_at = Column(DateTime, index=True, nullable=False)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utc_now)


class PhoneOTPChallenge(Base):
    """
    Cryptographic Phone SMS OTP challenges.
    Stores salted SHA-256 hash of OTP code, attempts count, expiry, and phone number.
    Never stores or logs raw OTP codes in database or responses.
    """
    __tablename__ = "phone_otp_challenges"

    id = Column(Integer, primary_key=True, index=True)
    phone_number = Column(String(32), index=True, nullable=False)
    otp_hash = Column(String(64), nullable=False)
    salt = Column(String(64), nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    max_attempts = Column(Integer, default=5, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    is_used = Column(Boolean, default=False, nullable=False)
    client_ip = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=_utc_now, index=True)


class SubscriptionPlan(Base):
    """
    Plan definition with configurable feature entitlements and quotas.
    """
    __tablename__ = "subscription_plans"

    id = Column(String(30), primary_key=True)  # "free_trial", "pro", "premium"
    name_en = Column(String(50), nullable=False)
    name_kh = Column(String(50), nullable=False)
    price_usd = Column(Float, default=0.0)  # Legacy API field; amount is canonical for checkout.
    amount = Column(Numeric(12, 2), nullable=False, default=0)
    billing_interval = Column(String(20), default="monthly")  # "trial", "monthly", "yearly", "lifetime"
    description = Column(Text, nullable=True)
    currency = Column(String(3), nullable=False, default="USD")
    interval_count = Column(Integer, nullable=False, default=1)
    trial_days = Column(Integer, nullable=False, default=0)
    max_ai_scans_per_day = Column(Integer, default=10)
    max_deep_analysis_per_day = Column(Integer, default=3)
    signal_alerts_target_min_per_day = Column(Integer, default=0)
    max_signal_alerts_per_day = Column(Integer, default=0)
    max_watchlists = Column(Integer, default=5)
    backtesting_enabled = Column(Boolean, default=False)
    telegram_alerts_enabled = Column(Boolean, default=True)
    agent_debate_enabled = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_utc_now)
    updated_at = Column(DateTime, default=_utc_now, onupdate=_utc_now)

    @property
    def slug(self):
        """The existing string primary key already serves as the stable plan slug."""
        return self.id

    @property
    def name(self):
        """Compatibility view for payment-facing code; keeps localized labels intact."""
        return self.name_en

# The SaaS entitlement plan is also the payment plan catalog. Keep one source of
# truth for features and fixed-precision checkout prices while exposing a
# domain-specific import name.
PaymentPlan = SubscriptionPlan


class PaymentInvoice(Base):
    """One customer-initiated payment attempt for a SaaS plan."""
    __tablename__ = "payment_invoices"
    __table_args__ = (
        Index(
            "uq_payment_pending_user_plan",
            "user_id",
            "plan_id",
            unique=True,
            sqlite_where=text("status = 'PENDING'"),
            postgresql_where=text("status = 'PENDING'"),
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    plan_id = Column(String(30), ForeignKey("subscription_plans.id"), index=True, nullable=False)
    invoice_number = Column(String(64), unique=True, index=True, nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    original_amount = Column(Numeric(12, 2), nullable=True)
    discount_amount = Column(Numeric(12, 2), nullable=False, default=0)
    proration_credit_amount = Column(Numeric(12, 2), nullable=False, default=0)
    promo_code = Column(String(40), nullable=True, index=True)
    billing_action = Column(String(24), nullable=False, default="NEW")
    currency = Column(String(3), nullable=False, default="USD")
    provider = Column(String(32), nullable=False, default="aba_payway")
    provider_transaction_id = Column(String(64), nullable=True, index=True)
    status = Column(String(24), nullable=False, default="PENDING", index=True)
    checkout_reference = Column(String(64), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime, nullable=True, index=True)
    paid_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utc_now, nullable=False, index=True)
    updated_at = Column(DateTime, default=_utc_now, onupdate=_utc_now, nullable=False)


class PaymentTransaction(Base):
    """Provider transaction and verification audit record; no card data is stored."""
    __tablename__ = "payment_transactions"
    __table_args__ = (
        UniqueConstraint("provider", "provider_transaction_id", name="uq_payment_provider_transaction"),
    )

    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("payment_invoices.id"), index=True, nullable=False)
    provider = Column(String(32), nullable=False, default="aba_payway")
    provider_transaction_id = Column(String(64), nullable=True, index=True)
    provider_reference = Column(String(128), nullable=True, index=True)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False)
    status = Column(String(24), nullable=False, index=True)
    verification_status = Column(String(24), nullable=False, index=True)
    raw_response_redacted = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=_utc_now, nullable=False, index=True)


class PaymentWebhookEvent(Base):
    """Deduplication and processing ledger for provider callbacks."""
    __tablename__ = "payment_webhook_events"
    __table_args__ = (
        UniqueConstraint("provider", "event_reference", name="uq_payment_webhook_provider_event"),
    )

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(32), nullable=False, default="aba_payway")
    event_reference = Column(String(128), nullable=False)
    event_type = Column(String(64), nullable=True)
    processing_status = Column(String(24), nullable=False, default="RECEIVED", index=True)
    received_at = Column(DateTime, default=_utc_now, nullable=False, index=True)
    processed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)


class UserSubscription(Base):
    """
    Active user subscription or trial entitlement.
    """
    __tablename__ = "user_subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)
    plan_id = Column(String(30), ForeignKey("subscription_plans.id"), nullable=False)
    status = Column(String(30), default="trial_active", index=True, nullable=False)
    # "pending_verification", "trial_active", "trial_expired", "active_paid", "past_due", "canceled", "suspended"
    trial_starts_at = Column(DateTime, nullable=True)
    trial_expires_at = Column(DateTime, index=True, nullable=True)
    current_period_starts_at = Column(DateTime, nullable=True)
    current_period_expires_at = Column(DateTime, nullable=True)
    grace_until = Column(DateTime, nullable=True, index=True)
    scheduled_plan_id = Column(String(30), nullable=True)
    scheduled_change_at = Column(DateTime, nullable=True)
    last_reminder_stage = Column(String(24), nullable=True)
    last_reminder_period_key = Column(String(40), nullable=True)
    cancel_at_period_end = Column(Boolean, default=False)
    auto_renew = Column(Boolean, nullable=False, default=False)
    invoice_id = Column(Integer, ForeignKey("payment_invoices.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=_utc_now)
    updated_at = Column(DateTime, default=_utc_now)


class PromoCode(Base):
    """
    Promotional discount codes and trial extensions for SaaS plan checkouts.
    """
    __tablename__ = "promo_codes"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(40), unique=True, index=True, nullable=False)
    discount_type = Column(String(16), nullable=False, default="percent")  # "percent" | "fixed_usd"
    discount_value = Column(Numeric(12, 2), nullable=False, default=0)
    bonus_trial_days = Column(Integer, nullable=False, default=0)
    max_redemptions = Column(Integer, nullable=True)
    redemptions_count = Column(Integer, nullable=False, default=0)
    applicable_plan_ids = Column(JSON, nullable=True)  # null/empty = all paid plans
    starts_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True, index=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    description = Column(String(255), nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=_utc_now, nullable=False)


class PromoRedemption(Base):
    """
    Tracks promo code usage per user and invoice so each user redeems once.
    """
    __tablename__ = "promo_redemptions"
    __table_args__ = (
        UniqueConstraint("promo_code_id", "user_id", name="uq_promo_redemption_user"),
    )

    id = Column(Integer, primary_key=True, index=True)
    promo_code_id = Column(Integer, ForeignKey("promo_codes.id"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    invoice_id = Column(Integer, ForeignKey("payment_invoices.id"), index=True, nullable=False)
    discount_applied_usd = Column(Numeric(12, 2), nullable=False, default=0)
    created_at = Column(DateTime, default=_utc_now, nullable=False)


class ReferralAttribution(Base):
    """
    Records member referral attribution and rewards on first paid conversion.
    """
    __tablename__ = "referral_attributions"

    id = Column(Integer, primary_key=True, index=True)
    referrer_user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    referred_user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)
    referral_code = Column(String(32), index=True, nullable=False)
    reward_days_granted = Column(Integer, nullable=False, default=0)
    converted_invoice_id = Column(Integer, ForeignKey("payment_invoices.id"), nullable=True, index=True)
    rewarded_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utc_now, nullable=False)


class TrialGrantRecord(Base):
    """
    Persistent audit ledger of 14-day trial grants to prevent duplicate abuse.
    """
    __tablename__ = "trial_grants"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    email = Column(String(255), index=True, nullable=False)
    duration_days = Column(Integer, default=14)
    starts_at = Column(DateTime, default=_utc_now, nullable=False)
    expires_at = Column(DateTime, index=True, nullable=False)
    status = Column(String(20), default="ACTIVE", index=True, nullable=False)  # "ACTIVE", "EXPIRED", "REVOKED"
    created_at = Column(DateTime, default=_utc_now)


class AIUsageRecord(Base):
    """
    Granular accounting of AI and market analysis usage per user.
    """
    __tablename__ = "ai_usage_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    request_type = Column(String(50), nullable=False)  # "standard_scan", "deep_analysis", "chat_ai", "backtest"
    symbol = Column(String(20), default="XAUUSD")
    tokens_used = Column(Integer, default=0)
    cost_usd = Column(Float, default=0.0)
    model_used = Column(String(100), nullable=True)
    date_str = Column(String(10), index=True, nullable=False)  # "YYYY-MM-DD"
    created_at = Column(DateTime, default=_utc_now, index=True)


class TelegramLink(Base):
    """
    Cryptographic Telegram account binding.
    """
    __tablename__ = "telegram_links"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)
    telegram_chat_id = Column(String(64), unique=True, index=True, nullable=True)
    telegram_username = Column(String(64), nullable=True)
    telegram_first_name = Column(String(128), nullable=True)
    linking_token = Column(String(64), unique=True, index=True, nullable=True)
    linking_token_expires_at = Column(DateTime, nullable=True)
    is_linked = Column(Boolean, default=False, index=True, nullable=False)
    linked_at = Column(DateTime, nullable=True)
    unlinked_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utc_now)


class NotificationPreferences(Base):
    """
    User-configurable notification dispatch preferences.
    """
    __tablename__ = "notification_preferences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)
    ai_analysis_completed = Column(Boolean, default=True)
    signal_generated = Column(Boolean, default=True)
    signal_invalidated = Column(Boolean, default=True)
    macro_events = Column(Boolean, default=True)
    daily_summary = Column(Boolean, default=True)
    trial_expiration_reminders = Column(Boolean, default=True)
    subscription_status_changes = Column(Boolean, default=True)
    system_announcements = Column(Boolean, default=True)
    paper_trade_alerts = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=_utc_now)
    updated_at = Column(DateTime, default=_utc_now)


class PriceAlert(Base):
    """Persistent user price alert evaluated in real time with optional Telegram notification."""
    __tablename__ = "price_alerts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol = Column(String(20), nullable=False, index=True)
    condition = Column(String(16), nullable=False)  # ABOVE | BELOW
    target_price = Column(Float, nullable=False)
    note = Column(String(240), nullable=True)
    notify_telegram = Column(Boolean, default=True, nullable=False)
    status = Column(String(20), default="ARMED", nullable=False, index=True)  # ARMED | TRIGGERED | CANCELLED
    triggered_price = Column(Float, nullable=True)
    triggered_at = Column(DateTime, nullable=True)
    acknowledged = Column(Boolean, default=False, nullable=False, index=True)
    telegram_sent = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=_utc_now, index=True)


class MarketSymbolRegistry(Base):
    """Cached provider-discovered instruments available to the Market Explorer."""
    __tablename__ = "market_symbol_registry"
    __table_args__ = (
        UniqueConstraint("provider", "provider_symbol", name="uq_market_symbol_provider_symbol"),
        Index("ix_market_symbol_search", "symbol", "asset_class", "enabled"),
    )

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(32), nullable=False, index=True)
    display_name = Column(String(128), nullable=False)
    asset_class = Column(String(20), nullable=False, index=True)
    provider = Column(String(40), nullable=False)
    provider_symbol = Column(String(64), nullable=False)
    aliases = Column(JSON, nullable=True)
    tv_symbol = Column(String(80), nullable=True)
    enabled = Column(Boolean, default=True, nullable=False, index=True)
    last_verified_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=_utc_now, nullable=False)


class UserWatchlist(Base):
    """A named personal market list owned by one SaaS user."""
    __tablename__ = "user_watchlists"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_user_watchlist_name"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=_utc_now, nullable=False)


class UserWatchlistItem(Base):
    """Canonical symbols in a user's watchlist; provider mappings stay in the registry."""
    __tablename__ = "user_watchlist_items"
    __table_args__ = (UniqueConstraint("watchlist_id", "symbol", name="uq_watchlist_symbol"),)

    id = Column(Integer, primary_key=True, index=True)
    watchlist_id = Column(Integer, ForeignKey("user_watchlists.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol = Column(String(32), nullable=False, index=True)
    created_at = Column(DateTime, default=_utc_now, nullable=False)


class UserRecentAnalysis(Base):
    """Small, non-sensitive history of a user's selected analysis inputs."""
    __tablename__ = "user_recent_analysis"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol = Column(String(32), nullable=False, index=True)
    timeframe = Column(String(8), nullable=False)
    mode = Column(String(16), nullable=False)
    profile = Column(String(16), nullable=False)
    created_at = Column(DateTime, default=_utc_now, nullable=False, index=True)


class MarketAnalysisJob(Base):
    """Persisted job and real backend progress for user-requested market analysis."""
    __tablename__ = "market_analysis_jobs"

    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    symbol = Column(String(32), nullable=False, index=True)
    timeframe = Column(String(8), nullable=False)
    mode = Column(String(16), nullable=False)
    profile = Column(String(16), nullable=False)
    status = Column(String(20), nullable=False, default="QUEUED", index=True)
    stage = Column(String(40), nullable=False, default="QUEUED")
    result = Column(JSON, nullable=True)
    error_code = Column(String(40), nullable=True)
    created_at = Column(DateTime, default=_utc_now, nullable=False, index=True)
    updated_at = Column(DateTime, default=_utc_now, nullable=False)


class SupportTicket(Base):
    """
    Support ticket inquiry and resolution tracking.
    """
    __tablename__ = "support_tickets"

    id = Column(String(30), primary_key=True)  # "TICK-YYYYMMDD-XXXX"
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    category = Column(String(50), nullable=False)  # "account", "trial", "billing", "telegram", "ai_analysis", "technical"
    subject = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String(30), default="OPEN", index=True, nullable=False)  # "OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"
    priority = Column(String(20), default="NORMAL", nullable=False)
    admin_response = Column(Text, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utc_now, index=True)


class AuditLog(Base):
    """
    Immutable audit log for security events and administrative actions.
    """
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_user_id = Column(Integer, nullable=True)
    action = Column(String(100), index=True, nullable=False)
    target_type = Column(String(50), nullable=True)
    target_id = Column(String(100), nullable=True)
    details = Column(JSON, nullable=True)
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime, default=_utc_now, index=True)


# =============================================================================
# V7 MULTI-TENANT SAAS RBAC, SYSTEM SETTINGS & FEATURE FLAGS
# =============================================================================

class Role(Base):
    """System and custom roles for RBAC authorization."""
    __tablename__ = "roles"

    id = Column(String(50), primary_key=True)  # "super_admin", "admin", "premium_user", "user"
    name = Column(String(100), nullable=False)
    description = Column(String(255), nullable=True)
    is_system_role = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=_utc_now, server_default=text("CURRENT_TIMESTAMP"), nullable=False)


class Permission(Base):
    """Granular operational permissions for platform features."""
    __tablename__ = "permissions"

    id = Column(String(100), primary_key=True)  # e.g., "users.read", "ai.providers.manage"
    category = Column(String(50), index=True, nullable=False)
    description = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=_utc_now, server_default=text("CURRENT_TIMESTAMP"), nullable=False)


class UserRole(Base):
    """Many-to-many mapping of users to assigned roles."""
    __tablename__ = "user_roles"
    __table_args__ = (
        UniqueConstraint("user_id", "role_id", name="uq_user_role"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    role_id = Column(String(50), ForeignKey("roles.id", ondelete="CASCADE"), index=True, nullable=False)
    granted_by = Column(Integer, nullable=True)
    granted_at = Column(DateTime, default=_utc_now, server_default=text("CURRENT_TIMESTAMP"), nullable=False)


class RolePermission(Base):
    """Many-to-many mapping of roles to granted permissions."""
    __tablename__ = "role_permissions"
    __table_args__ = (
        UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    role_id = Column(String(50), ForeignKey("roles.id", ondelete="CASCADE"), index=True, nullable=False)
    permission_id = Column(String(100), ForeignKey("permissions.id", ondelete="CASCADE"), index=True, nullable=False)
    granted_at = Column(DateTime, default=_utc_now, server_default=text("CURRENT_TIMESTAMP"), nullable=False)


class SystemSetting(Base):
    """Super Admin runtime configuration key-value store."""
    __tablename__ = "system_settings"

    key = Column(String(100), primary_key=True)
    value = Column(Text, nullable=True)
    is_secret = Column(Boolean, default=False, nullable=False)
    description = Column(String(255), nullable=True)
    updated_by = Column(Integer, nullable=True)
    updated_at = Column(DateTime, default=_utc_now, server_default=text("CURRENT_TIMESTAMP"), nullable=False)


class FeatureFlag(Base):
    """Feature flag toggles and role-gated access rules."""
    __tablename__ = "feature_flags"

    key = Column(String(100), primary_key=True)
    enabled = Column(Boolean, default=False, nullable=False)
    description = Column(String(255), nullable=True)
    allowed_roles = Column(JSON, nullable=True)
    rollout_percentage = Column(Integer, default=100, nullable=False)
    updated_by = Column(Integer, nullable=True)
    updated_at = Column(DateTime, default=_utc_now, server_default=text("CURRENT_TIMESTAMP"), nullable=False)

