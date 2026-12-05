"""
Unified Real-Time Signal Performance Analytics & Auto-Grading Engine
====================================================================
Aggregates verified metrics across:
  - Persisted AI analysis & scan lifecycle records (`signal_lifecycles`, all symbols/TFs)
  - Dedicated XAUUSD Telegram signal ledger (`xauusd_telegram_signals`)
  - Paper Trading ledger (`paper_trades`) when filtering by `dataset=PAPER`

Never fabricates win rates: returns `None` (`--`) for win rate and TP/SL hit rates
until at least one tracked signal reaches a genuine TP1/TP2/TP3 or SL resolution.
"""

from dataclasses import dataclass
import datetime
import logging
import math
import os
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from taikry.database.models import (
    PaperTrade,
    SignalLifecycleModel,
    XAUUSDTelegramSignalModel,
)
from taikry.database.session import SessionLocal
from taikry.trading.xauusd_signal_engine import get_cambodia_date_str

logger = logging.getLogger("taikry.trading.performance_analytics")

_REALTIME_GRADE_LOCK = threading.Lock()
_LAST_GRADE_TS = 0.0


@dataclass
class _NormalizedMetricRecord:
    signal_id: str
    symbol: str
    timeframe: str
    direction: str
    strategy_version: str
    execution_mode: str
    created_at: Optional[datetime.datetime]
    outcome: str  # WIN, LOSS, PENDING, EXPIRED_NO_ENTRY, CANCELLED, AMBIGUOUS
    tp1_hit: bool
    tp2_hit: bool
    tp3_hit: bool
    sl_hit: bool
    pnl_r: float
    planned_rr: float


def _as_utc(dt_val: Optional[datetime.datetime]) -> Optional[datetime.datetime]:
    if dt_val is None:
        return None
    if dt_val.tzinfo is None:
        return dt_val.replace(tzinfo=datetime.timezone.utc)
    return dt_val.astimezone(datetime.timezone.utc)


def grade_active_signals_realtime(
    cached_prices: Optional[Dict[str, float]] = None,
    fetch_missing: bool = False,
    min_interval_seconds: float = 0.0,
) -> Dict[str, int]:
    """
    Evaluates open/waiting lifecycle signals, XAUUSD signals, and paper trades
    against fresh market prices so TP1/TP2/TP3 and SL outcomes update in real time.
    Fast-paths (<1ms) when no open records exist.
    """
    global _LAST_GRADE_TS
    now_mono = time.monotonic()
    if min_interval_seconds > 0 and (now_mono - _LAST_GRADE_TS) < min_interval_seconds:
        return {"evaluated_symbols": 0, "lifecycle_events": 0, "xauusd_events": 0, "paper_events": 0}

    if not _REALTIME_GRADE_LOCK.acquire(blocking=False):
        return {"evaluated_symbols": 0, "lifecycle_events": 0, "xauusd_events": 0, "paper_events": 0}

    try:
        db = SessionLocal()
        try:
            open_lifecycle_syms = {
                row[0]
                for row in db.query(SignalLifecycleModel.symbol).filter(
                    SignalLifecycleModel.current_state.in_([
                        "WAITING_CONFIRMATION",
                        "ACTIVE",
                        "TARGET_HIT",
                    ])
                ).distinct().all()
                if row[0]
            }
            has_open_xauusd = (
                db.query(XAUUSDTelegramSignalModel.id).filter(
                    XAUUSDTelegramSignalModel.canonical_symbol == "XAUUSD",
                    XAUUSDTelegramSignalModel.telegram_delivery_status == "SENT",
                    XAUUSDTelegramSignalModel.signal_status.in_(["SENT", "OPEN"]),
                ).first()
                is not None
            )
            open_paper_syms = {
                row[0]
                for row in db.query(PaperTrade.symbol).filter(
                    PaperTrade.status.in_(["OPEN", "PENDING_LIMIT"])
                ).distinct().all()
                if row[0]
            }
            try:
                from taikry.trading.price_alerts import get_open_alert_symbols
                open_alert_syms = get_open_alert_symbols(db)
            except Exception:
                open_alert_syms = set()
        finally:
            db.close()

        needed_syms = set(open_lifecycle_syms) | set(open_paper_syms) | set(open_alert_syms)
        if has_open_xauusd:
            needed_syms.add("XAUUSD")

        if not needed_syms:
            _LAST_GRADE_TS = time.monotonic()
            return {"evaluated_symbols": 0, "lifecycle_events": 0, "xauusd_events": 0, "paper_events": 0, "price_alert_events": 0}

        live_prices: Dict[str, float] = {}
        if cached_prices:
            for k, v in cached_prices.items():
                try:
                    fv = float(v)
                    if math.isfinite(fv) and fv > 0:
                        live_prices[str(k).strip().upper()] = fv
                except (TypeError, ValueError):
                    pass

        missing_syms = [s for s in needed_syms if s not in live_prices]
        if missing_syms and fetch_missing and not os.getenv("PYTEST_CURRENT_TEST"):
            try:
                from taikry.data.providers import market_data_engine
                from taikry.data.validator import check_data_freshness
                for sym in missing_syms:
                    try:
                        p, src, ts = market_data_engine.get_verified_price(sym)
                        freshness = check_data_freshness(sym, ts, "M5")
                        if (
                            p
                            and math.isfinite(float(p))
                            and float(p) > 0
                            and freshness.get("fresh")
                            and not any(m in str(src).upper() for m in ("DEMO", "SYNTHETIC", "UNAVAILABLE"))
                        ):
                            live_prices[sym] = float(p)
                    except Exception:
                        pass
            except Exception:
                pass

        if not live_prices:
            return {"evaluated_symbols": 0, "lifecycle_events": 0, "xauusd_events": 0, "paper_events": 0}

        lc_count = 0
        xau_count = 0
        paper_count = 0
        alert_count = 0

        if open_lifecycle_syms:
            try:
                from taikry.trading.lifecycle import signal_lifecycle_manager
                lc_events = signal_lifecycle_manager.evaluate_signals(live_prices)
                lc_count = len(lc_events or [])
            except Exception as exc:
                logger.warning("Real-time lifecycle evaluation warning: %s", exc)

        if has_open_xauusd and "XAUUSD" in live_prices:
            try:
                from taikry.trading.xauusd_tracker import xauusd_performance_tracker
                x_events = xauusd_performance_tracker.evaluate_signals_against_market(live_prices["XAUUSD"])
                xau_count = len(x_events or [])
            except Exception as exc:
                logger.warning("Real-time XAUUSD signal evaluation warning: %s", exc)

        if open_paper_syms:
            try:
                from taikry.trading.paper_trading import paper_trading_engine
                fills = paper_trading_engine.evaluate_pending_orders(live_prices)
                closed = paper_trading_engine.update_open_trades(live_prices)
                paper_count = len(fills or []) + len(closed or [])
                if closed:
                    from taikry.trading.paper_trade_alerts import dispatch_paper_trade_alert
                    for ev in closed:
                        if ev.get("user_id") is not None:
                            dispatch_paper_trade_alert(ev)
            except Exception as exc:
                logger.warning("Real-time paper trade evaluation warning: %s", exc)

        if open_alert_syms:
            try:
                from taikry.trading.price_alerts import evaluate_price_alerts_against_prices
                alert_db = SessionLocal()
                try:
                    alert_count = evaluate_price_alerts_against_prices(alert_db, live_prices)
                finally:
                    alert_db.close()
            except Exception as exc:
                logger.warning("Real-time price alert evaluation warning: %s", exc)

        _LAST_GRADE_TS = time.monotonic()
        return {
            "evaluated_symbols": len(live_prices),
            "lifecycle_events": lc_count,
            "xauusd_events": xau_count,
            "paper_events": paper_count,
            "price_alert_events": alert_count,
        }
    finally:
        _REALTIME_GRADE_LOCK.release()


def _normalize_lifecycle_row(m: SignalLifecycleModel) -> _NormalizedMetricRecord:
    history = m.state_history if isinstance(m.state_history, list) else []
    ev_types = {str(item.get("event_type", "")).upper() for item in history if isinstance(item, dict) and item.get("event_type")}
    meta_0 = history[0] if history and isinstance(history[0], dict) else {}

    strategy_version = str(meta_0.get("strategy_version") or "ZYROX-AI-CONSENSUS")
    execution_mode = str(meta_0.get("execution_mode") or "SHADOW_PAPER")
    curr = str(m.current_state or "").upper()

    tp3 = "TP3_HIT" in ev_types
    tp2 = tp3 or ("TP2_HIT" in ev_types)
    tp1 = tp2 or ("TP1_HIT" in ev_types) or (curr == "TARGET_HIT")
    sl_reached = ("SL_HIT" in ev_types) or (curr == "STOP_HIT")

    risk = abs(float(m.entry_price) - float(m.stop_loss)) if (m.entry_price and m.stop_loss) else 0.0
    if risk > 0:
        rr1 = round(abs(float(m.take_profit_1) - float(m.entry_price)) / risk, 2) if m.take_profit_1 else 1.0
        rr2 = round(abs(float(m.take_profit_2) - float(m.entry_price)) / risk, 2) if m.take_profit_2 else 2.0
        rr3 = round(abs(float(m.take_profit_3) - float(m.entry_price)) / risk, 2) if m.take_profit_3 else 3.0
    else:
        rr1, rr2, rr3 = 1.0, 2.0, 3.0

    # TP1_CONSERVATIVE_V1: once TP1 is attained, outcome counts as a resolved WIN at the highest attained target.
    if tp1:
        outcome = "WIN"
        pnl_r = rr3 if tp3 else (rr2 if tp2 else rr1)
        sl_hit = False
    elif sl_reached:
        outcome = "LOSS"
        pnl_r = -1.0
        sl_hit = True
    elif curr in {"CANDIDATE", "WAITING_CONFIRMATION", "ACTIVE"}:
        outcome = "PENDING"
        pnl_r = 0.0
        sl_hit = False
    elif curr == "EXPIRED":
        outcome = "EXPIRED_NO_ENTRY"
        pnl_r = 0.0
        sl_hit = False
    else:
        outcome = "CANCELLED"
        pnl_r = 0.0
        sl_hit = False

    return _NormalizedMetricRecord(
        signal_id=m.signal_id,
        symbol=str(m.symbol or "UNKNOWN").upper(),
        timeframe=str(m.timeframe or "M15").upper(),
        direction=str(m.direction or "BUY").upper(),
        strategy_version=strategy_version,
        execution_mode=execution_mode,
        created_at=_as_utc(m.created_at),
        outcome=outcome,
        tp1_hit=tp1,
        tp2_hit=tp2,
        tp3_hit=tp3,
        sl_hit=sl_hit,
        pnl_r=round(pnl_r, 2),
        planned_rr=rr1,
    )


def _normalize_xauusd_row(s: XAUUSDTelegramSignalModel) -> _NormalizedMetricRecord:
    st = str(s.signal_status or "").upper()
    out = str(s.outcome or "PENDING").upper()
    tp3 = st == "TP3_HIT"
    tp2 = tp3 or (st == "TP2_HIT")
    tp1 = tp2 or (st == "TP1_HIT") or (out == "WIN")
    sl_hit = (st == "SL_HIT") or (out == "LOSS")
    tfs = s.timeframes_analyzed if isinstance(s.timeframes_analyzed, list) and s.timeframes_analyzed else []
    tf_label = "M15" if "M15" in tfs else (str(tfs[-1]) if tfs else "M15")

    return _NormalizedMetricRecord(
        signal_id=s.signal_id,
        symbol="XAUUSD",
        timeframe=tf_label,
        direction=str(s.direction or "BUY").upper(),
        strategy_version=str(getattr(s, "strategy_version", None) or "ZYROX-SMC-V2.1"),
        execution_mode=str(getattr(s, "execution_mode", None) or "SHADOW_PAPER"),
        created_at=_as_utc(s.created_at),
        outcome=out,
        tp1_hit=tp1,
        tp2_hit=tp2,
        tp3_hit=tp3,
        sl_hit=sl_hit,
        pnl_r=round(float(s.pnl_r_multiple or 0.0), 2),
        planned_rr=round(float(s.risk_reward_1 or 1.0), 2),
    )


def _normalize_paper_trade_row(t: PaperTrade) -> _NormalizedMetricRecord:
    st = str(t.status or "").upper()
    er = str(t.exit_reason or "").upper()
    pnl_val = float(t.pnl or 0.0)
    r_mult = float(t.r_multiple or 0.0)

    tp3 = er == "HIT_TP3"
    tp2 = tp3 or (er == "HIT_TP2")
    tp1 = tp2 or (er == "HIT_TP1")
    sl_hit = er == "HIT_SL"

    if st == "CLOSED":
        if tp1 or pnl_val > 0:
            outcome = "WIN"
            if not tp1 and t.exit_price and t.take_profit_1:
                is_buy = str(t.direction).upper() == "BUY"
                tp1 = (t.exit_price >= t.take_profit_1) if is_buy else (t.exit_price <= t.take_profit_1)
                if not tp2 and t.take_profit_2:
                    tp2 = (t.exit_price >= t.take_profit_2) if is_buy else (t.exit_price <= t.take_profit_2)
                if not tp3 and t.take_profit_3:
                    tp3 = (t.exit_price >= t.take_profit_3) if is_buy else (t.exit_price <= t.take_profit_3)
            if r_mult <= 0 and t.risk_amount and t.risk_amount > 0 and pnl_val > 0:
                r_mult = round(pnl_val / float(t.risk_amount), 2)
            elif r_mult <= 0:
                r_mult = 1.0
        else:
            outcome = "LOSS"
            if not sl_hit:
                sl_hit = True
            if r_mult >= 0:
                r_mult = -round(abs(pnl_val / float(t.risk_amount)), 2) if (t.risk_amount and t.risk_amount > 0 and pnl_val < 0) else -1.0
    elif st in {"OPEN", "PENDING_LIMIT"}:
        outcome = "PENDING"
        r_mult = 0.0
    elif st == "EXPIRED":
        outcome = "EXPIRED_NO_ENTRY"
        r_mult = 0.0
    else:
        outcome = "CANCELLED"
        r_mult = 0.0

    risk = abs(float(t.entry_price) - float(t.stop_loss)) if (t.entry_price and t.stop_loss) else 0.0
    planned_rr = round(abs(float(t.take_profit_1) - float(t.entry_price)) / risk, 2) if (risk > 0 and t.take_profit_1) else 1.0

    return _NormalizedMetricRecord(
        signal_id=f"PAPER-{t.id}",
        symbol=str(t.symbol or "XAUUSD").upper(),
        timeframe="LIVE",
        direction=str(t.direction or "BUY").upper(),
        strategy_version=f"PAPER-{str(getattr(t, 'order_type', 'MARKET') or 'MARKET').upper()}",
        execution_mode="PAPER_TRADING",
        created_at=_as_utc(t.created_at),
        outcome=outcome,
        tp1_hit=tp1,
        tp2_hit=tp2,
        tp3_hit=tp3,
        sl_hit=sl_hit,
        pnl_r=round(r_mult, 2),
        planned_rr=planned_rr,
    )


def _compute_subset(records: List[_NormalizedMetricRecord], execution_mode: str = "SHADOW_PAPER") -> Dict[str, Any]:
    total_sent = len(records)
    wins = sum(1 for r in records if r.outcome == "WIN")
    losses = sum(1 for r in records if r.outcome == "LOSS")
    resolved_sample = wins + losses

    open_unresolved = sum(1 for r in records if r.outcome == "PENDING")
    expired_no_entry = sum(1 for r in records if r.outcome == "EXPIRED_NO_ENTRY")
    cancelled = sum(1 for r in records if r.outcome == "CANCELLED")
    ambiguous = sum(1 for r in records if r.outcome == "AMBIGUOUS")

    tp1_hits = sum(1 for r in records if r.tp1_hit)
    tp2_hits = sum(1 for r in records if r.tp2_hit)
    tp3_hits = sum(1 for r in records if r.tp3_hit)
    sl_hits = sum(1 for r in records if r.sl_hit)

    if resolved_sample > 0:
        win_rate_val: Optional[float] = round((wins / float(resolved_sample)) * 100.0, 1)
        win_rate_str = f"{win_rate_val:.1f}% ({wins}/{resolved_sample})"
        sl_rate_val: Optional[float] = round((sl_hits / float(resolved_sample)) * 100.0, 1)
        tp1_rate: Optional[float] = round((tp1_hits / float(resolved_sample)) * 100.0, 1)
        tp2_rate: Optional[float] = round((tp2_hits / float(resolved_sample)) * 100.0, 1)
        tp3_rate: Optional[float] = round((tp3_hits / float(resolved_sample)) * 100.0, 1)
    else:
        win_rate_val = None
        win_rate_str = "N/A — insufficient resolved trades"
        sl_rate_val = None
        tp1_rate = None
        tp2_rate = None
        tp3_rate = None

    gross_profit_r = round(sum(r.pnl_r for r in records if r.outcome == "WIN" and r.pnl_r > 0), 2)
    gross_loss_r = round(sum(abs(r.pnl_r) for r in records if r.outcome == "LOSS" and r.pnl_r < 0), 2)
    net_r = round(gross_profit_r - gross_loss_r, 2)

    if gross_loss_r > 0:
        profit_factor = round(gross_profit_r / gross_loss_r, 2)
    elif gross_profit_r > 0:
        profit_factor = round(gross_profit_r, 2)
    else:
        profit_factor = 0.0

    avg_win_r = round(gross_profit_r / max(1, wins), 2) if wins > 0 else 0.0
    avg_loss_r = round(gross_loss_r / max(1, losses), 2) if losses > 0 else 0.0

    if resolved_sample > 0:
        p_win = wins / float(resolved_sample)
        p_loss = losses / float(resolved_sample)
        expectancy_r = round((p_win * avg_win_r) - (p_loss * avg_loss_r), 2)
    else:
        expectancy_r = 0.0

    avg_rr = round(sum(r.planned_rr for r in records) / float(total_sent), 2) if total_sent > 0 else 0.0

    running_r = 0.0
    peak_r = 0.0
    max_dd_r = 0.0
    for r in records:
        if r.outcome in {"WIN", "LOSS"}:
            running_r += r.pnl_r
            if running_r > peak_r:
                peak_r = running_r
            dd = peak_r - running_r
            if dd > max_dd_r:
                max_dd_r = dd

    return {
        "total_sent_count": total_sent,
        "resolved_sample_size": resolved_sample,
        "wins_count": wins,
        "losses_count": losses,
        "open_unresolved_count": open_unresolved,
        "expired_no_entry_count": expired_no_entry,
        "cancelled_count": cancelled,
        "ambiguous_count": ambiguous,
        "win_rate_percent": win_rate_val,
        "win_rate_display": win_rate_str,
        "stop_loss_rate_percent": sl_rate_val,
        "tp1_attainment_count": tp1_hits,
        "tp1_attainment_rate": tp1_rate,
        "tp2_attainment_count": tp2_hits,
        "tp2_attainment_rate": tp2_rate,
        "tp3_attainment_count": tp3_hits,
        "tp3_attainment_rate": tp3_rate,
        "sl_hit_count": sl_hits,
        "net_r_multiple": net_r,
        "gross_profit_r": gross_profit_r,
        "gross_loss_r": gross_loss_r,
        "profit_factor": profit_factor,
        "average_win_r": avg_win_r,
        "average_loss_r": avg_loss_r,
        "expectancy_r": expectancy_r,
        "max_drawdown_r": round(max_dd_r, 2),
        "average_risk_reward": avg_rr,
        "total_estimated_costs": 0.0,
        "average_spread_points": None,
        "execution_mode": execution_mode,
    }


def _compute_streaks(records: List[_NormalizedMetricRecord]) -> Tuple[str, int, int]:
    resolved = [r.outcome for r in records if r.outcome in {"WIN", "LOSS"}]
    if not resolved:
        return "None", 0, 0
    max_w = 0
    max_l = 0
    cur_w = 0
    cur_l = 0
    for outcome in resolved:
        if outcome == "WIN":
            cur_w += 1
            cur_l = 0
            max_w = max(max_w, cur_w)
        else:
            cur_l += 1
            cur_w = 0
            max_l = max(max_l, cur_l)
    cur_str = f"{cur_w}W" if cur_w > 0 else f"{cur_l}L"
    return cur_str, max_w, max_l


def compute_unified_performance_metrics(
    dataset: Optional[str] = "ALL",
    cached_prices: Optional[Dict[str, float]] = None,
    fetch_missing: bool = False,
) -> Dict[str, Any]:
    """
    Computes Section 7 real-time performance analytics across all persisted
    analysis/lifecycle signals, XAUUSD Telegram signals, or paper trades.
    """
    dataset_key = str(dataset or "ALL").strip().upper()
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    today_cambodia = get_cambodia_date_str(now_utc)

    # First grade any currently open/waiting signals against latest live prices
    grade_active_signals_realtime(cached_prices=cached_prices, fetch_missing=fetch_missing)

    methodology = {
        "formula": "Wins / (Wins + Losses) * 100%",
        "policy": "TP1_CONSERVATIVE_V1",
        "notes": "Unresolved active trades and expired setups without entry fill are excluded from win-rate denominator. Zero fabricated stats.",
    }

    if dataset_key in {"BROKER_LIVE", "BACKTEST"}:
        empty_subset = _compute_subset([], execution_mode=dataset_key)
        return {
            "total_signals": 0,
            "total_closed": 0,
            "total_active_signals": 0,
            "total_wins": 0,
            "total_losses": 0,
            "win_rate_percent": None,
            "win_rate_display": "N/A — no signals in this execution mode yet",
            "profit_factor": 0.0,
            "expectancy_r": 0.0,
            "max_drawdown_percent": 0.0,
            "tp1_hit_rate": None,
            "tp2_hit_rate": None,
            "tp3_hit_rate": None,
            "sl_hit_rate": None,
            "tp1_hits": 0,
            "tp2_hits": 0,
            "tp3_hits": 0,
            "sl_hits": 0,
            "avg_win_r": 0.0,
            "avg_loss_r": 0.0,
            "net_r": 0.0,
            "breakdown": [],
            "dataset": dataset_key,
            "note": f"No signals tracked under execution mode '{dataset_key}' yet.",
            "all_time": empty_subset,
            "today": empty_subset,
            "last_7_days": empty_subset,
            "last_30_days": empty_subset,
            "buy_signals": empty_subset,
            "sell_signals": empty_subset,
            "breakdown_by_strategy": {},
            "breakdown_by_execution_mode": {},
            "streaks": {"current_streak": "None", "max_win_streak": 0, "max_loss_streak": 0},
            "methodology": methodology,
            "calculation_timestamp_utc": now_utc.isoformat(),
            "cambodia_date": today_cambodia,
        }

    records: List[_NormalizedMetricRecord] = []
    db = SessionLocal()
    try:
        if dataset_key == "PAPER":
            paper_rows = db.query(PaperTrade).order_by(PaperTrade.created_at.asc()).all()
            records = [_normalize_paper_trade_row(t) for t in paper_rows]
            default_mode = "PAPER_TRADING"
        else:
            default_mode = "SHADOW_PAPER"
            lc_rows = db.query(SignalLifecycleModel).order_by(SignalLifecycleModel.created_at.asc()).all()
            xau_rows = db.query(XAUUSDTelegramSignalModel).filter(
                XAUUSDTelegramSignalModel.canonical_symbol == "XAUUSD",
                XAUUSDTelegramSignalModel.telegram_delivery_status == "SENT",
            ).order_by(XAUUSDTelegramSignalModel.created_at.asc()).all()

            lc_norm = [_normalize_lifecycle_row(m) for m in lc_rows]
            xau_norm = [_normalize_xauusd_row(s) for s in xau_rows]

            # Deduplicate XAUUSD signals already tracked via SignalLifecycleModel in the same 5-minute window
            records.extend(lc_norm)
            for xs in xau_norm:
                is_dup = False
                for lr in lc_norm:
                    if lr.symbol == "XAUUSD" and lr.direction == xs.direction and lr.created_at and xs.created_at:
                        if abs((lr.created_at - xs.created_at).total_seconds()) <= 300:
                            is_dup = True
                            break
                if not is_dup:
                    records.append(xs)
    finally:
        db.close()

    records.sort(key=lambda r: r.created_at or now_utc)

    d7_cutoff = now_utc - datetime.timedelta(days=7)
    d30_cutoff = now_utc - datetime.timedelta(days=30)

    today_recs = [r for r in records if r.created_at and get_cambodia_date_str(r.created_at) == today_cambodia]
    d7_recs = [r for r in records if r.created_at and r.created_at >= d7_cutoff]
    d30_recs = [r for r in records if r.created_at and r.created_at >= d30_cutoff]
    buy_recs = [r for r in records if r.direction == "BUY"]
    sell_recs = [r for r in records if r.direction == "SELL"]

    all_time = _compute_subset(records, execution_mode=default_mode)
    metrics_today = _compute_subset(today_recs, execution_mode=default_mode)
    metrics_7d = _compute_subset(d7_recs, execution_mode=default_mode)
    metrics_30d = _compute_subset(d30_recs, execution_mode=default_mode)
    metrics_buy = _compute_subset(buy_recs, execution_mode=default_mode)
    metrics_sell = _compute_subset(sell_recs, execution_mode=default_mode)
    current_streak, max_w_streak, max_l_streak = _compute_streaks(records)

    strategies_map: Dict[str, List[_NormalizedMetricRecord]] = {}
    modes_map: Dict[str, List[_NormalizedMetricRecord]] = {}
    breakdown_map: Dict[Tuple[str, str, str], List[_NormalizedMetricRecord]] = {}

    for rec in records:
        strategies_map.setdefault(rec.strategy_version, []).append(rec)
        modes_map.setdefault(rec.execution_mode, []).append(rec)
        breakdown_map.setdefault((rec.symbol, rec.timeframe, rec.strategy_version), []).append(rec)

    breakdown_by_strategy = {k: _compute_subset(v, execution_mode=default_mode) for k, v in strategies_map.items()}
    breakdown_by_execution_mode = {k: _compute_subset(v, execution_mode=k) for k, v in modes_map.items()}

    breakdown_rows = []
    for (sym, tf, ver), grp in breakdown_map.items():
        bm = _compute_subset(grp, execution_mode=default_mode)
        resolved_cnt = bm["resolved_sample_size"]
        active_cnt = bm["open_unresolved_count"]
        if resolved_cnt > 0:
            status_txt = f"{bm['wins_count']}W / {bm['losses_count']}L"
            if active_cnt > 0:
                status_txt += f" · {active_cnt} Active"
        elif active_cnt > 0:
            status_txt = f"ACTIVE ({active_cnt} Tracking)"
        else:
            status_txt = "UNRESOLVED"

        breakdown_rows.append({
            "symbol": sym,
            "tf": tf,
            "version": ver,
            "count": resolved_cnt if resolved_cnt > 0 else bm["total_sent_count"],
            "total_count": bm["total_sent_count"],
            "resolved_count": resolved_cnt,
            "active_count": active_cnt,
            "wins": bm["wins_count"],
            "losses": bm["losses_count"],
            "tp1_hits": bm["tp1_attainment_count"],
            "tp2_hits": bm["tp2_attainment_count"],
            "tp3_hits": bm["tp3_attainment_count"],
            "sl_hits": bm["sl_hit_count"],
            "winrate": bm["win_rate_percent"],
            "pf": bm["profit_factor"] if resolved_cnt > 0 else None,
            "r": bm["expectancy_r"] if resolved_cnt > 0 else None,
            "status": status_txt,
        })

    breakdown_rows.sort(key=lambda row: (row["resolved_count"], row["total_count"]), reverse=True)

    return {
        "total_signals": all_time["total_sent_count"],
        "total_closed": all_time["resolved_sample_size"],
        "total_active_signals": all_time["open_unresolved_count"],
        "total_wins": all_time["wins_count"],
        "total_losses": all_time["losses_count"],
        "win_rate_percent": all_time["win_rate_percent"],
        "win_rate_display": all_time["win_rate_display"],
        "profit_factor": all_time["profit_factor"],
        "expectancy_r": all_time["expectancy_r"],
        "max_drawdown_percent": all_time["max_drawdown_r"],
        "tp1_hit_rate": all_time["tp1_attainment_rate"],
        "tp2_hit_rate": all_time["tp2_attainment_rate"],
        "tp3_hit_rate": all_time["tp3_attainment_rate"],
        "sl_hit_rate": all_time["stop_loss_rate_percent"],
        "tp1_hits": all_time["tp1_attainment_count"],
        "tp2_hits": all_time["tp2_attainment_count"],
        "tp3_hits": all_time["tp3_attainment_count"],
        "sl_hits": all_time["sl_hit_count"],
        "avg_win_r": all_time["average_win_r"],
        "avg_loss_r": all_time["average_loss_r"],
        "net_r": all_time["net_r_multiple"],
        "breakdown": breakdown_rows,
        "dataset": dataset_key,
        "all_time": all_time,
        "today": metrics_today,
        "last_7_days": metrics_7d,
        "last_30_days": metrics_30d,
        "buy_signals": metrics_buy,
        "sell_signals": metrics_sell,
        "streaks": {
            "current_streak": current_streak,
            "max_win_streak": max_w_streak,
            "max_loss_streak": max_l_streak,
        },
        "methodology": methodology,
        "calculation_timestamp_utc": now_utc.isoformat(),
        "cambodia_date": today_cambodia,
        "breakdown_by_strategy": breakdown_by_strategy,
        "breakdown_by_execution_mode": breakdown_by_execution_mode,
    }
