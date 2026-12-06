"""
ZYROX AI V6 — Modules 8, 9, 10: Trade Levels Engine
===================================================
Calculates:
- Precise Entry: MARKET, LIMIT, or ENTRY_ZONE with technical triggers
- Smart Invalidation Stop Loss: Rooted strictly in structural invalidation + ATR buffer
- Multi-Target Take Profits (TP1, TP2, TP3) with individual R-multiples and structural justifications

Rules:
- Never fabricates prices or levels.
- Never moves SL artificially to inflate R:R.
- Applies symbol-specific tick precision and spread allowances.
"""
from __future__ import annotations

import math
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pandas as pd

from taikry.v6.models import TradePlanLevels, ConceptDetectionResult, V6MarketRegime
from taikry.config import (
    get_symbol_config,
    get_price_decimals,
    TP1_RISK_REWARD_RATIO,
    TP2_RISK_REWARD_RATIO,
    TP3_RISK_REWARD_RATIO,
)


class TradeLevelsEngine:
    """Calculates technically justified entry, invalidation SL, and multi-target TPs."""

    def calculate_levels(
        self,
        symbol: str,
        direction: str,  # "BUY", "SELL", "WAIT", "NO_TRADE"
        strategy_id: str,
        regime: V6MarketRegime,
        df: pd.DataFrame,
        concepts: List[ConceptDetectionResult],
        current_spread: Optional[float] = None,
        candidate_bias: Optional[str] = None
    ) -> TradePlanLevels:
        """
        Derives complete institutional execution levels.
        """
        cfg = get_symbol_config(symbol)
        curr_p = float(df["close"].iloc[-1]) if (df is not None and len(df) > 0) else None
        digits = get_price_decimals(symbol, curr_p)
        point = float(cfg.get("pip_value", cfg.get("point", 10 ** (-digits))))

        effective_dir = direction
        if effective_dir not in ("BUY", "SELL"):
            if candidate_bias in ("BUY", "SELL"):
                effective_dir = candidate_bias
            else:
                return TradePlanLevels(
                    direction=direction,
                    entry_type="MARKET",
                    invalidation_reason="Market conditions not qualified for active trade plan execution."
                )

        if df is None or len(df) < 10:
            return TradePlanLevels(
                direction=direction,
                entry_type="MARKET",
                invalidation_reason="Market data depth insufficient for level calculation."
            )

        highs = df["high"].astype(float).values
        lows = df["low"].astype(float).values

        # ATR buffer for invalidation stop cushion
        tr_list = [
            max(highs[i] - lows[i], abs(highs[i] - df["close"].iloc[i - 1]), abs(lows[i] - df["close"].iloc[i - 1]))
            for i in range(1, len(df))
        ]
        atr_14 = float(pd.Series(tr_list[-14:]).mean()) if len(tr_list) >= 14 else 1.0 * point
        buffer = max(atr_14 * 0.4, 2 * point)
        spread_allowance = (current_spread or (2.0 * point)) if current_spread else (2.0 * point)

        # Extract concept key levels
        swing_high = None
        swing_low = None
        fvg_top = None
        fvg_bot = None
        ob_high = None
        ob_low = None

        for c in concepts:
            if c.concept_id == "struct_swings":
                swing_high = c.levels.get("swing_high")
                swing_low = c.levels.get("swing_low")
            elif "fvg" in c.concept_id:
                fvg_top = c.levels.get("top")
                fvg_bot = c.levels.get("bottom")
            elif "order_block" in c.concept_id:
                ob_high = c.levels.get("high")
                ob_low = c.levels.get("low")

        # Fallbacks for swing highs/lows
        if swing_high is None:
            swing_high = float(np.max(highs[-20:]))
        if swing_low is None:
            swing_low = float(np.min(lows[-20:]))

        # 1. Entry Type & Entry Price Determination
        if strategy_id in ("TREND_PULLBACK", "CHOCH_REVERSAL", "SMT_SILVER_BULLET") and (fvg_top or ob_high):
            # Limit entry inside pullback zone (Silver Bullet targets exact 50% Consequent Encroachment)
            entry_type = "LIMIT"
            use_ce = strategy_id == "SMT_SILVER_BULLET" and fvg_top and fvg_bot
            if effective_dir == "BUY":
                raw_entry = ((fvg_top + fvg_bot) / 2.0) if use_ce else (fvg_top if fvg_top else ob_high)
                entry_price = round(raw_entry, digits)
                entry_zone_low = round(fvg_bot if fvg_bot else ob_low, digits)
                entry_zone_high = round(fvg_top if use_ce else entry_price, digits)
                entry_trigger = (
                    "Silver Bullet LIMIT order at 50% FVG Consequent Encroachment (C.E.)."
                    if use_ce
                    else "Wait for limit fill inside institutional demand / FVG zone."
                )
            else:
                raw_entry = ((fvg_top + fvg_bot) / 2.0) if use_ce else (fvg_bot if fvg_bot else ob_low)
                entry_price = round(raw_entry, digits)
                entry_zone_low = round(fvg_bot if use_ce else entry_price, digits)
                entry_zone_high = round(fvg_top if fvg_top else ob_high, digits)
                entry_trigger = (
                    "Silver Bullet LIMIT order at 50% FVG Consequent Encroachment (C.E.)."
                    if use_ce
                    else "Wait for limit fill inside institutional supply / FVG zone."
                )
        elif strategy_id in ("BREAKOUT_CONFIRMATION", "LIQUIDITY_SWEEP_REVERSAL"):
            entry_type = "MARKET"
            entry_price = round(curr_p, digits)
            entry_zone_low = round(curr_p - (buffer * 0.5), digits)
            entry_zone_high = round(curr_p + (buffer * 0.5), digits)
            entry_trigger = "Market entry on confirmed candle close."
        else:
            entry_type = "MARKET"
            entry_price = round(curr_p, digits)
            entry_zone_low = round(curr_p - (buffer * 0.5), digits)
            entry_zone_high = round(curr_p + (buffer * 0.5), digits)
            entry_trigger = f"Entry validated by {strategy_id} confirmation."

        # 2. Smart Invalidation Stop Loss
        if effective_dir == "BUY":
            # Structure invalidation: Below swing low or below OB/FVG bottom
            base_sl = min(swing_low, ob_low if ob_low else swing_low, fvg_bot if fvg_bot else swing_low)
            stop_loss = round(base_sl - buffer - spread_allowance, digits)
            if stop_loss >= entry_price:
                stop_loss = round(entry_price - (1.5 * atr_14), digits)
            stop_dist = round(entry_price - stop_loss, digits)
            invalidation_reason = f"Structural invalidation below swing trough ({base_sl:.{digits}f}) with ATR buffer ({buffer:.{digits}f})."
        else:
            # Structure invalidation: Above swing high or above OB/FVG top
            base_sl = max(swing_high, ob_high if ob_high else swing_high, fvg_top if fvg_top else swing_high)
            stop_loss = round(base_sl + buffer + spread_allowance, digits)
            if stop_loss <= entry_price:
                stop_loss = round(entry_price + (1.5 * atr_14), digits)
            stop_dist = round(stop_loss - entry_price, digits)
            invalidation_reason = f"Structural invalidation above swing peak ({base_sl:.{digits}f}) with ATR buffer ({buffer:.{digits}f})."

        if stop_dist <= 0:
            stop_dist = round(1.0 * atr_14, digits)
            stop_loss = round(entry_price - stop_dist if effective_dir == "BUY" else entry_price + stop_dist, digits)

        # 3. Multi-Target Take Profits (TP1, TP2, TP3) — strict monotonic ladder
        r1_floor = max(1.0, float(TP1_RISK_REWARD_RATIO))
        r2_floor = max(r1_floor + 0.5, float(TP2_RISK_REWARD_RATIO))
        r3_floor = max(r2_floor + 0.75, float(TP3_RISK_REWARD_RATIO))

        if effective_dir == "BUY":
            tp1_min = entry_price + (stop_dist * r1_floor)
            tp1_cap = entry_price + (stop_dist * (r2_floor - 0.25))
            tp1_raw = max(tp1_min, min(swing_high, tp1_cap)) if swing_high > tp1_min else tp1_min
            tp1 = round(tp1_raw, digits)
            if tp1 <= entry_price:
                tp1 = round(tp1_min, digits)
            tp1_r = round((tp1 - entry_price) / stop_dist, 2)
            tp1_reason = f"TP1 target ({tp1_r:.2f}R) anchored near internal liquidity ({swing_high:.{digits}f})."

            tp2 = round(max(tp1 + (stop_dist * 0.5), entry_price + (stop_dist * r2_floor)), digits)
            tp2_r = round((tp2 - entry_price) / stop_dist, 2)
            tp2_reason = f"Major structural continuation target ({tp2_r:.2f}R)."

            tp3 = round(max(tp2 + (stop_dist * 0.75), entry_price + (stop_dist * r3_floor), swing_high if swing_high > tp2 else 0.0), digits)
            tp3_r = round((tp3 - entry_price) / stop_dist, 2)
            tp3_reason = f"Extended structural runner target ({tp3_r:.2f}R)."
        else:
            tp1_min = entry_price - (stop_dist * r1_floor)
            tp1_cap = entry_price - (stop_dist * (r2_floor - 0.25))
            tp1_raw = min(tp1_min, max(swing_low, tp1_cap)) if swing_low < tp1_min else tp1_min
            tp1 = round(tp1_raw, digits)
            if tp1 >= entry_price:
                tp1 = round(tp1_min, digits)
            tp1_r = round((entry_price - tp1) / stop_dist, 2)
            tp1_reason = f"TP1 target ({tp1_r:.2f}R) anchored near internal liquidity ({swing_low:.{digits}f})."

            tp2 = round(min(tp1 - (stop_dist * 0.5), entry_price - (stop_dist * r2_floor)), digits)
            tp2_r = round((entry_price - tp2) / stop_dist, 2)
            tp2_reason = f"Major structural continuation target ({tp2_r:.2f}R)."

            tp3 = round(min(tp2 - (stop_dist * 0.75), entry_price - (stop_dist * r3_floor), swing_low if swing_low < tp2 else entry_price), digits)
            tp3_r = round((entry_price - tp3) / stop_dist, 2)
            tp3_reason = f"Extended structural runner target ({tp3_r:.2f}R)."

        rr_str = f"1:{tp1_r:.2f}"

        return TradePlanLevels(
            direction=direction,
            entry_type=entry_type,
            entry_price=entry_price,
            entry_zone_low=entry_zone_low,
            entry_zone_high=entry_zone_high,
            entry_trigger=entry_trigger,
            stop_loss=stop_loss,
            stop_distance=stop_dist,
            invalidation_reason=invalidation_reason,
            tp1=tp1,
            tp1_reason=tp1_reason,
            tp1_r=tp1_r,
            tp2=tp2,
            tp2_reason=tp2_reason,
            tp2_r=tp2_r,
            tp3=tp3,
            tp3_reason=tp3_reason,
            tp3_r=tp3_r,
            risk_reward_ratio=rr_str
        )


v6_trade_levels_engine = TradeLevelsEngine()
