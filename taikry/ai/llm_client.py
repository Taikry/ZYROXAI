"""
TAIKRY AI Real LLM Orchestrator
Integrated Frontier LLMs:
1. Anthropic Claude (Claude 3.7 Sonnet / Claude 3.5 Sonnet / Claude 3.5 Haiku / Opus)
2. OpenAI (o3-mini / o1 / o1-mini / GPT-4o / GPT-4o-mini)
3. Google Gemini (Gemini 2.5 Pro / 2.5 Flash / 2.0 Flash / 1.5 Pro)
4. DeepSeek (DeepSeek-V3 671B MoE / DeepSeek-R1 Reasoner)
5. Manus AI (Manus Agent API / Autonomous Multi-Step Reasoning)
"""
import datetime
import json
import logging
import re
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Dict, Any, Optional, List, Tuple

import requests

from taikry.config import (
    FREELLMAPI_ENABLED,
    FREELLMAPI_BASE_URL,
    FREELLMAPI_DEFAULT_MODEL,
    CLAUDE_API_KEY,
    CLAUDE_BASE_URL,
    CLAUDE_MODEL,
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    OPENAI_MODEL,
    ANYROUTER_API_KEY,
    GEMINI_API_KEY,
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    OPENROUTER_API_KEY,
    GROQ_API_KEY,
    MANUS_API_KEY,
    MANUS_API_URL,
    ORCAROUTER_API_KEY,
    ORCAROUTER_BASE_URL,
    ORCAROUTER_MODEL,
    AI_PROVIDER
)

logger = logging.getLogger("taikry.ai.llm_client")

# Institutional Multi-Agent Prompt with Global News & Khmer Analysis Mandate
LLM_SYSTEM_PROMPT = """You are the Institutional Lead Consensus Orchestrator for TAIKRY AI MARKET INTELLIGENCE PRO.
You summarize the analysis supplied in the request:
1. Technical Momentum Agent: Evaluates EMA 20/50/200 multi-timeframe alignment, RSI momentum/divergence, MACD expansion, ATR volatility.
2. Institutional SMC / ICT Agent: Analyzes Buy-side/Sell-side liquidity (BSL/SSL) sweeps, Fair Value Gaps (FVG), Optimal Trade Entry (OTE 61.8%-78.6%), Dealing Range (Premium vs Discount), and Killzone timing.
3. Macroeconomic & Global News Agent: Uses only the economic events, news, and US Dollar Index (DXY) evidence explicitly supplied in the request. Treasury yield data is not assumed to be available.
4. Risk & Capital Protection Guardian: Validates the configured minimum Risk-to-Reward ratio, configured per-trade risk cap, available news-calendar checks, and structural invalidation levels. Use risk values provided in context; never assume a default percentage or ratio.

CRITICAL INSTRUCTIONS:
1. Use only evidence included in the request. You do not have live market, calendar, news, DXY, or yield access unless a value is explicitly supplied.
2. Never invent agent calls, headlines, event schedules, prices, indicators, yields, or risk checks. Mark unavailable evidence as unavailable.
3. Provide a concise synthesis in BOTH English and Natural Khmer ("synthesis_summary_kh"). Do not claim that an event or macro factor caused a move unless the supplied evidence supports it.
4. The deterministic server-side risk validator is authoritative. Do not approve a trade from language-model reasoning alone.
5. If the context does not contain a current approved setup with verified levels, or if required evidence is missing or conflicting, action must be "HOLD" and levels must remain "LOCKED".

You must respond ONLY with a valid, parseable JSON object matching this exact schema:
{
  "smart_analysis": {
    "synthesis_summary_en": "<deep causal synthesis explaining WHY this market structure exists and news impact>",
    "synthesis_summary_kh": "<វិភាគមូលហេតុលម្អិតជាភាសាខ្មែរ ពន្យល់ពីហេតុផលបច្ចេកទេស រចនាសម្ព័ន្ធស្ថាប័ន និងឥទ្ធិពលព័ត៌មាន FOMC/PPI/CPI លើមាស និងរូបិយប័ណ្ណ>",
    "technical_causes": [
      "<specific technical causes, EMA alignment, RSI momentum, ATR volatility>"
    ],
    "smc_causes": [
      "<institutional ICT/SMC causes: liquidity sweeps, FVG, OTE 61.8%-78.6%, order blocks>"
    ],
    "macro_causes": [
      "<macroeconomic, global news & DXY causes: FOMC/PPI/CPI analysis, dollar trend, interest rates>"
    ],
    "risk_causes": [
      "<risk audit causes, configured R:R check, news-calendar status, capital protection rules>"
    ],
    "checklist": {
      "multi_agent_consensus": true,
      "institutional_liquidity_clear": true,
      "macro_dxy_aligned": true,
      "risk_reward_viable": true
    }
  },
  "trade_execution": {
    "action": "BUY" | "SELL" | "HOLD",
    "status": "APPROVED" | "REJECTED_LOCKED",
    "confidence": <integer 0-100>,
    "entry_price": <number or "LOCKED">,
    "stop_loss": <number or "LOCKED">,
    "take_profit_1": <number or "LOCKED">,
    "take_profit_2": <number or "LOCKED">,
    "risk_reward_ratio": <string, e.g. "1:2.0" or "LOCKED">,
    "invalidation_level": <number or string>
  }
}
"""

def _extract_json_from_response(raw_text: str) -> Optional[Dict[str, Any]]:
    """Robustly extracts JSON from raw LLM output even if surrounded by markdown fences."""
    if not raw_text or not raw_text.strip():
        return None

    cleaned = raw_text.strip()

    # Try direct parse
    try:
        return json.loads(cleaned)
    except Exception:
        pass

    # Match ```json ... ``` or ``` ... ```
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except Exception:
            pass

    # Match first '{' to last '}'
    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        try:
            return json.loads(cleaned[first_brace:last_brace + 1])
        except Exception:
            pass

    return None


def _build_llm_user_prompt(
    symbol_info: Dict[str, Any],
    timeframe: str,
    metrics: Dict[str, Any],
    user_prompt_override: Optional[str] = None,
) -> str:
    """Builds the standard analysis prompt or passes through an explicit chat prompt."""
    if user_prompt_override and str(user_prompt_override).strip():
        return str(user_prompt_override).strip()
    return f"""Asset: {symbol_info.get('name', 'Asset')} ({symbol_info.get('symbol', 'UNKNOWN')})
Category: {symbol_info.get('category', 'Trading')}
Timeframe: {timeframe}
Market Indicators, Macro News & Metrics:
{json.dumps(metrics, indent=2)}

Perform institutional multi-agent causal analysis first (English & Natural Khmer), incorporating global economic catalysts (FOMC, PPI, CPI, NFP), then output trade execution strictly in JSON.
"""


def _format_price_for_symbol(val: Optional[float], symbol: str = "XAUUSD") -> str:
    """Formats prices with symbol-appropriate precision without prefixing FX quotes with '$'."""
    if val is None:
        return "N/A"
    try:
        num = float(val)
    except (TypeError, ValueError):
        return "N/A"
    sym = str(symbol or "").upper().replace("/", "").replace("-", "")
    is_jpy = "JPY" in sym
    fx_bases = ("EUR", "GBP", "AUD", "NZD", "CHF", "CAD", "JPY")
    fx_usd_pairs = ("USDJPY", "USDCAD", "USDCHF", "USDCNH", "USDSGD", "USDHKD", "USDMXN", "USDZAR", "USDSEK", "USDNOK")
    is_fx = (
        any(sym.startswith(b) for b in fx_bases)
        or sym in fx_usd_pairs
    ) and not (sym.endswith("USDT") or sym.endswith("USDC")) and not any(
        k in sym for k in ("XAU", "XAG", "BTC", "ETH", "SOL")
    )
    if is_jpy:
        decimals = 3
    elif is_fx or abs(num) < 10:
        decimals = 5 if abs(num) < 20 else 4
    else:
        decimals = 2
    formatted = f"{num:,.{decimals}f}"
    return formatted if is_fx else f"${formatted}"


def call_claude(
    symbol_info: Dict[str, Any],
    timeframe: str,
    metrics: Dict[str, Any],
    timeout: int = 35,
    user_prompt_override: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Calls Anthropic Claude API with latest Frontier models:
    - Claude 3.7 Sonnet (claude-3-7-sonnet-20250219)
    - Claude 3.5 Sonnet (claude-3-5-sonnet-latest / claude-3-5-sonnet-20241022)
    - Claude 3.5 Haiku (claude-3-5-haiku-latest)
    - Claude 3 Opus
    """
    user_prompt = _build_llm_user_prompt(symbol_info, timeframe, metrics, user_prompt_override)

    if not CLAUDE_API_KEY:
        # Fallback to OpenRouter or AnyRouter if available
        if OPENROUTER_API_KEY:
            try:
                t0 = time.time()
                resp = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": "anthropic/claude-3.5-sonnet",
                        "messages": [
                            {"role": "system", "content": LLM_SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt}
                        ],
                        "response_format": {"type": "json_object"},
                        "temperature": 0.2
                    },
                    timeout=timeout
                )
                if resp.status_code == 200:
                    raw_text = resp.json()["choices"][0]["message"]["content"]
                    parsed = _extract_json_from_response(raw_text)
                    if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                        lat = int((time.time() - t0) * 1000)
                        parsed["_llm_meta"] = {"provider": "claude (via openrouter)", "model": "anthropic/claude-3.5-sonnet", "latency_ms": lat, "status": "SUCCESS"}
                        return parsed
            except Exception as e:
                logger.warning(f"Claude via OpenRouter notice: {e}")
        from taikry.config import ANYROUTER_API_KEY
        if ANYROUTER_API_KEY:
            try:
                from taikry.ai.anyrouter_client import anyrouter_client
                res = anyrouter_client.generate_chat_completion(
                    messages=[{"role": "system", "content": LLM_SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
                    model="anyrouter/free",
                    response_format={"type": "json_object"},
                    timeout=timeout,
                )
                parsed = _extract_json_from_response(res.get("content", ""))
                if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                    parsed["_llm_meta"] = {
                        "provider": "claude (via anyrouter)",
                        "model": res.get("model_used") or res.get("model", "anyrouter/free"),
                        "latency_ms": res.get("latency_ms", 1500),
                        "status": "SUCCESS",
                    }
                    return parsed
            except Exception as e:
                logger.warning(f"Claude via AnyRouter notice: {e}")
        return None

    models = []
    if CLAUDE_MODEL:
        models.append(CLAUDE_MODEL)
    for m in [
        "claude-opus-5-5",
        "claude-sonnet-5-5",
        "claude-opus-5",
        "claude-sonnet-5",
        "claude-opus-4-8",
        "claude-opus-4-7",
        "claude-opus-4-6",
        "claude-3-7-sonnet-20250219",
        "claude-3-5-sonnet-latest",
        "claude-3-5-sonnet-20241022",
        "claude-3-5-haiku-latest",
        "claude-3-opus-latest"
    ]:
        if m not in models:
            models.append(m)

    base_endpoint = (CLAUDE_BASE_URL or "https://api.anthropic.com/v1").rstrip("/")
    if base_endpoint.endswith("/v1"):
        url = f"{base_endpoint}/messages"
    else:
        url = f"{base_endpoint}/v1/messages"

    headers = {
        "x-api-key": CLAUDE_API_KEY,
        "Authorization": f"Bearer {CLAUDE_API_KEY}",
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }

    for model in models:
        payload = {
            "model": model,
            "max_tokens": 2000,
            "system": LLM_SYSTEM_PROMPT,
            "messages": [
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.2
        }
        try:
            t0 = time.time()
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code == 200:
                res_data = resp.json()
                text_content = ""
                for part in res_data.get("content", []):
                    if part.get("type") == "text":
                        text_content += part.get("text", "")
                parsed = _extract_json_from_response(text_content)
                if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                    latency = int((time.time() - t0) * 1000)
                    parsed["_llm_meta"] = {
                        "provider": "claude",
                        "model": model,
                        "latency_ms": latency,
                        "status": "SUCCESS"
                    }
                    return parsed
            elif resp.status_code in [401, 403]:
                logger.warning(f"Claude API key unauthorized ({resp.status_code}). Skipping Claude models.")
                break
            else:
                logger.warning(f"Claude API ({model}) returned HTTP {resp.status_code}: {resp.text[:120]}")
        except Exception as e:
            logger.warning(f"Claude API ({model}) error: {e}")
            break

    return None


def call_openai(
    symbol_info: Dict[str, Any],
    timeframe: str,
    metrics: Dict[str, Any],
    timeout: int = 35,
    user_prompt_override: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Calls OpenAI API with latest Frontier models:
    - o3-mini (reasoning frontier)
    - o1 / o1-mini
    - GPT-4o
    - GPT-4o-mini
    - GPT-4-turbo
    """
    user_prompt = _build_llm_user_prompt(symbol_info, timeframe, metrics, user_prompt_override)

    if not OPENAI_API_KEY:
        # Fallback to OpenRouter or AnyRouter if available
        if OPENROUTER_API_KEY:
            try:
                t0 = time.time()
                resp = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": "openai/gpt-4o",
                        "messages": [
                            {"role": "system", "content": LLM_SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt}
                        ],
                        "response_format": {"type": "json_object"},
                        "temperature": 0.2
                    },
                    timeout=timeout
                )
                if resp.status_code == 200:
                    raw_text = resp.json()["choices"][0]["message"]["content"]
                    parsed = _extract_json_from_response(raw_text)
                    if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                        lat = int((time.time() - t0) * 1000)
                        parsed["_llm_meta"] = {"provider": "openai (via openrouter)", "model": "openai/gpt-4o", "latency_ms": lat, "status": "SUCCESS"}
                        return parsed
            except Exception as e:
                logger.warning(f"OpenAI via OpenRouter notice: {e}")
        from taikry.config import ANYROUTER_API_KEY
        if ANYROUTER_API_KEY:
            try:
                from taikry.ai.anyrouter_client import anyrouter_client
                res = anyrouter_client.generate_chat_completion(
                    messages=[{"role": "system", "content": LLM_SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
                    model="anyrouter/free",
                    response_format={"type": "json_object"},
                    timeout=timeout,
                )
                parsed = _extract_json_from_response(res.get("content", ""))
                if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                    parsed["_llm_meta"] = {
                        "provider": "openai (via anyrouter)",
                        "model": res.get("model_used") or res.get("model", "anyrouter/free"),
                        "latency_ms": res.get("latency_ms", 1500),
                        "status": "SUCCESS",
                    }
                    return parsed
            except Exception as e:
                logger.warning(f"OpenAI via AnyRouter notice: {e}")
        return None

    # Priority models (supports TryAI, official OpenAI, and frontier relays)
    models = []
    if OPENAI_MODEL:
        models.append(OPENAI_MODEL)
    for m in ["gpt-5.6-sol", "gpt-6-sol", "gpt-6.1-sol", "gpt-5.6-terra", "gpt-5.6-luna", "gpt-6-astra", "gpt-6-luna", "gpt-4o", "gpt-4o-mini", "o3-mini", "o1", "o1-mini", "gpt-4-turbo"]:
        if m not in models:
            models.append(m)

    base_endpoint = (OPENAI_BASE_URL or "https://api.openai.com/v1").rstrip("/")
    if base_endpoint.endswith("/v1"):
        url = f"{base_endpoint}/chat/completions"
    else:
        url = f"{base_endpoint}/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    }

    for model in models:
        # Check if model is reasoning model (o1, o3-mini) which doesn't support custom temperature or system role in standard format
        is_reasoning_model = model.startswith("o1") or model.startswith("o3")

        if is_reasoning_model:
            payload = {
                "model": model,
                "messages": [
                    {"role": "user", "content": f"{LLM_SYSTEM_PROMPT}\n\n{user_prompt}"}
                ],
                "response_format": {"type": "json_object"}
            }
        else:
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": LLM_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.2
            }

        try:
            t0 = time.time()
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code == 200:
                res_data = resp.json()
                raw_text = res_data["choices"][0]["message"]["content"]
                parsed = _extract_json_from_response(raw_text)
                if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                    latency = int((time.time() - t0) * 1000)
                    parsed["_llm_meta"] = {
                        "provider": "openai",
                        "model": model,
                        "latency_ms": latency,
                        "status": "SUCCESS"
                    }
                    return parsed
            elif resp.status_code in [401, 403]:
                logger.warning(f"OpenAI API key unauthorized ({resp.status_code}). Skipping OpenAI models.")
                break
            else:
                logger.warning(f"OpenAI API ({model}) returned HTTP {resp.status_code}: {resp.text[:120]}")
        except Exception as e:
            logger.warning(f"OpenAI API ({model}) error: {e}")
            break

    return None


def call_gemini(symbol_info: Dict[str, Any], timeframe: str, metrics: Dict[str, Any], timeout: int = 35) -> Optional[Dict[str, Any]]:
    """
    Calls Google Gemini API with latest Frontier models:
    - Gemini 2.5 Pro
    - Gemini 2.5 Flash
    - Gemini 2.0 Flash
    - Gemini 1.5 Pro
    - Gemini 1.5 Flash
    """
    if not GEMINI_API_KEY:
        return None

    models = [
        "gemini-3-flash-preview",
        "gemini-flash-latest",
        "gemini-pro-latest",
        "gemini-2.5-flash",
        "gemini-1.5-flash"
    ]
    user_prompt = f"""Asset: {symbol_info.get('name', 'Asset')} ({symbol_info.get('symbol', 'UNKNOWN')})
Category: {symbol_info.get('category', 'Trading')}
Timeframe: {timeframe}
Market Indicators, Macro News & Metrics:
{json.dumps(metrics, indent=2)}

Perform institutional multi-agent causal analysis first (English & Natural Khmer), incorporating global economic catalysts (FOMC, PPI, CPI, NFP), then output trade execution strictly in JSON.
"""

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": LLM_SYSTEM_PROMPT + "\n\n" + user_prompt}]
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.2
            }
        }
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        try:
            t0 = time.time()
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code == 200:
                res_data = resp.json()
                raw_text = res_data["candidates"][0]["content"]["parts"][0]["text"]
                parsed = _extract_json_from_response(raw_text)
                if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                    latency = int((time.time() - t0) * 1000)
                    parsed["_llm_meta"] = {
                        "provider": "gemini",
                        "model": model,
                        "latency_ms": latency,
                        "status": "SUCCESS"
                    }
                    return parsed
            elif resp.status_code in [400, 401, 403]:
                logger.warning(f"Gemini API returned {resp.status_code}. Key or access restricted.")
                break
            else:
                logger.warning(f"Gemini API ({model}) returned HTTP {resp.status_code}: {resp.text[:120]}")
        except Exception as e:
            logger.warning(f"Gemini API ({model}) error: {e}")
            break

    return None


def call_groq(symbol_info: Dict[str, Any], timeframe: str, metrics: Dict[str, Any], timeout: int = 5) -> Optional[Dict[str, Any]]:
    """
    Calls Groq Cloud API (Ultra-High Speed LPU Inference):
    - openai/gpt-oss-120b
    - qwen/qwen3.8-27b
    - openai/gpt-oss-20b
    - llama-3.3-70b-versatile
    """
    if not GROQ_API_KEY:
        return None

    models = [
        "openai/gpt-oss-120b",
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-20b",
        "llama-3.3-70b-versatile",
        "deepseek-r1-distill-llama-70b"
    ]
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }

    user_prompt = f"""Asset: {symbol_info.get('name', 'Asset')} ({symbol_info.get('symbol', 'UNKNOWN')})
Category: {symbol_info.get('category', 'Trading')}
Timeframe: {timeframe}
Market Indicators, Macro News & Metrics:
{json.dumps(metrics, indent=2)}

Perform institutional multi-agent causal analysis first (English & Natural Khmer), incorporating global economic catalysts (FOMC, PPI, CPI, NFP), then output trade execution strictly in JSON.
"""

    for model in models:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": LLM_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2
        }
        try:
            t0 = time.time()
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code == 200:
                res_data = resp.json()
                raw_text = res_data["choices"][0]["message"]["content"]
                parsed = _extract_json_from_response(raw_text)
                if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                    latency = int((time.time() - t0) * 1000)
                    parsed["_llm_meta"] = {
                        "provider": "groq",
                        "model": model,
                        "latency_ms": latency,
                        "status": "SUCCESS"
                    }
                    return parsed
            elif resp.status_code in [401, 403]:
                logger.warning(f"Groq API key unauthorized ({resp.status_code}).")
                break
        except Exception as e:
            logger.warning(f"Groq API ({model}) error: {e}")
            break

    return None


def call_deepseek(
    symbol_info: Dict[str, Any],
    timeframe: str,
    metrics: Dict[str, Any],
    timeout: int = 35,
    user_prompt_override: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Calls DeepSeek API with Frontier reasoning and chat models:
    - meta-llama/llama-3.3-70b-instruct
    - deepseek-reasoner (DeepSeek-R1)
    - deepseek-chat (DeepSeek-V3 671B MoE)
    Supports direct DeepSeek API, or OpenRouter Free/Paid Tier.
    """
    api_key = DEEPSEEK_API_KEY or OPENROUTER_API_KEY
    if not api_key:
        return None

    if DEEPSEEK_API_KEY:
        base = (DEEPSEEK_BASE_URL or "https://api.deepseek.com").rstrip("/")
        if base.endswith("/chat/completions"):
            url = base
        else:
            url = f"{base}/chat/completions"

        models = []
        if DEEPSEEK_MODEL:
            models.append(DEEPSEEK_MODEL)
        for m in ["deepseek/deepseek-v4-pro-0813", "deepseek-reasoner", "deepseek-chat"]:
            if m not in models:
                models.append(m)
    else:
        url = "https://openrouter.ai/api/v1/chat/completions"
        models = [
            "meta-llama/llama-3.3-70b-instruct",
            "deepseek/deepseek-chat",
            "deepseek/deepseek-r1:free"
        ]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    user_prompt = _build_llm_user_prompt(symbol_info, timeframe, metrics, user_prompt_override)

    for model in models:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": LLM_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2
        }
        try:
            t0 = time.time()
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code == 200:
                res_data = resp.json()
                raw_text = res_data["choices"][0]["message"]["content"]
                parsed = _extract_json_from_response(raw_text)
                if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                    latency = int((time.time() - t0) * 1000)
                    parsed["_llm_meta"] = {
                        "provider": "deepseek",
                        "model": model,
                        "latency_ms": latency,
                        "status": "SUCCESS"
                    }
                    return parsed
            elif resp.status_code == 402:
                logger.warning(f"DeepSeek ({model}) insufficient quota / payment required (HTTP 402): {resp.text[:120]}")
                continue
            elif resp.status_code in [401, 403]:
                logger.warning(f"DeepSeek API key unauthorized ({resp.status_code}). Skipping DeepSeek models.")
                break
            else:
                logger.warning(f"DeepSeek API ({model}) returned HTTP {resp.status_code}: {resp.text[:120]}")
        except Exception as e:
            logger.warning(f"DeepSeek API ({model}) error: {e}")
            break

    return None


def call_manus(
    symbol_info: Dict[str, Any],
    timeframe: str,
    metrics: Dict[str, Any],
    timeout: int = 35,
    user_prompt_override: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Calls Manus AI Agent API (manus.ai / manus.im).
    Supports task-based agent endpoints and OpenAI-compatible inference completions.
    """
    if not MANUS_API_KEY:
        return None

    base_url = MANUS_API_URL.rstrip("/")
    chat_url = f"{base_url}/chat/completions"
    tasks_url = f"{base_url}/tasks"

    headers = {
        "Authorization": f"Bearer {MANUS_API_KEY}",
        "Content-Type": "application/json"
    }

    user_prompt = _build_llm_user_prompt(symbol_info, timeframe, metrics, user_prompt_override)

    # 1. Attempt chat endpoint first
    try:
        t0 = time.time()
        payload = {
            "model": "manus-agent-pro",
            "messages": [
                {"role": "system", "content": LLM_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.2
        }
        resp = requests.post(chat_url, headers=headers, json=payload, timeout=timeout)
        if resp.status_code == 200:
            res_data = resp.json()
            raw_text = res_data.get("choices", [{}])[0].get("message", {}).get("content", "")
            parsed = _extract_json_from_response(raw_text)
            if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                latency = int((time.time() - t0) * 1000)
                parsed["_llm_meta"] = {
                    "provider": "manus",
                    "model": "manus-agent-pro",
                    "latency_ms": latency,
                    "status": "SUCCESS"
                }
                return parsed
    except Exception as e:
        logger.warning(f"Manus AI chat endpoint failed: {e}")

    # 2. Attempt task planning endpoint
    try:
        t0 = time.time()
        payload = {
            "task": f"Synthesize institutional multi-agent market intelligence for {symbol_info.get('symbol')}. Produce JSON output matching schema.",
            "context": {
                "system_prompt": LLM_SYSTEM_PROMPT,
                "user_prompt": user_prompt,
                "metrics": metrics
            }
        }
        resp = requests.post(tasks_url, headers=headers, json=payload, timeout=timeout)
        if resp.status_code in [200, 201]:
            res_data = resp.json()
            output = res_data.get("output") or res_data.get("result") or json.dumps(res_data)
            parsed = _extract_json_from_response(str(output))
            if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                latency = int((time.time() - t0) * 1000)
                parsed["_llm_meta"] = {
                    "provider": "manus",
                    "model": "manus-task-agent",
                    "latency_ms": latency,
                    "status": "SUCCESS"
                }
                return parsed
    except Exception as e:
        logger.warning(f"Manus AI task endpoint failed: {e}")

    return None



def call_orcarouter(
    symbol_info: Dict[str, Any],
    timeframe: str,
    metrics: Dict[str, Any],
    model: Optional[str] = None,
    timeout: int = 35,
    user_prompt_override: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Calls OrcaRouter OpenAI-compatible API gateway (https://api.orcarouter.ai/v1)."""
    if not ORCAROUTER_API_KEY:
        return None

    url = f"{ORCAROUTER_BASE_URL.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {ORCAROUTER_API_KEY}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    user_prompt = _build_llm_user_prompt(symbol_info, timeframe, metrics, user_prompt_override)

    models_to_try = []
    if model:
        models_to_try.append(model)
    elif ORCAROUTER_MODEL:
        models_to_try.append(ORCAROUTER_MODEL)
    for m in ["deepseek/deepseek-v4-pro-0813", "orcarouter/auto", "orcarouter/free"]:
        if m not in models_to_try:
            models_to_try.append(m)

    for m in models_to_try:
        payload = {
            "model": m,
            "messages": [
                {"role": "system", "content": LLM_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2
        }

        try:
            t0 = time.time()
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code == 200:
                res_data = resp.json()
                raw_text = res_data["choices"][0]["message"]["content"]
                parsed = _extract_json_from_response(raw_text)
                if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                    latency = int((time.time() - t0) * 1000)
                    parsed["_llm_meta"] = {
                        "provider": "orcarouter",
                        "model": m,
                        "latency_ms": latency,
                        "status": "SUCCESS"
                    }
                    return parsed
            elif resp.status_code == 402:
                logger.warning(f"OrcaRouter ({m}) out of credits / payment required (HTTP 402): {resp.text[:120]}")
            elif resp.status_code == 403:
                logger.warning(f"OrcaRouter ({m}) model access denied (HTTP 403): {resp.text[:120]}")
            else:
                logger.warning(f"OrcaRouter ({m}) returned HTTP {resp.status_code}: {resp.text[:120]}")
        except Exception as e:
            logger.warning(f"OrcaRouter ({m}) error: {e}")

    return None


def call_freellmapi(
    symbol_info: Dict[str, Any],
    timeframe: str,
    metrics: Dict[str, Any],
    model: Optional[str] = None,
    timeout: int = 8,
    user_prompt_override: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Calls FreeLLMAPI: open-source free-tier proxy from GitHub (https://github.com/tashfeenahmed/freellmapi).
    Aggregates free tiers of DeepSeek R1, Llama 3.3 70B, Gemini 2.0 Flash, Qwen 2.5.
    """
    from taikry.ai.freellmapi_client import freellmapi_client
    target_model = model or freellmapi_client.default_model or "deepseek-r1"

    user_prompt = _build_llm_user_prompt(symbol_info, timeframe, metrics, user_prompt_override)
    messages = [
        {"role": "system", "content": LLM_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt}
    ]

    try:
        t0 = time.time()
        res = freellmapi_client.chat_completion(
            messages=messages,
            model=target_model,
            temperature=0.2,
            response_format={"type": "json_object"},
            timeout=timeout,
        )
        if res.get("success"):
            raw_text = res.get("content", "")
            parsed = _extract_json_from_response(raw_text)
            if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                lat = int((time.time() - t0) * 1000)
                parsed["_llm_meta"] = {
                    "provider": "freellmapi",
                    "model": res.get("model", target_model),
                    "latency_ms": lat,
                    "status": "SUCCESS"
                }
                return parsed
    except Exception as e:
        logger.warning(f"FreeLLMAPI call notice: {e}")

    return None



def call_anyrouter(
    symbol_info: Dict[str, Any],
    timeframe: str,
    metrics: Dict[str, Any],
    model: Optional[str] = None,
    timeout: int = 15,
    user_prompt_override: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Calls AnyRouter Gateway (OpenAI-compatible inference).
    Routes dynamically to anyrouter/free, anyrouter/auto, or assigned multi-agent roles.
    """
    from taikry.ai.anyrouter_client import anyrouter_client
    if not anyrouter_client.is_configured():
        return None

    target_model = model or anyrouter_client.resolve_model_for_role("orchestrator") or "anyrouter/free"

    user_prompt = _build_llm_user_prompt(symbol_info, timeframe, metrics, user_prompt_override)
    messages = [
        {"role": "system", "content": LLM_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt}
    ]

    try:
        t0 = time.time()
        res = anyrouter_client.generate_chat_completion(
            messages=messages,
            model=target_model,
            temperature=0.2,
            response_format={"type": "json_object"},
            timeout=timeout
        )
        raw_text = res.get("content", "")
        parsed = _extract_json_from_response(raw_text)
        if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
            lat = int((time.time() - t0) * 1000)
            parsed["_llm_meta"] = {
                "provider": "anyrouter",
                "model": res.get("model_used") or res.get("model", target_model),
                "latency_ms": lat,
                "status": "SUCCESS"
            }
            return parsed
    except Exception as e:
        logger.warning(f"AnyRouter call notice: {e}")

    return None

class LLMOrchestrator:
    """
    Lead Multi-LLM Orchestrator that unifies Frontier AI models:
    Claude 3.7/3.5, OpenAI o3/o1/GPT-4o, Gemini 2.5/2.0, DeepSeek V3/R1, and Manus AI.
    Features:
    - Configurable routing policy without code changes
    - Per-provider circuit breakers with automatic cooldown
    - Detailed model provenance recording (tracking attempted models, latencies, and fallback reasons)
    - Zero fabrication: returns None when models fail so deterministic Python analysis takes over cleanly
    """

    def __init__(self):
        self.routing_policy: Dict[str, Any] = {
            "prefer_local": True,
            "priority_order": ["anyrouter", "orcarouter", "groq", "gemini", "openrouter", "deepseek", "claude", "openai", "freellmapi", "manus"],
            "circuit_breaker_max_fails": 3,
            "circuit_breaker_cooldown_sec": 60.0
        }
        self.circuit_breakers: Dict[str, Dict[str, Any]] = {
            p: {"fails": 0, "last_fail": 0.0}
            for p in ["groq", "gemini", "deepseek", "openrouter", "claude", "openai", "manus", "freellmapi", "anyrouter", "orcarouter"]
        }

    def get_routing_policy(self) -> Dict[str, Any]:
        """Returns the active model routing configuration."""
        return dict(self.routing_policy)

    def update_routing_policy(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Updates model routing policy dynamically at runtime."""
        if "prefer_local" in updates:
            self.routing_policy["prefer_local"] = bool(updates["prefer_local"])
        if "priority_order" in updates and isinstance(updates["priority_order"], list):
            self.routing_policy["priority_order"] = [str(x).lower() for x in updates["priority_order"]]
        if "circuit_breaker_max_fails" in updates:
            self.routing_policy["circuit_breaker_max_fails"] = int(updates["circuit_breaker_max_fails"])
        if "circuit_breaker_cooldown_sec" in updates:
            self.routing_policy["circuit_breaker_cooldown_sec"] = float(updates["circuit_breaker_cooldown_sec"])
        return dict(self.routing_policy)

    def is_provider_available(self, provider: str) -> bool:
        """Checks if provider circuit breaker is closed or cooldown has expired."""
        cb = self.circuit_breakers.get(provider)
        if not cb:
            return True
        max_fails = self.routing_policy.get("circuit_breaker_max_fails", 3)
        cooldown = self.routing_policy.get("circuit_breaker_cooldown_sec", 60.0)
        if cb["fails"] >= max_fails:
            if (time.time() - cb["last_fail"]) < cooldown:
                return False
            # Cooldown expired: half-open probe allowed
            cb["fails"] = max_fails - 1
        return True

    def record_provider_result(self, provider: str, success: bool):
        """Records provider execution outcome for circuit breaking."""
        cb = self.circuit_breakers.setdefault(provider, {"fails": 0, "last_fail": 0.0})
        if success:
            cb["fails"] = 0
        else:
            cb["fails"] += 1
            cb["last_fail"] = time.time()

    def get_status(self) -> Dict[str, Any]:
        """Reports key configuration and circuit state without claiming a live provider ping."""
        def provider_status(provider: str, configured: bool) -> str:
            if not configured:
                return "NOT_CONFIGURED"
            if not self.is_provider_available(provider):
                return "CIRCUIT_BROKEN"
            return "CONFIGURED_NOT_PROBED"

        return {
            "groq": {
                "name": "Groq Cloud",
                "configured": bool(GROQ_API_KEY),
                "status": provider_status("groq", bool(GROQ_API_KEY)),
                "reachability": "NOT_PROBED",
                "tier": "Provider plan and usage limits apply",
                "frontier_models": ["deepseek-r1-distill-llama-70b", "llama-3.3-70b-versatile", "mixtral-8x7b-32768"]
            },
            "openrouter": {
                "name": "OpenRouter (Free Tier Models)",
                "configured": bool(OPENROUTER_API_KEY),
                "status": provider_status("openrouter", bool(OPENROUTER_API_KEY)),
                "reachability": "NOT_PROBED",
                "tier": "FREE",
                "frontier_models": ["deepseek/deepseek-r1:free", "meta-llama/llama-3.3-70b-instruct:free", "google/gemini-2.0-flash-exp:free"]
            },
            "gemini": {
                "name": "Google Gemini 2.0 / 1.5 Flash (Free Tier)",
                "configured": bool(GEMINI_API_KEY),
                "status": provider_status("gemini", bool(GEMINI_API_KEY)),
                "reachability": "NOT_PROBED",
                "tier": "FREE",
                "frontier_models": ["gemini-1.5-flash", "gemini-2.0-flash", "gemini-1.5-pro", "gemini-2.5-flash", "gemini-2.5-pro"]
            },
            "deepseek": {
                "name": "DeepSeek V3 / R1 Reasoner",
                "configured": bool(DEEPSEEK_API_KEY or OPENROUTER_API_KEY),
                "status": provider_status("deepseek", bool(DEEPSEEK_API_KEY or OPENROUTER_API_KEY)),
                "reachability": "NOT_PROBED",
                "tier": "FREE_WITH_OPENROUTER",
                "frontier_models": ["deepseek-r1", "deepseek-v3"]
            },
            "claude": {
                "name": "Anthropic Claude 3.7 / 3.5 Sonnet",
                "configured": bool(CLAUDE_API_KEY),
                "status": provider_status("claude", bool(CLAUDE_API_KEY)),
                "reachability": "NOT_PROBED",
                "tier": "PRO",
                "frontier_models": ["claude-3-7-sonnet", "claude-3-5-sonnet", "claude-3-5-haiku"]
            },
            "openai": {
                "name": "OpenAI GPT-4o / o3-mini / o1",
                "configured": bool(OPENAI_API_KEY),
                "status": provider_status("openai", bool(OPENAI_API_KEY)),
                "reachability": "NOT_PROBED",
                "tier": "PRO",
                "frontier_models": ["o3-mini", "o1", "gpt-4o", "gpt-4o-mini"]
            },
            "manus": {
                "name": "Manus AI Agent Pro",
                "configured": bool(MANUS_API_KEY),
                "status": provider_status("manus", bool(MANUS_API_KEY)),
                "reachability": "NOT_PROBED",
                "tier": "PRO",
                "frontier_models": ["manus-agent-pro"]
            },
            "orcarouter": {
                "name": "OrcaRouter Gateway",
                "configured": bool(ORCAROUTER_API_KEY),
                "status": provider_status("orcarouter", bool(ORCAROUTER_API_KEY)),
                "reachability": "NOT_PROBED",
                "tier": "GATEWAY",
                "frontier_models": ["orcarouter/auto", "orcarouter/free", "orcarouter/fusion", "deepseek/deepseek-v4-pro-0813"],
                "docs_url": "https://orcarouter.ai"
            },
            "anyrouter": {
                "name": "AnyRouter Multi-Agent Gateway",
                "configured": bool(ANYROUTER_API_KEY),
                "status": provider_status("anyrouter", bool(ANYROUTER_API_KEY)),
                "reachability": "NOT_PROBED",
                "tier": "GATEWAY",
                "frontier_models": ["anyrouter/free", "anyrouter/auto", "anyrouter/decision", "deepseek/deepseek-flash-latest"],
                "docs_url": "https://docs.anyrouter.dev"
            },
            "freellmapi": {
                "name": "FreeLLMAPI Unified Free Aggregator",
                "configured": bool(FREELLMAPI_ENABLED and FREELLMAPI_BASE_URL),
                "status": "DISABLED" if not FREELLMAPI_ENABLED else provider_status("freellmapi", bool(FREELLMAPI_BASE_URL)),
                "reachability": "NOT_PROBED",
                "tier": "100% FREE",
                "frontier_models": ["deepseek-r1", "llama-3.3-70b-versatile", "gemini-2.0-flash", "qwen-2.5-72b"],
                "github_url": "https://github.com/tashfeenahmed/freellmapi"
            },
            "active_mode": AI_PROVIDER,
            "routing_policy": self.get_routing_policy()
        }

    def analyze(
        self,
        symbol_info: Dict[str, Any],
        timeframe: str,
        metrics: Dict[str, Any],
        preferred_provider: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Dispatches analysis according to hybrid model routing policy with circuit breaking
        and full model provenance tracking.
        """
        provider = (preferred_provider or AI_PROVIDER).lower()

        # Built-in mathematical multi-agent mode: return immediately without remote HTTP calls
        if provider in ["quant", "math", "fast", "builtin", "local"]:
            return None

        caller_map = {
            "groq": call_groq,
            "gemini": call_gemini,
            "deepseek": call_deepseek,
            "openrouter": call_deepseek,
            "claude": call_claude,
            "openai": call_openai,
            "manus": call_manus,
            "freellmapi": call_freellmapi,
            "anyrouter": call_anyrouter,
            "orcarouter": call_orcarouter
        }

        provenance_log: List[Dict[str, Any]] = []
        tried_providers = set()

        # 1. Direct target provider requested
        if provider in caller_map:
            tried_providers.add(provider)
            caller_func = caller_map[provider]
            if not self.is_provider_available(provider):
                logger.warning(f"Target provider {provider} circuit-broken. Cascading to fallback priority.")
                provenance_log.append({
                    "provider": provider,
                    "status": "CIRCUIT_BROKEN",
                    "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
                })
            else:
                t0 = time.time()
                res = caller_func(symbol_info, timeframe, metrics)
                lat = int((time.time() - t0) * 1000)
                if res:
                    self.record_provider_result(provider, True)
                    provenance_log.append({
                        "provider": provider,
                        "model": res.get("_llm_meta", {}).get("model", provider),
                        "status": "SUCCESS",
                        "latency_ms": lat,
                        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
                    })
                    if "_llm_meta" not in res:
                        res["_llm_meta"] = {}
                    res["_llm_meta"]["provenance"] = provenance_log
                    res["_llm_meta"]["fallback_occurred"] = False
                    return res
                else:
                    self.record_provider_result(provider, False)
                    provenance_log.append({
                        "provider": provider,
                        "status": "UNAVAILABLE_OR_FAILED",
                        "latency_ms": lat,
                        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
                    })

        # 2. Configured Priority Cascade across Frontier LLMs
        priority_order = self.routing_policy.get(
            "priority_order",
            ["groq", "gemini", "deepseek", "claude", "openai", "manus"]
        )

        for prov_name in priority_order:
            if prov_name not in caller_map or prov_name in tried_providers:
                continue
            if not self.is_provider_available(prov_name):
                provenance_log.append({
                    "provider": prov_name,
                    "status": "SKIPPED_CIRCUIT_OPEN",
                    "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
                })
                continue

            caller_func = caller_map[prov_name]
            t0 = time.time()
            res = caller_func(symbol_info, timeframe, metrics)
            lat = int((time.time() - t0) * 1000)

            if res:
                self.record_provider_result(prov_name, True)
                provenance_log.append({
                    "provider": prov_name,
                    "model": res.get("_llm_meta", {}).get("model", prov_name),
                    "status": "SUCCESS",
                    "latency_ms": lat,
                    "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
                })
                if "_llm_meta" not in res:
                    res["_llm_meta"] = {}
                res["_llm_meta"]["provenance"] = provenance_log
                res["_llm_meta"]["fallback_occurred"] = (len(provenance_log) > 1)
                if len(provenance_log) > 1:
                    res["_llm_meta"]["fallback_reason"] = f"Cascade switch to {prov_name} after preceding providers were unavailable."
                logger.info(f"Analysis successfully executed by real Frontier LLM: {prov_name} (Provenance: {len(provenance_log)} steps)")
                return res
            else:
                self.record_provider_result(prov_name, False)
                provenance_log.append({
                    "provider": prov_name,
                    "status": "UNAVAILABLE_OR_FAILED",
                    "latency_ms": lat,
                    "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
                })

        return None


# Global singleton instance
llm_orchestrator = LLMOrchestrator()

def get_llm_status() -> Dict[str, Any]:
    return llm_orchestrator.get_status()


# =========================================================================
# REAL MULTIMODAL AI & VISION ORCHESTRATION (PHONE & PC TERMINAL CHAT)
# =========================================================================

VISION_SYSTEM_PROMPT = """You are TAIKRY AI Institutional Vision & Multi-Agent Market Analyst.
You are inspecting an actual candlestick chart screenshot or market photo uploaded by a professional trader from their PC or mobile phone.
Analyze the chart with institutional Smart Money Concepts (SMC) & ICT methodologies:
1. Detect Market Structure: Trends, Higher Highs (HH), Higher Lows (HL), Lower Highs (LH), Lower Lows (LL), Break of Structure (BOS), Change of Character (CHoCH).
2. Locate Order Blocks (OB), Fair Value Gaps (FVG), Inversion FVGs, and Liquidity Sweeps (Buy-side Liquidity BSL, Sell-side Liquidity SSL).
3. Evaluate Multi-Timeframe Alignment & Momentum (RSI, EMA 20/50/200, Volume).
4. Provide a Concrete Institutional Trade Setup:
   - Action: BUY, SELL, or HOLD
   - Entry Price (exact level or tight range)
   - Stop Loss (SL) (placed safely beyond structural swing high/low or invalidation)
   - Take Profit 1 (TP1) based on a measured target that meets the configured risk/reward floor
   - Take Profit 2 (TP2) (runner target at major structural swing)
   - Risk-to-Reward Ratio (must meet the configured minimum provided in context)
   - Confidence (0-100%)
5. Provide deep natural Khmer analysis (វិភាគមើលជាភាសាខ្មែរ) explaining:
   - ការវិភាគរចនាសម្ព័ន្ធទីផ្សារ (Market Structure)
   - តំបន់ FVG និង Order Block
   - ចំណុចចូល (Entry), កាត់ខាត (SL), យកចំណេញ (TP1, TP2)
   - ការគ្រប់គ្រងហានិភ័យតាមកម្រិតដែលបានកំណត់ក្នុងបរិបទ

You must respond ONLY with a valid parseable JSON object matching this schema:
{
  "smart_analysis": {
    "synthesis_summary_en": "<deep institutional analysis of the uploaded chart in English>",
    "synthesis_summary_kh": "<ការវិភាគមើលលម្អិតជាភាសាខ្មែរ ពន្យល់ពីរចនាសម្ព័ន្ធទីផ្សារ FVG Order Block និន្នាការ និងយុទ្ធសាស្ត្រជួញដូរ>",
    "chart_observations": [
      "<observation 1, e.g. Bearish FVG identified between 4048 and 4052>",
      "<observation 2, e.g. Liquidity sweep of Asian session high at 4055>"
    ],
    "smc_causes": [
      "<specific institutional cause 1>",
      "<specific institutional cause 2>"
    ]
  },
  "trade_execution": {
    "action": "BUY" | "SELL" | "HOLD",
    "entry_price": <number>,
    "stop_loss": <number>,
    "take_profit_1": <number>,
    "take_profit_2": <number>,
    "risk_reward_ratio": "<string e.g. 1:2.5>",
    "confidence": <integer 0-100>,
    "invalidation_level": <number or string>
  }
}
"""


def call_multimodal_vision(
    image_base64: str,
    prompt: Optional[str] = None,
    symbol: str = "XAUUSD",
    timeframe: str = "15m",
    market_context: Optional[Dict[str, Any]] = None,
    timeout: int = 15,
    provider: str = "auto",
) -> Optional[Dict[str, Any]]:
    """
    Multimodal Vision analyzer for chart screenshots and photos uploaded from phone or PC.
    Directly inspects candlesticks, order blocks, fair value gaps (FVG), swing levels, and momentum.
    Uses Google Gemini (gemini-3-flash-preview / gemini-flash-latest) with inline_data,
    with fallback to OpenRouter multimodal vision.
    """
    if not image_base64:
        return None

    # Parse and validate MIME type for image payload
    allowed_mimes = {"image/png", "image/jpeg", "image/jpg", "image/webp", "image/gif"}
    mime_type = "image/png"
    clean_b64 = image_base64.strip()
    if clean_b64.startswith("data:"):
        parts = clean_b64.split(",", 1)
        if len(parts) != 2:
            return None
        header, clean_b64 = parts
        if ";" in header and ":" in header:
            parsed_mime = header.split(";")[0].replace("data:", "").strip().lower()
            if parsed_mime not in allowed_mimes:
                logger.warning("Rejected non-image MIME type in vision upload: %s", parsed_mime)
                return None
            mime_type = "image/jpeg" if parsed_mime == "image/jpg" else parsed_mime
        else:
            return None

    ctx_text = ""
    if market_context:
        ctx_text = f"\nMarket Reference Context:\n- Verified Price: {market_context.get('price', 'N/A')}\n- Asset: {symbol}\n- Timeframe: {timeframe}\n- Technical Bias: {market_context.get('bias', 'N/A')}\n"

    full_prompt = f"""Asset: {symbol}
Timeframe: {timeframe}
Trader Query / Note: {prompt or 'Analyze this chart thoroughly with institutional SMC/ICT rules, provide Entry, SL, TP, and វិភាគមើលជាភាសាខ្មែរ.'}
{ctx_text}
Perform institutional visual chart analysis:
1. Identify market trend, swing highs/lows, BOS, and CHoCH.
2. Locate Fair Value Gaps (FVG) and Order Blocks (OB).
3. Formulate a trade decision only from provided evidence and configured risk rules; otherwise return HOLD with no price levels.
4. Provide deep Natural Khmer analysis (វិភាគមើលជាភាសាខ្មែរ) explaining the structure and reason for entry.
Respond ONLY with valid JSON matching the schema.
"""

    vision_provider = (provider or "auto").lower()
    vision_deadline = time.monotonic() + CHAT_LLM_TIMEOUT_SECONDS

    # 1. Try Google Gemini Multimodal Vision first
    if vision_provider in {"auto", "gemini"} and GEMINI_API_KEY:
        gemini_models = ["gemini-3-flash-preview", "gemini-flash-latest", "gemini-pro-latest"]
        for g_model in gemini_models:
            remaining = vision_deadline - time.monotonic()
            if remaining <= 0.25:
                break
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{g_model}:generateContent?key={GEMINI_API_KEY}"
            payload = {
                "contents": [{
                    "role": "user",
                    "parts": [
                        {"text": VISION_SYSTEM_PROMPT + "\n\n" + full_prompt},
                        {
                            "inline_data": {
                                "mime_type": mime_type,
                                "data": clean_b64
                            }
                        }
                    ]
                }],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "temperature": 0.2
                }
            }
            try:
                t0 = time.time()
                resp = requests.post(url, json=payload, timeout=min(timeout, remaining))
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        raw_text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        parsed = _extract_json_from_response(raw_text)
                        if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                            lat = int((time.time() - t0) * 1000)
                            parsed["_llm_meta"] = {
                                "provider": "gemini",
                                "model": g_model,
                                "type": "MULTIMODAL_VISION",
                                "latency_ms": lat,
                                "status": "SUCCESS"
                            }
                            return parsed
                else:
                    logger.warning(f"Gemini vision ({g_model}) returned {resp.status_code}: {resp.text[:120]}")
            except Exception as e:
                logger.warning(f"Gemini vision ({g_model}) exception: {e}")

    # 2. Try OpenRouter multimodal vision fallback
    if vision_provider in {"auto", "openrouter"} and OPENROUTER_API_KEY:
        or_models = ["google/gemma-3-27b-it", "google/gemini-2.5-flash-image", "qwen/qwen2.5-vl-72b-instruct"]
        for or_m in or_models:
            remaining = vision_deadline - time.monotonic()
            if remaining <= 0.25:
                break
            url = "https://openrouter.ai/api/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": or_m,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": VISION_SYSTEM_PROMPT + "\n\n" + full_prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{clean_b64}"}}
                    ]
                }],
                "temperature": 0.2
            }
            try:
                t0 = time.time()
                resp = requests.post(url, headers=headers, json=payload, timeout=min(timeout, remaining))
                if resp.status_code == 200:
                    raw_text = resp.json()["choices"][0]["message"]["content"]
                    parsed = _extract_json_from_response(raw_text)
                    if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                        lat = int((time.time() - t0) * 1000)
                        parsed["_llm_meta"] = {
                            "provider": "openrouter",
                            "model": or_m,
                            "type": "MULTIMODAL_VISION",
                            "latency_ms": lat,
                            "status": "SUCCESS"
                        }
                        return parsed
            except Exception as e:
                logger.warning(f"OpenRouter vision ({or_m}) exception: {e}")

    return None


CHAT_CONSENSUS_CACHE_MAX_AGE_SECONDS = 10.0
CHAT_LLM_TIMEOUT_SECONDS = 18.0
_CHAT_RESEARCH_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="chat-research")
_CHAT_RESEARCH_LOCK = threading.Lock()
_CHAT_RESEARCH_FUTURES: Dict[str, Future] = {}


_CHAT_SYMBOL_ALIASES: Dict[str, str] = {
    "gold": "XAUUSD",
    "xau": "XAUUSD",
    "silver": "XAGUSD",
    "xag": "XAGUSD",
    "bitcoin": "BTCUSDT",
    "btc": "BTCUSDT",
    "ethereum": "ETHUSDT",
    "eth": "ETHUSDT",
    "solana": "SOLUSDT",
    "sol": "SOLUSDT",
    "dogecoin": "DOGEUSDT",
    "doge": "DOGEUSDT",
    "cardano": "ADAUSDT",
    "ada": "ADAUSDT",
    "ripple": "XRPUSDT",
    "xrp": "XRPUSDT",
    "pepe": "PEPEUSDT",
    "avalanche": "AVAXUSDT",
    "avax": "AVAXUSDT",
    "chainlink": "LINKUSDT",
    "bnb": "BNBUSDT",
    "sui": "SUIUSDT",
    "shiba": "SHIBUSDT",
    "shib": "SHIBUSDT",
    "toncoin": "TONUSDT",
}
_CHAT_KNOWN_NON_CRYPTO = {
    "XAUUSD", "XAGUSD", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD",
    "USDCAD", "USDCHF", "NZDUSD", "EURGBP", "EURJPY", "GBPJPY",
}


def _extract_explicit_symbol_from_query(query: str, default_symbol: str) -> str:
    """Resolve an explicitly named market symbol in the user's chat prompt ahead of active UI symbol."""
    text = str(query or "").strip()
    if not text:
        return default_symbol
    from taikry.config import WATCHLIST, is_crypto_symbol

    watchlist_syms = {str(w.get("symbol") or "").upper() for w in WATCHLIST}
    # 1. Explicit ticker pairs (e.g. DOGEUSDT, BTCUSD, XAUUSD, EUR/USD)
    cleaned = re.sub(r"([A-Za-z]{2,10})[/\-]([A-Za-z]{3,5})", r"\1\2", text)
    for match in re.finditer(r"\b([A-Za-z]{2,10}(?:USDT|USDC|BUSD|USD)|XAUUSD|XAGUSD|EURUSD|GBPUSD|USDJPY|AUDUSD|USDCAD|USDCHF|NZDUSD|EURGBP|EURJPY|GBPJPY)\b", cleaned, re.IGNORECASE):
        token = match.group(1).upper()
        if token in watchlist_syms or token in _CHAT_KNOWN_NON_CRYPTO or is_crypto_symbol(token):
            return token

    # 2. Common unambiguous asset keywords/short tickers
    lower_tokens = re.findall(r"\b[a-z]{3,12}\b", text.lower())
    for tok in lower_tokens:
        if tok in _CHAT_SYMBOL_ALIASES:
            return _CHAT_SYMBOL_ALIASES[tok]

    return default_symbol


def _normalize_chat_timeframe(timeframe: Optional[str]) -> str:
    """Normalize the dashboard's numeric timeframe values for server analysis."""
    raw = str(timeframe or "15m").strip().upper().replace(" ", "")
    aliases = {
        "1": "M1", "1M": "M1", "M1": "M1",
        "5": "M5", "5M": "M5", "M5": "M5",
        "15": "M15", "15M": "M15", "M15": "M15",
        "30": "M30", "30M": "M30", "M30": "M30",
        "60": "H1", "1H": "H1", "H1": "H1",
        "240": "H4", "4H": "H4", "H4": "H4",
        "D": "D1", "1D": "D1", "D1": "D1",
        "W": "W1", "1W": "W1", "W1": "W1",
    }
    return aliases.get(raw, "M15")


AGENT_INFO_MAP: Dict[str, Dict[str, str]] = {
    "technical_analyst": {"name": "Technical Analyst", "icon": "📈", "role": "Trend, EMAs, RSI, ATR, VWAP"},
    "agent_1_technical": {"name": "Technical Analyst", "icon": "📈", "role": "Trend, EMAs, RSI, ATR, VWAP"},
    "ict_smc_analyst": {"name": "ICT / SMC Analyst", "icon": "🏛️", "role": "Order Blocks, FVG, Liquidity Sweeps, OTE"},
    "agent_2_ict_smc": {"name": "ICT / SMC Analyst", "icon": "🏛️", "role": "Order Blocks, FVG, Liquidity Sweeps, OTE"},
    "fractal_mtf_analyst": {"name": "Fractal MTF Analyst", "icon": "⚡", "role": "Multi-Timeframe Alignment (H4, H1, M15, M5)"},
    "agent_9_fractal_mtf": {"name": "Fractal MTF Analyst", "icon": "⚡", "role": "Multi-Timeframe Alignment (H4, H1, M15, M5)"},
    "regime_detection_agent": {"name": "Market Regime", "icon": "🧭", "role": "Trend Regime, Hurst Exponent, Volatility State"},
    "quantitative_research_agent": {"name": "Quantitative Research", "icon": "🔬", "role": "Z-Scores, Realized Volatility, Skewness"},
    "ml_forecast_agent": {"name": "ML Forecast Model", "icon": "🤖", "role": "Directional Probability & Conviction"},
    "macro_analyst": {"name": "Macro & News Risk", "icon": "🌐", "role": "DXY Correlation & Pre-News Blackout Windows"},
    "agent_3_macro": {"name": "Macro & News Risk", "icon": "🌐", "role": "DXY Correlation & Pre-News Blackout Windows"},
    "orderflow_sentiment_analyst": {"name": "Order Flow & CVD", "icon": "🌊", "role": "Volume Delta & Smart Money Absorption"},
    "agent_8_orderflow": {"name": "Order Flow & CVD", "icon": "🌊", "role": "Volume Delta & Smart Money Absorption"},
    "concept_recommender": {"name": "Concept Recommender", "icon": "🎯", "role": "14 Institutional Concept Matching"},
    "risk_validator": {"name": "Risk Guardian", "icon": "🛡️", "role": "Capital Protection, R:R >= 1:2.0 Floor"},
    "agent_4_risk": {"name": "Risk Guardian", "icon": "🛡️", "role": "Capital Protection, R:R >= 1:2.0 Floor"},
    "data_quality_agent": {"name": "Data Integrity", "icon": "📡", "role": "Feed Freshness & Spread Audit"},
    "counter_analysis_agent": {"name": "Critic & Adversary", "icon": "⚔️", "role": "Adversarial Stress Testing & Invalidation"},
    "execution_simulation_agent": {"name": "Execution Sim", "icon": "🎯", "role": "Slippage & Effective Fill Validation"},
    "portfolio_analysis_agent": {"name": "Portfolio Guardian", "icon": "💼", "role": "Capital Exposure & Correlation Guard"},
}


def _extract_and_standardize_agents(
    consensus_data: Dict[str, Any],
    symbol: str = "XAUUSD",
    trade_style: str = "INTRADAY",
    _allow_fallback: bool = True,
) -> List[Dict[str, Any]]:
    """
    Standardizes all active specialized AI agents into a unified list
    for AI Chat reasoning and client presentation.
    """
    agents_list: List[Dict[str, Any]] = []

    # Priority 1: If consensus_data has an 'all_agents' list (from xauusd_signal_engine)
    raw_list = consensus_data.get("all_agents")
    if isinstance(raw_list, list) and len(raw_list) > 0:
        for a in raw_list:
            if not isinstance(a, dict):
                continue
            aid = str(a.get("id", ""))
            meta = AGENT_INFO_MAP.get(aid, {})
            raw_b = str(a.get("bias", "NEUTRAL")).upper()
            bias = "BULLISH" if any(w in raw_b for w in ("BULL", "BUY", "LONG")) else (
                "BEARISH" if any(w in raw_b for w in ("BEAR", "SELL", "SHORT")) else "NEUTRAL"
            )
            try:
                conf = float(a.get("confidence") or 50.0)
            except (TypeError, ValueError):
                conf = 50.0
            agents_list.append({
                "id": aid,
                "name": a.get("name") or meta.get("name") or aid,
                "icon": a.get("icon") or meta.get("icon") or "🤖",
                "role": a.get("role") or meta.get("role") or "Institutional Specialist",
                "bias": bias,
                "confidence": round(conf, 1),
                "status": str(a.get("status") or "SUCCESS"),
                "rationale": str(a.get("rationale") or ""),
                "evidence": a.get("evidence") or [],
                "key_levels": a.get("key_levels") or {}
            })
        if agents_list:
            return agents_list

    # Priority 2: If consensus_data has an 'agents' dictionary (from consensus_engine)
    raw_dict = consensus_data.get("agents")
    if isinstance(raw_dict, dict) and len(raw_dict) > 0:
        for aid, rep in raw_dict.items():
            if not isinstance(rep, dict):
                continue
            meta = AGENT_INFO_MAP.get(aid, {})
            raw_b = str(rep.get("bias") or rep.get("overall_direction") or rep.get("decision") or "NEUTRAL").upper()
            bias = "BULLISH" if any(w in raw_b for w in ("BULL", "BUY", "LONG")) else (
                "BEARISH" if any(w in raw_b for w in ("BEAR", "SELL", "SHORT")) else "NEUTRAL"
            )
            try:
                conf = float(rep.get("confidence") or rep.get("ai_score") or 50.0)
            except (TypeError, ValueError):
                conf = 50.0
            agents_list.append({
                "id": aid,
                "name": meta.get("name") or rep.get("agent_name") or aid,
                "icon": meta.get("icon") or "🤖",
                "role": meta.get("role") or "Institutional Specialist",
                "bias": bias,
                "confidence": round(conf, 1),
                "status": str(rep.get("execution_status") or ("SUCCESS" if not rep.get("_fallback_applied") else "FALLBACK")),
                "rationale": str(rep.get("rationale") or rep.get("description") or ""),
                "evidence": rep.get("evidence") or [],
                "key_levels": rep.get("key_price_levels") or rep.get("key_price_zones") or {}
            })
        if agents_list:
            return agents_list

    # Priority 3: For XAUUSD, fetch live engine directly (guarded against recursion)
    if _allow_fallback and symbol.upper() in {"XAUUSD", "GOLD"}:
        try:
            from taikry.trading.xauusd_signal_engine import xauusd_signal_engine
            live_analysis = xauusd_signal_engine.get_live_realtime_analysis(trade_style=trade_style)
            if isinstance(live_analysis, dict):
                return _extract_and_standardize_agents(
                    live_analysis, symbol, trade_style, _allow_fallback=False
                )
        except Exception as exc:
            logger.warning("XAUUSD fallback agent extraction failed: %s", exc)

    return agents_list


def _build_multi_agent_deterministic_synthesis(
    symbol: str,
    timeframe: str,
    price_val: Optional[float],
    all_agents: List[Dict[str, Any]],
    live_dir: str,
    live_entry: Optional[float],
    live_sl: Optional[float],
    live_tp1: Optional[float],
    live_tp2: Optional[float],
    live_rr: str,
    live_conf: Optional[float],
    approved_setup: Optional[Dict[str, Any]],
    query: str,
    deep_research: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str]:
    """
    Generates rich, intelligent institutional synthesis in both English and Natural Khmer
    incorporating the real outputs and rationales of all active specialized AI agents,
    including real-time pre-news economic catalysts and macro context when available.
    """
    total = len(all_agents)
    bullish_agents = [a for a in all_agents if a.get("bias") == "BULLISH"]
    bearish_agents = [a for a in all_agents if a.get("bias") == "BEARISH"]
    neutral_agents = [a for a in all_agents if a.get("bias") == "NEUTRAL"]

    n_bull = len(bullish_agents)
    n_bear = len(bearish_agents)
    n_neutral = len(neutral_agents)

    # Key agent extractions
    tech = next((a for a in all_agents if "technic" in a.get("id", "").lower() or "technic" in a.get("name", "").lower()), {})
    smc = next((a for a in all_agents if "smc" in a.get("id", "").lower() or "smc" in a.get("name", "").lower()), {})
    regime = next((a for a in all_agents if "regime" in a.get("id", "").lower()), {})
    ml = next((a for a in all_agents if "ml" in a.get("id", "").lower()), {})
    macro = next((a for a in all_agents if "macro" in a.get("id", "").lower()), {})
    orderflow = next((a for a in all_agents if "orderflow" in a.get("id", "").lower()), {})
    risk = next((a for a in all_agents if "risk" in a.get("id", "").lower()), {})

    # Consensus determination
    if live_dir == "BUY":
        quorum_verdict = f"BULLISH CONVICTION ({n_bull}/{total} Agents in Favor)"
        quorum_verdict_kh = f"ទំនោរទិញខ្លាំង BULLISH ({n_bull}/{total} ភ្នាក់ងារគាំទ្រ)"
    elif live_dir == "SELL":
        quorum_verdict = f"BEARISH CONVICTION ({n_bear}/{total} Agents in Favor)"
        quorum_verdict_kh = f"ទំនោរលក់ខ្លាំង BEARISH ({n_bear}/{total} ភ្នាក់ងារគាំទ្រ)"
    else:
        quorum_verdict = f"CONSOLIDATION / WAIT ({n_bull} Bullish, {n_bear} Bearish, {n_neutral} Neutral)"
        quorum_verdict_kh = f"ទីផ្សាររង់ចាំការបញ្ជាក់ ({n_bull} ទិញ, {n_bear} លក់, {n_neutral} អព្យាក្រឹត)"

    # Deep Research real-time lines
    research_en = ""
    research_kh = ""
    if deep_research and isinstance(deep_research, dict):
        cal = deep_research.get("C_upcoming_news_calendar") or {}
        macro_d = deep_research.get("D_macro_impact") or {}
        if cal.get("event_name"):
            research_en += f"\n• Pre-News Catalyst (📅): {cal.get('event_name')} ({cal.get('currency', 'USD')}) at {cal.get('event_time_utc', 'N/A')} | Countdown: {cal.get('countdown', 'N/A')} | Lockout: {cal.get('blackout_status', 'CLEAR')}"
            research_kh += f"\n• ព្រឹត្តិការណ៍សេដ្ឋកិច្ច (📅): {cal.get('event_name')} ({cal.get('currency', 'USD')}) | រយៈពេលនៅសល់: {cal.get('countdown', 'N/A')} | បម្រាម Lockout: {cal.get('blackout_status', 'CLEAR')}"
        if macro_d.get("dxy_index"):
            research_en += f"\n• Macro & DXY (🌐): DXY Index at {macro_d.get('dxy_index')} ({macro_d.get('dxy_trend', 'NEUTRAL')}) | Policy: {macro_d.get('monetary_policy_regime', 'FED WATCH')}"
            research_kh += f"\n• ម៉ាក្រូសេដ្ឋកិច្ច (🌐): សន្ទស្សន៍ដុល្លារ DXY {macro_d.get('dxy_index')} ({macro_d.get('dxy_trend', 'NEUTRAL')})"

    # Build English synthesis
    tech_str = tech.get("rationale") or f"Momentum bias {tech.get('bias', 'NEUTRAL')}"
    smc_str = smc.get("rationale") or f"Institutional zone {smc.get('bias', 'NEUTRAL')}"
    ml_str = ml.get("rationale") or f"Directional forecast {ml.get('bias', 'NEUTRAL')} ({ml.get('confidence', 50)}% confidence)"
    regime_str = regime.get("rationale") or f"Market operating in {regime.get('bias', 'NEUTRAL')} regime"
    macro_str = macro.get("rationale") or f"Macro background {macro.get('bias', 'NEUTRAL')}"
    risk_str = risk.get("rationale") or f"Capital protection gate: {'APPROVED' if approved_setup else 'PRESERVING CAPITAL (WAIT)'}"

    price_str = _format_price_for_symbol(price_val, symbol) if price_val else "current verified price"
    entry_str = _format_price_for_symbol(live_entry, symbol)
    sl_str = _format_price_for_symbol(live_sl, symbol)
    tp1_str = _format_price_for_symbol(live_tp1, symbol)
    setup_str_en = (
        f"Verified Setup Activated: Action {live_dir} at {price_str} | Entry: {entry_str} | Stop Loss: {sl_str} | TP1: {tp1_str} (R:R {live_rr}, Confidence {live_conf}%)."
        if approved_setup
        else f"Risk Decision: HOLD. No high-conviction setup currently meets all {total} multi-agent safety gates (minimum R:R 1:2.0 and structural alignment required)."
    )

    synthesis_en = (
        f"🤖 Multi-Agent Fleet Consensus ({total} AI Specialists Active):\n"
        f"• Quorum: {quorum_verdict}\n"
        f"• Technical Analyst (📈): {tech_str}\n"
        f"• ICT / SMC Analyst (🏛️): {smc_str}\n"
        f"• Market Regime (🧭): {regime_str}\n"
        f"• ML Forecast Model (🤖): {ml_str}\n"
        f"• Macro & News (🌐): {macro_str}{research_en}\n"
        f"• Risk Guardian (🛡️): {risk_str}\n"
        f"• Trade Verdict: {setup_str_en}"
    )

    # Build Khmer synthesis
    setup_str_kh = (
        f"ផែនការជួញដូរដែលបានអនុម័ត: សកម្មភាព {live_dir} លើ {symbol} | ចំណុចចូល: {entry_str} | Stop Loss: {sl_str} | TP1: {tp1_str} (សមាមាត្រ R:R {live_rr}, ពិន្ទុជឿជាក់ {live_conf}%)។"
        if approved_setup
        else f"ការសម្រេចចិត្តហានិភ័យ: HOLD (រង់ចាំ)។ មិនទាន់មាន Setup ណាដែលឆ្លងកាត់ការត្រួតពិនិត្យសុវត្ថិភាពទាំង {total} ភ្នាក់ងារ AI នៅឡើយទេ (ទាមទារ R:R >= 1:2.0 និងការស្របគ្នានៃរចនាសម្ព័ន្ធទីផ្សារ)។"
    )

    synthesis_kh = (
        f"🤖 ការវិភាគរួមពីក្រុមភ្នាក់ងារ AI ទាំង {total} (Multi-Agent Intelligence):\n"
        f"• កុងសង់ស៊ីសទីផ្សារ: {quorum_verdict_kh}\n"
        f"• ភ្នាក់ងារបច្ចេកទេស (📈): {tech.get('bias', 'NEUTRAL')} — {tech_str}\n"
        f"• ភ្នាក់ងារ ICT/SMC (🏛️): {smc.get('bias', 'NEUTRAL')} — {smc_str}\n"
        f"• ស្ថានភាពទីផ្សារ (🧭): {regime_str}\n"
        f"• គំរូទស្សន៍ទាយ ML (🤖): {ml_str}\n"
        f"• ព័ត៌មានម៉ាក្រូសេដ្ឋកិច្ច (🌐): {macro_str}{research_kh}\n"
        f"• ប្រព័ន្ធការពារដើមទុន (🛡️): {'បានអនុម័ត' if approved_setup else 'រក្សាដើមទុនជាចម្បង'}\n"
        f"• សេចក្តីសន្និដ្ឋាន: {setup_str_kh}"
    )

    return synthesis_en, synthesis_kh


def _get_chat_consensus(symbol: str, timeframe: str, query: str) -> Tuple[Dict[str, Any], bool, str]:
    """Use recent live scan/analysis across all AI agents, or run fresh one."""
    from taikry.agents.consensus_engine import _ANALYSIS_CACHE, ai_consensus_engine

    normalized_tf = _normalize_chat_timeframe(timeframe)
    wants_swing = normalized_tf in {"H1", "H4", "D1", "W1"} or bool(
        re.search(r"\bswing\b|\blong[- ]term\b", str(query or ""), re.IGNORECASE)
    )
    trade_style = "SWING" if wants_swing else "INTRADAY"
    sym_clean = symbol.upper()

    # Fast path for XAUUSD: leverage live real-time sub-second cache from xauusd_signal_engine
    if sym_clean in {"XAUUSD", "GOLD"}:
        try:
            from taikry.trading.xauusd_signal_engine import xauusd_signal_engine
            live_xau = xauusd_signal_engine.get_live_realtime_analysis(trade_style=trade_style)
            if isinstance(live_xau, dict) and live_xau.get("all_agents"):
                consensus_sub = live_xau.get("consensus", {})
                if isinstance(consensus_sub, dict):
                    merged = dict(consensus_sub)
                    merged["all_agents"] = live_xau.get("all_agents")
                    merged["verified_price"] = live_xau.get("verified_price")
                    merged["price_source"] = live_xau.get("price_source")
                    merged["timestamp_utc"] = live_xau.get("price_timestamp")
                    return merged, True, trade_style
        except Exception as e:
            logger.debug("Live XAUUSD engine fast path notice: %s", e)

    cache_key = f"{sym_clean}:quant" + (":SWING" if wants_swing else "")
    cached = _ANALYSIS_CACHE.get(cache_key)
    cache_age = None
    if isinstance(cached, (tuple, list)) and len(cached) > 1:
        try:
            cache_age = max(0.0, time.time() - float(cached[0]))
        except (TypeError, ValueError):
            cache_age = None

    use_cache = cache_age is not None and cache_age <= CHAT_CONSENSUS_CACHE_MAX_AGE_SECONDS
    if use_cache:
        result = dict(cached[1]) if isinstance(cached[1], dict) else {}
    else:
        result = ai_consensus_engine.analyze_symbol(
            symbol=symbol,
            preferred_llm="quant",
            force_refresh=True,
            trade_style=trade_style,
        )
        if not isinstance(result, dict):
            result = {}
    return result, use_cache, trade_style


def _get_chat_research(
    symbol: str,
    timeframe: str,
    wait_timeout: float = 0.0,
    force_refresh: bool = False
) -> Tuple[Optional[Dict[str, Any]], str]:
    """
    Serve fresh research immediately and wait up to wait_timeout if requested/cold.
    Guarantees real-time 11-agent deep research delivery.
    """
    from taikry.agents.deep_research_engine import deep_research_engine

    now = time.time()
    if not force_refresh:
        cached = deep_research_engine._research_cache.get(symbol)
        if isinstance(cached, (tuple, list)) and len(cached) > 1:
            try:
                if now - float(cached[0]) < deep_research_engine._cache_ttl_seconds:
                    data = cached[1]
                    sections = data.get("sections") if isinstance(data, dict) else None
                    if sections:
                        return sections, "CACHED_FRESH"
            except (TypeError, ValueError):
                pass

    with _CHAT_RESEARCH_LOCK:
        future = _CHAT_RESEARCH_FUTURES.get(symbol)
        if future is None or future.done() or force_refresh:
            future = _CHAT_RESEARCH_EXECUTOR.submit(
                deep_research_engine.run_deep_research,
                symbol,
                timeframe=timeframe,
                force_refresh=force_refresh
            )
            _CHAT_RESEARCH_FUTURES[symbol] = future

    # If wait_timeout > 0, wait synchronously up to wait_timeout for real-time delivery
    if wait_timeout > 0:
        try:
            result = future.result(timeout=wait_timeout)
            sections = result.get("sections") if isinstance(result, dict) else None
            if sections:
                return sections, "LIVE_FRESH"
        except (TimeoutError, Exception) as exc:
            # Handle TimeoutError vs runtime error
            from concurrent.futures import TimeoutError as FuturesTimeoutError
            if isinstance(exc, (TimeoutError, FuturesTimeoutError)):
                logger.info("Deep research wait timed out after %.1fs for %s, continuing in background", wait_timeout, symbol)
                return None, "REFRESHING"
            logger.warning("Ask Chat deep research execution failed for %s: %s", symbol, exc)
            return None, "UNAVAILABLE"

    if future.done():
        try:
            result = future.result()
            sections = result.get("sections") if isinstance(result, dict) else None
            return (sections if isinstance(sections, dict) else None), "REFRESHED"
        except Exception as exc:
            logger.warning("Ask Chat background research refresh failed for %s: %s", symbol, exc)
            return None, "UNAVAILABLE"

    return None, "REFRESHING"


def classify_chat_intent(query: str, symbol: str = "XAUUSD") -> Tuple[str, Optional[str]]:
    """
    Classifies the trader's query into:
    - ("CONVERSATIONAL", <category>) for greetings, polite chat, identity, help, general question inquiries
      ("ចុះបើសួរទូទៅ"), or trading concept questions (SMC, FVG, Order Block definitions) without active ticker trade requests.
    - ("MARKET_ANALYSIS", None) for explicit market scans, analysis, setups, directions, pre-news research, or ticker-specific inquiries.
    """
    q = (query or "").strip()
    if not q:
        return "CONVERSATIONAL", "GREETING"
    q_lower = q.lower().strip("?!.,;:\n\r\t\"' ")

    # 1. Concept / Educational definition queries
    concept_patterns = [
        r"^(?:what is|what are|explain|define|meaning of|tell me about)\s+(?:an?\s+)?(fvg|fair value gap|smc|smart money concepts?|ict|inner circle trader|order blocks?|breaker blocks?|liquidity|bos|choch|mss|market structure shift|smt|smart money technique|silver bullet|unicorn|ote|optimal trade entry|killzone|discount zone|premium zone|risk management|risk reward ratio|rr ratio|leverage|margin|pip|lot size)\b",
        r"^(?:តើ|ពន្យល់អំពី)?\s*(fvg|smc|ict|order block|breaker block|liquidity|bos|choch|mss|smt|silver bullet|unicorn|ote|killzone|ហានិភ័យ|risk management)\s*(?:ជាអ្វី|គឺជាអ្វី|មានន័យដូចម្តេច|ដំណើរការយ៉ាងដូចម្តេច)?$"
    ]
    for pat in concept_patterns:
        if re.search(pat, q_lower):
            return "CONVERSATIONAL", "CONCEPT_EDUCATION"

    # 2. General inquiry about asking questions
    general_inquiry_phrases = [
        "ចុះបើសួរទូទៅ", "ចុះប់ើសួរទូទៅ", "សួរទូទៅ", "សួរធម្មតា", "សួរសំណួរទូទៅ", "តើសួរទូទៅបានទេ",
        "general question", "general questions", "can i ask general questions", "can i ask a general question",
        "can i ask anything", "ask anything", "just chat", "chit chat"
    ]
    if any(p in q_lower for p in general_inquiry_phrases):
        return "CONVERSATIONAL", "GENERAL_INQUIRY"

    # 3. Greetings
    greetings = {
        "hello", "hi", "hey", "hiya", "howdy", "hola", "sup", "yo", "good morning", "good afternoon", "good evening",
        "how are you", "how are you doing", "how r u", "whats up", "what's up", "greetings",
        "សួស្តី", "ជំរាបសួរ", "សួស្ដី", "សុខសប្បាយ", "សុខសប្បាយទេ", "សុខសប្បាយជាទេ", "អ្នកសុខសប្បាយទេ"
    }
    if q_lower in greetings or re.match(r"^(?:hello|hi|hey|hola|greetings)\s+(?:there|all|team|zyrox|ai|bot|friend)$", q_lower) or re.match(r"^(?:សួស្តី|ជំរាបសួរ|សួស្ដី)\s*(?:បាទ|ចាស|zyrox|ai)?$", q_lower):
        return "CONVERSATIONAL", "GREETING"

    # 4. Identity & Capabilities
    identity_phrases = [
        "who are you", "what are you", "what is zyrox", "what is zyrox ai", "what can you do", "how do you work",
        "tell me about yourself", "introduce yourself", "help", "help me", "commands", "features", "how to use",
        "តើអ្នកជានរណា", "អ្នកជានរណា", "តើអ្នកអាចធ្វើអ្វីបាន", "តើអ្នកអាចធ្វើអ្វីបានខ្លះ", "អ្នកអាចធ្វើអ្វី", "ជួយខ្ញុំ", "របៀបប្រើ", "តើ zyrox ជាអ្វី"
    ]
    if any(q_lower == p or q_lower == p + "?" or q_lower == p + "!" for p in identity_phrases):
        return "CONVERSATIONAL", "IDENTITY_HELP"

    # 5. Courtesies / Gratitude
    courtesies = {
        "thank you", "thanks", "thx", "thank u", "appreciate it", "great", "awesome", "perfect", "cool", "nice", "good job",
        "ok", "okay", "bye", "goodbye", "see you", "cya", "yes", "no",
        "អរគុណ", "អរគុណច្រើន", "ល្អណាស់", "លាហើយ", "បាទ", "ចាស", "យល់ព្រម"
    }
    if q_lower in courtesies or re.match(r"^(?:thank you|thanks)\s+(?:very much|a lot|so much)?$", q_lower):
        return "CONVERSATIONAL", "COURTESY_GRATITUDE"

    # 6. Check explicit Market/Trade keywords
    tickers = {
        "xauusd", "gold", "xagusd", "xag", "silver",
        "btcusdt", "btc", "ethusdt", "eth", "solusdt", "sol", "bnbusdt", "bnb",
        "xrpusdt", "xrp", "dogeusdt", "doge", "adausdt", "ada", "avaxusdt", "avax",
        "linkusdt", "link", "suiusdt", "sui",
        "eurusd", "gbpusd", "usdjpy", "eurjpy", "gbpjpy", "audusd", "usdcad", "usdchf", "nzdusd",
        "usoil", "oil", "wti", "xti", "spx", "spx500", "nasdaq", "ndx", "us30", "dxy",
    }
    trade_verbs = {
        "buy", "sell", "long", "short", "entry", "sl", "tp", "tp1", "tp2", "target", "stop loss", "take profit",
        "signal", "setup", "consensus", "scan", "analyze", "forecast", "trend", "pre-news", "research",
        "calendar", "catalyst", "fomc", "cpi", "nfp", "gdp", "bias", "regime", "order flow", "liquidity",
        "zones", "blocks", "risk", "audit", "limits", "server limits", "account limits",
        "smt", "silver bullet", "unicorn", "killzone", "ote", "chart", "price", "direction", "bullish", "bearish",
        "ទិញ", "លក់", "វិភាគ", "ស្កេន", "ស្រាវជ្រាវ", "សេណារីយ៉ូ", "ហានិភ័យ", "ព័ត៌មាន", "ក្រាហ្វិក", "ក្រាហ្វ", "តម្លៃ", "ទិសដៅ",
    }

    words = set(re.findall(r"[a-zA-Z0-9_\u1780-\u17FF]+", q_lower))
    has_ticker = bool(words & tickers)
    has_trade_action = any(w in q_lower for w in trade_verbs)
    if has_ticker or has_trade_action:
        return "MARKET_ANALYSIS", None

    # If completely generic short conversational phrase with no market context
    if len(q_lower) < 50:
        return "CONVERSATIONAL", "GENERAL_FALLBACK"

    return "MARKET_ANALYSIS", None


def _build_conversational_response(
    query: str,
    category: str,
    symbol: str,
    timeframe: str,
    provider: str,
    history_context: str,
    t_start: float
) -> Dict[str, Any]:
    """
    Handles conversational, greeting, identity, and general educational inquiries without forcing
    a heavy trading signal, consensus scan, or HOLD setup card.
    Provides natural bilingual responses (Khmer & English) and quick suggestion chips.
    """
    sym = (symbol or "XAUUSD").upper()
    tf = timeframe or "15m"

    # High quality deterministic text
    if category == "GREETING":
        kh_text = (
            f"សួស្តីបាទ! ខ្ញុំគឺ ZYROX AI ជាជំនួយការ Multi-Agent Market Copilot សម្រាប់ទីផ្សារហិរញ្ញវត្ថុ។ "
            f"តើខ្ញុំអាចជួយសម្រួលអ្វីដល់ការជួញដូររបស់លោកអ្នកនៅថ្ងៃនេះ? លោកអ្នកអាចសួរអំពីការវិភាគបច្ចេកទេសទីផ្សារ "
            f"({sym}, Crypto, Forex), ព័ត៌មានម៉ាក្រូសេដ្ឋកិច្ច (11-Agent Pre-News Research), គំនិតជួញដូរ SMC/ICT "
            f"ឬចុចប៊ូតុងកាមេរ៉ាដើម្បី Upload រូបភាពក្រាហ្វិក (Screenshot) មកឱ្យខ្ញុំវិភាគបានគ្រប់ពេលវេលា។"
        )
        en_text = (
            f"Hello! I am ZYROX AI, your institutional Multi-Agent Market Copilot. "
            f"How can I assist your trading today? You can ask me for real-time market structure on {sym}, Crypto, or Forex, "
            f"run 11-agent pre-news research, evaluate SMC/ICT order flow, or upload any chart screenshot for instant multimodal vision analysis."
        )
    elif category == "GENERAL_INQUIRY":
        kh_text = (
            "ពិតជាបានបាទ! លោកអ្នកអាចសួរខ្ញុំនូវរាល់សំណួរទូទៅបានគ្រប់ពេលវេលា មិនថាសំណួរទាក់ទងនឹងបច្ចេកទេសជួញដូរ "
            "(SMC, ICT, FVG, Order Block, Market Structure), របៀបគ្រប់គ្រងហានិភ័យ (Risk Management & Capital Protection), "
            "ព័ត៌មានសេដ្ឋកិច្ចពិភពលោក (FOMC, CPI, NFP) ឬសំណួរទូទៅអំពីរបៀបដំណើរការរបស់ប្រព័ន្ធ ZYROX AI។ "
            "ខ្ញុំត្រៀមខ្លួនជាស្រេចក្នុងការឆ្លើយតប និងជួយសម្រួលដល់លោកអ្នកជានិច្ច!"
        )
        en_text = (
            "Absolutely! You can ask me any general question at any time — whether it is about trading concepts "
            "(SMC, ICT, FVG, Order Blocks, Liquidity), institutional risk management rules, global macroeconomic events "
            "(FOMC, CPI, NFP), or how the ZYROX AI multi-agent platform works. I am here to help you around the clock."
        )
    elif category == "IDENTITY_HELP":
        kh_text = (
            "ខ្ញុំគឺ ZYROX AI ជាប្រព័ន្ធជំនួយការជួញដូរកម្រិតស្ថាប័ន (Institutional Market Copilot) "
            "ដែលរួមបញ្ចូលកងកម្លាំងភ្នាក់ងារ AI ចំនួន ១៤ ភ្នាក់ងារ (14-Agent Fleet) និងប្រព័ន្ធស្រាវជ្រាវព័ត៌មានមុនពេលចេញ "
            "១១ ភ្នាក់ងារ (11-Agent Pre-News Engine) ដើម្បីជួយវិភាគរចនាសម្ព័ន្ធទីផ្សារ ផ្ទៀងផ្ទាត់ហានិភ័យ និងការពារដើមទុនរបស់អ្នកជួញដូរ។"
        )
        en_text = (
            "I am ZYROX AI, an institutional-grade Multi-Agent Market Copilot. I synthesize data from 14 specialist AI agents "
            "and an 11-agent pre-news deep research fleet to provide real-time market structure, verified quotes, SMC/ICT analysis, "
            "and rigorous capital preservation guidance."
        )
    elif category == "COURTESY_GRATITUDE":
        kh_text = (
            "មិនអីទេបាទ! ខ្ញុំរីករាយណាស់ដែលបានជួយលោកអ្នក។ ប្រសិនបើលោកអ្នកត្រូវការវិភាគទីផ្សារ ឬមានសំណួរបន្ថែម "
            "សូមកុំស្ទាក់ស្ទើរក្នុងការសួរខ្ញុំគ្រប់ពេលវេលា!"
        )
        en_text = (
            "You are very welcome! I am always here to assist. Whenever you are ready to analyze a chart or have any market questions, "
            "feel free to ask."
        )
    elif category == "CONCEPT_EDUCATION":
        q_low = query.lower()
        if "fvg" in q_low or "fair value gap" in q_low:
            kh_text = (
                "Fair Value Gap (FVG) គឺជាគម្លាតតម្លៃដែលកើតឡើងនៅពេលទីផ្សារមានចលនារុញច្រានខ្លាំង (Imbalance) រវាងទៀន ៣ ដើម "
                "ដែលបន្សល់ទុកនូវកន្លែងគ្មានការជួញដូរពេញលេញ។ ស្ថាប័នធំៗច្រើនតែរុញតម្លៃឱ្យត្រឡប់មកបំពេញតំបន់ FVG នេះវិញ (Rebalance Liquidity) "
                "មុនពេលបន្តដំណើរតាមទិសដៅដើម។"
            )
            en_text = (
                "A Fair Value Gap (FVG) is a 3-candle price imbalance created by aggressive institutional momentum where price moves too rapidly "
                "for two-sided trade execution. Institutional algorithms frequently retrace price back into the FVG to rebalance liquidity before continuation."
            )
        elif "order block" in q_low or "ob" in q_low:
            kh_text = (
                "Order Block (OB) គឺជាទៀនចុងក្រោយមុនពេលមានចលនារុញច្រានយ៉ាងខ្លាំងរបស់ស្ថាប័ន (Impulsive Move)។ "
                "វាតំណាងឱ្យតំបន់ដែលស្ថាប័នធំៗបានដាក់បញ្ជាទិញ ឬលក់ក្នុងទំហំធំ ហើយច្រើនតែដើរតួជា Support ឬ Resistance ដ៏រឹងមាំនៅពេលតម្លៃត្រឡប់មកដល់។"
            )
            en_text = (
                "An Order Block (OB) represents the final opposing candle before a powerful institutional expansion impulse. "
                "It marks the institutional footstep where large participants accumulated positions and frequently serves as high-probability support or resistance."
            )
        else:
            kh_text = (
                "SMC (Smart Money Concepts) និង ICT (Inner Circle Trader) គឺជាវិធីសាស្ត្រវិភាគទីផ្សារដោយតាមដានចលនារបស់ស្ថាប័នធំៗ "
                "(Institutional Order Flow) តាមរយៈតំបន់សំខាន់ៗដូចជា Order Blocks, Fair Value Gaps (FVG), Liquidity Sweeps, "
                "និង Market Structure Shift (MSS/BOS) ដើម្បីបញ្ចៀសការចាញ់បោកនៃទីផ្សារ (Liquidity Traps)។"
            )
            en_text = (
                "Smart Money Concepts (SMC) and ICT focus on tracking institutional order flow, key liquidity sweeps, "
                "Fair Value Gaps (FVGs), Order Blocks, and market structure breaks to align execution with major institutional participants."
            )
    else:
        kh_text = (
            f"ខ្ញុំបានទទួលសាររបស់លោកអ្នកហើយ! ខ្ញុំគឺ ZYROX AI Market Copilot។ តើលោកអ្នកចង់ឱ្យខ្ញុំជួយវិភាគ {sym} "
            f"ពិនិត្យព័ត៌មានម៉ាក្រូ ឬ Upload រូបភាពក្រាហ្វិកដែរឬទេ?"
        )
        en_text = (
            f"I have received your message! I am ZYROX AI Market Copilot. Would you like me to analyze {sym}, "
            f"review macro news, or evaluate a chart screenshot?"
        )

    used_provider = "zyrox_copilot"
    used_model = "market_assistant"

    # Attempt fast cloud LLM for dynamic answers if configured
    prov_norm = (provider or "auto").lower().strip()
    if prov_norm not in {"quant", "math", "fast", "builtin", "local"}:
        llm_conv_prompt = f"""{history_context}Trader Message: {query}
Inquiry Category: {category}
System Role: You are ZYROX AI, an institutional Market Copilot and trading intelligence system.
Language Requirements:
1. Provide a natural, friendly, respectful answer in Natural Khmer (ភាសាខ្មែរ) in synthesis_summary_kh.
   - If greeting: Greet the user warmly, introduce yourself as ZYROX AI Market Copilot, and invite them to explore live market analysis, 11-agent pre-news research, SMC/ICT structure, or upload chart screenshots.
   - If asking about general questions ("ចុះបើសួរទូទៅ", "general questions"): Reassure them that they can ask ANY question (general questions, trading concepts, risk management, macro economics, or platform features).
   - If asking about a trading concept (SMC, FVG, Order Block, Risk): Explain the institutional concept clearly.
2. Provide a matching clear institutional summary in English in synthesis_summary_en.
3. Do NOT provide trading prices (Entry, Stop Loss, Take Profit) and do NOT output BUY/SELL/HOLD trades for general chat.

Respond strictly in JSON:
{{
  "smart_analysis": {{
    "synthesis_summary_kh": "<Khmer answer>",
    "synthesis_summary_en": "<English answer>"
  }}
}}
"""
        is_auto_conv = prov_norm in {"auto", "ensemble"}
        if GROQ_API_KEY and (is_auto_conv or prov_norm == "groq"):
            try:
                resp = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": "openai/gpt-oss-120b",
                        "messages": [
                            {"role": "system", "content": "You are ZYROX AI, an elite institutional Market Copilot. Output JSON strictly."},
                            {"role": "user", "content": llm_conv_prompt}
                        ],
                        "response_format": {"type": "json_object"},
                        "temperature": 0.3,
                        "max_tokens": 800
                    },
                    timeout=3.5
                )
                if resp.status_code == 200:
                    parsed = _extract_json_from_response(resp.json()["choices"][0]["message"]["content"])
                    if parsed and isinstance(parsed.get("smart_analysis"), dict):
                        sa = parsed["smart_analysis"]
                        if sa.get("synthesis_summary_kh"):
                            kh_text = sa["synthesis_summary_kh"]
                        if sa.get("synthesis_summary_en"):
                            en_text = sa["synthesis_summary_en"]
                        used_provider = "groq"
                        used_model = "openai/gpt-oss-120b"
            except Exception as exc:
                logger.debug("Conversational Groq notice: %s", exc)

        if used_provider == "zyrox_copilot" and GEMINI_API_KEY and (is_auto_conv or prov_norm == "gemini"):
            try:
                resp = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}",
                    headers={"Content-Type": "application/json"},
                    json={
                        "contents": [{"parts": [{"text": llm_conv_prompt}]}],
                        "generationConfig": {"response_mime_type": "application/json", "temperature": 0.3}
                    },
                    timeout=3.5
                )
                if resp.status_code == 200:
                    cand = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text")
                    parsed = _extract_json_from_response(cand)
                    if parsed and isinstance(parsed.get("smart_analysis"), dict):
                        sa = parsed["smart_analysis"]
                        if sa.get("synthesis_summary_kh"):
                            kh_text = sa["synthesis_summary_kh"]
                        if sa.get("synthesis_summary_en"):
                            en_text = sa["synthesis_summary_en"]
                        used_provider = "gemini"
                        used_model = "gemini-2.5-flash"
            except Exception as exc:
                logger.debug("Conversational Gemini notice: %s", exc)

        if used_provider == "zyrox_copilot" and OPENROUTER_API_KEY and (is_auto_conv or prov_norm == "openrouter"):
            try:
                resp = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": "meta-llama/llama-3.3-70b-instruct",
                        "messages": [
                            {"role": "system", "content": "You are ZYROX AI, an elite institutional Market Copilot. Output JSON strictly."},
                            {"role": "user", "content": llm_conv_prompt}
                        ],
                        "response_format": {"type": "json_object"},
                        "temperature": 0.3,
                        "max_tokens": 800
                    },
                    timeout=3.5
                )
                if resp.status_code == 200:
                    parsed = _extract_json_from_response(resp.json()["choices"][0]["message"]["content"])
                    if parsed and isinstance(parsed.get("smart_analysis"), dict):
                        sa = parsed["smart_analysis"]
                        if sa.get("synthesis_summary_kh"):
                            kh_text = sa["synthesis_summary_kh"]
                        if sa.get("synthesis_summary_en"):
                            en_text = sa["synthesis_summary_en"]
                        used_provider = "openrouter"
                        used_model = "meta-llama/llama-3.3-70b-instruct"
            except Exception as exc:
                logger.debug("Conversational OpenRouter notice: %s", exc)

        if used_provider == "zyrox_copilot" and FREELLMAPI_ENABLED and prov_norm == "freellmapi":
            try:
                from taikry.ai.freellmapi_client import freellmapi_client
                fl_res = freellmapi_client.chat_completion(
                    messages=[
                        {"role": "system", "content": "You are ZYROX AI, an elite institutional Market Copilot. Output JSON strictly."},
                        {"role": "user", "content": llm_conv_prompt}
                    ],
                    temperature=0.3,
                    max_tokens=800,
                    response_format={"type": "json_object"},
                    timeout=3.5
                )
                if fl_res.get("success"):
                    parsed = _extract_json_from_response(fl_res.get("content", ""))
                    if parsed and isinstance(parsed.get("smart_analysis"), dict):
                        sa = parsed["smart_analysis"]
                        if sa.get("synthesis_summary_kh"):
                            kh_text = sa["synthesis_summary_kh"]
                        if sa.get("synthesis_summary_en"):
                            en_text = sa["synthesis_summary_en"]
                        used_provider = "freellmapi"
                        used_model = fl_res.get("model", "deepseek-r1")
            except Exception as exc:
                logger.debug("Conversational FreeLLMAPI notice: %s", exc)

    suggested_chips = [
        {"label_kh": f"វិភាគ {sym}", "label_en": f"Analyze {sym}", "prompt": f"Analyze {sym} market structure"},
        {"label_kh": "Pre-News Research", "label_en": "Pre-News Research", "prompt": f"Pre-news deep research report for {sym}"},
        {"label_kh": "SMC / ICT Structure", "label_en": "SMC / ICT Structure", "prompt": "Institutional ICT / SMC zones, FVG, liquidity sweeps and order blocks"},
        {"label_kh": "ផ្ញើរូបភាពក្រាហ្វិក", "label_en": "Upload Chart", "action": "upload_photo"}
    ]

    total_lat = int((time.time() - t_start) * 1000)
    return {
        "status": "SUCCESS",
        "ai_status": "SUCCESS",
        "is_conversational": True,
        "query_type": "CONVERSATIONAL",
        "conversational_category": category,
        "has_photo": False,
        "provider": used_provider,
        "model": used_model,
        "latency_ms": total_lat,
        "symbol": sym,
        "timeframe": tf,
        "market_context": None,
        "consensus_context": None,
        "agents": [],
        "agent_run_summary": None,
        "smart_analysis": {
            "synthesis_summary_en": en_text,
            "synthesis_summary_kh": kh_text,
            "agents": []
        },
        "trade_execution": {
            "action": "NONE",
            "setup_status": "CONVERSATIONAL",
            "entry_price": None,
            "stop_loss": None,
            "take_profit_1": None,
            "take_profit_2": None,
            "risk_reward_ratio": "N/A",
            "confidence": None
        },
        "evidence_sections": None,
        "deep_research": None,
        "deep_research_status": "NOT_REQUESTED",
        "suggested_chips": suggested_chips
    }



def _dispatch_chat_provider_call(
    provider_name: str,
    sym: str,
    tf: str,
    llm_prompt: str,
    metrics: Dict[str, Any],
    timeout_sec: float,
) -> Optional[Dict[str, Any]]:
    """Dispatches a Copilot prompt strictly to the named cloud LLM provider."""
    pname = (provider_name or "").lower().strip()
    timeout_int = max(1, int(round(timeout_sec)))
    sym_info = {"symbol": sym, "name": sym, "category": "Trading"}

    if pname == "freellmapi":
        if not FREELLMAPI_ENABLED:
            return None
        return call_freellmapi(sym_info, tf, metrics, timeout=timeout_int, user_prompt_override=llm_prompt)

    if pname == "groq":
        if not GROQ_API_KEY:
            return None
        for g_mod in ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"):
            try:
                t0 = time.time()
                resp = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                    json={
                        "model": g_mod,
                        "messages": [
                            {"role": "system", "content": LLM_SYSTEM_PROMPT},
                            {"role": "user", "content": llm_prompt},
                        ],
                        "response_format": {"type": "json_object"},
                        "temperature": 0.2,
                    },
                    timeout=timeout_sec,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    raw = data["choices"][0]["message"]["content"]
                    parsed = _extract_json_from_response(raw)
                    if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                        usage = data.get("usage") or {}
                        parsed["_llm_meta"] = {
                            "provider": "groq",
                            "model": g_mod,
                            "latency_ms": int((time.time() - t0) * 1000),
                            "tokens_used": int(usage.get("total_tokens") or 0),
                            "status": "SUCCESS",
                        }
                        return parsed
            except Exception as exc:
                logger.warning("Groq chat (%s) failed: %s", g_mod, exc)
        return None

    if pname == "gemini":
        if not GEMINI_API_KEY:
            return None
        for m in ("gemini-3-flash-preview", "gemini-flash-latest", "gemini-pro-latest"):
            try:
                t0 = time.time()
                resp = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_API_KEY}",
                    headers={"Content-Type": "application/json"},
                    json={
                        "contents": [{"role": "user", "parts": [{"text": LLM_SYSTEM_PROMPT + "\n\n" + llm_prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
                    },
                    timeout=timeout_sec,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    raw = data["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = _extract_json_from_response(raw)
                    if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                        usage_meta = data.get("usageMetadata") or {}
                        parsed["_llm_meta"] = {
                            "provider": "gemini",
                            "model": m,
                            "latency_ms": int((time.time() - t0) * 1000),
                            "tokens_used": int(usage_meta.get("totalTokenCount") or 0),
                            "status": "SUCCESS",
                        }
                        return parsed
            except Exception as exc:
                logger.warning("Gemini chat (%s) failed: %s", m, exc)
        return None

    if pname == "openrouter":
        if not OPENROUTER_API_KEY:
            return None
        try:
            t0 = time.time()
            resp = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": "meta-llama/llama-3.3-70b-instruct",
                    "messages": [
                        {"role": "system", "content": LLM_SYSTEM_PROMPT},
                        {"role": "user", "content": llm_prompt},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                },
                timeout=timeout_sec,
            )
            if resp.status_code == 200:
                data = resp.json()
                raw = data["choices"][0]["message"]["content"]
                parsed = _extract_json_from_response(raw)
                if parsed and ("smart_analysis" in parsed or "trade_execution" in parsed):
                    usage = data.get("usage") or {}
                    parsed["_llm_meta"] = {
                        "provider": "openrouter",
                        "model": "meta-llama/llama-3.3-70b-instruct",
                        "latency_ms": int((time.time() - t0) * 1000),
                        "tokens_used": int(usage.get("total_tokens") or 0),
                        "status": "SUCCESS",
                    }
                    return parsed
        except Exception as exc:
            logger.warning("OpenRouter chat failed: %s", exc)
        return None

    gateway_map = {
        "claude": call_claude,
        "openai": call_openai,
        "deepseek": call_deepseek,
        "anyrouter": call_anyrouter,
        "orcarouter": call_orcarouter,
        "manus": call_manus,
    }
    fn = gateway_map.get(pname)
    if fn:
        return fn(sym_info, tf, metrics, timeout=timeout_int, user_prompt_override=llm_prompt)
    return None


def chat_with_real_ai(
    query: str,
    symbol: str = "XAUUSD",
    timeframe: str = "15m",
    provider: str = "auto",
    image_base64: Optional[str] = None,
    history: Optional[List[Dict[str, str]]] = None,
    preferred_auto_route: Optional[str] = None,
    progress_callback: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Main entry point for Real AI Chat in Web UI (no simulated mock data).
    Integrates:
    - Real multimodal vision if image/photo is sent from phone or PC.
    - Real Frontier LLMs (Groq, Gemini, OpenRouter, DeepSeek, Claude, OpenAI, AnyRouter, OrcaRouter, FreeLLMAPI, Manus).
    - Real-time verified market prices & technical SMC levels.
    - Trade decision and any measured levels must conform to configured risk rules and verified data.
    - វិភាគមើលជាភាសាខ្មែរ (Market Structure, FVG, Order Blocks, Liquidity, Trend).
    """
    def _emit_progress(step: str, title: str, title_kh: str, status: str = "RUNNING", **extra: Any):
        if callable(progress_callback):
            try:
                payload = {"step": step, "title": title, "title_kh": title_kh, "status": status}
                payload.update(extra)
                progress_callback(payload)
            except Exception:
                pass

    sym = (symbol or "XAUUSD").upper().replace("/", "").replace("-", "")
    sym = _extract_explicit_symbol_from_query(query, sym)
    tf = timeframe or "15m"
    prov = (provider or "auto").lower().strip()
    allowed_providers = {
        "auto", "quant", "math", "fast", "builtin", "local",
        "freellmapi", "gemini", "groq", "openrouter",
        "deepseek", "claude", "openai", "anyrouter", "orcarouter", "manus", "ensemble",
    }
    if prov not in allowed_providers:
        prov = "auto"

    safe_history = []
    for message in (history or [])[-8:]:
        if not isinstance(message, dict):
            continue
        role = str(message.get("role", "")).lower()
        content = str(message.get("content", "")).strip()[:2000]
        if role in {"user", "assistant"} and content:
            safe_history.append(f"{role.upper()}: {content}")
    history_context = (
        "Recent conversation (context only; older prices and signals are not current):\n"
        + "\n".join(safe_history)
        + "\n\n"
        if safe_history else ""
    )

    t_start = time.time()

    # Fast Path: Check if query is conversational greeting, identity, general question, or educational concept
    if not image_base64:
        intent, category = classify_chat_intent(query, sym)
        if intent == "CONVERSATIONAL":
            _emit_progress("copilot", "Market Copilot", "ជំនួយការ Market Copilot", "RUNNING")
            logger.info("Handling conversational query '%s' (%s) as Market Copilot", query[:60], category)
            return _build_conversational_response(
                query=query,
                category=category or "GREETING",
                symbol=sym,
                timeframe=tf,
                provider=prov,
                history_context=history_context,
                t_start=t_start,
            )

    # Capture the newest verified quote and its actual provider timestamp.
    _emit_progress("market_data", "Verifying Live Market Quote", "កំពុងផ្ទៀងផ្ទាត់តម្លៃទីផ្សារ", "RUNNING")
    price_val = None
    price_src = "UNAVAILABLE"
    price_timestamp_utc = None
    quote_freshness = {"fresh": False, "status": "UNKNOWN_TIMESTAMP", "age_minutes": None}
    try:
        from taikry.data.providers import market_data_engine
        from taikry.data.validator import check_data_freshness
        p, src, quote_ts = market_data_engine.get_verified_price(sym)
        if p and p > 0:
            price_val = round(float(p), 6)
            price_src = src
        if quote_ts is not None:
            price_timestamp_utc = quote_ts.isoformat() if hasattr(quote_ts, "isoformat") else str(quote_ts)
            quote_freshness = check_data_freshness(sym, quote_ts, "M5")
    except Exception:
        logger.warning("Ask Chat could not verify a current quote for %s", sym, exc_info=True)

    market_ctx = {
        "price": price_val,
        "price_source": price_src,
        "price_timestamp_utc": price_timestamp_utc,
        "price_freshness": quote_freshness.get("status", "UNKNOWN_TIMESTAMP"),
        "price_age_minutes": quote_freshness.get("age_minutes"),
        "symbol": sym,
        "timeframe": tf
    }
    _emit_progress(
        "market_data",
        "Live Quote Checked",
        "បានផ្ទៀងផ្ទាត់តម្លៃទីផ្សារ",
        "COMPLETED",
        price=price_val or 0.0,
        source=price_src,
    )

    t_start = time.time()

    # CASE A: Photo / Screenshot Uploaded
    if image_base64:
        _emit_progress("vision", "Reading Chart Structure", "កំពុងអានរចនាសម្ព័ន្ធក្រាហ្វិក", "RUNNING")
        logger.info(f"Processing multimodal chart photo analysis for {sym} ({len(image_base64)} chars)")
        vision_res = call_multimodal_vision(
            image_base64=image_base64,
            prompt=query,
            symbol=sym,
            timeframe=_normalize_chat_timeframe(tf),
            market_context=market_ctx,
            provider=prov if prov in {"auto", "gemini", "openrouter"} else "auto",
        )
        if vision_res:
            latency = int((time.time() - t_start) * 1000)
            meta = vision_res.get("_llm_meta", {})
            smart_out = dict(vision_res.get("smart_analysis") or {})
            raw_vision_trade = vision_res.get("trade_execution")
            if isinstance(raw_vision_trade, dict) and any(
                raw_vision_trade.get(k) not in (None, "", "N/A", "LOCKED")
                for k in ("entry_price", "stop_loss", "take_profit_1")
            ):
                smart_out["vision_levels_preview"] = {
                    "action": raw_vision_trade.get("action", "HOLD"),
                    "entry_price": raw_vision_trade.get("entry_price"),
                    "stop_loss": raw_vision_trade.get("stop_loss"),
                    "take_profit_1": raw_vision_trade.get("take_profit_1"),
                    "take_profit_2": raw_vision_trade.get("take_profit_2"),
                    "risk_reward_ratio": raw_vision_trade.get("risk_reward_ratio"),
                    "verified_for_execution": False,
                }
            return {
                "status": "SUCCESS",
                "has_photo": True,
                "provider": meta.get("provider", "gemini"),
                "model": meta.get("model", "gemini-3-flash-preview"),
                "latency_ms": meta.get("latency_ms", latency),
                "tokens_used": int(meta.get("tokens_used") or 0),
                "symbol": sym,
                "timeframe": tf,
                "market_context": market_ctx,
                "ai_status": "SUCCESS",
                "smart_analysis": smart_out,
                "trade_execution": {
                    "setup_status": "NO_APPROVED_SETUP",
                    "action": "HOLD",
                    "entry_price": None,
                    "stop_loss": None,
                    "take_profit_1": None,
                    "take_profit_2": None,
                    "risk_reward_ratio": "N/A",
                    "confidence": None
                }
            }
        return {
            "status": "DEGRADED",
            "ai_status": "UNAVAILABLE",
            "ai_warning": "Chart vision provider did not return an analysis. The uploaded image was not analyzed.",
            "has_photo": True,
            "provider": "unavailable",
            "model": "unavailable",
            "latency_ms": int((time.time() - t_start) * 1000),
            "symbol": sym,
            "timeframe": tf,
            "market_context": market_ctx,
            "smart_analysis": {},
            "trade_execution": {
                "setup_status": "NO_APPROVED_SETUP",
                "action": "HOLD",
                "entry_price": None,
                "stop_loss": None,
                "take_profit_1": None,
                "take_profit_2": None,
                "risk_reward_ratio": "N/A",
                "confidence": None,
            },
        }

    # CASE B: refresh the deterministic consensus when the last snapshot is >10s old.
    _emit_progress("consensus", "Running Multi-Agent Consensus", "កំពុងស្កេនភ្នាក់ងារ AI ទាំងអស់", "RUNNING")
    live_bias = "NEUTRAL"
    live_dir = "HOLD"
    live_entry = live_sl = live_tp1 = live_tp2 = None
    live_rr = "N/A"
    live_conf = None
    approved_setup = None
    consensus_data = {}
    scan_cached = False
    trade_style = "INTRADAY"
    scan_error = None
    try:
        consensus_data, scan_cached, trade_style = _get_chat_consensus(sym, tf, query)
    except Exception as e:
        scan_error = type(e).__name__
        logger.warning("Ask Chat live consensus refresh failed for %s: %s", sym, e, exc_info=True)

    # Standardize and extract all active AI specialist agents
    all_agents = _extract_and_standardize_agents(consensus_data, sym, trade_style)
    n_bull = sum(1 for a in all_agents if a.get("bias") == "BULLISH")
    n_bear = sum(1 for a in all_agents if a.get("bias") == "BEARISH")
    n_neutral = sum(1 for a in all_agents if a.get("bias") == "NEUTRAL")
    agent_summary = {
        "total_agents": len(all_agents),
        "bullish_count": n_bull,
        "bearish_count": n_bear,
        "neutral_count": n_neutral,
        "quorum_bias": live_bias,
        "quorum_direction": live_dir,
    }

    scan_timestamp = consensus_data.get("timestamp_utc")
    scan_age_seconds = None
    if scan_timestamp:
        try:
            parsed_scan_time = datetime.datetime.fromisoformat(str(scan_timestamp).replace("Z", "+00:00"))
            if parsed_scan_time.tzinfo is None:
                parsed_scan_time = parsed_scan_time.replace(tzinfo=datetime.timezone.utc)
            scan_age_seconds = max(0.0, (datetime.datetime.now(datetime.timezone.utc) - parsed_scan_time).total_seconds())
        except (TypeError, ValueError):
            scan_age_seconds = None
    scan_data_quality = consensus_data.get("data_quality", {})
    candle_freshness = scan_data_quality.get("freshness", {}) if isinstance(scan_data_quality, dict) else {}
    consensus_is_fresh = (
        scan_age_seconds is not None
        and scan_age_seconds <= CHAT_CONSENSUS_CACHE_MAX_AGE_SECONDS + 5
        and candle_freshness.get("fresh") is True
    )

    # Never reuse an old BUY/SELL plan in chat when the live scan or provider quote is stale.
    current_quote_is_live = quote_freshness.get("status") == "LIVE_FRESH" and price_val is not None
    if (
        consensus_is_fresh
        and current_quote_is_live
        and str(consensus_data.get("setup_status", "")).upper() == "APPROVE"
    ):
        direction = str(consensus_data.get("proposed_direction") or "").upper()
        score = consensus_data.get("confidence_score", consensus_data.get("ai_score"))
        try:
            entry = float(consensus_data.get("entry_price"))
            stop = float(consensus_data.get("stop_loss"))
            target_1 = float(consensus_data.get("take_profit_1"))
            score = float(score)
        except (TypeError, ValueError):
            entry = stop = target_1 = score = None
        direction_valid = (
            direction in ("LONG", "BUY") and entry is not None and stop < entry < target_1
        ) or (
            direction in ("SHORT", "SELL") and entry is not None and stop > entry > target_1
        )
        source = str(consensus_data.get("price_source", "")).upper()
        if direction_valid and not any(marker in source for marker in ("DEMO", "SYNTHETIC", "UNAVAILABLE")) and score is not None and 80 <= score <= 95:
            live_bias = consensus_data.get("market_bias", "NEUTRAL")
            live_dir = "BUY" if direction in ("LONG", "BUY") else "SELL"
            live_entry, live_sl, live_tp1 = entry, stop, target_1
            try:
                candidate_tp2 = float(consensus_data.get("take_profit_2"))
                live_tp2 = candidate_tp2 if (candidate_tp2 > target_1 if live_dir == "BUY" else candidate_tp2 < target_1) else None
            except (TypeError, ValueError):
                live_tp2 = None
            live_rr = consensus_data.get("risk_reward_ratio") or "N/A"
            live_conf = score
            approved_setup = consensus_data

    # Detect if user query explicitly asks for deep research or pre-news intelligence
    is_research_query = any(k in query.lower() for k in [
        "research", "pre-news", "pre news", "news", "calendar", "catalyst", "deep",
        "macro", "fomc", "cpi", "nfp", "gdp", "blackout", "scenario",
        "11-agent", "11 agent", "ស្រាវជ្រាវ", "ព័ត៌មាន", "របាយការណ៍"
    ])

    _emit_progress("news", "Checking Macro & Pre-News Risk", "កំពុងពិនិត្យព័ត៌មានម៉ាក្រូសេដ្ឋកិច្ច", "RUNNING")
    deep_research_data = None
    deep_research_status = "UNAVAILABLE"
    try:
        # If explicitly asking for research, wait up to 7.0 seconds for real-time live execution
        # For general market queries, wait up to 2.5 seconds or serve instant cache
        research_wait = 7.0 if is_research_query else 2.5
        deep_research_data, deep_research_status = _get_chat_research(
            sym,
            _normalize_chat_timeframe(tf),
            wait_timeout=research_wait,
            force_refresh=is_research_query
        )
    except Exception as e:
        logger.debug("Ask Chat research snapshot notice: %s", e)

    macro_note = ""
    cal_note = ""
    if deep_research_data:
        cal = deep_research_data.get("C_upcoming_news_calendar", {})
        macro = deep_research_data.get("D_macro_impact", {})
        cal_note = f"Upcoming Catalyst: {cal.get('event_name')} ({cal.get('currency')}) at {cal.get('event_time_utc')} | Forecast: {cal.get('forecast')} | Previous: {cal.get('previous')} | Blackout: {cal.get('blackout_status')}"
        macro_note = f"DXY Index: {macro.get('dxy_index')} ({macro.get('dxy_trend')}) | Monetary Regime: {macro.get('monetary_policy_regime')}"

    # Build agent evidence summary text for the LLM prompt
    agent_prompt_lines = []
    for ag in all_agents:
        ag_name = ag.get("name", ag.get("id"))
        ag_bias = ag.get("bias", "NEUTRAL")
        ag_conf = ag.get("confidence", 50)
        ag_rat = ag.get("rationale") or ""
        ag_ev = ag.get("evidence") or []
        if isinstance(ag_ev, list):
            ev_str = " | ".join(str(e) for e in ag_ev[:3])
        else:
            ev_str = str(ag_ev)
        agent_prompt_lines.append(
            f"- {ag.get('icon', '🤖')} {ag_name}: Bias={ag_bias} (Confidence={ag_conf}%) | {ag_rat} {f'| Evidence: {ev_str}' if ev_str else ''}"
        )
    all_agents_text = "\n".join(agent_prompt_lines) if agent_prompt_lines else "None reported."

    llm_prompt = f"""{history_context}Trader Query: {query}
Asset: {sym}
Requested Chart Timeframe: {tf} (normalized: {_normalize_chat_timeframe(tf)})
Consensus Trade Style: {trade_style} ({consensus_data.get('setup_timeframe', 'unavailable')} setup timeframe)
Live Market Context:
- Current Verified Price: {price_val} ({price_src}) | timestamp={price_timestamp_utc} | freshness={quote_freshness.get('status')} | age_minutes={quote_freshness.get('age_minutes')}
- Multi-Agent Fleet Direction Bias: {live_dir} ({live_bias})
- Consensus scan timestamp: {scan_timestamp or 'unavailable'} | cached={scan_cached} | fresh={consensus_is_fresh} | refresh_error={scan_error or 'none'}
- Macro & Calendar Context: {cal_note} | {macro_note}
- Approved consensus setup: {"Entry=" + str(live_entry) + ", SL=" + str(live_sl) + ", TP1=" + str(live_tp1) + ", TP2=" + str(live_tp2) + ", R:R=" + str(live_rr) if approved_setup else "None; no approved fresh setup is available"}

Multi-Agent Fleet Reports ({len(all_agents)} Registered AI Agents Active):
{all_agents_text}

Perform full institutional multi-agent trade analysis and answer the trader's query:
1. Synthesize the findings across ALL {len(all_agents)} AI AGENTS above (Technical Analyst, ICT/SMC Analyst, Market Regime, ML Forecast, Macro/News, Order Flow, Risk Guardian, Critic & Adversary).
2. Answer the trader's specific question directly, citing the relevant specialist agents where appropriate.
3. Provide deep smart causal analysis in English (synthesis_summary_en).
4. Provide clear Natural Khmer analysis (synthesis_summary_kh / វិភាគមើលជាភាសាខ្មែរ) explaining the multi-agent consensus, evidence, and capital-protection rules.
5. If an approved consensus setup is shown above, copy its exact action and price levels into trade_execution without changing them. If no approved setup is shown, action must be "HOLD" and all price levels must be null, risk_reward_ratio "N/A", and confidence null. Never invent entry, stop, target, direction, or confidence values.
Respond strictly in JSON matching the schema.
"""

    llm_res = None
    used_provider = "groq"
    used_model = "openai/gpt-oss-120b"
    used_tokens = 0
    llm_deadline = time.monotonic() + CHAT_LLM_TIMEOUT_SECONDS
    is_local_quant = prov in {"quant", "math", "fast", "builtin", "local"}

    def _llm_timeout() -> float:
        return max(0.25, min(8.0, llm_deadline - time.monotonic()))

    def _llm_time_left() -> bool:
        return llm_deadline - time.monotonic() > 0.25

    if not is_local_quant:
        _emit_progress("llm", "Synthesizing AI Intelligence", "កំពុងសំយោគចម្លើយពី AI", "RUNNING")
        chat_metrics = {
            "symbol": sym,
            "timeframe": tf,
            "verified_price": price_val,
            "consensus_direction": live_dir,
            "market_bias": live_bias,
            "trade_style": trade_style,
            "agents_active": len(all_agents),
        }

        if prov not in {"auto", "ensemble"}:
            if _llm_time_left():
                cand_res = _dispatch_chat_provider_call(
                    prov, sym, tf, llm_prompt, chat_metrics, _llm_timeout()
                )
                if cand_res:
                    llm_res = cand_res
                    meta = cand_res.get("_llm_meta") or {}
                    used_provider = meta.get("provider", prov)
                    used_model = meta.get("model", prov)
                    used_tokens = int(meta.get("tokens_used") or 0)
        else:
            cascade_order: List[str] = []
            pref = (preferred_auto_route or "").lower().strip()
            if prov == "ensemble" or pref in {"anyrouter", "ensemble"}:
                base_candidates = [
                    "anyrouter", "claude", "openai", "deepseek", "groq", "gemini", "openrouter", "freellmapi", "orcarouter"
                ]
            else:
                base_candidates = ["groq", "gemini", "openrouter", "deepseek", "anyrouter"]
                if FREELLMAPI_ENABLED and (
                    pref == "freellmapi" or (not GROQ_API_KEY and not GEMINI_API_KEY and not OPENROUTER_API_KEY)
                ):
                    base_candidates.insert(0, "freellmapi")
            if pref and pref not in {"auto", "ensemble", "quant", "math", "fast"}:
                cascade_order.append(pref)
            for c in base_candidates:
                if c not in cascade_order:
                    cascade_order.append(c)

            for cand in cascade_order:
                if not _llm_time_left():
                    break
                if cand == "freellmapi" and not FREELLMAPI_ENABLED:
                    continue
                if cand == "groq" and not GROQ_API_KEY:
                    continue
                if cand == "gemini" and not GEMINI_API_KEY:
                    continue
                if cand == "openrouter" and not OPENROUTER_API_KEY:
                    continue
                if cand == "deepseek" and not (DEEPSEEK_API_KEY or OPENROUTER_API_KEY):
                    continue
                if cand == "claude" and not (CLAUDE_API_KEY or OPENROUTER_API_KEY or ANYROUTER_API_KEY):
                    continue
                if cand == "openai" and not (OPENAI_API_KEY or OPENROUTER_API_KEY or ANYROUTER_API_KEY):
                    continue
                if cand == "anyrouter" and not ANYROUTER_API_KEY:
                    continue
                if cand == "orcarouter" and not ORCAROUTER_API_KEY:
                    continue
                if not llm_orchestrator.is_provider_available(cand):
                    continue

                cand_res = _dispatch_chat_provider_call(
                    cand, sym, tf, llm_prompt, chat_metrics, _llm_timeout()
                )
                llm_orchestrator.record_provider_result(cand, bool(cand_res))
                if cand_res:
                    llm_res = cand_res
                    meta = cand_res.get("_llm_meta") or {}
                    used_provider = meta.get("provider", cand) if prov != "ensemble" else f"ensemble ({meta.get('provider', cand)})"
                    used_model = meta.get("model", cand)
                    used_tokens = int(meta.get("tokens_used") or 0)
                    break

    total_lat = int((time.time() - t_start) * 1000)

    suggested_chips = [
        {"label_kh": f"វិភាគ {sym} ម្ដងទៀត", "label_en": f"Re-scan {sym}", "prompt": f"Analyze {sym} market structure"},
        {"label_kh": "Pre-News Research", "label_en": "Pre-News Research", "prompt": f"Pre-news deep research report for {sym}"},
        {"label_kh": "SMC / ICT & Silver Bullet", "label_en": "SMC / ICT & Silver Bullet", "prompt": f"Check SMC, FVG, SMT, and Silver Bullet on {sym}"},
        {"label_kh": "ផ្ញើរូបភាពក្រាហ្វិក", "label_en": "Upload Chart", "action": "upload_photo"},
    ]

    # If LLM succeeded:
    if llm_res:
        smart_analysis = llm_res.get("smart_analysis", {})
        if approved_setup:
            trade_execution = {
                "setup_status": "APPROVE",
                "action": live_dir,
                "entry_price": live_entry,
                "stop_loss": live_sl,
                "take_profit_1": live_tp1,
                "take_profit_2": live_tp2,
                "risk_reward_ratio": live_rr,
                "confidence": live_conf
            }
        else:
            trade_execution = {
                "setup_status": "NO_APPROVED_SETUP",
                "action": "HOLD",
                "entry_price": None,
                "stop_loss": None,
                "take_profit_1": None,
                "take_profit_2": None,
                "risk_reward_ratio": "N/A",
                "confidence": None
            }

        evidence_sections = {
            "verified_market_data": {
                "price": price_val,
                "source": price_src,
                "timestamp_utc": price_timestamp_utc,
                "freshness": quote_freshness.get("status", "UNKNOWN_TIMESTAMP"),
                "symbol": sym,
                "timeframe": tf
            },
            "calculated_indicators": {
                "market_bias": live_bias,
                "consensus_direction": live_dir,
                "approved_setup_available": bool(approved_setup),
                "trade_style": trade_style
            },
            "multi_agent_fleet": {
                "total_agents": len(all_agents),
                "bullish_count": n_bull,
                "bearish_count": n_bear,
                "neutral_count": n_neutral,
                "active_agents": [
                    {"id": a.get("id"), "name": a.get("name"), "bias": a.get("bias"), "confidence": a.get("confidence"), "icon": a.get("icon")}
                    for a in all_agents
                ]
            },
            "verified_news": {
                "upcoming_catalyst": cal_note if cal_note else None,
                "macro_regime": macro_note if macro_note else None
            },
            "ai_interpretation": {
                "summary_en": smart_analysis.get("synthesis_summary_en", ""),
                "summary_kh": smart_analysis.get("synthesis_summary_kh", "")
            },
            "unavailable_data": [
                "Tick-by-tick institutional order book depth (L2/L3 unavailable)",
                "Unverified private whisper news and social rumors"
            ]
        }
        smart_analysis["agents"] = all_agents

        return {
            "status": "SUCCESS",
            "ai_status": "SUCCESS",
            "has_photo": bool(image_base64),
            "provider": used_provider,
            "model": used_model,
            "latency_ms": total_lat,
            "tokens_used": used_tokens,
            "symbol": sym,
            "timeframe": tf,
            "market_context": market_ctx,
            "consensus_context": {
                "status": "LIVE_FRESH" if consensus_is_fresh else "STALE_OR_UNVERIFIED",
                "timestamp_utc": scan_timestamp,
                "cached": scan_cached,
                "scan_age_seconds": round(scan_age_seconds, 1) if scan_age_seconds is not None else None,
                "trade_style": trade_style,
                "setup_timeframe": consensus_data.get("setup_timeframe"),
                "refresh_error": scan_error,
            },
            "agents": all_agents,
            "agent_run_summary": agent_summary,
            "smart_analysis": smart_analysis,
            "trade_execution": trade_execution,
            "evidence_sections": evidence_sections,
            "deep_research": deep_research_data,
            "deep_research_status": deep_research_status,
            "suggested_chips": suggested_chips,
        }

    # Deterministic multi-agent synthesis fallback
    fallback_en, fallback_kh = _build_multi_agent_deterministic_synthesis(
        symbol=sym,
        timeframe=tf,
        price_val=price_val,
        all_agents=all_agents,
        live_dir=live_dir,
        live_entry=live_entry,
        live_sl=live_sl,
        live_tp1=live_tp1,
        live_tp2=live_tp2,
        live_rr=live_rr,
        live_conf=live_conf,
        approved_setup=approved_setup,
        query=query,
        deep_research=deep_research_data,
    )
    cloud_attempted = not is_local_quant
    return {
        "status": "DEGRADED" if cloud_attempted else "SUCCESS",
        "ai_status": "UNAVAILABLE" if cloud_attempted else "SUCCESS",
        "ai_warning": "Cloud AI provider unavailable. Showing deterministic quantitative analysis." if cloud_attempted else None,
        "has_photo": bool(image_base64),
        "provider": "multi_agent_fleet",
        "model": f"institutional_{len(all_agents)}_agent_engine" if all_agents else "institutional_14_agent_engine",
        "latency_ms": total_lat,
        "tokens_used": 0,
        "symbol": sym,
        "timeframe": tf,
        "market_context": market_ctx,
        "consensus_context": {
            "status": "LIVE_FRESH" if consensus_is_fresh else "STALE_OR_UNVERIFIED",
            "timestamp_utc": scan_timestamp,
            "cached": scan_cached,
            "scan_age_seconds": round(scan_age_seconds, 1) if scan_age_seconds is not None else None,
            "trade_style": trade_style,
            "setup_timeframe": consensus_data.get("setup_timeframe"),
            "refresh_error": scan_error,
        },
        "agents": all_agents,
        "agent_run_summary": agent_summary,
        "smart_analysis": {
            "synthesis_summary_en": fallback_en,
            "synthesis_summary_kh": fallback_kh,
            "agents": all_agents,
        },
        "trade_execution": {
            "action": live_dir,
            "setup_status": "APPROVE" if approved_setup else "NO_APPROVED_SETUP",
            "entry_price": live_entry,
            "stop_loss": live_sl,
            "take_profit_1": live_tp1,
            "take_profit_2": live_tp2,
            "risk_reward_ratio": live_rr,
            "confidence": live_conf
        },
        "evidence_sections": {
            "verified_market_data": {
                "price": price_val,
                "source": price_src,
                "timestamp_utc": price_timestamp_utc,
                "freshness": quote_freshness.get("status", "UNKNOWN_TIMESTAMP"),
                "symbol": sym,
                "timeframe": tf
            },
            "calculated_indicators": {
                "market_bias": live_bias,
                "consensus_direction": live_dir,
                "approved_setup_available": bool(approved_setup),
                "trade_style": trade_style
            },
            "multi_agent_fleet": {
                "total_agents": len(all_agents),
                "bullish_count": n_bull,
                "bearish_count": n_bear,
                "neutral_count": n_neutral,
                "active_agents": [
                    {"id": a.get("id"), "name": a.get("name"), "bias": a.get("bias"), "confidence": a.get("confidence"), "icon": a.get("icon")}
                    for a in all_agents
                ]
            },
            "verified_news": {
                "upcoming_catalyst": cal_note if cal_note else None,
                "macro_regime": macro_note if macro_note else None
            },
            "ai_interpretation": {
                "summary_en": fallback_en,
                "summary_kh": fallback_kh
            },
            "unavailable_data": [
                "Tick-by-tick order book depth"
            ]
        },
        "deep_research": deep_research_data,
        "deep_research_status": deep_research_status,
        "suggested_chips": suggested_chips,
    }

