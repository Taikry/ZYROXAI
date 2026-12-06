"""
TAIKRY AI MARKET INTELLIGENCE — Execution Simulation Agent (Agent 16)
=====================================================================
Calculates real-world execution friction:
- Spread cost modeling (bid/ask gap)
- Round-turn commission ($7.00 per standard lot = $0.07 per oz on Gold)
- Dynamic slippage estimates based on volatility and spread expansion
- Net effective R:R and break-even slippage tolerance
"""
import logging
from typing import Dict, Any, List, Optional
from taikry.config import (
    get_symbol_config,
    is_crypto_symbol,
    get_price_decimals,
    compute_commission_per_unit,
)

logger = logging.getLogger("taikry.agents.execution_simulation")

COMMISSION_PER_STANDARD_LOT = 7.00  # $7 per 100 oz = $0.07/oz

class ExecutionSimulationAgent:
    """Accurately calculates execution friction, slippage, and effective risk-reward."""

    def __init__(self):
        self.agent_id = "execution_simulation_agent"
        self.name = "Agent 16: Execution Simulation Agent"

    def simulate_execution(
        self,
        symbol: str,
        direction: str,
        entry_price: float,
        stop_loss: float,
        take_profit_1: float,
        current_spread_points: float = 0.25,
        volatility_state: str = "NORMAL_LIQUIDITY",
        commission_per_unit: Optional[float] = None,
        min_viable_rr: Optional[float] = None,
        take_profit_2: Optional[float] = None,
        take_profit_3: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Simulates the execution friction on entry and exit.
        """
        dir_upper = direction.upper()
        # Convert pip-scaled or bps-scaled friction into the instrument's quoted price units.
        symbol_cfg = get_symbol_config(symbol)
        crypto_mode = is_crypto_symbol(symbol)
        dec = max(2, get_price_decimals(symbol, entry_price))
        try:
            pip_value = max(0.000001, float(symbol_cfg.get("pip_value", 0.10)))
        except (TypeError, ValueError):
            pip_value = 0.10

        # Slippage estimate based on volatility regime (bps of price for Crypto, pips for FX/Gold)
        if crypto_mode and entry_price > 0:
            if volatility_state == "HIGH_VOLATILITY_EXPANSION":
                est_slippage_points = 0.0005 * entry_price
            elif volatility_state == "SQUEEZE_COMPRESSION":
                est_slippage_points = 0.0001 * entry_price
            else:
                est_slippage_points = 0.00015 * entry_price
        else:
            if volatility_state == "HIGH_VOLATILITY_EXPANSION":
                est_slippage_points = 3.5 * pip_value
            elif volatility_state == "SQUEEZE_COMPRESSION":
                est_slippage_points = 1.0 * pip_value
            else:
                est_slippage_points = 1.5 * pip_value

        spread_cost = max(0.0, float(current_spread_points or 0.0))
        if commission_per_unit is None:
            comm_per_unit = compute_commission_per_unit(symbol, entry_price=entry_price)
        else:
            try:
                comm_per_unit = max(0.0, float(commission_per_unit))
            except (TypeError, ValueError):
                comm_per_unit = compute_commission_per_unit(symbol, entry_price=entry_price)

        total_friction_points = spread_cost + est_slippage_points + comm_per_unit

        # Calculate effective fill price
        if dir_upper in ("BUY", "LONG"):
            effective_entry = entry_price + (spread_cost / 2.0) + est_slippage_points
            gross_reward = take_profit_1 - entry_price
            gross_risk = entry_price - stop_loss
        else:
            effective_entry = entry_price - (spread_cost / 2.0) - est_slippage_points
            gross_reward = entry_price - take_profit_1
            gross_risk = stop_loss - entry_price

        net_reward = max(0.0, gross_reward - total_friction_points)
        net_risk = gross_risk + total_friction_points
        net_rr = round(net_reward / net_risk, 2) if net_risk > 0 else 0.0
        gross_rr = (gross_reward / gross_risk) if gross_risk > 0 else 0.0

        tp2_net_rr = None
        if take_profit_2 is not None and gross_risk > 0:
            tp2_gross = (take_profit_2 - entry_price) if dir_upper in ("BUY", "LONG") else (entry_price - take_profit_2)
            tp2_net_rr = round(max(0.0, tp2_gross - total_friction_points) / net_risk, 2) if net_risk > 0 else 0.0

        tp3_net_rr = None
        if take_profit_3 is not None and gross_risk > 0:
            tp3_gross = (take_profit_3 - entry_price) if dir_upper in ("BUY", "LONG") else (entry_price - take_profit_3)
            tp3_net_rr = round(max(0.0, tp3_gross - total_friction_points) / net_risk, 2) if net_risk > 0 else 0.0

        min_net_floor = max(0.85, round(float(min_viable_rr) * 0.85, 2)) if min_viable_rr is not None else 0.85
        is_viable = gross_reward > total_friction_points and net_rr >= min_net_floor

        unit_label = "coin" if crypto_mode else ("oz" if "XAU" in str(symbol).upper() else "unit")
        evidence: List[str] = [
            f"Nominal Entry: {entry_price:.{dec}f} -> Net Effective Fill: {effective_entry:.{dec}f} (friction: {total_friction_points:.{dec}f} pts).",
            f"Spread Cost: {spread_cost:.{dec}f} pts | Commission: ${comm_per_unit:.{dec}f}/{unit_label} | Est. Slippage: {est_slippage_points:.{dec}f} pts.",
            f"Gross TP1 R:R: {gross_rr:.2f}:1 -> Net Post-Friction R:R: {net_rr:.2f}:1 (min viable {min_net_floor:.2f}:1)."
        ]

        return {
            "agent_id": self.agent_id,
            "agent_name": self.name,
            "nominal_entry": entry_price,
            "effective_fill_price": round(effective_entry, dec),
            "estimated_slippage_points": round(est_slippage_points, dec),
            "spread_points": spread_cost,
            "commission_per_unit": round(comm_per_unit, max(4, dec)),
            "total_friction_points": round(total_friction_points, dec),
            "net_risk_reward": net_rr,
            "net_risk_reward_tp2": tp2_net_rr,
            "net_risk_reward_tp3": tp3_net_rr,
            "min_viable_net_rr": min_net_floor,
            "is_execution_viable": is_viable,
            "evidence": evidence,
            "rationale": f"Effective fill calculated at {effective_entry:.{dec}f}; net post-friction R:R is {net_rr:.2f}."
        }

execution_simulation_agent = ExecutionSimulationAgent()

