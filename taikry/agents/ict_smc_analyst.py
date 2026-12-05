"""
AGENT 2 — ICT / SMC ANALYST
Institutional Price Action & Market Structure Specialist.
Analyzes:
- Buy-Side & Sell-Side Liquidity Sweeps
- Fair Value Gaps (FVG) and Mitigation
- Order Blocks (OB)
- Break of Structure (BOS) & Change of Character (CHOCH)
- Premium and Discount Pricing
- Institutional Session Context (London, NY, Asian)
Note: Does not claim to know actual institutional orders or intent from price charts alone.
"""
import os
from typing import Dict, Any, List, Optional
import pandas as pd
from taikry.indicators.ict_smc import extract_ict_smc_summary
from taikry.indicators.smt_silver_bullet import fetch_peer_candles_for_smt

class IctSmcAnalystAgent:
    """Agent 2: Smart Money Concepts & Institutional Structure."""
    AGENT_ID = "ict_smc"
    AGENT_NAME = "Agent 2 — ICT / SMC Structure Analyst"

    def analyze(
        self,
        symbol: str,
        multi_tf_data: Dict[str, pd.DataFrame],
        setup_timeframe: str = "M15",
        peer_df: Optional[pd.DataFrame] = None,
        peer_symbol: Optional[str] = None,
        correlation_mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        setup_timeframe = str(setup_timeframe or "M15").upper()
        setup_frame = multi_tf_data.get(setup_timeframe)
        if setup_frame is None or setup_frame.empty:
            setup_frame = multi_tf_data.get("M15")
        if setup_frame is None or setup_frame.empty:
            setup_frame = multi_tf_data.get("M5")
        if setup_frame is None or setup_frame.empty or len(setup_frame) < 20:
            return {
                "agent_id": self.AGENT_ID,
                "agent_name": self.AGENT_NAME,
                "bias": "NO TRADE",
                "confidence": 0,
                "setup_eligible": False,
                "evidence": ["Insufficient candles for ICT structure extraction"],
                "rationale": "Need at least 20 bars to map liquidity, FVGs, and order blocks."
            }

        curr_price = float(setup_frame["close"].iloc[-1])
        eff_peer_df = peer_df if isinstance(peer_df, pd.DataFrame) else None
        eff_peer_sym = peer_symbol
        eff_corr_mode = correlation_mode
        if eff_peer_df is None and isinstance(multi_tf_data.get("__smt_peer_df__"), pd.DataFrame):
            eff_peer_df = multi_tf_data.get("__smt_peer_df__")
            eff_peer_sym = eff_peer_sym or multi_tf_data.get("__smt_peer_symbol__")
            eff_corr_mode = eff_corr_mode or multi_tf_data.get("__smt_correlation_mode__")
        elif eff_peer_df is None and not os.getenv("PYTEST_CURRENT_TEST"):
            try:
                eff_peer_sym, eff_corr_mode, eff_peer_df = fetch_peer_candles_for_smt(
                    symbol, timeframe=setup_timeframe, limit=len(setup_frame)
                )
            except Exception:
                eff_peer_df = None

        smc = extract_ict_smc_summary(
            setup_frame,
            symbol=symbol,
            peer_df=eff_peer_df,
            peer_symbol=eff_peer_sym,
            correlation_mode=eff_corr_mode,
        )

        sweeps = smc.get("liquidity_sweeps", [])
        fvgs = smc.get("unmitigated_fvgs", [])
        obs = smc.get("recent_order_blocks", [])
        breakers = smc.get("breaker_blocks", [])
        bos = smc.get("structure_break")
        choch = smc.get("change_of_character")
        prem_disc = smc.get("premium_discount", {})
        ote = smc.get("optimal_trade_entry", {})
        killzones = smc.get("killzones", {})
        amd = smc.get("amd_status", {})
        session = smc.get("session_context", {})
        vol_profile = smc.get("volume_profile", {})
        ifvgs = smc.get("inversion_fvgs", {})
        smt_info = smc.get("smt_divergence", {})
        sb_setup = smc.get("silver_bullet_setup", {})
        unicorn_hit = bool(smc.get("unicorn_confluence", False))

        bull_evidence = []
        bear_evidence = []
        bull_score = 0
        bear_score = 0

        # 0. Fixed Range Volume Profile (POC / VAH / VAL)
        vp_pos = vol_profile.get("current_position", "")
        poc = vol_profile.get("poc")
        vah = vol_profile.get("vah")
        val = vol_profile.get("val")
        if vp_pos == "BELOW_VAL" and val:
            bull_score += 25
            bull_evidence.append(f"📊 Volume Profile: Discounted BELOW VAL ({val}) -> Institutional accumulation targeting POC ({poc})")
        elif vp_pos == "ABOVE_VAH" and vah:
            bear_score += 25
            bear_evidence.append(f"📊 Volume Profile: Overextended ABOVE VAH ({vah}) -> Premium mean-reversion targeting POC ({poc})")
        elif vp_pos == "AT_POC" and poc:
            bull_score += 10
            bear_score += 10
            bull_evidence.append(f"📊 Volume Profile: Testing Point of Control (POC: {poc}) — High volume balance anchor")

        # 0b. Inversion Fair Value Gaps (IFVG) & Balanced Price Ranges (BPR)
        active_retest = ifvgs.get("active_retest")
        if active_retest:
            if active_retest.get("type") == "BULLISH_INVERSION_FVG":
                bull_score += 30
                bull_evidence.append(f"🔄 {active_retest.get('description_en')}")
            elif active_retest.get("type") == "BEARISH_INVERSION_FVG":
                bear_score += 30
                bear_evidence.append(f"🔄 {active_retest.get('description_en')}")
            elif "BPR" in active_retest.get("description_en", ""):
                bull_score += 15
                bear_score += 15
                bull_evidence.append(f"🧲 {active_retest.get('description_en')}")

        # 1. Optimal Trade Entry (OTE 62% - 79% Fibonacci Sweet Spot)
        if ote.get("in_ote_zone"):
            if ote.get("impulse_direction") == "BULLISH":
                bull_score += 35
                bull_evidence.append(
                    f"🎯 Price is inside ICT Bullish OTE Zone (Fib 62%-79%) at {curr_price} with 0.705 sweet spot at {ote.get('fib_705_sweet_spot')}"
                )
            elif ote.get("impulse_direction") == "BEARISH":
                bear_score += 35
                bear_evidence.append(
                    f"🎯 Price is inside ICT Bearish OTE Zone (Fib 62%-79%) at {curr_price} with 0.705 sweet spot at {ote.get('fib_705_sweet_spot')}"
                )

        # 2. Breaker Blocks (Broken Order Blocks Flipping Polarity)
        for brk in breakers:
            if brk.get("type") == "BULLISH_BREAKER":
                bull_score += 25
                bull_evidence.append(f"🧱 Retesting Bullish Breaker Support at {brk['low']} - {brk['high']}")
            elif brk.get("type") == "BEARISH_BREAKER":
                bear_score += 25
                bear_evidence.append(f"🧱 Retesting Bearish Breaker Resistance at {brk['low']} - {brk['high']}")

        # 3. AMD / Power of 3 & Judas Swing Traps
        judas = amd.get("judas_swing")
        if judas:
            if judas["type"] == "BULLISH_JUDAS_SWING":
                bull_score += 30
                bull_evidence.append(f"⚡ {judas['details']}")
            elif judas["type"] == "BEARISH_JUDAS_SWING":
                bear_score += 30
                bear_evidence.append(f"⚡ {judas['details']}")

        # 4. Liquidity sweeps (BSL / SSL)
        for sw in sweeps:
            if sw["type"] == "SELL_SIDE_LIQUIDITY_SWEEP":
                bull_score += 30
                bull_evidence.append(f"💧 SSL Swept at {sw['swept_level']} with strong rejection wick (potential accumulation)")
            elif sw["type"] == "BUY_SIDE_LIQUIDITY_SWEEP":
                bear_score += 30
                bear_evidence.append(f"💧 BSL Swept at {sw['swept_level']} with sharp rejection (potential distribution)")

        # 5. Structure Breaks (BOS / CHOCH)
        if choch:
            if choch["type"] == "BULLISH_CHOCH":
                bull_score += 25
                bull_evidence.append(f"🔄 Bullish Change of Character (CHOCH) above {choch['level']}")
            elif choch["type"] == "BEARISH_CHOCH":
                bear_score += 25
                bear_evidence.append(f"🔄 Bearish Change of Character (CHOCH) below {choch['level']}")
        elif bos:
            if bos["type"] == "BULLISH_BOS":
                bull_score += 20
                bull_evidence.append(f"📈 Bullish Break of Structure (BOS) continuing above {bos['level']}")
            elif bos["type"] == "BEARISH_BOS":
                bear_score += 20
                bear_evidence.append(f"📉 Bearish Break of Structure (BOS) continuing below {bos['level']}")

        # 6. Fair Value Gaps (FVG)
        for f in fvgs:
            if f["type"] == "BULLISH_FVG" and curr_price >= f["bottom"]:
                bull_score += 15
                bull_evidence.append(f"🕳️ Unmitigated Bullish FVG active between {f['bottom']} and {f['top']}")
            elif f["type"] == "BEARISH_FVG" and curr_price <= f["top"]:
                bear_score += 15
                bear_evidence.append(f"🕳️ Unmitigated Bearish FVG active between {f['bottom']} and {f['top']}")

        # 7. Premium / Discount Pricing
        current_zone = prem_disc.get("current_zone", "EQUILIBRIUM")
        if current_zone == "DISCOUNT":
            bull_score += 15
            bull_evidence.append(f"Price is in DISCOUNT zone ({prem_disc.get('position_percent')}%), favorable for Longs")
        elif current_zone == "PREMIUM":
            bear_score += 15
            bear_evidence.append(f"Price is in PREMIUM zone ({prem_disc.get('position_percent')}%), favorable for Shorts")

        # 8. ICT Killzones & DST-Aware Silver Bullet Windows (London, NY AM, NY PM)
        sb_timing = killzones.get("silver_bullet_details", {})
        if killzones.get("is_silver_bullet"):
            bull_score += 20
            bear_score += 20
            win_name = sb_timing.get("active_window_name") or "ICT Silver Bullet"
            win_ny = sb_timing.get("active_ny_window") or "NY Window"
            win_kh = sb_timing.get("active_kh_window") or ""
            session_note = f"⚡ SILVER BULLET ACTIVE: {win_name} ({win_ny} | {win_kh}) — Institutional FVG focus."
        elif killzones.get("active_killzones"):
            bull_score += 10
            bear_score += 10
            session_note = f"🟢 Active Killzone: {', '.join(killzones.get('active_killzones'))}."
        else:
            session_note = f"⚪ Standby. Next: {killzones.get('next_killzone', 'Interbank Range')}"

        # 9. Correlated Asset SMT Divergence & Silver Bullet Structural Setup
        if smt_info.get("detected"):
            if smt_info.get("direction") == "BULLISH":
                bull_score += 24
                bull_evidence.append(f"🧲 BULLISH SMT Divergence vs {smt_info.get('peer_symbol')}: {smt_info.get('summary_en')}")
            elif smt_info.get("direction") == "BEARISH":
                bear_score += 24
                bear_evidence.append(f"🧲 BEARISH SMT Divergence vs {smt_info.get('peer_symbol')}: {smt_info.get('summary_en')}")

        if sb_setup.get("setup_formed"):
            sb_pts = 22 if sb_setup.get("setup_ready") else 12
            if sb_setup.get("direction") == "BULLISH":
                bull_score += sb_pts
                bull_evidence.append(f"🔫 {sb_setup.get('summary_en')}")
            elif sb_setup.get("direction") == "BEARISH":
                bear_score += sb_pts
                bear_evidence.append(f"🔫 {sb_setup.get('summary_en')}")

        if unicorn_hit:
            if smt_info.get("direction") == "BULLISH":
                bull_score += 14
                bull_evidence.append(f"💎 A+ UNICORN CONFLUENCE: Bullish SMT vs {smt_info.get('peer_symbol')} aligned with Silver Bullet Displacement FVG.")
            elif smt_info.get("direction") == "BEARISH":
                bear_score += 14
                bear_evidence.append(f"💎 A+ UNICORN CONFLUENCE: Bearish SMT vs {smt_info.get('peer_symbol')} aligned with Silver Bullet Displacement FVG.")

        # Decision Matrix - Enhanced to actively identify ICT/SMC institutional order flow
        if (bull_score >= 35 and bull_score >= bear_score) or (bull_score > bear_score and bull_score >= 25):
            bias = "BULLISH"
            confidence = max(55, min(92, bull_score))
            setup_eligible = True
            evidence = bull_evidence or ["Bullish score threshold passed; no specific structural evidence was recorded."]
            entry = curr_price
            candidate_sl = ote.get("fib_786") if (ote.get("impulse_direction") == "BULLISH" and ote.get("fib_786") is not None and ote.get("fib_786") < curr_price) else prem_disc.get("range_low")
            if candidate_sl is not None and candidate_sl < curr_price:
                sl = round(candidate_sl, 4)
                sl_dist = curr_price - sl
                tp1 = round(curr_price + (sl_dist * 2.2), 4)
                tp2 = round(curr_price + (sl_dist * 3.5), 4)
                invalidation = f"Close below measured OTE/discount support at {sl}"
                rationale = "Bullish technical structure score passed using chart-derived OTE, liquidity, or FVG signals."
            else:
                sl = tp1 = tp2 = None
                setup_eligible = False
                invalidation = "No valid measured bullish invalidation level is available."
                rationale = "Bullish structure score passed, but no valid structural stop level is available."
        elif (bear_score >= 35 and bear_score > bull_score) or (bear_score > bull_score and bear_score >= 25):
            bias = "BEARISH"
            confidence = max(55, min(92, bear_score))
            setup_eligible = True
            evidence = bear_evidence or ["Bearish score threshold passed; no specific structural evidence was recorded."]
            entry = curr_price
            candidate_sl = ote.get("fib_786") if (ote.get("impulse_direction") == "BEARISH" and ote.get("fib_786") is not None and ote.get("fib_786") > curr_price) else prem_disc.get("range_high")
            if candidate_sl is not None and candidate_sl > curr_price:
                sl = round(candidate_sl, 4)
                sl_dist = sl - curr_price
                tp1 = round(curr_price - (sl_dist * 2.2), 4)
                tp2 = round(curr_price - (sl_dist * 3.5), 4)
                invalidation = f"Close above measured OTE/premium resistance at {sl}"
                rationale = "Bearish technical structure score passed using chart-derived OTE, liquidity, or FVG signals."
            else:
                sl = tp1 = tp2 = None
                setup_eligible = False
                invalidation = "No valid measured bearish invalidation level is available."
                rationale = "Bearish structure score passed, but no valid structural stop level is available."
        else:
            # Premium/discount location alone is not enough evidence to infer direction.
            bias = "NEUTRAL"
            confidence = 0
            setup_eligible = False
            evidence = bull_evidence + bear_evidence
            entry = curr_price
            sl = tp1 = tp2 = None
            invalidation = "No directional structure passed the ICT/SMC score threshold."
            rationale = f"ICT/SMC evidence is mixed or insufficient for direction (bull {bull_score}, bear {bear_score})."

        return {
            "agent_id": self.AGENT_ID,
            "agent_name": self.AGENT_NAME,
            "bias": bias,
            "confidence": confidence,
            "setup_eligible": setup_eligible,
            "evidence": evidence,
            "key_price_zones": {
                "current_price": curr_price,
                "setup_timeframe": setup_timeframe,
                "dealing_range_high": prem_disc.get("range_high"),
                "dealing_range_low": prem_disc.get("range_low"),
                "equilibrium_50pct": prem_disc.get("equilibrium"),
                "current_zone": current_zone,
                "suggested_entry": entry,
                "suggested_stop_loss": sl,
                "take_profit_1": tp1,
                "take_profit_2": tp2,
                "ote_sweet_spot": ote.get("fib_705_sweet_spot"),
                "in_ote_zone": ote.get("in_ote_zone", False),
                "unmitigated_fvgs": fvgs,
                "recent_order_blocks": obs,
                "breaker_blocks": breakers,
                "killzone_status": killzones.get("current_label"),
                "is_silver_bullet": killzones.get("is_silver_bullet", False),
                "smt_divergence": smt_info,
                "silver_bullet_setup": sb_setup,
                "unicorn_confluence": unicorn_hit,
                "volume_profile": {
                    "poc": vol_profile.get("poc"),
                    "vah": vol_profile.get("vah"),
                    "val": vol_profile.get("val"),
                    "current_position": vol_profile.get("current_position"),
                    "summary_en": vol_profile.get("summary_en"),
                    "summary_kh": vol_profile.get("summary_kh"),
                    "profile_bars": vol_profile.get("profile_bars", [])
                },
                "inversion_fvgs": ifvgs.get("inversion_fvgs", []),
                "balanced_price_ranges": ifvgs.get("balanced_price_ranges", [])
            },
            "session_context": session_note,
            "invalidation_level": invalidation,
            "methodology_disclaimer": "Analysis derived strictly from price chart geometry; no actual order-book or institutional intent is claimed.",
            "rationale": rationale
        }

ict_smc_analyst_agent = IctSmcAnalystAgent()
