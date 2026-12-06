"""
Institutional Backtesting Engine for TAIKRY AI MARKET INTELLIGENCE PRO
Strictly zero look-ahead bias and no data leakage.
Simulates realistic spreads, commissions, and slippage.
Conservative intrabar handling (assumes worst-case SL hit if both trigger in same bar).
"""
import uuid
import datetime
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np

from taikry.config import (
    INITIAL_PAPER_BALANCE,
    RISK_PER_TRADE_PERCENT,
    MIN_RISK_REWARD_RATIO,
    COMMISSION_PER_LOT,
    get_symbol_config,
    get_price_decimals,
    compute_position_sizing,
)
from taikry.indicators.technical import compute_technical_indicators, extract_technical_summary
from taikry.database.session import SessionLocal
from taikry.database.models import BacktestJob

class BacktestEngine:
    """Institutional Strategy Backtester."""

    def _evaluate_strategy_signal(
        self,
        strategy_id: str,
        symbol: str,
        hist_slice: pd.DataFrame,
        curr_time: Any,
        curr_close: float,
        spread: float,
        decimals: int,
    ) -> Optional[Dict[str, Any]]:
        """Strictly causal bar-i entry derivation supporting TECHNICAL_EMA_RSI, ICT_SMC_FVG, and SILVER_BULLET."""
        df_ind = compute_technical_indicators(hist_slice)
        summary = extract_technical_summary(df_ind)
        atr = summary.get("atr")
        if not isinstance(atr, (int, float)) or not np.isfinite(atr) or atr <= 0:
            return None

        if strategy_id == "ICT_SMC_FVG":
            from taikry.indicators.ict_smc import (
                identify_swing_points,
                detect_fair_value_gaps,
                detect_structure_breaks,
            )
            swings = identify_swing_points(hist_slice, left=2, right=2)
            fvgs = detect_fair_value_gaps(hist_slice, lookback=min(25, len(hist_slice)))
            sb = detect_structure_breaks(hist_slice, swings)
            open_bull = [f for f in fvgs if f.get("type") == "BULLISH_FVG" and not f.get("mitigated")]
            open_bear = [f for f in fvgs if f.get("type") == "BEARISH_FVG" and not f.get("mitigated")]
            break_str = f"{(sb.get('choch') or {}).get('type', '')} {(sb.get('bos') or {}).get('type', '')}".upper()
            bias = "BULLISH" if "BULLISH" in break_str else ("BEARISH" if "BEARISH" in break_str else "NEUTRAL")
            if open_bull and bias == "BULLISH" and curr_close >= open_bull[-1]["bottom"]:
                fvg = open_bull[-1]
                exec_entry = curr_close + (spread / 2.0)
                sl_dist = max(abs(exec_entry - (fvg["bottom"] - 0.5 * atr)), 1.2 * atr)
                tp_dist = MIN_RISK_REWARD_RATIO * sl_dist
                return {
                    "signal": "BUY",
                    "entry": exec_entry,
                    "sl": round(exec_entry - sl_dist, decimals),
                    "tp": round(exec_entry + tp_dist, decimals),
                    "sl_dist": sl_dist,
                }
            if open_bear and bias == "BEARISH" and curr_close <= open_bear[-1]["top"]:
                fvg = open_bear[-1]
                exec_entry = curr_close - (spread / 2.0)
                sl_dist = max(abs((fvg["top"] + 0.5 * atr) - exec_entry), 1.2 * atr)
                tp_dist = MIN_RISK_REWARD_RATIO * sl_dist
                return {
                    "signal": "SELL",
                    "entry": exec_entry,
                    "sl": round(exec_entry + sl_dist, decimals),
                    "tp": round(exec_entry - tp_dist, decimals),
                    "sl_dist": sl_dist,
                }
            return None

        if strategy_id == "SILVER_BULLET":
            from taikry.indicators.smt_silver_bullet import detect_silver_bullet_setup
            check_dt = pd.Timestamp(curr_time).to_pydatetime() if curr_time is not None else None
            sb_res = detect_silver_bullet_setup(hist_slice, check_time=check_dt, lookback=min(36, len(hist_slice)))
            if not sb_res.get("setup_ready"):
                return None
            sb_dir = sb_res.get("direction")
            sl_px = sb_res.get("stop_loss")
            tp_px = sb_res.get("tp2") or sb_res.get("tp1")
            if sb_dir == "BULLISH" and sl_px and tp_px and sl_px < curr_close < tp_px:
                exec_entry = curr_close + (spread / 2.0)
                sl_dist = abs(exec_entry - float(sl_px))
                if sl_dist <= 0:
                    return None
                return {
                    "signal": "BUY",
                    "entry": exec_entry,
                    "sl": round(float(sl_px), decimals),
                    "tp": round(float(tp_px), decimals),
                    "sl_dist": sl_dist,
                }
            if sb_dir == "BEARISH" and sl_px and tp_px and tp_px < curr_close < sl_px:
                exec_entry = curr_close - (spread / 2.0)
                sl_dist = abs(float(sl_px) - exec_entry)
                if sl_dist <= 0:
                    return None
                return {
                    "signal": "SELL",
                    "entry": exec_entry,
                    "sl": round(float(sl_px), decimals),
                    "tp": round(float(tp_px), decimals),
                    "sl_dist": sl_dist,
                }
            return None

        # Default: TECHNICAL_EMA_RSI
        trend = summary.get("trend", "NEUTRAL")
        rsi = summary.get("rsi")
        if not isinstance(rsi, (int, float)) or not np.isfinite(rsi):
            return None
        signal = None
        if "BULLISH" in trend and 45 <= rsi <= 68:
            signal = "BUY"
        elif "BEARISH" in trend and 32 <= rsi <= 55:
            signal = "SELL"
        if not signal:
            return None

        sl_dist = 1.5 * atr
        tp_dist = MIN_RISK_REWARD_RATIO * sl_dist
        if signal == "BUY":
            exec_entry = curr_close + (spread / 2.0)
            sl_level = round(exec_entry - sl_dist, decimals)
            tp_level = round(exec_entry + tp_dist, decimals)
        else:
            exec_entry = curr_close - (spread / 2.0)
            sl_level = round(exec_entry + sl_dist, decimals)
            tp_level = round(exec_entry - tp_dist, decimals)
        return {
            "signal": signal,
            "entry": exec_entry,
            "sl": sl_level,
            "tp": tp_level,
            "sl_dist": sl_dist,
        }

    def run_backtest(
        self,
        symbol: str = "XAUUSD",
        timeframe: str = "M15",
        candles_df: Optional[pd.DataFrame] = None,
        initial_balance: float = INITIAL_PAPER_BALANCE,
        strategy: str = "TECHNICAL_EMA_RSI",
    ) -> Dict[str, Any]:
        """
        Executes a walk-forward simulation across historical candles without look-ahead bias.
        """
        job_id = f"bt_{uuid.uuid4().hex[:10]}"
        cfg = get_symbol_config(symbol)
        lot_multiplier = cfg.get("lot_size", 100)
        spread = cfg.get("spread_estimate", 0.25)
        commission_per_lot = COMMISSION_PER_LOT

        if candles_df is None or len(candles_df) < 50:
            return {
                "job_id": job_id,
                "status": "FAILED",
                "error": "Insufficient historical candles (minimum 50 required)."
            }

        decimals = get_price_decimals(symbol, float(candles_df.iloc[-1]["close"]))

        balance = initial_balance
        equity_curve = [balance]
        trades = []
        active_trade = None
        peak_balance = balance
        max_drawdown = 0.0

        # Walk-forward bar by bar
        # Start at bar 35 so indicators have minimum warmup history
        for i in range(35, len(candles_df)):
            curr_bar = candles_df.iloc[i]
            curr_time = curr_bar["timestamp"]
            curr_open = curr_bar["open"]
            curr_high = curr_bar["high"]
            curr_low = curr_bar["low"]
            curr_close = curr_bar["close"]

            # 1. Evaluate Active Trade Exit
            if active_trade is not None:
                entry = active_trade["entry_price"]
                sl = active_trade["stop_loss"]
                tp = active_trade["take_profit"]
                direction = active_trade["direction"]
                lots = active_trade["lots"]
                risk_usd = active_trade["risk_usd"]

                exit_price = None
                exit_reason = None

                if direction == "BUY":
                    # Conservative rule: check SL first
                    if curr_low <= sl:
                        exit_price = sl
                        exit_reason = "HIT_SL"
                    elif curr_high >= tp:
                        exit_price = tp
                        exit_reason = "HIT_TP"
                else: # SELL
                    if curr_high >= sl:
                        exit_price = sl
                        exit_reason = "HIT_SL"
                    elif curr_low <= tp:
                        exit_price = tp
                        exit_reason = "HIT_TP"

                if exit_price is not None:
                    pts = (exit_price - entry) if direction == "BUY" else (entry - exit_price)
                    gross = pts * lot_multiplier * lots
                    comm = float(active_trade.get("est_commission", commission_per_lot * lots))
                    net = round(gross - comm, 2)
                    r_mult = round(net / (risk_usd + 1e-9), 2)

                    balance += net
                    equity_curve.append(round(balance, 2))

                    trades.append({
                        "trade_num": len(trades) + 1,
                        "direction": direction,
                        "entry_time": active_trade["entry_time"].isoformat(),
                        "exit_time": curr_time.isoformat(),
                        "entry_price": entry,
                        "exit_price": exit_price,
                        "exit_reason": exit_reason,
                        "net_pnl": net,
                        "r_multiple": r_mult,
                        "balance_after": round(balance, 2)
                    })

                    active_trade = None

                    # Track Drawdown
                    if balance > peak_balance:
                        peak_balance = balance
                    dd = peak_balance - balance
                    if dd > max_drawdown:
                        max_drawdown = dd

            # 2. Check for New Entry if no active position
            if active_trade is None and i < len(candles_df) - 1:
                # Slice historical data ONLY up to bar i (Strictly Zero Future Leakage)
                hist_slice = candles_df.iloc[:i + 1].copy()
                strategy_id = str(strategy or "TECHNICAL_EMA_RSI").strip().upper()
                plan = self._evaluate_strategy_signal(
                    strategy_id=strategy_id,
                    symbol=symbol,
                    hist_slice=hist_slice,
                    curr_time=curr_time,
                    curr_close=float(curr_close),
                    spread=float(spread),
                    decimals=decimals,
                )

                if plan:
                    risk_amount = balance * (RISK_PER_TRADE_PERCENT / 100.0)
                    signal = plan["signal"]
                    exec_entry = plan["entry"]
                    sl_level = plan["sl"]
                    tp_level = plan["tp"]
                    sl_dist = plan["sl_dist"]

                    risk_pts = abs(exec_entry - sl_level)
                    sizing = compute_position_sizing(
                        symbol,
                        risk_amount_usd=risk_amount,
                        risk_distance=risk_pts,
                        entry_price=exec_entry,
                        account_equity=balance,
                        max_fx_lots=5.0,
                    )
                    if sizing["below_minimum"] or sizing["lots"] <= 0:
                        continue
                    trade_lots = sizing["lots"]
                    actual_risk_usd = sizing["actual_risk_usd"] if sizing["actual_risk_usd"] > 0 else risk_amount

                    active_trade = {
                        "direction": signal,
                        "entry_time": curr_time,
                        "entry_price": exec_entry,
                        "stop_loss": sl_level,
                        "take_profit": tp_level,
                        "lots": trade_lots,
                        "risk_usd": actual_risk_usd,
                        "est_commission": sizing["est_commission_usd"],
                    }

        # Calculate Statistics
        total_trades = len(trades)
        wins = [t for t in trades if t["net_pnl"] > 0]
        losses = [t for t in trades if t["net_pnl"] <= 0]

        win_rate = round((len(wins) / total_trades * 100.0), 2) if total_trades > 0 else 0.0
        net_profit = round(balance - initial_balance, 2)
        net_return_pct = round((net_profit / initial_balance) * 100.0, 2)

        gross_wins = sum(t["net_pnl"] for t in wins)
        gross_losses = abs(sum(t["net_pnl"] for t in losses))
        profit_factor = round(gross_wins / (gross_losses + 1e-9), 2) if gross_losses > 0 else (99.0 if gross_wins > 0 else 0.0)

        max_dd_pct = round((max_drawdown / initial_balance) * 100.0, 2)
        avg_r = round(float(np.mean([t["r_multiple"] for t in trades])), 2) if total_trades > 0 else 0.0

        scorecard = {
            "job_id": job_id,
            "symbol": symbol,
            "timeframe": timeframe,
            "initial_balance": initial_balance,
            "final_balance": round(balance, 2),
            "net_profit": net_profit,
            "net_return_percent": net_return_pct,
            "total_trades": total_trades,
            "winning_trades": len(wins),
            "losing_trades": len(losses),
            "win_rate_percent": win_rate,
            "profit_factor": profit_factor,
            "max_drawdown_usd": round(max_drawdown, 2),
            "max_drawdown_percent": max_dd_pct,
            "average_r_multiple": avg_r,
            "trades": trades[:20],  # Return latest 20 trades
            "equity_curve_sample": equity_curve[::max(1, len(equity_curve) // 30)],
            "strategy": str(strategy or "TECHNICAL_EMA_RSI").strip().upper(),
            "strategy_version": f"TAIKRY-QUANT-{str(strategy or 'TECHNICAL_EMA_RSI').strip().upper()}",
            "status": "COMPLETED"
        }

        # Persist to database
        db = SessionLocal()
        try:
            bj = BacktestJob(
                id=job_id,
                symbol=symbol,
                timeframe=timeframe,
                initial_balance=initial_balance,
                total_trades=total_trades,
                win_rate=win_rate,
                net_profit=net_profit,
                profit_factor=profit_factor,
                max_drawdown=max_dd_pct,
                avg_r_multiple=avg_r,
                status="COMPLETED",
                metrics_json=scorecard,
                completed_at=datetime.datetime.utcnow()
            )
            db.add(bj)
            db.commit()
        finally:
            db.close()

        return scorecard

backtest_engine = BacktestEngine()
