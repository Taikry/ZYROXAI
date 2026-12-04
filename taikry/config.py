"""
TAIKRY AI MARKET INTELLIGENCE PRO - Configuration Module
"""
import os
import math
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

def _credential(name: str, default: str = "") -> str:
    """Ignore common template values so copied .env examples never appear connected."""
    value = os.getenv(name, default).strip()
    lowered = value.lower()
    if any(marker in lowered for marker in ("your_", "_here", "change-this", "change_this", "placeholder", "replace_me")):
        return ""
    return value

# System Info
APP_NAME = os.getenv("APP_NAME", "ZYROX AI TRADING PRO")
APP_VERSION = "2.0.0"
ENVIRONMENT = os.getenv("ENVIRONMENT", "production")
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
SECRET_KEY = _credential("SECRET_KEY")
API_KEY_HEADER = os.getenv("API_KEY_HEADER", "X-TAIKRY-API-KEY")
ADMIN_API_KEY = _credential("ADMIN_API_KEY")

# Database & Cache
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./taikry_market.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Timezone
SYSTEM_TIMEZONE = "UTC"
LOCAL_TIMEZONE = os.getenv("LOCAL_TIMEZONE", "Asia/Phnom_Penh")  # Cambodia Time (UTC+7)

# AI Providers: "auto", "claude", "openai", "gemini", "deepseek", "manus", "ensemble", "hybrid", "quant"
AI_PROVIDER = os.getenv("AI_PROVIDER", "auto").lower()

# Real AI LLM API Keys & Endpoints (Frontier Models: Claude 3.7/3.5, OpenAI o3/o1/GPT-4o, Gemini 2.5, DeepSeek V3/R1)
CLAUDE_API_KEY = _credential("CLAUDE_API_KEY", _credential("ANTHROPIC_API_KEY"))
CLAUDE_BASE_URL = os.getenv("CLAUDE_BASE_URL", "https://api.anthropic.com/v1").rstrip("/")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "").strip()
OPENAI_API_KEY = _credential("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "").strip()
GEMINI_API_KEY = _credential("GEMINI_API_KEY")
DEEPSEEK_API_KEY = _credential("DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "").strip()
OPENROUTER_API_KEY = _credential("OPENROUTER_API_KEY")
GROQ_API_KEY = _credential("GROQ_API_KEY")
MANUS_API_KEY = _credential("MANUS_API_KEY")
MANUS_API_URL = os.getenv("MANUS_API_URL", "https://api.manus.ai/v1")
ORCAROUTER_API_KEY = _credential("ORCAROUTER_API_KEY")
ORCAROUTER_BASE_URL = os.getenv("ORCAROUTER_BASE_URL", "https://api.orcarouter.ai/v1").rstrip("/")
ORCAROUTER_MODEL = os.getenv("ORCAROUTER_MODEL", "deepseek/deepseek-v4-pro-0813").strip()

# OANDA v20 is a read-only market-data source for this application.
OANDA_API_TOKEN = _credential("OANDA_API_TOKEN")
OANDA_ACCOUNT_ID = _credential("OANDA_ACCOUNT_ID")
OANDA_ENV = os.getenv("OANDA_ENV", "auto").strip().lower()

# AnyRouter Inference Integration (OpenAI-compatible)
ANYROUTER_API_KEY = _credential("ANYROUTER_API_KEY")
ANYROUTER_BASE_URL = os.getenv("ANYROUTER_BASE_URL", "https://anyrouter.dev/api/v1").rstrip("/")
ANYROUTER_TIMEOUT_SECONDS = float(os.getenv("ANYROUTER_TIMEOUT_SECONDS", "30.0"))
ANYROUTER_MAX_RETRIES = int(os.getenv("ANYROUTER_MAX_RETRIES", "2"))
ANYROUTER_SPEND_LIMIT_USD = float(os.getenv("ANYROUTER_SPEND_LIMIT_USD", "15.0"))
ANYROUTER_CONCURRENCY_LIMIT = int(os.getenv("ANYROUTER_CONCURRENCY_LIMIT", "3"))
PAID_FALLBACK_ENABLED = os.getenv("PAID_FALLBACK_ENABLED", "false").lower() in ("true", "1", "yes")


# FreeLLMAPI Integration (OpenAI-compatible unified free-tier proxy from GitHub: https://github.com/tashfeenahmed/freellmapi)
FREELLMAPI_ENABLED = os.getenv("FREELLMAPI_ENABLED", "false").lower() in ("true", "1", "yes")
FREELLMAPI_BASE_URL = os.getenv("FREELLMAPI_BASE_URL", "").rstrip("/")
FREELLMAPI_API_KEY = _credential("FREELLMAPI_API_KEY")
FREELLMAPI_TIMEOUT_SECONDS = float(os.getenv("FREELLMAPI_TIMEOUT_SECONDS", "30.0"))
FREELLMAPI_DEFAULT_MODEL = os.getenv("FREELLMAPI_DEFAULT_MODEL", "deepseek-r1")

# Multi-Agent Role Model Registry (Configurable AnyRouter or native model IDs)
ORCHESTRATOR_MODEL = os.getenv("ORCHESTRATOR_MODEL", "")
REASONING_MODEL = os.getenv("REASONING_MODEL", "")
FAST_MODEL = os.getenv("FAST_MODEL", "")
CRITIC_MODEL = os.getenv("CRITIC_MODEL", "")
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "")

def get_configured_llms() -> List[str]:
    """Returns a list of LLM providers that currently have active API keys."""
    active: List[str] = []
    if GROQ_API_KEY:
        active.append("groq")
    if OPENROUTER_API_KEY:
        active.append("openrouter")
    if CLAUDE_API_KEY:
        active.append("claude")
    if OPENAI_API_KEY:
        active.append("openai")
    if GEMINI_API_KEY:
        active.append("gemini")
    if DEEPSEEK_API_KEY:
        active.append("deepseek")
    if ORCAROUTER_API_KEY:
        active.append("orcarouter")
    if MANUS_API_KEY:
        active.append("manus")
    if ANYROUTER_API_KEY:
        active.append("anyrouter")
    if FREELLMAPI_ENABLED and FREELLMAPI_BASE_URL:
        active.append("freellmapi")
    return active

# Telegram Configuration
TELEGRAM_ENABLED: bool = os.getenv("TELEGRAM_ENABLED", "true").strip().lower() in ("true", "1", "yes")
TELEGRAM_BOT_TOKEN = _credential("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
TELEGRAM_ADMIN_IDS: List[int] = [
    int(x.strip()) for x in os.getenv("TELEGRAM_ADMIN_IDS", "").split(",") if x.strip()
]
TELEGRAM_WEBAPP_URL = os.getenv("TELEGRAM_WEBAPP_URL", "")
VIP_TELEGRAM_CHAT_ID = os.getenv("VIP_TELEGRAM_CHAT_ID", "")
BAKONG_KHQR_ACCOUNT = os.getenv("BAKONG_KHQR_ACCOUNT", "")
BAKONG_API_URL = os.getenv("BAKONG_API_URL", "https://api-bakong.nbc.gov.kh").strip().rstrip("/")
BAKONG_API_TOKEN = _credential("BAKONG_API_TOKEN", os.getenv("BAKONG_DEVELOPER_TOKEN", ""))
BAKONG_ACCOUNT_ID = os.getenv("BAKONG_ACCOUNT_ID", os.getenv("BAKONG_KHQR_ACCOUNT", "")).strip()
BAKONG_MERCHANT_NAME = os.getenv("BAKONG_MERCHANT_NAME", "ZYROX AI").strip()
BAKONG_MERCHANT_CITY = os.getenv("BAKONG_MERCHANT_CITY", "Phnom Penh").strip()
BAKONG_CURRENCY = os.getenv("BAKONG_CURRENCY", "USD").strip().upper()
USDT_TRC20_WALLET = os.getenv("USDT_TRC20_WALLET", "")
TELEGRAM_ADMIN_USERNAME = os.getenv("TELEGRAM_ADMIN_USERNAME", "")
TELEGRAM_BOT_USERNAME = os.getenv("TELEGRAM_BOT_USERNAME", "")
TELEGRAM_WEBHOOK_SECRET = _credential("TELEGRAM_WEBHOOK_SECRET")

# Telegram Login OpenID Connect (OIDC) Authorization Code Flow with PKCE
TELEGRAM_LOGIN_CLIENT_ID = os.getenv("TELEGRAM_LOGIN_CLIENT_ID", "").strip() or "9126829027"
TELEGRAM_LOGIN_CLIENT_SECRET = _credential("TELEGRAM_LOGIN_CLIENT_SECRET") or _credential("TELEGRAM_BOT_TOKEN")
TELEGRAM_LOGIN_REDIRECT_URI = os.getenv("TELEGRAM_LOGIN_REDIRECT_URI", "").strip()
TELEGRAM_LOGIN_ISSUER = os.getenv("TELEGRAM_LOGIN_ISSUER", "https://oauth.telegram.org").strip()
TELEGRAM_LOGIN_JWKS_URI = os.getenv("TELEGRAM_LOGIN_JWKS_URI", "https://oauth.telegram.org/.well-known/jwks.json").strip()
TELEGRAM_LOGIN_BOT_USERNAME = os.getenv("TELEGRAM_LOGIN_BOT_USERNAME", "zyroxloginbot").strip().lstrip("@") or "zyroxloginbot"

# Signal Delivery Policy:
# Telegram strictly dispatches primary AI signals (capped at 4/4 per day); lifecycle transitions (TP/SL/BE) are kept in local UI/database only
TELEGRAM_SEND_LIFECYCLE_EVENTS: bool = os.getenv("TELEGRAM_SEND_LIFECYCLE_EVENTS", "false").strip().lower() in ("true", "1", "yes")
PUBLIC_APP_URL = os.getenv("PUBLIC_APP_URL", os.getenv("RENDER_EXTERNAL_URL", "")).strip().rstrip("/")
CORS_ALLOWED_ORIGINS = os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000")
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "")
SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() in ("true", "1", "yes")

# Make.com Webhooks (Configured via environment variables only)
MAKE_WEBHOOK_URL = os.getenv("MAKE_WEBHOOK_URL", "")
MAKE_CRITICAL_ALERT_WEBHOOK = os.getenv("MAKE_CRITICAL_ALERT_WEBHOOK", MAKE_WEBHOOK_URL)
MAKE_PAPER_TRADE_WEBHOOK = os.getenv("MAKE_PAPER_TRADE_WEBHOOK", MAKE_WEBHOOK_URL)

# Windows MT5 Bridge Configuration
MT5_BRIDGE_TOKEN = _credential("MT5_BRIDGE_TOKEN")
MT5_BRIDGE_ENABLED = os.getenv("MT5_BRIDGE_ENABLED", "true").lower() in ("true", "1", "yes")
MT5_BRIDGE_STALE_SECONDS = int(os.getenv("MT5_BRIDGE_STALE_SECONDS", "30"))
MAX_DAILY_XAUUSD_SIGNALS = int(os.getenv("MAX_DAILY_XAUUSD_SIGNALS", "4"))
DEFAULT_STRATEGY_VERSION = os.getenv("DEFAULT_STRATEGY_VERSION", "ZYROX-SMC-V2.1")

# 24/7 Monitoring Engine Parameters
DEFAULT_TIMEFRAME = os.getenv("DEFAULT_TIMEFRAME", "M15")
MONITORING_INTERVAL_MINUTES = int(os.getenv("MONITORING_INTERVAL_MINUTES", "15"))
COOLDOWN_MINUTES = int(os.getenv("COOLDOWN_MINUTES", "15"))
MIN_CONFIDENCE_THRESHOLD = int(os.getenv("MIN_CONFIDENCE_THRESHOLD", "80"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
BACKOFF_BASE_SECONDS = float(os.getenv("BACKOFF_BASE_SECONDS", "2.0"))

# ZYROX AI V6 Confirmed Production Admin Settings
MARKET_SYMBOL = os.getenv("MARKET_SYMBOL", "XAUUSD").strip().upper()
ANALYSIS_INTERVAL_MINUTES = int(os.getenv("ANALYSIS_INTERVAL_MINUTES", "15"))
MINIMUM_BUY_SCORE = int(os.getenv("MINIMUM_BUY_SCORE", "75"))
MINIMUM_SELL_SCORE = int(os.getenv("MINIMUM_SELL_SCORE", "75"))
TELEGRAM_DAILY_SIGNAL_LIMIT = int(os.getenv("TELEGRAM_DAILY_SIGNAL_LIMIT", "4"))
AUTO_TRADE_EXECUTION = os.getenv("AUTO_TRADE_EXECUTION", "false").lower() in ("true", "1", "yes")

# Research & Paper Trading Risk Limits (Configurable limits, no guarantees)
def _finite_env_float(name: str, default: float, minimum: float, maximum: Optional[float] = None) -> float:
    """Read a finite bounded numeric setting, falling back safely on invalid input."""
    try:
        value = float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default
    if not math.isfinite(value) or value < minimum or (maximum is not None and value > maximum):
        return default
    return value


INITIAL_PAPER_BALANCE = _finite_env_float("INITIAL_PAPER_BALANCE", 100000.0, 1.0)
MAX_RISK_PER_TRADE_PERCENT = 2.0
RISK_PER_TRADE_PERCENT = _finite_env_float("RISK_PER_TRADE_PERCENT", 0.5, 0.1, MAX_RISK_PER_TRADE_PERCENT)
MIN_RISK_REWARD_RATIO = _finite_env_float("MIN_RISK_REWARD_RATIO", 1.1, 1.0)
MAX_DAILY_LOSS_PERCENT = _finite_env_float("MAX_DAILY_LOSS_PERCENT", 2.5, 0.1, 100.0)
MAX_SIMULTANEOUS_POSITIONS = int(os.getenv("MAX_SIMULTANEOUS_POSITIONS", "3"))
SLIPPAGE_PIPS = float(os.getenv("SLIPPAGE_PIPS", "1.0"))
COMMISSION_PER_LOT = float(os.getenv("COMMISSION_PER_LOT", "7.0")) # $7 per standard round-turn lot

# =====================================================================
TP1_RISK_REWARD_RATIO = 1.0
TP2_RISK_REWARD_RATIO = 2.0
TP3_RISK_REWARD_RATIO = 3.0

# Selectable Risk Profiles & Adaptive Analysis Options
# =====================================================================
RISK_PROFILES: Dict[str, Dict[str, Any]] = {
    "CONSERVATIVE": {
        "id": "CONSERVATIVE",
        "name": "Conservative",
        "name_kh": "ប្រុងប្រយ័ត្នខ្ពស់",
        "badge": "🛡️ Conservative",
        "badge_kh": "🛡️ ប្រុងប្រយ័ត្នខ្ពស់",
        "risk_per_trade_percent": 0.25,
        "min_risk_reward_ratio": 1.5,
        "tp1_rr": 1.5,
        "tp2_rr": 2.5,
        "tp3_rr": 3.5,
        "min_ai_score": 78,
        "max_spread_pct": 0.15,
        "news_filter_mode": "STRICT",
        "directional_share_threshold": 0.65,
        "description": "Maximum capital preservation. Requires 1:1.5+ R:R, 78%+ AI consensus score, and strict news lockout.",
        "description_kh": "ការពារដើមទុនជាចម្បង។ ទាមទារ R:R យ៉ាងតិច 1:1.5 ពិន្ទុ AI 78% ឡើង និងផ្អាកជួញដូរពេលមានព័ត៌មានធំៗ។"
    },
    "BALANCED": {
        "id": "BALANCED",
        "name": "Balanced",
        "name_kh": "តុល្យភាពស្ដង់ដារ",
        "badge": "⚖️ Balanced",
        "badge_kh": "⚖️ តុល្យភាពស្ដង់ដារ",
        "risk_per_trade_percent": 0.50,
        "min_risk_reward_ratio": 1.0,
        "tp1_rr": TP1_RISK_REWARD_RATIO,
        "tp2_rr": TP2_RISK_REWARD_RATIO,
        "tp3_rr": TP3_RISK_REWARD_RATIO,
        "min_ai_score": 68,
        "max_spread_pct": 0.20,
        "news_filter_mode": "STANDARD",
        "directional_share_threshold": 0.55,
        "description": "Standard Risk Management target ladder: TP1 1:1, TP2 1:2, TP3 1:3 with 68%+ AI confluence and 20% spread buffer.",
        "description_kh": "ការកំណត់ស្ដង់ដារ Risk Management: TP1 1:1, TP2 1:2, TP3 1:3, ពិន្ទុ AI 68% ឡើង និង Spread 20% នៃ Stop Loss។"
    },
    "AGGRESSIVE": {
        "id": "AGGRESSIVE",
        "name": "Aggressive / Scalp",
        "name_kh": "សកម្ម / ស្វែងរកឱកាសច្រើន (Scalp)",
        "badge": "🚀 Aggressive / Scalp",
        "badge_kh": "🚀 សកម្ម / ឱកាសច្រើន",
        "risk_per_trade_percent": 1.00,
        "min_risk_reward_ratio": 1.0,
        "tp1_rr": TP1_RISK_REWARD_RATIO,
        "tp2_rr": TP2_RISK_REWARD_RATIO,
        "tp3_rr": TP3_RISK_REWARD_RATIO,
        "min_ai_score": 60,
        "max_spread_pct": 0.25,
        "news_filter_mode": "FLEXIBLE",
        "directional_share_threshold": 0.50,
        "description": "Dynamic scalp & momentum mode. TP1 1:1, TP2 1:2, TP3 1:3 ladder with 60%+ AI confluence and 15m news buffer.",
        "description_kh": "របៀប Scalp និងចាប់យកឱកាសលឿន។ កម្រិត TP1 1:1, TP2 1:2, TP3 1:3, ពិន្ទុ AI 60% ឡើង និងគម្លាតដំណឹង ១៥នាទី។"
    },
    "CUSTOM": {
        "id": "CUSTOM",
        "name": "Custom Tuning",
        "name_kh": "កំណត់តាមបំណង",
        "badge": "⚙️ Custom",
        "badge_kh": "⚙️ កំណត់តាមបំណង",
        "risk_per_trade_percent": 0.50,
        "min_risk_reward_ratio": 1.0,
        "tp1_rr": TP1_RISK_REWARD_RATIO,
        "tp2_rr": TP2_RISK_REWARD_RATIO,
        "tp3_rr": TP3_RISK_REWARD_RATIO,
        "min_ai_score": 68,
        "max_spread_pct": 0.20,
        "news_filter_mode": "STANDARD",
        "directional_share_threshold": 0.55,
        "description": "Trader-defined custom risk limits and 1:1 / 1:2 / 1:3 target thresholds.",
        "description_kh": "ការកំណត់កម្រិតហានិភ័យ និង R:R 1:1 / 1:2 / 1:3 ដោយផ្ទាល់តាមចិត្តអ្នកជួញដូរ។"
    }
}

def get_risk_profile(mode: Optional[str] = None, overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    norm_mode = str(mode or "BALANCED").strip().upper()
    if norm_mode not in RISK_PROFILES:
        norm_mode = "BALANCED"
    profile = dict(RISK_PROFILES[norm_mode])
    if overrides and isinstance(overrides, dict):
        if "risk_per_trade_percent" in overrides:
            try:
                val = float(overrides["risk_per_trade_percent"])
                if 0.05 <= val <= MAX_RISK_PER_TRADE_PERCENT:
                    profile["risk_per_trade_percent"] = val
            except (TypeError, ValueError):
                pass
        if "min_risk_reward_ratio" in overrides:
            try:
                val = float(overrides["min_risk_reward_ratio"])
                if 1.0 <= val <= 10.0:
                    profile["min_risk_reward_ratio"] = val
            except (TypeError, ValueError):
                pass
        if "min_ai_score" in overrides:
            try:
                val = int(overrides["min_ai_score"])
                if 50 <= val <= 95:
                    profile["min_ai_score"] = val
            except (TypeError, ValueError):
                pass
        if "max_spread_pct" in overrides:
            try:
                val = float(overrides["max_spread_pct"])
                if 0.05 <= val <= 0.50:
                    profile["max_spread_pct"] = val
            except (TypeError, ValueError):
                pass
        if "news_filter_mode" in overrides:
            nmode = str(overrides["news_filter_mode"]).strip().upper()
            if nmode in {"STRICT", "STANDARD", "FLEXIBLE", "OFF"}:
                profile["news_filter_mode"] = nmode
    return profile


# Market Watchlist Specification
# Priority 1: XAUUSD (Gold)
PRIMARY_SYMBOL = "XAUUSD"

# TradingView Reference Instrument Alignment Mode for Gold:
# "SPOT" (Default): References TradingView Spot Gold (OANDA:XAUUSD / TVC:GOLD).
#   Ingests physical LBMA-backed gold troy ounce spot feed (PAXG-USD / XAUT-USD).
# "FUTURES": References TradingView CME COMEX Gold Futures (COMEX:GC1!).
#   Ingests CME COMEX Gold Futures (GC=F).
XAUUSD_PRICE_REFERENCE = os.getenv("XAUUSD_PRICE_REFERENCE", "SPOT").upper()

WATCHLIST: List[Dict[str, Any]] = [
    # --- Priority 1: Gold / Precious Metals ---
    {
        "symbol": "XAUUSD",
        "ticker_yahoo": "PAXG-USD" if XAUUSD_PRICE_REFERENCE == "SPOT" else "GC=F",
        "ticker_yahoo_spot": "PAXG-USD",
        "ticker_yahoo_futures": "GC=F",
        "tv_reference_symbol": "OANDA:XAUUSD" if XAUUSD_PRICE_REFERENCE == "SPOT" else "COMEX:GC1!",
        "tv_symbol_spot": "OANDA:XAUUSD",
        "tv_symbol_futures": "COMEX:GC1!",
        "quote_type": "SPOT_MID" if XAUUSD_PRICE_REFERENCE == "SPOT" else "FUTURES_LAST",
        "provider_display": "OANDA (Spot)" if XAUUSD_PRICE_REFERENCE == "SPOT" else "CME COMEX (GC=F)",
        "binance_symbol": "PAXGUSDT",
        "name": "Gold / US Dollar",
        "category": "Commodities",
        "priority": 1,
        "decimals": 2,
        "pip_value": 0.10,
        "lot_size": 100,  # 1 lot = 100 oz Gold
        "spread_estimate": 0.25
    },
    {
        "symbol": "XAGUSD",
        "ticker_yahoo": "SI=F",
        "binance_symbol": None,
        "name": "Silver / US Dollar",
        "category": "Commodities",
        "priority": 1,
        "decimals": 3,
        "pip_value": 0.01,
        "lot_size": 5000,
        "spread_estimate": 0.03
    },
    # --- Priority 2: Major & Cross Forex Pairs ---
    {
        "symbol": "EURUSD",
        "ticker_yahoo": "EURUSD=X",
        "binance_symbol": "EURUSDT",
        "name": "Euro / US Dollar",
        "category": "Forex",
        "priority": 2,
        "decimals": 5,
        "pip_value": 0.0001,
        "lot_size": 100000,
        "spread_estimate": 0.00015
    },
    {
        "symbol": "GBPUSD",
        "ticker_yahoo": "GBPUSD=X",
        "binance_symbol": "GBPUSDT",
        "name": "British Pound / US Dollar",
        "category": "Forex",
        "priority": 2,
        "decimals": 5,
        "pip_value": 0.0001,
        "lot_size": 100000,
        "spread_estimate": 0.0002
    },
    {
        "symbol": "USDJPY",
        "ticker_yahoo": "USDJPY=X",
        "binance_symbol": None,
        "name": "US Dollar / Japanese Yen",
        "category": "Forex",
        "priority": 2,
        "decimals": 3,
        "pip_value": 0.01,
        "lot_size": 100000,
        "spread_estimate": 0.015
    },
    {
        "symbol": "AUDUSD",
        "ticker_yahoo": "AUDUSD=X",
        "binance_symbol": "AUDUSDT",
        "name": "Australian Dollar / US Dollar",
        "category": "Forex",
        "priority": 2,
        "decimals": 5,
        "pip_value": 0.0001,
        "lot_size": 100000,
        "spread_estimate": 0.00018
    },
    {
        "symbol": "NZDUSD",
        "ticker_yahoo": "NZDUSD=X",
        "binance_symbol": None,
        "name": "New Zealand Dollar / US Dollar",
        "category": "Forex",
        "priority": 2,
        "decimals": 5,
        "pip_value": 0.0001,
        "lot_size": 100000,
        "spread_estimate": 0.0002
    },
    {
        "symbol": "USDCAD",
        "ticker_yahoo": "CAD=X",
        "binance_symbol": None,
        "name": "US Dollar / Canadian Dollar",
        "category": "Forex",
        "priority": 2,
        "decimals": 5,
        "pip_value": 0.0001,
        "lot_size": 100000,
        "spread_estimate": 0.0002
    },
    {
        "symbol": "USDCHF",
        "ticker_yahoo": "CHF=X",
        "binance_symbol": None,
        "name": "US Dollar / Swiss Franc",
        "category": "Forex",
        "priority": 2,
        "decimals": 5,
        "pip_value": 0.0001,
        "lot_size": 100000,
        "spread_estimate": 0.0002
    },
    {
        "symbol": "EURJPY",
        "ticker_yahoo": "EURJPY=X",
        "binance_symbol": None,
        "name": "Euro / Japanese Yen",
        "category": "Forex",
        "priority": 2,
        "decimals": 3,
        "pip_value": 0.01,
        "lot_size": 100000,
        "spread_estimate": 0.02
    },
    {
        "symbol": "GBPJPY",
        "ticker_yahoo": "GBPJPY=X",
        "binance_symbol": None,
        "name": "British Pound / Japanese Yen",
        "category": "Forex",
        "priority": 2,
        "decimals": 3,
        "pip_value": 0.01,
        "lot_size": 100000,
        "spread_estimate": 0.025
    },
    # --- Priority 3: Major Liquid Cryptocurrencies ---
    {
        "symbol": "BTCUSDT",
        "ticker_yahoo": "BTC-USD",
        "binance_symbol": "BTCUSDT",
        "name": "Bitcoin / Tether",
        "category": "Crypto",
        "priority": 3,
        "decimals": 2,
        "pip_value": 1.0,
        "lot_size": 1,
        "spread_estimate": 1.5
    },
    {
        "symbol": "ETHUSDT",
        "ticker_yahoo": "ETH-USD",
        "binance_symbol": "ETHUSDT",
        "name": "Ethereum / Tether",
        "category": "Crypto",
        "priority": 3,
        "decimals": 2,
        "pip_value": 0.1,
        "lot_size": 1,
        "spread_estimate": 0.2
    },
    {
        "symbol": "BNBUSDT",
        "ticker_yahoo": "BNB-USD",
        "binance_symbol": "BNBUSDT",
        "name": "BNB / Tether",
        "category": "Crypto",
        "priority": 3,
        "decimals": 2,
        "pip_value": 0.1,
        "lot_size": 1,
        "spread_estimate": 0.1
    },
    {
        "symbol": "SOLUSDT",
        "ticker_yahoo": "SOL-USD",
        "binance_symbol": "SOLUSDT",
        "name": "Solana / Tether",
        "category": "Crypto",
        "priority": 3,
        "decimals": 2,
        "pip_value": 0.01,
        "lot_size": 1,
        "spread_estimate": 0.05
    },
    {
        "symbol": "XRPUSDT",
        "ticker_yahoo": "XRP-USD",
        "binance_symbol": "XRPUSDT",
        "name": "Ripple / Tether",
        "category": "Crypto",
        "priority": 3,
        "decimals": 4,
        "pip_value": 0.0001,
        "lot_size": 1,
        "spread_estimate": 0.0005
    },
    {
        "symbol": "DOGEUSDT",
        "ticker_yahoo": "DOGE-USD",
        "binance_symbol": "DOGEUSDT",
        "name": "Dogecoin / Tether",
        "category": "Crypto",
        "priority": 3,
        "decimals": 4,
        "pip_value": 0.0001,
        "lot_size": 100,
        "spread_estimate": 0.0002
    },
    {
        "symbol": "ADAUSDT",
        "ticker_yahoo": "ADA-USD",
        "binance_symbol": "ADAUSDT",
        "name": "Cardano / Tether",
        "category": "Crypto",
        "priority": 3,
        "decimals": 4,
        "pip_value": 0.0001,
        "lot_size": 10,
        "spread_estimate": 0.0003
    },
    {
        "symbol": "AVAXUSDT",
        "ticker_yahoo": "AVAX-USD",
        "binance_symbol": "AVAXUSDT",
        "name": "Avalanche / Tether",
        "category": "Crypto",
        "priority": 3,
        "decimals": 2,
        "pip_value": 0.01,
        "lot_size": 1,
        "spread_estimate": 0.02
    },
    {
        "symbol": "LINKUSDT",
        "ticker_yahoo": "LINK-USD",
        "binance_symbol": "LINKUSDT",
        "name": "Chainlink / Tether",
        "category": "Crypto",
        "priority": 3,
        "decimals": 2,
        "pip_value": 0.01,
        "lot_size": 1,
        "spread_estimate": 0.02
    },
    {
        "symbol": "SUIUSDT",
        "ticker_yahoo": "SUI20947-USD",
        "binance_symbol": "SUIUSDT",
        "name": "Sui / Tether",
        "category": "Crypto",
        "priority": 3,
        "decimals": 4,
        "pip_value": 0.0001,
        "lot_size": 10,
        "spread_estimate": 0.0005
    }
]

# Enrich all WATCHLIST entries with normalized TradingView and provider metadata
for _w in WATCHLIST:
    if "tv_reference_symbol" not in _w:
        if _w["symbol"] == "XAGUSD":
            _w["tv_reference_symbol"] = "OANDA:XAGUSD"
            _w["quote_type"] = "SPOT_MID"
            _w["provider_display"] = "OANDA (Silver)"
        elif _w.get("category") == "Crypto" or "USDT" in _w["symbol"]:
            _w["tv_reference_symbol"] = f"BINANCE:{_w['symbol']}"
            _w["quote_type"] = "CRYPTO_SPOT"
            _w["provider_display"] = "Binance"
        elif _w.get("category") == "Forex":
            _w["tv_reference_symbol"] = f"FX:{_w['symbol']}"
            _w["quote_type"] = "SPOT_MID"
            _w["provider_display"] = f"FX ({_w['symbol']})"
        else:
            _w["tv_reference_symbol"] = f"OANDA:{_w['symbol']}"
            _w["quote_type"] = "SPOT_MID"
            _w["provider_display"] = "OANDA"

TIMEFRAMES = ["D1", "H4", "H1", "M30", "M15", "M5"]
PRIMARY_ANALYSIS_TIMEFRAMES = ["D1", "H4", "H1", "M15", "M5"]

def get_symbol_config(symbol: str) -> Dict[str, Any]:
    norm = symbol.upper().replace("/", "").replace("-", "")
    for item in WATCHLIST:
        if item["symbol"] == norm:
            return item
    # Fallback default
    return {
        "symbol": norm,
        "ticker_yahoo": f"{norm}=X",
        "binance_symbol": norm if "USDT" in norm else None,
        "tv_reference_symbol": f"BINANCE:{norm}" if "USDT" in norm else f"FX:{norm}",
        "quote_type": "CRYPTO_SPOT" if "USDT" in norm else "SPOT_MID",
        "provider_display": "Binance" if "USDT" in norm else "FX",
        "name": norm,
        "category": "Forex",
        "priority": 2,
        "decimals": 4,
        "pip_value": 0.0001,
        "lot_size": 100000,
        "spread_estimate": 0.0002
    }
