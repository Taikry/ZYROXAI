"""
Limit Order AI Agent for ZYROX AI Market Intelligence Pro
==========================================================
Identifies institutional pullback entry zones (Unmitigated Fair Value Gaps,
Order Blocks, OTE 70.5% Fibonacci retracements, Volume Profile VAL/VAH, or
ATR swing pullbacks) relative to live market price, constructs strict risk-valid
BUY_LIMIT or SELL_LIMIT candidates with minimum 1:2.0 R:R, and explains the
entry thesis in natural English and Khmer.
"""
import datetime
import logging
import math
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from taikry.config import INITIAL_PAPER_BALANCE, MIN_RISK_REWARD_RATIO, RISK_PER_TRADE_PERCENT, get_symbol_config

logger = logging.getLogger("taikry.agents.limit_order_agent")


def _compute_atr(df: pd.DataFrame, period: int = 14) -> float:
    if df is None or len(df) < 3:
        return 0.0
    highs = pd.to_numeric(df["high"], errors="coerce")
    lows = pd.to_numeric(df["low"], errors="coerce")
    closes = pd.to_numeric(df["close"], errors="coerce")
    prev_close = closes.shift(1)
    tr = pd.concat([(highs - lows).abs(), (highs - prev_close).abs(), (lows - prev_close).abs()], axis=1).max(axis=1)
    atr_series = tr.rolling(window=min(period, max(2, len(tr)))).mean().dropna()
    val = float(atr_series.iloc[-1]) if not atr_series.empty else 0.0
    return val if math.isfinite(val) and val > 0 else 0.0


def _pick_bullish_limit_zone(
    curr_price: float,
    zones: Dict[str, Any],
    atr: float,
    decimals: int,
) -> Tuple[Optional[float], Optional[float], str]:
    """Finds the cleanest institutional BUY_LIMIT pullback level below spot price."""
    candidates: List[Tuple[float, Optional[float], str]] = []

    for fvg in zones.get("unmitigated_fvgs") or []:
        if not isinstance(fvg, dict):
            continue
        ftype = str(fvg.get("type") or "").upper()
        top = fvg.get("top")
        bottom = fvg.get("bottom")
        if "BULL" in ftype and top is not None and bottom is not None:
            mid = (float(top) + float(bottom)) / 2.0
            if 0 < mid < curr_price * 0.9995:
                candidates.append((mid, float(bottom) - atr * 0.65, "Bullish FVG Mitigation"))

    for ob in zones.get("recent_order_blocks") or []:
        if not isinstance(ob, dict):
            continue
        otype = str(ob.get("type") or "").upper()
        top = ob.get("top") or ob.get("high")
        bottom = ob.get("bottom") or ob.get("low")
        if "BULL" in otype and top is not None:
            entry_val = float(top)
            if 0 < entry_val < curr_price * 0.9995:
                sl_base = (float(bottom) if bottom is not None else entry_val - atr) - atr * 0.55
                candidates.append((entry_val, sl_base, "Bullish Order Block Retest"))

    ote_val = zones.get("ote_sweet_spot")
    if ote_val is not None:
        try:
            ov = float(ote_val)
            if 0 < ov < curr_price * 0.9995:
                range_low = zones.get("dealing_range_low")
                sl_base = (float(range_low) - atr * 0.4) if range_low is not None else (ov - atr * 1.15)
                candidates.append((ov, sl_base, "ICT OTE 70.5% Retracement"))
        except (TypeError, ValueError):
            pass

    val_lvl = (zones.get("volume_profile") or {}).get("val")
    if val_lvl is not None:
        try:
            vv = float(val_lvl)
            if 0 < vv < curr_price * 0.9995:
                candidates.append((vv, vv - atr * 1.1, "Volume Profile VAL Support"))
        except (TypeError, ValueError):
            pass

    if candidates:
        # Prefer the pullback limit closest below current spot (without sitting too far away > 4 ATR)
        candidates.sort(key=lambda item: abs(curr_price - item[0]))
        for entry_px, sl_px, tag in candidates:
            if atr <= 0 or (curr_price - entry_px) <= (atr * 4.5):
                return round(entry_px, decimals), round(sl_px, decimals) if sl_px else None, tag

    if atr > 0:
        limit_px = round(curr_price - (0.55 * atr), decimals)
        sl_px = round(limit_px - (1.15 * atr), decimals)
        return limit_px, sl_px, "ATR Institutional Discount Pullback"
    return None, None, "UNAVAILABLE"


def _pick_bearish_limit_zone(
    curr_price: float,
    zones: Dict[str, Any],
    atr: float,
    decimals: int,
) -> Tuple[Optional[float], Optional[float], str]:
    """Finds the cleanest institutional SELL_LIMIT rally zone above spot price."""
    candidates: List[Tuple[float, Optional[float], str]] = []

    for fvg in zones.get("unmitigated_fvgs") or []:
        if not isinstance(fvg, dict):
            continue
        ftype = str(fvg.get("type") or "").upper()
        top = fvg.get("top")
        bottom = fvg.get("bottom")
        if "BEAR" in ftype and top is not None and bottom is not None:
            mid = (float(top) + float(bottom)) / 2.0
            if mid > curr_price * 1.0005:
                candidates.append((mid, float(top) + atr * 0.65, "Bearish FVG Supply Fill"))

    for ob in zones.get("recent_order_blocks") or []:
        if not isinstance(ob, dict):
            continue
        otype = str(ob.get("type") or "").upper()
        top = ob.get("top") or ob.get("high")
        bottom = ob.get("bottom") or ob.get("low")
        if "BEAR" in otype and bottom is not None:
            entry_val = float(bottom)
            if entry_val > curr_price * 1.0005:
                sl_base = (float(top) if top is not None else entry_val + atr) + atr * 0.55
                candidates.append((entry_val, sl_base, "Bearish Order Block Supply"))

    ote_val = zones.get("ote_sweet_spot")
    if ote_val is not None:
        try:
            ov = float(ote_val)
            if ov > curr_price * 1.0005:
                range_high = zones.get("dealing_range_high")
                sl_base = (float(range_high) + atr * 0.4) if range_high is not None else (ov + atr * 1.15)
                candidates.append((ov, sl_base, "ICT OTE 70.5% Premium Rally"))
        except (TypeError, ValueError):
            pass

    vah_lvl = (zones.get("volume_profile") or {}).get("vah")
    if vah_lvl is not None:
        try:
            vv = float(vah_lvl)
            if vv > curr_price * 1.0005:
                candidates.append((vv, vv + atr * 1.1, "Volume Profile VAH Resistance"))
        except (TypeError, ValueError):
            pass

    if candidates:
        candidates.sort(key=lambda item: abs(item[0] - curr_price))
        for entry_px, sl_px, tag in candidates:
            if atr <= 0 or (entry_px - curr_price) <= (atr * 4.5):
                return round(entry_px, decimals), round(sl_px, decimals) if sl_px else None, tag

    if atr > 0:
        limit_px = round(curr_price + (0.55 * atr), decimals)
        sl_px = round(limit_px + (1.15 * atr), decimals)
        return limit_px, sl_px, "ATR Institutional Premium Rally"
    return None, None, "UNAVAILABLE"


class LimitOrderAIAgent:
    """Evaluates live market structure & generates actionable BUY_LIMIT / SELL_LIMIT tickets."""

    AGENT_ID = "limit_order_agent"
    AGENT_NAME = "Limit Order AI Agent (SMC / OTE Entry Architect)"

    def propose_limit_order(
        self,
        symbol: str,
        timeframe: str = "M15",
        direction_hint: Optional[str] = None,
        equity: float = INITIAL_PAPER_BALANCE,
        risk_percentage: float = RISK_PER_TRADE_PERCENT,
        expiry_hours: int = 24,
        candle_df: Optional[pd.DataFrame] = None,
        current_price: Optional[float] = None,
    ) -> Dict[str, Any]:
        from taikry.agents.ict_smc_analyst import ict_smc_analyst_agent
        from taikry.data.providers import market_data_engine

        sym = str(symbol or "XAUUSD").upper().replace("/", "").replace("-", "")
        tf = str(timeframe or "M15").upper()
        cfg = get_symbol_config(sym)
        decimals = int(cfg.get("decimals", 2))
        lot_mult = float(cfg.get("lot_size", 100))

        quote = None
        if current_price is None or current_price <= 0:
            quote = market_data_engine.get_verified_quote(sym)
            if quote and quote.get("price"):
                current_price = float(quote["price"])

        df = candle_df
        if df is None or df.empty:
            df = market_data_engine.get_candles(sym, timeframe=tf, limit=180)

        if (current_price is None or current_price <= 0) and df is not None and not df.empty:
            current_price = float(df["close"].iloc[-1])

        if not current_price or current_price <= 0 or df is None or len(df) < 20:
            return {
                "agent_id": self.AGENT_ID,
                "agent_name": self.AGENT_NAME,
                "available": False,
                "symbol": sym,
                "timeframe": tf,
                "reason_en": "Insufficient live price or historical candles to compute a verified Limit Order zone.",
                "reason_kh": "ទិន្នន័យតម្លៃបច្ចុប្បន្ន ឬទៀនវិភាគមិនទាន់គ្រប់គ្រាន់ដើម្បីគណនាចំណុច Limit Order ទេ។",
            }

        atr = _compute_atr(df)
        if atr <= 0:
            atr = max(current_price * 0.0025, 10 ** (-decimals))

        smc_out = ict_smc_analyst_agent.analyze(sym, {tf: df}, setup_timeframe=tf)
        zones = smc_out.get("key_price_zones") or {}
        smc_bias = str(smc_out.get("bias") or "NEUTRAL").upper()

        hint = str(direction_hint or "").upper().strip()
        if hint in ("BUY", "LONG", "BUY_LIMIT"):
            direction = "BUY"
        elif hint in ("SELL", "SHORT", "SELL_LIMIT"):
            direction = "SELL"
        elif smc_bias == "BEARISH":
            direction = "SELL"
        elif smc_bias == "BULLISH":
            direction = "BUY"
        else:
            # Determine slope from EMA-20 fallback
            closes = pd.to_numeric(df["close"], errors="coerce")
            ema20 = float(closes.ewm(span=min(20, len(closes))).mean().iloc[-1])
            direction = "BUY" if current_price >= ema20 else "SELL"

        if direction == "BUY":
            order_type = "BUY_LIMIT"
            limit_px, sl_px, zone_tag = _pick_bullish_limit_zone(current_price, zones, atr, decimals)
            if not limit_px or limit_px >= current_price:
                limit_px = round(current_price - 0.5 * atr, decimals)
            if not sl_px or sl_px >= limit_px:
                sl_px = round(limit_px - max(atr * 1.15, (current_price - limit_px) * 1.25), decimals)
            risk_dist = limit_px - sl_px
            tp1_px = round(limit_px + max(2.2, MIN_RISK_REWARD_RATIO + 0.2) * risk_dist, decimals)
            tp2_px = round(limit_px + 3.5 * risk_dist, decimals)
        else:
            order_type = "SELL_LIMIT"
            limit_px, sl_px, zone_tag = _pick_bearish_limit_zone(current_price, zones, atr, decimals)
            if not limit_px or limit_px <= current_price:
                limit_px = round(current_price + 0.5 * atr, decimals)
            if not sl_px or sl_px <= limit_px:
                sl_px = round(limit_px + max(atr * 1.15, (limit_px - current_price) * 1.25), decimals)
            risk_dist = sl_px - limit_px
            tp1_px = round(limit_px - max(2.2, MIN_RISK_REWARD_RATIO + 0.2) * risk_dist, decimals)
            tp2_px = round(limit_px - 3.5 * risk_dist, decimals)

        rr_ratio = round(abs(tp1_px - limit_px) / risk_dist, 2) if risk_dist > 0 else 0.0
        dist_price = round(abs(current_price - limit_px), decimals)
        dist_pct = round((dist_price / current_price) * 100.0, 3) if current_price > 0 else 0.0

        eff_risk = min(float(risk_percentage or RISK_PER_TRADE_PERCENT), 2.0)
        risk_dollars = max(10.0, float(equity or INITIAL_PAPER_BALANCE) * (eff_risk / 100.0))
        raw_lots = risk_dollars / (risk_dist * lot_mult) if risk_dist > 0 and lot_mult > 0 else 0.0
        est_lots = round(min(10.0, max(0.01, math.floor(raw_lots * 100.0) / 100.0)), 2) if raw_lots >= 0.01 else 0.0

        expires_at = (
            datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=max(1, int(expiry_hours or 24)))
        ).isoformat()

        dir_kh = "ទិញរង់ចាំថ្លៃចុះ (BUY LIMIT)" if order_type == "BUY_LIMIT" else "លក់រង់ចាំថ្លៃឡើង (SELL LIMIT)"
        rationale_en = (
            f"{order_type} @ {limit_px:.{decimals}f} ({zone_tag}, {dist_pct:.2f}% from spot {current_price:.{decimals}f}) · "
            f"SL {sl_px:.{decimals}f} · TP1 {tp1_px:.{decimals}f} · R:R 1:{rr_ratio:.2f}"
        )
        rationale_kh = (
            f"{dir_kh} ត្រង់តម្លៃ {limit_px:.{decimals}f} ផ្អែកលើ {zone_tag} (ខុសពីថ្លៃបច្ចុប្បន្ន {dist_pct:.2f}%) · "
            f"កាត់ខាត {sl_px:.{decimals}f} · គោលដៅ {tp1_px:.{decimals}f} · R:R 1:{rr_ratio:.2f}"
        )

        return {
            "agent_id": self.AGENT_ID,
            "agent_name": self.AGENT_NAME,
            "available": True,
            "symbol": sym,
            "timeframe": tf,
            "order_type": order_type,
            "direction": direction,
            "current_price": round(current_price, decimals),
            "limit_price": limit_px,
            "stop_loss": sl_px,
            "take_profit_1": tp1_px,
            "take_profit_2": tp2_px,
            "risk_reward_ratio": rr_ratio,
            "rr_display": f"1:{rr_ratio:.2f}",
            "zone_type": zone_tag,
            "distance_price": dist_price,
            "distance_pct": dist_pct,
            "recommended_lots": est_lots,
            "risk_percentage": eff_risk,
            "estimated_risk_usd": round(risk_dollars, 2),
            "smc_confidence": int(smc_out.get("confidence") or 0),
            "smc_bias": smc_bias,
            "valid_until_utc": expires_at,
            "rationale_en": rationale_en,
            "rationale_kh": rationale_kh,
        }


limit_order_agent = LimitOrderAIAgent()
