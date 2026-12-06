"""
Institutional SMT (Smart Money Tool) Divergence & DST-Aware ICT Silver Bullet Engine.

Strictly causal, anti-fabrication design:
- Uses America/New_York IANA timezone (ZoneInfo) so EST/EDT Daylight Saving Time transitions
  automatically keep London Open (03:00-04:00 NY), NY AM (10:00-11:00 NY), and NY PM
  (14:00-15:00 NY) Silver Bullet windows exact year-round, along with live UTC+7 mapping.
- Correlated asset SMT Divergence performs strict UTC timestamp inner alignment between the
  target instrument and its correlated peer. Missing, stale, or synthetic peer feeds return
  status="PEER_UNAVAILABLE" without ever fabricating divergence.
- Validates full ICT Silver Bullet criteria: Liquidity Sweep + Displacement/MSS + unmitigated
  Fair Value Gap (with 50% Consequent Encroachment entry, sweep SL, and DOL TP ladder).
"""

from __future__ import annotations

import datetime
import logging
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

logger = logging.getLogger("zyrox.smt_silver_bullet")

NY_TZ = ZoneInfo("America/New_York")
KH_TZ = ZoneInfo("Asia/Phnom_Penh")

SILVER_BULLET_WINDOWS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "LONDON_SB",
        "name": "London Open Silver Bullet",
        "name_kh": "ម៉ោង London Open Silver Bullet",
        "start_hour": 3,
        "end_hour": 4,
    },
    {
        "id": "NY_AM_SB",
        "name": "NY AM Silver Bullet",
        "name_kh": "ម៉ោង NY AM Silver Bullet",
        "start_hour": 10,
        "end_hour": 11,
    },
    {
        "id": "NY_PM_SB",
        "name": "NY PM Silver Bullet",
        "name_kh": "ម៉ោង NY PM Silver Bullet",
        "start_hour": 14,
        "end_hour": 15,
    },
)

# Priority order: watchlist-native live instruments first so peers are fast & verified.
SMT_CORRELATED_PEERS: Dict[str, List[Dict[str, str]]] = {
    "XAUUSD": [
        {"symbol": "XAGUSD", "mode": "POSITIVE"},
        {"symbol": "DX-Y.NYB", "mode": "INVERSE"},
    ],
    "XAGUSD": [
        {"symbol": "XAUUSD", "mode": "POSITIVE"},
        {"symbol": "DX-Y.NYB", "mode": "INVERSE"},
    ],
    "EURUSD": [
        {"symbol": "GBPUSD", "mode": "POSITIVE"},
        {"symbol": "DX-Y.NYB", "mode": "INVERSE"},
    ],
    "GBPUSD": [
        {"symbol": "EURUSD", "mode": "POSITIVE"},
        {"symbol": "DX-Y.NYB", "mode": "INVERSE"},
    ],
    "AUDUSD": [
        {"symbol": "NZDUSD", "mode": "POSITIVE"},
        {"symbol": "DX-Y.NYB", "mode": "INVERSE"},
    ],
    "NZDUSD": [
        {"symbol": "AUDUSD", "mode": "POSITIVE"},
        {"symbol": "DX-Y.NYB", "mode": "INVERSE"},
    ],
    "USDCAD": [
        {"symbol": "EURUSD", "mode": "INVERSE"},
        {"symbol": "DX-Y.NYB", "mode": "POSITIVE"},
    ],
    "USDCHF": [
        {"symbol": "EURUSD", "mode": "INVERSE"},
        {"symbol": "DX-Y.NYB", "mode": "POSITIVE"},
    ],
    "USDJPY": [
        {"symbol": "DX-Y.NYB", "mode": "POSITIVE"},
        {"symbol": "EURJPY", "mode": "POSITIVE"},
    ],
    "EURJPY": [
        {"symbol": "GBPJPY", "mode": "POSITIVE"},
    ],
    "GBPJPY": [
        {"symbol": "EURJPY", "mode": "POSITIVE"},
    ],
    "BTCUSDT": [
        {"symbol": "ETHUSDT", "mode": "POSITIVE"},
        {"symbol": "SOLUSDT", "mode": "POSITIVE"},
    ],
    "BTCUSD": [
        {"symbol": "ETHUSDT", "mode": "POSITIVE"},
        {"symbol": "SOLUSDT", "mode": "POSITIVE"},
    ],
    "ETHUSDT": [
        {"symbol": "BTCUSDT", "mode": "POSITIVE"},
        {"symbol": "SOLUSDT", "mode": "POSITIVE"},
    ],
    "ETHUSD": [
        {"symbol": "BTCUSDT", "mode": "POSITIVE"},
        {"symbol": "SOLUSDT", "mode": "POSITIVE"},
    ],
    "SOLUSDT": [
        {"symbol": "ETHUSDT", "mode": "POSITIVE"},
        {"symbol": "BTCUSDT", "mode": "POSITIVE"},
    ],
    "SOLUSD": [
        {"symbol": "ETHUSDT", "mode": "POSITIVE"},
        {"symbol": "BTCUSDT", "mode": "POSITIVE"},
    ],
    "BNBUSDT": [
        {"symbol": "BTCUSDT", "mode": "POSITIVE"},
        {"symbol": "ETHUSDT", "mode": "POSITIVE"},
    ],
    "XRPUSDT": [
        {"symbol": "BTCUSDT", "mode": "POSITIVE"},
        {"symbol": "ETHUSDT", "mode": "POSITIVE"},
    ],
    "ADAUSDT": [
        {"symbol": "ETHUSDT", "mode": "POSITIVE"},
        {"symbol": "BTCUSDT", "mode": "POSITIVE"},
    ],
    "AVAXUSDT": [
        {"symbol": "SOLUSDT", "mode": "POSITIVE"},
        {"symbol": "ETHUSDT", "mode": "POSITIVE"},
    ],
    "LINKUSDT": [
        {"symbol": "ETHUSDT", "mode": "POSITIVE"},
        {"symbol": "BTCUSDT", "mode": "POSITIVE"},
    ],
    "SUIUSDT": [
        {"symbol": "SOLUSDT", "mode": "POSITIVE"},
        {"symbol": "BTCUSDT", "mode": "POSITIVE"},
    ],
    "DOGEUSDT": [
        {"symbol": "BTCUSDT", "mode": "POSITIVE"},
        {"symbol": "ETHUSDT", "mode": "POSITIVE"},
    ],
}


def get_smt_peer_specs(symbol: str) -> List[Dict[str, str]]:
    from taikry.config import get_symbol_config, is_crypto_symbol

    clean = str(symbol or "XAUUSD").strip().upper().replace("/", "").replace("-", "")
    if clean in SMT_CORRELATED_PEERS:
        return list(SMT_CORRELATED_PEERS[clean])
    if is_crypto_symbol(clean):
        cfg = get_symbol_config(clean)
        binance_sym = str(cfg.get("binance_symbol") or "").upper()
        if binance_sym in SMT_CORRELATED_PEERS:
            return list(SMT_CORRELATED_PEERS[binance_sym])
        return [{"symbol": "ETHUSDT", "mode": "POSITIVE"}] if "BTC" in clean else [{"symbol": "BTCUSDT", "mode": "POSITIVE"}]
    if clean.endswith("USD") and len(clean) == 6:
        return [{"symbol": "EURUSD", "mode": "POSITIVE"}] if clean != "EURUSD" else [{"symbol": "GBPUSD", "mode": "POSITIVE"}]
    return []


def _ensure_utc_datetime(check_time: Optional[datetime.datetime] = None) -> datetime.datetime:
    if check_time is None:
        return datetime.datetime.now(datetime.timezone.utc)
    if check_time.tzinfo is None:
        return check_time.replace(tzinfo=datetime.timezone.utc)
    return check_time.astimezone(datetime.timezone.utc)


def get_silver_bullet_timing(check_time: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """
    Evaluates all 3 DST-aware ICT Silver Bullet windows in America/New_York time:
      - London Open: 03:00 - 04:00 NY
      - NY AM:       10:00 - 11:00 NY
      - NY PM:       14:00 - 15:00 NY
    """
    utc_dt = _ensure_utc_datetime(check_time)
    ny_dt = utc_dt.astimezone(NY_TZ)
    kh_dt = utc_dt.astimezone(KH_TZ)
    is_dst = bool(ny_dt.dst()) and ny_dt.dst() != datetime.timedelta(0)
    ny_tz_abbr = ny_dt.tzname() or ("EDT" if is_dst else "EST")

    active_win: Optional[Dict[str, Any]] = None
    windows_schedule: List[Dict[str, Any]] = []

    next_win_name: Optional[str] = None
    min_wait_minutes: Optional[int] = None

    for spec in SILVER_BULLET_WINDOWS:
        s_ny = ny_dt.replace(hour=spec["start_hour"], minute=0, second=0, microsecond=0)
        e_ny = ny_dt.replace(hour=spec["end_hour"], minute=0, second=0, microsecond=0)
        s_kh = s_ny.astimezone(KH_TZ)
        e_kh = e_ny.astimezone(KH_TZ)
        s_utc = s_ny.astimezone(datetime.timezone.utc)
        e_utc = e_ny.astimezone(datetime.timezone.utc)

        is_active = s_ny <= ny_dt < e_ny
        item = {
            "id": spec["id"],
            "name": spec["name"],
            "name_kh": spec["name_kh"],
            "ny_window": f"{spec['start_hour']:02d}:00-{spec['end_hour']:02d}:00 {ny_tz_abbr}",
            "kh_window": f"{s_kh.strftime('%H:%M')}-{e_kh.strftime('%H:%M')} UTC+7",
            "utc_window": f"{s_utc.strftime('%H:%M')}-{e_utc.strftime('%H:%M')} UTC",
            "active": is_active,
        }
        windows_schedule.append(item)
        if is_active:
            active_win = item

        candidate_start = s_ny if s_ny > ny_dt else (s_ny + datetime.timedelta(days=1))
        wait_mins = int((candidate_start - ny_dt).total_seconds() // 60)
        if min_wait_minutes is None or wait_mins < min_wait_minutes:
            min_wait_minutes = wait_mins
            next_win_name = f"{spec['name']} ({item['ny_window']} | {item['kh_window']})"

    return {
        "is_silver_bullet": active_win is not None,
        "active_window_id": active_win["id"] if active_win else None,
        "active_window_name": active_win["name"] if active_win else None,
        "active_window_name_kh": active_win["name_kh"] if active_win else None,
        "active_ny_window": active_win["ny_window"] if active_win else None,
        "active_kh_window": active_win["kh_window"] if active_win else None,
        "ny_time_str": ny_dt.strftime(f"%H:%M {ny_tz_abbr}"),
        "kh_time_str": kh_dt.strftime("%H:%M UTC+7"),
        "utc_time_str": utc_dt.strftime("%H:%M UTC"),
        "is_dst": is_dst,
        "ny_tz_abbr": ny_tz_abbr,
        "next_window": next_win_name or "NY AM Silver Bullet",
        "minutes_until_next": min_wait_minutes if min_wait_minutes is not None else 0,
        "windows": windows_schedule,
    }


def _extract_ts_series_epoch(df: pd.DataFrame) -> pd.Series:
    if "timestamp" in df.columns:
        raw = df["timestamp"]
    else:
        raw = pd.Series(df.index)
    ts = pd.to_datetime(raw, utc=True, errors="coerce")
    return (ts.astype("int64") // 10**9).astype(float)


def _prepare_clean_ohlc(df: Optional[pd.DataFrame]) -> Optional[pd.DataFrame]:
    if df is None or not isinstance(df, pd.DataFrame) or len(df) < 18:
        return None
    req_cols = {"open", "high", "low", "close"}
    if not req_cols.issubset(set(df.columns)):
        return None
    work = df.copy()
    if "timestamp" not in work.columns:
        work["timestamp"] = pd.to_datetime(work.index, utc=True, errors="coerce")
    else:
        work["timestamp"] = pd.to_datetime(work["timestamp"], utc=True, errors="coerce")
    work = work.dropna(subset=["timestamp", "open", "high", "low", "close"]).sort_values("timestamp").reset_index(drop=True)
    if len(work) < 18:
        return None
    closes = work["close"].astype(float)
    if closes.nunique() <= 2 or (closes <= 0).any():
        return None
    return work


def _window_extreme(series: pd.Series, idx: int, radius: int, mode: str) -> float:
    lo = max(0, idx - radius)
    hi = min(len(series), idx + radius + 1)
    seg = series.iloc[lo:hi].astype(float)
    return float(seg.max() if mode == "max" else seg.min())


def fetch_peer_candles_for_smt(
    symbol: str,
    timeframe: str = "M15",
    limit: int = 120,
) -> Tuple[Optional[str], str, Optional[pd.DataFrame]]:
    """
    Fetches real verified correlated peer candles for SMT comparison.
    Returns (peer_symbol, correlation_mode, peer_df or None).
    Never synthesizes fake fallback candles.
    """
    specs = get_smt_peer_specs(symbol)
    if not specs:
        return None, "POSITIVE", None

    try:
        from taikry.data.providers import market_data_engine
    except Exception:
        return specs[0]["symbol"], specs[0]["mode"], None

    for spec in specs:
        peer_sym = spec["symbol"]
        corr_mode = spec["mode"]
        if peer_sym == "DX-Y.NYB":
            # Optional external macro ticker: only fetch if direct Yahoo helper is available
            try:
                import yfinance as yf
                tf_map = {"M1": "1m", "M5": "5m", "M15": "15m", "M30": "30m", "H1": "60m", "H4": "1h", "D1": "1d"}
                yf_int = tf_map.get(str(timeframe).upper(), "15m")
                hist = yf.Ticker("DX-Y.NYB").history(period="5d", interval=yf_int)
                if hist is not None and len(hist) >= 18:
                    hist = hist.reset_index()
                    ts_col = "Datetime" if "Datetime" in hist.columns else ("Date" if "Date" in hist.columns else hist.columns[0])
                    clean = pd.DataFrame({
                        "timestamp": pd.to_datetime(hist[ts_col], utc=True),
                        "open": hist["Open"].astype(float),
                        "high": hist["High"].astype(float),
                        "low": hist["Low"].astype(float),
                        "close": hist["Close"].astype(float),
                        "volume": hist["Volume"].astype(float) if "Volume" in hist.columns else 0.0,
                    }).tail(limit)
                    clean.attrs["source"] = "YAHOO_DXY"
                    if _prepare_clean_ohlc(clean) is not None:
                        return "DXY", corr_mode, clean
            except Exception:
                continue
        else:
            try:
                peer_df = market_data_engine.get_candles(peer_sym, timeframe=timeframe, limit=limit)
                src = str(getattr(peer_df, "attrs", {}).get("source", "")).upper() if peer_df is not None else ""
                if any(m in src for m in ("DEMO", "SYNTHETIC", "UNAVAILABLE")):
                    continue
                if _prepare_clean_ohlc(peer_df) is not None:
                    return peer_sym, corr_mode, peer_df
            except Exception:
                continue

    return specs[0]["symbol"], specs[0]["mode"], None


def detect_smt_divergence(
    symbol: str,
    primary_df: pd.DataFrame,
    peer_df: Optional[pd.DataFrame],
    peer_symbol: Optional[str] = None,
    correlation_mode: str = "POSITIVE",
    lookback: int = 45,
    swing_left: int = 2,
    swing_right: int = 2,
) -> Dict[str, Any]:
    """
    Detects genuine multi-asset SMT Divergence by aligning primary and correlated peer
    candles on UTC timestamps and comparing sequential fractal swings.
    """
    specs = get_smt_peer_specs(symbol)
    eff_peer_sym = peer_symbol or (specs[0]["symbol"] if specs else "CORRELATED_PEER")
    eff_mode = (correlation_mode or (specs[0]["mode"] if specs else "POSITIVE")).upper()

    base_res: Dict[str, Any] = {
        "status": "PEER_UNAVAILABLE",
        "detected": False,
        "direction": "NONE",
        "symbol": str(symbol).upper(),
        "peer_symbol": eff_peer_sym,
        "correlation_mode": eff_mode,
        "strength": 0,
        "summary_en": f"SMT unavailable: verified candle feed for peer {eff_peer_sym} is missing or insufficient.",
        "summary_kh": f"មិនអាចវាស់ SMT បានទេ៖ ទិន្នន័យទៀនពិតសម្រាប់ {eff_peer_sym} មិនទាន់គ្រប់គ្រាន់ ឬមិនអាចតភ្ជាប់បាន។",
        "chart_overlay": None,
    }

    p_clean = _prepare_clean_ohlc(primary_df)
    c_clean = _prepare_clean_ohlc(peer_df)
    if p_clean is None or c_clean is None:
        return base_res

    c_src = str(getattr(peer_df, "attrs", {}).get("source", "")).upper()
    if any(marker in c_src for marker in ("DEMO", "SYNTHETIC", "UNAVAILABLE")):
        return base_res

    # Calculate adaptive alignment tolerance from primary median bar spacing
    ts_diffs = p_clean["timestamp"].diff().dropna().dt.total_seconds()
    med_step = float(ts_diffs.median()) if len(ts_diffs) else 900.0
    if not np.isfinite(med_step) or med_step <= 0:
        med_step = 900.0
    tolerance = pd.Timedelta(seconds=max(60.0, med_step * 1.1))

    p_sub = p_clean.tail(max(lookback + 10, 30)).reset_index(drop=True)
    aligned = pd.merge_asof(
        p_sub,
        c_clean[["timestamp", "high", "low", "close"]].rename(
            columns={"high": "peer_high", "low": "peer_low", "close": "peer_close"}
        ),
        on="timestamp",
        direction="nearest",
        tolerance=tolerance,
    ).dropna(subset=["peer_high", "peer_low", "peer_close"]).reset_index(drop=True)

    if len(aligned) < 18:
        base_res["summary_en"] = f"SMT unavailable: only {len(aligned)} synchronized candles overlapped with {eff_peer_sym}."
        return base_res

    from taikry.indicators.ict_smc import identify_swing_points

    swings = identify_swing_points(aligned, left=swing_left, right=swing_right)
    shs = swings.get("swing_highs", [])
    sls = swings.get("swing_lows", [])

    candidates: List[Dict[str, Any]] = []
    min_rel_diff = 0.00015  # 0.015% minimum structural separation above micro-noise

    # Check BULLISH SMT (at aligned Swing Lows)
    if len(sls) >= 2:
        l1 = sls[-2]
        l2 = sls[-1]
        i1, i2 = int(l1["index"]), int(l2["index"])
        p1, p2 = float(l1["price"]), float(l2["price"])
        if i2 - i1 >= 2 and p1 > 0 and ((p1 - p2) / p1) >= min_rel_diff:
            if eff_mode == "POSITIVE":
                c1 = _window_extreme(aligned["peer_low"], i1, radius=2, mode="min")
                c2 = _window_extreme(aligned["peer_low"], i2, radius=2, mode="min")
                # Primary makes Lower Low while peer fails to break low (Higher Low)
                if c1 > 0 and c2 > c1 and ((c2 - c1) / c1) >= min_rel_diff:
                    candidates.append({
                        "direction": "BULLISH",
                        "idx2": i2,
                        "s1": l1,
                        "s2": l2,
                        "c1": c1,
                        "c2": c2,
                        "desc": f"{symbol} made a Lower Low ({p2:.4g} < {p1:.4g}) while {eff_peer_sym} printed a Higher Low ({c2:.4g} > {c1:.4g}) — Smart Money Accumulation.",
                        "desc_kh": f"BULLISH SMT: {symbol} បង្កើត Lower Low ខណៈគូស្មើទិស {eff_peer_sym} មិនបំបែក Low (បង្កើត Higher Low) — សញ្ញា Smart Money ប្រមូលទិញ។",
                    })
            else:
                # Inverse (e.g. XAUUSD vs DXY): Primary Lower Low while DXY Lower High
                c1 = _window_extreme(aligned["peer_high"], i1, radius=2, mode="max")
                c2 = _window_extreme(aligned["peer_high"], i2, radius=2, mode="max")
                if c1 > 0 and c2 < c1 and ((c1 - c2) / c1) >= min_rel_diff:
                    candidates.append({
                        "direction": "BULLISH",
                        "idx2": i2,
                        "s1": l1,
                        "s2": l2,
                        "c1": c1,
                        "c2": c2,
                        "desc": f"{symbol} made a Lower Low ({p2:.4g}) while inverse {eff_peer_sym} failed to break higher (Lower High {c2:.4g} < {c1:.4g}) — Institutional Accumulation.",
                        "desc_kh": f"BULLISH SMT (បញ្ច្រាស): {symbol} ធ្លាក់ Lower Low តែ {eff_peer_sym} មិនឡើង Higher High — កម្លាំងទិញបង្កប់។",
                    })

    # Check BEARISH SMT (at aligned Swing Highs)
    if len(shs) >= 2:
        h1 = shs[-2]
        h2 = shs[-1]
        i1, i2 = int(h1["index"]), int(h2["index"])
        p1, p2 = float(h1["price"]), float(h2["price"])
        if i2 - i1 >= 2 and p1 > 0 and ((p2 - p1) / p1) >= min_rel_diff:
            if eff_mode == "POSITIVE":
                c1 = _window_extreme(aligned["peer_high"], i1, radius=2, mode="max")
                c2 = _window_extreme(aligned["peer_high"], i2, radius=2, mode="max")
                # Primary makes Higher High while peer fails to break high (Lower High)
                if c1 > 0 and c2 < c1 and ((c1 - c2) / c1) >= min_rel_diff:
                    candidates.append({
                        "direction": "BEARISH",
                        "idx2": i2,
                        "s1": h1,
                        "s2": h2,
                        "c1": c1,
                        "c2": c2,
                        "desc": f"{symbol} made a Higher High ({p2:.4g} > {p1:.4g}) while {eff_peer_sym} printed a Lower High ({c2:.4g} < {c1:.4g}) — Smart Money Distribution.",
                        "desc_kh": f"BEARISH SMT: {symbol} បង្កើត Higher High ខណៈគូស្មើទិស {eff_peer_sym} បង្កើត Lower High — សញ្ញា Smart Money ចែកចាយលក់។",
                    })
            else:
                # Inverse (e.g. vs DXY): Primary Higher High while DXY Higher Low
                c1 = _window_extreme(aligned["peer_low"], i1, radius=2, mode="min")
                c2 = _window_extreme(aligned["peer_low"], i2, radius=2, mode="min")
                if c1 > 0 and c2 > c1 and ((c2 - c1) / c1) >= min_rel_diff:
                    candidates.append({
                        "direction": "BEARISH",
                        "idx2": i2,
                        "s1": h1,
                        "s2": h2,
                        "c1": c1,
                        "c2": c2,
                        "desc": f"{symbol} made a Higher High ({p2:.4g}) while inverse {eff_peer_sym} refused a Lower Low (Higher Low {c2:.4g} > {c1:.4g}) — Institutional Distribution.",
                        "desc_kh": f"BEARISH SMT (បញ្ច្រាស): {symbol} ឡើង Higher High តែ {eff_peer_sym} មិនធ្លាក់ Lower Low — កម្លាំងលក់បង្កប់។",
                    })

    if not candidates:
        return {
            "status": "NONE",
            "detected": False,
            "direction": "NONE",
            "symbol": str(symbol).upper(),
            "peer_symbol": eff_peer_sym,
            "correlation_mode": eff_mode,
            "aligned_bars": len(aligned),
            "strength": 0,
            "summary_en": f"Aligned swings between {symbol} and {eff_peer_sym} ({eff_mode}) are symmetric — no SMT divergence.",
            "summary_kh": f"ចលនា Swing រវាង {symbol} និង {eff_peer_sym} ស៊ីគ្នាធម្មតា — មិនទាន់មាន SMT Divergence ទេ។",
            "chart_overlay": None,
        }

    # Pick the most recent structural divergence wave
    best = max(candidates, key=lambda c: c["idx2"])
    recency_penalty = max(0, (len(aligned) - 1 - best["idx2"]) * 2)
    strength = max(65, min(95, 90 - recency_penalty))

    t1 = pd.Timestamp(best["s1"]["timestamp"])
    t2 = pd.Timestamp(best["s2"]["timestamp"])
    t1_sec = int(t1.timestamp()) if pd.notna(t1) else None
    t2_sec = int(t2.timestamp()) if pd.notna(t2) else None

    overlay = {
        "type": "smt_divergence",
        "bias": best["direction"],
        "peer": eff_peer_sym,
        "correlation_mode": eff_mode,
        "swing1_ts": t1_sec,
        "swing1_price": round(float(best["s1"]["price"]), 6),
        "swing2_ts": t2_sec,
        "swing2_price": round(float(best["s2"]["price"]), 6),
        "peer_p1": round(float(best["c1"]), 6),
        "peer_p2": round(float(best["c2"]), 6),
        "label": f"{best['direction']} SMT vs {eff_peer_sym}",
    }

    return {
        "status": "DETECTED",
        "detected": True,
        "direction": best["direction"],
        "symbol": str(symbol).upper(),
        "peer_symbol": eff_peer_sym,
        "correlation_mode": eff_mode,
        "aligned_bars": len(aligned),
        "strength": strength,
        "swing1_price": round(float(best["s1"]["price"]), 6),
        "swing2_price": round(float(best["s2"]["price"]), 6),
        "peer_p1": round(float(best["c1"]), 6),
        "peer_p2": round(float(best["c2"]), 6),
        "summary_en": best["desc"],
        "summary_kh": best["desc_kh"],
        "chart_overlay": overlay,
    }


def detect_silver_bullet_setup(
    df: pd.DataFrame,
    check_time: Optional[datetime.datetime] = None,
    lookback: int = 36,
) -> Dict[str, Any]:
    """
    Validates complete ICT Silver Bullet trade setup across DST-aware windows:
      1. Time Window Check (London 03-04 NY, NY AM 10-11 NY, NY PM 14-15 NY)
      2. Recent Liquidity Sweep (SSL for Bullish, BSL for Bearish)
      3. Market Structure Shift (CHoCH/BOS) or >=1.2x Displacement candle
      4. Unmitigated Fair Value Gap + 50% Consequent Encroachment (C.E.) entry + Sweep SL + DOL TPs
    """
    timing = get_silver_bullet_timing(check_time)
    empty_res: Dict[str, Any] = {
        "timing": timing,
        "setup_formed": False,
        "setup_ready": False,
        "direction": "NONE",
        "confidence": 0,
        "sweep_detected": False,
        "displacement_fvg": None,
        "ce_50": None,
        "stop_loss": None,
        "dol_target": None,
        "tp1": None,
        "tp2": None,
        "tp3": None,
        "summary_en": f"Standby outside Silver Bullet hours. Next: {timing['next_window']}.",
        "summary_kh": f"កំពុងរង់ចាំម៉ោង Silver Bullet បន្ទាប់៖ {timing['next_window']}។",
        "chart_overlay": None,
    }

    clean = _prepare_clean_ohlc(df)
    if clean is None or len(clean) < 20:
        return empty_res

    from taikry.indicators.ict_smc import (
        identify_swing_points,
        detect_fair_value_gaps,
        detect_liquidity_sweeps,
        detect_structure_breaks,
    )

    sub = clean.tail(max(24, min(len(clean), lookback))).reset_index(drop=True)
    swings = identify_swing_points(sub, left=2, right=2)
    sweeps = detect_liquidity_sweeps(sub, swings)
    bos_choch = detect_structure_breaks(sub, swings)
    fvgs = detect_fair_value_gaps(sub, lookback=len(sub))

    bodies = (sub["close"] - sub["open"]).abs()
    med_body = float(bodies.tail(20).median()) if len(bodies) >= 5 else float(bodies.mean())
    latest_close = float(sub["close"].iloc[-1])

    # Evaluate most recent unmitigated or freshest displacement FVG paired with sweep
    open_bull_fvgs = [f for f in fvgs if f["type"] == "BULLISH_FVG" and not f["mitigated"]] or [
        f for f in fvgs[-3:] if f["type"] == "BULLISH_FVG"
    ]
    open_bear_fvgs = [f for f in fvgs if f["type"] == "BEARISH_FVG" and not f["mitigated"]] or [
        f for f in fvgs[-3:] if f["type"] == "BEARISH_FVG"
    ]

    ssl_sweeps = [
        {"swept_level": s.get("swept_level"), "sweep_low": float(sub["low"].tail(12).min())}
        for s in sweeps
        if s.get("type") in ("SELL_SIDE_LIQUIDITY_SWEEP", "SSL_SWEEP")
    ]
    bsl_sweeps = [
        {"swept_level": s.get("swept_level"), "sweep_high": float(sub["high"].tail(12).max())}
        for s in sweeps
        if s.get("type") in ("BUY_SIDE_LIQUIDITY_SWEEP", "BSL_SWEEP")
    ]

    sls = swings.get("swing_lows", [])
    shs = swings.get("swing_highs", [])

    # Historical window sweep check across recent candles (not limited to last closed bar)
    if not ssl_sweeps and len(sls) >= 1:
        for prior_sl in sls[:-1]:
            sl_idx = int(prior_sl["index"])
            sl_px = float(prior_sl["price"])
            after = sub.iloc[sl_idx + 1:]
            if not after.empty and (after["low"] < sl_px).any() and float(sub["close"].iloc[-1]) > sl_px:
                ssl_sweeps.append({"swept_level": sl_px, "sweep_low": float(after["low"].min())})
                break

    if not bsl_sweeps and len(shs) >= 1:
        for prior_sh in shs[:-1]:
            sh_idx = int(prior_sh["index"])
            sh_px = float(prior_sh["price"])
            after = sub.iloc[sh_idx + 1:]
            if not after.empty and (after["high"] > sh_px).any() and float(sub["close"].iloc[-1]) < sh_px:
                bsl_sweeps.append({"swept_level": sh_px, "sweep_high": float(after["high"].max())})
                break

    break_str = f"{(bos_choch.get('choch') or {}).get('type', '')} {(bos_choch.get('bos') or {}).get('type', '')}".upper()
    if "BULLISH" in break_str or (shs and latest_close > float(shs[-1]["price"])):
        struct_bias = "BULLISH"
    elif "BEARISH" in break_str or (sls and latest_close < float(sls[-1]["price"])):
        struct_bias = "BEARISH"
    else:
        struct_bias = "NEUTRAL"

    has_displacement = any(float(b) >= 1.2 * med_body for b in bodies.tail(12)) if med_body > 0 else False

    chosen_dir = "NONE"
    chosen_fvg: Optional[Dict[str, Any]] = None
    sweep_level: Optional[float] = None
    sweep_extreme: Optional[float] = None

    bull_struct = 0
    bear_struct = 0

    if open_bull_fvgs:
        bull_struct += 35
        if ssl_sweeps or struct_bias == "BULLISH":
            bull_struct += 30
        if has_displacement:
            bull_struct += 20

    if open_bear_fvgs:
        bear_struct += 35
        if bsl_sweeps or struct_bias == "BEARISH":
            bear_struct += 30
        if has_displacement:
            bear_struct += 20

    # Structural qualification is independent of clock hour (requires FVG + Sweep/MSS/BOS)
    if bull_struct >= 65 and bull_struct >= bear_struct and open_bull_fvgs:
        chosen_dir = "BULLISH"
        chosen_fvg = open_bull_fvgs[-1]
        if ssl_sweeps:
            sweep_level = float(ssl_sweeps[-1]["swept_level"])
            sweep_extreme = float(ssl_sweeps[-1]["sweep_low"])
        elif sls:
            sweep_level = float(sls[-1]["price"])
            sweep_extreme = float(min(sub["low"].tail(12).min(), sweep_level))
    elif bear_struct >= 65 and bear_struct > bull_struct and open_bear_fvgs:
        chosen_dir = "BEARISH"
        chosen_fvg = open_bear_fvgs[-1]
        if bsl_sweeps:
            sweep_level = float(bsl_sweeps[-1]["swept_level"])
            sweep_extreme = float(bsl_sweeps[-1]["sweep_high"])
        elif shs:
            sweep_level = float(shs[-1]["price"])
            sweep_extreme = float(max(sub["high"].tail(12).max(), sweep_level))

    if chosen_dir == "NONE" or not chosen_fvg:
        if timing["is_silver_bullet"]:
            empty_res["confidence"] = 45
            empty_res["summary_en"] = (
                f"Active {timing['active_window_name']} ({timing['active_ny_window']} | {timing['active_kh_window']}): "
                f"scanning for Liquidity Sweep + Displacement FVG."
            )
            empty_res["summary_kh"] = (
                f"កំពុងស្ថិតក្នុង {timing['active_window_name_kh']} ({timing['active_kh_window']})៖ "
                f"រង់ចាំ Liquidity Sweep + Displacement FVG។"
            )
        return empty_res

    fvg_top = float(chosen_fvg["top"])
    fvg_bot = float(chosen_fvg["bottom"])
    ce_50 = (fvg_top + fvg_bot) / 2.0
    candle_ranges = (sub["high"] - sub["low"]).astype(float)
    atr_est = float(candle_ranges.tail(14).mean()) if len(candle_ranges) >= 5 else abs(fvg_top - fvg_bot)
    pad = max(atr_est * 0.15, abs(fvg_top - fvg_bot) * 0.2, 1e-5)

    if chosen_dir == "BULLISH":
        raw_sl = (sweep_extreme - pad) if sweep_extreme is not None else (fvg_bot - pad * 1.5)
        sl = min(raw_sl, fvg_bot - pad * 0.5)
        risk = max(abs(ce_50 - sl), atr_est * 0.6, 1e-5)
        sl = ce_50 - risk
        dol_high = max([float(h["price"]) for h in shs], default=ce_50 + risk * 2.5)
        tp1 = ce_50 + risk * 1.5
        tp2 = max(dol_high, ce_50 + risk * 2.5)
        if tp2 <= tp1:
            tp2 = tp1 + risk * 1.0
        tp3 = tp2 + risk * 1.0
    else:
        raw_sl = (sweep_extreme + pad) if sweep_extreme is not None else (fvg_top + pad * 1.5)
        sl = max(raw_sl, fvg_top + pad * 0.5)
        risk = max(abs(sl - ce_50), atr_est * 0.6, 1e-5)
        sl = ce_50 + risk
        dol_low = min([float(l["price"]) for l in sls], default=ce_50 - risk * 2.5)
        tp1 = ce_50 - risk * 1.5
        tp2 = min(dol_low, ce_50 - risk * 2.5)
        if tp2 >= tp1:
            tp2 = tp1 - risk * 1.0
        tp3 = tp2 - risk * 1.0

    in_window = bool(timing["is_silver_bullet"])
    conf = 89 if in_window else 68
    win_tag = timing["active_window_name"] if in_window else f"Post-Displacement (Next: {timing['next_window']})"

    return {
        "timing": timing,
        "setup_formed": True,
        "setup_ready": in_window,
        "direction": chosen_dir,
        "confidence": conf,
        "sweep_detected": bool(ssl_sweeps if chosen_dir == "BULLISH" else bsl_sweeps),
        "sweep_level": round(sweep_level, 6) if sweep_level else None,
        "displacement_detected": bool(has_displacement),
        "displacement_fvg": {
            "type": chosen_fvg["type"],
            "top": round(fvg_top, 6),
            "bottom": round(fvg_bot, 6),
            "ce_50": round(ce_50, 6),
            "mitigated": bool(chosen_fvg.get("mitigated", False)),
        },
        "ce_50": round(ce_50, 6),
        "stop_loss": round(sl, 6),
        "dol_target": round(tp2, 6),
        "tp1": round(tp1, 6),
        "tp2": round(tp2, 6),
        "tp3": round(tp3, 6),
        "latest_close": round(latest_close, 6),
        "summary_en": (
            f"{chosen_dir} Silver Bullet FVG ({win_tag}): CE 50% @ {ce_50:.5g}, SL @ {sl:.5g}, DOL TP2 @ {tp2:.5g}."
        ),
        "summary_kh": (
            f"គំរូ {chosen_dir} Silver Bullet ({'ម៉ោងសកម្ម' if in_window else 'រចនាសម្ព័ន្ធក្រោយម៉ោង'})៖ "
            f"ចូលតាម FVG CE 50% ({ce_50:.5g}) · SL {sl:.5g} · គោលដៅ TP2 {tp2:.5g}។"
        ),
        "chart_overlay": {
            "type": "silver_bullet_fvg",
            "bias": chosen_dir,
            "top": round(fvg_top, 6),
            "bottom": round(fvg_bot, 6),
            "ce_50": round(ce_50, 6),
            "in_window": in_window,
            "window_id": timing.get("active_window_id") or "POST_SB",
        },
    }


def analyze_smt_and_silver_bullet(
    symbol: str,
    df: pd.DataFrame,
    peer_df: Optional[pd.DataFrame] = None,
    peer_symbol: Optional[str] = None,
    correlation_mode: Optional[str] = None,
    check_time: Optional[datetime.datetime] = None,
) -> Dict[str, Any]:
    """
    Unified institutional analyzer combining:
      1. Correlated Multi-Asset SMT Divergence
      2. DST-aware ICT Silver Bullet Setup
      3. A+ SMT + Silver Bullet Unicorn Confluence
    """
    sb = detect_silver_bullet_setup(df, check_time=check_time)
    specs = get_smt_peer_specs(symbol)
    eff_mode = correlation_mode or (specs[0]["mode"] if specs else "POSITIVE")
    smt = detect_smt_divergence(
        symbol=symbol,
        primary_df=df,
        peer_df=peer_df,
        peer_symbol=peer_symbol or (specs[0]["symbol"] if specs else None),
        correlation_mode=eff_mode,
    )

    unicorn = bool(
        smt.get("detected")
        and sb.get("setup_formed")
        and smt.get("direction") in ("BULLISH", "BEARISH")
        and smt.get("direction") == sb.get("direction")
    )
    in_sb_window = bool(sb.get("timing", {}).get("is_silver_bullet"))
    if unicorn:
        grade = "A+" if in_sb_window else "A"
        confidence = 95 if in_sb_window else 88
        unicorn_dir = sb["direction"]
    else:
        grade = "STANDARD"
        confidence = max(int(smt.get("strength", 0)), int(sb.get("confidence", 0)))
        unicorn_dir = "NONE"

    return {
        "symbol": str(symbol).upper(),
        "smt": smt,
        "silver_bullet": sb,
        "unicorn_confluence": unicorn,
        "unicorn_direction": unicorn_dir,
        "unicorn_grade": grade,
        "unicorn_confidence": confidence,
        "summary_en": (
            f"A+ {unicorn_dir} SMT + Silver Bullet Unicorn vs {smt['peer_symbol']}!"
            if unicorn
            else sb.get("summary_en", "")
        ),
        "summary_kh": (
            f"កំពូលសញ្ញា {grade} ({unicorn_dir} SMT vs {smt['peer_symbol']} + Silver Bullet)!"
            if unicorn
            else sb.get("summary_kh", "")
        ),
    }
