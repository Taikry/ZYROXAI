"""
Institutional Paper Trading Engine for TAIKRY AI MARKET INTELLIGENCE PRO
Simulates paper-only trade records with:
- Position sizing based on configured equity risk
- Spread, commission, and slippage simulation
- Stop-Loss and Take-Profit tracking
- Daily drawdown circuit breaker (2.5% max daily loss)
- Full SQLite/PostgreSQL persistence and audit logging
"""
import datetime
import math
from typing import Dict, Any, List, Optional
from taikry.config import (
    INITIAL_PAPER_BALANCE,
    RISK_PER_TRADE_PERCENT,
    MAX_RISK_PER_TRADE_PERCENT,
    MAX_DAILY_LOSS_PERCENT,
    MAX_SIMULTANEOUS_POSITIONS,
    MIN_RISK_REWARD_RATIO,
    TP1_RISK_REWARD_RATIO,
    SLIPPAGE_PIPS,
    COMMISSION_PER_LOT,
    CRYPTO_ROUNDTRIP_FEE_RATE,
    get_symbol_config,
    is_crypto_symbol,
    get_price_decimals,
    compute_position_sizing,
)
from taikry.database.session import SessionLocal
from taikry.database.models import PaperTrade

class PaperTradingEngine:
    """Simulated execution and position manager."""

    def __init__(self):
        self.initial_balance = INITIAL_PAPER_BALANCE

    def get_account_summary(
        self,
        user_id: Optional[int] = None,
        include_all: bool = False
    ) -> Dict[str, Any]:
        """Calculates current paper balance, equity, and realized PnL."""
        db = SessionLocal()
        try:
            query = db.query(PaperTrade)
            if user_id is not None:
                query = query.filter(PaperTrade.user_id == user_id)
            elif not include_all:
                query = query.filter(PaperTrade.user_id.is_(None))
            trades = query.all()
            realized_pnl = sum(t.pnl for t in trades if t.status == "CLOSED")
            open_trades = [t for t in trades if t.status == "OPEN"]
            pending_orders = [t for t in trades if t.status == "PENDING_LIMIT"]

            balance = round(self.initial_balance + realized_pnl, 2)
            # Floating PnL will be added when market prices are checked
            equity = balance

            return {
                "initial_balance": self.initial_balance,
                "current_balance": balance,
                "current_equity": equity,
                "total_trades": len(trades),
                "open_trades_count": len(open_trades),
                "pending_orders_count": len(pending_orders),
                "closed_trades_count": len([t for t in trades if t.status == "CLOSED"]),
                "realized_pnl": round(realized_pnl, 2),
                "currency": "USD"
            }
        finally:
            db.close()

    def check_daily_loss_limit(self, user_id: Optional[int] = None) -> bool:
        """
        Circuit breaker: Checks if today's closed losses exceed MAX_DAILY_LOSS_PERCENT (2.5%).
        """
        db = SessionLocal()
        try:
            today_start = datetime.datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            query = db.query(PaperTrade).filter(
                PaperTrade.status == "CLOSED",
                PaperTrade.exit_time >= today_start
            )
            if user_id is not None:
                query = query.filter(PaperTrade.user_id == user_id)
            else:
                query = query.filter(PaperTrade.user_id.is_(None))
            today_trades = query.all()

            today_loss = sum(t.pnl for t in today_trades if t.pnl < 0)
            max_allowed_loss = -(self.initial_balance * (MAX_DAILY_LOSS_PERCENT / 100.0))

            if today_loss <= max_allowed_loss:
                return False  # Limit breached
            return True
        finally:
            db.close()

    def open_trade(
        self,
        symbol: str,
        direction: str,
        entry_price: float,
        stop_loss: float,
        take_profit_1: float,
        take_profit_2: Optional[float] = None,
        risk_percentage: Optional[float] = None,
        user_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Opens a simulated paper trade with configured risk and modeled friction.
        """
        direction = direction.upper()
        if direction not in ("BUY", "SELL"):
            return {"success": False, "reason": "Direction must be BUY or SELL."}
        try:
            entry_price = float(entry_price)
            stop_loss = float(stop_loss)
            take_profit_1 = float(take_profit_1)
            take_profit_2 = float(take_profit_2) if take_profit_2 is not None else None
            effective_risk_pct = RISK_PER_TRADE_PERCENT if risk_percentage is None else float(risk_percentage)
        except (TypeError, ValueError):
            return {"success": False, "reason": "Prices and risk percentage must be valid numbers."}
        numeric_levels = [entry_price, stop_loss, take_profit_1] + ([take_profit_2] if take_profit_2 is not None else [])
        if not all(math.isfinite(level) and level > 0 for level in numeric_levels):
            return {"success": False, "reason": "All supplied price levels must be finite positive values."}
        if not 0 < effective_risk_pct <= MAX_RISK_PER_TRADE_PERCENT:
            return {"success": False, "reason": f"Risk percentage must be above 0 and at most {MAX_RISK_PER_TRADE_PERCENT:g}%."}
        if (direction == "BUY" and not stop_loss < entry_price < take_profit_1) or (direction == "SELL" and not stop_loss > entry_price > take_profit_1):
            return {"success": False, "reason": "Entry, stop-loss, and take-profit levels do not match the trade direction."}
        if take_profit_2 is not None and (
            (direction == "BUY" and take_profit_2 <= take_profit_1)
            or (direction == "SELL" and take_profit_2 >= take_profit_1)
        ):
            return {"success": False, "reason": "Take-profit 2 must be beyond take-profit 1 in the trade direction."}
        configured_rr = abs(take_profit_1 - entry_price) / abs(entry_price - stop_loss)
        paper_min_rr = min(float(MIN_RISK_REWARD_RATIO), float(TP1_RISK_REWARD_RATIO))
        if configured_rr < paper_min_rr:
            return {
                "success": False,
                "reason": f"Take-profit 1 offers R:R 1:{configured_rr:.2f}, below the configured 1:{paper_min_rr:g} minimum.",
            }

        cfg = get_symbol_config(symbol)
        decimals = get_price_decimals(symbol, entry_price)
        lot_size_multiplier = cfg.get("lot_size", 100)
        pip_val = cfg.get("pip_value", 0.1)

        # 1. Circuit breaker checks
        if not self.check_daily_loss_limit(user_id=user_id):
            return {
                "success": False,
                "reason": f"Daily loss limit ({MAX_DAILY_LOSS_PERCENT}%) breached. Trading paused for today."
            }

        db = SessionLocal()
        try:
            open_query = db.query(PaperTrade).filter(PaperTrade.status == "OPEN")
            if user_id is not None:
                open_query = open_query.filter(PaperTrade.user_id == user_id)
            else:
                open_query = open_query.filter(PaperTrade.user_id.is_(None))
            open_count = open_query.count()
            if open_count >= MAX_SIMULTANEOUS_POSITIONS:
                return {
                    "success": False,
                    "reason": f"Maximum open position limit ({MAX_SIMULTANEOUS_POSITIONS}) reached."
                }

            # 2. Apply simulated slippage
            if is_crypto_symbol(symbol) and entry_price > 0:
                slippage_amount = min(SLIPPAGE_PIPS * pip_val, entry_price * 0.0002)
            else:
                slippage_amount = SLIPPAGE_PIPS * pip_val
            actual_entry = entry_price + slippage_amount if direction == "BUY" else entry_price - slippage_amount
            actual_entry = round(actual_entry, decimals)
            if (direction == "BUY" and not stop_loss < actual_entry < take_profit_1) or (direction == "SELL" and not stop_loss > actual_entry > take_profit_1):
                return {"success": False, "reason": "Modeled slippage moves entry outside the approved price range."}
            actual_rr = abs(take_profit_1 - actual_entry) / abs(actual_entry - stop_loss)
            if actual_rr < (paper_min_rr * 0.90):
                return {
                    "success": False,
                    "reason": f"Modeled slippage reduces R:R to 1:{actual_rr:.2f}, below the configured minimum 1:{paper_min_rr:g}.",
                }

            # 3. Position Sizing
            risk_pts = abs(actual_entry - stop_loss)
            if risk_pts <= 0:
                return {"success": False, "reason": "Invalid Stop Loss equal to Entry price."}

            account = self.get_account_summary(user_id=user_id)
            current_balance = account["current_balance"]
            max_risk_dollars = current_balance * (effective_risk_pct / 100.0)

            # 3. Position Sizing & Commission
            sizing = compute_position_sizing(
                symbol,
                risk_amount_usd=max_risk_dollars,
                risk_distance=risk_pts,
                entry_price=actual_entry,
                account_equity=current_balance,
                max_fx_lots=10.0,
            )
            if sizing["below_minimum"]:
                return {
                    "success": False,
                    "reason": "Minimum supported position size would exceed the configured risk limit."
                }
            calculated_lots = sizing["lots"]
            actual_risk_dollars = sizing["actual_risk_usd"]
            est_commission = sizing["est_commission_usd"]

            trade = PaperTrade(
                user_id=user_id,
                symbol=symbol,
                direction=direction,
                entry_price=actual_entry,
                stop_loss=round(stop_loss, decimals),
                take_profit_1=round(take_profit_1, decimals),
                take_profit_2=round(take_profit_2, decimals) if take_profit_2 else None,
                lot_size=calculated_lots,
                risk_amount=round(actual_risk_dollars, 2),
                balance_before=current_balance,
                status="OPEN",
                trade_log={
                    "slippage_applied_pips": SLIPPAGE_PIPS,
                    "commission_usd": est_commission,
                    "opened_at": datetime.datetime.utcnow().isoformat()
                }
            )
            db.add(trade)
            db.commit()
            db.refresh(trade)

            return {
                "success": True,
                "trade_id": trade.id,
                "symbol": symbol,
                "direction": direction,
                "entry_price": actual_entry,
                "stop_loss": stop_loss,
                "take_profit_1": take_profit_1,
                "lot_size": calculated_lots,
                "risk_amount": round(actual_risk_dollars, 2),
                "risk_percentage": round((actual_risk_dollars / current_balance) * 100.0, 4) if current_balance > 0 else 0.0,
                "balance_before": current_balance,
                "commission": est_commission,
                "status": "OPEN"
            }
        finally:
            db.close()

    def update_open_trades(
        self,
        current_prices: Dict[str, float],
        user_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Evaluates active trades against current prices to trigger TP/SL hits.
        """
        closed_events = []
        db = SessionLocal()
        try:
            open_query = db.query(PaperTrade).filter(PaperTrade.status == "OPEN")
            if user_id is not None:
                open_query = open_query.filter(PaperTrade.user_id == user_id)
            open_trades = open_query.all()
            for t in open_trades:
                price = current_prices.get(t.symbol)
                if not price or price <= 0:
                    continue

                cfg = get_symbol_config(t.symbol)
                lot_mult = cfg.get("lot_size", 100)

                hit_sl = False
                hit_tp1 = False
                hit_tp2 = False
                exit_price = price
                exit_reason = None

                if t.direction == "BUY":
                    if price <= t.stop_loss:
                        hit_sl = True
                        exit_price = t.stop_loss
                        exit_reason = "HIT_SL"
                    elif t.take_profit_2 and price >= t.take_profit_2:
                        hit_tp2 = True
                        exit_price = t.take_profit_2
                        exit_reason = "HIT_TP2"
                    elif price >= t.take_profit_1:
                        hit_tp1 = True
                        exit_price = t.take_profit_1
                        exit_reason = "HIT_TP1"

                    pts = exit_price - t.entry_price
                else: # SELL
                    if price >= t.stop_loss:
                        hit_sl = True
                        exit_price = t.stop_loss
                        exit_reason = "HIT_SL"
                    elif t.take_profit_2 and price <= t.take_profit_2:
                        hit_tp2 = True
                        exit_price = t.take_profit_2
                        exit_reason = "HIT_TP2"
                    elif price <= t.take_profit_1:
                        hit_tp1 = True
                        exit_price = t.take_profit_1
                        exit_reason = "HIT_TP1"

                    pts = t.entry_price - exit_price

                if hit_sl or hit_tp1 or hit_tp2:
                    gross_pnl = pts * lot_mult * t.lot_size
                    if t.trade_log and t.trade_log.get("commission_usd") is not None:
                        commission = float(t.trade_log.get("commission_usd") or 0.0)
                    elif is_crypto_symbol(t.symbol):
                        commission = round(float(t.lot_size or 0) * lot_mult * float(t.entry_price or 0) * CRYPTO_ROUNDTRIP_FEE_RATE, 2)
                    else:
                        commission = 7.0
                    net_pnl = round(gross_pnl - commission, 2)
                    risk_dollars = t.risk_amount if t.risk_amount > 0 else 500.0
                    r_mult = round(net_pnl / risk_dollars, 2)

                    t.status = "CLOSED"
                    t.exit_price = exit_price
                    t.exit_time = datetime.datetime.utcnow()
                    t.pnl = net_pnl
                    t.r_multiple = r_mult
                    t.exit_reason = exit_reason

                    closed_events.append({
                        "trade_id": t.id,
                        "user_id": t.user_id,
                        "symbol": t.symbol,
                        "direction": t.direction,
                        "exit_price": exit_price,
                        "exit_reason": exit_reason,
                        "net_pnl": net_pnl,
                        "r_multiple": r_mult
                    })

            if closed_events:
                db.commit()

            return closed_events
        finally:
            db.close()

    def place_limit_order(
        self,
        symbol: str,
        order_type: str,
        limit_price: float,
        stop_loss: float,
        take_profit_1: float,
        take_profit_2: Optional[float] = None,
        risk_percentage: Optional[float] = None,
        expiry_hours: int = 24,
        ai_rationale: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Creates a pending simulated BUY_LIMIT or SELL_LIMIT order guarded by institutional risk limits."""
        otype = str(order_type or "").upper().strip()
        if otype not in ("BUY_LIMIT", "SELL_LIMIT"):
            return {"success": False, "reason": "order_type must be BUY_LIMIT or SELL_LIMIT."}
        direction = "BUY" if otype == "BUY_LIMIT" else "SELL"

        try:
            limit_price = float(limit_price)
            stop_loss = float(stop_loss)
            take_profit_1 = float(take_profit_1)
            take_profit_2 = float(take_profit_2) if take_profit_2 is not None else None
            effective_risk_pct = RISK_PER_TRADE_PERCENT if risk_percentage is None else float(risk_percentage)
        except (TypeError, ValueError):
            return {"success": False, "reason": "Limit price, stop-loss, take-profit, and risk must be valid numbers."}

        numeric_levels = [limit_price, stop_loss, take_profit_1] + ([take_profit_2] if take_profit_2 is not None else [])
        if not all(math.isfinite(level) and level > 0 for level in numeric_levels):
            return {"success": False, "reason": "All supplied limit order price levels must be finite positive numbers."}
        if not 0 < effective_risk_pct <= MAX_RISK_PER_TRADE_PERCENT:
            return {"success": False, "reason": f"Risk percentage must be above 0 and at most {MAX_RISK_PER_TRADE_PERCENT:g}%."}
        if (direction == "BUY" and not stop_loss < limit_price < take_profit_1) or (
            direction == "SELL" and not stop_loss > limit_price > take_profit_1
        ):
            return {"success": False, "reason": f"Stop-loss, limit price, and take-profit levels do not match {otype}."}
        configured_rr = abs(take_profit_1 - limit_price) / abs(limit_price - stop_loss)
        limit_min_rr = min(float(MIN_RISK_REWARD_RATIO), float(TP1_RISK_REWARD_RATIO))
        if configured_rr < limit_min_rr:
            return {
                "success": False,
                "reason": f"Limit order R:R is 1:{configured_rr:.2f}, below minimum 1:{limit_min_rr:g}.",
            }
        if not self.check_daily_loss_limit(user_id=user_id):
            return {"success": False, "reason": f"Daily loss limit ({MAX_DAILY_LOSS_PERCENT}%) breached."}

        cfg = get_symbol_config(symbol)
        decimals = get_price_decimals(symbol, limit_price)
        lot_size_multiplier = cfg.get("lot_size", 100)

        db = SessionLocal()
        try:
            active_q = db.query(PaperTrade).filter(PaperTrade.status.in_(["OPEN", "PENDING_LIMIT"]))
            if user_id is not None:
                active_q = active_q.filter(PaperTrade.user_id == user_id)
            else:
                active_q = active_q.filter(PaperTrade.user_id.is_(None))
            if active_q.count() >= MAX_SIMULTANEOUS_POSITIONS:
                return {
                    "success": False,
                    "reason": f"Maximum combined open/pending position limit ({MAX_SIMULTANEOUS_POSITIONS}) reached.",
                }

            account = self.get_account_summary(user_id=user_id)
            current_balance = account["current_balance"]
            risk_pts = abs(limit_price - stop_loss)
            max_risk_dollars = current_balance * (effective_risk_pct / 100.0)
            sizing = compute_position_sizing(
                symbol,
                risk_amount_usd=max_risk_dollars,
                risk_distance=risk_pts,
                entry_price=limit_price,
                account_equity=current_balance,
                max_fx_lots=10.0,
            )
            if sizing["below_minimum"]:
                return {"success": False, "reason": "Minimum supported position size would exceed risk cap."}
            calculated_lots = sizing["lots"]
            actual_risk_dollars = sizing["actual_risk_usd"]
            est_commission = sizing["est_commission_usd"]

            now_utc = datetime.datetime.utcnow()
            expires_at = now_utc + datetime.timedelta(hours=max(1, min(168, int(expiry_hours or 24))))

            trade = PaperTrade(
                user_id=user_id,
                symbol=symbol.strip().upper(),
                direction=direction,
                order_type=otype,
                limit_price=round(limit_price, decimals),
                entry_price=round(limit_price, decimals),
                stop_loss=round(stop_loss, decimals),
                take_profit_1=round(take_profit_1, decimals),
                take_profit_2=round(take_profit_2, decimals) if take_profit_2 else None,
                lot_size=calculated_lots,
                risk_amount=round(actual_risk_dollars, 2),
                balance_before=current_balance,
                status="PENDING_LIMIT",
                expires_at=expires_at,
                ai_rationale=ai_rationale,
                trade_log={
                    "order_type": otype,
                    "limit_price": round(limit_price, decimals),
                    "commission_usd": est_commission,
                    "placed_at": now_utc.isoformat(),
                    "expiry_hours": int(expiry_hours or 24),
                },
            )
            db.add(trade)
            db.commit()
            db.refresh(trade)
            return {
                "success": True,
                "trade_id": trade.id,
                "symbol": trade.symbol,
                "direction": trade.direction,
                "order_type": trade.order_type,
                "limit_price": trade.limit_price,
                "stop_loss": trade.stop_loss,
                "take_profit_1": trade.take_profit_1,
                "take_profit_2": trade.take_profit_2,
                "lot_size": trade.lot_size,
                "risk_amount": trade.risk_amount,
                "rr_ratio": round(configured_rr, 2),
                "expires_at": trade.expires_at.isoformat() if trade.expires_at else None,
                "ai_rationale": trade.ai_rationale,
                "status": "PENDING_LIMIT",
            }
        finally:
            db.close()

    def cancel_pending_order(self, trade_id: int, user_id: Optional[int] = None) -> Dict[str, Any]:
        """Cancels an unfilled PENDING_LIMIT order cleanly."""
        db = SessionLocal()
        try:
            q = db.query(PaperTrade).filter(PaperTrade.id == int(trade_id))
            if user_id is not None:
                q = q.filter(PaperTrade.user_id == user_id)
            trade = q.first()
            if not trade:
                return {"success": False, "reason": "Pending limit order not found."}
            if trade.status != "PENDING_LIMIT":
                return {"success": False, "reason": f"Order #{trade_id} is already {trade.status}."}
            trade.status = "CANCELLED"
            trade.exit_reason = "USER_CANCELLED"
            trade.exit_time = datetime.datetime.utcnow()
            db.commit()
            return {"success": True, "trade_id": trade.id, "status": "CANCELLED"}
        finally:
            db.close()

    def evaluate_pending_orders(
        self,
        current_prices: Dict[str, float],
        user_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Checks PENDING_LIMIT orders against fresh prices for fills and expirations."""
        events: List[Dict[str, Any]] = []
        now_utc = datetime.datetime.utcnow()
        db = SessionLocal()
        try:
            q = db.query(PaperTrade).filter(PaperTrade.status == "PENDING_LIMIT")
            if user_id is not None:
                q = q.filter(PaperTrade.user_id == user_id)
            pending = q.all()
            dirty = False
            for t in pending:
                if t.expires_at and t.expires_at <= now_utc:
                    t.status = "EXPIRED"
                    t.exit_reason = "LIMIT_EXPIRED"
                    t.exit_time = now_utc
                    dirty = True
                    events.append({"trade_id": t.id, "symbol": t.symbol, "event": "EXPIRED"})
                    continue

                price = current_prices.get(t.symbol)
                limit_px = t.limit_price or t.entry_price
                if not price or price <= 0 or not limit_px or limit_px <= 0:
                    continue

                otype = str(getattr(t, "order_type", None) or ("BUY_LIMIT" if t.direction == "BUY" else "SELL_LIMIT")).upper()
                should_fill = (otype == "BUY_LIMIT" and price <= limit_px) or (otype == "SELL_LIMIT" and price >= limit_px)
                if should_fill:
                    decimals = get_price_decimals(t.symbol, limit_px)
                    t.status = "OPEN"
                    t.entry_price = round(float(limit_px), decimals)
                    t.filled_at = now_utc
                    dirty = True
                    events.append({
                        "trade_id": t.id,
                        "symbol": t.symbol,
                        "direction": t.direction,
                        "order_type": otype,
                        "fill_price": t.entry_price,
                        "event": "FILLED",
                    })
            if dirty:
                db.commit()
            return events
        finally:
            db.close()

    # -------------------------------------------------------------------------
    # SHADOW MODE STRICT SAFETY ENFORCEMENT
    # -------------------------------------------------------------------------

    @property
    def is_shadow_mode(self) -> bool:
        """Returns True: Engine runs in strictly non-executable shadow simulation mode."""
        return True

    @property
    def can_place_live_orders(self) -> bool:
        """Strict safety invariant: Shadow mode is prohibited from live order execution."""
        return False

    def place_live_broker_order(self, *args, **kwargs):
        """Security guard: raises PermissionError to enforce Shadow Mode separation."""
        raise PermissionError(
            "SECURITY VETO: Shadow mode has zero permission to place live broker orders. "
            "Real order routing must run through a separate explicitly authorized execution service."
        )


paper_trading_engine = PaperTradingEngine()

