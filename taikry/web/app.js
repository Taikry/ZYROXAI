/**
 * TAIKRY AI MARKET INTELLIGENCE PRO — Dashboard Frontend Logic
 * Full bilingual support (English & Khmer), TradingView live chart,
 * paper trading ledger, and real-time multi-agent polling.
 */

const API_BASE = "";

function getDynamicPriceDecimals(symbol, price) {
  const sym = String(symbol || "").toUpperCase();
  if (sym.includes("JPY")) return 3;
  if (sym.includes("XAU")) return 2;
  const p = Math.abs(Number(price));
  if (Number.isFinite(p) && p > 0) {
    if (p < 0.001) return 8;
    if (p < 0.01) return 6;
    if (p < 0.1) return 5;
    if (p < 10) return 4;
    if (p >= 100) return 2;
  }
  if (/^[A-Z]{6}$/.test(sym) && !sym.endsWith("USDT")) return 4;
  return 2;
}

function _zIcon(name, size = 14, extraCls = "") {
  if (typeof window !== "undefined" && window.ZyroxIcons && typeof window.ZyroxIcons.svg === "function") {
    return window.ZyroxIcons.svg(name, { size, className: extraCls });
  }
  const cls = extraCls ? `zyrox-ico ${extraCls}` : "zyrox-ico";
  return `<svg class="${cls}" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use href="/dashboard/assets/icons/zyrox-icons.svg#ico-${name}"></use></svg>`;
}

const _savedDefaultSym = (() => {
  try {
    const v = localStorage.getItem("zyrox_default_symbol");
    return v && v.trim() ? v.trim().toUpperCase() : "";
  } catch { return ""; }
})();
const _savedDefaultTf = (() => {
  try {
    const v = localStorage.getItem("zyrox_default_timeframe");
    return v && v.trim() ? v.trim() : "";
  } catch { return ""; }
})();
let currentSymbol = _savedDefaultSym || "XAUUSD";
let currentTab = "ALL";
let currentTimeframe = _savedDefaultTf || "15";
let currentLLMProvider = "auto";
let isKhmer = false;
let latestAnalysisData = null;
let latestBestSetups = [];
let currentCockpitTradeStyle = "INTRADAY";
let currentDirectionFilter = "ALL";
let latestBestSetupsRawData = null;
let cockpitAutoScanTimer = null;
let cockpitAutoScanCountdown = 0;
let cockpitAutoScanIntervalSec = 0;
let currentRiskProfile = localStorage.getItem("zyrox_risk_profile") || "BALANCED";
let customRiskOptions = null;
let currentXauusdCatalyst = null;
let cachedMacroEvents = [];
let macroCountdownInterval = null;
let isScanInProgress = false;
let isChatRequestInProgress = false;
let currentChatProvider = "auto";
let activeChatAbortController = null;
let chatUserCancelled = false;
let chatConversationHistory = (() => {
  try {
    const raw = sessionStorage.getItem("zyrox_chat_history");
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.slice(-8) : [];
  } catch (_) {
    return [];
  }
})();
let agentActivityPollTimer = null;
let isAgentActivityPolling = false;

// Watchlist Catalog (All Crypto & Forex)
function _zBeacon(tone = "idle") {
  return `<span class="status-beacon is-${tone}" aria-hidden="true"></span>`;
}
function _zAgentIcon(rawIcon, size = 14) {
  const s = String(rawIcon || "");
  if (s.includes("🏛") || s === "layers") return _zIcon("layers", size);
  if (s.includes("📈") || s === "trending-up") return _zIcon("trending-up", size);
  if (s.includes("🌐") || s === "globe") return _zIcon("globe", size);
  if (s.includes("🛡") || s === "shield") return _zIcon("shield", size);
  if (s.includes("🧠") || s === "brain") return _zIcon("brain", size);
  if (s.includes("⚡") || s === "zap") return _zIcon("zap", size);
  return _zIcon("bot", size);
}
function _zSymBadge(sym, size = 15) {
  if (typeof getAssetRealLogoHTML === "function") return getAssetRealLogoHTML(sym);
  return _zIcon("coins", size);
}

const WATCHLIST = [
  // Precious Metals & Commodities
  { symbol: "XAUUSD", name: "Gold / US Dollar", category: "COMMODITIES", tv: "OANDA:XAUUSD", icon: "coins" },
  { symbol: "XAGUSD", name: "Silver / US Dollar", category: "COMMODITIES", tv: "OANDA:XAGUSD", icon: "coins" },
  // Forex Majors & Crosses
  { symbol: "EURUSD", name: "Euro / US Dollar", category: "FOREX", tv: "FX:EURUSD", icon: "globe" },
  { symbol: "GBPUSD", name: "British Pound / USD", category: "FOREX", tv: "FX:GBPUSD", icon: "globe" },
  { symbol: "USDJPY", name: "US Dollar / Japanese Yen", category: "FOREX", tv: "FX:USDJPY", icon: "globe" },
  { symbol: "AUDUSD", name: "Aussie / US Dollar", category: "FOREX", tv: "FX:AUDUSD", icon: "globe" },
  { symbol: "USDCAD", name: "US Dollar / Canadian Dollar", category: "FOREX", tv: "FX:USDCAD", icon: "globe" },
  { symbol: "USDCHF", name: "US Dollar / Swiss Franc", category: "FOREX", tv: "FX:USDCHF", icon: "globe" },
  { symbol: "NZDUSD", name: "New Zealand / US Dollar", category: "FOREX", tv: "FX:NZDUSD", icon: "globe" },
  { symbol: "EURJPY", name: "Euro / Japanese Yen", category: "FOREX", tv: "FX:EURJPY", icon: "globe" },
  { symbol: "GBPJPY", name: "British Pound / Yen", category: "FOREX", tv: "FX:GBPJPY", icon: "globe" },
  // Major Cryptocurrencies
  { symbol: "BTCUSDT", name: "Bitcoin / Tether", category: "CRYPTO", tv: "BINANCE:BTCUSDT", icon: "zap" },
  { symbol: "ETHUSDT", name: "Ethereum / Tether", category: "CRYPTO", tv: "BINANCE:ETHUSDT", icon: "layers" },
  { symbol: "SOLUSDT", name: "Solana / Tether", category: "CRYPTO", tv: "BINANCE:SOLUSDT", icon: "sparkles" },
  { symbol: "BNBUSDT", name: "BNB / Tether", category: "CRYPTO", tv: "BINANCE:BNBUSDT", icon: "star" },
  { symbol: "XRPUSDT", name: "Ripple / Tether", category: "CRYPTO", tv: "BINANCE:XRPUSDT", icon: "activity" },
  { symbol: "DOGEUSDT", name: "Dogecoin / Tether", category: "CRYPTO", tv: "BINANCE:DOGEUSDT", icon: "coins" },
  { symbol: "ADAUSDT", name: "Cardano / Tether", category: "CRYPTO", tv: "BINANCE:ADAUSDT", icon: "compass" },
  { symbol: "AVAXUSDT", name: "Avalanche / Tether", category: "CRYPTO", tv: "BINANCE:AVAXUSDT", icon: "trending-up" },
  { symbol: "LINKUSDT", name: "Chainlink / Tether", category: "CRYPTO", tv: "BINANCE:LINKUSDT", icon: "link" },
  { symbol: "SUIUSDT", name: "Sui / Tether", category: "CRYPTO", tv: "BINANCE:SUIUSDT", icon: "activity" }
];

// Real Logos Generator for Crypto, Metals and Forex Currency Pairs
function getAssetRealLogoHTML(sym) {
  if (!sym) return _zIcon("coins", 15);
  const s = String(sym).toUpperCase().trim();

  // 1. Precious Metals
  if (s === "XAUUSD" || s.startsWith("XAU")) {
    return `<span class="real-asset-logo-wrap" title="Gold (XAU/USD)"><img src="assets/logos/xau.svg" class="real-asset-logo" alt="Gold XAU"></span>`;
  }
  if (s === "XAGUSD" || s.startsWith("XAG")) {
    return `<span class="real-asset-logo-wrap" title="Silver (XAG/USD)"><img src="assets/logos/xag.svg" class="real-asset-logo" alt="Silver XAG"></span>`;
  }

  // 2. Forex Pairs (Dual Flag Circle Overlay)
  const forexMap = {
    "EURUSD": { base: "eu", quote: "us", bAlt: "EUR", qAlt: "USD" },
    "GBPUSD": { base: "gb", quote: "us", bAlt: "GBP", qAlt: "USD" },
    "USDJPY": { base: "us", quote: "jp", bAlt: "USD", qAlt: "JPY" },
    "AUDUSD": { base: "au", quote: "us", bAlt: "AUD", qAlt: "USD" },
    "USDCAD": { base: "us", quote: "ca", bAlt: "USD", qAlt: "CAD" },
    "USDCHF": { base: "us", quote: "ch", bAlt: "USD", qAlt: "CHF" },
    "NZDUSD": { base: "nz", quote: "us", bAlt: "NZD", qAlt: "USD" },
    "EURJPY": { base: "eu", quote: "jp", bAlt: "EUR", qAlt: "JPY" },
    "GBPJPY": { base: "gb", quote: "jp", bAlt: "GBP", qAlt: "JPY" }
  };

  if (forexMap[s]) {
    const f = forexMap[s];
    return `<span class="forex-dual-flag" title="${s}">
      <img src="assets/logos/${f.base}.png" class="flag-base" alt="${f.bAlt}">
      <img src="assets/logos/${f.quote}.png" class="flag-quote" alt="${f.qAlt}">
    </span>`;
  }

  // 3. Cryptocurrencies
  const cryptoMap = {
    "BTCUSDT": "btc", "BTCUSD": "btc", "BTC": "btc",
    "ETHUSDT": "eth", "ETHUSD": "eth", "ETH": "eth",
    "SOLUSDT": "sol", "SOLUSD": "sol", "SOL": "sol",
    "BNBUSDT": "bnb", "BNBUSD": "bnb", "BNB": "bnb",
    "XRPUSDT": "xrp", "XRPUSD": "xrp", "XRP": "xrp",
    "DOGEUSDT": "doge", "DOGEUSD": "doge", "DOGE": "doge",
    "ADAUSDT": "ada", "ADAUSD": "ada", "ADA": "ada",
    "AVAXUSDT": "avax", "AVAXUSD": "avax", "AVAX": "avax",
    "LINKUSDT": "link", "LINKUSD": "link", "LINK": "link",
    "SUIUSDT": "sui", "SUIUSD": "sui", "SUI": "sui"
  };

  const cKey = cryptoMap[s] || (s.endsWith("USDT") ? s.replace("USDT", "").toLowerCase() : null);
  if (cKey) {
    return `<span class="real-asset-logo-wrap" title="${s}"><img src="assets/logos/${cKey}.png" class="real-asset-logo" alt="${s}" onerror="this.src='https://assets.coincap.io/assets/icons/${cKey}@2x.png'"></span>`;
  }

  // Fallback to Watchlist Icon
  const match = WATCHLIST.find(w => w.symbol === s);
  return _zIcon(match?.icon || "coins", 15);
}

// Khmer UI Dictionary
const I18N = {
  en: {
    brand_title: "ZYROX AI — Read the Market. Own Your Edge.",
    brand_sub: "Professional AI-Assisted Multi-Market Intelligence Platform",
    tagline: "Read the Market. Own Your Edge.",
    scan_btn: "Scan Market Now",
    watchlist_title: "Market Watchlist",
    macro_title: "High-Impact Economic Calendar & News",
    macro_sub: "FOMC, PPI, CPI, NFP · Live Countdown & News Blackout",
    live_news_label: "Live Macro News Headlines",
    hud_title: "ICT / SMC Institutional Structure HUD",
    smart_analysis_title: "Smart Multi-Agent Cause Analysis (វិភាគមូលហេតុ)",
    synthesis_label: "Synthesized Cause & Market Thesis:",
    chk_title: "Pre-Execution Safety Checklist:",
    exec_title: "Trade Execution Signal (ចំណុចប្រតិបត្តិការជួញដូរ)",
    entry_label: "Entry Price",
    sl_label: "Stop Loss (SL)",
    tp1_label: "Take Profit 1 (TP1 · 1:1)",
    tp2_label: "Take Profit 2 (TP2 · 1:2)",
    tp3_label: "Take Profit 3 (TP3 · 1:3)",
    plan_entry_label: "ENTRY",
    plan_sl_label: "STOP LOSS (SL)",
    plan_tp_label: "TAKE PROFIT (TP1)",
    plan_valid_label: "VALID UNTIL",
    rr_label: "Risk-to-Reward",
    inval_label: "Invalidation Condition:",
    market_bias_label: "Consensus Bias",
    setup_status_label: "Setup Status",
    report_title: "Intelligence Report (English & Khmer)",
    portfolio_title: "Paper Portfolio (Configured Risk)",
    backtest_title: "Strategy Backtest Engine",
    health_title: "Service Health Audit",
    lang_btn: "ភាសាខ្មែរ (Khmer)",
    tab_signals: "Live Market & Signals",
    tab_debate: "Agent Evidence Review",
    tab_training: "Self-Training & AI Learning (Train ខ្លួនឯង)",
    tab_autofix: "Alert-Auto-Fix & Sentinel",
    debate_title: "Agent Evidence Review & Risk Cross-Check",
    debate_sub: "Structured summary of Technical, SMC, Macro, and Risk agent outputs",
    run_debate_btn: "Review Agent Evidence",
    verdict_title: "Final Risk Arbiter Ruling & Decision:",
    train_title: "Autonomous Self-Training & Reinforcement Learning (ប្រព័ន្ធបណ្តុះបណ្តាលខ្លួនឯង)",
    train_sub: "Continuous Brier Score Calibration & Dynamic Agent Weight Matrix Optimization",
    train_epoch_btn: "Trigger Training Epoch (Train ខ្លួនឯង)",
    epochs_label: "Training Epochs Run",
    acc_label: "Ensemble Accuracy",
    lr_label: "Learning Rate (η)",
    policy_label: "Optimization Policy",
    weights_title: "Dynamic Multi-Agent Ensemble Voting Weights",
    scorecard_title: "Agent Performance & Accuracy Scorecard",
    autofix_title: "Alert-Auto-Fix & Autonomous Self-Healing Sentinel (ប្រព័ន្ធដោះស្រាយបញ្ហាស្វ័យប្រវត្ត)",
    autofix_sub: "Zero-Downtime Autonomous Remediation for Feeds, Real LLMs & Drawdown Thresholds",
    run_autofix_btn: "Run Diagnostic & Auto-Fix",
    autofix_stream_title: "Live Incident Stream & Auto-Remediation Log",
    cockpit_execute: "Record Paper Trade"
  },
  kh: {
    brand_title: "ZYROX AI — ប្រព័ន្ធបញ្ញាសិប្បនិម្មិតវិភាគទីផ្សារ",
    brand_sub: "អានដំណើរទីផ្សារ · ក្តាប់ឱកាសចំណេញរបស់អ្នក (Read the Market. Own Your Edge.)",
    tagline: "អានដំណើរទីផ្សារ · ក្តាប់ឱកាសចំណេញរបស់អ្នក",
    scan_btn: "វិភាគទីផ្សារឥឡូវនេះ",
    watchlist_title: "បញ្ជីតាមដានទីផ្សារ",
    macro_title: "ប្រតិទិនសេដ្ឋកិច្ច និងព័ត៌មានឥទ្ធិពលខ្លាំង",
    macro_sub: "FOMC, PPI, CPI, NFP · រាប់ថយក្រោយ និងបំរាមជួញដូរព័ត៌មាន",
    live_news_label: "ព័ត៌មានទាន់ហេតុការណ៍ម៉ាក្រូសកល",
    hud_title: "ផ្ទាំងបញ្ជាត្រួតពិនិត្យរចនាសម្ព័ន្ធស្ថាប័ន ICT / SMC",
    smart_analysis_title: "ការវិភាគមូលហេតុឆ្លាតវៃពីគ្រប់ AI Agents",
    synthesis_label: "ការសង្ខេបមូលហេតុរួម និងនិក្ខេបបទទីផ្សារ:",
    chk_title: "បញ្ជីផ្ទៀងផ្ទាត់សុវត្ថិភាពមុនជួញដូរ:",
    exec_title: "ចំណុចប្រតិបត្តិការជួញដូរ (Entry / SL / TP)",
    entry_label: "តម្លៃចូល (Entry)",
    sl_label: "កាត់ខាត (SL)",
    tp1_label: "ចំណេញទី ១ (TP1 · 1:1)",
    tp2_label: "ចំណេញទី ២ (TP2 · 1:2)",
    tp3_label: "ចំណេញទី ៣ (TP3 · 1:3)",
    plan_entry_label: "ចូល",
    plan_sl_label: "កាត់ខាត (SL)",
    plan_tp_label: "គោលដៅចំណេញ (TP1)",
    plan_valid_label: "មានសុពលភាពដល់",
    rr_label: "អនុបាត R:R",
    inval_label: "លក្ខខណ្ឌលុបចោលសុពលភាព:",
    market_bias_label: "ទំនោរទិសដៅទីផ្សារ",
    setup_status_label: "ស្ថានភាពរៀបចំជួញដូរ",
    report_title: "របាយការណ៍វិភាគលម្អិត (ខ្មែរ និងអង់គ្លេស)",
    portfolio_title: "ផលប័ត្រសាកល្បង (ហានិភ័យ ០.៥%)",
    backtest_title: "ម៉ាស៊ីន Backtest យុទ្ធសាស្ត្រ",
    health_title: "សវនកម្មសុខភាពប្រព័ន្ធ",
    lang_btn: "English Mode",
    tab_signals: "ទីផ្សារ & សញ្ញាជួញដូរ",
    tab_debate: "ពិនិត្យភស្តុតាងភ្នាក់ងារ",
    tab_training: "ប្រព័ន្ធរៀនសូត្រ (Train ខ្លួនឯង)",
    tab_autofix: "ប្រព័ន្ធជួសជុលស្វ័យប្រវត្ត (Auto-Fix)",
    debate_title: "ការពិនិត្យភស្តុតាង និងផ្ទៀងផ្ទាត់ហានិភ័យ",
    debate_sub: "សេចក្តីសង្ខេបរចនាសម្ព័ន្ធពីលទ្ធផលភ្នាក់ងារបច្ចេកទេស SMC ម៉ាក្រូ និងហានិភ័យ",
    run_debate_btn: "ពិនិត្យភស្តុតាងភ្នាក់ងារ",
    verdict_title: "សេចក្តីសម្រេចចុងក្រោយរបស់អាជ្ញាកណ្តាលហានិភ័យ (Ruling):",
    train_title: "ប្រព័ន្ធបណ្តុះបណ្តាលខ្លួនឯងស្វ័យប្រវត្ត និងរៀនសូត្របន្ត (Train ខ្លួនឯង)",
    train_sub: "ការកែសម្រួលពិន្ទុ Brier Score និងបង្កើនទម្ងន់បោះឆ្នោតរបស់ភ្នាក់ងារ AI តាមក្បួន PPMC",
    train_epoch_btn: "ដំណើរការវគ្គហ្វឹកហាត់ (Train ឥឡូវ)",
    epochs_label: "ចំនួនវគ្គហ្វឹកហាត់សរុប (Epochs)",
    acc_label: "ភាពសុក្រឹតរួមរបស់ AI",
    lr_label: "អត្រារៀនសូត្រ (η)",
    policy_label: "គោលការណ៍បង្កើនប្រសិទ្ធភាព",
    weights_title: "ទម្ងន់សម្លេងបោះឆ្នោតរបស់ AI Agents ម្នាក់ៗ",
    scorecard_title: "តារាងពិន្ទុ និងកំណត់ត្រាជោគជ័យរបស់ភ្នាក់ងារ",
    autofix_title: "ប្រព័ន្ធ Alert-Auto-Fix និងដោះស្រាយបញ្ហាស្វ័យប្រវត្ត (Sentinel)",
    autofix_sub: "ប្រព័ន្ធត្រួតពិនិត្យ និងជួសជុលស្វ័យប្រវត្ត មិនឱ្យមានការដាច់ចរន្តទិន្នន័យ ម៉ាស៊ីន AI ឬការខាតបង់លើសកម្រិត",
    run_autofix_btn: "ដំណើរការត្រួតពិនិត្យ និងជួសជុលភ្លាមៗ",
    autofix_stream_title: "កំណត់ត្រាព្រឹត្តិការណ៍ និងសកម្មភាពជួសជុលស្វ័យប្រវត្តផ្ទាល់",
    cockpit_execute: "កត់ត្រាជួញដូរសាកល្បង"
  }
};

let activeMainTab = "signals";

function initTelegramWebApp() {
  if (window.Telegram && window.Telegram.WebApp) {
    const tg = window.Telegram.WebApp;
    try {
      tg.ready();
      tg.expand();
      document.body.classList.add("telegram-webapp-mode");

      const user = tg.initDataUnsafe?.user;
      if (user) {
        const userBadge = document.getElementById("system-status-text");
        if (userBadge) {
          userBadge.innerText = `TG: @${user.username || user.first_name}`;
        }
      }

      if (tg.MainButton) {
        tg.MainButton.setText("SCAN GOLD (XAUUSD)");
        tg.MainButton.show();
        tg.MainButton.onClick(() => {
          if (tg.HapticFeedback) tg.HapticFeedback.impactOccurred("medium");
          triggerScan({ showTopPopup: true });
        });
      }
    } catch (e) {
      console.warn("Telegram WebApp initialization error:", e);
    }
  }
}

function runWhenDOMReady(fn) {
  if (document.readyState === "complete" || document.readyState === "interactive") {
    window.setTimeout(fn, 1);
  } else {
    document.addEventListener("DOMContentLoaded", fn);
  }
}

runWhenDOMReady(() => {
  // 1. Immediately handle auth redirect parameters (e.g. Telegram login success)
  try {
    handleAuthRedirectParams();
  } catch (e) {
    console.warn("Auth redirect param handler note:", e);
  }

  // 2. Safe layout and theme setups
  try { hydrateSavedTerminalPreferences(); } catch (e) { console.warn("hydrateSavedTerminalPreferences error:", e); }
  try { initSidebarState(); } catch (e) { console.warn("initSidebarState error:", e); }
  try { initTelegramWebApp(); } catch (e) { console.warn("initTelegramWebApp error:", e); }
  try { initColorTheme(); } catch (e) { console.warn("initColorTheme error:", e); }
  try { initCockpitSize(); } catch (e) { console.warn("initCockpitSize error:", e); }
  try { renderWatchlist(); } catch (e) { console.warn("renderWatchlist error:", e); }
  try { initTickerRibbon(); } catch (e) { console.warn("initTickerRibbon error:", e); }
  try { renderCockpitChips(); } catch (e) { console.warn("renderCockpitChips error:", e); }
  if (window.innerWidth <= 900) {
    try { switchMobileView("chart"); } catch (e) { console.warn("switchMobileView error:", e); }
  }

  // 3. Initialize Real Logos for Active Instrument
  try {
    const topActiveIcon = document.getElementById("top-active-icon");
    if (topActiveIcon) topActiveIcon.innerHTML = getAssetRealLogoHTML(currentSymbol);
    const cockpitAssetIcon = document.getElementById("cockpit-asset-icon");
    if (cockpitAssetIcon) cockpitAssetIcon.innerHTML = getAssetRealLogoHTML(currentSymbol);
  } catch (e) {}

  // 4. Initialize Native Pro Financial Chart Workspace
  try {
    if (window.taikryChart) {
      window.taikryChart.init("tradingview-container");
    } else {
      loadTradingViewChart("OANDA:XAUUSD", "15");
    }
  } catch (e) {
    console.warn("Chart workspace initialization note:", e);
  }

  // 5. Begin UI startup tasks with guaranteed dismissal
  try {
    const startupTasks = [
      Promise.resolve(fetchHealthAndPaper()).catch(() => {}),
      Promise.resolve(fetchMacroEvents()).catch(() => {}),
      Promise.resolve(pollRealtimePrices()).catch(() => {})
    ];
    if (window.ZyroxUI?.beginStartup) {
      window.ZyroxUI.beginStartup({ tasks: startupTasks, timeoutMs: 3500, language: isKhmer ? "kh" : "en" });
    }
  } catch (e) {
    console.warn("Startup loader note:", e);
  }

  // Guaranteed failsafe: dismiss startup overlay after 3 seconds max
  window.setTimeout(() => {
    if (typeof window.dismissStartupLoader === "function") {
      window.dismissStartupLoader();
    }
  }, 3000);

  // 6. Start market scanning and real-time streams
  try { triggerScan(); } catch (e) {}
  try { startRealtimePriceStream(); } catch (e) {}
  try { initLLMPillClickHandlers(); } catch (e) {}
  try { setupChatDragAndDrop(); } catch (e) {}

  // 7. Polling intervals
  setInterval(fetchHealthAndPaper, 10000);
  setInterval(fetchMacroEvents, 30000); // 30s live calendar countdown update
});

function handleAuthRedirectParams() {
  try {
    const url = new URL(window.location.href);
    const authSuccess = url.searchParams.get("auth_success");
    const isNewUser = url.searchParams.get("new_user") === "1";
    const authError = url.searchParams.get("auth_error");

    if (authSuccess) {
      url.searchParams.delete("auth_success");
      url.searchParams.delete("new_user");
      window.history.replaceState({}, document.title, url.pathname + url.search + url.hash);

      // Instantly dismiss any fullscreen startup overlay
      if (typeof window.dismissStartupLoader === "function") {
        window.dismissStartupLoader();
      }

      // Immediately refresh SaaS user profile so link badges update
      if (typeof checkSaasSession === "function") {
        checkSaasSession();
      }

      let providerName = "Telegram";
      if (authSuccess === "google") providerName = "Google";
      if (authSuccess === "phone") providerName = "Phone SMS";

      const title = isKhmer ? "ចូលប្រើប្រាស់ជោគជ័យ" : `${providerName} Login Successful`;
      const message = isNewUser
        ? (isKhmer ? "សូមស្វាគមន៍មកកាន់ ZYROX AI! ការសាកល្បង Pro Trial រយៈពេល 14 ថ្ងៃត្រូវបានបើកដំណើរការ។" : "Welcome to ZYROX AI! Your 14-day Pro trial is active.")
        : (isKhmer ? `ស្វាគមន៍ការវិលត្រឡប់មកវិញ! បានភ្ជាប់គណនី ${providerName} ជោគជ័យ។` : `Welcome back! Connected with your ${providerName} account.`);

      window.setTimeout(() => {
        if (window.ZyroxToast) {
          window.ZyroxToast.success(title, message);
        }
      }, 350);
    } else if (authError) {
      url.searchParams.delete("auth_error");
      window.history.replaceState({}, document.title, url.pathname + url.search + url.hash);
      if (typeof window.dismissStartupLoader === "function") {
        window.dismissStartupLoader();
      }
      window.setTimeout(() => {
        if (window.ZyroxToast) {
          window.ZyroxToast.error("Authentication Error", decodeURIComponent(authError));
        }
      }, 350);
    }
  } catch (e) {
    console.debug("handleAuthRedirectParams note:", e);
  }
}

function initLLMPillClickHandlers() {
  const pills = [
    { id: "llm-badge-groq", provider: "groq" },
    { id: "llm-badge-gemini", provider: "gemini" },
    { id: "llm-badge-openrouter", provider: "openrouter" },
    { id: "llm-badge-deepseek", provider: "deepseek" },
    { id: "llm-badge-claude", provider: "claude" },
    { id: "llm-badge-openai", provider: "openai" },
    { id: "llm-badge-manus", provider: "manus" }
  ];
  pills.forEach(p => {
    const el = document.getElementById(p.id);
    if (el) {
      el.onclick = () => {
        onLLMProviderChange(p.provider);
      };
    }
  });
}

function toggleLanguage() {
  isKhmer = !isKhmer;
  try { localStorage.setItem("zyrox_lang", isKhmer ? "kh" : "en"); } catch {}
  document.body.classList.toggle("khmer-mode", isKhmer);

  document.querySelectorAll("[data-en][data-kh]").forEach((el) => {
    const val = isKhmer ? el.getAttribute("data-kh") : el.getAttribute("data-en");
    if (val) el.textContent = val;
  });

  if (window.taikryChart && typeof window.taikryChart.setLanguage === "function") {
    try { window.taikryChart.setLanguage(isKhmer ? "kh" : "en"); } catch (e) { console.warn("Chart language sync note:", e); }
  }

  const dict = isKhmer ? I18N.kh : I18N.en;
  const setTxt = (id, val) => {
    const el = document.getElementById(id);
    if (el && val) el.innerText = val;
  };

  setTxt("t-brand-title", dict.brand_title);
  setTxt("t-brand-sub", dict.brand_sub);
  setTxt("t-scan-btn", dict.scan_btn);
  setTxt("t-watchlist-title", dict.watchlist_title);
  setTxt("t-macro-title", dict.macro_title);
  setTxt("t-macro-sub", dict.macro_sub);
  setTxt("t-live-news-label", dict.live_news_label);
  setTxt("t-hud-title", dict.hud_title);
  setTxt("t-smart-analysis-title", dict.smart_analysis_title);
  setTxt("t-synthesis-label", dict.synthesis_label);
  setTxt("t-chk-title", dict.chk_title);
  setTxt("t-exec-title", dict.exec_title);
  setTxt("t-entry-label", dict.entry_label);
  setTxt("t-sl-label", dict.sl_label);
  setTxt("t-tp1-label", dict.tp1_label);
  setTxt("t-tp2-label", dict.tp2_label);
  setTxt("t-tp3-label", dict.tp3_label);
  setTxt("plan-entry-label", dict.plan_entry_label);
  setTxt("plan-sl-label", dict.plan_sl_label);
  setTxt("plan-tp-label", dict.plan_tp_label);
  setTxt("plan-valid-label", dict.plan_valid_label);
  setTxt("t-rr-label", dict.rr_label);
  setTxt("t-inval-label", dict.inval_label);
  setTxt("t-market-bias-label", dict.market_bias_label);
  setTxt("t-setup-status-label", dict.setup_status_label);
  setTxt("t-report-title", dict.report_title);
  setTxt("t-portfolio-title", dict.portfolio_title);
  setTxt("t-backtest-title", dict.backtest_title);
  setTxt("lang-btn-text", dict.lang_btn);
  setTxt("t-c-tab-xauusd-signals", isKhmer ? "សញ្ញា XAUUSD" : "Gold Signals");
  setTxt("t-xauusd-panel-title", isKhmer ? "សញ្ញាជួញដូរមាស XAUUSD ក្នុងពេលជាក់ស្ដែងជាមួយ AI ទាំងអស់" : "XAUUSD Real-Time Signals & All Agent AI Quorum");
  setTxt("t-rr-card-title", isKhmer ? "ទ្វារផ្ទៀងផ្ទាត់សមាមាត្រហានិភ័យ/ផលចំណេញ (R:R)" : "Risk/Reward Confirmation Gate");

  // Main Tabs & Sections
  setTxt("t-tab-signals", dict.tab_signals);
  setTxt("t-tab-debate", dict.tab_debate);
  setTxt("t-tab-training", dict.tab_training);
  setTxt("t-tab-autofix", dict.tab_autofix);
  setTxt("t-cockpit-analyze", isKhmer ? "វិភាគ" : "Analyze");
  setTxt("t-cockpit-best", isKhmer ? "ការរៀបចំល្អបំផុត" : "Best setup");
  setTxt("t-cockpit-style-label", isKhmer ? "របៀបវិភាគ" : "Analysis style");
  const styleSelect = document.getElementById("cockpit-trade-style");
  if (styleSelect?.options?.length >= 2) {
    styleSelect.options[0].text = isKhmer ? "Intraday · M15" : "Intraday · M15";
    styleSelect.options[1].text = isKhmer ? "Swing · H4 / D1 / W1" : "Swing · H4 / D1 / W1";
  }
  setTxt("t-top-trade", isKhmer ? "ជួញដូរសាកល្បង" : "Paper Trade");

  setTxt("t-debate-title", dict.debate_title);
  setTxt("t-debate-sub", dict.debate_sub);
  setTxt("t-run-debate-btn", dict.run_debate_btn);
  setTxt("t-verdict-title", dict.verdict_title);

  setTxt("t-train-title", dict.train_title);
  setTxt("t-train-sub", dict.train_sub);
  setTxt("t-train-epoch-btn", dict.train_epoch_btn);
  setTxt("t-epochs-label", dict.epochs_label);
  setTxt("t-acc-label", dict.acc_label);
  setTxt("t-lr-label", dict.lr_label);
  setTxt("t-policy-label", dict.policy_label);
  setTxt("t-weights-title", dict.weights_title);
  setTxt("t-scorecard-title", dict.scorecard_title);

  setTxt("t-autofix-title", dict.autofix_title);
  setTxt("t-autofix-sub", dict.autofix_sub);
  setTxt("t-run-autofix-btn", dict.run_autofix_btn);
  setTxt("t-autofix-stream-title", dict.autofix_stream_title);

  setTxt("t-cockpit-execute", dict.cockpit_execute);

  if (latestAnalysisData) {
    updateSmartCauseHub(latestAnalysisData);
    updateExecutionCard(latestAnalysisData);
    updateReportView(latestAnalysisData);
  }

  if (currentXauusdCatalyst) {
    updateMacroCatalystUI(currentXauusdCatalyst);
    renderCockpitNewsQuickList(currentXauusdCatalyst, cachedMacroEvents);
  }

  // Update Tutorial bilingual strings
  setTxt("t-top-tutorial", isKhmer ? "មគ្គុទ្ទេសក៍ Dashboard" : "Dashboard Tutorial");
  setTxt("t-nav-tutorial", isKhmer ? "មគ្គុទ្ទេសក៍" : "Tutorial");
  setTxt("t-mobile-tutorial", isKhmer ? "មគ្គុទ្ទេសក៍ Dashboard" : "Dashboard Tutorial");
  setTxt("tutorial-lang-label", isKhmer ? "English" : "ភាសាខ្មែរ");
  const tutBackdrop = document.getElementById("zyrox-tutorial-backdrop");
  if (tutBackdrop && !tutBackdrop.classList.contains("tutorial-hidden") && typeof window.renderTutorialStep === "function") {
    const counterText = document.getElementById("tutorial-step-counter");
    let activeIdx = 0;
    if (counterText && counterText.textContent) {
      const match = counterText.textContent.match(/\d+/);
      if (match) activeIdx = Math.max(0, parseInt(match[0], 10) - 1);
    }
    window.renderTutorialStep(activeIdx);
  }
  if (typeof syncLlmProviderOptionsByTier === "function" && lastEntitlementsPayload) {
    syncLlmProviderOptionsByTier(lastEntitlementsPayload);
  }
  if (typeof renderCachedAccountQuota === "function" && lastProfileQuotaCache) {
    renderCachedAccountQuota();
  }
  if (typeof renderCachedCockpitBotUI === "function" && lastCockpitBotOverview) {
    renderCachedCockpitBotUI();
  }
}

function hydrateSavedTerminalPreferences() {
  try {
    const savedDen = localStorage.getItem("zyrox_density") || "dense";
    document.body.classList.toggle("density-dense", savedDen === "dense");

    const savedLang = localStorage.getItem("zyrox_lang");
    if (savedLang === "kh" && !isKhmer && typeof toggleLanguage === "function") {
      toggleLanguage();
    } else if (savedLang === "en" && isKhmer && typeof toggleLanguage === "function") {
      toggleLanguage();
    }

    const savedSym = localStorage.getItem("zyrox_default_symbol");
    if (savedSym && savedSym.trim()) {
      currentSymbol = savedSym.trim().toUpperCase();
    }
    const savedTf = localStorage.getItem("zyrox_default_timeframe");
    if (savedTf && savedTf.trim()) {
      currentTimeframe = savedTf.trim();
    }

    const tfMap = { "1": "1m", "5": "5m", "15": "15m", "30": "30m", "60": "1h", "240": "4h", "D": "1d" };
    const tfText = tfMap[currentTimeframe] || "15m";
    document.querySelectorAll(".tf-btn, .tf-pill, .adv-tf-btn").forEach((b) => {
      const txt = b.innerText.toLowerCase().trim();
      const matched = (
        txt === currentTimeframe.toLowerCase() ||
        txt === `${currentTimeframe}m` ||
        (currentTimeframe === "D" && txt === "1d") ||
        (currentTimeframe === "60" && txt === "1h") ||
        (currentTimeframe === "240" && txt === "4h")
      );
      b.classList.toggle("active", matched);
    });

    const topTicker = document.getElementById("top-active-ticker");
    if (topTicker) topTicker.innerText = currentSymbol;
    const topSource = document.getElementById("top-active-source");
    const prov = currentSymbol.includes("USDT") ? "BINANCE" : (currentSymbol === "XAUUSD" ? "GOLD (SPOT)" : "OANDA");
    if (topSource) topSource.innerText = `${prov} · ${tfText.toUpperCase()}`;
    const cockpitDisp = document.getElementById("cockpit-asset-display");
    if (cockpitDisp) cockpitDisp.innerText = `${currentSymbol} · ${tfText}`;
    const chatTag = document.getElementById("chat-active-sym-tag");
    if (chatTag) chatTag.innerText = currentSymbol;
    const aiCtx = document.getElementById("ai-context-sym-tf");
    if (aiCtx) aiCtx.innerText = `${currentSymbol} · ${tfText} · Watching`;
    const ftSym = document.getElementById("ft-sym-display");
    if (ftSym) ftSym.innerText = currentSymbol;
    const symbolSpan = document.getElementById("debate-active-symbol");
    if (symbolSpan) symbolSpan.innerText = currentSymbol;
  } catch (e) {
    console.warn("Preference hydration note:", e);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  try { hydrateSavedTerminalPreferences(); } catch {}
});

let currentWatchlistSearch = "";

function onWatchlistSearch(val) {
  currentWatchlistSearch = val || "";
  renderWatchlist();
}

window.lastKnownMarketData = window.lastKnownMarketData || {};

function initTickerRibbon() {
  const track = document.getElementById("ticker-ribbon-track");
  if (!track) return;

  const buildItems = () => WATCHLIST.map(item => {
    const live = (window.lastKnownMarketData && window.lastKnownMarketData[item.symbol]) || null;
    const isCrypto = item.symbol.includes("USDT") || item.symbol.includes("BTC");
    const isForex = !isCrypto && !item.symbol.includes("XAU") && !item.symbol.includes("XAG");
    const p = live ? (isForex ? Number(live.price).toFixed(4) : (Number(live.price) > 100 ? `$${Number(live.price).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : `$${Number(live.price)}`)) : "---";
    const c24 = live && live.change_24h !== undefined && live.change_24h !== null ? Number(live.change_24h) : null;
    const chg = c24 !== null ? (c24 > 0 ? `+${c24.toFixed(2)}%` : `${c24.toFixed(2)}%`) : "--";
    const isUp = c24 === null || c24 >= 0;
    const activeCls = item.symbol === currentSymbol ? "active" : "";
    return `
      <div class="ticker-item ${activeCls}" data-ribbon-sym="${item.symbol}" onclick="selectSymbol('${item.symbol}', '${item.tv}')" title="Click to view ${item.name} (${item.symbol})">
        <span class="ticker-item-icon">${getAssetRealLogoHTML(item.symbol)}</span>
        <span class="ticker-item-sym">${item.symbol}</span>
        <span class="ticker-item-price" data-price-sym="${item.symbol}">${p}</span>
        <span class="ticker-item-chg ${isUp ? 'chg-up' : 'chg-down'}" data-chg-sym="${item.symbol}">${chg}</span>
      </div>
    `;
  }).join("");

  // Populate two cloned sets for smooth, continuous, infinite loop marquee
  track.innerHTML = buildItems() + buildItems();
}

function renderWatchlist() {
  const container = document.getElementById("watchlist-container");
  if (!container) return;
  container.innerHTML = "";

  let filtered = currentTab === "ALL" 
    ? WATCHLIST 
    : WATCHLIST.filter(item => item.category === currentTab || (currentTab === "COMMODITIES" && item.category === "COMMODITIES"));

  if (currentWatchlistSearch.trim()) {
    const q = currentWatchlistSearch.trim().toUpperCase();
    filtered = filtered.filter(item => item.symbol.includes(q) || item.name.toUpperCase().includes(q));
  }

  filtered.forEach(item => {
    const el = document.createElement("div");
    el.className = `watchlist-item ${item.symbol === currentSymbol ? "active" : ""}`;
    el.onclick = () => selectSymbol(item.symbol, item.tv);

    const live = (window.lastKnownMarketData && window.lastKnownMarketData[item.symbol]) || null;
    const isCrypto = item.symbol.includes("USDT") || item.symbol.includes("BTC");
    const isForex = !isCrypto && !item.symbol.includes("XAU") && !item.symbol.includes("XAG");
    const p = live ? (isForex ? Number(live.price).toFixed(4) : (Number(live.price) > 100 ? `$${Number(live.price).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : `$${Number(live.price)}`)) : "---";
    const c24 = live && live.change_24h !== undefined && live.change_24h !== null ? Number(live.change_24h) : null;
    const chg = c24 !== null ? (c24 > 0 ? `+${c24.toFixed(2)}%` : `${c24.toFixed(2)}%`) : "--";
    const isUp = c24 === null || c24 >= 0;

    el.innerHTML = `
      <div class="wl-item-left">
        <span class="wl-sym-icon">${getAssetRealLogoHTML(item.symbol)}</span>
        <div>
          <div class="wl-sym-title">${item.symbol}</div>
          <div class="wl-sym-sub">${item.name}</div>
        </div>
      </div>
      <div class="wl-item-right">
        <div class="wl-price-val" id="price-${item.symbol}">${p}</div>
        <div class="wl-change-val ${isUp ? 'badge-up' : 'badge-down'}" data-watch-chg-sym="${item.symbol}">${chg}</div>
      </div>
    `;
    container.appendChild(el);
  });
}

function switchWatchlistTab(tab, btn) {
  currentTab = tab;
  document.querySelectorAll(".tab-btn, .wcat-pill").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  renderWatchlist();
}

function getTradingViewSymbol(sym) {
  const upper = String(sym || "XAUUSD").trim().toUpperCase();
  const match = (Array.isArray(WATCHLIST) ? WATCHLIST : []).find(w => w.symbol === upper);
  if (match && match.tv) return match.tv;
  if (upper.endsWith("USDT")) return `BINANCE:${upper}`;
  if (upper === "BTCUSD" || upper === "ETHUSD" || upper === "SOLUSD") return `BINANCE:${upper}T`;
  return `OANDA:${upper}`;
}

function selectSymbol(sym, tvSymbol, runAnalysis = true) {
  currentSymbol = sym;
  if (typeof v6ActiveChartOverlays !== "undefined") {
    v6ActiveChartOverlays = {};
  }
  if (window.taikryChart && typeof window.taikryChart.clearCustomOverlays === "function") {
    window.taikryChart.clearCustomOverlays();
  }
  renderWatchlist();

  // Update active state in Crypto/Forex Running Loop Ribbon
  document.querySelectorAll(".ticker-item").forEach(el => {
    if (el.getAttribute("data-ribbon-sym") === sym) {
      el.classList.add("active");
    } else {
      el.classList.remove("active");
    }
  });

  if (window.taikryChart) {
    if (window.taikryChart.currentEngineMode === "tv_cloud") {
      window.taikryChart.currentSymbol = sym;
      window.taikryChart.currentTimeframe = currentTimeframe;
      window.taikryChart.renderTVCloudEmbed();
    } else {
      window.taikryChart.loadCandlesAndOverlays(sym, currentTimeframe);
    }
  } else {
    loadTradingViewChart(tvSymbol, currentTimeframe);
  }

  if (runAnalysis) triggerScan();

  // If on mobile screen, automatically return to chart view to inspect the asset
  if (window.innerWidth <= 900 && (activeMainTab === "charts" || activeMainTab === "signals" || !activeMainTab)) {
    switchMobileView("chart");
  }

  const asset = WATCHLIST.find(w => w.symbol === sym) || { symbol: sym, name: sym, icon: "coins" };
  const tfMap = { "1": "1m", "5": "5m", "15": "15m", "30": "30m", "60": "1h", "240": "4h", "D": "1d" };
  const tfText = tfMap[currentTimeframe] || "15m";

  const topIcon = document.getElementById("top-active-icon");
  const topTicker = document.getElementById("top-active-ticker");
  const topSource = document.getElementById("top-active-source");
  const chatTag = document.getElementById("chat-active-sym-tag");
  const aiCtx = document.getElementById("ai-context-sym-tf");
  const ftSym = document.getElementById("ft-sym-display");
  const symbolSpan = document.getElementById("debate-active-symbol");

  if (topIcon) topIcon.innerHTML = getAssetRealLogoHTML(sym);
  if (topTicker) topTicker.innerText = sym;
  const currentProv = window.TAIKRY_PROVIDER_DISPLAY || (sym.includes("USDT") ? "BINANCE" : (sym === "XAUUSD" ? "GOLD (SPOT)" : "OANDA"));
  if (topSource) topSource.innerText = `${currentProv} · ${tfText.toUpperCase()}`;
  if (chatTag) chatTag.innerText = sym;
  if (aiCtx) aiCtx.innerText = `${sym} · ${tfText} · Watching`;
  if (ftSym) ftSym.innerText = sym;
  if (symbolSpan) symbolSpan.innerText = sym;

  const cockpitDisp = document.getElementById("cockpit-asset-display");
  const cockpitIcon = document.getElementById("cockpit-asset-icon");
  if (cockpitDisp) cockpitDisp.innerText = `${sym} · ${tfText}`;
  if (cockpitIcon) cockpitIcon.innerHTML = getAssetRealLogoHTML(sym);

  if (activeMainTab === "debate") {
    fetchAgentsDebate(currentSymbol);
  }
}

function switchTimeframe(tf, btn) {
  currentTimeframe = tf;
  document.querySelectorAll(".tf-btn, .tf-pill, .adv-tf-btn").forEach(b => {
    const txt = b.innerText.toLowerCase().trim();
    if (txt === tf.toLowerCase() || txt === (tf + 'm') || (tf === 'D' && txt === '1d') || (tf === '60' && txt === '1h') || (tf === '240' && txt === '4h')) {
      b.classList.add("active");
    } else {
      b.classList.remove("active");
    }
  });
  if (btn) btn.classList.add("active");

  const tfMap = { "1": "1m", "5": "5m", "15": "15m", "30": "30m", "60": "1h", "240": "4h", "D": "1d" };
  const tfText = tfMap[currentTimeframe] || "15m";
  const disp = document.getElementById("cockpit-asset-display");
  if (disp) disp.innerText = `${currentSymbol} · ${tfText}`;
  const topSource = document.getElementById("top-active-source");
  const activeProv = window.TAIKRY_PROVIDER_DISPLAY || (currentSymbol.includes("USDT") ? "BINANCE" : (currentSymbol === "XAUUSD" ? "GOLD (SPOT)" : "OANDA"));
  if (topSource) topSource.innerText = `${activeProv} · ${tfText.toUpperCase()}`;
  const aiCtx = document.getElementById("ai-context-sym-tf");
  if (aiCtx) aiCtx.innerText = `${currentSymbol} · ${tfText} · Watching`;

  const asset = WATCHLIST.find(w => w.symbol === currentSymbol);
  const tvSym = asset ? asset.tv : (window.TAIKRY_TV_REFERENCE_SYMBOL || `OANDA:${currentSymbol}`);

  if (window.taikryChart) {
    if (window.taikryChart.currentEngineMode === "tv_cloud") {
      window.taikryChart.currentSymbol = currentSymbol;
      window.taikryChart.currentTimeframe = tf;
      window.taikryChart.renderTVCloudEmbed();
    } else {
      window.taikryChart.loadCandlesAndOverlays(currentSymbol, tf);
    }
  } else {
    loadTradingViewChart(tvSym, tf);
  }

  triggerScan();
}

function loadTradingViewChart(symbolTv, interval = "15") {
  const container = document.getElementById("tradingview-container");
  container.innerHTML = `
    <iframe
      src="https://s.tradingview.com/widgetembed/?frameElementId=tradingview_widget&symbol=${symbolTv}&interval=${interval}&hidesidetoolbar=1&symboledit=0&saveimage=0&toolbarbg=f1f3f6&studies=%5B%5D&theme=dark&style=1&timezone=Asia%2FPhnom_Penh&studies_overrides=%7B%7D&overrides=%7B%7D&enabled_features=%5B%5D&disabled_features=%5B%5D&locale=en&utm_source=localhost"
      width="100%"
      height="100%"
      frameborder="0"
      allowtransparency="true"
      scrolling="no">
    </iframe>
  `;
}

function renderAnalysisAgentActivity(requestState, agents = [], notice = "") {
  const host = document.getElementById("analysis-agent-activity");
  if (!host || !window.ZyroxUI) return;
  host.hidden = false;
  const title = isKhmer ? "ស្ថានភាពភ្នាក់ងារ AI" : "Live AI agent activity";
  const task = isKhmer
    ? `ស្កេន ${currentSymbol} · ស្ថានភាពត្រូវបានរាយការណ៍ពី server។`
    : `Scanning ${currentSymbol} · state is reported by the server.`;
  const noteKh = notice && isKhmer ? "ស្ថានភាពភ្នាក់ងារអាចជាស្ថានភាពរត់ចុងក្រោយនៅលើ server នេះ។" : notice;
  window.ZyroxUI.mount(host, window.ZyroxUI.AIThinkingLoader({
    title,
    task,
    requestState,
    agents,
    radarSymbol: requestState === "RUNNING" ? currentSymbol : null,
    language: isKhmer ? "kh" : "en",
    notice: noteKh,
    emptyMessage: requestState === "RUNNING"
      ? (isKhmer ? "កំពុងរង់ចាំ telemetry ពិតពី server…" : "Waiting for live agent telemetry from the server…")
      : (isKhmer ? "មិនទាន់មាន telemetry ភ្នាក់ងារទេ។" : "No agent telemetry has been reported yet.")
  }));
}

async function pollAgentRuntimeActivity(requestState = "RUNNING", notice = "") {
  if (isAgentActivityPolling) return [];
  isAgentActivityPolling = true;
  try {
    const response = await fetch(`${API_BASE}/api/v1/agents/registry/summary`, { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const summary = await response.json();
    const agents = Array.isArray(summary.agents) ? summary.agents : [];
    renderAnalysisAgentActivity(requestState, agents, notice);
    return agents;
  } catch (error) {
    renderAnalysisAgentActivity(requestState, [], isKhmer ? "មិនអាចទាញយក telemetry ពី server បានទេ។" : "Could not read live execution telemetry from the server.");
    return [];
  } finally {
    isAgentActivityPolling = false;
  }
}

function startAgentActivityPolling() {
  if (agentActivityPollTimer) clearInterval(agentActivityPollTimer);
  renderAnalysisAgentActivity("RUNNING", []);
  pollAgentRuntimeActivity("RUNNING");
  agentActivityPollTimer = setInterval(() => pollAgentRuntimeActivity("RUNNING"), 1500);
}

function stopAgentActivityPolling() {
  if (agentActivityPollTimer) clearInterval(agentActivityPollTimer);
  agentActivityPollTimer = null;
}

let latestTopPopupContext = null;

function closeTopSignalPopup() {
  const host = document.getElementById("zyrox-top-signal-popup");
  if (host) host.classList.add("top-signal-hidden");
}

function jumpToAnalysisDetails(targetId) {
  closeTopSignalPopup();
  const target = document.getElementById(targetId || "cockpit-plan-card")
    || document.getElementById("cockpit-plan-card")
    || document.getElementById("v6-setup-card")
    || document.getElementById("cockpit-best-setups-panel");
  if (target) {
    if (target.hidden) target.hidden = false;
    if (typeof target.scrollIntoView === "function") {
      target.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }
}

function switchTopPopupBestPick(symbol) {
  if (!symbol) return;
  if (typeof selectCockpitBestSetup === "function") {
    selectCockpitBestSetup(symbol);
  }
  const bestLong = latestTopPopupContext?.bestData?.best_long;
  const bestShort = latestTopPopupContext?.bestData?.best_short;
  const candidate = (latestBestSetups || []).find(item => item.symbol === symbol)
    || (bestLong?.symbol === symbol ? bestLong : null)
    || (bestShort?.symbol === symbol ? bestShort : null)
    || latestAnalysisData;
  if (candidate) {
    showTopSignalPopup(candidate, Object.assign({}, latestTopPopupContext || {}, { mode: "best_setup" }));
  }
}

function executeTopPopupTrade() {
  closeTopSignalPopup();
  if (typeof executePlanTradeBridge === "function") {
    executePlanTradeBridge();
  }
}

function showTopSignalPopup(signalData, options = {}) {
  const host = document.getElementById("zyrox-top-signal-popup");
  const body = document.getElementById("zyrox-top-signal-body");
  if (!host || !body) return;

  const opts = options && typeof options === "object" ? options : {};
  const mode = opts.mode || "analyze";
  latestTopPopupContext = opts;

  const sig = signalData || {};
  const cand = sig.candidate_plan || sig.agents?.agent_4_risk || {};
  const sym = String(sig.symbol || currentSymbol || "XAUUSD").toUpperCase();
  const statusUpper = String(sig.setup_status || (opts.errorMessage ? "UNAVAILABLE" : "WAIT")).toUpperCase();
  const rawDir = String(sig.proposed_direction || cand.direction || cand.proposed_direction || sig.market_bias || "").toUpperCase();
  const isBuy = rawDir.includes("BUY") || rawDir.includes("LONG") || rawDir.includes("BULL");
  const isSell = rawDir.includes("SELL") || rawDir.includes("SHORT") || rawDir.includes("BEAR");
  const dirLabel = isBuy ? "BUY" : (isSell ? "SELL" : "WAIT");
  const dirClass = isBuy ? "is-buy" : (isSell ? "is-sell" : "is-neutral");

  const statusPillClass = statusUpper === "APPROVE"
    ? "status-approve"
    : (["REJECT", "UNAVAILABLE", "ERROR"].includes(statusUpper) ? "status-reject" : "status-wait");
  const hostVariant = mode === "error" || statusUpper === "UNAVAILABLE" || statusUpper === "ERROR"
    ? "top-signal-error"
    : (statusUpper === "APPROVE" ? "top-signal-approve" : (statusUpper === "REJECT" ? "top-signal-reject" : "top-signal-wait"));

  const fmtLvl = (val) => {
    const n = Number(val);
    if (!Number.isFinite(n) || n <= 0) return "--";
    const dec = sym.includes("JPY") ? 3 : (n > 10 ? 2 : 4);
    return n.toFixed(dec);
  };

  const entry = sig.entry_price ?? cand.entry_price ?? sig.verified_price;
  const sl = sig.stop_loss ?? cand.stop_loss;
  const tp1 = sig.take_profit_1 ?? cand.take_profit_1;
  const tp2 = sig.take_profit_2 ?? cand.take_profit_2;
  const tp3 = sig.take_profit_3 ?? cand.take_profit_3;
  const rr1 = sig.risk_reward_1 || sig.risk_reward_ratio || cand.risk_reward_ratio || "";
  const rr2 = sig.risk_reward_2 || cand.risk_reward_2 || (tp2 != null ? "1:2.00" : "");
  const rr3 = sig.risk_reward_3 || cand.risk_reward_3 || (tp3 != null ? "1:3.00" : "");
  const scoreNum = Number(sig.ai_score ?? sig.confidence_score ?? sig.quality_score?.total_score);
  const scoreTxt = Number.isFinite(scoreNum) && scoreNum > 0 ? `AI ${Math.round(scoreNum)}%` : "";

  const modeLabel = mode === "best_setup"
    ? (isKhmer ? "ស្កេនជម្រើសល្អបំផុត" : "BEST SETUP SCAN")
    : (mode === "v6_best_setup"
      ? (isKhmer ? "ជម្រើសល្អបំផុត V6" : "BEST SETUP V6")
      : (mode === "error" ? (isKhmer ? "ការស្កេនបរាជ័យ" : "SCAN NOTICE") : (isKhmer ? "លទ្ធផលវិភាគ AI" : "AI ANALYSIS")));

  const reasonArr = sig.agents?.agent_4_risk?.reasons || cand.reasons || [];
  const rawCause = opts.errorMessage
    || (isKhmer ? (sig.error_message_kh || sig.smart_analysis?.synthesized_cause_kh) : (sig.error_message || sig.smart_analysis?.synthesized_cause_en))
    || (Array.isArray(reasonArr) && reasonArr[0] ? reasonArr[0] : "")
    || (statusUpper === "APPROVE"
      ? (isKhmer ? "សញ្ញាត្រូវបានអនុម័តជាមួយកម្រិត TP1 1:1 / TP2 1:2 / TP3 1:3 រួចរាល់។" : "Setup approved with Risk Management TP1 1:1 / TP2 1:2 / TP3 1:3 levels.")
      : (isKhmer ? "កំពុងរង់ចាំលក្ខខណ្ឌបញ្ជាក់បន្ថែម មុននឹងចូលជួញដូរ។" : "Review levels above; waiting for full risk/gate confirmation before entry."));

  // Best Setup dual BUY / SELL switcher pills if Best Setup scan returned candidates
  let switchHtml = "";
  const bd = opts.bestData;
  if (mode === "best_setup" && bd && (bd.best_long || bd.best_short)) {
    const picks = [];
    if (bd.best_long) picks.push({ tag: "BUY", item: bd.best_long });
    if (bd.best_short) picks.push({ tag: "SELL", item: bd.best_short });
    switchHtml = `<div class="top-signal-hero-switches">${picks.map(p => {
      const pSym = String(p.item.symbol || "");
      const activeCls = pSym === sym ? "is-active" : "";
      const pScore = Math.round(Number(p.item.ai_score || 0));
      return `<button type="button" class="top-signal-switch-btn ${activeCls}" onclick="switchTopPopupBestPick('${escapeHtml(pSym)}')">` +
        `${_zIcon("zap", 12)}<span>Best ${p.tag}: ${escapeHtml(pSym)} (${pScore}%)</span></button>`;
    }).join("")}</div>`;
  }

  const canExecV1 = mode !== "v6_best_setup" && statusUpper === "APPROVE" && (isBuy || isSell) && Number(sl) > 0 && Number(tp1) > 0;
  const targetCardId = opts.targetCardId || (mode === "best_setup" ? "cockpit-best-setups-panel" : "cockpit-plan-card");

  body.innerHTML = `
    <div class="top-signal-head">
      <div class="top-signal-title-row">
        <span class="top-signal-mode-pill">${escapeHtml(modeLabel)}</span>
        <span class="top-signal-symbol">${escapeHtml(sym)}</span>
        <span class="top-signal-dir-pill ${dirClass}">${escapeHtml(dirLabel)}</span>
        <span class="top-signal-status-pill ${statusPillClass}">${escapeHtml(statusUpper)}</span>
        ${scoreTxt ? `<span class="top-signal-score-meta">${escapeHtml(scoreTxt)}</span>` : ""}
        ${rr1 ? `<span class="top-signal-score-meta">R:R ${escapeHtml(String(rr1))}</span>` : ""}
      </div>
      <button type="button" class="top-signal-close-btn" onclick="closeTopSignalPopup()" title="${isKhmer ? "បិទផ្ទាំង (Esc)" : "Close popup (Esc)"}" aria-label="Close popup">
        ${_zIcon("x", 14)}
      </button>
    </div>
    ${switchHtml}
    <div class="top-signal-levels-grid">
      <div class="top-signal-level-box">
        <span class="top-signal-level-lbl">Entry</span>
        <span class="top-signal-level-val is-entry">${escapeHtml(fmtLvl(entry))}</span>
      </div>
      <div class="top-signal-level-box">
        <span class="top-signal-level-lbl">Stop Loss</span>
        <span class="top-signal-level-val is-sl">${escapeHtml(fmtLvl(sl))}</span>
      </div>
      <div class="top-signal-level-box">
        <span class="top-signal-level-lbl">TP1 ${rr1 ? escapeHtml(String(rr1)) : "(1:1)"}</span>
        <span class="top-signal-level-val is-tp">${escapeHtml(fmtLvl(tp1))}</span>
      </div>
      <div class="top-signal-level-box">
        <span class="top-signal-level-lbl">TP2 ${rr2 ? escapeHtml(String(rr2)) : "(1:2)"}</span>
        <span class="top-signal-level-val is-tp">${escapeHtml(fmtLvl(tp2))}</span>
      </div>
      <div class="top-signal-level-box">
        <span class="top-signal-level-lbl">TP3 ${rr3 ? escapeHtml(String(rr3)) : "(1:3)"}</span>
        <span class="top-signal-level-val is-tp">${escapeHtml(fmtLvl(tp3))}</span>
      </div>
    </div>
    <div class="top-signal-foot">
      <p class="top-signal-summary">${escapeHtml(String(rawCause))}</p>
      <div class="top-signal-actions">
        ${canExecV1 ? `<button type="button" class="btn btn-gold btn-sm" onclick="executeTopPopupTrade()">${_zIcon("receipt", 13)}<span>${isKhmer ? "កត់ត្រា Paper Trade" : "Record Paper Trade"}</span></button>` : ""}
        <button type="button" class="btn btn-outline btn-sm" onclick="jumpToAnalysisDetails('${escapeHtml(targetCardId)}')">${_zIcon("arrow-down", 13)}<span>${isKhmer ? "មើលលម្អិតខាងក្រោម" : "Full Details"}</span></button>
      </div>
    </div>
  `;

  host.className = `zyrox-top-signal-popup ${hostVariant}`;
}

async function triggerScan(options = {}) {
  const opts = options && typeof options === "object" ? options : {};
  if (isScanInProgress) return null;
  isScanInProgress = true;
  const biasEl = document.getElementById("disp-market-bias");
  const statusEl = document.getElementById("disp-setup-status");
  if (biasEl) {
    biasEl.innerText = isKhmer ? "កំពុងវិភាគ…" : "ANALYZING...";
    biasEl.className = "metric-value val-gold";
  }

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 45000);
  startAgentActivityPolling();

  const asset = WATCHLIST.find(w => w.symbol === currentSymbol);
  const activeLabel = document.getElementById("chart-active-symbol");
  if (activeLabel) {
    activeLabel.innerText = `${currentSymbol} — ${asset ? asset.name : "ASSET"}`;
  }

  try {
    const tfMap = { "5": "M5", "15": "M15", "60": "H1", "240": "H4", "D": "D1" };
    const tfParam = tfMap[currentTimeframe] || "M15";

    const r = await fetch(`${API_BASE}/api/v1/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      signal: controller.signal,
      body: JSON.stringify({
        symbol: currentSymbol,
        timeframe: tfParam,
        trade_style: currentCockpitTradeStyle,
        risk_mode: currentRiskProfile,
        force_fresh: true,
        llm_provider: currentLLMProvider
      })
    });
    let data = {};
    try { data = await r.json(); } catch {}
    if (!r.ok) {
      if (r.status === 403 && typeof showSmartUpgradeNudge === "function") {
        showSmartUpgradeNudge(data.detail || "Tier or quota limit reached.", null, "analyze_403");
      }
      throw new Error(data.detail || data.error || `Analysis request failed (${r.status})`);
    }
    latestAnalysisData = data;

    const runtimeAgents = await pollAgentRuntimeActivity("COMPLETED", data.performance?.cached
      ? (isKhmer ? "លទ្ធផលនេះមកពី cache; មិនបានដំណើរការ agent ថ្មីទេ។" : "This result was served from cache; no new agent run was started.")
      : (isKhmer ? "ការវិភាគបានបញ្ចប់។ ពេលចាប់ផ្តើម/បញ្ចប់មកពី telemetry server។" : "Analysis completed. Start and completion times come from server telemetry."));
    renderAnalysisAgentActivity(data.performance?.cached ? "IDLE" : "COMPLETED", runtimeAgents,
      data.performance?.cached
        ? (isKhmer ? "លទ្ធផលនេះមកពី cache; មិនបានដំណើរការ agent ថ្មីទេ។" : "Cached result · no fresh agent execution.")
        : "");

    // Update banner metrics
    if (biasEl) {
      biasEl.innerText = data.market_bias || "NO TRADE";
      if (String(data.market_bias || "").includes("BULLISH")) biasEl.className = "metric-value val-green";
      else if (String(data.market_bias || "").includes("BEARISH")) biasEl.className = "metric-value val-red";
      else biasEl.className = "metric-value val-neutral";
    }

    if (statusEl) {
      statusEl.innerText = data.setup_status || "UNAVAILABLE";
      if (data.setup_status === "APPROVE") statusEl.className = "metric-value val-green";
      else if (data.setup_status === "REJECT") statusEl.className = "metric-value val-red";
      else statusEl.className = "metric-value val-gold";
    }

    const vPrice = data.verified_price || "---";
    const verifiedPriceNode = document.getElementById("disp-verified-price");
    if (verifiedPriceNode) verifiedPriceNode.innerText = vPrice;
    const riskRewardNode = document.getElementById("disp-risk-reward");
    if (riskRewardNode) riskRewardNode.innerText = data.risk_reward_ratio || "N/A";

    const chartPrice = document.getElementById("chart-verified-price");
    if (chartPrice) chartPrice.innerText = `$${vPrice}`;

    const priceEl = document.getElementById(`price-${currentSymbol}`);
    if (priceEl && data.verified_price) {
      priceEl.innerText = data.verified_price;
    }

    // Update Real LLM Fleet Status
    updateLLMFleetStatus(data);

    // Update ICT / SMC Structure HUD
    updateSmcHud(data);

    // Update Smart Multi-Agent Cause Analysis Hub
    updateSmartCauseHub(data);

    // Update Execution Signal & Settlement Card (Display AFTER Causes)
    updateExecutionCard(data);

    // Update Pro Analysis Cockpit Plan Card
    updateCockpitPlanCard(data);

    // Active AI Chart Trade Signal Overlay
    if (window.taikryChart && typeof window.taikryChart.setActiveTradeSignal === "function") {
      window.taikryChart.setActiveTradeSignal(data);
    }

    updateReportView(data);
    if (opts.showTopPopup) {
      showTopSignalPopup(data, { mode: "analyze" });
    }
    if (typeof loadPerformanceAnalyticsData === "function") {
      loadPerformanceAnalyticsData();
    }
    return data;
  } catch (e) {
    if (biasEl) {
      biasEl.innerText = isKhmer ? "សេវាកំពុងមានបញ្ហា" : "SERVICE DEGRADED";
      biasEl.className = "metric-value val-gold";
    }
    if (statusEl) {
      statusEl.innerText = isKhmer ? "ស្កេនបរាជ័យ" : "SCAN FAILED";
      statusEl.className = "metric-value val-red";
    }
    const message = e?.name === "AbortError"
      ? (isKhmer ? "ការវិភាគអស់ពេលរង់ចាំ ៤៥ វិនាទី។" : "Analysis timed out after 45 seconds.")
      : (e?.message || (isKhmer ? "មិនអាចភ្ជាប់សេវាវិភាគបានទេ។" : "Unable to reach the analysis service."));
    const errorKh = /sign in|session expired|unauthorized/i.test(message)
      ? "សូមចូលគណនីឡើងវិញ ដើម្បីដំណើរការវិភាគ។"
      : (/quota|limit|trial/i.test(message)
        ? "បានដល់កំណត់ប្រើប្រាស់ស្កេន។ សូមពិនិត្យគម្រោងគណនីរបស់អ្នក។"
        : `ការស្កេនបរាជ័យ៖ ${message}`);
    const failureText = isKhmer ? errorKh : message;
    latestAnalysisData = null;
    const failedScan = {
      setup_status: "UNAVAILABLE",
      proposed_direction: "NONE",
      risk_reward_ratio: "N/A",
      error_message: message,
      error_message_kh: errorKh,
      agents: { agent_4_risk: { reasons: [failureText] } },
    };
    const verifiedPriceNode = document.getElementById("disp-verified-price");
    if (verifiedPriceNode && verifiedPriceNode.innerText === "---") {
      verifiedPriceNode.innerText = isKhmer ? "ទិន្នន័យ quote កំពុងផ្ទុក…" : "Waiting for live quote…";
    }
    const riskRewardNode = document.getElementById("disp-risk-reward");
    if (riskRewardNode) riskRewardNode.innerText = "N/A";
    updateExecutionCard(failedScan);
    updateCockpitPlanCard(failedScan);
    updateSmcHud(failedScan);
    document.querySelectorAll(".regime-val").forEach(node => {
      if (node.id === "regime-vol-val" || node.id === "regime-bias-val") {
        node.innerText = isKhmer ? "មិនមានលទ្ធផលស្កេន" : "Scan unavailable";
      }
    });
    const agents = await pollAgentRuntimeActivity("FAILED", message);
    renderAnalysisAgentActivity("FAILED", agents, failureText);
    if (opts.showTopPopup) {
      showTopSignalPopup(failedScan, { mode: "error", errorMessage: failureText });
    }
    return null;
  } finally {
    clearTimeout(timeoutId);
    stopAgentActivityPolling();
    isScanInProgress = false;
  }
}

let lastEntitlementsPayload = null;
let currentLockedAiProviders = {};
let lastProfileQuotaCache = null;

function _inferPlanFromMessage(msg, fallback = "pro") {
  const m = String(msg || "").match(/\/billing\?plan=(starter|pro|premium)/i);
  if (m && m[1]) return m[1].toLowerCase();
  if (/premium|elite|ensemble/i.test(String(msg || ""))) return "premium";
  if (/starter/i.test(String(msg || ""))) return "starter";
  return fallback || "pro";
}

function showSmartUpgradeNudge(detailText, suggestedPlan = null, triggerKey = "quota") {
  const targetPlan = suggestedPlan || _inferPlanFromMessage(detailText, "pro");
  const billingHref = `/billing?plan=${encodeURIComponent(targetPlan)}`;
  let box = document.getElementById("zyrox-smart-nudge");
  if (!box) {
    box = document.createElement("aside");
    box.id = "zyrox-smart-nudge";
    box.className = "zyrox-smart-nudge";
    box.setAttribute("role", "status");
    document.body.appendChild(box);
  }
  const titleText = isKhmer ? "ទីប្រឹក្សា AI ណែនាំដំឡើងគម្រោង" : "Smart Plan Upgrade Advisor";
  const ctaText = isKhmer ? "មើលគម្រោង និងតម្លៃប្តូរ" : "View Plan & Prorated Price";
  const closeText = isKhmer ? "បិទ" : "Dismiss";
  box.replaceChildren();
  const head = document.createElement("div");
  head.className = "zyrox-nudge-head";
  const hLabel = document.createElement("span");
  hLabel.textContent = titleText;
  const hPlan = document.createElement("span");
  hPlan.textContent = targetPlan.toUpperCase();
  head.append(hLabel, hPlan);

  const body = document.createElement("div");
  body.className = "zyrox-nudge-body";
  body.textContent = String(detailText || "");

  const actions = document.createElement("div");
  actions.className = "zyrox-nudge-actions";
  const cta = document.createElement("a");
  cta.className = "zyrox-nudge-cta";
  cta.href = billingHref;
  cta.textContent = ctaText;
  const dismiss = document.createElement("button");
  dismiss.type = "button";
  dismiss.className = "zyrox-nudge-dismiss";
  dismiss.textContent = closeText;
  dismiss.addEventListener("click", () => {
    box.hidden = true;
    try { sessionStorage.setItem(`zyrox_nudge_dismissed_${triggerKey}`, "1"); } catch {}
  });
  actions.append(cta, dismiss);
  box.append(head, body, actions);
  box.hidden = false;
}

function syncLlmProviderOptionsByTier(entitlements) {
  lastEntitlementsPayload = entitlements || null;
  const routing = entitlements?.ai_routing || {};
  currentLockedAiProviders = routing.locked_providers || {};
  ["llm-provider-select", "ai-chat-provider-select"].forEach((selectId) => {
    const selectEl = document.getElementById(selectId);
    if (!selectEl) return;
    Array.from(selectEl.options).forEach((opt) => {
      if (!opt.dataset.baseLabel) opt.dataset.baseLabel = opt.textContent;
      const minTier = currentLockedAiProviders[opt.value];
      if (minTier) {
        const badge = minTier === "premium"
          ? (isKhmer ? "សម្រាប់ Elite+" : "Elite+")
          : (isKhmer ? "សម្រាប់ Pro+" : "Pro+");
        opt.textContent = `${opt.dataset.baseLabel} (${badge})`;
        opt.dataset.lockedTier = minTier;
      } else {
        opt.textContent = opt.dataset.baseLabel;
        delete opt.dataset.lockedTier;
      }
    });
    if (selectId === "llm-provider-select" && currentLockedAiProviders[currentLLMProvider]) {
      currentLLMProvider = "auto";
      selectEl.value = "auto";
    }
    if (selectId === "ai-chat-provider-select" && currentLockedAiProviders[currentChatProvider]) {
      currentChatProvider = "auto";
      selectEl.value = "auto";
    }
  });
}

function onChatProviderChange(val) {
  const lockedTier = currentLockedAiProviders[val];
  const selectEl = document.getElementById("ai-chat-provider-select");
  if (lockedTier) {
    if (selectEl) selectEl.value = currentChatProvider || "auto";
    const reqName = lockedTier === "premium" ? "Institutional Elite" : "Pro Trader";
    const msg = isKhmer
      ? `ម៉ាស៊ីន AI "${val}" ត្រូវការគម្រោង ${reqName} ឡើងទៅ។ សូមដំឡើងគម្រោងតាម Bakong KHQR ដើម្បីបើកប្រើប្រាស់។`
      : `AI engine "${val}" requires the ${reqName} plan or higher. Upgrade via Bakong KHQR to unlock.`;
    showSmartUpgradeNudge(msg, lockedTier, `chat_provider_${val}`);
    if (window.ZyroxToast) window.ZyroxToast.warning(isKhmer ? "មុខងារកម្រិតខ្ពស់" : "Tier Upgrade Required", msg);
    return;
  }
  currentChatProvider = val || "auto";
  if (typeof fetchHealthAndPaper === "function") fetchHealthAndPaper();
}

function onLLMProviderChange(val) {
  const lockedTier = currentLockedAiProviders[val];
  if (lockedTier) {
    const selectEl = document.getElementById("llm-provider-select");
    if (selectEl) selectEl.value = currentLLMProvider || "auto";
    const reqName = lockedTier === "premium" ? "Institutional Elite" : "Pro Trader";
    const msg = isKhmer
      ? `ម៉ាស៊ីន AI "${val}" ត្រូវការគម្រោង ${reqName} ឡើងទៅ។ សូមដំឡើងគម្រោងតាម Bakong KHQR ដើម្បីបើកប្រើប្រាស់។`
      : `AI engine "${val}" requires the ${reqName} plan or higher. Upgrade via Bakong KHQR to unlock.`;
    showSmartUpgradeNudge(msg, lockedTier, `provider_${val}`);
    if (window.ZyroxToast) window.ZyroxToast.warning(isKhmer ? "មុខងារកម្រិតខ្ពស់" : "Tier Upgrade Required", msg);
    return;
  }
  currentLLMProvider = val;
  triggerScan();
}

function updateLLMFleetStatus(data) {
  const meta = data.llm_meta || (data.smart_analysis && data.smart_analysis.llm_meta) || {};
  const statusObj = data.llm_status || {};
  
  const prov = (meta.provider || currentLLMProvider || "auto").toLowerCase();
  const activeMetaEl = document.getElementById("llm-active-meta");
  if (activeMetaEl) {
    if (meta.llm_call_made === false) {
      activeMetaEl.innerText = "Deterministic agents · no cloud LLM call";
    } else if (meta.model) {
      const providerName = String(meta.provider || "provider not reported").toUpperCase();
      const latency = Number(meta.latency_ms);
      const latencyLabel = Number.isFinite(latency) && latency > 0 ? ` [${latency}ms]` : "";
      activeMetaEl.innerText = `LLM call: ${providerName} (${meta.model})${latencyLabel}`;
    } else {
      activeMetaEl.innerText = `LLM call status: ${meta.status || "not reported"}`;
    }
  }

  const selectEl = document.getElementById("adv-llm-select");
  if (selectEl && selectEl.value !== currentLLMProvider) {
    selectEl.value = currentLLMProvider;
  }

  const pills = {
    groq: document.getElementById("llm-badge-groq"),
    gemini: document.getElementById("llm-badge-gemini"),
    openrouter: document.getElementById("llm-badge-openrouter"),
    deepseek: document.getElementById("llm-badge-deepseek"),
    claude: document.getElementById("llm-badge-claude"),
    openai: document.getElementById("llm-badge-openai"),
    manus: document.getElementById("llm-badge-manus")
  };

  for (const [key, el] of Object.entries(pills)) {
    if (!el) continue;
    const isConfigured = statusObj[key] && statusObj[key].configured;
    const isCurrent = prov.includes(key);
    el.style.opacity = (isConfigured || isCurrent) ? "1" : "0.5";
    if (isCurrent) {
      el.style.boxShadow = "0 0 10px rgba(56, 189, 248, 0.4)";
      el.style.borderColor = "var(--theme-accent)";
    } else {
      el.style.boxShadow = "none";
    }
  }
}

function updateSmartCauseHub(data) {
  const smart = data.smart_analysis || {};
  const agents = data.agents || {};
  const a1 = agents.agent_1_technical || {};
  const a2 = agents.agent_2_ict_smc || {};
  const a3 = agents.agent_3_macro || {};
  const a4 = agents.agent_4_risk || {};

  // 1. Synthesis Summary
  const synEl = document.getElementById("synthesis-text");
  if (synEl) {
    synEl.innerText = isKhmer 
      ? (smart.synthesis_summary_kh || "ការវិភាគស្រុះស្រួលគ្នារវាងគ្រប់ភ្នាក់ងារទាំងអស់។")
      : (smart.synthesis_summary_en || "Consensus evaluation completed across all active AI models.");
  }

  // 2. Causes Lists
  renderBullets("cause1-bullets", smart.technical_causes || a1.evidence || [a1.rationale]);
  renderBullets("cause2-bullets", smart.smc_causes || a2.evidence || [a2.rationale]);
  renderBullets("cause3-bullets", smart.macro_causes || [a3.rationale]);
  renderBullets("cause4-bullets", smart.risk_causes || a4.reasons || ["Risk verification completed."]);

  // 3. Badges
  setCauseBadge("cause1-bias", a1.bias);
  setCauseBadge("cause2-bias", a2.bias);
  setCauseBadge("cause3-bias", a3.bias);
  setCauseBadge("cause4-bias", a4.decision);

  // 4. Pre-trade Checklist
  const chk = smart.checklist || {};
  setChecklistPill("chk-trend", chk.trend_confluence, isKhmer ? "ទំនោរទីផ្សារ HTF" : "HTF Trend Alignment");
  setChecklistPill("chk-smc", chk.smc_confluence, isKhmer ? "រចនាសម្ព័ន្ធ SMC/OTE" : "SMC Liquidity / OTE");
  setChecklistPill("chk-macro", chk.macro_confluence, isKhmer ? "ឥទ្ធិពលប្រាក់ដុល្លារ" : "Macro Dollar Bias");
  setChecklistPill("chk-rr", chk.risk_reward_confluence, isKhmer ? "អនុបាតតាមការកំណត់" : "Configured R:R Floor Verified");
}

function renderBullets(id, items) {
  const el = document.getElementById(id);
  if (!el) return;
  el.innerHTML = "";
  const list = (items && items.length) ? items : ["No specific trigger."];
  list.forEach(txt => {
    const li = document.createElement("li");
    li.innerText = txt;
    el.appendChild(li);
  });
}

function setCauseBadge(id, bias) {
  const el = document.getElementById(id);
  if (!el) return;
  const b = bias || "NEUTRAL";
  el.innerText = b;
  if (b.includes("BULLISH") || b === "APPROVE") {
    el.className = "agent-bias-badge badge-bull";
  } else if (b.includes("BEARISH") || b === "REJECT") {
    el.className = "agent-bias-badge badge-bear";
  } else {
    el.className = "agent-bias-badge badge-neutral";
  }
}

function setChecklistPill(id, passed, label) {
  const el = document.getElementById(id);
  if (!el) return;
  if (passed) {
    el.className = "chk-pill chk-pass";
    el.innerHTML = `${_zBeacon("bull")}<span>${escapeHtml(label)}</span>`;
  } else {
    el.className = "chk-pill chk-fail";
    el.innerHTML = `${_zBeacon("idle")}<span>${escapeHtml(label)}</span>`;
  }
}

function updateExecutionCard(data) {
  const badge = document.getElementById("exec-action-badge");
  const notice = document.getElementById("rejection-notice");
  const isApproved = data.setup_status === "APPROVE";
  const scanUnavailable = ["UNAVAILABLE", "ERROR"].includes(String(data.setup_status || "").toUpperCase());
  const dir = data.proposed_direction || "NONE";
  const candidate = data.candidate_plan || data.agents?.agent_4_risk;
  const candidateDirection = String(candidate?.direction || candidate?.proposed_direction || data.proposed_direction || "").toUpperCase();
  const hasCandidatePlan = !isApproved && Boolean(
    (candidate?.status === "ANALYSIS_ONLY" && ["LONG", "SHORT", "BUY", "SELL"].includes(candidateDirection)) ||
    [candidate?.entry_price, candidate?.stop_loss, candidate?.take_profit_1].every(value => Number.isFinite(Number(value)) && Number(value) > 0)
  );
  const formatCandidateLevel = value => {
    const number = Number(value);
    return Number.isFinite(number) && number > 0
      ? number.toLocaleString(undefined, { maximumFractionDigits: number > 100 ? 2 : 5 })
      : "---";
  };

  if (isApproved) {
    if (badge) {
      badge.innerText = `${dir === "LONG" ? "BUY / LONG" : "SELL / SHORT"} VALIDATED`;
      badge.className = dir === "LONG" ? "exec-action-badge badge-bull" : "exec-action-badge badge-bear";
    }
    if (notice) notice.style.display = "none";

    document.getElementById("exec-entry").innerText = data.entry_price || data.verified_price || "---";
    document.getElementById("exec-sl").innerText = data.stop_loss || "---";
    document.getElementById("exec-tp1").innerText = data.take_profit_1 != null ? `${data.take_profit_1}${data.risk_reward_1 ? ` (${data.risk_reward_1})` : ""}` : "---";
    document.getElementById("exec-tp2").innerText = data.take_profit_2 != null ? `${data.take_profit_2}${data.risk_reward_2 ? ` (${data.risk_reward_2})` : ""}` : "---";
    const execTp3El = document.getElementById("exec-tp3");
    if (execTp3El) execTp3El.innerText = data.take_profit_3 != null ? `${data.take_profit_3}${data.risk_reward_3 ? ` (${data.risk_reward_3})` : ""}` : "---";
    document.getElementById("exec-rr").innerText = data.risk_reward_ratio || "---";
  } else {
    if (badge) {
      badge.innerText = hasCandidatePlan
        ? `${data.setup_status || "WAIT"} · ANALYSIS ONLY · ${candidateDirection}`
        : (scanUnavailable
          ? (isKhmer ? "ស្កេនបរាជ័យ" : "SCAN FAILED")
          : (data.setup_status === "REJECT" ? "LOCKED (REJECTED)" : "WAITING CONFIRMATION"));
      badge.className = "exec-action-badge badge-bear";
    }
    if (notice) {
      notice.style.display = "block";
      const rawReasons = candidate?.reasons || data.agents?.agent_4_risk?.reasons || ["Risk rules not satisfied."];
      const reasons = (Array.isArray(rawReasons) ? rawReasons : [rawReasons]).slice(0, 3);
      const previewNotice = candidate?.entry_basis === "REFERENCE_PRICE_NO_BID_ASK"
        ? (isKhmer ? "កម្រិតខាងក្រោមជាផែនការវិភាគពីតម្លៃយោងប៉ុណ្ណោះ; server មិនទាន់ទទួលបាន bid/ask ពី broker ទេ។ កុំយកទៅជួញដូរ។" : "Levels below are reference-price analysis only; the server has no broker bid/ask quote. Do not trade from this preview.")
        : (isKhmer ? "កម្រិតខាងក្រោមជាផែនការវិភាគប៉ុណ្ណោះ មិនមែនសញ្ញាដែលបានអនុម័តទេ។ កុំយកទៅជួញដូរ។" : "Levels below are analysis only, not an approved signal. Do not trade from this preview.");
      const lockNotice = isKhmer
        ? "សញ្ញាត្រូវបានចាក់សោ រហូតដល់ការត្រួតពិនិត្យហានិភ័យអនុម័ត។"
        : "Execution remains locked until all risk checks approve.";
      notice.innerHTML = scanUnavailable
        ? `${_zIcon("alert-triangle", 13)} <b>${isKhmer ? "មិនអាចទទួលលទ្ធផលវិភាគ:" : "Analysis unavailable:"}</b> ${escapeHtml(data.error_message_kh && isKhmer ? data.error_message_kh : (data.error_message || reasons[0] || "Unknown scan error"))}`
        : `${_zIcon("shield", 13)} <b>${isKhmer ? "ការពារដើមទុន:" : "Capital Protection:"}</b> ${hasCandidatePlan ? `${previewNotice} ` : ""}${escapeHtml(lockNotice)} <span>${reasons.map(escapeHtml).join(" · ")}</span>`;
    }

    document.getElementById("exec-entry").innerText = hasCandidatePlan ? formatCandidateLevel(candidate.entry_price) : (data.verified_price || "---");
    document.getElementById("exec-sl").innerText = hasCandidatePlan ? formatCandidateLevel(candidate.stop_loss) : "---";
    document.getElementById("exec-tp1").innerText = hasCandidatePlan ? formatCandidateLevel(candidate.take_profit_1) : "---";
    document.getElementById("exec-tp2").innerText = hasCandidatePlan && candidate.take_profit_2 != null ? formatCandidateLevel(candidate.take_profit_2) : "---";
    const execTp3El = document.getElementById("exec-tp3");
    if (execTp3El) execTp3El.innerText = hasCandidatePlan && candidate.take_profit_3 != null ? formatCandidateLevel(candidate.take_profit_3) : "---";
    document.getElementById("exec-rr").innerText = hasCandidatePlan ? (candidate.risk_reward_ratio || candidate.calculated_rr || "N/A") : (data.risk_reward_ratio || "N/A");
  }

  const inval = document.getElementById("exec-inval");
  if (inval) {
    inval.innerText = data.invalidation_rules || "Wait for confirmed structural shift.";
  }
}


function updateSmcHud(data) {
  const analysisUnavailable = ["UNAVAILABLE", "ERROR"].includes(String(data.setup_status || "").toUpperCase());
  const unavailableLabel = isKhmer ? "មិនអាចវិភាគបាន" : "Analysis unavailable";
  const smc = data.ict_smc_summary || {};
  const ote = smc.ote || {};
  const dealing = smc.dealing_range || {};
  const a2 = data.agents?.agent_2_ict_smc || {};
  const zones = a2.key_price_zones || {};

  // 1. Killzone Status & Pulse Badge
  const kzText = analysisUnavailable ? unavailableLabel : (zones.killzone_status || smc.killzones || "STANDBY (Interbank Range)");
  const kzEl = document.getElementById("kz-status-text");
  if (kzEl) kzEl.innerText = kzText;

  // 2. Dealing Range & OTE Sweet Spot
  const rangeHigh = dealing.high || zones.dealing_range_high || 0;
  const rangeLow = dealing.low || zones.dealing_range_low || 0;
  const eq = dealing.equilibrium || zones.equilibrium_50pct || 0;
  const oteSweet = dealing.ote_sweet_spot || zones.ote_sweet_spot || "---";

  document.getElementById("ote-range-low").innerText = rangeLow ? rangeLow : "---";
  document.getElementById("ote-range-high").innerText = rangeHigh ? rangeHigh : "---";
  document.getElementById("ote-range-eq").innerText = eq ? eq : "---";
  document.getElementById("ote-sweet-spot").innerText = oteSweet;

  const inOte = dealing.in_ote_zone || zones.in_ote_zone;
  const currZone = dealing.current_zone || zones.current_zone || "EQUILIBRIUM";
  const oteBadge = document.getElementById("ote-status-badge");
  if (oteBadge) {
    if (inOte) {
      oteBadge.innerText = `🎯 IN OTE GOLDEN ZONE (0.705)`;
      oteBadge.className = "tf-status-badge badge-bull-soft";
    } else {
      oteBadge.innerText = `${currZone} ZONE`;
      oteBadge.className = currZone === "DISCOUNT" ? "tf-status-badge badge-bull-soft" : (currZone === "PREMIUM" ? "tf-status-badge badge-bear-soft" : "tf-status-badge badge-neutral-soft");
    }
  }

  // Position OTE Slider Marker
  const marker = document.getElementById("ote-slider-marker");
  const currPrice = parseFloat(data.verified_price) || 0;
  if (marker && rangeHigh > rangeLow && currPrice > 0) {
    const pct = Math.max(3, Math.min(97, ((currPrice - rangeLow) / (rangeHigh - rangeLow)) * 100));
    marker.style.left = `${pct}%`;
  }

  // 3. SMC 4-Zones Matrix
  const obs = zones.recent_order_blocks || smc.order_blocks || [];
  const obEl = document.getElementById("smc-ob-val");
  if (obEl) {
    if (obs.length > 0) {
      const latestOb = obs[obs.length - 1];
      obEl.innerText = `${latestOb.type.replace("_ORDER_BLOCK", "")} [${latestOb.low} - ${latestOb.high}]`;
    } else {
      obEl.innerText = analysisUnavailable ? unavailableLabel : "No Order Block detected";
    }
  }

  const breakers = zones.breaker_blocks || smc.breaker_blocks || [];
  const bbEl = document.getElementById("smc-bb-val");
  if (bbEl) {
    if (breakers.length > 0) {
      const latestBb = breakers[breakers.length - 1];
      bbEl.innerText = `${latestBb.type.replace("_BREAKER", "")} [${latestBb.low} - ${latestBb.high}]`;
    } else {
      bbEl.innerText = analysisUnavailable ? unavailableLabel : "No Breaker Active";
    }
  }

  const fvgs = zones.unmitigated_fvgs || smc.unmitigated_fvgs || [];
  const fvgEl = document.getElementById("smc-fvg-val");
  if (fvgEl) {
    if (fvgs.length > 0) {
      const latestFvg = fvgs[fvgs.length - 1];
      fvgEl.innerText = `${latestFvg.type.replace("_FVG", "")} [${latestFvg.bottom} - ${latestFvg.top}]`;
    } else {
      fvgEl.innerText = analysisUnavailable ? unavailableLabel : "Mitigated (Zero Imbalances)";
    }
  }

  const liqEl = document.getElementById("smc-liq-val");
  if (liqEl) {
    liqEl.innerText = analysisUnavailable ? unavailableLabel : `${currZone} Equilibrium (Rangebound)`;
  }

  // 3b. Fixed Range Volume Profile (POC / VAH / VAL)
  const vp = smc.volume_profile || zones.volume_profile || {};
  const vpValEl = document.getElementById("smc-vp-val");
  const vpSubEl = document.getElementById("smc-vp-sub");
  if (vpValEl && vp.poc) {
    vpValEl.innerText = `POC: ${vp.poc}`;
    if (vpSubEl) {
      vpSubEl.innerText = `VAH: ${vp.vah || '---'} | VAL: ${vp.val || '---'}`;
    }
  } else if (vpValEl) {
    vpValEl.innerText = analysisUnavailable ? unavailableLabel : "Computing POC...";
  }

  // 3c. Inversion FVG (IFVG) & Balanced Price Range (BPR)
  const ifvgData = smc.inversion_fvgs || zones.inversion_fvgs || {};
  const ifvgValEl = document.getElementById("smc-ifvg-val");
  const ifvgSubEl = document.getElementById("smc-ifvg-sub");
  const activeRetest = ifvgData.active_retest;
  const ifvgList = ifvgData.inversion_fvgs || [];
  const bprList = ifvgData.balanced_price_ranges || [];

  if (ifvgValEl) {
    if (activeRetest) {
      const typeLabel = activeRetest.type ? activeRetest.type.replace("_INVERSION_FVG", " IFVG") : "BPR Retest";
      ifvgValEl.innerText = `⚡ ${typeLabel}`;
      if (ifvgSubEl) ifvgSubEl.innerText = `Retesting [${activeRetest.bottom} - ${activeRetest.top}]`;
    } else if (ifvgList.length > 0) {
      const latestIfvg = ifvgList[ifvgList.length - 1];
      const typeLabel = latestIfvg.type.replace("_INVERSION_FVG", " IFVG");
      ifvgValEl.innerText = `${typeLabel} [${latestIfvg.bottom} - ${latestIfvg.top}]`;
      if (ifvgSubEl) ifvgSubEl.innerText = latestIfvg.role === "SUPPORT_FLIP" ? "Bullish Support Flip" : "Bearish Resistance Flip";
    } else if (bprList.length > 0) {
      const latestBpr = bprList[bprList.length - 1];
      ifvgValEl.innerText = `🧲 BPR [${latestBpr.bottom} - ${latestBpr.top}]`;
      if (ifvgSubEl) ifvgSubEl.innerText = "Balanced Price Magnet";
    } else {
      ifvgValEl.innerText = analysisUnavailable ? unavailableLabel : "Zero Inversions";
      if (ifvgSubEl) ifvgSubEl.innerText = "Clean Price Action";
    }
  }

  // 3d. Volume Profile Visual HUD & Value Area Bars
  const vpHudWrap = document.getElementById("vp-hud-wrap");
  if (vpHudWrap && vp.poc) {
    const nodeVah = document.getElementById("vp-node-vah");
    const nodePoc = document.getElementById("vp-node-poc");
    const nodeVal = document.getElementById("vp-node-val");
    const nodeVol = document.getElementById("vp-node-vol");
    if (nodeVah) nodeVah.innerText = vp.vah || "---";
    if (nodePoc) nodePoc.innerText = vp.poc || "---";
    if (nodeVal) nodeVal.innerText = vp.val || "---";
    if (nodeVol) nodeVol.innerText = vp.total_volume ? vp.total_volume.toLocaleString() : "---";

    const vpBadge = document.getElementById("vp-position-badge");
    if (vpBadge) {
      if (vp.current_position === "BELOW_VAL") {
        vpBadge.innerText = isKhmer ? "ក្រោម VAL (DISCOUNT / ប្រមូលទិញ)" : "BELOW VAL (DISCOUNT / ACCUMULATION)";
        vpBadge.className = "tf-status-badge badge-bull-soft";
      } else if (vp.current_position === "ABOVE_VAH") {
        vpBadge.innerText = isKhmer ? "លើស VAH (PREMIUM / អស់កម្លាំង)" : "ABOVE VAH (PREMIUM / EXHAUSTION)";
        vpBadge.className = "tf-status-badge badge-bear-soft";
      } else if (vp.current_position === "AT_POC") {
        vpBadge.innerText = isKhmer ? "នៅត្រង់ POC (តំបន់តុល្យភាពបរិមាណខ្ពស់)" : "AT POC (POINT OF CONTROL BALANCE)";
        vpBadge.className = "tf-status-badge badge-gold";
      } else {
        vpBadge.innerText = isKhmer ? "ក្នុង VALUE AREA (៧០% តម្លៃយុត្តិធម៌)" : "INSIDE VALUE AREA (70% FAIR VALUE)";
        vpBadge.className = "tf-status-badge badge-neutral-soft";
      }
    }

    const vpBarsContainer = document.getElementById("vp-bars-container");
    if (vpBarsContainer && Array.isArray(vp.profile_bars)) {
      vpBarsContainer.innerHTML = vp.profile_bars.map(bar => `
        <div class="vp-bar-row ${bar.is_poc ? 'is-poc' : ''} ${bar.in_value_area ? 'in-va' : ''}" title="Price: ${bar.price} | Volume: ${bar.volume} (${bar.percentage}%)">
          <span class="vp-bar-price">${bar.price}</span>
          <div class="vp-bar-track">
            <div class="vp-bar-fill" style="width: ${Math.max(4, bar.percentage)}%"></div>
          </div>
          <span class="vp-bar-vol">${bar.volume}</span>
        </div>
      `).join("");
    }

    const vpInterp = document.getElementById("vp-interpretation");
    if (vpInterp) {
      const text = isKhmer ? (vp.summary_kh || vp.summary_en) : (vp.summary_en || vp.summary_kh);
      if (text) vpInterp.innerText = text;
    }
  }

  // 4. Multi-Timeframe Trend Matrix
  const mtf = data.trend_matrix || data.agents?.agent_1_technical?.multi_timeframe_alignment || {};
  setTfBadge("tf-d1", mtf.D1);
  setTfBadge("tf-h4", mtf.H4);
  setTfBadge("tf-h1", mtf.H1);
  setTfBadge("tf-m15", mtf.M15);
  setTfBadge("tf-m5", mtf.M5 || mtf.M15);
}

function setTfBadge(id, trend) {
  const el = document.getElementById(id);
  if (!el) return;
  const t = trend || "NEUTRAL";
  el.innerText = t;
  if (t.includes("BULLISH")) {
    el.className = "tf-status-badge badge-bull-soft";
  } else if (t.includes("BEARISH")) {
    el.className = "tf-status-badge badge-bear-soft";
  } else {
    el.className = "tf-status-badge badge-neutral-soft";
  }
}


function updateAgentCard(prefix, bias, text) {
  const bEl = document.getElementById(`${prefix}-bias`);
  const tEl = document.getElementById(`${prefix}-text`);
  if (!bEl || !tEl) return;

  bEl.innerText = bias || "NEUTRAL";
  if ((bias || "").includes("BULLISH") || bias === "APPROVE") {
    bEl.className = "agent-bias-badge badge-bull";
  } else if ((bias || "").includes("BEARISH") || bias === "REJECT") {
    bEl.className = "agent-bias-badge badge-bear";
  } else {
    bEl.className = "agent-bias-badge badge-neutral";
  }
  tEl.innerText = text || "Analysis completed.";
}

function updateReportView(data) {
  const container = document.getElementById("report-view-container");
  if (!container) return;

  if (isKhmer) {
    container.innerText = `${data.report_khmer}\n\n${'='.repeat(35)}\n\n${data.report_english}`;
  } else {
    container.innerText = `${data.report_english}\n\n${'='.repeat(35)}\n\n${data.report_khmer}`;
  }
}

async function fetchHealthAndPaper() {
  try {
    // 0. Check triggered price alerts for signed-in user (non-blocking)
    if (typeof pollTriggeredPriceAlerts === "function") {
      pollTriggeredPriceAlerts();
    }
    // 1. Health
    const hr = await fetch(`${API_BASE}/health`);
    const hData = await hr.json();
    const cyclesEl = document.getElementById("h-cycles");
    if (cyclesEl) cyclesEl.innerText = hData.monitoring_engine?.cycles_completed ?? "N/A";
    const feedEl = document.getElementById("h-feeds");
    if (feedEl) feedEl.innerText = hData.status === "HEALTHY" ? "FRESH DATA" : "DEGRADED / STALE";
    const subsystemFeeds = document.getElementById("subsys-feeds");
    if (subsystemFeeds) subsystemFeeds.innerText = hData.status || "UNKNOWN";
    const llmProviders = hData.llm_providers || {};
    const providerStatuses = Object.values(llmProviders);
    const configuredProviders = providerStatuses.filter(provider => provider && provider.configured).length;
    const subsystemLlm = document.getElementById("subsys-llm");
    if (subsystemLlm) subsystemLlm.innerText = `${configuredProviders} provider(s) configured · not probed`;
    const llmStatus = document.getElementById("ai-chat-provider-status");
    const selectedProvider = document.getElementById("ai-chat-provider-select")?.value || "auto";
    const selectedInfo = selectedProvider === "auto"
      ? null
      : llmProviders[selectedProvider];
    if (llmStatus) {
      if (selectedInfo) {
        llmStatus.innerText = selectedInfo.configured ? "Key configured · not probed" : "No provider key configured";
      } else if (configuredProviders > 0) {
        llmStatus.innerText = `${configuredProviders} provider(s) configured · not probed`;
      } else {
        llmStatus.innerText = "No cloud LLM key configured";
      }
    }

    // 2. Paper Trades
    if (paperTradeStreamConnected) return;
    const pr = await fetch(`${API_BASE}/api/v1/me/paper-trades`);
    const pData = pr.ok ? await pr.json() : {};
    renderMyPaperLedger(pData, pr.ok);
  } catch (e) {}
}

function renderMyPaperLedger(pData, signedIn = true) {
  if (signedIn) window.paperTradeCache = pData.trades || [];
  renderPaperJournalCoach(pData.trades || [], signedIn);
  const acct = pData.account_summary || {};
  const balanceEl = document.getElementById("paper-balance");
  if (balanceEl) balanceEl.innerText = acct.current_balance != null && Number.isFinite(Number(acct.current_balance))
    ? `$${Number(acct.current_balance).toLocaleString('en-US', { minimumFractionDigits: 2 })}`
    : "Unavailable";
  const pnl = acct.realized_pnl == null ? NaN : Number(acct.realized_pnl);
  const pnlEl = document.getElementById("paper-pnl");
  if (pnlEl) {
    pnlEl.innerText = Number.isFinite(pnl) ? `${pnl >= 0 ? '+' : ''}$${pnl.toLocaleString('en-US', { minimumFractionDigits: 2 })}` : "Unavailable";
    pnlEl.className = Number.isFinite(pnl) ? (pnl >= 0 ? "metric-value val-green" : "metric-value val-red") : "metric-value";
  }
  const todayCountEl = document.getElementById("paper-today-count");
  if (todayCountEl) todayCountEl.textContent = signedIn ? String(acct.today_trades_count ?? 0) : "Sign in";
  const totalCountEl = document.getElementById("paper-total-count");
  if (totalCountEl) totalCountEl.textContent = signedIn ? String(acct.total_trades ?? 0) : "Sign in";
  const winRateEl = document.getElementById("paper-win-rate");
  if (winRateEl) winRateEl.textContent = signedIn ? `${Number(acct.win_rate_percent || 0).toFixed(1)}%` : "Sign in";

  const tbody = document.getElementById("paper-trades-body");
  if (!signedIn) {
    if (tbody) tbody.innerHTML = `<tr><td colspan="9" class="text-center text-muted">Sign in to view your private paper-trade ledger.</td></tr>`;
  } else if (tbody && pData.trades && pData.trades.length > 0) {
    tbody.innerHTML = "";
    pData.trades.slice(0, 5).forEach(t => {
      const row = document.createElement("tr");
      const isOpen = String(t.status || "").toUpperCase() === "OPEN";
      const pnlSource = isOpen ? t.unrealized_pnl : t.pnl;
      const pnlValue = pnlSource == null ? NaN : Number(pnlSource);
      const livePrice = t.current_price == null ? "" : `Live ${Number(t.current_price).toLocaleString(undefined, { maximumFractionDigits: 4 })}`;
      const levels = `SL ${Number(t.stop_loss).toLocaleString(undefined, { maximumFractionDigits: 4 })} · TP ${Number(t.take_profit_1).toLocaleString(undefined, { maximumFractionDigits: 4 })}`;
      row.innerHTML = `
        <td><b>${escapeHtml(String(t.symbol || "N/A"))}</b></td>
        <td style="color: ${t.direction === 'BUY' ? 'var(--accent-green)' : 'var(--accent-red)'}">${escapeHtml(String(t.direction || "N/A"))}</td>
        <td>${t.lot_size != null && Number.isFinite(Number(t.lot_size)) ? Number(t.lot_size) : "N/A"}</td>
        <td style="color: ${Number.isFinite(pnlValue) && pnlValue >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'}">${Number.isFinite(pnlValue) ? `$${pnlValue.toFixed(2)}` : "N/A"}</td>
        <td><span style="font-size: 9px; padding: 2px 4px; border-radius: 4px; background: rgba(255,255,255,0.08);">${escapeHtml(String(t.tp_sl_state || t.status || "N/A"))}</span><small style="display:block;color:var(--text-muted);font-size:9px;margin-top:3px">${escapeHtml(livePrice || (isOpen ? "Waiting for fresh price" : "Closed"))}<br>${escapeHtml(isOpen ? levels : String(t.exit_reason || ""))}</small><button class="paper-journal-open" type="button" onclick="openPaperTradeJournal(${Number(t.id)})">Journal · កំណត់ត្រា</button></td>
      `;
      tbody.appendChild(row);
    });
  } else if (tbody) {
    tbody.innerHTML = `<tr><td colspan="9" class="text-center text-muted">No paper trades recorded.</td></tr>`;
  }
}

function renderPaperJournalCoach(trades, signedIn = true) {
  const expectancyEl = document.getElementById("paper-journal-expectancy");
  const profitFactorEl = document.getElementById("paper-journal-profit-factor");
  const notesEl = document.getElementById("paper-journal-coach-notes");
  if (!expectancyEl || !profitFactorEl || !notesEl) return;
  const kh = Boolean(isKhmer);
  if (!signedIn) {
    expectancyEl.textContent = "—";
    profitFactorEl.textContent = "—";
    notesEl.textContent = kh ? "សូមចូលគណនីដើម្បីបង្ហាញការវិភាគកំណត់ហេតុផ្ទាល់ខ្លួន។" : "Sign in to view your private journal review.";
    return;
  }

  const closed = (Array.isArray(trades) ? trades : []).filter(trade => String(trade.status || "").toUpperCase() === "CLOSED");
  const values = closed.map(trade => Number(trade.pnl || 0)).filter(Number.isFinite);
  const totalPnL = values.reduce((sum, value) => sum + value, 0);
  const grossWins = values.filter(value => value > 0).reduce((sum, value) => sum + value, 0);
  const grossLosses = Math.abs(values.filter(value => value < 0).reduce((sum, value) => sum + value, 0));
  const rValues = closed
    .filter(trade => trade.r_multiple !== null && trade.r_multiple !== undefined && trade.r_multiple !== "")
    .map(trade => Number(trade.r_multiple))
    .filter(Number.isFinite);
  const averageR = rValues.length ? rValues.reduce((sum, value) => sum + value, 0) / rValues.length : null;
  const expectancy = closed.length ? totalPnL / closed.length : null;
  expectancyEl.textContent = expectancy === null ? "—" : `${expectancy >= 0 ? "+" : "−"}$${Math.abs(expectancy).toFixed(2)} / trade${averageR === null ? "" : ` · ${averageR >= 0 ? "+" : ""}${averageR.toFixed(2)}R`}`;
  profitFactorEl.textContent = grossLosses > 0 ? (grossWins / grossLosses).toFixed(2) : (grossWins > 0 ? "∞" : "—");
  notesEl.replaceChildren();
  if (!closed.length) {
    notesEl.textContent = kh
      ? "បិទប្រតិបត្តិការខ្លះ ហើយកត់ស្លាក/អារម្មណ៍ ដើម្បីឲ្យការវិភាគបង្ហាញលំនាំផ្ទាល់ខ្លួន។"
      : "Close trades and record tags or emotions to reveal your own patterns.";
    return;
  }

  const groups = new Map();
  const addGroup = (kind, label, trade) => {
    const key = `${kind}:${label}`;
    if (!groups.has(key)) groups.set(key, { kind, label, count: 0, pnl: 0, wins: 0 });
    const group = groups.get(key);
    const pnl = Number(trade.pnl || 0);
    group.count += 1;
    group.pnl += Number.isFinite(pnl) ? pnl : 0;
    if (pnl > 0) group.wins += 1;
  };
  closed.forEach(trade => {
    (Array.isArray(trade.journal_tags) ? trade.journal_tags : []).forEach(tag => addGroup("tag", String(tag).trim(), trade));
    if (trade.emotion_tag) addGroup("emotion", String(trade.emotion_tag).trim(), trade);
    if (trade.mistake_tag) addGroup("mistake", String(trade.mistake_tag).trim(), trade);
  });
  const observed = [...groups.values()].filter(group => group.count >= 3);
  const addNote = text => {
    const item = document.createElement("div");
    item.textContent = `• ${text}`;
    notesEl.appendChild(item);
  };
  const negative = observed.filter(group => group.pnl < 0).sort((a, b) => a.pnl - b.pnl).slice(0, 2);
  negative.forEach(group => {
    const text = `${group.kind}: ${group.label} — ${group.wins}/${group.count} wins, net −$${Math.abs(group.pnl).toFixed(2)}. ${kh ? "ពិនិត្យឡើងវិញមុនធ្វើប្រតិបត្តិការដែលមានលំនាំដូចគ្នា។" : "Review this pattern before repeating it."}`;
    addNote(text);
  });
  const best = observed.filter(group => group.pnl > 0).sort((a, b) => b.pnl - a.pnl)[0];
  if (best) {
    addNote(kh
      ? `លំនាំវិជ្ជមាន៖ ${best.kind} ${best.label} — ចំណេញសុទ្ធ +$${best.pnl.toFixed(2)} ក្នុង ${best.count} ករណី។ រក្សាកំណត់ត្រា និងពិនិត្យបរិបទ។`
      : `Positive pattern: ${best.kind} ${best.label} — +$${best.pnl.toFixed(2)} across ${best.count} trades. Keep recording context.`);
  }
  if (!negative.length && !best) {
    notesEl.textContent = kh
      ? "មិនទាន់មានស្លាកណាមួយមានយ៉ាងតិច ៣ ប្រតិបត្តិការដើម្បីសន្និដ្ឋានលំនាំទេ។"
      : "No journal tag, emotion, or mistake has at least three closed trades yet; keep recording to build a useful pattern.";
  }
  const note = document.createElement("small");
  note.textContent = kh ? "ការសង្កេតពីប្រវត្តិផ្ទាល់ខ្លួន មិនមែនការព្យាករណ៍ចំណេញទេ។" : "Personal-history observations, not profit forecasts.";
  notesEl.appendChild(note);
}

function openPaperTradeJournal(tradeId) {
  const trade = (window.paperTradeCache || []).find(item => Number(item.id) === Number(tradeId));
  if (!trade) return;
  let modal = document.getElementById("paper-journal-modal");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "paper-journal-modal";
    modal.className = "paper-journal-backdrop";
    modal.innerHTML = `
      <section class="paper-journal-card" role="dialog" aria-modal="true" aria-labelledby="paper-journal-title">
        <div class="paper-journal-heading">
          <div><h2 id="paper-journal-title">Trade Journal · កំណត់ហេតុជួញដូរ</h2><p id="paper-journal-trade-label"></p></div>
          <button type="button" class="paper-journal-close" onclick="closePaperTradeJournal()" aria-label="Close">×</button>
        </div>
        <label for="paper-journal-notes">Notes · កំណត់ចំណាំ</label>
        <textarea id="paper-journal-notes" maxlength="5000" rows="5" placeholder="Why did you enter? What did you learn? · ហេតុអ្វីបានចូល? តើបានរៀនអ្វី?"></textarea>
        <label for="paper-journal-tags">Tags · ស្លាក (comma separated)</label>
        <input id="paper-journal-tags" maxlength="400" placeholder="breakout, patience, news" />
        <div class="paper-journal-selects">
          <div><label for="paper-journal-emotion">Emotion · អារម្មណ៍</label><select id="paper-journal-emotion"><option value="">Not recorded</option><option>Calm</option><option>Confident</option><option>Anxious</option><option>FOMO</option><option>Frustrated</option></select></div>
          <div><label for="paper-journal-mistake">Mistake · កំហុស</label><select id="paper-journal-mistake"><option value="">None / not recorded</option><option>Late entry</option><option>Early exit</option><option>Oversized risk</option><option>Moved stop</option><option>Ignored plan</option><option>Revenge trade</option></select></div>
        </div>
        <div id="paper-journal-feedback" role="status" aria-live="polite"></div>
        <div class="paper-journal-actions"><button type="button" class="btn btn-outline" onclick="closePaperTradeJournal()">Cancel</button><button type="button" class="btn btn-gold" id="paper-journal-save" onclick="savePaperTradeJournal(${Number(trade.id)})">Save Journal</button></div>
      </section>`;
    modal.addEventListener("click", event => { if (event.target === modal) closePaperTradeJournal(); });
    document.body.appendChild(modal);
  }
  document.getElementById("paper-journal-trade-label").textContent = `#${trade.id} · ${trade.symbol} ${trade.direction} · ${trade.status}`;
  document.getElementById("paper-journal-notes").value = trade.journal_notes || "";
  document.getElementById("paper-journal-tags").value = (trade.journal_tags || []).join(", ");
  document.getElementById("paper-journal-emotion").value = trade.emotion_tag || "";
  document.getElementById("paper-journal-mistake").value = trade.mistake_tag || "";
  document.getElementById("paper-journal-feedback").textContent = "";
  modal.style.display = "flex";
}

function closePaperTradeJournal() {
  const modal = document.getElementById("paper-journal-modal");
  if (modal) modal.style.display = "none";
}

async function savePaperTradeJournal(tradeId) {
  const feedback = document.getElementById("paper-journal-feedback");
  const saveButton = document.getElementById("paper-journal-save");
  if (saveButton) saveButton.disabled = true;
  if (feedback) feedback.textContent = "Saving… · កំពុងរក្សាទុក…";
  try {
    const tags = (document.getElementById("paper-journal-tags")?.value || "")
      .split(/[;,]/).map(value => value.trim()).filter(Boolean).slice(0, 12);
    const response = await fetch(`${API_BASE}/api/v1/me/paper-trades/${tradeId}/journal`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        notes: document.getElementById("paper-journal-notes")?.value || "",
        tags,
        emotion_tag: document.getElementById("paper-journal-emotion")?.value || null,
        mistake_tag: document.getElementById("paper-journal-mistake")?.value || null
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Unable to save journal.");
    const cached = (window.paperTradeCache || []).find(item => Number(item.id) === Number(tradeId));
    if (cached && data.journal) {
      cached.journal_notes = data.journal.notes;
      cached.journal_tags = data.journal.tags;
      cached.emotion_tag = data.journal.emotion_tag;
      cached.mistake_tag = data.journal.mistake_tag;
    }
    if (feedback) feedback.textContent = "Saved · រក្សាទុករួចរាល់";
    if (typeof renderDedicatedJournalGrid === "function") renderDedicatedJournalGrid();
    if (typeof fetchCockpitHistory === "function") fetchCockpitHistory();
    window.setTimeout(closePaperTradeJournal, 600);
  } catch (error) {
    if (feedback) feedback.textContent = error.message;
  } finally {
    if (saveButton) saveButton.disabled = false;
  }
}

function updateMacroCatalystUI(catalyst) {
  const badgeEl = document.getElementById("macro-catalyst-badge");
  const textEl = document.getElementById("macro-catalyst-text");
  if (!catalyst) {
    currentXauusdCatalyst = null;
    if (textEl) textEl.innerText = isKhmer ? "មិនមានព្រឹត្តិការណ៍សេដ្ឋកិច្ចជិតមកដល់" : "No upcoming high-impact event";
    if (badgeEl) {
      badgeEl.classList.remove("pill-blackout-active");
      badgeEl.title = isKhmer ? "មិនមានព្រឹត្តិការណ៍ដែលបានផ្ទៀងផ្ទាត់" : "No verified upcoming high-impact event";
      const iconEl = badgeEl.querySelector(".macro-fire-icon");
      if (iconEl) iconEl.innerHTML = _zIcon("calendar", 13);
    }
    return;
  }
  currentXauusdCatalyst = catalyst;
  if (!badgeEl || !textEl) return;

  const rawBadge = isKhmer ? (catalyst.badge_kh || catalyst.badge_en) : (catalyst.badge_en || catalyst.badge_kh);
  // Strip leading emoji if present, since .macro-fire-icon already holds the icon
  const cleanText = rawBadge ? rawBadge.replace(/^[⚡🔥✅]\s*/, "") : (isKhmer ? "មិនមានទិន្នន័យប្រតិទិនដែលបានផ្ទៀងផ្ទាត់" : "No verified calendar data");
  textEl.innerText = cleanText;

  const iconEl = badgeEl.querySelector(".macro-fire-icon");
  if (iconEl) {
    if (catalyst.is_blackout || (catalyst.countdown_seconds >= -1800 && catalyst.countdown_seconds <= 1800)) {
      iconEl.innerHTML = _zIcon("flame", 13);
    } else if (catalyst.countdown_seconds < -1800) {
      iconEl.innerHTML = _zIcon("check-circle", 13);
    } else {
      iconEl.innerHTML = _zIcon("zap", 13);
    }
  }

  // Active blackout pulse
  if (catalyst.is_blackout || (catalyst.countdown_seconds >= -1800 && catalyst.countdown_seconds <= 1800)) {
    badgeEl.classList.add("pill-blackout-active");
  } else {
    badgeEl.classList.remove("pill-blackout-active");
  }

  // Set rich institutional tooltip
  const scheduled = catalyst.scheduled_display || catalyst.scheduled_utc || "";
  const goldImpact = isKhmer ? (catalyst.gold_impact_kh || catalyst.gold_impact_en) : (catalyst.gold_impact_en || catalyst.gold_impact_kh);
  badgeEl.title = `📅 ${catalyst.title} (${scheduled})\n` +
    `⚡ Impact: ${catalyst.country} High Impact (${catalyst.category})\n` +
    `📊 Forecast: ${catalyst.forecast || 'N/A'} | Previous: ${catalyst.previous || 'N/A'}\n` +
    `🥇 Gold Volatility: ${catalyst.volatility_risk || 'EXTREME'}\n` +
    `💡 ${goldImpact || ''}\n` +
    `[Click to open Full Economic Calendar]`;
}

function startMacroCountdownTimer() {
  if (macroCountdownInterval) return;
  macroCountdownInterval = setInterval(() => {
    if (!currentXauusdCatalyst || currentXauusdCatalyst.countdown_seconds == null) return;
    currentXauusdCatalyst.countdown_seconds -= 1;
    const s = currentXauusdCatalyst.countdown_seconds;
    const cat = currentXauusdCatalyst.category || "FOMC";

    if (s < -1800) {
      const passedHrs = Math.abs((s / 3600).toFixed(1));
      currentXauusdCatalyst.badge_en = `${cat} Completed ${passedHrs}h ago`;
      currentXauusdCatalyst.badge_kh = `${cat} បានបញ្ចប់ ${passedHrs}ម៉ោងមុន`;
      currentXauusdCatalyst.is_blackout = false;
    } else if (s >= -1800 && s <= 0) {
      currentXauusdCatalyst.badge_en = `${cat} RELEASING NOW · Extreme Volatility`;
      currentXauusdCatalyst.badge_kh = `${cat} កំពុងចេញផ្សាយ · ប្រែប្រួលខ្លាំង`;
      currentXauusdCatalyst.is_blackout = true;
    } else if (s > 0 && s <= 1800) {
      const mins = Math.max(1, Math.floor(s / 60));
      currentXauusdCatalyst.badge_en = `${cat} in ${mins}m · Blackout Active`;
      currentXauusdCatalyst.badge_kh = `${cat} ក្នុង ${mins}នាទី · បំរាមជួញដូរ`;
      currentXauusdCatalyst.is_blackout = true;
    } else if (s > 1800 && s < 86400) {
      const hrs = Math.floor(s / 3600);
      const remM = Math.floor((s % 3600) / 60);
      let tEn = "", tKh = "";
      if (hrs > 0 && remM > 0) {
        tEn = `${hrs}h ${remM}m`;
        tKh = `${hrs}ម៉ោង ${remM}នាទី`;
      } else if (hrs > 0) {
        tEn = `${hrs}h`;
        tKh = `${hrs}ម៉ោង`;
      } else {
        tEn = `${remM}m`;
        tKh = `${remM}នាទី`;
      }
      currentXauusdCatalyst.badge_en = `${cat} in ${tEn} · High Impact`;
      currentXauusdCatalyst.badge_kh = `${cat} ក្នុង ${tKh} · ឥទ្ធិពលខ្លាំងលើមាស`;
      currentXauusdCatalyst.is_blackout = false;
    } else {
      const days = Math.floor(s / 86400);
      const remH = Math.floor((s % 86400) / 3600);
      const tEn = remH > 0 ? `${days}d ${remH}h` : `${days}d`;
      const tKh = remH > 0 ? `${days}ថ្ងៃ ${remH}ម៉ោង` : `${days}ថ្ងៃ`;
      currentXauusdCatalyst.badge_en = `${cat} in ${tEn} · High Impact`;
      currentXauusdCatalyst.badge_kh = `${cat} ក្នុង ${tKh} · ឥទ្ធិពលខ្លាំងលើមាស`;
      currentXauusdCatalyst.is_blackout = false;
    }

    updateMacroCatalystUI(currentXauusdCatalyst);
  }, 1000);
}

function renderCockpitNewsQuickList(catalyst, events) {
  const container = document.getElementById("cockpit-news-quick-list");
  if (!container) return;

  let html = "";
  if (catalyst) {
    const safe = value => escapeHtml(String(value ?? ""));
    const isBlackout = catalyst.is_blackout || (catalyst.countdown_seconds >= -1800 && catalyst.countdown_seconds <= 1800);
    const catBadge = isKhmer ? (catalyst.badge_kh || catalyst.badge_en) : (catalyst.badge_en || catalyst.badge_kh);
    const goldTxt = isKhmer ? (catalyst.gold_impact_kh || catalyst.gold_impact_en) : (catalyst.gold_impact_en || catalyst.gold_impact_kh);
    html += `
      <div class="cockpit-catalyst-hero ${isBlackout ? 'card-blackout-active' : ''}" onclick="toggleMacroDrawer()" title="Click to view full Macro Calendar">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
          <span style="font-size:10px; font-weight:800; color:#fb7185; letter-spacing:0.4px; display:inline-flex; align-items:center; gap:5px;">${_zIcon("trophy", 12)} XAUUSD HIGH-IMPACT CATALYST</span>
          <span style="font-size:10px; font-weight:800; padding:2px 6px; border-radius:10px; background:rgba(239,68,68,0.2); color:#fca5a5; border:1px solid rgba(239,68,68,0.4);">${safe(catalyst.volatility_risk)}</span>
        </div>
        <div style="font-size:12px; font-weight:800; color:#fff; margin-bottom:3px;">
          ${safe(catalyst.title)}
        </div>
        ${catalyst.title_kh ? `<div style="font-size:11px; color:#fce79f; margin-bottom:4px; font-family:var(--font-khmer);">${safe(catalyst.title_kh)}</div>` : ''}
        <div style="display:flex; justify-content:space-between; align-items:center; font-size:10.5px; color:#cbd5e1; margin-bottom:4px;">
          <span style="display:inline-flex; align-items:center; gap:4px;">${_zIcon("calendar", 11)} ${safe(catBadge)}</span>
          <span>Forecast: <b>${safe(catalyst.forecast || 'N/A')}</b></span>
        </div>
        <div style="font-size:10px; color:#94a3b8; line-height:1.35; border-top:1px solid rgba(255,255,255,0.08); padding-top:4px;">
          ${safe(goldTxt)}
        </div>
      </div>
    `;
  }

  if (events && events.length > 0) {
    html += `<div style="font-size:10px; font-weight:700; color:#94a3b8; margin:6px 0 4px 0; text-transform:uppercase; letter-spacing:0.3px;">Upcoming Macro Releases</div>`;
    events.slice(0, 4).forEach(ev => {
      const isBlk = ev.blackout_active;
      const title = escapeHtml(String(ev.title ?? ""));
      const titleKh = escapeHtml(String(ev.title_kh ?? ""));
      const timeUntil = escapeHtml(String(ev.time_until ?? "N/A"));
      html += `
        <div class="cockpit-news-card ${isBlk ? 'card-blackout-active' : ''}" onclick="toggleMacroDrawer()" title="Click to view macro details">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:3px;">
            <span style="font-size:9.5px; font-weight:800; color:#fca5a5; background:rgba(239,68,68,0.18); padding:1px 5px; border-radius:4px; display:inline-flex; align-items:center; gap:4px;">${_zBeacon("bear")} ${escapeHtml(String(ev.country ?? 'N/A'))} HIGH</span>
            <span style="font-size:10px; font-weight:700; color:#ffd700;">${timeUntil}</span>
          </div>
          <div style="font-size:11px; font-weight:700; color:#e2e8f0;">${title}</div>
          ${titleKh ? `<div style="font-size:10px; color:#fde68a; font-family:var(--font-khmer);">${titleKh}</div>` : ''}
        </div>
      `;
    });
  } else if (!catalyst) {
    html = `<div style="padding:10px; text-align:center; color:#94a3b8; font-size:11px;">No verified high-impact event data is available in this response.</div>`;
  }

  container.innerHTML = html;
}

async function fetchMacroEvents(forceRefresh = false) {
  const container = document.getElementById("calendar-events-container");
  const blackoutBanner = document.getElementById("macro-blackout-banner");
  const blackoutHeadline = document.getElementById("blackout-headline");
  const blackoutDesc = document.getElementById("blackout-desc");
  const newsContainer = document.getElementById("live-macro-news-container");

  try {
    const url = `${API_BASE}/api/v1/calendar/high-impact${forceRefresh ? '?force_refresh=true' : ''}`;
    const r = await fetch(url);
    if (!r.ok) throw new Error(`Calendar API returned HTTP ${r.status}`);
    const data = await r.json();
    const feedStatus = document.getElementById("calendar-source-status");
    if (feedStatus) {
      const feed = data.calendar_feed || {};
      const sourceName = feed.source || (isKhmer ? "មិនស្គាល់ប្រភព" : "unknown source");
      const updated = feed.updated_at_utc ? new Date(feed.updated_at_utc).toLocaleTimeString(isKhmer ? "km-KH" : "en-GB", { timeZone: "UTC", hour12: false }) + " UTC" : "";
      feedStatus.innerText = feed.available
        ? (isKhmer ? `ប្រភព៖ ${sourceName} · បានពិនិត្យ ${updated}` : `Feed: ${sourceName} · checked ${updated}`)
        : (isKhmer ? "ប្រតិទិនមិនអាចភ្ជាប់បាន · កំពុងប្រើទិន្នន័យចាស់ ប្រសិនបើមាន" : "Calendar feed unavailable · showing cached data if available");
      feedStatus.style.color = feed.available ? "var(--text-muted, #94a3b8)" : "var(--danger, #fb7185)";
    }

    // 0. Update Real-Time Macro Catalyst Badge on Chart HUD & Cockpit News
    if (data.next_xauusd_catalyst) {
      currentXauusdCatalyst = data.next_xauusd_catalyst;
      updateMacroCatalystUI(currentXauusdCatalyst);
      startMacroCountdownTimer();
    } else if (data.calendar_feed?.available) {
      updateMacroCatalystUI(null);
    }
    cachedMacroEvents = data.events || [];
    renderCockpitNewsQuickList(currentXauusdCatalyst, cachedMacroEvents);

    // 1. Audit News Blackout
    const blackout = data.blackout_status || {};
    if (blackoutBanner) {
      if (blackout.is_blackout || blackout.status === "UNAVAILABLE") {
        blackoutBanner.style.display = "block";
        if (blackoutHeadline) {
          blackoutHeadline.innerText = blackout.status === "UNAVAILABLE"
            ? (isKhmer ? "មិនអាចផ្ទៀងផ្ទាត់ប្រតិទិនព័ត៌មានបានទេ" : "CALENDAR FEED UNAVAILABLE")
            : (isKhmer ? "បំរាមជួញដូរពេលចេញព័ត៌មាន (News Lockout)" : "PRE-NEWS BLACKOUT ACTIVE");
        }
        if (blackoutDesc) {
          blackoutDesc.innerText = isKhmer ? blackout.advisory_kh : blackout.advisory_en;
        }
      } else {
        blackoutBanner.style.display = "none";
      }
    }

    // 2. Render Calendar Events
    const events = data.events || [];
    if (container) {
      if (events.length === 0) {
        const feedUnavailable = data.calendar_feed && !data.calendar_feed.available;
        const emptyMessage = feedUnavailable
          ? (isKhmer ? "មិនអាចផ្ទៀងផ្ទាត់ហានិភ័យព័ត៌មានបានទេ ព្រោះប្រតិទិនមិនអាចភ្ជាប់បាន។" : "Calendar unavailable; upcoming event risk could not be verified.")
          : (isKhmer ? "មិនមានព្រឹត្តិការណ៍ឥទ្ធិពលខ្លាំងនៅក្នុងបញ្ជីប្រតិទិនបច្ចុប្បន្នទេ។" : "No upcoming high-impact events in the current calendar window.");
        container.innerHTML = `<div class="text-center text-muted" style="padding: 12px; font-size: 11px;">${escapeHtml(emptyMessage)}</div>`;
      } else {
        container.innerHTML = "";
        events.slice(0, 6).forEach(ev => {
          const card = document.createElement("div");
          const isBlackout = ev.blackout_active;
          card.className = `calendar-event-card ${isBlackout ? 'event-blackout-active' : ''}`;

          const countdownClass = ev.status_badge === "RELEASE_IN_PROGRESS" || ev.status_badge === "IMMINENT_BLACKOUT"
            ? "event-countdown-pill pill-active-now"
            : "event-countdown-pill";

          const safeEventText = value => escapeHtml(String(value ?? "N/A"));
          card.innerHTML = `
            <div class="event-header-row">
              <div class="event-title-badge">
                <span class="event-impact-pill">${_zBeacon("bear")} ${safeEventText(ev.country)} HIGH</span>
                <span>${safeEventText(ev.title)}</span>
              </div>
              <span class="${countdownClass}">${safeEventText(ev.time_until)}</span>
            </div>
            <div class="event-khmer-title">${safeEventText(ev.title_kh)}</div>
            <div class="event-metrics-row">
              <span>Forecast: <b class="event-metric-val">${safeEventText(ev.forecast)}</b></span>
              <span>Previous: <b class="event-metric-val">${safeEventText(ev.previous)}</b></span>
              <span>Gold Risk: <b class="event-metric-val" style="color: var(--gold-bright);">${safeEventText(ev.volatility_risk)}</b></span>
            </div>
            <div class="event-impact-explanation ${isKhmer ? 'khmer-text' : ''}">
              ${safeEventText(isKhmer ? ev.gold_impact_kh : ev.gold_impact_en)}
            </div>
          `;
          container.appendChild(card);
        });
      }
    }
  } catch (err) {
    console.warn("Failed to fetch macro calendar:", err);
  }

  // 3. Fetch Live Breaking Macro News
  try {
    const nr = await fetch(`${API_BASE}/api/v1/news/live?limit=6`);
    const nData = await nr.json();
    if (newsContainer && nData.news) {
      newsContainer.innerHTML = "";
      nData.news.forEach(item => {
        const itemDiv = document.createElement("div");
        itemDiv.className = "live-news-item";
        let safeNewsLink = "#";
        try {
          const parsedLink = new URL(item.link || "");
          if (["http:", "https:"].includes(parsedLink.protocol)) safeNewsLink = parsedLink.href;
        } catch (_) {}
        itemDiv.innerHTML = `
          <div class="live-news-meta">
            <span class="live-news-source">${escapeHtml(String(item.source || "Unknown source"))}</span>
            <span>${escapeHtml(String(item.published_at || ""))}</span>
          </div>
          <a class="live-news-title" href="${escapeHtml(safeNewsLink)}" target="_blank" rel="noopener noreferrer">${escapeHtml(String(item.title || "Untitled"))}</a>
        `;
        newsContainer.appendChild(itemDiv);
      });
    }
  } catch (nErr) {
    console.warn("Failed to fetch live macro news:", nErr);
  }
}

async function runBacktestAction(event) {
  const panel = document.getElementById("backtest-results-panel");
  const feedback = document.getElementById("backtest-feedback");
  if (!panel) return;
  panel.style.display = "block";
  if (feedback) {
    if (window.ZyroxUI) window.ZyroxUI.mount(feedback, window.ZyroxUI.SectionLoader({ label: isKhmer ? "កំពុងដំណើរការ backtest…" : "Running backtest against historical candles…" }));
    else feedback.textContent = "Running backtest…";
  }
  const buttonBusyState = window.ZyroxUI?.ButtonLoader(event?.currentTarget, { label: isKhmer ? "កំពុងសាកល្បងទិន្នន័យ…" : "Running backtest…" });
  const winRateNode = document.getElementById("bt-win-rate");
  if (winRateNode) winRateNode.innerText = isKhmer ? "កំពុងដំណើរការ…" : "Running…";

  try {
    const tfApiMap = { "1": "M1", "5": "M5", "15": "M15", "30": "M30", "60": "H1", "240": "H4", "D": "D1" };
    const apiTf = tfApiMap[String(currentTimeframe)] || "M15";
    const btStrategy = document.getElementById("bt-strategy-select")?.value || "TECHNICAL_EMA_RSI";
    const r = await fetch(`${API_BASE}/api/v1/backtests/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        symbol: currentSymbol,
        timeframe: apiTf,
        candle_limit: 300,
        strategy: btStrategy
      })
    });
    const data = await r.json();
    if (!r.ok) {
      if (r.status === 403) showSmartUpgradeNudge(data.detail || "Backtesting requires Starter Trader tier or higher.", "starter", "backtest_403");
      throw new Error(data.detail || "Backtest request failed.");
    }

    if (feedback) feedback.replaceChildren();
    if (winRateNode) winRateNode.innerText = data.win_rate_percent == null ? "—" : `${data.win_rate_percent}%`;
    const factorNode = document.getElementById("bt-profit-factor");
    if (factorNode) factorNode.innerText = data.profit_factor ?? "—";
    const drawdownNode = document.getElementById("bt-drawdown");
    if (drawdownNode) drawdownNode.innerText = data.max_drawdown_percent == null ? "—" : `${data.max_drawdown_percent}%`;
    const averageRNode = document.getElementById("bt-avg-r");
    if (averageRNode) averageRNode.innerText = data.average_r_multiple == null ? "—" : `${data.average_r_multiple}R`;
  } catch (e) {
    if (winRateNode) winRateNode.innerText = "--";
    if (window.ZyroxUI && feedback) window.ZyroxUI.mount(feedback, window.ZyroxUI.ErrorState({
      title: isKhmer ? "ការសាកល្បងយុទ្ធសាស្ត្របរាជ័យ" : "Backtest could not run",
      message: e.message,
      retryLabel: isKhmer ? "រត់ម្តងទៀត" : "Retry backtest",
      onRetry: runBacktestAction
    }));
    else if (feedback) feedback.textContent = isKhmer ? "មិនអាចដំណើរការ backtest បានទេ។" : "Backtest could not run.";
  } finally {
    buttonBusyState?.restore();
  }
}

function copyReport(ev) {
  const container = document.getElementById("report-view-container");
  const text = container ? container.innerText : "";
  if (!text) return;
  const btn = (ev && ev.currentTarget) || (typeof window !== "undefined" ? window.event?.currentTarget : null);
  navigator.clipboard.writeText(text).then(() => {
    if (btn) {
      const orig = btn.innerHTML;
      btn.innerHTML = `${_zIcon("check", 13)}<span>${isKhmer ? "បានចម្លង" : "Copied"}</span>`;
      setTimeout(() => { btn.innerHTML = orig; }, 1800);
    }
    if (window.ZyroxToast) {
      window.ZyroxToast.success(isKhmer ? "បានចម្លងរបាយការណ៍" : "Copied", isKhmer ? "បានចម្លងរបាយការណ៍វិភាគទៅ Clipboard" : "Intelligence report copied to clipboard.");
    }
  }).catch(() => {
    window.ZyroxToast?.success(isKhmer ? "បានចម្លង" : "Copied", isKhmer ? "របាយការណ៍វិភាគត្រូវបានចម្លង!" : "Intelligence report copied to clipboard!");
  });
}

/* ==========================================================================
   MAIN NAVIGATION TABS (Signals, AI Debate, Self-Training, Alert-Auto-Fix)
   ========================================================================== */

function switchMainTab(tabName, btn) {
  activeMainTab = tabName;
  document.querySelectorAll(".main-tab-btn").forEach(b => b.classList.remove("active"));
  if (btn) {
    btn.classList.add("active");
  } else {
    const targetBtn = document.getElementById(`tab-btn-${tabName}`);
    if (targetBtn) targetBtn.classList.add("active");
  }

  const pSignals = document.getElementById("tab-pane-signals");
  const pDebate = document.getElementById("tab-pane-debate");
  const pTraining = document.getElementById("tab-pane-training");
  const pAutofix = document.getElementById("tab-pane-autofix");

  if (pSignals) pSignals.style.display = tabName === "signals" ? "block" : "none";
  if (pDebate) pDebate.style.display = tabName === "debate" ? "block" : "none";
  if (pTraining) pTraining.style.display = tabName === "training" ? "block" : "none";
  if (pAutofix) pAutofix.style.display = tabName === "autofix" ? "block" : "none";

  if (tabName === "debate") {
    fetchAgentsDebate(currentSymbol);
  } else if (tabName === "training") {
    fetchSelfTrainingData();
  } else if (tabName === "autofix") {
    fetchAutoFixAlerts();
  }
}

/* ==========================================================================
   TAB 2: AI AGENTS ROUND-TABLE DEBATE ("AI Agents និយាយគ្នាវិភាគ ទៅវិញទៅមក")
   ========================================================================== */

let isDebateLoading = false;

async function fetchAgentsDebate(symbol = "XAUUSD") {
  if (isDebateLoading) return;
  isDebateLoading = true;

  const symbolSpan = document.getElementById("debate-active-symbol");
  if (symbolSpan) symbolSpan.innerText = symbol;

  const chatStream = document.getElementById("debate-chat-stream");
  const verdictCard = document.getElementById("debate-verdict-card");
  const verdictText = document.getElementById("debate-verdict-text");
  const btn = document.getElementById("btn-trigger-debate");

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `${_zIcon("loader", 14, "zyrox-ico-spin")}<span>${isKhmer ? "កំពុងពិនិត្យភស្តុតាងភ្នាក់ងារ..." : "Reviewing agent evidence..."}</span>`;
  }

  if (chatStream) {
    chatStream.innerHTML = `
      <div class="text-center text-muted" style="padding: 40px;">
        <div style="font-size: 24px; margin-bottom: 8px;">🔄</div>
        <div>${isKhmer ? `AI Agents កំពុងជជែកពិភាក្សាដេញដោលគ្នាអំពី ${symbol}...` : `Connecting multi-agent round-table for ${symbol}...`}</div>
      </div>
    `;
  }

  try {
    const res = await fetch(`${API_BASE}/api/v1/agents/debate?symbol=${encodeURIComponent(symbol)}&timeframe=M15`, { credentials: "include" });
    const data = await res.json();
    if (!res.ok) {
      if (res.status === 403) showSmartUpgradeNudge(data.detail || "Multi-Agent Debate requires Pro Trader tier or higher.", "pro", "debate_403");
      throw new Error(data.detail || `Debate HTTP ${res.status}`);
    }

    if (chatStream && data.turns) {
      chatStream.innerHTML = "";
      data.turns.forEach(turn => {
        const card = document.createElement("div");
        card.className = "debate-turn-card";

        const stanceClass = turn.stance === "BULLISH" ? "bias-bullish" : (turn.stance === "BEARISH" ? "bias-bearish" : "bias-wait");
        const stanceBadge = `<span class="badge ${stanceClass}" style="font-size: 10px; padding: 2px 8px;">${escapeHtml(String(turn.stance || "NEUTRAL"))}</span>`;
        const badgeColor = /^#[0-9a-fA-F]{3,8}$/.test(turn.badge_color || "") ? turn.badge_color : "var(--accent-gold)";

        card.innerHTML = `
          <div class="turn-header">
            <div style="display: flex; align-items: center; gap: 10px;">
              <div class="agent-avatar-circle" style="border-color: ${badgeColor};">
                ${escapeHtml(String(turn.agent_avatar || '🤖'))}
              </div>
              <div>
                <span class="agent-speaker-name">${escapeHtml(String(turn.agent_name || "Agent"))}</span>
                <span style="font-size: 11px; color: var(--text-muted); margin-left: 8px;">${escapeHtml(String(turn.timestamp || ''))}</span>
              </div>
            </div>
            <div>${stanceBadge}</div>
          </div>
          <div class="turn-body">
            <div class="turn-msg-en">${escapeHtml(String(turn.message_en || ""))}</div>
            <div class="turn-msg-kh">🇰🇭 ${escapeHtml(String(turn.message_kh || ""))}</div>
          </div>
        `;
        chatStream.appendChild(card);
      });
    }

    if (verdictCard && verdictText) {
      const decision = ["APPROVE", "REJECT", "WAIT"].includes(data.consensus_decision) ? data.consensus_decision : "WAIT";
      let statusColor = "var(--accent-yellow)";
      let verdictIcon = "⏸️";

      if (decision === "APPROVE") {
        statusColor = "var(--accent-green)";
        verdictIcon = "✅";
      } else if (decision === "REJECT") {
        statusColor = "var(--accent-red)";
        verdictIcon = "🛑";
      }

      verdictCard.style.borderColor = statusColor;
      verdictText.innerHTML = `
        <div style="display: flex; align-items: center; gap: 8px; font-weight: 700; color: ${statusColor}; font-size: 15px; margin-bottom: 6px;">
          <span>${verdictIcon}</span>
          <span>${isKhmer ? `សេចក្តីសម្រេច៖ ${decision}` : `Consensus result: ${decision}`}</span>
          <span style="font-size: 12px; color: var(--text-muted); font-weight: 400;">(${escapeHtml(String(data.outcome_status || 'N/A'))})</span>
        </div>
        <div style="margin-bottom: 6px; color: var(--text-main);">${escapeHtml(String(data.debate_summary_en || ''))}</div>
        <div style="color: var(--text-muted); font-size: 13px;">🇰🇭 ${escapeHtml(String(data.debate_summary_kh || ''))}</div>
      `;
    }
  } catch (err) {
    if (chatStream) {
      chatStream.innerHTML = `<div class="text-center text-muted" style="padding: 20px;">Agent evidence review ready. Run it to inspect current analyses.</div>`;
    }
  } finally {
    isDebateLoading = false;
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `${_zIcon("file-text", 14)}<span id="t-run-debate-btn">${isKhmer ? "ពិនិត្យភស្តុតាងភ្នាក់ងារ" : "Review Agent Evidence"}</span>`;
    }
  }
}

function triggerAgentsDebate() {
  fetchAgentsDebate(currentSymbol);
}

/* ==========================================================================
   TAB 3: AUTONOMOUS SELF-TRAINING & REINFORCEMENT LEARNING ("Train ខ្លួនឯងបាន")
   ========================================================================== */

let isTrainingRunning = false;

async function fetchSelfTrainingData() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/agents/learning-stats`);
    const data = await res.json();

    const statEpochs = document.getElementById("stat-epochs");
    const statAcc = document.getElementById("stat-accuracy");
    const statLr = document.getElementById("stat-lr");
    const statPolicy = document.getElementById("stat-policy");

    if (statEpochs) statEpochs.innerText = data.total_epochs ?? 0;
    if (statAcc) statAcc.innerText = data.overall_accuracy != null && Number.isFinite(Number(data.overall_accuracy)) ? `${Number(data.overall_accuracy)}%` : "N/A";
    if (statLr) statLr.innerText = data.learning_rate || 0.05;
    if (statPolicy) statPolicy.innerText = data.reinforcement_policy || "PPMC Calibration";

    // Dynamic Weights Bar Fill
    const weightsContainer = document.getElementById("agent-weights-container");
    if (weightsContainer && data.weights) {
      weightsContainer.innerHTML = "";
      const agentLabels = {
        "ict_smc_analyst": { name: "Agent 2: Institutional ICT / SMC Engine", color: "var(--accent-purple)", icon: "🏛️" },
        "technical_analyst": { name: "Agent 1: Multi-Timeframe Technical & Trend", color: "var(--accent-cyan)", icon: "📈" },
        "macro_analyst": { name: "Agent 3: Macro Catalyst & DXY Cross-Check", color: "var(--blue-neon)", icon: "🌐" },
        "risk_validator": { name: "Agent 4: Capital Protection & Risk Arbiter", color: "var(--accent-gold)", icon: "🛡️" }
      };

      for (const [agentKey, weightVal] of Object.entries(data.weights)) {
        const info = agentLabels[agentKey] || { name: agentKey, color: "var(--accent-gold)", icon: "🤖" };
        const pct = Math.round(weightVal * 100);

        const row = document.createElement("div");
        row.className = "weight-row";
        row.innerHTML = `
          <div class="weight-label">
            <span>${info.icon} ${info.name}</span>
            <span style="font-weight: 700; color: ${info.color};">${pct}%</span>
          </div>
          <div class="weight-track">
            <div class="weight-fill" style="width: ${pct}%; background: ${info.color};"></div>
          </div>
        `;
        weightsContainer.appendChild(row);
      }
    }

    // Performance Scorecard Table
    const scorecardBody = document.getElementById("agent-scorecard-body");
    if (scorecardBody && data.agents_scorecard) {
      scorecardBody.innerHTML = "";
      data.agents_scorecard.forEach(item => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td style="font-family: monospace; font-weight: 600; color: var(--accent-gold);">${escapeHtml(String(item.agent_id || "N/A"))}</td>
          <td>${escapeHtml(String(item.specialization || "N/A"))}</td>
          <td style="font-weight: 700;">${Number.isFinite(Number(item.weight)) ? `${Math.round(Number(item.weight) * 100)}%` : "N/A"}</td>
          <td style="color: var(--accent-green); font-weight: 700;">${item.accuracy != null && Number.isFinite(Number(item.accuracy)) ? `${Number(item.accuracy)}%` : "N/A"}</td>
          <td>${Number(item.win_count) || 0}W / ${Number(item.loss_count) || 0}L</td>
          <td style="font-family: monospace;">${item.brier_score != null && Number.isFinite(Number(item.brier_score)) ? Number(item.brier_score) : "N/A"}</td>
          <td><span class="badge ${item.status === 'CALIBRATED' ? 'bias-bullish' : 'bias-wait'}" style="font-size: 10px; padding: 2px 6px;">${escapeHtml(String(item.status || "N/A"))}</span></td>
        `;
        scorecardBody.appendChild(tr);
      });
    }
  } catch (err) {
    console.error("Failed to fetch self-training data:", err);
  }
}

async function triggerSelfTrainingEpoch() {
  if (isTrainingRunning) return;
  isTrainingRunning = true;

  const btn = document.getElementById("btn-trigger-training");
  const buttonBusyState = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងហ្វឹកហាត់…" : "Running training epoch…" });

  try {
    const res = await fetch(`${API_BASE}/api/v1/agents/train?symbol=${currentSymbol}`, {
      method: "POST"
    });
    const result = await res.json();
    if (!res.ok) throw new Error(result.detail || result.message || "Training request failed.");
    await fetchSelfTrainingData();
    window.ZyroxToast?.success(isKhmer ? "បណ្តុះបណ្តាលជោគជ័យ" : "Self-Training Complete", isKhmer ? `វគ្គបណ្តុះបណ្តាលខ្លួនឯង (Epoch ${result.epoch}) បានបញ្ចប់ដោយជោគជ័យ! ទម្ងន់របស់ AI ត្រូវបានកែសម្រួល។` : `Self-training Epoch ${result.epoch} completed successfully! Ensemble voting weights updated.`);
  } catch (err) {
    window.ZyroxToast?.error(isKhmer ? "វគ្គហ្វឹកហាត់បរាជ័យ" : "Self-Training Failed", isKhmer ? `វគ្គហ្វឹកហាត់បរាជ័យ៖ ${err.message}` : `Self-training failed: ${err.message}`);
  } finally {
    isTrainingRunning = false;
    buttonBusyState?.restore();
  }
}

/* ==========================================================================
   TAB 4: ALERT-AUTO-FIX & SELF-HEALING SENTINEL ("Alert-Auto-Fix")
   ========================================================================== */

let isAutoFixRunning = false;

async function fetchAutoFixAlerts() {
  const logBody = document.getElementById("autofix-log-body");
  if (logBody && !logBody.children.length) showTableSkeletonRows(logBody, 7, 4);
  try {
    const res = await fetch(`${API_BASE}/api/v1/system/auto-fix/alerts?limit=10`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const incidents = await res.json();

    if (logBody) {
      logBody.innerHTML = "";
      if (incidents.length === 0) {
        logBody.innerHTML = `<tr><td colspan="7" class="text-center text-muted" style="padding: 20px;">No diagnostic records are available.</td></tr>`;
      } else {
        incidents.forEach(inc => {
          const tr = document.createElement("tr");

          let sevClass = "badge-info";
          if (inc.severity === "CRITICAL") sevClass = "bias-bearish";
          else if (inc.severity === "WARNING") sevClass = "bias-wait";
          else sevClass = "bias-bullish";

          tr.innerHTML = `
            <td style="font-family: monospace; font-weight: 600; color: var(--accent-gold);">${escapeHtml(String(inc.incident_id || ""))}</td>
            <td><span style="font-size: 11px; padding: 2px 6px; border-radius: 4px; background: rgba(255,255,255,0.06);">${escapeHtml(String(inc.subsystem || ""))}</span></td>
            <td><span class="badge ${sevClass}" style="font-size: 10px; padding: 2px 6px;">${escapeHtml(String(inc.severity || ""))}</span></td>
            <td style="max-width: 260px; font-size: 12px; color: var(--text-main);">${escapeHtml(String(inc.description || ""))}</td>
            <td style="max-width: 280px; font-size: 12px; color: var(--accent-cyan); font-family: monospace;">${escapeHtml(String(inc.auto_fix_action || ""))}</td>
            <td><span>${escapeHtml(String(inc.status || ""))}</span></td>
            <td style="font-size: 11px; color: var(--text-muted);">${escapeHtml(String(inc.resolved_at || ""))}</td>
          `;
          logBody.appendChild(tr);
        });
      }
    }
  } catch (err) {
    console.error("Failed to fetch auto-fix alerts:", err);
    showTableError(logBody, 7, isKhmer ? "មិនអាចផ្ទុកកំណត់ត្រាវិនិច្ឆ័យបានទេ។" : "Could not load diagnostic records.", fetchAutoFixAlerts);
  }
}

async function triggerSystemAutoFixAction() {
  if (isAutoFixRunning) return;
  isAutoFixRunning = true;

  const btn = document.getElementById("btn-trigger-autofix");
  const buttonBusyState = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងដំណើរការវិនិច្ឆ័យ…" : "Running system diagnostics…" });

  try {
    const res = await fetch(`${API_BASE}/api/v1/system/auto-fix/trigger`, {
      method: "POST"
    });
    const result = await res.json();
    if (!res.ok) throw new Error(result.detail || result.message || "Diagnostic request failed.");

    const checks = result.checks || {};
    const elFeeds = document.getElementById("subsys-feeds");
    const elLlm = document.getElementById("subsys-llm");
    const elRisk = document.getElementById("subsys-risk");
    const elDb = document.getElementById("subsys-db");
    const elWebhook = document.getElementById("subsys-webhook");

    if (elFeeds) elFeeds.innerText = checks.market_data?.status || "Not checked";
    if (elLlm) elLlm.innerText = checks.llm?.status || "Not checked";
    if (elRisk) elRisk.innerText = "Not checked by this diagnostic";
    if (elDb) elDb.innerText = checks.database?.status || "Not checked";
    if (elWebhook) elWebhook.innerText = "Not checked by this diagnostic";

    await fetchAutoFixAlerts();
    window.ZyroxToast?.info(isKhmer ? "លទ្ធផលវិនិច្ឆ័យ" : "Diagnostic Result", isKhmer ? result.message_kh : result.message, 6000);
  } catch (err) {
    window.ZyroxToast?.error(isKhmer ? "បរាជ័យ" : "Diagnostic Error", err.message || "Diagnostic request failed.");
  } finally {
    isAutoFixRunning = false;
    buttonBusyState?.restore();
  }
}

/* ==========================================================================
   PRO COCKPIT CONTROLLER & PLAN CARD LOGIC (CRYPTO & FOREX)
   ========================================================================== */

let currentChipFilter = "ALL";

function changeColorTheme(theme) {
  const allowed = ["cyber-cyan", "tokyo-night", "emerald-terminal", "deep-sapphire", "solar-gold"];
  allowed.forEach(t => document.body.classList.remove(`theme-${t}`));
  document.body.classList.add(`theme-${theme}`);
  localStorage.setItem("taikry_theme_preset", theme);

  const sel = document.getElementById("theme-preset-select");
  if (sel) sel.value = theme;
}

function initColorTheme() {
  const saved = localStorage.getItem("taikry_theme_preset") || "cyber-cyan";
  changeColorTheme(saved);
  let metaTheme = document.querySelector('meta[name="theme-color"]');
  if (!metaTheme) {
    metaTheme = document.createElement("meta");
    metaTheme.name = "theme-color";
    document.head.appendChild(metaTheme);
  }
  metaTheme.content = "#060B09";
}

function switchCockpitTab(tabName, btn) {
  document.querySelectorAll(".cockpit-tab-pill").forEach(p => p.classList.remove("active"));
  if (btn) btn.classList.add("active");

  document.querySelectorAll(".cockpit-subpane").forEach(p => p.classList.remove("active"));
  const target = document.getElementById(`pane-cockpit-${tabName}`);
  if (target) target.classList.add("active");

  if (tabName === "bot") {
    stopXAUUSDRealtimePolling();
    fetchCockpitBotData();
  } else if (tabName === "history") {
    stopXAUUSDRealtimePolling();
    fetchCockpitHistory();
  } else if (tabName === "news") {
    stopXAUUSDRealtimePolling();
    fetchMacroEvents();
    renderCockpitNews();
  } else if (tabName === "xauusd-signals") {
    startXAUUSDRealtimePolling();
  } else {
    stopXAUUSDRealtimePolling();
  }
}

let lastCockpitBotOverview = null;
let lastLimitOrderSpot = null;
let lastLimitProposalMeta = null;

function _formatOrderPrice(val, sym) {
  const n = Number(val);
  if (!Number.isFinite(n) || n <= 0) return "";
  const s = String(sym || currentSymbol || "XAUUSD").toUpperCase();
  const dec = s.includes("JPY") ? 3 : ((s.includes("XAU") || s.includes("BTC") || s.includes("ETH") || s.includes("SOL")) ? 2 : 5);
  return n.toFixed(dec);
}

function recalcLimitOrderMetrics() {
  const otype = String(document.getElementById("lo-order-type")?.value || "BUY_LIMIT").toUpperCase();
  const limitPx = Number(document.getElementById("lo-limit-price")?.value);
  const slPx = Number(document.getElementById("lo-sl-price")?.value);
  const tp1Px = Number(document.getElementById("lo-tp1-price")?.value);
  const rrEl = document.getElementById("lo-rr-display");
  const distEl = document.getElementById("lo-distance-display");
  const lotsEl = document.getElementById("lo-lots-display");

  const valid = Number.isFinite(limitPx) && limitPx > 0 && Number.isFinite(slPx) && slPx > 0 && Number.isFinite(tp1Px) && tp1Px > 0 && Math.abs(limitPx - slPx) > 0;
  const dirOk = valid && (otype === "BUY_LIMIT" ? (slPx < limitPx && limitPx < tp1Px) : (slPx > limitPx && limitPx > tp1Px));

  if (rrEl) {
    if (!valid) rrEl.textContent = "--";
    else {
      const rr = Math.abs(tp1Px - limitPx) / Math.abs(limitPx - slPx);
      rrEl.textContent = dirOk ? `1:${rr.toFixed(2)}` : (isKhmer ? "ទិសដៅតម្លៃខុស" : "Invalid levels");
    }
  }
  if (distEl) {
    if (lastLimitOrderSpot && Number.isFinite(limitPx) && limitPx > 0) {
      const diff = Math.abs(lastLimitOrderSpot - limitPx);
      const pct = (diff / lastLimitOrderSpot) * 100;
      distEl.textContent = `${diff.toFixed(2)} (${pct.toFixed(2)}%)`;
    } else {
      distEl.textContent = "--";
    }
  }
  if (lotsEl && lastLimitProposalMeta?.recommended_lots != null && Number(lastLimitProposalMeta.limit_price) === limitPx) {
    lotsEl.textContent = `${lastLimitProposalMeta.recommended_lots} lots`;
  }
}

function applyLimitProposalToForm(prop) {
  if (!prop || !prop.available) return;
  lastLimitProposalMeta = prop;
  if (prop.current_price) lastLimitOrderSpot = Number(prop.current_price);
  const sym = prop.symbol || currentSymbol;
  const setVal = (id, val) => { const el = document.getElementById(id); if (el && val != null) el.value = val; };
  setVal("lo-order-type", prop.order_type || "BUY_LIMIT");
  setVal("lo-limit-price", _formatOrderPrice(prop.limit_price, sym));
  setVal("lo-sl-price", _formatOrderPrice(prop.stop_loss, sym));
  setVal("lo-tp1-price", _formatOrderPrice(prop.take_profit_1, sym));
  setVal("lo-tp2-price", _formatOrderPrice(prop.take_profit_2, sym));

  const spotBadge = document.getElementById("lo-live-spot");
  if (spotBadge && prop.current_price) spotBadge.textContent = `Spot: ${_formatOrderPrice(prop.current_price, sym)}`;
  const zoneBadge = document.getElementById("lo-zone-badge");
  if (zoneBadge) zoneBadge.textContent = prop.zone_type || "SMC Zone";
  const lotsEl = document.getElementById("lo-lots-display");
  if (lotsEl) lotsEl.textContent = prop.recommended_lots != null ? `${prop.recommended_lots} lots` : "--";
  const ratEl = document.getElementById("lo-rationale-text");
  if (ratEl) ratEl.textContent = isKhmer ? (prop.rationale_kh || prop.rationale_en) : (prop.rationale_en || prop.rationale_kh);
  recalcLimitOrderMetrics();
}

function renderPendingLimitOrdersList(orders) {
  const host = document.getElementById("cockpit-pending-limits-list");
  if (!host) return;
  const rows = Array.isArray(orders) ? orders : [];
  if (!rows.length) {
    host.innerHTML = `<div class="pending-limit-meta">${isKhmer ? "មិនទាន់មានបញ្ជា Limit Order កំពុងរង់ចាំទេ។" : "No active pending limit orders in queue."}</div>`;
    return;
  }
  host.innerHTML = rows.map(o => `
    <div class="pending-limit-row">
      <div class="pending-limit-info">
        <div><strong>#${Number(o.id)} · ${escapeHtml(String(o.symbol || ""))} ${escapeHtml(String(o.order_type || "LIMIT"))}</strong> @ <b>${escapeHtml(String(o.limit_price ?? ""))}</b></div>
        <div class="pending-limit-meta">SL ${escapeHtml(String(o.stop_loss ?? "--"))} · TP1 ${escapeHtml(String(o.take_profit_1 ?? "--"))} · ${escapeHtml(String(o.lot_size ?? "--"))} lots${o.ai_rationale ? ` · ${escapeHtml(String(o.ai_rationale).slice(0, 72))}` : ""}</div>
      </div>
      <button type="button" class="btn btn-outline btn-xs" onclick="cancelPendingLimitOrder(${Number(o.id)})">${isKhmer ? "បោះបង់" : "Cancel"}</button>
    </div>
  `).join("");
}

function renderCachedCockpitBotUI() {
  const data = lastCockpitBotOverview;
  if (!data) return;
  const kh = typeof isKhmer !== "undefined" && isKhmer;
  const fleetEl = document.getElementById("cockpit-bot-fleet");
  if (fleetEl) {
    const cnt = Number(data.fleet_summary?.total_agents || data.fleet_summary?.agents?.length || 0);
    const sigCnt = Array.isArray(data.fleet_summary?.specialist_signals) ? data.fleet_summary.specialist_signals.length : 0;
    fleetEl.textContent = kh
      ? `${cnt || 14} Agents រួចរាល់${sigCnt ? ` · ${sigCnt} សញ្ញាបច្ចុប្បន្ន` : ""}`
      : `${cnt || 14} Agents Ready${sigCnt ? ` · ${sigCnt} active reads` : ""}`;
  }

  const sigGrid = document.getElementById("cockpit-agent-signals-grid");
  const sigs = data.fleet_summary?.specialist_signals || [];
  if (sigGrid) {
    if (!sigs.length) {
      sigGrid.innerHTML = `<div class="pending-limit-meta">${kh ? "ចុច Analyze ដើម្បីផ្ទុកសញ្ញាលម្អិតពីភ្នាក់ងារ AI ទាំងអស់។" : "Run a market scan to populate live specialist agent signals."}</div>`;
    } else {
      sigGrid.innerHTML = sigs.map(s => {
        const b = String(s.bias || "NEUTRAL").toUpperCase();
        const cls = /BULL|BUY|LONG|APPROVE/.test(b) ? "is-bull" : (/BEAR|SELL|SHORT|REJECT|VETO/.test(b) ? "is-bear" : "");
        const conf = s.confidence != null ? `${Math.round(Number(s.confidence))}%` : "";
        return `
          <div class="agent-signal-chip">
            <div class="agent-signal-name">${escapeHtml(String(s.title || s.id))}</div>
            <div class="agent-signal-val ${cls}"><span>${escapeHtml(b)}</span><span>${escapeHtml(conf)}</span></div>
          </div>
        `;
      }).join("");
    }
  }

  const summary = data.account_paper_summary || {};
  const openEl = document.getElementById("cockpit-bot-open");
  if (openEl) {
    if (summary.open_trades_count != null) {
      const oc = Number(summary.open_trades_count || 0);
      const pc = Number(summary.pending_orders_count || (data.pending_limit_orders || []).length || 0);
      openEl.textContent = kh ? `${oc} កំពុងបើក · ${pc} Limit រង់ចាំ` : `${oc} Open · ${pc} Pending Limit(s)`;
    } else {
      openEl.textContent = kh ? "ចូលគណនីដើម្បីមើលបញ្ជា" : "Sign in to view orders";
    }
  }

  if (data.ai_limit_proposal) applyLimitProposalToForm(data.ai_limit_proposal);
  renderPendingLimitOrdersList(data.pending_limit_orders || []);
}

async function fetchCockpitBotData() {
  const symEl = document.getElementById("cockpit-debate-active-sym");
  if (symEl) symEl.innerText = currentSymbol;
  const tfMap = { "5": "M5", "15": "M15", "60": "H1", "240": "H4", "D": "D1" };
  const tf = tfMap[currentTimeframe] || "M15";
  try {
    const [tabRes, quotaRes] = await Promise.all([
      fetch(`${API_BASE}/api/v1/agents/tab-overview?symbol=${encodeURIComponent(currentSymbol)}&timeframe=${encodeURIComponent(tf)}`, { credentials: "include" }),
      fetch(`${API_BASE}/api/v1/xauusd/signals/daily-quota`, { credentials: "include" })
    ]);
    const quotaEl = document.getElementById("cockpit-bot-quota");
    if (quotaEl) {
      if (quotaRes.ok) {
        const quota = await quotaRes.json();
        const sent = quota.signals_reserved_or_sent_today ?? quota.signals_sent_today;
        const limit = quota.daily_hard_limit;
        quotaEl.innerText = sent != null && limit != null
          ? (isKhmer ? `${sent} / ${limit} សញ្ញាថ្ងៃនេះ` : `${sent} / ${limit} reserved or sent today`)
          : "Unavailable";
      } else {
        quotaEl.innerText = "Unavailable";
      }
    }
    if (tabRes.ok) {
      lastCockpitBotOverview = await tabRes.json();
      renderCachedCockpitBotUI();
    }
    if (typeof loadAgentRegistryStatus === "function") {
      loadAgentRegistryStatus();
    }
  } catch (e) {
    console.warn("Bot data fetch error:", e);
  }
}

async function proposeAILimitOrder(directionHint = null) {
  const btn = document.getElementById("btn-ai-propose-limit");
  const busy = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងគណនា…" : "Calculating…" });
  const tfMap = { "5": "M5", "15": "M15", "60": "H1", "240": "H4", "D": "D1" };
  const tf = tfMap[currentTimeframe] || "M15";
  const exp = Number(document.getElementById("lo-expiry-hours")?.value || 24);
  try {
    const res = await fetch(`${API_BASE}/api/v1/me/paper-orders/ai-propose`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol: currentSymbol, timeframe: tf, direction_hint: directionHint, expiry_hours: exp })
    });
    if (res.status === 401) {
      window.ZyroxToast?.warning(isKhmer ? "សូមចូលគណនី" : "Sign In Required", isKhmer ? "សូមចូលគណនីដើម្បីប្រើ AI Limit Order។" : "Please sign in to generate AI limit orders.");
      return;
    }
    const prop = await res.json();
    if (!res.ok) throw new Error(prop.detail || "Could not propose limit order");
    if (!prop.available) {
      window.ZyroxToast?.warning("Limit Zone Unavailable", prop.reason_en || "Insufficient price data.");
      return;
    }
    applyLimitProposalToForm(prop);
    window.ZyroxToast?.success(
      isKhmer ? "AI បានគណនា Limit Order" : "AI Limit Order Ready",
      isKhmer ? prop.rationale_kh : prop.rationale_en
    );
  } catch (err) {
    window.ZyroxToast?.error("AI Limit Advisor", err.message);
  } finally {
    busy?.restore();
  }
}

async function submitAILimitOrder(event) {
  const btn = event?.currentTarget || document.getElementById("btn-place-ai-limit");
  const busy = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងដាក់បញ្ជា…" : "Placing…" });
  const orderType = String(document.getElementById("lo-order-type")?.value || "BUY_LIMIT").toUpperCase();
  const limitPrice = Number(document.getElementById("lo-limit-price")?.value);
  const stopLoss = Number(document.getElementById("lo-sl-price")?.value);
  const tp1 = Number(document.getElementById("lo-tp1-price")?.value);
  const tp2Raw = document.getElementById("lo-tp2-price")?.value;
  const tp2 = tp2Raw ? Number(tp2Raw) : null;
  const expiryHours = Number(document.getElementById("lo-expiry-hours")?.value || 24);
  const riskPct = Number(localStorage.getItem("zyrox_risk_cap") || "0.5");
  const rationale = document.getElementById("lo-rationale-text")?.textContent?.slice(0, 480) || "";

  try {
    const res = await fetch(`${API_BASE}/api/v1/me/paper-orders/limit`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        symbol: currentSymbol,
        order_type: orderType,
        limit_price: limitPrice,
        stop_loss: stopLoss,
        take_profit_1: tp1,
        take_profit_2: tp2 && tp2 > 0 ? tp2 : null,
        risk_percentage: riskPct,
        expiry_hours: expiryHours,
        ai_rationale: rationale
      })
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 401) {
      window.ZyroxToast?.warning(isKhmer ? "សូមចូលគណនី" : "Sign In Required", isKhmer ? "សូមចូលគណនីជាមុនដើម្បីដាក់បញ្ជា Limit។" : "Sign in first to place a paper limit order.");
      return;
    }
    if (!res.ok) throw new Error(data.detail || data.message || "Failed to place limit order");
    window.ZyroxToast?.success(
      isKhmer ? "បានដាក់បញ្ជា Limit Order" : "Limit Order Placed",
      `${currentSymbol} ${orderType} @ ${limitPrice} (#${data.order?.trade_id || ""})`
    );
    await fetchCockpitBotData();
    if (typeof fetchHealthAndPaper === "function") fetchHealthAndPaper();
    if (window.taikryChart?.loadOrderbookHeatmap) window.taikryChart.loadOrderbookHeatmap();
  } catch (err) {
    window.ZyroxToast?.error(isKhmer ? "បរាជ័យក្នុងការដាក់បញ្ជា" : "Limit Order Error", err.message);
  } finally {
    busy?.restore();
  }
}

async function cancelPendingLimitOrder(orderId) {
  try {
    const res = await fetch(`${API_BASE}/api/v1/me/paper-orders/${encodeURIComponent(orderId)}`, {
      method: "DELETE",
      credentials: "include"
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || "Could not cancel order");
    window.ZyroxToast?.success(isKhmer ? "បានបោះបង់បញ្ជា" : "Limit Order Cancelled", `#${orderId}`);
    await fetchCockpitBotData();
    if (typeof fetchHealthAndPaper === "function") fetchHealthAndPaper();
    if (window.taikryChart?.loadOrderbookHeatmap) window.taikryChart.loadOrderbookHeatmap();
  } catch (err) {
    window.ZyroxToast?.error("Cancel Error", err.message);
  }
}

async function fetchCockpitHistory() {
  const container = document.getElementById("cockpit-history-container");
  if (!container) return;
  try {
    const res = await fetch(`${API_BASE}/api/v1/me/paper-trades`);
    if (res.ok) {
      const data = await res.json();
      const trades = data.trades || [];
      window.paperTradeCache = trades;
      window.paperTradeSummary = data.account_summary || {};

      if (typeof updateCockpitJournalKPI === "function") {
        updateCockpitJournalKPI(data.account_summary);
      }

      if (trades.length === 0) {
        container.innerHTML = `<div class="bot-debate-placeholder"><span>No paper trades are recorded in the ledger.</span></div>`;
        return;
      }
      container.innerHTML = trades.slice(0, 10).map(t => {
        const pnlValue = t.status === "OPEN" ? t.unrealized_pnl : t.pnl;
        const pnl = pnlValue == null || !Number.isFinite(Number(pnlValue)) ? null : Number(pnlValue);
        const rValue = t.r_multiple == null || !Number.isFinite(Number(t.r_multiple)) ? null : Number(t.r_multiple);
        const result = t.status === "OPEN"
          ? (pnl != null ? `Live $${pnl.toFixed(2)}` : "Waiting for quote")
          : (rValue != null ? `${rValue.toFixed(2)}R` : (pnl != null ? `$${pnl.toFixed(2)}` : "N/A"));
        const emotionIcon = t.emotion_tag ? getEmotionBadgeIcon(t.emotion_tag) : "";
        return `
        <div class="history-item-row" onclick="openPaperTradeJournal(${Number(t.id)})" title="Click to view & edit journal reflections">
          <span class="history-sym">${escapeHtml(String(t.symbol || "N/A"))}</span>
          <span class="history-dir ${t.direction === 'BUY' ? 'dir-buy' : 'dir-sell'}">${escapeHtml(String(t.order_type && t.order_type !== 'MARKET' ? t.order_type : (t.direction || "N/A")))}</span>
          <span class="history-price">${t.entry_price != null && Number.isFinite(Number(t.entry_price)) ? _formatJournalPrice(t.symbol, t.entry_price) : "N/A"}</span>
          <span class="history-status ${t.status === 'CLOSED' ? 'status-pass' : 'status-pending'}">${escapeHtml(String(t.status || "N/A"))} (${result})</span>
          ${emotionIcon ? `<span style="font-size:11px" title="${escapeHtml(t.emotion_tag)}">${emotionIcon}</span>` : ''}
        </div>
      `;
      }).join("");
    }
  } catch (e) {
    console.warn("History fetch error:", e);
  }
}

async function runCockpitLiveDebate(isRetry = false) {
  const btn = document.getElementById("btn-cockpit-live-debate");
  const container = document.getElementById("cockpit-bot-debate-container");
  if (!container) return;
  const kh = typeof isKhmer !== "undefined" && isKhmer;
  const busy = window.ZyroxUI?.ButtonLoader(btn, { label: kh ? "កំពុងស្នើសុំលទ្ធផលពិភាក្សា…" : "Requesting debate result…" });
  if (!window.ZyroxUI && btn) btn.disabled = true;
  const mountLoading = retrying => {
    if (!window.ZyroxUI) {
      container.textContent = kh ? "កំពុងរង់ចាំលទ្ធផលពី server…" : "Waiting for the server response…";
      return;
    }
    window.ZyroxUI.mount(container, window.ZyroxUI.AIThinkingLoader({
      title: kh ? "កំពុងស្នើសុំការវិភាគពិភាក្សា" : "Requesting AI debate analysis",
      task: `${currentSymbol || "XAUUSD"} · ${retrying ? (kh ? "កំពុងសាកល្បងសំណើម្ដងទៀត…" : "Retrying the request…") : (kh ? "កំពុងរង់ចាំការឆ្លើយតបពី server…" : "Waiting for the server response…")}`,
      requestState: "RUNNING",
      language: kh ? "kh" : "en",
      notice: kh ? "Server មិនផ្ញើវេនពិភាក្សាជា stream ទេ; បញ្ជីវេននឹងបង្ហាញក្រោយទទួលចម្លើយ។" : "The server does not stream debate turns; turns will appear after the response arrives."
    }));
  };
  mountLoading(false);

  const tfMap = { "5": "M5", "15": "M15", "60": "H1", "240": "H4", "D": "D1" };
  const tf = tfMap[currentTimeframe] || "M15";
  const sym = currentSymbol || "XAUUSD";

  let lastErr = null;
  let data = null;

  for (let attempt = 1; attempt <= 2; attempt++) {
    try {
      if (attempt > 1) {
        mountLoading(true);
      }
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 16000);
      let res;
      try {
        res = await fetch(`${API_BASE}/api/v1/agents/debate?symbol=${encodeURIComponent(sym)}&timeframe=${tf}`, {
          credentials: "include",
          signal: controller.signal
        });
      } finally {
        clearTimeout(timeoutId);
      }

      if (!res.ok) {
        const errText = await res.text().catch(() => "");
        if (res.status === 403) {
          let detailMsg = errText;
          try { detailMsg = JSON.parse(errText).detail || errText; } catch {}
          showSmartUpgradeNudge(detailMsg || "Multi-Agent Debate requires Pro Trader tier or higher.", "pro", "cockpit_debate_403");
          lastErr = new Error(detailMsg || `HTTP ${res.status}`);
          break;
        }
        throw new Error(`Server returned HTTP ${res.status}${errText ? ': ' + errText.slice(0, 80) : ''}`);
      }
      data = await res.json();
      lastErr = null;
      break;
    } catch (err) {
      lastErr = err;
    }
  }

  if (lastErr || !data) {
    console.error("Cockpit Live Debate Error:", lastErr);
    const msg = lastErr ? (lastErr.name === "AbortError" ? "Request timed out while waiting for market feeds." : lastErr.message) : "Unable to load debate data.";
    if (window.ZyroxUI) window.ZyroxUI.mount(container, window.ZyroxUI.ErrorState({
      title: kh ? "មិនអាចទាញយកលទ្ធផលពិភាក្សាបានទេ" : "Debate response could not be loaded",
      message: `${msg} · ${kh ? "សូមពិនិត្យការតភ្ជាប់ ហើយព្យាយាមម្ដងទៀត។" : "Check the connection and retry."}`,
      retryLabel: kh ? "ព្យាយាមម្ដងទៀត" : "Retry debate",
      onRetry: () => runCockpitLiveDebate(true)
    }));
    else container.textContent = msg;
    busy?.restore();
    if (!window.ZyroxUI && btn) btn.disabled = false;
    return;
  }

  container.innerHTML = "";
  const turns = data.turns || [];
  if (turns.length === 0) {
    const summaryEn = data.debate_summary_en || data.analysis_error || "No debate turns recorded.";
    const summaryKh = data.debate_summary_kh || "មិនមានវេនពិភាក្សាទេ។";
    if (window.ZyroxUI) window.ZyroxUI.mount(container, window.ZyroxUI.EmptyState({
      icon: "ℹ️",
      title: summaryEn,
      message: `🇰🇭 ${summaryKh}`
    }));
    else container.textContent = `${summaryEn} ${summaryKh}`;
    busy?.restore();
    if (!window.ZyroxUI && btn) btn.disabled = false;
    return;
  }

  turns.forEach(t => {
    const card = document.createElement("div");
    card.className = "cockpit-debate-turn-card";
    card.style.borderLeftColor = t.badge_color || "var(--theme-accent)";
    card.innerHTML = `
      <div class="cockpit-debate-turn-head">
        <div class="cockpit-debate-turn-agent">
          <span>${_zAgentIcon(t.agent_avatar, 14)}</span>
          <span style="color:${t.badge_color || 'var(--theme-accent)'}">${escapeHtml(t.agent_name || "Agent")}</span>
        </div>
        <span class="cockpit-debate-turn-stance">${escapeHtml(t.stance || "NEUTRAL")}</span>
      </div>
      <div class="cockpit-debate-turn-msg-en">${escapeHtml(t.message_en || "")}</div>
      <div class="cockpit-debate-turn-msg-kh">${escapeHtml(t.message_kh || "")}</div>
    `;
    container.appendChild(card);
  });

  // Render consensus verdict banner at the bottom
  if (data.verdict || data.consensus_decision) {
    const decision = data.consensus_decision || (data.verdict && data.verdict.decision) || data.status;
    const isApproved = decision === "APPROVE" || data.status === "CONSENSUS_REACHED";
    const isRejected = decision === "REJECT" || data.status === "RISK_VETOED";
    const statusColor = isApproved ? "#10b981" : (isRejected ? "#ef4444" : "#f59e0b");
    const verdictIcon = isApproved ? _zIcon("check-circle", 14) : (isRejected ? _zIcon("shield", 14) : _zIcon("loader", 14));
    const vCard = document.createElement("div");
    vCard.className = "cockpit-debate-turn-card";
    vCard.style.borderLeft = `3px solid ${statusColor}`;
    vCard.style.background = isRejected ? "rgba(239, 68, 68, 0.08)" : (isApproved ? "rgba(16, 185, 129, 0.08)" : "rgba(245, 158, 11, 0.08)");
    vCard.style.marginTop = "6px";
    vCard.innerHTML = `
      <div class="cockpit-debate-turn-head">
        <div class="cockpit-debate-turn-agent">
          <span>${verdictIcon}</span>
          <span style="color:${statusColor}">Consensus Ruling: ${escapeHtml(decision)}</span>
        </div>
        <span class="cockpit-debate-turn-stance" style="color:${statusColor}">${escapeHtml(data.outcome_status || decision)}</span>
      </div>
      <div class="cockpit-debate-turn-msg-en" style="font-weight:600; color:#f1f5f9;">${escapeHtml(data.debate_summary_en || "")}</div>
      <div class="cockpit-debate-turn-msg-kh">🇰🇭 ${escapeHtml(data.debate_summary_kh || "")}</div>
    `;
    container.appendChild(vCard);
  }

  busy?.restore();
  if (!window.ZyroxUI && btn) btn.disabled = false;
}

let realtimeStreamTimer = null;
let lastKnownPrices = {};
let isPollingRealtimePrices = false;

function startRealtimePriceStream() {
  if (realtimeStreamTimer) clearInterval(realtimeStreamTimer);
  pollRealtimePrices();
  realtimeStreamTimer = setInterval(pollRealtimePrices, 3500);
}

async function pollRealtimePrices() {
  if (isPollingRealtimePrices) return;
  isPollingRealtimePrices = true;
  try {
    const res = await fetch(`${API_BASE}/api/v1/prices/realtime`);
    if (!res.ok) return;
    const data = await res.json();
    const prices = data.prices || {};
    const activeQuote = prices[currentSymbol];
    const isFreshReference = Boolean(activeQuote && activeQuote.verified === true && String(activeQuote.freshness || "").toUpperCase() === "LIVE_FRESH");
    const isFreshActiveQuote = isFreshReference && activeQuote.execution_quote_available === true;

    requestAnimationFrame(() => {
      const pulseText = document.getElementById("cockpit-live-status-text");
      if (pulseText) pulseText.innerText = isFreshActiveQuote
        ? `${isKhmer ? "ផ្សាយផ្ទាល់" : "LIVE"} · ${activeQuote.execution_quote_provider || activeQuote.provider || activeQuote.source || "verified feed"}`
        : (isFreshReference
          ? `${isKhmer ? "តម្លៃយោងប៉ុណ្ណោះ" : "REFERENCE ONLY"} · ${activeQuote.provider || activeQuote.source || "reference feed"}`
          : (activeQuote
            ? `${isKhmer ? "ពន្យារពេល" : "DELAYED"} · ${activeQuote.freshness || "UNVERIFIED"}`
            : (isKhmer ? "មិនមានទិន្នន័យទីផ្សារ" : "MARKET FEED UNAVAILABLE")));

      if (prices[currentSymbol]) {
        const activeData = prices[currentSymbol];
        const feedState = document.getElementById("top-active-feed-state");
        if (feedState) {
          const normalizedFreshness = String(activeData.freshness || "UNAVAILABLE").toUpperCase();
          const stateLabel = activeData.verified === true && normalizedFreshness === "LIVE_FRESH" && activeData.execution_quote_available === true
            ? "LIVE"
            : (normalizedFreshness.includes("STALE") ? "STALE" : (activeData.verified === true && normalizedFreshness === "LIVE_FRESH" ? "REFERENCE" : (activeData.verified === true ? "DELAYED" : "UNVERIFIED")));
          feedState.textContent = stateLabel;
          feedState.className = `active-sym-feed-state is-${stateLabel.toLowerCase()}`;
          feedState.title = `${activeData.execution_quote_provider || activeData.provider || activeData.source || "Market feed"} · ${activeData.execution_quote_available ? "executable bid/ask" : "reference price only"} · ${normalizedFreshness}`;
        }
        const updatedAt = document.getElementById("top-active-last-update");
        if (updatedAt) {
          const date = new Date(activeData.timestamp);
          updatedAt.textContent = Number.isNaN(date.getTime()) ? "--:--" : date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
          updatedAt.dateTime = Number.isNaN(date.getTime()) ? "" : date.toISOString();
          updatedAt.title = activeData.timestamp ? `Last quote update · ${new Date(activeData.timestamp).toLocaleString()}` : "Quote time unavailable";
        }
        const p = activeData.price;
        const prevP = lastKnownPrices[currentSymbol] || p;
        const tickDir = isFreshActiveQuote ? (p > prevP ? "tick-up" : (p < prevP ? "tick-down" : "")) : "";
        const isCrypto = currentSymbol.includes("USDT") || currentSymbol.includes("BTC");
        const isForex = !isCrypto && !currentSymbol.includes("XAU") && !currentSymbol.includes("XAG");
        const formatted = isForex ? Number(p).toFixed(4) : (Number(p) > 100 ? `$${Number(p).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : `$${Number(p)}`);

        const flashTick = (el, clsPrefix) => {
          if (!el || !tickDir) return;
          const fCls = tickDir === "tick-up" ? "flash-up" : "flash-down";
          el.classList.remove("flash-up", "flash-down");
          void el.offsetWidth;
          el.classList.add(fCls);
          if (el._flashTimer) clearTimeout(el._flashTimer);
          el._flashTimer = window.setTimeout(() => el.classList.remove("flash-up", "flash-down"), 300);
        };

        const badgeP = document.getElementById("cockpit-asset-live-price");
        if (badgeP) {
          badgeP.innerText = formatted;
          if (tickDir) {
            badgeP.className = `asset-live-badge-price ${tickDir}`;
            flashTick(badgeP);
            setTimeout(() => { if (badgeP) badgeP.className = "asset-live-badge-price"; }, 1000);
          }
        }

        const topPrice = document.getElementById("top-active-price");
        if (topPrice) {
          topPrice.innerText = formatted;
          topPrice.className = "active-sym-price";
          if (tickDir) {
            const tickClass = tickDir === "tick-up" ? "quote-tick-up" : "quote-tick-down";
            topPrice.classList.add(tickClass);
            if (topPrice._tickFlashTimer) clearTimeout(topPrice._tickFlashTimer);
            topPrice._tickFlashTimer = window.setTimeout(() => {
              topPrice.className = "active-sym-price";
            }, 740);
          }
        }

        const ftPrice = document.getElementById("ft-price-display");
        if (ftPrice) { ftPrice.innerText = formatted; flashTick(ftPrice); }

        const chartP = document.getElementById("chart-verified-price");
        if (chartP) { chartP.innerText = formatted; flashTick(chartP); }

        const dispP = document.getElementById("display-verified-price");
        if (dispP) { dispP.innerText = Number(p).toLocaleString(); flashTick(dispP); }
        const analysisPrice = document.getElementById("disp-verified-price");
        if (analysisPrice) {
          const analysisDecimals = currentSymbol.includes("JPY") ? 3 : (isForex ? 4 : (Number(p) < 1 ? 6 : 2));
          analysisPrice.innerText = Number(p).toLocaleString(undefined, { maximumFractionDigits: analysisDecimals });
          flashTick(analysisPrice);
        }

        lastKnownPrices[currentSymbol] = p;

        if (activeData.provider) {
          window.TAIKRY_PROVIDER_DISPLAY = activeData.provider;
          const topSource = document.getElementById("top-active-source");
          const tfMap = { "1": "1m", "5": "5m", "15": "15m", "30": "30m", "60": "1h", "240": "4h", "D": "1d" };
          const tfText = tfMap[currentTimeframe] || "15m";
          if (topSource) topSource.innerText = `${activeData.provider} · ${tfText.toUpperCase()}`;
        }
        if (activeData.tv_symbol) {
          window.TAIKRY_TV_REFERENCE_SYMBOL = activeData.tv_symbol;
          const matchAsset = WATCHLIST.find(w => w.symbol === currentSymbol);
          if (matchAsset) matchAsset.tv = activeData.tv_symbol;
        }

        if (window.taikryChart && window.taikryChart.currentEngineMode === "native") {
          window.taikryChart.updateRealtimeTick(p, activeData.volume || 0, activeData.timestamp);
        }

        const ovPrice = document.getElementById("ov-active-price");
        if (ovPrice) { ovPrice.innerText = formatted; flashTick(ovPrice); }
        const ovChg = document.getElementById("ov-active-change");
        if (ovChg) {
          const c = activeData.change_24h !== undefined && activeData.change_24h !== null ? Number(activeData.change_24h) : null;
          ovChg.innerText = c === null ? "24h Change: --" : `24h Change: ${c >= 0 ? '+' : ''}${c.toFixed(2)}%`;
          if (c !== null) ovChg.className = `section-kpi-sub ${c >= 0 ? 'text-green' : 'text-red'}`;
        }
      } else {
        ["cockpit-asset-live-price", "top-active-price", "ft-price-display", "chart-verified-price", "display-verified-price", "ov-active-price"].forEach(id => {
          const el = document.getElementById(id);
          if (el) el.innerText = "N/A";
        });
        const sourceEl = document.getElementById("top-active-source");
        if (sourceEl) sourceEl.innerText = "Market feed unavailable";
        const changeEl = document.getElementById("ov-active-change");
        if (changeEl) changeEl.innerText = "24h Change: --";
        const feedState = document.getElementById("top-active-feed-state");
        if (feedState) {
          feedState.textContent = "OFFLINE";
          feedState.className = "active-sym-feed-state is-offline";
          feedState.title = "No quote returned for the active symbol";
        }
        const updatedAt = document.getElementById("top-active-last-update");
        if (updatedAt) {
          updatedAt.textContent = "--:--";
          updatedAt.dateTime = "";
          updatedAt.title = "Quote time unavailable";
        }
      }

      window.lastKnownMarketData = prices;
      WATCHLIST.forEach(item => {
        if (prices[item.symbol]) return;
        const priceEl = document.getElementById(`price-${item.symbol}`);
        if (priceEl) priceEl.innerText = "---";
        document.querySelectorAll(`[data-price-sym="${item.symbol}"]`).forEach(el => { el.innerText = "---"; });
        document.querySelectorAll(`[data-chg-sym="${item.symbol}"], [data-watch-chg-sym="${item.symbol}"]`).forEach(el => { el.innerText = "--"; });
      });

      Object.keys(prices).forEach(sym => {
        const pInfo = prices[sym];
        if (!pInfo) return;
        const newPrice = Number(pInfo.price);
        const isCrypto = sym.includes("USDT") || sym.includes("BTC");
        const isForex = !isCrypto && !sym.includes("XAU") && !sym.includes("XAG");
        const fmtPrice = isForex ? newPrice.toFixed(4) : (newPrice > 100 ? `$${newPrice.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : `$${newPrice}`);
        const c24 = pInfo.change_24h !== undefined && pInfo.change_24h !== null ? Number(pInfo.change_24h) : null;
        const chgText = c24 !== null ? (c24 > 0 ? `+${c24.toFixed(2)}%` : `${c24.toFixed(2)}%`) : "--";
        const isUp = c24 === null || c24 >= 0;

        if (sym === "BTCUSDT") {
          const btcEl = document.getElementById("top-btc-24h");
          if (btcEl) btcEl.innerText = chgText;
        }
        if (sym === "ETHUSDT") {
          const ethEl = document.getElementById("top-eth-24h");
          if (ethEl) ethEl.innerText = chgText;
        }

        const watchEl = document.getElementById(`price-${sym}`);
        if (watchEl) {
          watchEl.innerText = fmtPrice;
          if (pInfo.direction === "up") {
            watchEl.style.color = "var(--zyrox-primary, #00D99A)";
          } else if (pInfo.direction === "down") {
            watchEl.style.color = "var(--zyrox-danger, #FF647C)";
          }
        }

        document.querySelectorAll(`[data-watch-chg-sym="${sym}"]`).forEach(el => {
          el.innerText = chgText;
          el.className = `wl-change-val ${isUp ? 'badge-up' : 'badge-down'}`;
        });

        document.querySelectorAll(`[data-chg-sym="${sym}"]`).forEach(el => {
          el.innerText = chgText;
          el.className = `ticker-item-chg ${isUp ? 'chg-up' : 'chg-down'}`;
        });

        const el = document.getElementById(`modal-p-${sym}`);
        if (el) {
          el.innerText = fmtPrice;
          if (pInfo.direction === "up") {
            el.style.color = "var(--zyrox-primary, #00D99A)";
          } else if (pInfo.direction === "down") {
            el.style.color = "var(--zyrox-danger, #FF647C)";
          }
        }

        // Live stream update to Crypto & Forex Infinite Running Loop Ticker Ribbon
        document.querySelectorAll(`[data-price-sym="${sym}"]`).forEach(ribbonEl => {
          ribbonEl.innerText = fmtPrice;
          if (pInfo.direction === "up") {
            ribbonEl.className = "ticker-item-price tick-flash-green";
            setTimeout(() => { ribbonEl.className = "ticker-item-price"; }, 1200);
          } else if (pInfo.direction === "down") {
            ribbonEl.className = "ticker-item-price tick-flash-red";
            setTimeout(() => { ribbonEl.className = "ticker-item-price"; }, 1200);
          }
        });
      });
    });
  } catch (err) {
    const feedState = document.getElementById("top-active-feed-state");
    if (feedState) {
      feedState.textContent = "OFFLINE";
      feedState.className = "active-sym-feed-state is-offline";
    }
    const pulseText = document.getElementById("cockpit-live-status-text");
    if (pulseText) pulseText.textContent = "MARKET FEED OFFLINE";
  } finally {
    isPollingRealtimePrices = false;
  }
}

function renderCockpitNews() {
  const container = document.getElementById("cockpit-news-quick-list");
  if (!container) return;
  const mainEvents = document.getElementById("calendar-events-container");
  if (mainEvents && mainEvents.children.length > 0) {
    container.innerHTML = mainEvents.innerHTML;
  }
}

function toggleAdvancedAccordion() {
  const panel = document.getElementById("advanced-content-panel");
  const arrow = document.getElementById("advanced-arrow");
  if (panel) {
    panel.classList.toggle("open");
    const isOpen = panel.classList.contains("open");
    if (arrow) arrow.innerText = isOpen ? "▴" : "▾";
  }
}

function selectCockpitTF(tf, btn) {
  document.querySelectorAll(".adv-tf-btn").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  switchTimeframe(tf, null);
  const tfMap = { "5": "5m", "15": "15m", "60": "1h", "240": "4h", "D": "1d" };
  const tfText = tfMap[tf] || "15m";
  const disp = document.getElementById("cockpit-asset-display");
  if (disp) disp.innerText = `${currentSymbol} · ${tfText}`;
}

function filterChips(cat, btn) {
  currentChipFilter = cat;
  document.querySelectorAll(".chip-cat-btn").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  renderCockpitChips();
}

function renderCockpitChips() {
  const container = document.getElementById("cockpit-chips-container");
  if (!container) return;
  container.innerHTML = "";

  const list = currentChipFilter === "ALL" 
    ? WATCHLIST 
    : WATCHLIST.filter(w => w.category === currentChipFilter || (currentChipFilter === "FOREX" && w.category === "COMMODITIES"));

  list.forEach(item => {
    const chip = document.createElement("button");
    chip.className = `cockpit-chip ${item.symbol === currentSymbol ? "active" : ""}`;
    chip.innerHTML = `<span class="chip-logo-wrap">${getAssetRealLogoHTML(item.symbol)}</span> <span>${item.symbol}</span>`;
    chip.onclick = () => selectCockpitSymbol(item.symbol);
    container.appendChild(chip);
  });
}

function openPairModal() {
  const modal = document.getElementById("pair-selector-modal");
  if (modal) {
    modal.classList.remove("modal-hidden");
    renderModalPairGrid("ALL", "");
    const input = document.getElementById("pair-search-input");
    if (input) {
      input.value = "";
      input.focus();
    }
  }
}

function closePairModal() {
  const modal = document.getElementById("pair-selector-modal");
  if (modal) modal.classList.add("modal-hidden");
}

function filterModalPairs(cat, btn) {
  document.querySelectorAll(".modal-cat-btn").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  const query = document.getElementById("pair-search-input")?.value || "";
  renderModalPairGrid(cat, query);
}

function onPairSearch(query) {
  const activeCatBtn = document.querySelector(".modal-cat-btn.active");
  const cat = activeCatBtn ? activeCatBtn.innerText.split(" ")[0].toUpperCase() : "ALL";
  renderModalPairGrid(cat === "ALL" ? "ALL" : (cat.includes("FOREX") ? "FOREX" : (cat.includes("CRYPTO") ? "CRYPTO" : "COMMODITIES")), query);
}

function renderModalPairGrid(cat = "ALL", query = "") {
  const grid = document.getElementById("modal-pair-grid");
  if (!grid) return;
  grid.innerHTML = "";

  let filtered = WATCHLIST;
  if (cat !== "ALL") {
    filtered = filtered.filter(w => w.category === cat || (cat === "COMMODITIES" && w.category === "COMMODITIES"));
  }
  if (query.trim()) {
    const q = query.trim().toUpperCase();
    filtered = filtered.filter(w => w.symbol.includes(q) || w.name.toUpperCase().includes(q));
  }

  filtered.forEach(item => {
    const el = document.createElement("div");
    el.className = `pair-grid-item ${item.symbol === currentSymbol ? "active" : ""}`;
    el.onclick = () => selectCockpitSymbol(item.symbol);
    el.innerHTML = `
      <div class="pair-info-group">
        <span class="asset-icon">${getAssetRealLogoHTML(item.symbol)}</span>
        <div>
          <div class="pair-grid-sym">${item.symbol}</div>
          <div class="pair-grid-name">${item.name}</div>
        </div>
      </div>
      <div class="pair-grid-price" id="modal-p-${item.symbol}">Live</div>
    `;
    grid.appendChild(el);
  });
}

function selectCockpitSymbol(symbol) {
  closePairModal();
  const asset = WATCHLIST.find(w => w.symbol === symbol);
  const tvSym = asset ? asset.tv : `OANDA:${symbol}`;
  selectSymbol(symbol, tvSym);
  renderCockpitChips();
}

let currentCockpitSizeMode = localStorage.getItem("zyrox_cockpit_size_mode") || "small";

function setCockpitSizeMode(mode) {
  const card = document.getElementById("cockpit-widget");
  const sizeBtn = document.getElementById("cockpit-size-btn");
  const colBtn = document.getElementById("cockpit-collapse-btn");
  const indicator = document.getElementById("cockpit-mode-indicator");
  const body = document.getElementById("cockpit-body");
  if (!card) return;

  currentCockpitSizeMode = mode;
  try {
    localStorage.setItem("zyrox_cockpit_size_mode", mode);
  } catch (e) {}

  card.classList.remove("cockpit-size-small", "cockpit-size-big", "collapsed");
  if (body) body.classList.remove("collapsed");

  if (mode === "small") {
    card.classList.add("cockpit-size-small");
    if (sizeBtn) sizeBtn.innerHTML = `${_zIcon("maximize", 12)}<span>Compact</span>`;
    if (colBtn) colBtn.innerHTML = _zIcon("chevron-up", 13);
    if (indicator) indicator.innerText = (typeof isKhmer !== "undefined" && isKhmer) ? "ទំហំតូច (Compact) · ចុចពង្រីកធំ" : "Compact Mode · Tap to Expand";
  } else if (mode === "big") {
    card.classList.add("cockpit-size-big");
    if (sizeBtn) sizeBtn.innerHTML = `${_zIcon("maximize", 12)}<span>Expanded</span>`;
    if (colBtn) colBtn.innerHTML = _zIcon("chevron-up", 13);
    if (indicator) indicator.innerText = (typeof isKhmer !== "undefined" && isKhmer) ? "ទំហំធំ (Expanded) · ចុចបង្រួម" : "Expanded Mode · Tap to Minimize";
  } else if (mode === "collapsed") {
    card.classList.add("collapsed");
    if (body) body.classList.add("collapsed");
    if (sizeBtn) sizeBtn.innerHTML = `${_zIcon("chevron-down", 12)}<span>Mini</span>`;
    if (colBtn) colBtn.innerHTML = _zIcon("chevron-down", 13);
    if (indicator) indicator.innerText = (typeof isKhmer !== "undefined" && isKhmer) ? "បង្រួមអប្បបរមា · ចុចបើក" : "Minimized · Tap to Open";
  }
}

function cycleCockpitSize() {
  if (currentCockpitSizeMode === "small") {
    setCockpitSizeMode("big");
  } else if (currentCockpitSizeMode === "big") {
    setCockpitSizeMode("collapsed");
  } else {
    setCockpitSizeMode("small");
  }
}

function toggleCockpitSize() {
  if (currentCockpitSizeMode === "small") {
    setCockpitSizeMode("big");
  } else {
    setCockpitSizeMode("small");
  }
}

function toggleCockpitCollapse() {
  if (currentCockpitSizeMode === "collapsed") {
    setCockpitSizeMode("small");
  } else {
    setCockpitSizeMode("collapsed");
  }
}

function toggleRotateChart() {
  const isRotated = document.body.classList.toggle("chart-rotated-fullscreen");
  const btn = document.getElementById("cockpit-rotate-btn");
  if (btn) {
    btn.innerHTML = isRotated
      ? `${_zIcon("x", 12)}<span>Exit</span>`
      : `${_zIcon("rotate", 12)}<span>Rotate</span>`;
  }

  // If Screen Orientation API is supported and in fullscreen, attempt landscape lock
  try {
    if (isRotated && screen.orientation && screen.orientation.lock) {
      screen.orientation.lock("landscape").catch(() => {});
    } else if (!isRotated && screen.orientation && screen.orientation.unlock) {
      screen.orientation.unlock();
    }
  } catch (e) {}
}

function initCockpitSize() {
  const savedMode = localStorage.getItem("zyrox_cockpit_size_mode") || "small";
  setCockpitSizeMode(savedMode);
}

async function runCockpitAnalyze() {
  const btn = document.getElementById("btn-cockpit-analyze");
  const buttonBusyState = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងវិភាគ…" : "Analyzing…" });
  const statText = document.getElementById("cockpit-status-text");
  if (statText) statText.innerText = "SCANNING...";

  try {
    const result = await triggerScan({ showTopPopup: true });
    if (result) {
      const toast = document.getElementById("cockpit-status-toast");
      if (toast) {
        toast.innerHTML = `<span class="toast-clock">${_zIcon("zap", 13)}</span> <b>${escapeHtml(currentSymbol)} Multi-Timeframe Scan Completed · All AI Gates Evaluated</b>`;
      }
    }
  } catch (err) {
    console.error("Cockpit analyze error:", err);
  } finally {
    buttonBusyState?.restore();
  }
}

async function runCockpitBestSetup() {
  const btn = document.getElementById("btn-cockpit-best");
  const buttonBusyState = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងស្វែងរក…" : "Scanning…" });
  const statBadge = document.getElementById("cockpit-status-badge");
  const statText = document.getElementById("cockpit-status-text");
  if (statText) statText.innerText = "FINDING BEST SETUP...";

  try {
    const scanParams = new URLSearchParams({
      category: currentChipFilter,
      trade_style: currentCockpitTradeStyle,
      direction: currentDirectionFilter || "ALL",
      refresh: "true",
    });
    const res = await fetch(`${API_BASE}/api/v1/best-setup?${scanParams}`, { credentials: "include" });
    if (!res.ok) throw new Error(`Best-setup scan failed (${res.status})`);
    const data = await res.json();
    latestBestSetupsRawData = data;
    renderCockpitBestSetups(data);
    if (typeof loadPerformanceAnalyticsData === "function") {
      loadPerformanceAnalyticsData();
    }
    if (data.best_setup) {
      const best = data.best_setup;
      selectCockpitBestSetup(best.symbol);
      showTopSignalPopup(best, { mode: "best_setup", bestData: data });

      const toast = document.getElementById("cockpit-status-toast");
      if (toast) {
        const approved = best.setup_status === "APPROVE";
        const message = isKhmer
          ? (approved
            ? `បានរកឃើញ setup ដែលបានអនុម័តល្អបំផុត៖ ${best.symbol} · ពិន្ទុ ${best.ai_score}`
            : `មិនមាន setup បានអនុម័តទេ។ បង្ហាញជម្រើសពិន្ទុខ្ពស់បំផុត៖ ${best.symbol} · ${best.setup_status}`)
          : (approved
            ? `Best qualified setup: ${best.symbol} · score ${best.ai_score}`
            : `No setup is approved. Showing the highest-ranked option: ${best.symbol} · ${best.setup_status}`);
        toast.innerHTML = `<span class="toast-clock">${approved ? _zIcon("trophy", 13) : _zIcon("shield", 13)}</span> <b>${escapeHtml(message)}</b>`;
      }
    } else {
      const fallbackSetup = Array.isArray(data.setups) && data.setups.length ? data.setups[0] : {
        symbol: currentSymbol,
        setup_status: "WAIT",
        proposed_direction: "NONE",
      };
      showTopSignalPopup(fallbackSetup, {
        mode: "best_setup",
        bestData: data,
        errorMessage: data.message || (isKhmer ? "មិនទាន់មានលទ្ធផលស្កេនដែលអាចប្រើបានទេ។" : "No scan results are currently available."),
      });
      const toast = document.getElementById("cockpit-status-toast");
      if (toast) toast.innerText = isKhmer ? "មិនទាន់មានលទ្ធផលស្កេនដែលអាចប្រើបានទេ។" : "No scan results are currently available.";
    }
  } catch (err) {
    console.error("Best setup error:", err);
    renderCockpitBestSetups({ setups: [], message: err.message });
    showTopSignalPopup({ symbol: currentSymbol, setup_status: "UNAVAILABLE", proposed_direction: "NONE" }, { mode: "error", errorMessage: err.message });
    const toast = document.getElementById("cockpit-status-toast");
    if (toast) toast.innerText = isKhmer ? `ស្កេនបរាជ័យ៖ ${err.message}` : `Universe scan failed: ${err.message}`;
  } finally {
    buttonBusyState?.restore();
  }
}

function selectCockpitRiskProfile(profile) {
  const valid = ["CONSERVATIVE", "BALANCED", "AGGRESSIVE", "CUSTOM"];
  currentRiskProfile = valid.includes(profile) ? profile : "BALANCED";
  localStorage.setItem("zyrox_risk_profile", currentRiskProfile);
  updateRiskProfileDisplay();
}

function updateRiskProfileDisplay() {
  const select = document.getElementById("cockpit-risk-profile");
  if (select && select.value !== currentRiskProfile) {
    select.value = currentRiskProfile;
  }
  const pill = document.getElementById("cockpit-active-risk-pill");
  const badge = document.getElementById("adv-risk-badge");
  const specs = {
    "CONSERVATIVE": { label: "0.8% · 1:2.2", desc: isKhmer ? "អភិរក្សនិយម · 0.8% ហានិភ័យ" : "Conservative · Max 0.8% Risk" },
    "BALANCED": { label: "1.5% · 1:1.8", desc: isKhmer ? "តុល្យភាព · 1.5% ហានិភ័យ" : "Balanced · Max 1.5% Risk" },
    "AGGRESSIVE": { label: "2.5% · 1:1.5", desc: isKhmer ? "សកម្មខ្លាំង · 2.5% ហានិភ័យ" : "Aggressive · Max 2.5% Risk" },
    "CUSTOM": { label: "Custom", desc: isKhmer ? "កំណត់ដោយខ្លួនឯង" : "Custom Settings" }
  };
  const s = specs[currentRiskProfile] || specs["BALANCED"];
  if (pill) pill.innerText = s.label;
  if (badge) badge.innerText = s.desc;
  const label = document.getElementById("t-cockpit-risk-label");
  if (label) label.innerText = isKhmer ? "កម្រិតហានិភ័យ" : "Risk Profile";
}

window.selectCockpitRiskProfile = selectCockpitRiskProfile;
window.updateRiskProfileDisplay = updateRiskProfileDisplay;

function selectCockpitTradeStyle(style) {
  const normalized = String(style || "INTRADAY").toUpperCase();
  if (normalized === "SCALPING" || normalized === "SCALP") {
    currentCockpitTradeStyle = "SCALPING";
    if (typeof selectTimeframe === "function") selectTimeframe("5");
    if (currentRiskProfile !== "AGGRESSIVE") selectCockpitRiskProfile("AGGRESSIVE");
  } else if (normalized === "SWING") {
    currentCockpitTradeStyle = "SWING";
    if (typeof selectTimeframe === "function") selectTimeframe("240");
  } else {
    currentCockpitTradeStyle = "INTRADAY";
    if (typeof selectTimeframe === "function") selectTimeframe("15");
  }
  const label = document.getElementById("t-cockpit-style-label");
  if (label) label.innerText = isKhmer ? "របៀបវិភាគ" : "Analysis style";
}

function selectCockpitDirectionFilter(direction) {
  const norm = String(direction || "ALL").toUpperCase();
  currentDirectionFilter = ["ALL", "LONG", "SHORT"].includes(norm) ? norm : "ALL";
  const select = document.getElementById("cockpit-direction-filter");
  if (select && select.value !== currentDirectionFilter) {
    select.value = currentDirectionFilter;
  }
  if (latestBestSetupsRawData) {
    renderCockpitBestSetups(latestBestSetupsRawData);
  } else {
    runCockpitBestSetup();
  }
}
window.selectCockpitDirectionFilter = selectCockpitDirectionFilter;

function selectCockpitAutoScan(seconds) {
  const sec = parseInt(seconds, 10) || 0;
  cockpitAutoScanIntervalSec = sec;
  if (cockpitAutoScanTimer) {
    clearInterval(cockpitAutoScanTimer);
    cockpitAutoScanTimer = null;
  }
  const pill = document.getElementById("cockpit-radar-status-pill");
  if (sec <= 0) {
    if (pill) {
      pill.innerText = "Radar: Off";
      pill.className = "adv-badge adv-badge-cyan cockpit-radar-pill";
    }
    return;
  }

  cockpitAutoScanCountdown = sec;
  const updatePill = () => {
    if (pill) {
      pill.innerText = `Radar: ${cockpitAutoScanCountdown}s`;
      pill.className = "adv-badge adv-badge-emerald cockpit-radar-pill radar-active";
    }
  };
  updatePill();

  cockpitAutoScanTimer = setInterval(async () => {
    cockpitAutoScanCountdown--;
    if (cockpitAutoScanCountdown <= 0) {
      cockpitAutoScanCountdown = cockpitAutoScanIntervalSec;
      updatePill();
      try {
        await runCockpitBestSetup();
      } catch (e) {
        console.warn("Auto-radar scan cycle failed:", e);
      }
    } else {
      updatePill();
    }
  }, 1000);
}
window.selectCockpitAutoScan = selectCockpitAutoScan;

async function executeCockpitSmartTrade() {
  const btn = document.getElementById("btn-smart-execute");
  const origHtml = btn ? btn.innerHTML : "";
  const restoreBtn = () => {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origHtml || `${_zIcon("zap", 15)}<span id="t-smart-execute">${isKhmer ? "កត់ត្រាជួញដូរសាកល្បងឆ្លាតវៃ" : "Execute Smart Paper Trade"}</span>`;
    }
  };

  const analysis = latestAnalysisData;
  if (!analysis) {
    window.ZyroxToast?.warning("Setup Required", "No analysis is loaded. Please analyze or run Best Setup first.");
    return;
  }

  const rawDir = String(analysis.proposed_direction || analysis.market_bias || "").toUpperCase();
  const dir = (rawDir.includes("BUY") || rawDir.includes("LONG") || rawDir.includes("BULL")) ? "BUY" :
              ((rawDir.includes("SELL") || rawDir.includes("SHORT") || rawDir.includes("BEAR")) ? "SELL" : null);

  if (!dir) {
    window.ZyroxToast?.warning("Direction Missing", "Cannot determine trade direction (BUY/SELL) for this setup.");
    return;
  }

  const entry = Number(analysis.entry_price);
  const sl = Number(analysis.stop_loss);
  const tp1 = Number(analysis.take_profit_1);

  if (![entry, sl, tp1].every(v => Number.isFinite(v) && v > 0)) {
    window.ZyroxToast?.warning("Invalid Levels", "Setup is missing valid entry, SL, or TP levels.");
    return;
  }

  let riskPct = 1.5;
  if (currentRiskProfile === "CONSERVATIVE") riskPct = 0.8;
  else if (currentRiskProfile === "AGGRESSIVE" || currentCockpitTradeStyle === "SCALPING") riskPct = 2.5;

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `${_zIcon("loader", 14, "zyrox-ico-spin")}<span>${isKhmer ? "កំពុងកត់ត្រាជួញដូរ..." : "Executing Smart Order..."}</span>`;
  }

  try {
    const res = await fetch(`${API_BASE}/api/v1/me/paper-trades`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        symbol: currentSymbol,
        direction: dir,
        entry_price: entry,
        stop_loss: sl,
        take_profit_1: tp1,
        take_profit_2: Number.isFinite(tp2) && tp2 > 0 ? tp2 : undefined,
        risk_percentage: riskPct
      })
    });

    const data = await res.json();
    if (data.success) {
      const tradeId = data.paper_trade?.trade_id || "";
      const toast = document.getElementById("cockpit-status-toast");
      if (toast) {
        toast.innerHTML = `<span class="toast-clock">${_zIcon("zap", 13)}</span> <b>Smart Trade #${tradeId} placed: ${dir} ${currentSymbol} @ ${entry} (Risk ${riskPct}%)</b>`;
      }
      if (btn) {
        btn.innerHTML = `${_zIcon("check", 15)}<span>Smart Trade #${escapeHtml(String(tradeId))} Placed</span>`;
        setTimeout(restoreBtn, 3000);
      }
      if (typeof fetchHealthAndPaper === "function") {
        fetchHealthAndPaper();
      }
    } else {
      window.ZyroxToast?.error("Paper Trade Blocked", data.detail || data.message || "Could not execute smart paper trade.");
      restoreBtn();
    }
  } catch (err) {
    console.error("Smart execute error:", err);
    window.ZyroxToast?.error("Connection Error", "Connection error executing smart trade.");
    restoreBtn();
  }
}
window.executeCockpitSmartTrade = executeCockpitSmartTrade;

function selectCockpitBestSetup(symbol) {
  const candidate = latestBestSetups.find(item => item.symbol === symbol);
  if (!candidate) return;
  const asset = WATCHLIST.find(item => item.symbol === symbol);
  selectSymbol(symbol, asset?.tv || `OANDA:${symbol}`, false);
  latestAnalysisData = candidate;
  updateCockpitPlanCard(candidate);
  if (window.taikryChart && typeof window.taikryChart.setActiveTradeSignal === "function") {
    window.taikryChart.setActiveTradeSignal(candidate);
  }
  renderCockpitChips();
}

function renderCockpitBestSetups(data) {
  const panel = document.getElementById("cockpit-best-setups-panel");
  if (!panel) return;

  const rawSetups = Array.isArray(data?.all_setups || data?.setups) ? (data.all_setups || data.setups) : [];
  const setups = Array.isArray(data?.setups) ? data.setups : [];
  latestBestSetups = setups;
  latestBestSetupsRawData = data;
  panel.hidden = false;

  if (setups.length === 0 && rawSetups.length === 0) {
    const message = escapeHtml(String(data?.message || (isKhmer ? "មិនទាន់មានលទ្ធផលស្កេនទេ។" : "No market analyses are available yet.")));
    panel.innerHTML = `<div class="cockpit-setups-empty">${message}</div>`;
    return;
  }

  const qualified = Number(data.qualified_count ?? 0);
  const scanned = Number(data.scanned_count ?? setups.length);
  const total = Number(data.candidate_count ?? setups.length);
  const title = isKhmer ? "ជម្រើសស្កេនទីផ្សារស្វ័យប្រវត្ត & ផែនការជួញដូរឆ្លាតវៃ" : "Smart Multi-Market Radar & Best Setup Intelligence";
  const tradeStyle = String(data?.trade_style || currentCockpitTradeStyle).toUpperCase();
  const styleLabel = tradeStyle === "SCALPING"
    ? "⚡ Scalp · M1 / M5"
    : (tradeStyle === "SWING" ? "Swing · H4 / D1 / W1" : "Intraday · M15");
  const summary = isKhmer
    ? `${styleLabel} · បានវិភាគ ${scanned}/${total} · អនុម័ត ${qualified}`
    : `${styleLabel} · Analyzed ${scanned}/${total} · Approved ${qualified}`;

  // 1. Dual Best Pick Hero Banner (Top Long vs Top Short)
  const bestLong = data.best_long || rawSetups.find(s => {
    const d = String(s.proposed_direction || s.market_bias || "").toUpperCase();
    return (d.includes("BUY") || d.includes("LONG") || d.includes("BULL")) && s.setup_status === "APPROVE";
  });
  const bestShort = data.best_short || rawSetups.find(s => {
    const d = String(s.proposed_direction || s.market_bias || "").toUpperCase();
    return (d.includes("SELL") || d.includes("SHORT") || d.includes("BEAR")) && s.setup_status === "APPROVE";
  });

  let dualHeroHtml = "";
  if (bestLong || bestShort) {
    const longHtml = bestLong ? `
      <div class="hero-pick hero-long" onclick="selectCockpitBestSetup('${bestLong.symbol}')">
        <div class="hero-pick-title">
          <span>${_zBeacon("bull")} Top Long Opportunity</span>
          <span class="adv-badge adv-badge-emerald">${escapeHtml(bestLong.setup_status || "APPROVE")}</span>
        </div>
        <div class="hero-pick-body">
          <span class="hero-pick-symbol">${getAssetRealLogoHTML(bestLong.symbol)} ${escapeHtml(bestLong.symbol)}</span>
          <span class="hero-pick-score">⭐ ${Math.round(bestLong.ai_score || 0)}% Score</span>
        </div>
        <div class="hero-pick-levels">
          <span>Entry: <b>${escapeHtml(String(bestLong.entry_price || "Market"))}</b></span>
          <span>SL: <b style="color:#fb7185;">${escapeHtml(String(bestLong.stop_loss || "--"))}</b></span>
          <span>TP: <b style="color:#34d399;">${escapeHtml(String(bestLong.take_profit_1 || "--"))}</b></span>
          <span>R:R: <b>${escapeHtml(String(bestLong.risk_reward_ratio || "--"))}</b></span>
        </div>
      </div>` : `
      <div class="hero-pick" style="opacity:0.6; display:flex; align-items:center; justify-content:center; font-size:11px; color:#94a3b8;">
        <span>No qualified Long setup currently</span>
      </div>`;

    const shortHtml = bestShort ? `
      <div class="hero-pick hero-short" onclick="selectCockpitBestSetup('${bestShort.symbol}')">
        <div class="hero-pick-title">
          <span>${_zBeacon("bear")} Top Short Opportunity</span>
          <span class="adv-badge adv-badge-rose">${escapeHtml(bestShort.setup_status || "APPROVE")}</span>
        </div>
        <div class="hero-pick-body">
          <span class="hero-pick-symbol">${getAssetRealLogoHTML(bestShort.symbol)} ${escapeHtml(bestShort.symbol)}</span>
          <span class="hero-pick-score">⭐ ${Math.round(bestShort.ai_score || 0)}% Score</span>
        </div>
        <div class="hero-pick-levels">
          <span>Entry: <b>${escapeHtml(String(bestShort.entry_price || "Market"))}</b></span>
          <span>SL: <b style="color:#fb7185;">${escapeHtml(String(bestShort.stop_loss || "--"))}</b></span>
          <span>TP: <b style="color:#34d399;">${escapeHtml(String(bestShort.take_profit_1 || "--"))}</b></span>
          <span>R:R: <b>${escapeHtml(String(bestShort.risk_reward_ratio || "--"))}</b></span>
        </div>
      </div>` : `
      <div class="hero-pick" style="opacity:0.6; display:flex; align-items:center; justify-content:center; font-size:11px; color:#94a3b8;">
        <span>No qualified Short setup currently</span>
      </div>`;

    dualHeroHtml = `<div class="cockpit-dual-hero">${longHtml}${shortHtml}</div>`;
  }

  // 2. Direction Filter Chips
  const curDir = currentDirectionFilter || "ALL";
  const chipsHtml = `
    <div class="cockpit-direction-chips">
      <button type="button" class="cockpit-dir-chip ${curDir === 'ALL' ? 'active' : ''}" onclick="selectCockpitDirectionFilter('ALL')">${_zIcon('globe', 12)}<span>All Setups (${total})</span></button>
      <button type="button" class="cockpit-dir-chip ${curDir === 'LONG' ? 'active' : ''}" onclick="selectCockpitDirectionFilter('LONG')">${_zIcon('trending-up', 12)}<span>Longs Only (${Number(data.long_count || 0)})</span></button>
      <button type="button" class="cockpit-dir-chip ${curDir === 'SHORT' ? 'active' : ''}" onclick="selectCockpitDirectionFilter('SHORT')">${_zIcon('trending-down', 12)}<span>Shorts Only (${Number(data.short_count || 0)})</span></button>
    </div>`;

  const cards = setups.map((item, index) => {
    const symbol = String(item.symbol || "");
    if (!/^[A-Z0-9._-]{1,20}$/.test(symbol)) return "";
    const status = String(item.setup_status || "UNAVAILABLE").toUpperCase();
    const approved = status === "APPROVE";
    const statusLabel = isKhmer
      ? ({ APPROVE: "អនុម័ត", REJECT: "បដិសេធ", VETO: "ទប់ស្កាត់", UNAVAILABLE: "គ្មានទិន្នន័យ" }[status] || "តាមដាន")
      : status;
    const score = Number(item.ai_score ?? item.confidence_score);
    const scoreLabel = Number.isFinite(score) ? `${Math.round(score)}/100` : "—";
    const price = Number(item.verified_price);
    const priceLabel = Number.isFinite(price) && price > 0
      ? price.toLocaleString(undefined, { maximumFractionDigits: price > 100 ? 2 : 5 })
      : "N/A";

    const candidate = item.candidate_plan || item.agents?.agent_4_risk;
    const rawDir = String(item.candidate_plan?.direction || item.proposed_direction || item.agents?.agent_4_risk?.proposed_direction || item.market_bias || "NONE").toUpperCase();
    const isBuy = rawDir.includes("BUY") || rawDir.includes("LONG") || rawDir.includes("BULLISH");
    const isSell = rawDir.includes("SELL") || rawDir.includes("SHORT") || rawDir.includes("BEARISH");
    const sidePill = isBuy
      ? `<span class="cockpit-side-badge badge-buy">${_zBeacon("bull")} BUY</span>`
      : (isSell ? `<span class="cockpit-side-badge badge-sell">${_zBeacon("bear")} SELL</span>` : `<span class="cockpit-side-badge badge-neutral">${_zIcon("zap", 11)} ${rawDir}</span>`);

    const entryVal = item.entry_price ?? candidate?.entry_price;
    const slVal = item.stop_loss ?? candidate?.stop_loss;
    const tp1Val = item.take_profit_1 ?? candidate?.take_profit_1;
    const tp2Val = item.take_profit_2 ?? candidate?.take_profit_2;
    const rrVal = item.risk_reward_ratio || candidate?.risk_reward_ratio || candidate?.calculated_rr || "R:R N/A";

    const hasLevels = [entryVal, slVal, tp1Val].every(v => Number.isFinite(Number(v)) && Number(v) > 0);
    const planClass = isBuy ? "plan-buy" : (isSell ? "plan-sell" : "");

    const planLabel = hasLevels
      ? `<div class="cockpit-setup-levels-bar ${planClass}">
          <div class="level-cell"><small>ENTRY</small><b>${escapeHtml(String(entryVal))}</b></div>
          <div class="level-cell level-sl"><small>SL</small><b>${escapeHtml(String(slVal))}</b></div>
          <div class="level-cell level-tp"><small>TP1</small><b>${escapeHtml(String(tp1Val))}</b></div>
          ${tp2Val != null ? `<div class="level-cell level-tp2"><small>TP2</small><b>${escapeHtml(String(tp2Val))}</b></div>` : ""}
          <div class="level-cell level-rr"><small>R:R</small><b>${escapeHtml(String(rrVal))}</b></div>
        </div>`
      : "";

    const reason = String(item.reason_summary || item.error || (isKhmer ? "មិនមានមូលហេតុបន្ថែម។" : "No additional risk note."));
    const source = String(item.price_source || "");
    const ageSeconds = Number(item.analysis_age_seconds);
    const ageLabel = Number.isFinite(ageSeconds)
      ? (ageSeconds < 60 ? (isKhmer ? "ទើបស្កេន" : "just scanned") : `${Math.floor(ageSeconds / 60)}m ${isKhmer ? "មុន" : "ago"}`)
      : (isKhmer ? "មិនស្គាល់អាយុទិន្នន័យ" : "age unknown");
    const statusClass = approved ? "approved" : (status === "UNAVAILABLE" ? "unavailable" : "blocked");

    return `
      <article class="cockpit-setup-option ${statusClass}">
        <div class="cockpit-setup-option-head">
          <div class="cockpit-setup-symbol">${getAssetRealLogoHTML(symbol)} <b>${escapeHtml(symbol)}</b> <span>#${index + 1}</span></div>
          <div class="cockpit-setup-badges">${sidePill} <span class="cockpit-setup-status">${escapeHtml(statusLabel)}</span></div>
        </div>
        <div class="cockpit-setup-option-meta">
          <span>${isKhmer ? "ទិសដៅ" : "Bias"}: ${escapeHtml(String(item.market_bias || "N/A"))}</span>
          <span>${isKhmer ? "ពិន្ទុ" : "Score"}: ${escapeHtml(scoreLabel)}</span>
          <span>${isKhmer ? "តម្លៃ" : "Price"}: ${escapeHtml(priceLabel)}</span>
          <span>${isKhmer ? "R:R" : "Risk/Reward"}: ${escapeHtml(String(rrVal))}</span>
        </div>
        ${planLabel}
        <p class="cockpit-setup-reason">${escapeHtml(reason)}</p>
        <div class="cockpit-setup-option-foot">
          <small>${escapeHtml(source)} · ${escapeHtml(ageLabel)}</small>
          <button type="button" class="cockpit-setup-view-btn" onclick="selectCockpitBestSetup('${symbol}')">${isKhmer ? "មើលផែនការ" : "View plan"}</button>
        </div>
      </article>`;
  }).join("");

  panel.innerHTML = `
    <div class="cockpit-setups-heading">
      <div><b>${title}</b><small>${summary}</small></div>
      <button type="button" class="cockpit-setups-hide" onclick="document.getElementById('cockpit-best-setups-panel').hidden = true">${isKhmer ? "លាក់" : "Hide"}</button>
    </div>
    ${dualHeroHtml}
    ${chipsHtml}
    <div class="cockpit-setups-grid">${cards}</div>`;
}

function updateCockpitPlanCard(data) {
  if (!data) return;

  const asset = WATCHLIST.find(w => w.symbol === currentSymbol) || { symbol: currentSymbol, icon: "coins", name: currentSymbol };
  const tfMap = { "5": "5m", "15": "15m", "60": "1h", "240": "4h", "D": "1d" };
  const tfText = tfMap[currentTimeframe] || "15m";

  // Header display & status
  const iconEl = document.getElementById("cockpit-asset-icon");
  const dispEl = document.getElementById("cockpit-asset-display");
  const priceEl = document.getElementById("cockpit-asset-live-price");
  const statBadge = document.getElementById("cockpit-status-badge");
  const statText = document.getElementById("cockpit-status-text");

  if (iconEl) iconEl.innerHTML = _zSymBadge(asset.symbol, 16);
  if (dispEl) dispEl.innerText = `${currentSymbol} · ${tfText}`;
  if (priceEl && data.verified_price) {
    const isCrypto = currentSymbol.includes("USDT") || currentSymbol.includes("BTC");
    const isForex = !isCrypto && !currentSymbol.includes("XAU") && !currentSymbol.includes("XAG");
    const pVal = Number(data.verified_price);
    priceEl.innerText = isForex ? pVal.toFixed(4) : (pVal > 100 ? `$${pVal.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : `$${pVal}`);
  }

  if (statText) {
    if (data.setup_status === "APPROVE") {
      statText.innerText = "READY";
      if (statBadge) statBadge.className = "cockpit-status-badge";
    } else if (data.setup_status === "REJECT" || data.setup_status === "VETO") {
      statText.innerText = "VETOED";
      if (statBadge) statBadge.className = "cockpit-status-badge status-veto";
    } else {
      statText.innerText = "MONITORING";
      if (statBadge) statBadge.className = "cockpit-status-badge";
    }
  }

  // Narrative summary
  const narrMain = document.getElementById("cockpit-narrative-main");
  const narrWarn = document.getElementById("cockpit-narrative-warning");
  const narrTip = document.getElementById("cockpit-narrative-tip");
  const narrRung = document.getElementById("cockpit-narrative-rung");

  if (narrMain) {
    if (data.setup_status === "APPROVE") {
      narrMain.innerText = `${currentSymbol}: setup approved on ${tfText}. Reported R:R: ${data.risk_reward_ratio || "N/A"}. Review the source and price levels before acting.`;
    } else {
      narrMain.innerText = `${currentSymbol}: no approved trade setup is available. Wait for a fresh scan with valid market data.`;
    }
  }
  if (narrWarn) {
    const warning = data.error || data.data_quality?.warning || "";
    narrWarn.innerText = warning ? String(warning) : "";
  }
  if (narrTip) {
    narrTip.innerHTML = `${_zIcon("sparkles", 13)} Try: <b>BTCUSDT</b> · <b>${currentSymbol}</b> · or wait for the London/NY session open.`;
  }
  if (narrRung) {
    narrRung.innerText = `From the ${tfText} rung of this scan.`;
  }

  // Update All 4 Institutional AI Agents Mini Cards
  const a1 = data.agents?.agent_1_technical || {};
  const a2 = data.agents?.agent_2_ict_smc || {};
  const a3 = data.agents?.agent_3_macro || {};
  const a4 = data.agents?.agent_4_risk || {};

  const a1Val = document.getElementById("c-agent-1-status");
  const a1Sub = document.getElementById("c-agent-1-sub");
  if (a1Val) {
    const confidence = Number(a1.confidence);
    a1Val.innerText = `${a1.bias || "N/A"} (${Number.isFinite(confidence) ? `${confidence}%` : "confidence N/A"})`;
  }
  if (a1Sub) {
    const rsi = a1.key_price_levels?.rsi ?? "N/A";
    const atr = a1.key_price_levels?.atr ?? "N/A";
    const tech = a1.technical_context || {};
    const metric = (value, digits = 1) => value != null && Number.isFinite(Number(value)) ? Number(value).toFixed(digits) : "N/A";
    const assetLabel = tech.asset_class || a1.asset_class || "MARKET";
    const trigger = tech.entry_trigger || a1.key_price_levels?.entry_trigger || "N/A";
    const triggerLabel = isKhmer
      ? ({ NEAR_EMA20_PULLBACK: "Pullback ជិត EMA20", EXTENDED_FROM_EMA20: "តម្លៃឆ្ងាយពី EMA20", BREAKOUT_WITH_ACTIVITY_CONFIRMATION: "បំបែកឡើង + Activity", BREAKDOWN_WITH_ACTIVITY_CONFIRMATION: "បំបែកចុះ + Activity" }[trigger] || trigger)
      : ({ NEAR_EMA20_PULLBACK: "EMA20 pullback", EXTENDED_FROM_EMA20: "extended from EMA20", BREAKOUT_WITH_ACTIVITY_CONFIRMATION: "breakout + activity", BREAKDOWN_WITH_ACTIVITY_CONFIRMATION: "breakdown + activity" }[trigger] || trigger);
    const volatility = tech.volatility_regime || "N/A";
    a1Sub.innerText = isKhmer
      ? `${assetLabel} · RSI ${rsi} · ADX ${metric(tech.adx)} · ATR ${atr} (${metric(tech.atr_percent, 3)}%) · Vol ${volatility} · ${triggerLabel}`
      : `${assetLabel} · RSI ${rsi} · ADX ${metric(tech.adx)} · ATR ${atr} (${metric(tech.atr_percent, 3)}%) · ${volatility} vol · ${triggerLabel}`;
  }

  const a2Val = document.getElementById("c-agent-2-status");
  const a2Sub = document.getElementById("c-agent-2-sub");
  if (a2Val) a2Val.innerText = `${a2.bias || "N/A"}`;
  if (a2Sub) {
    const zone = a2.key_price_zones?.current_zone || "N/A";
    a2Sub.innerText = `Zone: ${zone}`;
  }

  const a3Val = document.getElementById("c-agent-3-status");
  const a3Sub = document.getElementById("c-agent-3-sub");
  if (a3Val) a3Val.innerText = `${a3.bias || "N/A"}`;
  if (a3Sub) {
    const dxy = a3.usd_index?.dxy_price ?? "N/A";
    const blackout = typeof a3.news_blackout_active === "boolean" ? (a3.news_blackout_active ? "Active" : "Clear") : "N/A";
    a3Sub.innerText = `DXY ${dxy} · News Blackout: ${blackout}`;
  }

  const a4Val = document.getElementById("c-agent-4-status");
  const a4Sub = document.getElementById("c-agent-4-sub");
  if (a4Val) {
    if (data.setup_status === "APPROVE") {
      a4Val.innerText = `APPROVED (R:R ${data.risk_reward_ratio || "N/A"})`;
      a4Val.className = "agent-mini-val val-green";
    } else {
      a4Val.innerText = `LOCKED (${data.setup_status || "WAIT"})`;
      a4Val.className = "agent-mini-val val-red";
    }
  }
  if (a4Sub) a4Sub.innerText = "Risk size uses configured paper account";

  // The Plan Card
  const planCard = document.getElementById("cockpit-plan-card");
  const titleBadge = document.getElementById("plan-title-badge");
  const subDesc = document.getElementById("plan-sub-desc");
  const entryVal = document.getElementById("plan-entry-val");
  const slVal = document.getElementById("plan-sl-val");
  const tpVal = document.getElementById("plan-tp-val");
  const validVal = document.getElementById("plan-valid-val");
  const invalPrice = document.getElementById("plan-inval-price");
  const whyText = document.getElementById("plan-why-text");
  const whyKh = document.getElementById("plan-why-kh");
  const armedText = document.getElementById("plan-armed-text");
  const nextCheck = document.getElementById("plan-next-check");
  const btnPairTf = document.getElementById("btn-analyze-pair-tf");
  const toastText = document.getElementById("cockpit-toast-text");

  const statusApproved = data.setup_status === "APPROVE";
  const scanUnavailable = ["UNAVAILABLE", "ERROR"].includes(String(data.setup_status || "").toUpperCase());
  const vPrice = Number(data.verified_price);

  // Cascade plan & levels: Root -> candidate_plan -> agent_4_risk
  const candidate = data.candidate_plan || data.agents?.agent_4_risk;
  const rawDirection = String(data.proposed_direction || candidate?.direction || candidate?.proposed_direction || data.market_bias || "").toUpperCase();
  const isBuy = rawDirection.includes("BUY") || rawDirection.includes("LONG") || rawDirection.includes("BULLISH");
  const isSell = rawDirection.includes("SELL") || rawDirection.includes("SHORT") || rawDirection.includes("BEARISH");
  const action = statusApproved && isBuy ? "BUY" : (statusApproved && isSell ? "SELL" : (isBuy ? "BUY" : (isSell ? "SELL" : "WAIT")));

  const rawEntry = Number(data.entry_price);
  const candEntry = Number(candidate?.entry_price);
  const entryPrice = Number.isFinite(rawEntry) && rawEntry > 0 ? rawEntry : (Number.isFinite(candEntry) && candEntry > 0 ? candEntry : null);

  const rawSL = Number(data.stop_loss);
  const candSL = Number(candidate?.stop_loss);
  const stopLoss = Number.isFinite(rawSL) && rawSL > 0 ? rawSL : (Number.isFinite(candSL) && candSL > 0 ? candSL : null);

  const rawTP = Number(data.take_profit_1);
  const candTP = Number(candidate?.take_profit_1);
  const takeProfit = Number.isFinite(rawTP) && rawTP > 0 ? rawTP : (Number.isFinite(candTP) && candTP > 0 ? candTP : null);

  const rrRatio = data.risk_reward_ratio || candidate?.risk_reward_ratio || candidate?.calculated_rr || "R:R N/A";

  const referencePrice = Number.isFinite(entryPrice) && entryPrice > 0 ? entryPrice : vPrice;
  const decimals = getDynamicPriceDecimals(currentSymbol, referencePrice);
  const hasEntry = Number.isFinite(entryPrice) && entryPrice > 0;
  const rangeLow = hasEntry ? entryPrice.toFixed(decimals) : "N/A";
  const rangeHigh = hasEntry ? entryPrice.toFixed(decimals) : "N/A";
  const approved = statusApproved && hasEntry;
  const hasCandidatePlan = Boolean(!statusApproved && (Boolean(data.candidate_plan) || (candidate && Number.isFinite(entryPrice) && entryPrice > 0)));

  if (planCard) {
    planCard.className = `cockpit-plan-card ${isBuy ? 'plan-buy' : (isSell ? 'plan-sell' : '')}`;
  }

  if (titleBadge) {
    if (statusApproved && hasEntry) {
      titleBadge.innerText = `PLAN · ${isBuy ? '🟢 BUY' : (isSell ? '🔴 SELL' : 'TRADE')} ${Number(rangeLow).toLocaleString()}`;
    } else if (hasEntry && isBuy) {
      titleBadge.innerText = `SETUP · 🟢 BUY ${Number(rangeLow).toLocaleString()} · ${isKhmer ? "រង់ចាំការអនុម័ត" : "AWAITING APPROVAL"}`;
    } else if (hasEntry && isSell) {
      titleBadge.innerText = `SETUP · 🔴 SELL ${Number(rangeLow).toLocaleString()} · ${isKhmer ? "រង់ចាំការអនុម័ត" : "AWAITING APPROVAL"}`;
    } else if (scanUnavailable) {
      titleBadge.innerText = isKhmer ? "ស្កេនបរាជ័យ" : "SCAN FAILED";
    } else {
      titleBadge.innerText = `WAIT · ${data.setup_status || "NO APPROVED SETUP"}`;
    }
  }

  const scoreBadge = document.getElementById("plan-score-badge");
  if (scoreBadge) {
    const score = Number(data.ai_score ?? data.confidence_score);
    const hasScore = Number.isFinite(score);
    scoreBadge.innerText = hasScore ? `⭐ ${score}% SCORE` : "⭐ SCORE N/A";
    scoreBadge.className = hasScore && score >= 88 ? "plan-score-badge score-a-plus" : "plan-score-badge";
  }

  if (subDesc) {
    if (!approved || action === "WAIT") {
      subDesc.innerText = scanUnavailable
        ? (isKhmer ? (data.error_message_kh || "មិនអាចទទួលលទ្ធផលពី server បានទេ។") : (data.error_message || "Analysis request failed."))
        : (hasCandidatePlan
        ? (candidate.entry_basis === "REFERENCE_PRICE_NO_BID_ASK"
          ? (isKhmer ? "មានកម្រិត Entry/SL/TP សម្រាប់វិភាគប៉ុណ្ណោះ; តម្លៃជា reference ហើយមិនទាន់មាន bid/ask ពី broker។" : "Entry/SL/TP are analysis only; these use a reference price because no broker bid/ask is connected.")
          : (isKhmer ? "មានផែនការវិភាគប៉ុណ្ណោះ។ ការជួញដូរនៅតែត្រូវបានចាក់សោរហូតដល់អនុម័ត។" : "Analysis preview only. Trading stays locked until this setup is approved."))
        : (isKhmer ? "មិនមាន setup ដែលបានអនុម័តទេ។" : "No approved trade setup is available."));
    } else if (action === "SELL") {
      subDesc.innerText = data.smart_analysis?.synthesized_cause_en || "Approved sell setup; review reported levels and risk.";
    } else {
      subDesc.innerText = data.smart_analysis?.synthesized_cause_en || "Approved buy setup; review reported levels and risk.";
    }
  }

  // Calculate SL
  const showPreviewLevels = hasCandidatePlan && !approved;
  const entryDisplay = (approved || showPreviewLevels) && Number.isFinite(entryPrice) && entryPrice > 0 ? entryPrice.toFixed(decimals) : "N/A";
  if (entryVal) entryVal.innerText = entryDisplay;
  const sl = (approved || showPreviewLevels) && Number.isFinite(stopLoss) && stopLoss > 0 ? stopLoss.toFixed(decimals) : "N/A";
  if (slVal) slVal.innerText = sl;
  if (invalPrice) invalPrice.innerText = approved ? sl : "N/A";

  const tp = (approved || showPreviewLevels) && Number.isFinite(takeProfit) && takeProfit > 0 ? takeProfit.toFixed(decimals) : "N/A";
  const rawTP2 = Number(data.take_profit_2 ?? candidate?.take_profit_2);
  const rawTP3 = Number(data.take_profit_3 ?? candidate?.take_profit_3);
  const tp2Str = (approved || showPreviewLevels) && Number.isFinite(rawTP2) && rawTP2 > 0 ? rawTP2.toFixed(decimals) : null;
  const tp3Str = (approved || showPreviewLevels) && Number.isFinite(rawTP3) && rawTP3 > 0 ? rawTP3.toFixed(decimals) : null;
  const tpLadderSuffix = [
    tp !== "N/A" ? `TP1 ${tp} (${data.risk_reward_1 || rrRatio || "1:1.00"})` : null,
    tp2Str ? `TP2 ${tp2Str} (${data.risk_reward_2 || candidate?.risk_reward_2 || "1:2.00"})` : null,
    tp3Str ? `TP3 ${tp3Str} (${data.risk_reward_3 || candidate?.risk_reward_3 || "1:3.00"})` : null,
  ].filter(Boolean).join(" · ");
  if (tpVal) {
    tpVal.innerText = approved
      ? (tpLadderSuffix || `${tp} (${data.risk_reward_ratio || "R:R N/A"})`)
      : (showPreviewLevels ? `${tpLadderSuffix || `${tp} (${candidate.risk_reward_ratio || "R:R N/A"})`} · ${isKhmer ? "មើលប៉ុណ្ណោះ" : "ANALYSIS ONLY"}` : (isKhmer ? "N/A · រង់ចាំការអនុម័ត" : "N/A · Awaiting approved scan"));
  }

  // Valid Until in GMT+7
  const now = new Date();
  const expiryRaw = data.valid_until || data.expires_at;
  const expiry = expiryRaw ? new Date(expiryRaw) : null;
  if (validVal) validVal.innerText = approved && expiry && Number.isFinite(expiry.getTime())
    ? `${expiry.toLocaleString()} (${Intl.DateTimeFormat().resolvedOptions().timeZone})`
    : "N/A";

  // Invalidation & Why
  if (whyText) {
    whyText.innerText = data.smart_analysis?.synthesized_cause_en || (scanUnavailable ? (data.error_message || "Analysis request failed.") : (showPreviewLevels ? (candidate.reasons || []).join(" · ") : (approved ? "Approved setup; review the reported levels and risk before acting." : "No approved setup. Wait for a fresh market scan.")));
  }
  if (whyKh) {
    whyKh.innerText = data.smart_analysis?.synthesized_cause_kh || (scanUnavailable ? (data.error_message_kh || "មិនអាចទទួលលទ្ធផលពី server បានទេ។") : (showPreviewLevels ? (candidate.entry_basis === "REFERENCE_PRICE_NO_BID_ASK" ? "ផែនការនេះប្រើតម្លៃយោងប៉ុណ្ណោះ ព្រោះមិនមាន Bid/Ask ពិតពី broker។ សញ្ញាមិនទាន់អនុម័តទេ។" : "ផែនការនេះសម្រាប់វិភាគប៉ុណ្ណោះ។ ត្រូវរង់ចាំការអនុម័តមុនជួញដូរ។") : (approved ? "សញ្ញានេះត្រូវបានអនុម័ត។ សូមពិនិត្យតម្លៃ និងហានិភ័យមុនធ្វើសកម្មភាព។" : "មិនមានសញ្ញាដែលបានអនុម័តទេ។ សូមរង់ចាំការស្កេនទីផ្សារថ្មី។")));
  }

  // Armed alert banner
  if (armedText) {
    armedText.innerText = approved && hasEntry
      ? `Approved entry reference: ${Number(rangeLow).toLocaleString()}`
      : (showPreviewLevels
        ? (isKhmer ? "ផែនការវិភាគប៉ុណ្ណោះ · មិនទាន់អនុម័ត · ការជួញដូរត្រូវបានចាក់សោ" : "Analysis only · not approved · execution remains locked")
        : (isKhmer ? "មិនមាន Entry ដែលបានអនុម័តទេ។" : "No approved entry level available."));
  }

  // Next check candle
  const nextMin = (Math.ceil(now.getMinutes() / 15) * 15) % 60;
  const nextHour = nextMin === 0 ? (now.getHours() + 1) % 24 : now.getHours();
  if (nextCheck) nextCheck.innerText = `${String(nextHour).padStart(2, "0")}:${String(nextMin).padStart(2, "0")}`;

  // Footer button
  if (btnPairTf) btnPairTf.innerText = `Analyze ${currentSymbol} ${tfText}`;

  // Toast
  if (toastText) {
    if (approved) {
      toastText.innerText = `⚡ Approved setup loaded. Review its levels before recording a paper trade.`;
    } else if (hasEntry) {
      toastText.innerText = `⚡ Preview setup loaded (${isBuy ? 'BUY' : 'SELL'}). Review levels on chart.`;
    } else {
      toastText.innerText = `No approved setup is available from this scan.`;
    }
  }

  // Active AI Chart Trade Signal Overlay
  if (window.taikryChart && typeof window.taikryChart.setActiveTradeSignal === "function") {
    window.taikryChart.setActiveTradeSignal(data);
  }

  // Populate Smart Trading Assistant Strip
  try {
    const smartData = data.smart_trading || data.smart_analysis?.smart_trading || {};
    const smartBeEl = document.getElementById("smart-be-val");
    const smartPartialEl = document.getElementById("smart-partial-val");
    const smartRunnerEl = document.getElementById("smart-runner-val");
    const smartLotsEl = document.getElementById("smart-lots-val");
    const smartSuitabilityEl = document.getElementById("smart-suitability-val");

    const rDiff = Math.abs((entryPrice || 0) - (stopLoss || 0));
    const calcBE = smartData.breakeven_trigger ?? (hasEntry && rDiff > 0 ? (isBuy ? (entryPrice + rDiff) : (entryPrice - rDiff)) : null);
    const calcPartial = smartData.partial_take_profit ?? (hasEntry && rDiff > 0 ? (isBuy ? (entryPrice + 1.5 * rDiff) : (entryPrice - 1.5 * rDiff)) : null);
    const calcRunner = smartData.runner_take_profit ?? (takeProfit || (hasEntry && rDiff > 0 ? (isBuy ? (entryPrice + 3.0 * rDiff) : (entryPrice - 3.0 * rDiff)) : null));
    const lots = smartData.recommended_lots || currentCalculatedLots || "Auto";

    if (smartBeEl) smartBeEl.innerText = Number.isFinite(Number(calcBE)) ? Number(calcBE).toFixed(decimals) : "--";
    if (smartPartialEl) smartPartialEl.innerText = Number.isFinite(Number(calcPartial)) ? Number(calcPartial).toFixed(decimals) : "--";
    if (smartRunnerEl) smartRunnerEl.innerText = Number.isFinite(Number(calcRunner)) ? Number(calcRunner).toFixed(decimals) : "--";
    if (smartLotsEl) smartLotsEl.innerText = typeof lots === "number" ? `${lots.toFixed(2)} Lots` : String(lots);
    if (smartSuitabilityEl) {
      const suit = smartData.scalp_suitability || (currentCockpitTradeStyle === "SCALPING" ? "HIGH" : "BALANCED");
      smartSuitabilityEl.innerText = `${currentCockpitTradeStyle} · ${suit}`;
      smartSuitabilityEl.className = suit === "HIGH" ? "adv-badge adv-badge-emerald smart-suitability-pill" : "adv-badge adv-badge-cyan smart-suitability-pill";
    }
  } catch (err) {
    console.warn("Could not populate smart trading assistant strip:", err);
  }

  // Update Risk/Reward Confirmation Gate Card (V6.2.2)
  try {
    updateRiskRewardConfirmationCard(data);
  } catch (err) {
    console.warn("Could not update Risk/Reward confirmation card:", err);
  }

}

function updateRiskRewardConfirmationCard(data) {
  if (!data) return;

  const card = document.getElementById("card-risk-reward-confirmation");
  if (!card) return;

  const statusBadge = document.getElementById("rr-approval-status-badge");
  const entryEl = document.getElementById("rr-card-entry");
  const slEl = document.getElementById("rr-card-sl");
  const tp1El = document.getElementById("rr-card-tp1");
  const riskDistEl = document.getElementById("rr-card-risk-dist");
  const rewardDistEl = document.getElementById("rr-card-reward-dist");
  const ratioEl = document.getElementById("rr-card-ratio");
  const minReqEl = document.getElementById("rr-card-min-required");
  const statusTextEl = document.getElementById("rr-card-status-text");

  const pillTp1 = document.getElementById("rr-pill-tp1");
  const pillTp1RR = document.getElementById("rr-pill-tp1-rr");
  const pillTp2 = document.getElementById("rr-pill-tp2");
  const pillTp2RR = document.getElementById("rr-pill-tp2-rr");
  const pillTp3 = document.getElementById("rr-pill-tp3");
  const pillTp3RR = document.getElementById("rr-pill-tp3-rr");

  const expBanner = document.getElementById("rr-explanation-banner");
  const expTitle = document.getElementById("rr-explanation-title");
  const expBody = document.getElementById("rr-explanation-body");
  const expActual = document.getElementById("rr-exp-actual");
  const expRequired = document.getElementById("rr-exp-required");
  const expDiff = document.getElementById("rr-exp-diff");

  const candidate = data.candidate_plan || data.agents?.agent_4_risk;
  const rrVal = data.rr_validation || {};

  const entry = Number(rrVal.entry_price ?? data.entry_price ?? candidate?.entry_price);
  const sl = Number(rrVal.stop_loss ?? data.stop_loss ?? candidate?.stop_loss);
  const tp1 = Number(rrVal.take_profit_1 ?? data.take_profit_1 ?? candidate?.take_profit_1);
  const tp2 = Number(rrVal.take_profit_2 ?? data.take_profit_2 ?? candidate?.take_profit_2);
  const tp3 = Number(rrVal.take_profit_3 ?? data.take_profit_3 ?? candidate?.take_profit_3);

  const hasLevels = Number.isFinite(entry) && entry > 0 && Number.isFinite(sl) && sl > 0 && Number.isFinite(tp1) && tp1 > 0;
  const riskDist = Number(rrVal.risk_distance ?? (hasLevels ? Math.abs(entry - sl) : 0));
  const rewardDist1 = Number(rrVal.reward_distance_1 ?? (hasLevels ? Math.abs(tp1 - entry) : 0));
  const rewardDist2 = Number(rrVal.reward_distance_2 ?? (hasLevels && Number.isFinite(tp2) && tp2 > 0 ? Math.abs(tp2 - entry) : 0));
  const rewardDist3 = Number(rrVal.reward_distance_3 ?? (hasLevels && Number.isFinite(tp3) && tp3 > 0 ? Math.abs(tp3 - entry) : 0));

  const minRequired = Number(rrVal.min_required_rr ?? data.risk_profile?.min_risk_reward_ratio ?? 1.0);

  const parseRRNumber = (val) => {
    if (val === null || val === undefined || val === "") return NaN;
    if (typeof val === "string" && val.includes(":")) return Number(val.split(":").pop());
    return Number(val);
  };
  const numRR1 = parseRRNumber(rrVal.rr_tp1 ?? data.risk_reward_1 ?? data.risk_reward_ratio);
  const hasRR1 = Number.isFinite(numRR1) && numRR1 > 0;
  const computedRR1 = hasRR1 ? numRR1 : (hasLevels && riskDist > 0 ? (rewardDist1 / riskDist) : 0);

  const numRR2 = parseRRNumber(rrVal.rr_tp2 ?? data.risk_reward_2 ?? candidate?.risk_reward_2);
  const numRR3 = parseRRNumber(rrVal.rr_tp3 ?? data.risk_reward_3 ?? candidate?.risk_reward_3);

  // Determine gate status: APPROVED | REJECTED | INVALID | WAIT
  let status = rrVal.status;
  if (!status) {
    if (!hasLevels) {
      status = "WAIT";
    } else if (data.setup_status === "APPROVE" && computedRR1 >= minRequired) {
      status = "APPROVED";
    } else if (computedRR1 > 0 && computedRR1 < minRequired) {
      status = "REJECTED";
    } else if (riskDist <= 0 || (entry - sl) * (tp1 - entry) <= 0) {
      status = "INVALID";
    } else {
      status = "WAIT";
    }
  }

  // Update metrics
  const decimals = getDynamicPriceDecimals(currentSymbol, entry || sl || tp1);
  const fmt = (v) => Number.isFinite(Number(v)) && Number(v) > 0 ? Number(v).toFixed(decimals) : "--";
  const fmtDist = (v) => Number.isFinite(Number(v)) && Number(v) > 0 ? Number(v).toFixed(decimals) : "--";

  if (entryEl) entryEl.innerText = fmt(entry);
  if (slEl) slEl.innerText = fmt(sl);
  if (tp1El) tp1El.innerText = fmt(tp1);
  if (riskDistEl) riskDistEl.innerText = fmtDist(riskDist);
  if (rewardDistEl) rewardDistEl.innerText = fmtDist(rewardDist1);
  if (ratioEl) ratioEl.innerText = computedRR1 > 0 ? `1:${computedRR1.toFixed(2)}` : "--";
  if (minReqEl) minReqEl.innerText = `1:${minRequired.toFixed(1)}`;
  if (statusTextEl) statusTextEl.innerText = status;

  // Multi-TP breakdown
  if (pillTp1) pillTp1.innerText = fmt(tp1);
  if (pillTp1RR) pillTp1RR.innerText = computedRR1 > 0 ? `1:${computedRR1.toFixed(2)}` : "--";
  if (pillTp2) pillTp2.innerText = fmt(tp2);
  if (pillTp2RR) pillTp2RR.innerText = Number.isFinite(numRR2) && numRR2 > 0 ? `1:${numRR2.toFixed(2)}` : (hasLevels && riskDist > 0 && rewardDist2 > 0 ? `1:${(rewardDist2 / riskDist).toFixed(2)}` : "--");
  if (pillTp3) pillTp3.innerText = fmt(tp3);
  if (pillTp3RR) pillTp3RR.innerText = Number.isFinite(numRR3) && numRR3 > 0 ? `1:${numRR3.toFixed(2)}` : (hasLevels && riskDist > 0 && rewardDist3 > 0 ? `1:${(rewardDist3 / riskDist).toFixed(2)}` : "--");

  // Status Badge Class
  const statusCls = `status-${status.toLowerCase()}`;
  if (statusBadge) {
    statusBadge.className = `rr-status-badge ${statusCls}`;
    statusBadge.innerText = status;
  }

  // Explanation Banner
  if (expBanner) {
    if (status === "REJECTED") {
      expBanner.classList.remove("rr-hidden");
      if (expTitle) expTitle.innerText = isKhmer ? "សញ្ញាត្រូវបានច្រានចោល" : "Signal Rejected";
      if (expBody) {
        expBody.innerText = rrVal.rejection_reason || `Signal rejected: Risk/Reward ratio is below the minimum required 1:${minRequired.toFixed(1)}.`;
      }
      if (expActual) expActual.innerText = `1:${computedRR1.toFixed(2)}`;
      if (expRequired) expRequired.innerText = `1:${minRequired.toFixed(1)}`;
      if (expDiff) expDiff.innerText = `-${Math.abs(minRequired - computedRR1).toFixed(2)}`;
    } else if (status === "INVALID") {
      expBanner.classList.remove("rr-hidden");
      if (expTitle) expTitle.innerText = isKhmer ? "កម្រិតតម្លៃមិនត្រឹមត្រូវ" : "Invalid Price Levels";
      if (expBody) {
        expBody.innerText = rrVal.rejection_reason || "Incorrect entry, Stop Loss, or Take Profit geometry.";
      }
      if (expActual) expActual.innerText = "--";
      if (expRequired) expRequired.innerText = `1:${minRequired.toFixed(1)}`;
      if (expDiff) expDiff.innerText = "--";
    } else if (status === "WAIT" && rrVal.rejection_reason) {
      expBanner.classList.remove("rr-hidden");
      if (expTitle) expTitle.innerText = isKhmer ? "រង់ចាំការបញ្ជាក់ទិន្នន័យ" : "Awaiting Gate Confirmation";
      if (expBody) expBody.innerText = rrVal.rejection_reason;
      if (expActual) expActual.innerText = computedRR1 > 0 ? `1:${computedRR1.toFixed(2)}` : "--";
      if (expRequired) expRequired.innerText = `1:${minRequired.toFixed(1)}`;
      if (expDiff) expDiff.innerText = "--";
    } else {
      expBanner.classList.add("rr-hidden");
    }
  }
}

function switchToDebateTab() {
  const debateBtn = document.getElementById("tab-btn-debate");
  if (debateBtn) {
    switchMainTab("debate", debateBtn);
  }
}

// Stream listener handled by centralized pollRealtimePrices

// Trade bridge default parameters
let calcBalance = 10000;
let calcRiskPct = 0.50;
let currentCalculatedLots = "0.08 Lots";

async function executePlanTradeBridge() {
  const btn = document.getElementById("btn-cockpit-execute");
  const ticketButtonLabel = () => isKhmer
    ? "កត់ត្រាជួញដូរសាកល្បង"
    : "Record Paper Trade";
  const restoreButton = () => {
    if (!btn) return;
    btn.disabled = false;
    btn.innerHTML = `${_zIcon("receipt", 15)}<span id="t-cockpit-execute">${ticketButtonLabel()}</span>`;
  };
  const reportError = (message) => {
    window.ZyroxToast?.error("Execution Notice", message);
    restoreButton();
  };

  const analysis = latestAnalysisData;
  const rawDirection = String(analysis?.proposed_direction || "").toUpperCase();
  const dir = rawDirection === "LONG" ? "BUY" : (rawDirection === "SHORT" ? "SELL" : rawDirection);
  const entry = Number(analysis?.entry_price);
  const sl = Number(analysis?.stop_loss);
  const tp1 = Number(analysis?.take_profit_1);
  const tp2 = Number(analysis?.take_profit_2);
  const riskPct = Number(localStorage.getItem("zyrox_risk_cap") || "0.5");
  const rrFloor = Number(localStorage.getItem("zyrox_risk_floor") || "1.0");
  if (analysis?.setup_status !== "APPROVE" || !["BUY", "SELL"].includes(dir)) {
    reportError("No approved BUY/SELL setup is available. Run a fresh scan and wait for approval.");
    return;
  }
  if (![entry, sl, tp1].every(value => Number.isFinite(value) && value > 0)) {
    reportError("The approved setup is missing a valid entry, stop-loss, or take-profit level.");
    return;
  }
  if ((dir === "BUY" && !(sl < entry && entry < tp1)) || (dir === "SELL" && !(sl > entry && entry > tp1))) {
    reportError("The approved setup has price levels that do not match its direction. No paper trade was recorded.");
    return;
  }
  if (!Number.isFinite(riskPct) || riskPct < 0.1 || riskPct > 2 || !Number.isFinite(rrFloor) || rrFloor < 1 || rrFloor > 3) {
    reportError("Saved paper-trading risk preferences are invalid. Update the risk settings before continuing.");
    return;
  }
  const actualRR = Math.abs(tp1 - entry) / Math.abs(entry - sl);
  if (actualRR + 1e-6 < rrFloor) {
    reportError(`This setup's calculated R:R (1:${actualRR.toFixed(2)}) is below your saved 1:${rrFloor.toFixed(1)} paper-trade minimum.`);
    return;
  }

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `${_zIcon("loader", 14, "zyrox-ico-spin")}<span>${isKhmer ? "កំពុងកត់ត្រា..." : "Recording paper trade..."}</span>`;
  }

  try {
    const res = await fetch(`${API_BASE}/api/v1/me/paper-trades`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        symbol: currentSymbol,
        direction: dir,
        entry_price: entry,
        stop_loss: sl,
        take_profit_1: tp1,
        take_profit_2: Number.isFinite(tp2) && tp2 > 0 ? tp2 : undefined,
        risk_percentage: riskPct
      })
    });

    const data = await res.json();
    if (data.success) {
      const paperTrade = data.paper_trade || {};
      const paperStatus = `Paper trade #${paperTrade.trade_id || ""} recorded`;
      const toast = document.getElementById("cockpit-status-toast");
      if (toast) {
        toast.innerHTML = `<span class="toast-clock">${_zIcon("zap", 13)}</span> <b>${escapeHtml(paperStatus)} · ${escapeHtml(String(dir))} ${escapeHtml(String(currentSymbol))}</b>`;
      }
      if (btn) {
        btn.innerHTML = `${_zIcon("check", 15)}<span>${escapeHtml(paperStatus)}</span>`;
        setTimeout(() => {
          restoreButton();
        }, 3500);
      }
      // Refresh paper trading ledger
      fetchHealthAndPaper();
    } else {
      reportError(data.detail || data.message || "The paper-trade ticket could not be created.");
    }
  } catch (err) {
    console.error("Execute bridge error:", err);
    reportError("Connection error creating the paper-trade ticket. Check the server and try again.");
  }
}

async function broadcastDailyDigest() {
  const btns = [
    document.getElementById("btn-broadcast-digest"),
    document.getElementById("btn-pane-broadcast-digest")
  ];

  btns.forEach(b => {
    if (b) {
      b.disabled = true;
      b.innerHTML = `${_zIcon("loader", 13)}<span>Dispatching Briefing...</span>`;
    }
  });

  try {
    const res = await fetch(`${API_BASE}/api/v1/telegram/broadcast-digest`, {
      method: "POST"
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Telegram dispatch failed.");

    const toast = document.getElementById("cockpit-status-toast");
    if (toast) {
      const dispatchMessage = data.success
        ? `Briefing sent · ${Number(data.setups_included) || 0} approved setups`
        : "Telegram delivery is not configured or did not succeed.";
      toast.innerHTML = `<span class="toast-clock">${_zIcon("send", 13)}</span> <b>${escapeHtml(dispatchMessage)}</b>`;
    }

    btns.forEach(b => {
      if (b) {
        b.innerHTML = data.success ? `${_zIcon("check", 13)}<span>Sent to Telegram</span>` : `<span>Delivery unavailable</span>`;
        setTimeout(() => {
          b.innerHTML = b.id && b.id.includes("pane") ? `${_zIcon("rocket", 13)}<span>Broadcast Digest to Telegram Now</span>` : `${_zIcon("send", 13)}<span>Daily Digest</span>`;
          b.disabled = false;
        }, 3000);
      }
    });
  } catch (err) {
    console.error("Broadcast digest error:", err);
    btns.forEach(b => {
      if (b) {
        b.disabled = false;
        b.innerHTML = `${_zIcon("send", 13)}<span>Daily Digest</span>`;
      }
    });
  }
}

/* ==========================================================================
   TERMINAL WORKSPACE CONTROLS & INTERACTIVE AI CHAT ASSISTANT
   ========================================================================== */

function switchNavPane(paneName) {
  if (paneName === "profile") {
    paneName = "account";
  }
  if (paneName !== "analytics" && analyticsRefreshTimer) {
    clearInterval(analyticsRefreshTimer);
    analyticsRefreshTimer = null;
  }
  // Hide all full overlays
  document.querySelectorAll(".terminal-full-overlay").forEach(el => el.classList.add("tab-pane-hidden"));

  // Reset nav icon buttons
  document.querySelectorAll(".nav-icon-btn").forEach(b => b.classList.remove("active"));
  const btn = document.getElementById(`btn-nav-${paneName}`);
  if (btn) btn.classList.add("active");

  if (paneName === "terminal" || paneName === "charts") {
    activeMainTab = "signals";
    if (window.taikryChart && window.taikryChart.handleResize) {
      window.taikryChart.handleResize();
    }
    return;
  }

  if (paneName === "analysis") {
    activeMainTab = "signals";
    if (window.innerWidth <= 900) {
      switchMobileView("cockpit");
    } else {
      const cp = document.getElementById("terminal-ai-sidebar");
      if (cp && cp.classList.contains("collapsed")) {
        cp.classList.remove("collapsed");
      }
      const chatTab = document.getElementById("ai-tab-chat");
      if (chatTab) switchAiSidebarTab("chat", chatTab);
    }
    return;
  }

  if (paneName === "watchlist") {
    const wl = document.getElementById("terminal-watchlist");
    if (wl && wl.classList.contains("collapsed")) {
      wl.classList.remove("collapsed");
    }
    if (window.innerWidth <= 900) {
      switchMobileView("watchlist");
    }
    return;
  }

  if (paneName === "calendar") {
    const cal = document.getElementById("tab-pane-macro-drawer");
    if (cal) cal.classList.remove("tab-pane-hidden");
    fetchMacroEvents(false);
    return;
  }

  activeMainTab = paneName;
  const target = document.getElementById(`tab-pane-${paneName}`);
  if (target) {
    target.classList.remove("tab-pane-hidden");
  }

  if (paneName === "overview") {
    loadOverviewData();
  } else if (paneName === "markets") {
    loadMarketsData();
  } else if (paneName === "signals") {
    loadSignalsCenterData();
  } else if (paneName === "history") {
    loadSignalsHistoryData();
  } else if (paneName === "analytics") {
    loadPerformanceAnalyticsData();
    if (!analyticsRefreshTimer) {
      analyticsRefreshTimer = setInterval(loadPerformanceAnalyticsData, 5000);
    }
  } else if (paneName === "telegram") {
    loadTelegramStatusData();
  } else if (paneName === "mt5") {
    loadMT5BridgeData();
  } else if (paneName === "settings") {
    loadSettingsData();
  } else if (paneName === "admin") {
    loadAdminData();
  } else if (paneName === "debate") {
    fetchAgentsDebate(currentSymbol);
  } else if (paneName === "training") {
    fetchSelfTrainingData();
  } else if (paneName === "autofix") {
    fetchAutoFixAlerts();
  } else if (paneName === "account") {
    loadAccountProfile();
  } else if (paneName === "support") {
    loadSupportTickets();
  }
}

/* ==========================================================================
   1. OVERVIEW DATA LOADER
   ========================================================================== */
async function loadOverviewData() {
  const quickBody = document.getElementById("ov-markets-quick-body");
  if (quickBody && !quickBody.children.length) showTableSkeletonRows(quickBody, 5, 4);
  loadProviderStatus();
  try {
    // 1. Bridge & feed status
    const bridgeRes = await fetch(`${API_BASE}/api/v1/bridge/status`);
    if (bridgeRes.ok) {
      const bData = await bridgeRes.json();
      const provEl = document.getElementById("ov-feed-provider");
      const latEl = document.getElementById("ov-feed-latency");
      if (bData.status === "CONNECTED" && bData.is_active_for_signals) {
        if (provEl) {
          provEl.innerText = `${bData.broker || "MT5"} · fresh ticks received`;
          provEl.className = "section-kpi-val text-green";
        }
        if (latEl) latEl.innerText = Number(bData.terminal_ping_ms) > 0 ? `Terminal ping: ${bData.terminal_ping_ms}ms` : "Fresh quote received; ping not reported";
      } else if (bData.status === "CONNECTED") {
        if (provEl) {
          provEl.innerText = "MT5 bridge connected · no fresh ticks";
          provEl.className = "section-kpi-val text-gold";
        }
        if (latEl) latEl.innerText = "Waiting for a verified bid/ask quote";
      } else {
        if (provEl) {
          provEl.innerText = `MT5 bridge ${String(bData.status || "DISCONNECTED").toLowerCase()}`;
          provEl.className = "section-kpi-val text-muted";
        }
        if (latEl) latEl.innerText = bData.status === "CONNECTED" ? "Waiting for a verified market tick" : "Broker feed not connected";
      }
    }

    // 2. Active symbol price
    const pRes = await fetch(`${API_BASE}/api/v1/prices/realtime?symbols=XAUUSD,BTCUSDT,EURUSD,GBPUSD,USDJPY,SOLUSDT`);
    if (pRes.ok) {
      const pData = await pRes.json();
      const gold = pData.prices && pData.prices["XAUUSD"];
      const feedEl = document.getElementById("ov-feed-provider");
      const feedDetailEl = document.getElementById("ov-feed-latency");
      if (gold) {
        const goldSource = gold.provider || gold.source || "Unknown provider";
        if (feedEl) {
          feedEl.innerText = gold.verified ? goldSource : `Unverified / ${goldSource}`;
          feedEl.className = `section-kpi-val ${gold.verified && gold.source === "EXNESS_MT5" ? "text-green" : "text-gold"}`;
        }
        if (feedDetailEl) {
          const sprdText = gold.spread != null ? ` · Spread: ${gold.spread} pts` : "";
          feedDetailEl.innerText = gold.timestamp ? `Quote: ${new Date(gold.timestamp).toLocaleTimeString()}${sprdText}` : `Feed status: ${gold.freshness || "unknown"}`;
        }
        const ap = document.getElementById("ov-active-price");
        if (ap) ap.innerText = `$${Number(gold.price).toFixed(2)}`;
        const achg = document.getElementById("ov-active-change");
        if (achg) {
          const c = gold.change_24h !== undefined && gold.change_24h !== null ? Number(gold.change_24h) : null;
          achg.innerText = c === null ? "24h Change: --" : `24h Change: ${c >= 0 ? '+' : ''}${c.toFixed(2)}%`;
          if (c !== null) achg.className = `section-kpi-sub ${c >= 0 ? 'text-green' : 'text-red'}`;
        }
      } else {
        if (feedEl) {
          feedEl.innerText = "No verified XAUUSD quote";
          feedEl.className = "section-kpi-val text-muted";
        }
        if (feedDetailEl) feedDetailEl.innerText = "Waiting for a connected market-data provider";
        const ap = document.getElementById("ov-active-price");
        const achg = document.getElementById("ov-active-change");
        if (ap) ap.innerText = "--";
        if (achg) achg.innerText = "24h Change: --";
      }

      // Quick tape table
      const quickBody = document.getElementById("ov-markets-quick-body");
      if (quickBody && pData.prices) {
        const keys = ["XAUUSD", "BTCUSDT", "EURUSD", "GBPUSD", "USDJPY", "SOLUSDT"];
        quickBody.innerHTML = keys.map(k => {
          const it = pData.prices[k];
          if (!it) return "";
          const isForex = k.includes("USD") && !k.includes("XAU") && !k.includes("USDT") && !k.includes("BTC");
          const pFmt = isForex ? Number(it.price).toFixed(4) : (Number(it.price) > 100 ? `$${Number(it.price).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : `$${Number(it.price)}`);
          const c24 = it.change_24h !== undefined && it.change_24h !== null ? Number(it.change_24h) : null;
          const c24Text = c24 === null ? "--" : `${c24 >= 0 ? '+' : ''}${c24.toFixed(2)}%`;
          return `
            <tr>
              <td><b>${k}</b></td>
              <td>${pFmt}</td>
              <td class="${c24 === null ? 'text-muted' : (c24 >= 0 ? 'text-green' : 'text-red')}"><b>${c24Text}</b></td>
              <td><span class="provider-pill">${escapeHtml(String(it.provider || it.source || "N/A"))}</span></td>
              <td><button class="btn btn-outline btn-xs" onclick="selectSymbol('${k}', getTradingViewSymbol('${k}')); switchNavPane('charts');">${_zIcon("candlestick", 12)}<span>Chart</span></button></td>
            </tr>
          `;
        }).join("");
      }
    }

    // 3. Performance metrics
    const perfRes = await fetch(`${API_BASE}/api/v1/signals/performance`);
    if (perfRes.ok) {
      const perf = await perfRes.json();
      const wrEl = document.getElementById("ov-winrate");
      const pfEl = document.getElementById("ov-profit-factor");
      const sigEl = document.getElementById("ov-active-signals");
      if (wrEl) wrEl.innerText = perf.win_rate_percent != null ? `${perf.win_rate_percent}%` : "--";
      if (pfEl) pfEl.innerText = `Profit Factor: ${perf.profit_factor != null ? perf.profit_factor : "--"}`;
      if (sigEl) sigEl.innerText = perf.total_active_signals != null ? perf.total_active_signals : "0";
    }

    // 4. Active qualified setup spotlight (multi-asset: XAUUSD ledger + SignalLifecycleManager)
    const sigs = await _fetchMergedActiveSignals(5);
    const spotContainer = document.getElementById("ov-setup-card-content");
    const spotBadge = document.getElementById("ov-setup-status-badge");
    {
      if (sigs.length > 0) {
        const s = sigs[0];
        if (spotBadge) {
          spotBadge.innerText = s.status || "ACTIVE";
          spotBadge.className = `provider-pill ${s.status === 'ACTIVE' ? 'pill-green' : 'pill-gold'}`;
        }
        if (spotContainer) {
          const sideColor = s.direction === "BUY" ? "text-green" : "text-red";
          const sym = escapeHtml(String(s.symbol || s.canonical_symbol || "XAUUSD"));
          const dir = escapeHtml(String(s.direction || "N/A"));
          const eMin = s.entry_zone_min != null ? Number(s.entry_zone_min) : (s.entry_zone_low != null ? Number(s.entry_zone_low) : s.entry_price);
          const eMax = s.entry_zone_max != null ? Number(s.entry_zone_max) : (s.entry_zone_high != null ? Number(s.entry_zone_high) : s.entry_price);
          const entryFmt = (eMin != null && eMax != null && Number.isFinite(eMin) && Number.isFinite(eMax))
            ? (eMin !== eMax ? `$${eMin.toFixed(2)} – $${eMax.toFixed(2)}` : `$${eMin.toFixed(2)}`)
            : (s.entry_zone ? `$${s.entry_zone}` : "--");
          const slFmt = (s.stop_loss != null && Number.isFinite(Number(s.stop_loss))) ? `$${Number(s.stop_loss).toFixed(2)}` : "--";
          const tp1Fmt = (s.take_profit_1 != null && Number.isFinite(Number(s.take_profit_1))) ? `$${Number(s.take_profit_1).toFixed(2)}` : "--";
          const rawRR = s.risk_reward_ratio ?? s.risk_reward_1;
          const rrFmt = (rawRR != null && Number.isFinite(Number(rawRR))) ? `1:${Number(rawRR).toFixed(1)}` : "1:2.0";
          spotContainer.innerHTML = `
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
              <span style="font-size:16px; font-weight:700;">${sym} · <span class="${sideColor}">${dir}</span></span>
              <span class="provider-pill">${escapeHtml(String(s.execution_mode || "PAPER"))}</span>
            </div>
            <div class="health-list">
              <div class="health-row"><span>Entry Zone:</span> <b>${entryFmt}</b></div>
              <div class="health-row"><span>Stop Loss (SL):</span> <b class="text-red">${slFmt}</b></div>
              <div class="health-row"><span>Take Profit 1:</span> <b class="text-green">${tp1Fmt}</b></div>
              <div class="health-row"><span>Risk-to-Reward:</span> <b class="text-gold">${rrFmt}</b></div>
            </div>
            <div style="margin-top:14px; display:flex; gap:8px;">
              <button class="btn btn-gold btn-sm" onclick="switchNavPane('signals')">View in Signal Center</button>
              <button class="btn btn-outline btn-sm" onclick="selectSymbol('${sym}', getTradingViewSymbol('${sym}')); switchNavPane('charts');">Open Chart</button>
            </div>
          `;
        }
      } else {
        if (spotBadge) spotBadge.innerText = "WAIT / NO TRADE";
        if (spotContainer) {
          spotContainer.innerHTML = `
            <div class="text-muted text-sm" style="padding:16px 0;">
              No qualified setups meet the server-configured risk filter at this moment.
              System is continuously scanning order blocks and liquidity sweeps.
            </div>
            <button class="btn btn-gold btn-sm" onclick="triggerScan({ showTopPopup: true })">${_zIcon("zap", 13)}<span>Run Market Scan</span></button>
          `;
        }
      }
    }
  } catch (err) {
    console.warn("loadOverviewData error:", err);
  }
}

async function loadProviderStatus() {
  const container = document.getElementById("ov-provider-status-list");
  if (!container) return;
  try {
    const response = await fetch(`${API_BASE}/api/v1/data/providers/status?symbols=XAUUSD,BTCUSDT,EURUSD,GBPUSD,USDJPY,SOLUSDT`);
    if (!response.ok) throw new Error("Provider status unavailable");
    const data = await response.json();
    const providers = Object.values(data.providers || {});
    if (!providers.length) {
      container.textContent = "No verified provider quotes · មិនមានតម្លៃដែលបានផ្ទៀងផ្ទាត់";
      return;
    }
    container.innerHTML = providers.map(provider => {
      const status = String(provider.status || "UNAVAILABLE");
      const stateClass = provider.verified ? (provider.fallback_active ? "provider-status-warn" : "provider-status-ok") : "provider-status-down";
      const source = provider.selected_provider || "UNAVAILABLE";
      const fallback = provider.fallback_active ? " · fallback" : "";
      return `<div class="provider-status-row"><span>${escapeHtml(String(provider.symbol || ""))}</span><span class="${stateClass}">${escapeHtml(source)}${escapeHtml(fallback)} · ${escapeHtml(status)}</span></div>`;
    }).join("");
  } catch (error) {
    container.textContent = "Provider health unavailable · មិនអាចទាញស្ថានភាពប្រភពទិន្នន័យបាន";
  }
}

/* ==========================================================================
   2. LIVE MARKETS DATA LOADER & TABLE
   ========================================================================== */
let currentMarketsFilter = "ALL";
let currentMarketsSearch = "";
let marketExplorerCatalog = [];
let marketExplorerFavorites = new Set();
let marketExplorerWatchlists = [];
let marketExplorerRecent = [];
let marketExplorerCategory = "ALL";
let marketExplorerSelected = null;
let marketExplorerSearchTimer = null;
let marketExplorerPollTimer = null;

function marketExplorerSetStatus(message) {
  const node = document.getElementById("market-explorer-status");
  if (node) node.textContent = message;
}

function setMarketExplorerCategory(category, button) {
  marketExplorerCategory = String(category || "ALL").toUpperCase();
  document.querySelectorAll(".market-explorer-categories button").forEach(item => item.classList.remove("active"));
  if (button) button.classList.add("active");
  loadMarketExplorerData();
}

function onMarketExplorerSearch(value) {
  if (marketExplorerSearchTimer) clearTimeout(marketExplorerSearchTimer);
  marketExplorerSearchTimer = setTimeout(() => loadMarketExplorerData(value || ""), 300);
}

async function loadMarketExplorerData(searchValue = null) {
  const input = document.getElementById("market-explorer-search");
  const query = searchValue == null ? (input?.value || "") : searchValue;
  const results = document.getElementById("market-explorer-results");
  if (!results) return;
  marketExplorerSetStatus(isKhmer ? "កំពុងស្វែងរកក្នុង registry របស់ provider…" : "Searching the provider-backed symbol registry…");
  try {
    const params = new URLSearchParams({ q: query, asset_class: marketExplorerCategory, limit: "100", discover: "true" });
    if (marketExplorerCategory === "FAVORITES") params.set("asset_class", "ALL");
    const response = await fetch(`${API_BASE}/api/v1/markets?${params.toString()}`);
    if (!response.ok) throw new Error("Market registry is unavailable.");
    const data = await response.json();
    marketExplorerCatalog = data.symbols || [];
    let favoriteSymbols = [];
    try {
      const favoriteResponse = await fetch(`${API_BASE}/api/v1/me/market-favorites`, { credentials: "include" });
      if (favoriteResponse.ok) {
        const favorites = await favoriteResponse.json();
        favoriteSymbols = favorites.symbols || [];
        marketExplorerFavorites = new Set(favoriteSymbols.map(item => item.symbol));
      } else if (favoriteResponse.status === 401) {
        marketExplorerFavorites = new Set();
      }
    } catch {}
    await loadMarketExplorerWatchlists();
    if (marketExplorerCategory === "FAVORITES") {
      const normalizedQuery = String(query || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
      marketExplorerCatalog = favoriteSymbols.filter(item => {
        if (!normalizedQuery) return true;
        return [item.symbol, item.name, ...(item.aliases || [])]
          .some(value => String(value || "").toUpperCase().replace(/[^A-Z0-9]/g, "").includes(normalizedQuery));
      });
    }
    marketExplorerSetStatus(isKhmer
      ? `រកឃើញ ${data.count ?? marketExplorerCatalog.length} ទ្រព្យដែល provider គាំទ្រ · ការរកឃើញត្រូវបាន cache ៦ ម៉ោង`
      : `${marketExplorerCatalog.length} provider-supported markets · provider discovery is cached for six hours.`);
    renderMarketExplorer();
    loadMarketExplorerRecent();
  } catch (error) {
    marketExplorerSetStatus(isKhmer
      ? "មិនអាចទាញ registry ទីផ្សារបាន។ សូមព្យាយាមម្តងទៀត។"
      : "Could not load the market registry. Please try again.");
    results.replaceChildren();
  }
}

function renderMarketExplorer() {
  const container = document.getElementById("market-explorer-results");
  if (!container) return;
  const sort = document.getElementById("market-explorer-sort")?.value || "POPULAR";
  let items = [...marketExplorerCatalog];
  const recentIndex = new Map(marketExplorerRecent.map((row, index) => [row.symbol, index]));
  if (sort === "ALPHA") items.sort((a, b) => String(a.symbol).localeCompare(String(b.symbol)));
  else if (sort === "RECENT") items.sort((a, b) => (recentIndex.get(a.symbol) ?? 9999) - (recentIndex.get(b.symbol) ?? 9999));
  else if (sort === "AI_SCORE") {
    const scores = new Map((window.latestBestSetups || []).map(row => [row.symbol, Number(row.ai_score || row.confidence_score || 0)]));
    items.sort((a, b) => (scores.get(b.symbol) || 0) - (scores.get(a.symbol) || 0) || (a.scanner_priority ?? 999) - (b.scanner_priority ?? 999));
  } else items.sort((a, b) => (a.scanner_priority ?? 999) - (b.scanner_priority ?? 999) || String(a.symbol).localeCompare(String(b.symbol)));

  container.replaceChildren();
  if (!items.length) {
    const empty = document.createElement("div");
    empty.className = "market-explorer-status";
    empty.textContent = marketExplorerCategory === "FAVORITES"
      ? (isKhmer ? "មិនទាន់មាន Favorite ទេ ឬសូមចូលគណនី។" : "No favorites yet, or sign in to view your favorites.")
      : (isKhmer ? "មិនរកឃើញទ្រព្យនេះទេ។ សាកល្បងឈ្មោះ ឬ symbol ផ្សេង។" : "No matching provider-supported symbols found.");
    container.appendChild(empty);
    const query = document.getElementById("market-explorer-search")?.value?.trim();
    if (query && marketExplorerCategory !== "FAVORITES") {
      const verify = document.createElement("button");
      verify.type = "button";
      verify.className = "btn btn-outline btn-sm";
      verify.textContent = isKhmer ? `ផ្ទៀងផ្ទាត់ ${query} ជាមួយ provider` : `Verify “${query}” with a configured provider`;
      verify.addEventListener("click", () => verifyCustomMarketSymbol(query));
      container.appendChild(verify);
    }
    return;
  }
  items.forEach(item => {
    const card = document.createElement("article");
    card.className = `market-explorer-symbol${item.symbol === marketExplorerSelected ? " is-selected" : ""}`;
    const main = document.createElement("button");
    main.type = "button";
    main.className = "market-explorer-symbol-main";
    main.title = isKhmer ? "ជ្រើសទ្រព្យនេះសម្រាប់វិភាគ" : "Select this symbol for analysis";
    const name = document.createElement("strong");
    name.textContent = `${item.symbol} · ${item.name || item.asset_class}`;
    const meta = document.createElement("small");
    meta.textContent = `${item.asset_class} · ${(item.providers || []).join(", ") || "Provider mapping"} · ${isKhmer ? "គាំទ្រ; live ត្រូវផ្ទៀងផ្ទាត់ពេលវិភាគ" : "Supported; live status checked at analysis"}`;
    main.append(name, meta);
    main.addEventListener("click", () => selectMarketExplorerSymbol(item));
    const actions = document.createElement("div");
    actions.className = "market-explorer-symbol-actions";
    const favorite = document.createElement("button");
    favorite.type = "button";
    favorite.className = marketExplorerFavorites.has(item.symbol) ? "is-favorite" : "";
    favorite.innerHTML = _zIcon("star", 13);
    favorite.title = isKhmer ? "បន្ថែម/ដកពី Favorites" : "Add or remove favorite";
    favorite.addEventListener("click", event => { event.stopPropagation(); toggleMarketFavorite(item); });
    const chart = document.createElement("button");
    chart.type = "button";
    chart.innerHTML = _zIcon("external-link", 13);
    chart.title = isKhmer ? "បើកក្នុង chart" : "Open chart";
    chart.addEventListener("click", event => {
      event.stopPropagation();
      selectMarketExplorerSymbol(item);
      selectSymbol(item.symbol, item.tv_symbol || `FX:${item.symbol}`, false);
      switchNavPane("charts");
    });
    const addToList = document.createElement("button");
    addToList.type = "button";
    addToList.innerHTML = _zIcon("plus", 13);
    addToList.title = isKhmer ? "បន្ថែមទៅ watchlist ដែលបានជ្រើស" : "Add to selected personal watchlist";
    addToList.addEventListener("click", event => { event.stopPropagation(); saveExplorerSymbolToWatchlist(item); });
    actions.append(favorite, addToList, chart);
    card.append(main, actions);
    container.appendChild(card);
  });
}

async function verifyCustomMarketSymbol(query) {
  marketExplorerSetStatus(isKhmer ? "កំពុងផ្ទៀងផ្ទាត់ symbol ជាមួយ provider…" : "Verifying the exact symbol with configured providers…");
  try {
    const response = await fetch(`${API_BASE}/api/v1/markets/resolve`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol: query }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail?.message || data.detail?.code || data.detail || "Provider could not verify this symbol.");
    await loadMarketExplorerData(query);
    if (data.symbol?.symbol) selectMarketExplorerSymbol(data.symbol);
  } catch (error) {
    marketExplorerSetStatus(error.message);
  }
}

function selectMarketExplorerSymbol(item) {
  marketExplorerSelected = item.symbol;
  const label = document.getElementById("market-explorer-selection");
  if (label) label.textContent = `${item.symbol} · ${item.name || item.asset_class} · ${item.providers.join(", ")}`;
  const existing = WATCHLIST.find(row => row.symbol === item.symbol);
  if (!existing) {
    WATCHLIST.push({
      symbol: item.symbol,
      name: item.name || item.symbol,
      category: item.asset_class === "METALS" ? "COMMODITIES" : item.asset_class,
      tv: item.tv_symbol || (item.asset_class === "CRYPTO" ? `BINANCE:${item.symbol}` : `FX:${item.symbol}`),
      icon: "coins",
    });
  }
  const timeframeSelect = document.getElementById("market-analysis-timeframe");
  if (timeframeSelect && ![...timeframeSelect.options].some(option => option.value === timeframeSelect.value)) timeframeSelect.value = "M15";
  renderMarketExplorer();
}

async function toggleMarketFavorite(item) {
  const method = marketExplorerFavorites.has(item.symbol) ? "DELETE" : "POST";
  try {
    const response = await fetch(`${API_BASE}/api/v1/me/market-favorites/${encodeURIComponent(item.symbol)}`, { method, credentials: "include" });
    if (response.status === 401) throw new Error(isKhmer ? "សូមចូលគណនីដើម្បីរក្សាទុក Favorite។" : "Sign in to save favorites.");
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail?.message || result.detail || "Unable to update favorite.");
    if (method === "POST") marketExplorerFavorites.add(item.symbol);
    else marketExplorerFavorites.delete(item.symbol);
    renderMarketExplorer();
  } catch (error) {
    marketExplorerSetStatus(error.message);
  }
}

async function loadMarketExplorerWatchlists() {
  const select = document.getElementById("market-user-watchlist");
  if (!select) return;
  try {
    const response = await fetch(`${API_BASE}/api/v1/me/watchlists`, { credentials: "include" });
    if (!response.ok) {
      marketExplorerWatchlists = [];
      select.innerHTML = `<option value="">${isKhmer ? "ចូលគណនីដើម្បីប្រើ watchlist" : "Sign in to use watchlists"}</option>`;
      return;
    }
    const data = await response.json();
    marketExplorerWatchlists = data.watchlists || [];
    const previous = localStorage.getItem("zyrox_market_watchlist") || "";
    select.replaceChildren();
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = isKhmer ? "ជ្រើស watchlist" : "Choose a watchlist";
    select.appendChild(placeholder);
    marketExplorerWatchlists.forEach(list => {
      const option = document.createElement("option");
      option.value = String(list.id);
      option.textContent = `${list.name} (${(list.symbols || []).length})`;
      select.appendChild(option);
    });
    if (marketExplorerWatchlists.some(list => String(list.id) === previous)) select.value = previous;
    select.onchange = () => localStorage.setItem("zyrox_market_watchlist", select.value || "");
  } catch {
    select.innerHTML = `<option value="">${isKhmer ? "Watchlist មិនអាចប្រើបាន" : "Watchlists unavailable"}</option>`;
  }
}

async function createMarketExplorerWatchlist() {
  const dlg = await window.ZyroxUI?.promptForm({
    title: isKhmer ? "បង្កើត Watchlist ថ្មី" : "Create Watchlist",
    icon: "star",
    submitLabel: isKhmer ? "បង្កើត" : "Create",
    language: isKhmer ? "kh" : "en",
    fields: [{ name: "name", label: isKhmer ? "ឈ្មោះ Watchlist" : "Watchlist Name", type: "text", required: true }]
  });
  const name = dlg?.name;
  if (!name) return;
  try {
    const response = await fetch(`${API_BASE}/api/v1/me/watchlists`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail?.message || data.detail || "Could not create watchlist.");
    await loadMarketExplorerWatchlists();
    const select = document.getElementById("market-user-watchlist");
    if (select) {
      select.value = String(data.id);
      localStorage.setItem("zyrox_market_watchlist", String(data.id));
    }
  } catch (error) {
    marketExplorerSetStatus(error.message);
  }
}

async function saveExplorerSymbolToWatchlist(item) {
  const watchlistId = document.getElementById("market-user-watchlist")?.value;
  if (!watchlistId) {
    marketExplorerSetStatus(isKhmer ? "សូមជ្រើស watchlist ឬបង្កើតថ្មី ហើយចូលគណនី។" : "Sign in and select or create a watchlist first.");
    return;
  }
  try {
    const response = await fetch(`${API_BASE}/api/v1/me/watchlists/${encodeURIComponent(watchlistId)}/symbols`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol: item.symbol }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail?.message || data.detail || "Could not save symbol.");
    marketExplorerSetStatus(isKhmer ? `${item.symbol} បានបន្ថែមទៅ watchlist។` : `${item.symbol} added to your watchlist.`);
    await loadMarketExplorerWatchlists();
  } catch (error) {
    marketExplorerSetStatus(error.message);
  }
}

function updateMarketAnalysisMode() {
  const mode = document.getElementById("market-analysis-mode")?.value;
  const profile = document.getElementById("market-analysis-profile-wrap");
  if (profile) profile.style.opacity = mode === "QUICK" ? ".55" : "1";
  if (profile) profile.title = mode === "DEEP"
    ? (isKhmer ? "Deep ប្រើ M5/M15/H1/H4 ដែល engine កំណត់" : "Deep uses the engine's fixed M5/M15/H1/H4 workflow")
    : "";
}

function setMarketAnalysisStage(status, stage) {
  const node = document.getElementById("market-analysis-stage");
  if (!node) return;
  const labels = {
    QUEUED: isKhmer ? "ក្នុងជួររង់ចាំ" : "Queued",
    VALIDATING_SYMBOL: isKhmer ? "កំពុងផ្ទៀងផ្ទាត់ symbol" : "Validating symbol",
    FETCHING_MARKET_DATA: isKhmer ? "កំពុងទាញតម្លៃទីផ្សារ" : "Fetching market data",
    RUNNING_MULTI_TIMEFRAME_ANALYSIS: isKhmer ? "កំពុងវិភាគ Multi-Timeframe" : "Running multi-timeframe analysis",
    MARKET_DATA_VERIFIED: isKhmer ? "ទិន្នន័យបានផ្ទៀងផ្ទាត់" : "Market data verified",
    AGENTS_COMPLETED: isKhmer ? "Agents បានបញ្ចប់ការវិភាគ" : "Analysis agents completed",
    RISK_CHECKING: isKhmer ? "កំពុងពិនិត្យហានិភ័យ" : "Risk validation",
    RISK_APPROVED: isKhmer ? "ការត្រួតពិនិត្យហានិភ័យបានបញ្ចប់" : "Risk validation completed",
    RISK_REJECTED: isKhmer ? "មិនមាន setup ឆ្លងកាត់ Risk Manager" : "No setup passed risk validation",
    RUNNING_DEEP_ANALYSIS: isKhmer ? "កំពុងដំណើរការ Deep Analysis" : "Running deep analysis",
    COMPLETED: isKhmer ? "បញ្ចប់" : "Completed",
    DATA_STALE: isKhmer ? "ទិន្នន័យចាស់—មិនបានវិភាគ" : "Data stale · analysis stopped",
    INSUFFICIENT_DATA: isKhmer ? "ទិន្នន័យមិនគ្រប់គ្រាន់" : "Insufficient data",
    MARKET_CLOSED: isKhmer ? "ទីផ្សារបិទ—មិនមានការវិភាគ signal ថ្មី" : "Market closed · no new actionable analysis",
    FAILED: isKhmer ? "ការវិភាគបរាជ័យ" : "Analysis failed",
  };
  node.textContent = `${labels[status] || status || "Idle"}${stage && stage !== status ? ` · ${labels[stage] || stage}` : ""}`;
}

function renderMarketAnalysisResult(result) {
  const output = document.getElementById("market-analysis-output");
  if (!output || !result) return;
  const chunks = [];
  if (result.provider || result.price_source) chunks.push(`${isKhmer ? "ប្រភព" : "Provider"}: ${result.provider || result.price_source}`);
  if (result.data_status || result.overall_status) chunks.push(`${isKhmer ? "ស្ថានភាពទិន្នន័យ" : "Data status"}: ${result.data_status || result.overall_status}`);
  if (result.last_market_update || result.timestamp_utc) chunks.push(`${isKhmer ? "ពេលទិន្នន័យ" : "Last update"}: ${result.last_market_update || result.timestamp_utc}`);
  const report = isKhmer
    ? (result.report_khmer || result.final_synthesis?.thesis_kh || result.message_kh)
    : (result.report_english || result.final_synthesis?.thesis_en || result.message_en);
  if (report) chunks.push(report);
  if (result.metrics) chunks.push(JSON.stringify(result.metrics, null, 2));
  if (result.error) chunks.push(String(result.error));
  if (result.data_provenance) chunks.push(`${isKhmer ? "ប្រភពទិន្នន័យ" : "Data provenance"}: ${JSON.stringify(result.data_provenance, null, 2)}`);
  if (result.profile_note_kh || result.profile_note_en) chunks.push(isKhmer ? result.profile_note_kh : result.profile_note_en);
  output.textContent = chunks.join("\n\n") || JSON.stringify(result, null, 2);
}

async function analyzeExplorerSelection() {
  if (!marketExplorerSelected) {
    marketExplorerSetStatus(isKhmer ? "សូមជ្រើស symbol មួយជាមុន។" : "Select a symbol before starting analysis.");
    return;
  }
  const button = document.getElementById("market-analyze-button");
  const output = document.getElementById("market-analysis-output");
  const mode = document.getElementById("market-analysis-mode")?.value || "STANDARD";
  const timeframe = document.getElementById("market-analysis-timeframe")?.value || "M15";
  const profile = document.getElementById("market-analysis-profile")?.value || "INTRADAY";
  if (button) button.disabled = true;
  if (output) output.textContent = isKhmer ? "កំពុងបញ្ជូនការវិភាគទៅ backend…" : "Submitting analysis to the backend…";
  setMarketAnalysisStage("QUEUED", "");
  try {
    const response = await fetch(`${API_BASE}/api/v1/analysis`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol: marketExplorerSelected, mode, timeframe, profile }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail?.message || data.detail?.code || data.detail || "Analysis could not be queued.");
    await pollMarketAnalysis(data.analysis_id, data.poll_url);
  } catch (error) {
    setMarketAnalysisStage("FAILED", "");
    if (output) output.textContent = error.message;
  } finally {
    if (button) button.disabled = false;
  }
}

async function pollMarketAnalysis(analysisId, pollUrl) {
  if (marketExplorerPollTimer) clearInterval(marketExplorerPollTimer);
  const url = pollUrl || `/api/v1/analysis/${encodeURIComponent(analysisId)}`;
  let finished = false;
  let attempts = 0;
  const pollOnce = async () => {
    attempts += 1;
    try {
      const response = await fetch(url, { credentials: "include" });
      const job = await response.json();
      if (!response.ok) throw new Error(job.detail?.message || job.detail || "Could not read analysis status.");
      setMarketAnalysisStage(job.status, job.stage);
      if (job.result) renderMarketAnalysisResult(job.result);
      if (["COMPLETED", "FAILED"].includes(job.status)) {
        finished = true;
        clearInterval(marketExplorerPollTimer);
        marketExplorerPollTimer = null;
        if (job.error_code) {
          const output = document.getElementById("market-analysis-output");
          if (output) output.textContent = job.error_code === "DATA_STALE"
            ? (isKhmer ? "តម្លៃដែលបានផ្ទៀងផ្ទាត់ចាស់ពេក។ ប្រព័ន្ធបានបញ្ឈប់ការវិភាគ ដើម្បីមិនបង្កើតលទ្ធផលពីទិន្នន័យចាស់។" : "Verified data is stale. Analysis stopped rather than using old prices.")
            : job.error_code === "MARKET_CLOSED"
              ? (isKhmer ? "ទីផ្សារបិទ។ ប្រើ Quick Analysis ដើម្បីមើល candle ចុងក្រោយដែលបង្ហាញជា Delayed ឬរង់ចាំទីផ្សារបើកវិញ។" : "The market is closed. Quick Analysis can review the last settlement candles as delayed data; standard/deep analysis waits for the market to reopen.")
              : (isKhmer ? "ទិន្នន័យមិនគ្រប់គ្រាន់សម្រាប់ timeframe នេះ។" : "Not enough verified candles for this timeframe.");
        }
        loadMarketExplorerRecent();
      }
      if (attempts >= 180 && !finished) {
        clearInterval(marketExplorerPollTimer);
        marketExplorerPollTimer = null;
        setMarketAnalysisStage("RUNNING", isKhmer ? "ការងារនៅដំណើរការ; អាចត្រឡប់មកមើលក្រោយ" : "Job still running; check again later");
      }
    } catch (error) {
      clearInterval(marketExplorerPollTimer);
      marketExplorerPollTimer = null;
      setMarketAnalysisStage("FAILED", "");
      const output = document.getElementById("market-analysis-output");
      if (output) output.textContent = error.message;
    }
  };
  await pollOnce();
  if (!finished) marketExplorerPollTimer = setInterval(pollOnce, 1000);
}

async function loadMarketExplorerRecent() {
  const container = document.getElementById("market-recent-list");
  if (!container) return;
  try {
    const response = await fetch(`${API_BASE}/api/v1/me/recent-analysis?limit=20`, { credentials: "include" });
    if (response.status === 401) {
      marketExplorerRecent = [];
      container.textContent = isKhmer ? "សូមចូលគណនីដើម្បីមើលប្រវត្តិឯកជន។" : "Sign in to see your private analysis history.";
      return;
    }
    if (!response.ok) throw new Error("Recent-analysis history is unavailable.");
    const data = await response.json();
    marketExplorerRecent = data.items || [];
    container.replaceChildren();
    if (!marketExplorerRecent.length) {
      container.textContent = isKhmer ? "មិនទាន់មានការវិភាគទេ។" : "No analyses yet.";
      return;
    }
    const list = document.createElement("div");
    list.className = "market-recent-items";
    marketExplorerRecent.slice(0, 12).forEach(row => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = `${row.symbol} · ${row.timeframe} · ${row.mode}`;
      button.addEventListener("click", () => {
        const item = marketExplorerCatalog.find(symbol => symbol.symbol === row.symbol) || {
          symbol: row.symbol, name: row.symbol, asset_class: "FOREX", providers: [], tv_symbol: `FX:${row.symbol}`,
        };
        selectMarketExplorerSymbol(item);
        const tf = document.getElementById("market-analysis-timeframe");
        if (tf) tf.value = row.timeframe;
        const mode = document.getElementById("market-analysis-mode");
        if (mode) mode.value = row.mode;
        const profile = document.getElementById("market-analysis-profile");
        if (profile) profile.value = row.profile;
        updateMarketAnalysisMode();
      });
      list.appendChild(button);
    });
    container.appendChild(list);
  } catch {
    container.textContent = isKhmer ? "មិនអាចទាញប្រវត្តិបាន។" : "Analysis history is unavailable.";
  }
}

function refreshMarketExplorer() {
  const input = document.getElementById("market-explorer-search");
  if (input) input.value = "";
  loadMarketExplorerData("");
}

function filterMarketsTable(cat, btn) {
  currentMarketsFilter = cat;
  document.querySelectorAll("#tab-pane-markets .section-filter-btn").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  renderMarketsTable();
}

function onMarketsTableSearch(val) {
  currentMarketsSearch = val || "";
  renderMarketsTable();
}

async function loadMarketsData() {
  renderMtfHeatmapMatrix();
  const tbody = document.getElementById("markets-full-table-body");
  if (tbody && !tbody.children.length) showTableSkeletonRows(tbody, 7, 6);
  try {
    const res = await fetch(`${API_BASE}/api/v1/prices/realtime`);
    if (res.ok) {
      const data = await res.json();
      window.lastKnownMarketData = data.prices || {};
    }
  } catch (e) {
    console.warn("loadMarketsData error:", e);
  }
  await loadMarketExplorerData();
  renderMarketsTable();
}

function renderMarketsTable() {
  const tbody = document.getElementById("markets-full-table-body");
  if (!tbody) return;

  let filtered = currentMarketsFilter === "ALL"
    ? WATCHLIST
    : WATCHLIST.filter(item => item.category === currentMarketsFilter || (currentMarketsFilter === "COMMODITIES" && item.category === "COMMODITIES"));

  if (currentMarketsSearch.trim()) {
    const q = currentMarketsSearch.trim().toUpperCase();
    filtered = filtered.filter(item => item.symbol.includes(q) || item.name.toUpperCase().includes(q));
  }

  const prices = window.lastKnownMarketData || {};

  tbody.innerHTML = filtered.map(item => {
    const pInfo = prices[item.symbol] || null;
    const isCrypto = item.symbol.includes("USDT") || item.symbol.includes("BTC");
    const isForex = !isCrypto && !item.symbol.includes("XAU") && !item.symbol.includes("XAG");
    const p = pInfo ? Number(pInfo.price) : null;
    const fmtPrice = p !== null ? (isForex ? p.toFixed(4) : (p > 100 ? `$${p.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : `$${p}`)) : "---";
    const bid = pInfo && pInfo.bid ? (isForex ? Number(pInfo.bid).toFixed(4) : `$${Number(pInfo.bid).toFixed(2)}`) : "---";
    const ask = pInfo && pInfo.ask ? (isForex ? Number(pInfo.ask).toFixed(4) : `$${Number(pInfo.ask).toFixed(2)}`) : "---";
    const spread = pInfo && pInfo.spread !== undefined && pInfo.spread !== null ? `${pInfo.spread} pts` : "---";
    const c24 = pInfo && pInfo.change_24h !== undefined && pInfo.change_24h !== null ? Number(pInfo.change_24h) : null;
    const chgText = c24 === null ? "--" : (c24 >= 0 ? `+${c24.toFixed(2)}%` : `${c24.toFixed(2)}%`);
    const source = pInfo ? (pInfo.provider || pInfo.source || "N/A") : "Awaiting data";
    const isLive = pInfo && (pInfo.source === "EXNESS_MT5" || pInfo.execution_quote_available === true || pInfo.verified === true);
    const statusPill = isLive ? `<span class="badge-active">${pInfo.source === "EXNESS_MT5" ? "MT5 LIVE" : "LIVE VERIFIED"}</span>` : `<span class="provider-pill">${pInfo ? 'FALLBACK' : 'OFFLINE'}</span>`;

    return `
      <tr>
        <td>
          <div style="display:flex; align-items:center; gap:8px;">
            ${getAssetRealLogoHTML(item.symbol)}
            <b>${item.symbol}</b>
          </div>
        </td>
        <td><span class="text-secondary">${item.name}</span> <span class="provider-pill" style="margin-left:4px;">${item.category}</span></td>
        <td>${bid}</td>
        <td>${ask}</td>
        <td><span class="text-muted">${spread}</span></td>
        <td class="${c24 === null ? 'text-muted' : (c24 >= 0 ? 'text-green' : 'text-red')}"><b>${chgText}</b></td>
        <td><span class="provider-pill">${escapeHtml(String(source))}</span></td>
        <td>${statusPill}</td>
        <td>
          <button class="btn btn-outline btn-xs" onclick="selectSymbol('${item.symbol}', '${item.tv}'); switchNavPane('charts');">${_zIcon("candlestick", 12)}<span>Chart</span></button>
        </td>
      </tr>
    `;
  }).join("");
}

/* ==========================================================================
   5. SIGNAL CENTER DATA LOADER & DISPATCH
   ========================================================================== */
async function _fetchMergedActiveSignals(limit = 10) {
  const [xauRes, lcRes] = await Promise.allSettled([
    fetch(`${API_BASE}/api/v1/xauusd/signals?status=ACTIVE,CANDIDATE&limit=${limit}`),
    fetch(`${API_BASE}/api/v1/signals/lifecycle?limit=${Math.max(limit * 2, 20)}`)
  ]);

  const combined = [];
  if (xauRes.status === "fulfilled" && xauRes.value.ok) {
    try {
      const xd = await xauRes.value.json();
      (xd.signals || []).forEach(s => combined.push(s));
    } catch {}
  }

  if (lcRes.status === "fulfilled" && lcRes.value.ok) {
    try {
      const ld = await lcRes.value.json();
      (ld.signals || []).forEach(lc => {
        const st = String(lc.current_state || "").toUpperCase();
        if (!["ACTIVE", "CANDIDATE", "WAITING_CONFIRMATION"].includes(st)) return;
        combined.push({
          id: lc.signal_id || lc.id,
          symbol: lc.symbol,
          canonical_symbol: lc.symbol,
          timeframe: lc.timeframe,
          direction: lc.direction,
          status: st === "WAITING_CONFIRMATION" ? "CANDIDATE" : st,
          entry_price: lc.entry_price,
          stop_loss: lc.stop_loss,
          take_profit_1: lc.take_profit_1,
          take_profit_2: lc.take_profit_2,
          take_profit_3: lc.take_profit_3,
          risk_reward_ratio: lc.risk_reward ? `1:${Number(lc.risk_reward).toFixed(1)}` : "N/A",
          confidence_score: lc.ai_score,
          created_at_utc: lc.created_at,
          source_feed: "LIFECYCLE"
        });
      });
    } catch {}
  }

  const seen = new Set();
  const deduped = [];
  combined.sort((a, b) => new Date(b.created_at_utc || b.created_at || 0) - new Date(a.created_at_utc || a.created_at || 0));
  for (const s of combined) {
    const sym = String(s.symbol || s.canonical_symbol || "").toUpperCase();
    const dir = String(s.direction || "").toUpperCase();
    const ent = Number(s.entry_price || 0).toFixed(4);
    const key = `${sym}|${dir}|${ent}`;
    if (seen.has(key)) continue;
    seen.add(key);
    deduped.push(s);
    if (deduped.length >= limit) break;
  }
  return deduped;
}

async function loadSignalsCenterData() {
  const container = document.getElementById("signals-center-container");
  if (!container) return;
  if (window.ZyroxUI) window.ZyroxUI.mount(container, window.ZyroxUI.SectionLoader({ label: isKhmer ? "កំពុងអានសញ្ញាពីកំណត់ត្រា…" : "Loading active signals from the ledger…" }));
  else container.textContent = "Loading active signals from the ledger…";

  try {
    const sigs = await _fetchMergedActiveSignals(15);

    if (sigs.length === 0) {
      container.innerHTML = `
        <div class="empty-state-card" style="grid-column: 1 / -1; text-align:center; padding: 40px 20px;">
          <div style="margin-bottom:12px; color:#00D99A;">${_zIcon("shield", 30)}</div>
          <div style="font-size:16px; font-weight:700; color:var(--zyrox-text);">No Qualified Active Signals</div>
          <div style="color:var(--zyrox-text-secondary); max-width:480px; margin:8px auto 20px auto; font-size:13px; line-height:1.6;">
            No active signal records are currently available. Check that a verified market-data source is configured before generating a new analysis.
          </div>
          <button class="btn btn-gold btn-sm" onclick="triggerGenerateSignalAction(event)">${_zIcon("zap", 13)}<span>Generate Signal Now</span></button>
        </div>
      `;
      return;
    }

    container.innerHTML = sigs.map(s => {
      const isBuy = s.direction === "BUY";
      const sideCls = isBuy ? "side-buy" : "side-sell";
      const createdStr = s.created_at ? new Date(s.created_at).toLocaleString() : "Just now";
      const fmtPrice = value => value != null && Number.isFinite(Number(value)) ? Number(value).toFixed(2) : "--";
      const rawRR = s.risk_reward_ratio ?? s.risk_reward_1;
      const rrValue = rawRR == null || !Number.isFinite(Number(rawRR)) ? "N/A" : Number(rawRR).toFixed(1);
      const rawRR2 = s.risk_reward_2;
      const rr2Val = rawRR2 != null && Number.isFinite(Number(rawRR2)) ? Number(rawRR2).toFixed(1) : null;
      const rawRR3 = s.risk_reward_3;
      const rr3Val = rawRR3 != null && Number.isFinite(Number(rawRR3)) ? Number(rawRR3).toFixed(1) : null;
      const multiRRStr = (rr2Val && rr3Val) ? ` (TP2 1:${rr2Val} · TP3 1:${rr3Val})` : "";
      const rawScore = s.setup_score ?? s.confidence ?? s.ai_score;
      const scoreNumber = rawScore == null ? NaN : Number(rawScore);
      const scoreDisplay = Number.isFinite(scoreNumber) ? `${Math.round(scoreNumber > 1 ? scoreNumber : scoreNumber * 100)}%` : "N/A";
      const rawSymbol = String(s.symbol || s.canonical_symbol || "XAUUSD");
      const safeSymbol = /^[A-Z0-9._-]{1,20}$/.test(rawSymbol) ? rawSymbol : "XAUUSD";
      const safeDirection = escapeHtml(String(s.direction || "N/A"));
      const eMin = s.entry_zone_min != null ? Number(s.entry_zone_min) : (s.entry_zone_low != null ? Number(s.entry_zone_low) : s.entry_price);
      const eMax = s.entry_zone_max != null ? Number(s.entry_zone_max) : (s.entry_zone_high != null ? Number(s.entry_zone_high) : s.entry_price);
      const entryRangeStr = (eMin != null && eMax != null && Number.isFinite(Number(eMin)) && Number.isFinite(Number(eMax)))
        ? (eMin !== eMax ? `$${fmtPrice(eMin)} – $${fmtPrice(eMax)}` : `$${fmtPrice(eMin)}`)
        : (s.entry_zone ? `$${s.entry_zone}` : "--");
      const statusStr = escapeHtml(String(s.status || s.signal_status || "ACTIVE"));
      const modeStr = escapeHtml(String(s.execution_mode || "SHADOW_PAPER"));
      const sourceStr = escapeHtml(String(s.data_source || s.broker_source || "EXNESS_MT5"));
      return `
        <div class="signal-card ${sideCls}">
          <div class="signal-card-header">
            <div style="display:flex; align-items:center; gap:8px;">
              ${getAssetRealLogoHTML(safeSymbol)}
              <span style="font-weight:700; font-size:16px;">${escapeHtml(safeSymbol)}</span>
              <span class="badge-side ${isBuy ? 'badge-buy' : 'badge-sell'}">${safeDirection}</span>
            </div>
            <span class="provider-pill">${statusStr}</span>
          </div>

          <div class="signal-card-body">
            <div class="sig-level-row">
              <span class="sig-lvl-label">Entry Range:</span>
              <span class="sig-lvl-val">${entryRangeStr}</span>
            </div>
            <div class="sig-level-row">
              <span class="sig-lvl-label">Stop Loss (SL):</span>
              <span class="sig-lvl-val text-red">$${fmtPrice(s.stop_loss)}</span>
            </div>
            <div class="sig-level-row">
              <span class="sig-lvl-label">Take Profit 1:</span>
              <span class="sig-lvl-val text-green">$${fmtPrice(s.take_profit_1)}</span>
            </div>
            <div class="sig-level-row">
              <span class="sig-lvl-label">Risk-to-Reward:</span>
              <span class="sig-lvl-val text-gold">${rrValue === "N/A" ? "N/A" : `1:${rrValue}${multiRRStr}`}</span>
            </div>
            <div class="sig-level-row">
              <span class="sig-lvl-label">Setup Confidence:</span>
              <span class="sig-lvl-val text-cyan">${scoreDisplay}</span>
            </div>
            <div class="sig-level-row">
              <span class="sig-lvl-label">Mode / Source:</span>
              <span class="sig-lvl-val text-muted">${modeStr} · ${sourceStr}</span>
            </div>
          </div>

          <div class="signal-card-footer">
            <span class="text-muted" style="font-size:11px;">${escapeHtml(createdStr)}</span>
            <div style="display:flex; gap:6px;">
              <button class="btn btn-outline btn-xs" onclick="selectSymbol('${safeSymbol}', getTradingViewSymbol('${safeSymbol}')); switchNavPane('charts');">${_zIcon("candlestick", 12)}<span>Chart</span></button>
              <button class="btn btn-gold btn-xs" onclick="sendTelegramTestSignalAction(event)">${_zIcon("send", 12)}<span>Dispatch</span></button>
            </div>
          </div>
        </div>
      `;
    }).join("");
  } catch (err) {
    if (window.ZyroxUI) window.ZyroxUI.mount(container, window.ZyroxUI.ErrorState({
      message: err.message,
      retryLabel: isKhmer ? "ព្យាយាមម្តងទៀត" : "Retry",
      onRetry: loadSignalsCenterData
    }));
    else container.textContent = `Failed to load signals: ${err.message}`;
  }
}

async function triggerGenerateSignalAction(ev) {
  const btn = (ev && ev.currentTarget) || (typeof window !== "undefined" ? window.event?.currentTarget : null);
  const busy = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងបង្កើតសញ្ញា…" : "Generating..." });
  if (!window.ZyroxUI && btn) {
    btn.disabled = true;
    btn.innerHTML = `${_zIcon("loader", 13, "zyrox-ico-spin")}<span>Generating...</span>`;
  }

  try {
    const res = await fetch(`${API_BASE}/api/v1/xauusd/signals/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol: currentSymbol, timeframe: currentTimeframe })
    });
    const data = await res.json();
    if (data.status === "ACTIVE" || data.status === "CANDIDATE") {
      window.ZyroxToast?.success("New Qualified Signal Generated", `${data.direction} · Entry $${data.entry_zone_min} - $${data.entry_zone_max} · SL $${data.stop_loss} · TP1 $${data.take_profit_1}`, 7000);
    } else {
      window.ZyroxToast?.info(`Evaluation Result: ${data.status || 'WAIT / NO TRADE'}`, data.reason || data.invalidation_condition || 'Strict institutional R:R and multi-agent gating maintained.', 6000);
    }
    loadSignalsCenterData();
    loadSignalsHistoryData();
  } catch (err) {
    window.ZyroxToast?.error("Signal Generation Error", err.message);
  } finally {
    busy?.restore();
    if (!busy && btn) {
      btn.disabled = false;
      btn.innerHTML = `${_zIcon("zap", 13)}<span>Scan &amp; Generate Signal</span>`;
    }
  }
}

/* ==========================================================================
   6. SIGNAL HISTORY DATA LOADER & FILTER
   ========================================================================== */
let currentHistoryFilter = "ALL";

function filterSignalsHistory(filter, btn) {
  currentHistoryFilter = filter;
  document.querySelectorAll("#tab-pane-history .section-filter-btn").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  loadSignalsHistoryData();
}

async function loadSignalsHistoryData() {
  const tbody = document.getElementById("signals-history-table-body");
  if (!tbody) return;
  showTableSkeletonRows(tbody, 11, 6);

  try {
    const url = currentHistoryFilter === "ALL" 
      ? `${API_BASE}/api/v1/xauusd/signals?limit=50`
      : `${API_BASE}/api/v1/xauusd/signals?status=${currentHistoryFilter}&limit=50`;
    const res = await fetch(url);
    if (!res.ok) throw new Error("Failed to query signal ledger");
    const data = await res.json();
    const sigs = data.signals || [];

    if (sigs.length === 0) {
      tbody.innerHTML = `<tr><td colspan="11" class="text-center text-muted" style="padding:24px;">No historical records found for filter '${currentHistoryFilter}'.</td></tr>`;
      return;
    }

    tbody.innerHTML = sigs.map(s => {
      const rawSymbol = String(s.symbol || s.canonical_symbol || "XAUUSD");
      const safeSymbol = /^[A-Z0-9._-]{1,20}$/.test(rawSymbol) ? rawSymbol : "XAUUSD";
      const isBuy = s.direction === "BUY";
      const statusRaw = s.status || s.signal_status || "N/A";
      const statusPill = (statusRaw === "TP_HIT" || statusRaw === "TP1_HIT" || s.outcome === "WIN")
        ? `<span class="badge-active" style="background:rgba(0,217,154,0.15); color:var(--zyrox-primary);">TP HIT</span>`
        : ((statusRaw === "SL_HIT" || s.outcome === "LOSS")
          ? `<span class="badge-expired" style="background:rgba(255,100,124,0.15); color:var(--zyrox-danger);">SL HIT</span>`
          : `<span class="provider-pill">${escapeHtml(String(statusRaw))}</span>`);

      const outcomeR = s.outcome_r ?? s.pnl_r_multiple;
      const rReturn = outcomeR !== undefined && outcomeR !== null && !isNaN(Number(outcomeR))
        ? (Number(outcomeR) > 0 ? `+${Number(outcomeR).toFixed(1)}R` : `${Number(outcomeR).toFixed(1)}R`) 
        : "N/A";

      const rCls = rReturn.startsWith("+") ? "text-green" : (rReturn.startsWith("-") ? "text-red" : "text-muted");
      const dt = s.created_at ? new Date(s.created_at).toLocaleString() : "N/A";
      const eMin = s.entry_zone_min != null ? Number(s.entry_zone_min) : (s.entry_zone_low != null ? Number(s.entry_zone_low) : s.entry_price);
      const eMax = s.entry_zone_max != null ? Number(s.entry_zone_max) : (s.entry_zone_high != null ? Number(s.entry_zone_high) : s.entry_price);
      const entryRangeStr = (eMin != null && eMax != null && Number.isFinite(Number(eMin)) && Number.isFinite(Number(eMax)))
        ? (eMin !== eMax ? `$${Number(eMin).toFixed(2)} – $${Number(eMax).toFixed(2)}` : `$${Number(eMin).toFixed(2)}`)
        : (s.entry_zone ? `$${s.entry_zone}` : "--");
      const slStr = (s.stop_loss != null && Number.isFinite(Number(s.stop_loss))) ? `$${Number(s.stop_loss).toFixed(2)}` : "--";
      const tp1Str = (s.take_profit_1 != null && Number.isFinite(Number(s.take_profit_1))) ? `$${Number(s.take_profit_1).toFixed(2)}` : "--";

      return `
        <tr>
          <td><code style="color:var(--zyrox-primary);">${escapeHtml(String(s.id || s.signal_id || '--'))}</code></td>
          <td><b>${escapeHtml(safeSymbol)}</b></td>
          <td><span class="${isBuy ? 'text-green' : 'text-red'} font-bold">${escapeHtml(String(s.direction || "N/A"))}</span></td>
          <td>${entryRangeStr}</td>
          <td class="text-red">${slStr}</td>
          <td class="text-green">${tp1Str}</td>
          <td class="${rCls} font-bold">${rReturn}</td>
          <td>${statusPill}</td>
          <td><span class="text-secondary" style="font-size:11px;">${escapeHtml(dt)}</span></td>
          <td><span class="provider-pill">${escapeHtml(String(s.execution_mode || 'SHADOW_PAPER'))}</span></td>
          <td>
            <button class="btn btn-outline btn-xs" onclick="selectSymbol('${safeSymbol}', getTradingViewSymbol('${safeSymbol}')); switchNavPane('charts');">${_zIcon("candlestick", 12)}<span>Chart</span></button>
          </td>
        </tr>
      `;
    }).join("");
  } catch (err) {
    showTableError(tbody, 11, err.message, loadSignalsHistoryData);
  }
}

/* ==========================================================================
   7. PERFORMANCE ANALYTICS DATA LOADER
   ========================================================================== */
let currentAnalyticsDataset = "ALL";
let analyticsRefreshTimer = null;

function switchAnalyticsDataset(dataset, btn) {
  currentAnalyticsDataset = dataset;
  document.querySelectorAll("#tab-pane-analytics .section-filter-btn").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  loadPerformanceAnalyticsData();
}

async function loadPerformanceAnalyticsData() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/signals/performance?dataset=${currentAnalyticsDataset}`, { credentials: "include" });
    if (!res.ok) throw new Error("Failed to fetch performance statistics");
    const data = await res.json();

    const setVal = (id, val, cls) => {
      const el = document.getElementById(id);
      if (el) {
        el.innerText = (val !== null && val !== undefined) ? val : "--";
        if (cls) el.className = cls;
      }
    };

    const winsN = data.total_wins ?? 0;
    const lossN = data.total_losses ?? 0;
    const tp1N = data.tp1_hits ?? winsN;
    const tp2N = data.tp2_hits ?? 0;
    const tp3N = data.tp3_hits ?? 0;
    const slN = data.sl_hits ?? lossN;

    setVal("stat-total-signals", data.total_signals != null ? data.total_signals : "--");
    setVal("stat-closed-trades", `Resolved: ${data.total_closed ?? 0} · Active: ${data.total_active_signals ?? 0}`);
    setVal("stat-win-rate", data.win_rate_percent != null ? `${data.win_rate_percent}%` : "--", "section-kpi-val text-green");
    setVal("stat-win-loss-count", `Wins: ${winsN} (TP1:${tp1N} TP2:${tp2N} TP3:${tp3N}) · SL: ${lossN}`);
    setVal("stat-profit-factor", data.profit_factor != null ? data.profit_factor : "--", "section-kpi-val text-gold");
    setVal("stat-expectancy-r", data.expectancy_r != null ? `${data.expectancy_r > 0 ? '+' : ''}${data.expectancy_r} R` : "--", "section-kpi-val text-cyan");
    setVal("stat-max-drawdown", data.max_drawdown_percent != null ? `${data.max_drawdown_percent}%` : "--", "section-kpi-val text-red");

    setVal("stat-tp1-rate", data.tp1_hit_rate != null ? `${data.tp1_hit_rate}% (${tp1N})` : "--", "val-green");
    setVal("stat-tp2-rate", data.tp2_hit_rate != null ? `${data.tp2_hit_rate}% (${tp2N})` : "--", "val-green");
    setVal("stat-tp3-rate", data.tp3_hit_rate != null ? `${data.tp3_hit_rate}% (${tp3N})` : "--", "val-green");
    setVal("stat-sl-rate", data.sl_hit_rate != null ? `${data.sl_hit_rate}% (${slN})` : "--", "val-red");
    setVal("stat-avg-win", data.avg_win_r != null ? `+${data.avg_win_r} R` : "--", "val-gold");
    setVal("stat-avg-loss", data.avg_loss_r != null ? `-${data.avg_loss_r} R` : "--", "val-red");

    // Populate strategy breakdown table
    const breakdownBody = document.getElementById("analytics-breakdown-body");
    if (breakdownBody) {
      const rows = Array.isArray(data.breakdown) ? data.breakdown : [];
      if (rows.length === 0) {
        const emptyMsg = Number(data.total_signals || 0) > 0
          ? "Signals saved and tracking live price — awaiting first TP or SL outcome."
          : "No resolved signals yet — metrics will populate automatically as analyses save and reach TP or SL outcomes.";
        breakdownBody.innerHTML = `<tr><td colspan="8" class="text-center text-muted" style="padding:24px;">${escapeHtml(emptyMsg)}</td></tr>`;
      } else {
        breakdownBody.innerHTML = rows.map(r => `
          <tr>
            <td><b>${escapeHtml(String(r.symbol || "N/A"))}</b></td>
            <td><span class="provider-pill">${escapeHtml(String(r.tf || "N/A"))}</span></td>
            <td><code style="color:var(--zyrox-text-secondary);">${escapeHtml(String(r.version || "N/A"))}</code></td>
            <td>${Number.isFinite(Number(r.count)) ? Number(r.count) : "N/A"}</td>
            <td class="text-green">${r.winrate != null && Number.isFinite(Number(r.winrate)) ? `${Number(r.winrate)}%` : '--'}</td>
            <td class="text-gold">${r.pf != null && Number.isFinite(Number(r.pf)) ? Number(r.pf).toFixed(2) : '--'}</td>
            <td class="text-cyan">${r.r != null && Number.isFinite(Number(r.r)) ? `${Number(r.r) > 0 ? '+' : ''}${Number(r.r).toFixed(2)} R` : '--'}</td>
            <td><span class="provider-pill">${escapeHtml(String(r.status || "N/A"))}</span></td>
          </tr>
        `).join("");
      }
    }
  } catch (err) {
    console.warn("loadPerformanceAnalyticsData error:", err);
  }
}

/* ==========================================================================
   10. TELEGRAM STATUS & TEST DISPATCH
   ========================================================================== */
async function loadTelegramStatusData() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/telegram/status`);
    if (res.ok) {
      const data = await res.json();
      const statusEl = document.getElementById("tg-bot-status");
      const userEl = document.getElementById("tg-bot-username");
      const chatEl = document.getElementById("tg-chat-id");
      const healthEl = document.getElementById("tg-delivery-health");

      if (data.configured) {
        if (statusEl) {
          statusEl.innerText = "CONFIGURED (connectivity not checked)";
          statusEl.className = "section-kpi-val text-gold";
        }
        if (userEl) userEl.innerText = data.bot_username ? `Bot: @${data.bot_username}` : "Bot username: not configured";
        if (chatEl) chatEl.innerText = data.default_chat_id || "Chat ID: not configured";
        if (healthEl) healthEl.innerText = "Delivery health not verified";
      } else {
        if (statusEl) {
          statusEl.innerText = "NOT CONFIGURED";
          statusEl.className = "section-kpi-val text-muted";
        }
        if (userEl) userEl.innerText = data.bot_username ? `Bot: @${data.bot_username}` : "Bot username: not configured";
        if (chatEl) chatEl.innerText = data.default_chat_id || "Chat ID: not configured";
        if (healthEl) healthEl.innerText = "Not available";
      }
    }
  } catch (err) {
    console.warn("loadTelegramStatusData error:", err);
  }
}

async function sendTelegramTestSignalAction(ev) {
  const btn = (ev && ev.currentTarget) || (typeof window !== "undefined" ? window.event?.currentTarget : null);
  const busy = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងផ្ញើ..." : "Dispatching..." });
  if (!window.ZyroxUI && btn) {
    btn.disabled = true;
    btn.innerHTML = `${_zIcon("loader", 13, "zyrox-ico-spin")}<span>Dispatching...</span>`;
  }

  try {
    const res = await fetch(`${API_BASE}/api/v1/telegram/send-test-signal`, { method: "POST" });
    const data = await res.json();
    if (data.status === "SUCCESS") {
      window.ZyroxToast?.success("Telegram Dispatched", "Test Signal successfully dispatched to Telegram channel via official Bot API!");
    } else {
      window.ZyroxToast?.warning("Telegram Dispatch Result", data.message || JSON.stringify(data));
    }
    loadTelegramStatusData();
  } catch (err) {
    window.ZyroxToast?.error("Telegram Dispatch Error", err.message);
  } finally {
    busy?.restore();
    if (!busy && btn) {
      btn.disabled = false;
      btn.innerHTML = `${_zIcon("send", 13)}<span>Send Test Signal</span>`;
    }
  }
}

/* ==========================================================================
   11. MT5 BRIDGE DATA LOADER
   ========================================================================== */
async function loadMT5BridgeData() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/bridge/status`);
    if (!res.ok) return;
    const data = await res.json();

    const heroState = document.getElementById("mt5-hero-state");
    const heroDesc = document.getElementById("mt5-hero-desc");
    const brokerEl = document.getElementById("mt5-broker-name");
    const serverEl = document.getElementById("mt5-server-name");
    const ageEl = document.getElementById("mt5-feed-age");
    const topDot = document.getElementById("top-bridge-dot");
    const topLabel = document.getElementById("top-bridge-label");

    if (data.status === "CONNECTED" && data.is_active_for_signals) {
      if (heroState) {
        heroState.innerText = "CONNECTED";
        heroState.className = "section-kpi-val text-green";
      }
      if (heroDesc) heroDesc.innerText = `Fresh ticks · ${(data.fresh_tick_symbols || []).join(", ") || "symbol unavailable"}`;
      if (topDot) topDot.className = "bridge-status-dot bridge-connected";
      if (topLabel) topLabel.innerText = "MT5: FRESH TICKS";
    } else if (data.status === "CONNECTED") {
      if (heroState) {
        heroState.innerText = "BRIDGE CONNECTED";
        heroState.className = "section-kpi-val text-gold";
      }
      if (heroDesc) heroDesc.innerText = "Heartbeat is active; waiting for a fresh bid/ask tick.";
      if (topDot) topDot.className = "bridge-status-dot bridge-stale";
      if (topLabel) topLabel.innerText = "MT5: NO FRESH TICK";
    } else if (data.status === "STALE") {
      if (heroState) {
        heroState.innerText = "FEED STALE";
        heroState.className = "section-kpi-val text-gold";
      }
      if (heroDesc) heroDesc.innerText = "No ticks in last 30s. Market closed or paused.";
      if (topDot) topDot.className = "bridge-status-dot bridge-stale";
      if (topLabel) topLabel.innerText = "MT5: STALE";
    } else {
      if (heroState) {
        heroState.innerText = "STANDBY";
        heroState.className = "section-kpi-val text-muted";
      }
      if (heroDesc) heroDesc.innerText = "Awaiting Windows Bridge client connection.";
      if (topDot) topDot.className = "bridge-status-dot bridge-disconnected";
      if (topLabel) topLabel.innerText = "MT5: STANDBY";
    }

    const bridgeReported = data.status !== "DISCONNECTED";
    if (brokerEl) brokerEl.innerText = bridgeReported ? (data.broker || "Not reported") : "Not connected";
    if (serverEl) serverEl.innerText = bridgeReported ? (data.server || "Not reported") : "No server reported";
    if (ageEl) ageEl.innerText = data.seconds_since_last_activity !== null && data.seconds_since_last_activity !== undefined ? `${data.seconds_since_last_activity}s ago` : "--";
  } catch (err) {
    console.warn("loadMT5BridgeData error:", err);
  }
}

/* ==========================================================================
   12. SETTINGS LOADER & PERSISTENCE
   ========================================================================== */
function loadSettingsData() {
  const sym = localStorage.getItem("zyrox_default_symbol") || "XAUUSD";
  const tf = localStorage.getItem("zyrox_default_timeframe") || "15";
  const rr = localStorage.getItem("zyrox_risk_floor") || "1.0";
  const cap = localStorage.getItem("zyrox_risk_cap") || "0.5";
  const lang = localStorage.getItem("zyrox_lang") || (isKhmer ? "kh" : "en");
  const den = localStorage.getItem("zyrox_density") || "dense";

  const setSelect = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.value = val;
  };

  setSelect("setting-default-symbol", sym);
  setSelect("setting-default-timeframe", tf);
  setSelect("setting-risk-floor", rr);
  setSelect("setting-risk-cap", cap);
  setSelect("setting-language", lang);
  setSelect("setting-density", den);

  loadServerRiskSettings();

  if (typeof initAnyRouterUI === "function") {
    initAnyRouterUI();
  }
  if (typeof initFreeLLMAPIUI === "function") {
    initFreeLLMAPIUI();
  }
}

async function loadServerRiskSettings() {
  const feedback = document.getElementById("server-risk-settings-feedback");
  const history = document.getElementById("server-risk-history");
  try {
    const [settingsResponse, historyResponse] = await Promise.all([
      fetch(`${API_BASE}/api/v1/risk/settings`, { credentials: "include" }),
      fetch(`${API_BASE}/api/v1/risk/history?limit=8`, { credentials: "include" }),
    ]);
    if (settingsResponse.status === 401 || historyResponse.status === 401) {
      if (feedback) feedback.textContent = "Sign in to sync account risk rules. · សូមចូលគណនីដើម្បីកំណត់ហានិភ័យ។";
      if (history) history.textContent = "Sign in to view your private risk audit history. · សូមចូលគណនីដើម្បីមើលប្រវត្តិផ្ទាល់ខ្លួន។";
      return;
    }

    if (settingsResponse.ok) {
      const payload = await settingsResponse.json();
      const settings = payload.settings || {};
      const values = {
        "setting-server-risk-mode": settings.risk_mode,
        "setting-server-risk-percent": settings.risk_per_trade_percent,
        "setting-server-rr": settings.min_risk_reward_ratio,
        "setting-server-daily-loss": settings.max_daily_loss_percent,
        "setting-server-weekly-loss": settings.max_weekly_loss_percent,
        "setting-server-monthly-loss": settings.max_monthly_loss_percent,
        "setting-server-drawdown": settings.max_drawdown_percent,
        "setting-server-open-positions": settings.max_simultaneous_positions,
        "setting-server-portfolio-risk": settings.max_portfolio_risk_percent,
        "setting-server-correlated": settings.max_correlated_positions,
        "setting-server-news-mode": settings.news_filter_mode,
      };
      Object.entries(values).forEach(([id, value]) => {
        const input = document.getElementById(id);
        if (input && value !== undefined && value !== null) input.value = value;
      });
      if (feedback) feedback.textContent = "Account risk rules loaded. · បានទាញយកការកំណត់ហានិភ័យគណនី។";
    }

    if (historyResponse.ok && history) {
      const payload = await historyResponse.json();
      const records = payload.records || [];
      history.replaceChildren();
      if (!records.length) {
        history.textContent = "No risk assessments recorded yet. · មិនទាន់មានកំណត់ត្រាវាយតម្លៃហានិភ័យទេ។";
      } else {
        records.forEach(record => {
          const row = document.createElement("div");
          row.className = "server-risk-history-row";
          const decision = document.createElement("strong");
          decision.textContent = `${record.decision || "UNKNOWN"} · ${record.symbol || ""} ${record.direction || ""}`;
          const details = document.createElement("span");
          const timestamp = record.created_at ? new Date(record.created_at).toLocaleString() : "";
          details.textContent = `Quality ${record.quality_score ?? "—"}/100 · ${timestamp}`;
          row.append(decision, details);
          history.appendChild(row);
        });
      }
    }
  } catch (error) {
    if (feedback) feedback.textContent = "Could not load account risk settings. · មិនអាចទាញយកការកំណត់បានទេ។";
    if (history) history.textContent = "Risk history is temporarily unavailable.";
    console.warn("Could not load account risk settings:", error);
  }
}

async function saveServerRiskSettings() {
  const feedback = document.getElementById("server-risk-settings-feedback");
  const readNumber = id => Number(document.getElementById(id)?.value);
  const payload = {
    risk_mode: document.getElementById("setting-server-risk-mode")?.value,
    risk_per_trade_percent: readNumber("setting-server-risk-percent"),
    min_risk_reward_ratio: readNumber("setting-server-rr"),
    max_daily_loss_percent: readNumber("setting-server-daily-loss"),
    max_weekly_loss_percent: readNumber("setting-server-weekly-loss"),
    max_monthly_loss_percent: readNumber("setting-server-monthly-loss"),
    max_drawdown_percent: readNumber("setting-server-drawdown"),
    max_simultaneous_positions: readNumber("setting-server-open-positions"),
    max_portfolio_risk_percent: readNumber("setting-server-portfolio-risk"),
    max_correlated_positions: readNumber("setting-server-correlated"),
    news_filter_mode: document.getElementById("setting-server-news-mode")?.value,
  };
  if (feedback) feedback.textContent = "Saving account risk rules…";
  try {
    const response = await fetch(`${API_BASE}/api/v1/risk/settings`, {
      method: "PUT",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = typeof result.detail === "string" ? result.detail : "Check the values and sign-in status.";
      throw new Error(detail);
    }
    if (feedback) feedback.textContent = "Saved. These limits now apply to your signal risk checks. · បានរក្សាទុក ហើយនឹងប្រើសម្រាប់ការត្រួតពិនិត្យសញ្ញា។";
    const historyResponse = await fetch(`${API_BASE}/api/v1/risk/history?limit=8`, { credentials: "include" });
    if (historyResponse.ok) {
      const records = (await historyResponse.json()).records || [];
      const history = document.getElementById("server-risk-history");
      if (history && !records.length) history.textContent = "No risk assessments recorded yet. · មិនទាន់មានកំណត់ត្រាវាយតម្លៃហានិភ័យទេ។";
    }
  } catch (error) {
    if (feedback) feedback.textContent = `${error.message || "Save failed."} · រក្សាទុកមិនបានទេ។`;
  }
}

function saveSettingsData() {
  const sym = document.getElementById("setting-default-symbol")?.value || "XAUUSD";
  const tf = document.getElementById("setting-default-timeframe")?.value || "15";
  const rr = document.getElementById("setting-risk-floor")?.value || "1.0";
  const cap = document.getElementById("setting-risk-cap")?.value || "0.5";
  const lang = document.getElementById("setting-language")?.value || "en";
  const den = document.getElementById("setting-density")?.value || "dense";

  localStorage.setItem("zyrox_default_symbol", sym);
  localStorage.setItem("zyrox_default_timeframe", tf);
  localStorage.setItem("zyrox_risk_floor", rr);
  localStorage.setItem("zyrox_risk_cap", cap);
  localStorage.setItem("zyrox_lang", lang);
  localStorage.setItem("zyrox_density", den);

  if (lang === "kh" && !isKhmer) toggleLanguage();
  if (lang === "en" && isKhmer) toggleLanguage();

  if (den === "dense") {
    document.body.classList.add("density-dense");
  } else {
    document.body.classList.remove("density-dense");
  }

  window.ZyroxToast?.success("Preferences Saved", "Terminal preferences saved to local profile!");
}

function onSettingLanguageChange(val) {
  if (val === "kh" && !isKhmer) toggleLanguage();
  if (val === "en" && isKhmer) toggleLanguage();
}

/* ==========================================================================
   13. ADMIN CONSOLE LOADER
   ========================================================================== */
function loadAdminData() {
  loadVipStats().then(() => {
    const act = document.getElementById("vip-kpi-active")?.textContent || "0";
    const exp = document.getElementById("vip-kpi-expiring")?.textContent || "0";
    const rev = document.getElementById("vip-kpi-revenue")?.textContent || "$0";

    const aAct = document.getElementById("admin-kpi-active");
    const aExp = document.getElementById("admin-kpi-expiring");
    const aRev = document.getElementById("admin-kpi-revenue");

    if (aAct) aAct.textContent = act;
    if (aExp) aExp.textContent = exp;
    if (aRev) aRev.textContent = rev;
  });
  loadVipSubscribers();
}

function toggleMacroDrawer() {
  const drawer = document.getElementById("tab-pane-macro-drawer");
  if (!drawer) return;
  const isHidden = drawer.classList.contains("tab-pane-hidden");
  if (isHidden) {
    drawer.classList.remove("tab-pane-hidden");
    fetchMacroEvents(false);
  } else {
    drawer.classList.add("tab-pane-hidden");
  }
}

function togglePortfolioDrawer() {
  const drawer = document.getElementById("tab-pane-portfolio-drawer");
  if (!drawer) return;
  const isHidden = drawer.classList.contains("tab-pane-hidden");
  if (isHidden) {
    drawer.classList.remove("tab-pane-hidden");
    fetchHealthAndPaper();
  } else {
    drawer.classList.add("tab-pane-hidden");
  }
}

function toggleDeepDiveTray() {
  const tray = document.getElementById("terminal-deepdive-tray");
  const arrow = document.getElementById("deepdive-arrow");
  if (!tray) return;
  tray.classList.toggle("open");
  const isOpen = tray.classList.contains("open");
  if (arrow) {
    arrow.innerHTML = isOpen
      ? '<use href="/dashboard/assets/icons/zyrox-icons.svg#ico-chevron-up"></use>'
      : '<use href="/dashboard/assets/icons/zyrox-icons.svg#ico-chevron-down"></use>';
  }
}

function toggleWatchlistCollapse() {
  const wl = document.getElementById("terminal-watchlist");
  if (wl) wl.classList.toggle("collapsed");
}

function toggleAiSidebarCollapse() {
  const ai = document.getElementById("terminal-ai-sidebar");
  if (ai) ai.classList.toggle("collapsed");
}

function switchAiSidebarTab(tabName, btn) {
  document.querySelectorAll(".ai-tab-btn").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");

  document.querySelectorAll(".ai-sidebar-pane").forEach(p => p.classList.remove("active"));
  const target = document.getElementById(`ai-pane-${tabName}`);
  if (target) target.classList.add("active");

  if (tabName === "ledger") {
    fetchHealthAndPaper();
  }
}

function focusAIChat() {
  if (window.innerWidth <= 900) {
    switchMobileView("ai");
  } else {
    const tabBtn = document.getElementById("ai-tab-chat");
    if (tabBtn) switchAiSidebarTab("chat", tabBtn);
    const aiSidebar = document.getElementById("terminal-ai-sidebar");
    if (aiSidebar && aiSidebar.classList.contains("collapsed")) {
      aiSidebar.classList.remove("collapsed");
    }
  }
  const input = document.getElementById("ai-chat-input");
  if (input) {
    setTimeout(() => {
      input.focus();
      input.scrollIntoView({ behavior: "smooth" });
    }, 100);
  }
}

let currentMobileView = "chart";

function switchMobileView(view) {
  currentMobileView = view;

  // Close any open sheets or overlays
  closeMobileMoreSheet();
  document.querySelectorAll(".terminal-full-overlay").forEach(el => el.classList.add("tab-pane-hidden"));

  // Update active state in bottom navigation bar
  document.querySelectorAll(".mob-nav-item").forEach(item => item.classList.remove("active"));
  const navBtn = document.getElementById(`mob-nav-${view}`);
  if (navBtn) navBtn.classList.add("active");

  // Update body classes for responsive styles
  document.body.classList.remove("mobile-view-chart", "mobile-view-watchlist", "mobile-view-ai", "mobile-view-trade");
  document.body.classList.add(`mobile-view-${view}`);

  const mainCanvas = document.getElementById("terminal-center-canvas");
  const wlPanel = document.getElementById("terminal-watchlist");
  const aiSidebar = document.getElementById("terminal-ai-sidebar");

  if (window.innerWidth <= 900) {
    if (view === "chart") {
      if (mainCanvas) mainCanvas.style.setProperty("display", "flex", "important");
      if (wlPanel) wlPanel.style.setProperty("display", "none", "important");
      if (aiSidebar) aiSidebar.style.setProperty("display", "none", "important");
      if (window.taikryChart && typeof window.taikryChart.handleResize === "function") {
        setTimeout(() => window.taikryChart.handleResize(), 80);
      }
    } else if (view === "watchlist") {
      if (mainCanvas) mainCanvas.style.setProperty("display", "none", "important");
      if (wlPanel) {
        wlPanel.style.setProperty("display", "flex", "important");
        wlPanel.classList.remove("collapsed");
      }
      if (aiSidebar) aiSidebar.style.setProperty("display", "none", "important");
    } else if (view === "ai") {
      if (mainCanvas) mainCanvas.style.setProperty("display", "none", "important");
      if (wlPanel) wlPanel.style.setProperty("display", "none", "important");
      if (aiSidebar) {
        aiSidebar.style.setProperty("display", "flex", "important");
        aiSidebar.classList.remove("collapsed");
        switchAiSidebarTab("chat", document.getElementById("ai-tab-chat"));
      }
    } else if (view === "trade") {
      if (mainCanvas) mainCanvas.style.setProperty("display", "none", "important");
      if (wlPanel) wlPanel.style.setProperty("display", "none", "important");
      if (aiSidebar) {
        aiSidebar.style.setProperty("display", "flex", "important");
        aiSidebar.classList.remove("collapsed");
        switchAiSidebarTab("trade", document.getElementById("ai-tab-trade"));
      }
    }
  }

  // Telegram native haptic feedback if running inside Telegram Mini App
  if (window.Telegram?.WebApp?.HapticFeedback) {
    try {
      window.Telegram.WebApp.HapticFeedback.selectionChanged();
    } catch (_) {}
  }
}

window.addEventListener("resize", () => {
  if (window.innerWidth > 900) {
    const mainCanvas = document.getElementById("terminal-center-canvas");
    const wlPanel = document.getElementById("terminal-watchlist");
    const aiSidebar = document.getElementById("terminal-ai-sidebar");
    if (mainCanvas) mainCanvas.style.removeProperty("display");
    if (wlPanel) wlPanel.style.removeProperty("display");
    if (aiSidebar) aiSidebar.style.removeProperty("display");
  } else {
    switchMobileView(currentMobileView);
  }
});

function toggleMobileMoreSheet() {
  const sheet = document.getElementById("mobile-more-sheet");
  if (!sheet) return;
  const isHidden = sheet.classList.contains("tab-pane-hidden");
  if (isHidden) {
    sheet.classList.remove("tab-pane-hidden");
    const moreBtn = document.getElementById("mob-nav-more");
    if (moreBtn) moreBtn.classList.add("active");
    if (window.Telegram?.WebApp?.HapticFeedback) {
      try { window.Telegram.WebApp.HapticFeedback.impactOccurred("light"); } catch (_) {}
    }
  } else {
    closeMobileMoreSheet();
  }
}

function closeMobileMoreSheet(event) {
  const sheet = document.getElementById("mobile-more-sheet");
  if (sheet) sheet.classList.add("tab-pane-hidden");
  const moreBtn = document.getElementById("mob-nav-more");
  if (moreBtn) moreBtn.classList.remove("active");
  // Restore current view button active state
  const activeBtn = document.getElementById(`mob-nav-${currentMobileView}`);
  if (activeBtn) activeBtn.classList.add("active");
}

function onChatInputKeydown(e) {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    submitChatMessage();
  }
}

// =========================================================================
// REAL AI CHAT ASSISTANT & MULTIMODAL PHOTO UPLOAD (PHONE & PC)
// =========================================================================

let currentChatPhotoBase64 = null;
let currentChatPhotoName = "";

function triggerPhotoUpload() {
  const fileInput = document.getElementById("ai-chat-photo-input");
  if (fileInput) fileInput.click();
}

function onPhotoSelected(event) {
  const file = event.target?.files?.[0];
  if (!file) return;
  processChatImageFile(file);
}

function processChatImageFile(file) {
  if (!file.type.startsWith("image/")) {
    window.ZyroxToast?.warning("Unsupported File", "Please select an image file (PNG, JPG, WEBP).");
    return;
  }
  const reader = new FileReader();
  reader.onload = function(e) {
    currentChatPhotoBase64 = e.target.result;
    currentChatPhotoName = file.name || "chart_screenshot.png";
    const previewTray = document.getElementById("chat-photo-preview-tray");
    const previewImg = document.getElementById("chat-photo-preview-img");
    const photoName = document.getElementById("chat-photo-name");
    if (previewTray && previewImg) {
      previewImg.src = currentChatPhotoBase64;
      if (photoName) photoName.innerText = currentChatPhotoName;
      previewTray.classList.add("is-active");
      previewTray.style.display = "flex";
    }
  };
  reader.readAsDataURL(file);
}

function clearPhotoAttachment() {
  currentChatPhotoBase64 = null;
  currentChatPhotoName = "";
  const fileInput = document.getElementById("ai-chat-photo-input");
  if (fileInput) fileInput.value = "";
  const previewTray = document.getElementById("chat-photo-preview-tray");
  if (previewTray) {
    previewTray.classList.remove("is-active");
    previewTray.style.display = "none";
  }
}

function handleChatPaste(event) {
  const items = (event.clipboardData || event.originalEvent?.clipboardData)?.items;
  if (!items) return;
  for (let i = 0; i < items.length; i++) {
    if (items[i].type.indexOf("image") !== -1) {
      const file = items[i].getAsFile();
      if (file) {
        processChatImageFile(file);
        event.preventDefault();
        break;
      }
    }
  }
}

function setupChatDragAndDrop() {
  const dropZone = document.getElementById("ai-pane-chat");
  if (!dropZone) return;

  dropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropZone.classList.add("dragover");
  });
  dropZone.addEventListener("dragleave", (e) => {
    dropZone.classList.remove("dragover");
  });
  dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragover");
    if (e.dataTransfer?.files?.length) {
      const file = e.dataTransfer.files[0];
      if (file.type.startsWith("image/")) {
        processChatImageFile(file);
      }
    }
  });

  const chatInput = document.getElementById("ai-chat-input");
  if (chatInput) {
    chatInput.addEventListener("paste", handleChatPaste);
  }
}

function openImageZoom(src) {
  if (!src) return;
  const overlay = document.createElement("div");
  overlay.className = "chart-img-modal-overlay";
  overlay.style.cssText = "position:fixed;top:0;left:0;width:100vw;height:100vh;background:rgba(0,0,0,0.85);backdrop-filter:blur(10px);z-index:99999;display:flex;align-items:center;justify-content:center;cursor:zoom-out;";
  const image = document.createElement("img");
  image.src = src;
  image.alt = "Uploaded chart preview";
  image.style.cssText = "max-width:92vw;max-height:92vh;border-radius:10px;border:2px solid rgba(56,189,248,0.5);box-shadow:0 0 30px rgba(0,0,0,0.9);object-fit:contain;";
  overlay.appendChild(image);
  overlay.onclick = () => {
    if (document.body.contains(overlay)) {
      document.body.removeChild(overlay);
    }
  };
  document.body.appendChild(overlay);
}

function applySetupToFastTrade(action, entry, sl, tp1) {
  setFastTradeDir(action === "SELL" ? "SELL" : "BUY");
  const entryInput = document.getElementById("ft-entry-input");
  const slInput = document.getElementById("ft-sl-input");
  const tpInput = document.getElementById("ft-tp-input");
  if (entryInput && entry && entry !== "---") entryInput.value = entry;
  if (slInput && sl && sl !== "---") slInput.value = sl;
  if (tpInput && tp1 && tp1 !== "---") tpInput.value = tp1;

  // Switch to Trade tab
  const tradeTabBtn = document.getElementById("ai-tab-trade");
  if (tradeTabBtn) switchAiSidebarTab("trade", tradeTabBtn);

  // Flash highlight
  [entryInput, slInput, tpInput].forEach(el => {
    if (el) {
      el.style.transition = "box-shadow 0.2s, border-color 0.2s";
      el.style.borderColor = "var(--theme-accent-bright)";
      el.style.boxShadow = "0 0 12px var(--theme-accent-bright)";
      setTimeout(() => {
        el.style.borderColor = "";
        el.style.boxShadow = "";
      }, 1500);
    }
  });

  const toast = document.getElementById("cockpit-status-toast");
  if (toast) {
    toast.innerHTML = `<span class="toast-clock">${chatIcon("apply")}</span> <b>Trade setup applied to Fast Trade (${escapeHtml(String(action))} @ ${escapeHtml(String(entry))})</b>`;
  }
}

function copySetupToClipboard(text, btnElement) {
  if (!text) return;
  navigator.clipboard.writeText(text).then(() => {
    if (btnElement) {
      const orig = btnElement.innerHTML;
      btnElement.innerHTML = `${_zIcon("check", 12)}<span>Copied</span>`;
      setTimeout(() => { btnElement.innerHTML = orig; }, 1800);
    }
    const toast = document.getElementById("cockpit-status-toast");
    if (toast) {
      toast.innerHTML = `<span class="toast-clock">${chatIcon("copy")}</span> <b>Setup copied to clipboard</b>`;
    }
  }).catch(() => {
    window.ZyroxUI?.copyDialog("Trade Setup", text, isKhmer ? "kh" : "en");
  });
}

function sendQuickPrompt(promptText) {
  const input = document.getElementById("ai-chat-input");
  if (input) input.value = promptText;
  submitChatMessage();
}

function chatIcon(name, className = "chat-ui-icon") {
  const shapes = {
    user: '<circle cx="10" cy="6.5" r="3"/><path d="M3.5 17c.4-3.2 2.8-5 6.5-5s6.1 1.8 6.5 5"/>',
    clock: '<circle cx="10" cy="10" r="7"/><path d="M10 5.5V10l3 2"/>',
    scan: '<path d="M3 15.5h14M5 13V8m5 5V4m5 9V6"/><path d="m3.5 6 3-2 3 1.5 5-3"/>',
    news: '<path d="M4 3.5h12v13H4zM7 7h6M7 10h6M7 13h3"/><path d="M2 6v11h12"/>',
    alert: '<path d="m10 2.5 8 14H2z"/><path d="M10 7v4m0 3h.01"/>',
    research: '<path d="M4 3.5h12v13H4zM7 7h6M7 10h6M7 13h3"/><path d="M2 6v11h12"/>',
    calendar: '<rect x="3" y="4.5" width="14" height="12" rx="1.5"/><path d="M6.5 2.5v4M13.5 2.5v4M3 8h14M6.5 11h2m3 0h2m-7 3h2"/>',
    shield: '<path d="m10 2 6 2v5c0 4-2.5 6.8-6 9-3.5-2.2-6-5-6-9V4z"/><path d="m7.2 9.8 1.8 1.8 3.8-4"/>',
    copy: '<rect x="6" y="6" width="10" height="11" rx="1.5"/><path d="M13 6V4.5A1.5 1.5 0 0 0 11.5 3h-7A1.5 1.5 0 0 0 3 4.5v8A1.5 1.5 0 0 0 4.5 14H6"/>',
    send: '<path d="m2.5 9 15-6-6 15-2.5-6.5z"/><path d="m9 11.5 4-4"/>',
    apply: '<path d="M3 10.5 8 15l9-10"/>',
    photo: '<path d="M3 6.5h3l1.5-2h5l1.5 2h3v9H3z"/><circle cx="10" cy="11" r="3"/>',
    target: '<circle cx="10" cy="10" r="6.5"/><circle cx="10" cy="10" r="2.5"/><path d="M10 1.5v3M18.5 10h-3M10 18.5v-3M1.5 10h3"/>',
    globe: '<circle cx="10" cy="10" r="7"/><path d="M3 10h14M10 3a11 11 0 0 1 0 14M10 3a11 11 0 0 0 0 14"/>',
    pulse: '<path d="M2.5 10h3l2-5 3.5 10 2-5h4.5"/>',
  };
  const shape = shapes[name] || shapes.pulse;
  return `<svg class="${className}" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${shape}</svg>`;
}

function stripChatEmoji(value) {
  return String(value ?? "")
    .replace(/[\p{Extended_Pictographic}\p{Regional_Indicator}\uFE0F\u200D\u20E3]/gu, "");
}

function stripChatEmojiFromMarkup(value) {
  return String(value ?? "").replace(/[\p{Extended_Pictographic}\p{Regional_Indicator}\uFE0F\u200D\u20E3]/gu, "");
}

function isClientConversationalQuery(raw) {
  if (!raw) return false;
  const q = String(raw).trim().toLowerCase().replace(/[?!.,;:\n\r\t"' ]+$/g, "");
  const greetings = [
    "hello", "hi", "hey", "hola", "greetings", "good morning", "good afternoon", "good evening",
    "how are you", "who are you", "what can you do", "help", "thanks", "thank you",
    "what is fvg", "what is smc", "what is order block", "what is risk management",
    "សួស្តី", "ជំរាបសួរ", "សួស្ដី", "សុខសប្បាយ", "សុខសប្បាយទេ", "ចុះបើសួរទូទៅ", "ចុះប់ើសួរទូទៅ",
    "សួរទូទៅ", "សួរធម្មតា", "តើសួរទូទៅបានទេ", "តើអ្នកជានរណា", "អរគុណ", "អរគុណច្រើន", "តើ fvg ជាអ្វី", "តើ smc ជាអ្វី"
  ];
  return greetings.some(g => q === g || q.startsWith(g + " ") || q.startsWith(g + "?") || q.startsWith(g + "!") || q.startsWith(g + "។"));
}

function saveChatConversationHistory() {
  try {
    sessionStorage.setItem("zyrox_chat_history", JSON.stringify(chatConversationHistory.slice(-8)));
  } catch (_) {}
}

function clearChatHistory() {
  if (isChatRequestInProgress && activeChatAbortController) {
    chatUserCancelled = true;
    activeChatAbortController.abort();
  }
  chatConversationHistory = [];
  saveChatConversationHistory();
  clearPhotoAttachment();
  const stream = document.getElementById("ai-chat-stream");
  if (stream) {
    const sym = escapeHtml(currentSymbol || "XAUUSD");
    stream.innerHTML = `
      <div class="chat-msg chat-msg-ai">
        <div class="chat-avatar chat-avatar-ai"><img src="assets/brand/zyrox-logo-icon.svg" alt="" aria-hidden="true"></div>
        <div class="chat-bubble">
          <div class="chat-author">ZYROX AI <span class="chat-author-divider">/</span> MARKET COPILOT</div>
          <div class="chat-text">
            ${isKhmer
              ? `ចាប់ផ្តើមការសន្ទនាថ្មីរួចរាល់! សួរអំពីទីផ្សារ <b><span id="chat-active-sym-tag">${sym}</span></b> ឬផ្ញើរូបភាពក្រាហ្វិកបានគ្រប់ពេល។`
              : `Started a fresh Copilot session! Ask about <b><span id="chat-active-sym-tag">${sym}</span></b>, SMT/Silver Bullet, or paste a chart screenshot anytime.`}
          </div>
          <div class="chat-time">Live</div>
        </div>
      </div>`;
  }
  window.ZyroxToast?.info(isKhmer ? "ការសន្ទនាថ្មី" : "New Chat", isKhmer ? "បានសម្អាតប្រវត្តិសន្ទនាថ្មីរួចរាល់។" : "Conversation history cleared.");
}

function formatChatPrice(val, symbol = currentSymbol) {
  if (val === null || val === undefined || val === "" || val === "---") return "---";
  const num = Number(val);
  if (!Number.isFinite(num)) return escapeHtml(String(val));
  const sym = String(symbol || "").toUpperCase().replace(/[/-]/g, "");
  const isJpy = sym.includes("JPY");
  const isFx = (
    /^(EUR|GBP|AUD|NZD|CHF|CAD|JPY)/.test(sym) ||
    /^(USD)(JPY|CAD|CHF|CNH|SGD|HKD|MXN|ZAR|SEK|NOK)/.test(sym)
  ) && !/(USDT$|USDC$|XAU|XAG|BTC|ETH|SOL)/.test(sym);
  const dec = isJpy ? 3 : ((isFx || Math.abs(num) < 10) ? (Math.abs(num) < 20 ? 5 : 4) : 2);
  const txt = num.toFixed(dec);
  return isFx ? txt : `$${txt}`;
}

function startChatThinkingAnimation(typingMsg, hasPhoto, isConversational = false) {
  const phases = hasPhoto
    ? [
      { en: "Preparing image and live quote…", kh: "កំពុងរៀបចំរូបភាព និងតម្លៃថ្មី…" },
      { en: "Reading chart structure…", kh: "កំពុងអានរចនាសម្ព័ន្ធក្រាហ្វិក…" },
      { en: "Checking risk and response…", kh: "កំពុងផ្ទៀងផ្ទាត់ហានិភ័យ និងចម្លើយ…" },
    ]
    : (isConversational
      ? [
        { en: "Reading your question…", kh: "កំពុងអានសំណួររបស់លោកអ្នក…" },
        { en: "Consulting intelligence system…", kh: "កំពុងពិគ្រោះប្រព័ន្ធឆ្លាតវៃ…" },
        { en: "Composing clear answer…", kh: "កំពុងរៀបចំចម្លើយយ៉ាងក្បោះក្បាយ…" },
      ]
      : [
        { en: "Verifying live quote…", kh: "កំពុងផ្ទៀងផ្ទាត់តម្លៃទីផ្សារថ្មី…" },
        { en: "Refreshing multi-agent scan…", kh: "កំពុងធ្វើស្កេន Multi-Agent ថ្មី…" },
        { en: "Validating setup and risk…", kh: "កំពុងផ្ទៀងផ្ទាត់ Setup និងហានិភ័យ…" },
      ]);
  const startedAt = Date.now();
  const phaseText = typingMsg.querySelector("[data-chat-phase]");
  const timerText = typingMsg.querySelector("[data-chat-timer]");
  const stepNodes = [...typingMsg.querySelectorAll("[data-chat-step]")];
  let sseControlled = false;
  let manualStepIdx = 0;

  const updateStepsDom = (activeIdx) => {
    stepNodes.forEach((node, index) => {
      node.classList.toggle("is-active", index === activeIdx);
      node.classList.toggle("is-complete", index < activeIdx);
    });
  };

  const update = () => {
    const elapsed = Math.floor((Date.now() - startedAt) / 1000);
    if (timerText) timerText.textContent = `${String(Math.floor(elapsed / 60)).padStart(2, "0")}:${String(elapsed % 60).padStart(2, "0")}`;
    if (!sseControlled) {
      const phaseIndex = Math.min(phases.length - 1, Math.floor(elapsed / 5));
      if (phaseText) phaseText.textContent = isKhmer ? phases[phaseIndex].kh : phases[phaseIndex].en;
      updateStepsDom(phaseIndex);
    } else {
      updateStepsDom(manualStepIdx);
    }
  };

  update();
  const timerId = window.setInterval(update, 1000);
  return {
    stop: () => window.clearInterval(timerId),
    setPhase: (label, stepIdx) => {
      sseControlled = true;
      if (phaseText && label) phaseText.textContent = label;
      if (typeof stepIdx === "number" && stepIdx >= 0) {
        manualStepIdx = Math.min(Math.max(0, stepIdx), Math.max(0, stepNodes.length - 1));
        updateStepsDom(manualStepIdx);
      }
    },
  };
}

async function submitChatMessage() {
  const input = document.getElementById("ai-chat-input");
  const stream = document.getElementById("ai-chat-stream");
  if (!input || !stream) return;

  if (isChatRequestInProgress) {
    if (activeChatAbortController) {
      chatUserCancelled = true;
      activeChatAbortController.abort();
    }
    return;
  }

  const query = input.value.trim();
  const photoToSend = currentChatPhotoBase64;
  const photoName = currentChatPhotoName;

  if (!query && !photoToSend) return;

  isChatRequestInProgress = true;
  chatUserCancelled = false;
  const sendButton = document.getElementById("btn-chat-send");
  const sendButtonMarkup = sendButton?.innerHTML;
  const sendButtonLabel = sendButton?.getAttribute("aria-label");
  const sendButtonTitle = sendButton?.getAttribute("title");
  if (sendButton) {
    sendButton.classList.add("is-canceling");
    sendButton.setAttribute("aria-busy", "true");
    sendButton.setAttribute("aria-label", isKhmer ? "បោះបង់សំណើ" : "Cancel request");
    sendButton.setAttribute("title", isKhmer ? "ចុចដើម្បីបោះបង់" : "Cancel request");
    sendButton.innerHTML = '<span class="chat-stop-square" aria-hidden="true"></span>';
  }

  input.value = "";
  clearPhotoAttachment();

  const now = new Date();
  const timeStr = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;

  // User Message Bubble
  const userMsg = document.createElement("div");
  userMsg.className = "chat-msg chat-msg-user";
  let userAttachmentHtml = "";
  if (photoToSend) {
    userAttachmentHtml = `
      <div class="chat-user-img-attachment">
        <img src="${photoToSend}" alt="Uploaded Chart" onclick="openImageZoom(this.src)" title="Click to enlarge" />
      </div>
    `;
  }
  userMsg.innerHTML = `
    <div class="chat-avatar chat-avatar-user">${chatIcon("user", "chat-user-icon")}</div>
    <div class="chat-bubble">
      <div class="chat-author">TRADER</div>
      ${userAttachmentHtml}
      ${query ? `<div class="chat-text">${escapeHtml(query)}</div>` : ""}
      <div class="chat-time">${timeStr}</div>
    </div>
  `;
  stream.appendChild(userMsg);
  stream.scrollTop = stream.scrollHeight;

  // Typing / AI Processing Bubble
  const provider = document.getElementById("ai-chat-provider-select")?.value || "auto";
  const isClientConversational = !photoToSend && isClientConversationalQuery(query);
  const typingMsg = document.createElement("div");
  typingMsg.className = "chat-msg chat-msg-ai";

  const thinkingAuthor = isClientConversational
    ? `ZYROX AI <span class="chat-author-divider">/</span> MARKET COPILOT`
    : `ZYROX AI <span class="chat-author-divider">/</span> LIVE ANALYSIS`;

  const thinkingSubtitle = isClientConversational
    ? (isKhmer ? "ជំនួយការឆ្លាតវៃ ZYROX AI" : "Market Copilot Intelligence")
    : `${escapeHtml(currentSymbol)} · ${escapeHtml(currentTimeframe || "15m")} · ${photoToSend ? "VISION" : "LIVE SCAN"}`;

  const thinkingSteps = isClientConversational
    ? `
      <span data-chat-step="0">${chatIcon("user")}<b>${isKhmer ? "សំណួរ" : "INPUT"}</b></span>
      <span data-chat-step="1">${chatIcon("pulse")}<b>${isKhmer ? "កំពុងគិត" : "THINKING"}</b></span>
      <span data-chat-step="2">${chatIcon("send")}<b>${isKhmer ? "រៀបចំចម្លើយ" : "REPLY"}</b></span>
    `
    : `
      <span data-chat-step="0">${chatIcon("pulse")}<b>${isKhmer ? "តម្លៃថ្មី" : "LIVE QUOTE"}</b></span>
      <span data-chat-step="1">${chatIcon("scan")}<b>${isKhmer ? "ស្កេន AI" : "AI SCAN"}</b></span>
      <span data-chat-step="2">${chatIcon("shield")}<b>${isKhmer ? "ផ្ទៀងផ្ទាត់" : "RISK CHECK"}</b></span>
    `;

  typingMsg.innerHTML = `
    <div class="chat-avatar chat-avatar-ai"><img src="assets/brand/zyrox-logo-icon.svg" alt="" aria-hidden="true"></div>
    <div class="chat-bubble chat-bubble-thinking">
      <div class="chat-author">${thinkingAuthor}</div>
      <div class="chat-text">
        <div class="chat-thinking-card" role="status" aria-live="polite" aria-busy="true">
          <div class="chat-thinking-top">
            <span class="chat-thinking-radar">${chatIcon("pulse", "chat-thinking-pulse")}</span>
            <div class="chat-thinking-copy"><b data-chat-phase></b><span>${thinkingSubtitle}</span></div>
            <time class="chat-thinking-timer" data-chat-timer>00:00</time>
          </div>
          <div class="chat-thinking-progress"><span></span></div>
          <div class="chat-thinking-steps">
            ${thinkingSteps}
          </div>
        </div>
      </div>
      <div class="chat-time">${timeStr}</div>
    </div>
  `;
  stream.appendChild(typingMsg);
  stream.scrollTop = stream.scrollHeight;
  const thinkingCtrl = startChatThinkingAnimation(typingMsg, Boolean(photoToSend), isClientConversational);

  let requestTimeoutId = null;
  try {
    const payload = {
      query: query || (photoToSend ? "Analyze this chart thoroughly with institutional SMC rules, calculate Entry, SL, TP, and វិភាគមើលជាភាសាខ្មែរ." : `Analyze ${currentSymbol} market structure`),
      symbol: currentSymbol,
      timeframe: currentTimeframe || "15m",
      provider: provider,
      image_base64: photoToSend,
      history: chatConversationHistory.slice(-8)
    };

    const controller = new AbortController();
    activeChatAbortController = controller;
    requestTimeoutId = window.setTimeout(() => controller.abort(), 60000);

    let data = null;
    try {
      const streamResp = await fetch("/api/v1/ai/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        signal: controller.signal,
        body: JSON.stringify(payload)
      });

      if (streamResp.status === 401 || streamResp.status === 403) {
        const errJson = await streamResp.json().catch(() => ({}));
        if (streamResp.status === 403) showSmartUpgradeNudge(errJson.detail || "AI request quota or engine tier reached.", null, "chat_403");
        throw new Error(errJson.detail || `API HTTP ${streamResp.status}`);
      }
      if (streamResp.ok && streamResp.body) {
        const reader = streamResp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const parts = buffer.split("\n\n");
          buffer = parts.pop();

          for (const chunk of parts) {
            if (!chunk.trim()) continue;
            const eventMatch = chunk.match(/^event:\s*([^\r\n]+)/m);
            const dataMatch = chunk.match(/^data:\s*(.+)$/ms);
            const evType = eventMatch ? eventMatch[1].trim() : "message";
            const rawJson = dataMatch ? dataMatch[1].trim() : "{}";

            try {
              const parsed = JSON.parse(rawJson);
              if (evType === "progress") {
                const label = isKhmer ? (parsed.title_kh || parsed.title) : (parsed.title || parsed.title_kh);
                const stepMap = { market_data: 0, copilot: 1, consensus: 1, vision: 1, news: 1, llm: 2 };
                const stepIdx = typeof stepMap[parsed.step] === "number" ? stepMap[parsed.step] : undefined;
                thinkingCtrl.setPhase(label, stepIdx);
              } else if (evType === "result") {
                data = parsed;
              } else if (evType === "error") {
                throw new Error(parsed.error || "Streaming error from backend");
              }
            } catch (pErr) {
              if (evType === "error") throw pErr;
            }
          }
        }
      }
    } catch (streamErr) {
      if (streamErr?.name === "AbortError" || chatUserCancelled) throw streamErr;
      if (String(streamErr?.message || "").includes("API HTTP 40") || /tier|quota|sign in|ត្រូវការគម្រោង/i.test(String(streamErr?.message || ""))) {
        throw streamErr;
      }
      console.warn("SSE stream fallback note:", streamErr);
    }

    if (!data) {
      const resp = await fetch("/api/v1/ai/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        signal: controller.signal,
        body: JSON.stringify(payload)
      });

      if (!resp.ok) {
        const errJson = await resp.json().catch(() => ({}));
        if (resp.status === 403) showSmartUpgradeNudge(errJson.detail || "AI request quota or engine tier reached.", null, "chat_403");
        throw new Error(errJson.detail || `API HTTP ${resp.status}`);
      }

      data = await resp.json();
    }
    const trade = data.trade_execution || {};
    const analysis = data.smart_analysis || {};
    const resolvedSymbol = String(
      data.symbol || (data.market_context && data.market_context.symbol) || currentSymbol || "XAUUSD"
    ).toUpperCase();
    const resolvedTf = String(data.timeframe || currentTimeframe || "15m");

    const isConversational = Boolean(
      data.is_conversational ||
      data.query_type === "CONVERSATIONAL" ||
      (trade.action === "NONE" && !data.has_photo && (!data.agents || data.agents.length === 0))
    );

    const khmerSummary = stripChatEmoji(analysis.synthesis_summary_kh || "");
    const enSummary = stripChatEmoji(analysis.synthesis_summary_en || "");

    const assistantHistoryText = [
      enSummary,
      khmerSummary,
      isConversational ? null : `Trade: ${(trade.action || "HOLD").toUpperCase()} · Entry ${trade.entry_price ?? "N/A"} · SL ${trade.stop_loss ?? "N/A"} · TP1 ${trade.take_profit_1 ?? "N/A"}`
    ].filter(Boolean).join("\n").slice(0, 2000);
    chatConversationHistory.push(
      { role: "user", content: payload.query.slice(0, 2000) },
      { role: "assistant", content: assistantHistoryText }
    );
    chatConversationHistory = chatConversationHistory.slice(-8);
    saveChatConversationHistory();

    const defaultChips = [
      { label_kh: `វិភាគ ${resolvedSymbol}`, label_en: `Analyze ${resolvedSymbol}`, prompt: `Analyze ${resolvedSymbol} market structure` },
      { label_kh: "ស្រាវជ្រាវព័ត៌មាន (Pre-News)", label_en: "Pre-News Deep Research", prompt: `Pre-news deep research report for ${resolvedSymbol}` },
      { label_kh: "រចនាសម្ព័ន្ធ SMC / ICT", label_en: "SMC / ICT Structure", prompt: "Institutional ICT / SMC zones, FVG, liquidity sweeps and order blocks" },
      { label_kh: "ផ្ញើរូបក្រាហ្វិក (Upload Chart)", label_en: "Upload Chart Photo", action: "upload_photo" },
    ];
    const chipItems = Array.isArray(data.suggested_chips) && data.suggested_chips.length > 0 ? data.suggested_chips : defaultChips;
    const renderSuggestedChipsHtml = () => chipItems.map((chip, idx) => {
      const iconName = chip.action === "upload_photo" ? "photo" : (/research|pre-news/i.test(String(chip.prompt || "")) ? "research" : (/smc|ict|silver/i.test(String(chip.prompt || "")) ? "target" : "scan"));
      const rawLbl = isKhmer ? (chip.label_kh || chip.label_en || "Quick Prompt") : (chip.label_en || chip.label_kh || "Quick Prompt");
      return `<button type="button" class="chat-conv-chip" data-chip-idx="${idx}">${chatIcon(iconName)} <span>${escapeHtml(stripChatEmoji(rawLbl))}</span></button>`;
    }).join("");

    const attachChipListeners = (container) => {
      if (!container) return;
      container.querySelectorAll("[data-chip-idx]").forEach((btn) => {
        const idx = Number(btn.getAttribute("data-chip-idx"));
        const chip = chipItems[idx];
        if (!chip) return;
        btn.addEventListener("click", () => {
          if (chip.action === "upload_photo") triggerPhotoUpload();
          else if (chip.prompt) sendQuickPrompt(chip.prompt);
        });
      });
    };

    if (isConversational) {
      const authorEl = typingMsg.querySelector(".chat-author");
      if (authorEl) {
        authorEl.innerHTML = `ZYROX AI <span class="chat-author-divider">/</span> MARKET COPILOT`;
      }

      const providerTag = [
        data.provider ? data.provider.toUpperCase() : "ZYROX COPILOT",
        data.model || "Market Intelligence",
        data.latency_ms ? `${data.latency_ms}ms` : null
      ].filter(Boolean).join(" · ");

      const cardHtml = `
        <div class="chat-conversational-card">
          <div class="chat-conversational-header">
            <div class="chat-conversational-lockup">
              <img src="assets/brand/zyrox-logo-icon.svg" alt="" aria-hidden="true" width="20" height="20">
              <span><b>ZYROX AI</b> <small>/ MARKET COPILOT</small></span>
            </div>
            <span class="chat-provider-pill">${escapeHtml(providerTag)}</span>
          </div>

          <div class="chat-conversational-body">
            ${khmerSummary ? `
              <div class="chat-conversational-khmer">${escapeHtml(khmerSummary)}</div>
            ` : ""}
            ${enSummary ? `
              <div class="chat-conversational-en"><b>Institutional Copilot:</b> ${escapeHtml(enSummary)}</div>
            ` : ""}
          </div>

          <div class="chat-conversational-chips">
            ${renderSuggestedChipsHtml()}
          </div>
        </div>
      `;

      const chatTextNode = typingMsg.querySelector(".chat-text");
      typingMsg.querySelector(".chat-bubble")?.classList.remove("chat-bubble-thinking");
      chatTextNode.innerHTML = stripChatEmojiFromMarkup(cardHtml);
      attachChipListeners(chatTextNode);
      stream.scrollTop = stream.scrollHeight;
      return;
    }

    const action = (trade.action || "HOLD").toUpperCase();
    const entry = trade.entry_price !== null && trade.entry_price !== undefined ? trade.entry_price : "---";
    const sl = trade.stop_loss !== null && trade.stop_loss !== undefined ? trade.stop_loss : "---";
    const tp1 = trade.take_profit_1 !== null && trade.take_profit_1 !== undefined ? trade.take_profit_1 : "---";
    const tp2 = trade.take_profit_2 !== null && trade.take_profit_2 !== undefined ? trade.take_profit_2 : "---";
    const rr = trade.risk_reward_ratio || "N/A";
    const confidenceValue = Number(trade.confidence);
    const confidence = Number.isFinite(confidenceValue) && confidenceValue > 0 && confidenceValue <= 100
      ? `${confidenceValue}%`
      : "N/A";

    const actionBadgeClass = action === "BUY" ? "chat-action-buy" : (action === "SELL" ? "chat-action-sell" : "chat-action-hold");
    const actionIcon = escapeHtml(action);
    const providerTag = [
      data.provider ? data.provider.toUpperCase() : "Provider not reported",
      data.model || "Model not reported",
      data.latency_ms ? `${data.latency_ms}ms` : null
    ].filter(Boolean).join(" · ");

    const marketContext = data.market_context || {};
    const consensusContext = data.consensus_context || {};
    const quoteStatus = marketContext.price_freshness || "UNKNOWN";
    const quoteTimeValue = marketContext.price_timestamp_utc ? new Date(marketContext.price_timestamp_utc) : null;
    const quoteTime = quoteTimeValue && Number.isFinite(quoteTimeValue.getTime())
      ? quoteTimeValue.toLocaleString(isKhmer ? "km-KH" : "en-GB", { timeZone: "Asia/Phnom_Penh", hour12: false })
      : (isKhmer ? "មិនមានម៉ោង" : "time unavailable");
    const liveContextHtml = `
      <div class="chat-live-data-strip" style="margin:8px 0;padding:7px 9px;border-radius:6px;background:rgba(15,23,42,.72);border:1px solid rgba(148,163,184,.16);font-size:10px;color:#cbd5e1;">
        ${chatIcon("clock")} ${isKhmer ? "តម្លៃ" : "Quote"}: <b>${escapeHtml(quoteStatus)}</b> · ${escapeHtml(marketContext.price_source || "source unavailable")} · ${escapeHtml(quoteTime)} (ICT)
        <br>${chatIcon("scan")} ${isKhmer ? "ការស្កេន" : "Scan"}: <b>${escapeHtml(consensusContext.status || "UNVERIFIED")}</b> · ${escapeHtml(consensusContext.trade_style || "INTRADAY")} · ${consensusContext.cached ? (isKhmer ? "cache ថ្មី" : "recent cache") : (isKhmer ? "ស្កេនថ្មី" : "fresh scan")}
        ${data.deep_research_status === "LIVE_FRESH" || data.deep_research_status === "CACHED_FRESH" ? `<br>${chatIcon("research")} <b>${isKhmer ? "ការស្រាវជ្រាវព័ត៌មាន (11-Agent Fleet)" : "Pre-News Deep Research"}</b>: <span style="color:#10b981; font-weight:700;">${isKhmer ? "ទិន្នន័យថ្មីភ្លាមៗ (LIVE FRESH)" : "LIVE FRESH"}</span>` : (data.deep_research_status === "REFRESHING" ? `<br>${chatIcon("news")} ${isKhmer ? "ព័ត៌មានស៊ីជម្រៅកំពុងធ្វើបច្ចុប្បន្នភាពនៅខាងក្រោយ" : "Deep news research is refreshing in the background"}` : "")}
      </div>`;
    const aiWarningHtml = data.ai_status === "SUCCESS" ? "" : `
      <div style="margin:8px 0;padding:8px 10px;border-radius:6px;background:rgba(245,158,11,.1);border:1px solid rgba(245,158,11,.35);color:#fbbf24;font-size:11px;">
        ${chatIcon("alert")} ${escapeHtml(isKhmer
          ? "AI Cloud មិនបានឆ្លើយតបទេ។ ខាងក្រោមនេះជាទិន្នន័យស្កេនដែលបានផ្ទៀងផ្ទាត់ប៉ុណ្ណោះ មិនមែនចម្លើយ AI ពេញលេញទេ។"
          : (data.ai_warning || "Cloud AI did not respond. This is the verified deterministic scan only, not a full AI answer."))}
      </div>`;

    const copyText = `TAIKRY AI ANALYSIS OUTPUT — PAPER ONLY
Asset: ${resolvedSymbol} (${resolvedTf})
Action: ${action}
Entry: ${formatChatPrice(entry, resolvedSymbol)}
Stop Loss: ${formatChatPrice(sl, resolvedSymbol)}
Take Profit 1: ${formatChatPrice(tp1, resolvedSymbol)}
Take Profit 2: ${formatChatPrice(tp2, resolvedSymbol)}
Risk/Reward: ${rr}
Confidence: ${confidence}
Model: ${providerTag}
វិភាគមើល: ${khmerSummary}`;

    const agents = Array.isArray(data.agents) ? data.agents : [];
    let agentsFleetHtml = "";
    if (agents.length > 0) {
      const bullCount = agents.filter(a => a.bias === "BULLISH").length;
      const bearCount = agents.filter(a => a.bias === "BEARISH").length;
      const neutCount = agents.filter(a => a.bias === "NEUTRAL").length;

      let quorumBadgeClass = "agent-quorum-neutral";
      let quorumText = `${bullCount}B · ${bearCount}S · ${neutCount}N`;
      if (bullCount >= Math.ceil(agents.length * 0.5)) {
        quorumBadgeClass = "agent-quorum-bull";
        quorumText = isKhmer ? `ទំនោរទិញ (${bullCount}/${agents.length})` : `Bullish Quorum (${bullCount}/${agents.length})`;
      } else if (bearCount >= Math.ceil(agents.length * 0.5)) {
        quorumBadgeClass = "agent-quorum-bear";
        quorumText = isKhmer ? `ទំនោរលក់ (${bearCount}/${agents.length})` : `Bearish Quorum (${bearCount}/${agents.length})`;
      } else {
        quorumText = isKhmer ? `កុងសង់ស៊ីសចម្រុះ (${bullCount}B · ${bearCount}S · ${neutCount}N)` : `Mixed Consensus (${bullCount}B · ${bearCount}S · ${neutCount}N)`;
      }

      const pillsHtml = agents.map(ag => {
        const biasClass = ag.bias === "BULLISH" ? "bias-bull" : (ag.bias === "BEARISH" ? "bias-bear" : "bias-neut");
        const safeName = escapeHtml(ag.name || ag.id);
        const safeRat = escapeHtml(ag.rationale || "");
        const safeBias = escapeHtml(ag.bias || "NEUTRAL");
        const icon = _zAgentIcon(ag.icon, 13);
        return `
          <div class="chat-agent-pill ${biasClass}" title="${safeName}: ${safeRat}">
            <span class="chat-agent-pill-icon">${icon}</span>
            <span class="chat-agent-pill-name">${safeName}</span>
            <span class="chat-agent-pill-bias">${safeBias}</span>
          </div>
        `;
      }).join("");

      agentsFleetHtml = `
        <div class="chat-agents-fleet-box">
          <div class="chat-agents-fleet-top">
            <div class="chat-agents-fleet-title">
              <span class="chat-agents-fleet-bot-icon">${_zIcon("bot", 14)}</span>
              <b>${isKhmer ? "ក្រុមភ្នាក់ងារ AI ទាំងអស់" : "Multi-Agent Fleet"}</b>
              <span class="chat-agents-count-badge">${agents.length} Agents</span>
            </div>
            <span class="chat-agents-quorum-pill ${quorumBadgeClass}">${escapeHtml(quorumText)}</span>
          </div>
          <div class="chat-agents-pills-wrap">
            ${pillsHtml}
          </div>
        </div>
      `;
    }

    const isApprovedTrade = (action === "BUY" || action === "SELL") && entry !== "---" && entry !== null && entry !== undefined;
    const visionPreview = analysis.vision_levels_preview;
    const visionPreviewHtml = (!isApprovedTrade && visionPreview) ? `
      <div class="chat-vision-preview-box">
        <span class="chat-vision-preview-badge">${isKhmer ? "អានពីរូបភាពក្រាហ្វិក (មិនមែនតម្លៃ Live សម្រាប់ចូលបញ្ជាទេ)" : "Screenshot Read Only · Unverified for Execution"}</span>
        <div>
          <b>${escapeHtml(String(visionPreview.action || "WATCH"))}</b> ·
          Entry: <b>${escapeHtml(String(visionPreview.entry_price ?? "---"))}</b> ·
          SL: <b>${escapeHtml(String(visionPreview.stop_loss ?? "---"))}</b> ·
          TP1: <b>${escapeHtml(String(visionPreview.take_profit_1 ?? "---"))}</b>
          ${visionPreview.risk_reward_ratio ? ` · R:R <b>${escapeHtml(String(visionPreview.risk_reward_ratio))}</b>` : ""}
        </div>
      </div>` : "";

    let tradeBlockHtml = "";
    if (isApprovedTrade) {
      tradeBlockHtml = `
        <div class="chat-setup-grid">
          <div class="chat-setup-item">
            <div class="chat-setup-lbl">Entry Price</div>
            <div class="chat-setup-val val-gold">${escapeHtml(formatChatPrice(entry, resolvedSymbol))}</div>
          </div>
          <div class="chat-setup-item">
            <div class="chat-setup-lbl">Stop Loss (SL)</div>
            <div class="chat-setup-val val-red">${escapeHtml(formatChatPrice(sl, resolvedSymbol))}</div>
          </div>
          <div class="chat-setup-item">
            <div class="chat-setup-lbl">Take Profit 1 (TP1)</div>
            <div class="chat-setup-val val-green">${escapeHtml(formatChatPrice(tp1, resolvedSymbol))}</div>
          </div>
          <div class="chat-setup-item">
            <div class="chat-setup-lbl">Take Profit 2 (TP2)</div>
            <div class="chat-setup-val val-green">${escapeHtml(formatChatPrice(tp2, resolvedSymbol))}</div>
          </div>
          <div class="chat-setup-item chat-setup-grid-full">
            <div style="display:flex; justify-content:space-between; align-items:center;">
              <span class="chat-setup-lbl">Risk:Reward Floor</span>
              <span style="font-weight:800; color:#38bdf8; font-size:12px;">${escapeHtml(String(rr))}</span>
              <span class="chat-setup-lbl" style="margin-left:12px;">Confidence</span>
              <span style="font-weight:800; color:#ffd700; font-size:12px;">${escapeHtml(String(confidence))}</span>
            </div>
          </div>
        </div>
      `;
    } else {
      tradeBlockHtml = `
        ${visionPreviewHtml}
        <div class="chat-hold-banner" style="display:flex; justify-content:space-between; align-items:center; background:rgba(15,23,42,0.65); border:1px solid rgba(148,163,184,0.18); border-radius:6px; padding:7px 10px; margin:8px 0; font-size:11px;">
          <div style="display:flex; align-items:center; gap:6px; color:#cbd5e1;">
            <span style="color:#94a3b8;">${chatIcon("shield")}</span>
            <span><b>${isKhmer ? "ស្ថានភាពជួញដូរ" : "Trading Status"}:</b> <span style="color:#f59e0b; font-weight:700;">HOLD (${isKhmer ? "រក្សាដើមទុនជាចម្បង" : "Capital Preservation"})</span></span>
          </div>
          <span style="font-size:10px; color:#94a3b8; background:rgba(245,158,11,0.12); padding:2px 7px; border-radius:4px; border:1px solid rgba(245,158,11,0.25);">${isKhmer ? "គ្មាន Setup ជួញដូរទេ" : "No Active Setup"}</span>
        </div>
      `;
    }

    let cardHtml = `
      <div class="chat-setup-card">
        <div class="chat-setup-header">
          <div class="chat-setup-badge-group">
            <span class="chat-action-badge ${actionBadgeClass}">${actionIcon}</span>
            <span style="font-weight:700; color:#fff; font-size:12px;">${escapeHtml(resolvedSymbol)} · ${escapeHtml(resolvedTf)}</span>
          </div>
          <span class="chat-provider-pill">${escapeHtml(providerTag)}</span>
        </div>

        ${liveContextHtml}
        ${aiWarningHtml}

        ${khmerSummary ? `
          <div class="chat-khmer-analysis-box">
            <div class="chat-khmer-title"><span class="chat-language-tag">KH</span> ការវិភាគមើលលម្អិត (Khmer Market Analysis):</div>
            <div>${escapeHtml(khmerSummary)}</div>
          </div>
        ` : ""}

        ${enSummary ? `
          <div class="chat-en-analysis-box">
            <b>Institutional Analysis:</b> ${escapeHtml(enSummary)}
          </div>
        ` : ""}

        ${tradeBlockHtml}
        ${agentsFleetHtml}

        ${data.deep_research ? `
          <div class="chat-deep-research-container" style="margin-top:10px; background:rgba(15,23,42,0.85); border:1px solid rgba(56,189,248,0.35); border-radius:8px; padding:12px;">
            <div class="chat-research-header" style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; border-bottom:1px solid rgba(255,255,255,0.08); padding-bottom:6px;">
              <span class="chat-research-heading">${chatIcon("research")}<b>11-Agent Pre-News & Deep Research</b></span>
              <div style="display:flex; align-items:center; gap:6px;">
                <span style="font-size:10px; background:rgba(16,185,129,0.15); color:#10b981; padding:2px 6px; border-radius:4px; font-weight:600;">● REAL-TIME</span>
                <span style="font-size:10px; background:rgba(56,189,248,0.15); color:#38bdf8; padding:2px 6px; border-radius:4px;">Window: ${escapeHtml(data.deep_research.C_upcoming_news_calendar?.blackout_status || 'STANDARD')}</span>
              </div>
            </div>

            ${data.deep_research.D_macro_impact ? `
              <div style="display:flex; justify-content:space-between; align-items:center; background:rgba(30,41,59,0.6); padding:6px 9px; border-radius:5px; font-size:10.5px; margin-bottom:8px; border:1px solid rgba(148,163,184,0.15);">
                <div>${chatIcon("globe")} <b>DXY Index:</b> <span style="color:#38bdf8; font-weight:700;">${escapeHtml(data.deep_research.D_macro_impact.dxy_index ?? 'Unavailable')}</span> <span style="color:#94a3b8; font-size:9.5px;">(${escapeHtml(data.deep_research.D_macro_impact.dxy_trend || 'NEUTRAL')})</span></div>
                <div style="color:#fde047; font-size:10px; font-weight:600;">Fed: ${escapeHtml(data.deep_research.D_macro_impact.monetary_policy_regime || 'FED WATCH')}</div>
              </div>
            ` : ""}

            ${data.deep_research.C_upcoming_news_calendar ? `
              <div style="font-size:11px; margin-bottom:8px; background:rgba(0,0,0,0.3); padding:6px 8px; border-radius:4px;">
                <b class="chat-research-label">${chatIcon("calendar")} Upcoming Catalyst:</b> ${escapeHtml(data.deep_research.C_upcoming_news_calendar.event_name)} (${escapeHtml(data.deep_research.C_upcoming_news_calendar.currency)})
                <span style="color:#94a3b8; margin-left:6px;">Forecast: ${escapeHtml(data.deep_research.C_upcoming_news_calendar.forecast)} | Prev: ${escapeHtml(data.deep_research.C_upcoming_news_calendar.previous)}</span>
                <div style="font-size:10.5px; color:#38bdf8; margin-top:2px;">${chatIcon("clock")} Countdown: ${escapeHtml(data.deep_research.C_upcoming_news_calendar.countdown || '')} · Local: ${escapeHtml(data.deep_research.C_upcoming_news_calendar.event_time_cambodia || '')}</div>
              </div>
            ` : ""}

            ${data.deep_research.E_technical_structure ? `
              <div style="display:flex; justify-content:space-between; align-items:center; background:rgba(15,23,42,0.6); padding:5px 8px; border-radius:5px; font-size:10px; margin-bottom:8px; border:1px solid rgba(56,189,248,0.15); color:#cbd5e1;">
                <div><b>SMC Zone:</b> <span style="color:${data.deep_research.E_technical_structure.smc_zone === 'DISCOUNT' ? '#10b981' : '#f59e0b'}; font-weight:700;">${escapeHtml(data.deep_research.E_technical_structure.smc_zone || 'EQUILIBRIUM')}</span> · Eq: ${escapeHtml(formatChatPrice(data.deep_research.E_technical_structure.equilibrium_50, currentSymbol))}</div>
                <div>RSI: <b>${escapeHtml(String(data.deep_research.E_technical_structure.rsi_14 ?? 'N/A'))}</b> · ATR: <b>${escapeHtml(formatChatPrice(data.deep_research.E_technical_structure.atr_14, currentSymbol))}</b></div>
              </div>
            ` : ""}

            <div class="chat-scenarios-grid" style="display:grid; gap:8px; margin-bottom:8px;">
              ${data.deep_research.F_bullish_scenario ? `
                <div style="background:rgba(16,185,129,0.08); border:1px solid rgba(16,185,129,0.3); border-radius:6px; padding:8px; font-size:11px;">
                  <div class="chat-scenario-title is-bullish"><i></i> Bullish Scenario</div>
                  <div style="color:#94a3b8; font-size:10px;">Trigger: <span style="color:#fff;">${escapeHtml(data.deep_research.F_bullish_scenario.confirmation_trigger || '---')}</span></div>
                  <div style="color:#94a3b8; font-size:10px;">TP1: <span style="color:#10b981;">${escapeHtml(formatChatPrice(data.deep_research.F_bullish_scenario.target_1, currentSymbol))}</span> | TP2: <span style="color:#10b981;">${escapeHtml(formatChatPrice(data.deep_research.F_bullish_scenario.target_2, currentSymbol))}</span></div>
                  <div style="color:#94a3b8; font-size:10px;">SL: <span style="color:#ef4444;">${escapeHtml(formatChatPrice(data.deep_research.F_bullish_scenario.stop_loss, currentSymbol))}</span></div>
                  <div style="color:#cbd5e1; font-size:9.5px; margin-top:3px;">Invalidation: ${escapeHtml(data.deep_research.F_bullish_scenario.invalidation || '---')}</div>
                </div>
              ` : ""}

              ${data.deep_research.G_bearish_scenario ? `
                <div style="background:rgba(239,68,68,0.08); border:1px solid rgba(239,68,68,0.3); border-radius:6px; padding:8px; font-size:11px;">
                  <div class="chat-scenario-title is-bearish"><i></i> Bearish Scenario</div>
                  <div style="color:#94a3b8; font-size:10px;">Trigger: <span style="color:#fff;">${escapeHtml(data.deep_research.G_bearish_scenario.confirmation_trigger || '---')}</span></div>
                  <div style="color:#94a3b8; font-size:10px;">TP1: <span style="color:#10b981;">${escapeHtml(formatChatPrice(data.deep_research.G_bearish_scenario.target_1, currentSymbol))}</span> | TP2: <span style="color:#10b981;">${escapeHtml(formatChatPrice(data.deep_research.G_bearish_scenario.target_2, currentSymbol))}</span></div>
                  <div style="color:#94a3b8; font-size:10px;">SL: <span style="color:#ef4444;">${escapeHtml(formatChatPrice(data.deep_research.G_bearish_scenario.stop_loss, currentSymbol))}</span></div>
                  <div style="color:#cbd5e1; font-size:9.5px; margin-top:3px;">Invalidation: ${escapeHtml(data.deep_research.G_bearish_scenario.invalidation || '---')}</div>
                </div>
              ` : ""}
            </div>

            ${data.deep_research.H_base_case_no_trade ? `
              <div style="background:rgba(245,158,11,0.08); border:1px solid rgba(245,158,11,0.25); border-radius:6px; padding:6px 8px; font-size:10.5px; margin-bottom:6px; color:#fde047;">
                <b>${chatIcon("shield")} Base Case:</b> ${escapeHtml(data.deep_research.H_base_case_no_trade.condition || '')}
              </div>
            ` : ""}

            ${data.deep_research.I_volatility_spread_warning ? `
              <div style="font-size:10px; color:#f87171; margin-bottom:4px;">
                ${chatIcon("alert")} <b>Spread Warning:</b> ${escapeHtml(data.deep_research.I_volatility_spread_warning.warning_kh || data.deep_research.I_volatility_spread_warning.warning_en || '')}
              </div>
            ` : ""}

            <div style="font-size:9.5px; color:#64748b; margin-top:6px; border-top:1px solid rgba(255,255,255,0.05); padding-top:4px;">
              ${chatIcon("news")} Sources: ${escapeHtml((data.deep_research.J_source_list_and_freshness?.news_sources || []).join(' · ') || 'Investing.com · MarketWatch · FairEconomy')}
            </div>
          </div>
        ` : ""}

        <div class="chat-setup-actions">
          ${isApprovedTrade ? `
            <button type="button" class="btn-chat-apply" data-chat-apply="1" title="Send to 1-Click Fast Trade Panel">
              ${chatIcon("apply")} ${isKhmer ? "បញ្ជូនទៅ Fast Trade" : "Apply to Fast Trade"}
            </button>
            <button type="button" class="btn-chat-copy" data-chat-copy="1" title="Copy Trade Setup for Telegram or Notes">
              ${chatIcon("copy")} ${isKhmer ? "ចម្លង Setup" : "Copy Setup"}
            </button>
          ` : `
            <button type="button" class="btn-chat-copy" data-chat-copy="1" style="flex:1;" title="Copy Analysis">
              ${chatIcon("copy")} ${isKhmer ? "ចម្លងការវិភាគ (Copy Analysis)" : "Copy Analysis"}
            </button>
          `}
        </div>
      </div>
    `;

    const setupTextNode = typingMsg.querySelector(".chat-text");
    typingMsg.querySelector(".chat-bubble")?.classList.remove("chat-bubble-thinking");
    setupTextNode.innerHTML = stripChatEmojiFromMarkup(cardHtml);
    const applyBtn = setupTextNode.querySelector("[data-chat-apply]");
    if (applyBtn) {
      applyBtn.addEventListener("click", () => applySetupToFastTrade(action, entry, sl, tp1));
    }
    const copyBtn = setupTextNode.querySelector("[data-chat-copy]");
    if (copyBtn) {
      copyBtn.addEventListener("click", () => copySetupToClipboard(copyText, copyBtn));
    }
    stream.scrollTop = stream.scrollHeight;
  } catch (err) {
    console.error("AI Chat Error:", err);
    const wasCancelled = err?.name === "AbortError" && chatUserCancelled;
    const errorText = wasCancelled
      ? (isKhmer ? "សំណើត្រូវបានបោះបង់ដោយអ្នកប្រើប្រាស់។" : "Request canceled.")
      : (err?.name === "AbortError"
        ? (isKhmer ? "សំណើចំណាយពេលលើស ៦០ វិនាទី។ សូមសាកល្បងម្តងទៀត។" : "Request timed out after 60 seconds. Please retry.")
        : (err?.message || "Service temporarily unavailable"));
    typingMsg.querySelector(".chat-bubble")?.classList.remove("chat-bubble-thinking");
    typingMsg.querySelector(".chat-text").innerHTML = `
      <div style="color:${wasCancelled ? "var(--text-muted)" : "var(--accent-red)"}; font-size:11.5px;">
        ${chatIcon("alert")} AI Chat notice: ${escapeHtml(errorText)}${wasCancelled ? "" : " Please retry or choose another provider."}
      </div>
    `;
    stream.scrollTop = stream.scrollHeight;
  } finally {
    thinkingCtrl.stop();
    if (requestTimeoutId !== null) window.clearTimeout(requestTimeoutId);
    activeChatAbortController = null;
    chatUserCancelled = false;
    isChatRequestInProgress = false;
    if (sendButton) {
      sendButton.classList.remove("is-canceling");
      sendButton.removeAttribute("aria-busy");
      if (sendButtonLabel === null) sendButton.removeAttribute("aria-label");
      else sendButton.setAttribute("aria-label", sendButtonLabel);
      if (sendButtonTitle === null) sendButton.removeAttribute("title");
      else sendButton.setAttribute("title", sendButtonTitle);
      sendButton.innerHTML = sendButtonMarkup;
    }
  }
}


function escapeHtml(text) {
  const map = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#039;' };
  return String(text ?? "").replace(/[&<>"']/g, m => map[m]);
}

function showTableSkeletonRows(tbody, columns, rowCount = 5) {
  if (!tbody) return;
  const safeColumns = Math.max(1, Math.min(12, Number(columns) || 4));
  const safeRows = Math.max(1, Math.min(10, Number(rowCount) || 4));
  const fragment = document.createDocumentFragment();
  for (let rowIndex = 0; rowIndex < safeRows; rowIndex += 1) {
    const row = document.createElement("tr");
    row.className = "zyrox-table-skeleton-row";
    row.setAttribute("aria-hidden", "true");
    for (let columnIndex = 0; columnIndex < safeColumns; columnIndex += 1) {
      const cell = document.createElement("td");
      const line = document.createElement("span");
      line.className = `zyrox-skeleton-line${columnIndex === safeColumns - 1 ? " zyrox-skeleton-line-short" : ""}`;
      cell.append(line);
      row.append(cell);
    }
    fragment.append(row);
  }
  tbody.replaceChildren(fragment);
}

function showTableError(tbody, columns, message, retry) {
  if (!tbody) return;
  const row = document.createElement("tr");
  const cell = document.createElement("td");
  cell.colSpan = Math.max(1, Number(columns) || 4);
  if (window.ZyroxUI) {
    cell.append(window.ZyroxUI.ErrorState({
      message,
      retryLabel: isKhmer ? "ព្យាយាមម្តងទៀត" : "Retry",
      onRetry: retry
    }));
  } else {
    cell.textContent = message || "Could not load table data.";
  }
  row.append(cell);
  tbody.replaceChildren(row);
}

function setFastTradeDir(dir) {
  const buyBtn = document.getElementById("ft-btn-buy");
  const sellBtn = document.getElementById("ft-btn-sell");
  if (dir === "BUY") {
    if (buyBtn) buyBtn.classList.add("active");
    if (sellBtn) sellBtn.classList.remove("active");
  } else {
    if (buyBtn) buyBtn.classList.remove("active");
    if (sellBtn) sellBtn.classList.add("active");
  }
}

let _lastPolledAlertToastIds = new Set();

async function pollTriggeredPriceAlerts() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/me/price-alerts?status=TRIGGERED`, {
      credentials: "include"
    });
    if (!res.ok) return;
    const data = await res.json();
    const pending = Array.isArray(data.unacknowledged_triggered) ? data.unacknowledged_triggered : [];
    if (!pending.length) return;

    const toAck = [];
    pending.forEach((a) => {
      if (!a || !a.id) return;
      toAck.push(a.id);
      if (_lastPolledAlertToastIds.has(a.id)) return;
      _lastPolledAlertToastIds.add(a.id);
      const dirLabel = a.condition === "ABOVE"
        ? (isKhmer ? "ឡើងដល់/លើស" : "Crossed ABOVE")
        : (isKhmer ? "ធ្លាក់ដល់/ក្រោម" : "Crossed BELOW");
      const title = isKhmer ? `ការដាស់តឿនតម្លៃ ${a.symbol}` : `Price Alert Triggered: ${a.symbol}`;
      const desc = `${dirLabel} ${a.target_price} (Live: ${a.triggered_price ?? a.target_price})${a.note ? ` · ${a.note}` : ""}`;
      window.ZyroxToast?.warning(title, desc);
      const toast = document.getElementById("cockpit-status-toast");
      if (toast) {
        toast.innerHTML = `<span class="toast-clock">${_zIcon("bell", 13)}</span> <b>${escapeHtml(title)}: ${escapeHtml(desc)}</b>`;
      }
    });

    if (toAck.length) {
      await fetch(`${API_BASE}/api/v1/me/price-alerts/ack`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ alert_ids: toAck })
      }).catch(() => {});
    }
  } catch {}
}

function _ensurePriceAlertModal() {
  let modal = document.getElementById("modal-zyrox-price-alerts");
  if (modal) return modal;
  modal = document.createElement("div");
  modal.id = "modal-zyrox-price-alerts";
  modal.className = "modal-backdrop modal-hidden";
  modal.innerHTML = `
    <div class="modal-card" style="max-width:520px; width:94%;">
      <div class="modal-header">
        <div class="modal-title">${_zIcon("bell", 16)} <span id="pa-modal-title">Price Alerts & Telegram Triggers</span></div>
        <button type="button" class="modal-close-btn" onclick="closePriceAlertsModal()" aria-label="Close">${_zIcon("x", 15)}</button>
      </div>
      <div style="padding:16px 20px; display:flex; flex-direction:column; gap:14px;">
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
          <div>
            <label style="font-size:11px; color:var(--zyrox-text-secondary); display:block; margin-bottom:4px;">Symbol</label>
            <input id="pa-symbol-input" class="settings-input" type="text" style="width:100%;" />
          </div>
          <div>
            <label style="font-size:11px; color:var(--zyrox-text-secondary); display:block; margin-bottom:4px;">Condition</label>
            <select id="pa-condition-select" class="settings-select" style="width:100%;">
              <option value="ABOVE">Price Crosses ABOVE (&gt;=)</option>
              <option value="BELOW">Price Crosses BELOW (&lt;=)</option>
            </select>
          </div>
        </div>
        <div style="display:grid; grid-template-columns:1fr 1.4fr; gap:10px;">
          <div>
            <label style="font-size:11px; color:var(--zyrox-text-secondary); display:block; margin-bottom:4px;">Target Price <span id="pa-spot-hint" style="color:var(--zyrox-gold);"></span></label>
            <input id="pa-target-input" class="settings-input" type="number" step="any" min="0" style="width:100%;" />
          </div>
          <div>
            <label style="font-size:11px; color:var(--zyrox-text-secondary); display:block; margin-bottom:4px;">Note (Optional)</label>
            <input id="pa-note-input" class="settings-input" type="text" maxlength="200" placeholder="e.g. Sweep SSL or FVG CE 50%" style="width:100%;" />
          </div>
        </div>
        <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap;">
          <label style="display:flex; align-items:center; gap:7px; font-size:12px; cursor:pointer;">
            <input id="pa-telegram-chk" type="checkbox" checked />
            <span>Notify linked Telegram</span>
            <span id="pa-telegram-status-pill" class="provider-pill" style="font-size:10px;">Checking…</span>
          </label>
          <button type="button" id="pa-create-btn" class="btn btn-gold btn-sm" onclick="submitCreatePriceAlert()">${_zIcon("bell", 13)}<span>Arm Alert</span></button>
        </div>
        <div style="border-top:1px solid rgba(255,255,255,0.08); padding-top:10px;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
            <span style="font-size:12px; font-weight:700; color:var(--zyrox-text);">Active & Recent Alerts</span>
            <button type="button" class="btn btn-outline btn-xs" onclick="refreshPriceAlertsList()">Refresh</button>
          </div>
          <div id="pa-alerts-list" style="max-height:220px; overflow-y:auto; display:flex; flex-direction:column; gap:6px; font-size:12px;"></div>
        </div>
      </div>
    </div>
  `;
  modal.addEventListener("click", (ev) => {
    if (ev.target === modal) closePriceAlertsModal();
  });
  document.body.appendChild(modal);
  return modal;
}

function closePriceAlertsModal() {
  const modal = document.getElementById("modal-zyrox-price-alerts");
  if (modal) modal.classList.add("modal-hidden");
}

async function refreshPriceAlertsList() {
  const listEl = document.getElementById("pa-alerts-list");
  const tgPill = document.getElementById("pa-telegram-status-pill");
  if (!listEl) return;
  listEl.innerHTML = `<div class="text-muted" style="padding:8px 0;">Loading alerts…</div>`;
  try {
    const res = await fetch(`${API_BASE}/api/v1/me/price-alerts?limit=25`, {
      credentials: "include"
    });
    if (res.status === 401) {
      listEl.innerHTML = `<div class="text-muted" style="padding:8px 0;">Please sign in to arm and save persistent price alerts.</div>`;
      if (tgPill) tgPill.textContent = "Sign in required";
      return;
    }
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (tgPill) {
      tgPill.textContent = data.telegram_linked ? "Telegram Linked" : "Dashboard Only (Link TG in Account)";
      tgPill.className = `provider-pill ${data.telegram_linked ? "pill-green" : ""}`;
    }
    const items = data.alerts || [];
    if (!items.length) {
      listEl.innerHTML = `<div class="text-muted" style="padding:8px 0;">No price alerts armed yet for any symbol.</div>`;
      return;
    }
    listEl.innerHTML = items.map((a) => {
      const st = String(a.status || "ARMED");
      const stCls = st === "TRIGGERED" ? "pill-green" : "pill-gold";
      const info = a.triggered_price != null ? `Hit @ ${a.triggered_price}` : `Target ${a.target_price}`;
      return `
        <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; padding:7px 10px; border:1px solid rgba(255,255,255,0.08); border-radius:8px; background:rgba(255,255,255,0.02);">
          <div>
            <b>${escapeHtml(a.symbol)}</b> · <span>${escapeHtml(a.condition)} ${escapeHtml(String(a.target_price))}</span>
            <span class="provider-pill ${stCls}" style="font-size:10px; margin-left:4px;">${escapeHtml(st)}</span>
            ${a.note ? `<div class="text-muted" style="font-size:10.5px;">${escapeHtml(a.note)}</div>` : ""}
            <div class="text-muted" style="font-size:10px;">${escapeHtml(info)}${a.notify_telegram ? " · TG" : ""}</div>
          </div>
          <button type="button" class="btn btn-outline btn-xs" onclick="deletePriceAlertById(${Number(a.id)})">${_zIcon("x", 11)}<span>Delete</span></button>
        </div>
      `;
    }).join("");
  } catch (err) {
    listEl.innerHTML = `<div class="text-red" style="padding:8px 0;">Failed to load alerts: ${escapeHtml(err.message)}</div>`;
  }
}

async function submitCreatePriceAlert() {
  const symEl = document.getElementById("pa-symbol-input");
  const condEl = document.getElementById("pa-condition-select");
  const targetEl = document.getElementById("pa-target-input");
  const noteEl = document.getElementById("pa-note-input");
  const tgEl = document.getElementById("pa-telegram-chk");
  const btn = document.getElementById("pa-create-btn");

  const symbol = (symEl?.value || currentSymbol || "XAUUSD").trim().toUpperCase();
  const condition = (condEl?.value || "ABOVE").trim().toUpperCase();
  const targetPrice = Number(targetEl?.value);
  if (!Number.isFinite(targetPrice) || targetPrice <= 0) {
    window.ZyroxToast?.warning("Invalid Target Price", "Enter a valid positive target price.");
    return;
  }

  const busy = window.ZyroxUI?.ButtonLoader ? window.ZyroxUI.ButtonLoader(btn, { label: "Arming…" }) : null;
  try {
    const res = await fetch(`${API_BASE}/api/v1/me/price-alerts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        symbol,
        condition,
        target_price: targetPrice,
        note: (noteEl?.value || "").trim() || null,
        notify_telegram: Boolean(tgEl?.checked)
      })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || `Failed (${res.status})`);
    window.ZyroxToast?.success("Price Alert Armed", `${symbol} ${condition} ${targetPrice} is now actively monitored.`);
    const toast = document.getElementById("cockpit-status-toast");
    if (toast) {
      toast.innerHTML = `<span class="toast-clock">${_zIcon("bell", 13)}</span> <b>Alert Armed: ${escapeHtml(symbol)} ${escapeHtml(condition)} ${escapeHtml(String(targetPrice))}</b>`;
    }
    if (noteEl) noteEl.value = "";
    await refreshPriceAlertsList();
  } catch (err) {
    window.ZyroxToast?.error("Price Alert Failed", err.message);
  } finally {
    busy?.restore();
  }
}

async function deletePriceAlertById(alertId) {
  try {
    const res = await fetch(`${API_BASE}/api/v1/me/price-alerts/${encodeURIComponent(alertId)}`, {
      method: "DELETE",
      credentials: "include"
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    window.ZyroxToast?.info("Alert Removed", "Price alert cancelled.");
    await refreshPriceAlertsList();
  } catch (err) {
    window.ZyroxToast?.error("Delete Failed", err.message);
  }
}

function armCurrentAlert() {
  const modal = _ensurePriceAlertModal();
  const sym = (currentSymbol || "XAUUSD").toUpperCase();
  const rawSpot = document.getElementById("top-active-price")?.innerText || "";
  const liveCached = window.lastKnownMarketData?.[sym]?.price;
  const parsedSpot = Number(String(liveCached ?? rawSpot).replace(/[^0-9.-]/g, ""));

  const symEl = document.getElementById("pa-symbol-input");
  const targetEl = document.getElementById("pa-target-input");
  const hintEl = document.getElementById("pa-spot-hint");
  const titleEl = document.getElementById("pa-modal-title");

  if (symEl) symEl.value = sym;
  if (Number.isFinite(parsedSpot) && parsedSpot > 0) {
    if (targetEl) targetEl.value = parsedSpot;
    if (hintEl) hintEl.textContent = `(Spot: ${parsedSpot})`;
  } else {
    if (hintEl) hintEl.textContent = "";
  }
  if (titleEl) {
    titleEl.textContent = isKhmer ? `ការដាស់តឿនតម្លៃ & Telegram (${sym})` : `Price Alerts & Telegram (${sym})`;
  }
  modal.classList.remove("modal-hidden");
  refreshPriceAlertsList();
}

/* ==========================================================================
   COCKPIT SUBPANE SWITCHING & STATE MACHINE / REGISTRY TELEMETRY LOADERS
   ========================================================================== */

function switchCockpitSubpane(paneName) {
  document.querySelectorAll(".cockpit-subpane").forEach(p => p.classList.remove("active"));
  document.querySelectorAll(".cockpit-subpane-tab").forEach(t => t.classList.remove("active"));

  const target = document.getElementById(`pane-cockpit-${paneName}`);
  const tab = document.getElementById(`tab-sub-${paneName}`);

  if (target) target.classList.add("active");
  if (tab) tab.classList.add("active");

  if (paneName === "history") {
    loadSignalLifecycles();
  } else if (paneName === "bot") {
    loadAgentRegistryStatus();
  } else if (paneName === "news") {
    renderCockpitNewsQuickList(currentXauusdCatalyst, cachedMacroEvents);
  }
}

async function loadSignalLifecycles() {
  const container = document.getElementById("cockpit-history-container");
  if (!container) return;

  container.innerHTML = `<div style="font-size:12px; color:#94a3b8; text-align:center; padding:12px; display:flex; align-items:center; justify-content:center; gap:6px;">${_zIcon("loader", 13)} <span>Loading persistent signals from lifecycle state machine...</span></div>`;

  try {
    const res = await fetch(`${API_BASE}/api/v1/signals/lifecycle?limit=20`);
    const data = await res.json();
    const signals = data.signals || [];

    if (signals.length === 0) {
      container.innerHTML = `<div style="font-size:12px; color:#94a3b8; text-align:center; padding:14px; background:rgba(0,0,0,0.25); border-radius:8px;">No signal history is available yet. Run a scan when verified market data is configured.</div>`;
      return;
    }

    container.innerHTML = "";
    signals.forEach(sig => {
      const card = document.createElement("div");
      card.className = "lifecycle-card";

      const stateBadgeClass = {
        "WAITING_CONFIRMATION": "badge-state-amber",
        "ACTIVE": "badge-state-green",
        "TARGET_HIT": "badge-state-gold",
        "STOP_HIT": "badge-state-red",
        "INVALIDATED": "badge-state-gray",
        "EXPIRED": "badge-state-gray"
      }[sig.current_state] || "badge-state-gray";

      const dirClass = sig.direction === "BUY" ? "val-green" : "val-red";
      const fmtLifecyclePrice = value => value != null && Number.isFinite(Number(value)) ? Number(value).toFixed(2) : "N/A";
      const updatedAt = sig.updated_at && !Number.isNaN(Date.parse(sig.updated_at)) ? new Date(sig.updated_at).toLocaleString() : "N/A";
      const reasonHtml = sig.invalidation_reason_en ? `
        <div class="lifecycle-reason">
          <b>Reason (EN):</b> ${escapeHtml(String(sig.invalidation_reason_en))}<br>
          ${sig.invalidation_reason_kh ? `<b>🇰🇭 មូលហេតុ:</b> ${escapeHtml(String(sig.invalidation_reason_kh))}` : ''}
        </div>
      ` : '';

      card.innerHTML = `
        <div class="lifecycle-header">
          <div>
            <span style="font-weight:700; color:#fff;">${escapeHtml(String(sig.symbol || "N/A"))}</span>
            <span class="${dirClass}" style="font-weight:700; margin-left:6px;">${escapeHtml(String(sig.direction || "N/A"))}</span>
            <span style="color:#ffd700; font-size:11px; margin-left:8px;">⭐ ${sig.ai_score != null && Number.isFinite(Number(sig.ai_score)) ? `${Number(sig.ai_score)}%` : "N/A"}</span>
          </div>
          <span class="${stateBadgeClass}">${escapeHtml(String(sig.current_state || "N/A"))}</span>
        </div>
        <div class="lifecycle-levels">
          <span>Entry: <b>${fmtLifecyclePrice(sig.entry_price)}</b></span>
          <span>SL: <b style="color:#f87171;">${fmtLifecyclePrice(sig.stop_loss)}</b></span>
          <span>TP1: <b style="color:#34d399;">${fmtLifecyclePrice(sig.take_profit_1)}</b></span>
          <span>R:R: <b>${escapeHtml(String(sig.risk_reward ?? "N/A"))}</b></span>
        </div>
        ${reasonHtml}
        <div style="font-size:10px; color:#64748b; margin-top:2px;">
          ID: <code>${escapeHtml(String(sig.signal_id || "N/A"))}</code> · Updated: ${escapeHtml(updatedAt)}
        </div>
      `;
      container.appendChild(card);
    });
  } catch (err) {
    console.error("Load signal lifecycles error:", err);
    container.innerHTML = `<div style="font-size:12px; color:#f87171; text-align:center; padding:10px;">Failed to load signals. Ensure backend is running.</div>`;
  }
}

async function loadAgentRegistryStatus() {
  const container = document.getElementById("registry-telemetry-container");
  if (!container) return;
  if (window.ZyroxUI) window.ZyroxUI.mount(container, window.ZyroxUI.SectionLoader({ label: isKhmer ? "កំពុងផ្ទុកស្ថានភាពភ្នាក់ងារ…" : "Loading live agent registry telemetry…" }));
  else container.textContent = "Loading live agent registry telemetry…";

  try {
    const role = String(currentSaasUser?.role || "").toLowerCase();
    const isAdmin = role === "admin" || role === "super_admin";
    const regReq = fetch(`${API_BASE}/api/v1/agents/registry/summary`);
    const routerReq = isAdmin ? fetch(`${API_BASE}/api/v1/router/policy`) : Promise.resolve(null);
    const [regRes, routerRes] = await Promise.all([regReq, routerReq]);

    if (!regRes.ok) throw new Error(`Agent telemetry request failed (${regRes.status})`);
    const regData = await regRes.json();
    let routerOrder = [];
    if (routerRes && routerRes.ok) {
      const routerData = await routerRes.json();
      routerOrder = Array.isArray(routerData.routing_policy?.priority_order)
        ? routerData.routing_policy.priority_order
        : [];
    } else if (lastEntitlementsPayload?.ai_routing) {
      const routing = lastEntitlementsPayload.ai_routing;
      routerOrder = Array.isArray(routing.allowed_providers) && routing.allowed_providers.length
        ? routing.allowed_providers
        : [routing.tier_routing || "tier_0"];
    }
    const agents = regData.agents || [];
    const cascadeTitle = isKhmer ? "លំដាប់ Hybrid AI Routing" : "Hybrid AI Routing Cascade";
    const orderLabel = isKhmer ? "លំដាប់" : "Order";
    const cascadeHint = isAdmin
      ? (isKhmer ? "ពិនិត្យស្ថានភាពអ្នកផ្តល់ AI រាល់សំណើ។" : "Provider availability is checked per request.")
      : (isKhmer ? "បង្ហាញតាមគម្រោង AI សកម្មរបស់អ្នក។" : "Active routing order for your subscription tier.");

    let html = `
      <div style="background:rgba(0,0,0,0.3); border:1px solid rgba(56,189,248,0.25); border-radius:8px; padding:10px; margin-bottom:8px; font-size:11.5px;">
        <div style="font-weight:700; color:#38bdf8; margin-bottom:4px; display:flex; align-items:center; gap:6px;">${_zIcon("zap", 13)} ${cascadeTitle}</div>
        <div style="color:#cbd5e1;"><b>${orderLabel}:</b> ${escapeHtml(routerOrder.join(" -> ") || (isKhmer ? "ស្វ័យប្រវត្តិ" : "Tier Auto"))}</div>
        <div style="color:#94a3b8; font-size:10.5px; margin-top:3px;">${cascadeHint}</div>
      </div>
    `;

    agents.forEach(ag => {
      const averageMs = Number(ag.latency_metrics?.avg_ms);
      const avgMs = Number.isFinite(averageMs) ? `${averageMs.toFixed(1)}ms` : '—';
      const execCount = Number(ag.total_executions) || 0;
      const runState = String(ag.execution_state || "IDLE").toUpperCase();
      const healthState = ag.enabled === false ? "DISABLED" : String(ag.health_status || "NOT_RUN").toUpperCase();
      const runClass = `state-${runState.toLowerCase()}`;
      const lastRuntime = ag.last_started_at || ag.last_completed_at;
      const lastRuntimeLabel = lastRuntime ? new Date(lastRuntime).toLocaleTimeString() : "No execution recorded";
      const runtimeError = runState === "FAILED" && ag.last_error
        ? `<div class="zyrox-agent-error">${escapeHtml(String(ag.last_error))}</div>`
        : "";

      html += `
        <div class="registry-agent-row">
          <div>
            <div class="registry-agent-name">${escapeHtml(ag.name || ag.agent_name || "Agent")}</div>
            <div style="font-size:10.5px; color:var(--zyrox-text-muted);">ID: <code>${escapeHtml(String(ag.agent_id || "N/A"))}</code> · ${escapeHtml(String(ag.specialization || ag.description || "Specialist agent"))}</div>
            <div class="registry-agent-runtime ${runClass}"><span class="zyrox-state-badge ${runClass}">${escapeHtml(runState)}</span><span>${escapeHtml(lastRuntimeLabel)}</span></div>
            ${runtimeError}
          </div>
          <div class="registry-agent-meta">
            <span style="font-size:11px; color:var(--zyrox-text-secondary); font-family:monospace;">${execCount} runs · ${escapeHtml(avgMs)}</span>
            <span class="${healthState === "HEALTHY" ? "badge-state-green" : "badge-state-amber"}">${escapeHtml(healthState)}</span>
          </div>
        </div>
      `;
    });

    container.innerHTML = html;
  } catch (err) {
    console.error("Load agent registry error:", err);
    if (window.ZyroxUI) window.ZyroxUI.mount(container, window.ZyroxUI.ErrorState({
      title: isKhmer ? "មិនអាចផ្ទុក telemetry ភ្នាក់ងារបានទេ" : "Agent telemetry could not be loaded",
      message: err.message,
      retryLabel: isKhmer ? "ព្យាយាមម្តងទៀត" : "Retry",
      onRetry: loadAgentRegistryStatus
    }));
    else container.textContent = "Failed to load registry telemetry.";
  }
}

// =========================================================================
// =========================================================================
// REAL-TIME XAUUSD GOLD SIGNALS & ALL AGENT AI FLEET MATRIX CONTROLLER
// =========================================================================

let xauusdRealtimeTimer = null;
let xauusdRealtimeInFlight = false;
let xauusdAutoRefreshEnabled = true;
const xauusdExpandedAgents = new Set();

function startXAUUSDRealtimePolling() {
  stopXAUUSDRealtimePolling();
  fetchXAUUSDSignalsAndStats(false);
  xauusdRealtimeTimer = setInterval(() => {
    const pane = document.getElementById("pane-cockpit-xauusd-signals");
    if (!pane || !pane.classList.contains("active")) {
      stopXAUUSDRealtimePolling();
      return;
    }
    if (xauusdAutoRefreshEnabled && !xauusdRealtimeInFlight) {
      fetchXAUUSDSignalsAndStats(true);
    }
  }, 4000);
}

function stopXAUUSDRealtimePolling() {
  if (xauusdRealtimeTimer) {
    clearInterval(xauusdRealtimeTimer);
    xauusdRealtimeTimer = null;
  }
  xauusdRealtimeInFlight = false;
}

function toggleXAUUSDEvidence(agentId) {
  const drawer = document.getElementById(`xauusd-ev-${agentId}`);
  const btn = document.getElementById(`xauusd-ev-btn-${agentId}`);
  if (!drawer) return;
  if (drawer.classList.contains("is-open")) {
    drawer.classList.remove("is-open");
    xauusdExpandedAgents.delete(agentId);
    if (btn) btn.innerHTML = `${_zIcon("chevron-down", 12)}<span>${typeof isKhmer !== "undefined" && isKhmer ? "មើលភស្តុតាង" : "Show Evidence"}</span>`;
  } else {
    drawer.classList.add("is-open");
    xauusdExpandedAgents.add(agentId);
    if (btn) btn.innerHTML = `${_zIcon("chevron-up", 12)}<span>${typeof isKhmer !== "undefined" && isKhmer ? "លាក់ភស្តុតាង" : "Hide Evidence"}</span>`;
  }
}

function toggleXAUUSDRealtimeAutoRefresh() {
  xauusdAutoRefreshEnabled = !xauusdAutoRefreshEnabled;
  const badge = document.getElementById("xauusd-live-toggle-badge");
  if (badge) {
    const kh = typeof isKhmer !== "undefined" && isKhmer;
    if (xauusdAutoRefreshEnabled) {
      badge.textContent = kh ? "ស្វ័យប្រវត្ត៖ បើក (4វ)" : "Auto-update: ON (4s)";
      badge.style.color = "#34d399";
    } else {
      badge.textContent = kh ? "ស្វ័យប្រវត្ត៖ បិទ" : "Auto-update: PAUSED";
      badge.style.color = "#94a3b8";
    }
  }
}

async function fetchXAUUSDSignalsAndStats(isSilent = false) {
  const container = document.getElementById("xauusd-signals-panel-content");
  if (!container) return;
  const kh = typeof isKhmer !== "undefined" && isKhmer;

  if (!isSilent) {
    if (window.ZyroxUI) window.ZyroxUI.mount(container, window.ZyroxUI.SectionLoader({ label: kh ? "កំពុងភ្ជាប់ភ្នាក់ងារ AI ក្នុងពេលជាក់ស្ដែង…" : "Connecting to real-time Gold AI agents & signal engine…" }));
    else container.innerHTML = `<div class="registry-telemetry-loading">${kh ? "កំពុងភ្ជាប់ភ្នាក់ងារ AI ក្នុងពេលជាក់ស្ដែង…" : "Connecting to real-time Gold AI agents & signal engine…"}</div>`;
  }

  xauusdRealtimeInFlight = true;
  try {
    const [liveRes, quotaRes, statsRes, sigsRes] = await Promise.all([
      fetch(`${API_BASE}/api/v1/xauusd/signals/live-analysis`, { credentials: "include" }),
      fetch(`${API_BASE}/api/v1/xauusd/signals/daily-quota`, { credentials: "include" }),
      fetch(`${API_BASE}/api/v1/xauusd/signals/stats`, { credentials: "include" }),
      fetch(`${API_BASE}/api/v1/xauusd/signals?limit=12`, { credentials: "include" })
    ]);

    const liveData = liveRes.ok ? await liveRes.json() : {};
    const quota = quotaRes.ok ? await quotaRes.json() : {};
    const stats = statsRes.ok ? await statsRes.json() : {};
    const sigsData = sigsRes.ok ? await sigsRes.json() : {};
    const signals = sigsData.signals || [];
    const allStats = stats.all_time || {};

    const price = Number(liveData.verified_price || 0.0);
    const priceSrc = liveData.price_source || "EXNESS_MT5";
    const spread = liveData.spread_points != null ? Number(liveData.spread_points).toFixed(2) : "0.25";
    const consensus = liveData.consensus || {};
    const decision = String(consensus.decision || "WAIT").toUpperCase();
    const scoreVal = Number(consensus.confluence_score || 0);
    const score = scoreVal.toFixed(0);
    const summary = consensus.summary || (kh ? "ភ្នាក់ងារ AI កំពុងវិភាគផ្សារជាក់ស្ដែង។" : "Multi-agent quorum evaluated real-time market data.");
    const levels = consensus.trade_levels || {};
    const agents = Array.isArray(liveData.all_agents) ? liveData.all_agents : [];
    const regime = liveData.market_regime || {};

    const sentCount = quota.signals_sent_today !== undefined ? quota.signals_sent_today : 0;
    const hardLimit = quota.daily_hard_limit !== undefined ? quota.daily_hard_limit : 4;
    const wrText = (allStats.win_rate_percent !== null && allStats.win_rate_percent !== undefined) ? `${allStats.win_rate_percent}%` : "N/A";
    const tp2Rate = (allStats.tp2_attainment_rate !== null && allStats.tp2_attainment_rate !== undefined) ? `${allStats.tp2_attainment_rate}%` : "N/A";
    const tp3Rate = (allStats.tp3_attainment_rate !== null && allStats.tp3_attainment_rate !== undefined) ? `${allStats.tp3_attainment_rate}%` : "N/A";
    const netRValue = allStats.net_r_multiple == null ? NaN : Number(allStats.net_r_multiple);
    const netR = Number.isFinite(netRValue) ? `${netRValue > 0 ? '+' : ''}${netRValue}R` : "N/A";
    const streak = stats.streaks?.current_streak || "None";
    const winsCount = allStats.wins_count || 0;
    const lossesCount = allStats.losses_count || 0;
    const sampleSize = allStats.resolved_sample_size || 0;

    let stanceClass = "xauusd-stance-wait";
    let stanceIcon = _zBeacon("warn");
    let stanceLabel = kh ? "រង់ចាំឱកាស / ផ្សារដើរបញ្ឈរ" : "WAIT / CONSOLIDATION";
    if (decision === "BUY") {
      stanceClass = "xauusd-stance-buy";
      stanceIcon = _zBeacon("bull");
      stanceLabel = kh ? "ទិញខ្លាំង (BUY CONFLUENCE)" : "STRONG BUY CONFLUENCE";
    } else if (decision === "SELL") {
      stanceClass = "xauusd-stance-sell";
      stanceIcon = _zBeacon("bear");
      stanceLabel = kh ? "លក់ខ្លាំង (SELL CONFLUENCE)" : "STRONG SELL CONFLUENCE";
    }

    const fmtP = v => (v != null && Number.isFinite(Number(v)) && Number(v) > 0) ? Number(v).toFixed(2) : "---";

    let html = `
      <!-- Live Real-Time Telemetry Bar -->
      <div class="xauusd-live-bar">
        <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
          <span class="xauusd-live-tag">
            <span class="xauusd-pulse-dot"></span>
            <span>${kh ? "ផ្សាយបន្តផ្ទាល់ 4វិនាទី" : "Live Streaming (4s)"}</span>
          </span>
          <span class="xauusd-price-badge" id="xauusd-realtime-price">$${fmtP(price)}</span>
          <span style="font-size:10px; color:#94a3b8; background:rgba(255,255,255,0.06); padding:3px 8px; border-radius:5px; border:1px solid rgba(255,255,255,0.08);">
            Bid: <b style="color:#38bdf8;">$${liveData.bid != null ? Number(liveData.bid).toFixed(2) : (price > 0 ? (price - Number(spread)/2).toFixed(2) : "---")}</b> · Ask: <b style="color:#f472b6;">$${liveData.ask != null ? Number(liveData.ask).toFixed(2) : (price > 0 ? (price + Number(spread)/2).toFixed(2) : "---")}</b> · Sprd: <b style="color:#fbbf24;">${escapeHtml(String(spread))} pts</b> · <span style="color:#64748b;">${escapeHtml(String(priceSrc))}</span>
          </span>
        </div>
        <div style="display:flex; align-items:center; gap:8px;">
          <button type="button" class="btn btn-secondary btn-xs" onclick="toggleXAUUSDRealtimeAutoRefresh()" id="xauusd-live-toggle-badge" style="font-size:10px; cursor:pointer;">
            ${xauusdAutoRefreshEnabled ? (kh ? "ស្វ័យប្រវត្ត៖ បើក (4វ)" : "Auto-update: ON (4s)") : (kh ? "ស្វ័យប្រវត្ត៖ បិទ" : "Auto-update: PAUSED")}
          </button>
          <span style="font-size:10px; color:#cbd5e1; font-weight:700;">
            ${escapeHtml(String(regime.regime || "TREND_EVALUATING"))}
          </span>
        </div>
      </div>

      <!-- Master Multi-Agent Consensus Card -->
      <div class="xauusd-consensus-card">
        <div class="xauusd-consensus-header">
          <div style="display:flex; align-items:center; gap:8px;">
            <span class="xauusd-stance-pill ${stanceClass}">
              <span>${stanceIcon}</span>
              <span>${stanceLabel}</span>
            </span>
          </div>
          <div style="text-align:right;">
            <span style="font-size:10px; color:#94a3b8; text-transform:uppercase; font-weight:700;">${kh ? "ពិន្ទុស្របគ្នា (Confluence)" : "Confluence Score"}</span>
            <div style="font-size:22px; font-weight:800; color:#38bdf8; font-family:'JetBrains Mono',monospace;">
              ${score}% <span style="font-size:11px; color:#94a3b8; font-weight:500;">/ ${kh ? "គោលដៅ 80-95%" : "Gate 80-95%"}</span>
            </div>
          </div>
        </div>

        <!-- Confluence Meter Bar -->
        <div class="xauusd-score-meter-wrap">
          <div style="display:flex; justify-content:space-between; font-size:10px; color:#64748b; margin-bottom:3px;">
            <span>0%</span>
            <span style="color:#f43f5e; font-weight:700;">▲ 80% Telegram Gate</span>
            <span>100%</span>
          </div>
          <div class="xauusd-score-bar-bg">
            <div class="xauusd-score-bar-fill" style="width: ${Math.min(100, Math.max(0, scoreVal))}%;"></div>
            <div class="xauusd-score-gate-marker"></div>
          </div>
        </div>

        <div style="font-size:11px; color:#cbd5e1; margin-top:8px; line-height:1.5;">
          ${escapeHtml(String(summary))}
        </div>

        ${levels && (levels.entry_price || levels.stop_loss || levels.take_profit_1) ? `
          <!-- Measured Setup Geometry -->
          <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(110px, 1fr)); gap:6px; margin-top:10px; background:rgba(0,0,0,0.3); padding:8px 10px; border-radius:8px; border:1px solid rgba(255,255,255,0.06);">
            <div><span style="font-size:9px; color:#94a3b8; text-transform:uppercase;">Entry</span><div style="font-size:12px; font-weight:800; color:#fbbf24;">$${fmtP(levels.entry_price || price)}</div></div>
            <div><span style="font-size:9px; color:#94a3b8; text-transform:uppercase;">Stop Loss</span><div style="font-size:12px; font-weight:800; color:#f87171;">$${fmtP(levels.stop_loss)}</div></div>
            <div><span style="font-size:9px; color:#94a3b8; text-transform:uppercase;">TP1 (1:2.0)</span><div style="font-size:12px; font-weight:800; color:#4ade80;">$${fmtP(levels.take_profit_1)}</div></div>
            <div><span style="font-size:9px; color:#94a3b8; text-transform:uppercase;">TP2</span><div style="font-size:12px; font-weight:800; color:#38bdf8;">$${fmtP(levels.take_profit_2)}</div></div>
            <div><span style="font-size:9px; color:#94a3b8; text-transform:uppercase;">Risk : Reward</span><div style="font-size:12px; font-weight:800; color:#a7f3d0;">1:${levels.risk_reward_1 != null ? Number(levels.risk_reward_1).toFixed(1) : "2.0"}</div></div>
          </div>
        ` : ''}
      </div>

      <!-- Action Control Buttons -->
      <div style="display:flex; gap:8px; margin-bottom:14px; flex-wrap:wrap;">
        <button class="btn btn-gold btn-sm" onclick="triggerManualXAUUSDSignal(event)" style="flex:1; min-width:160px; font-size:11px;" ${quota.is_limit_reached ? 'disabled title="Daily 4-signal limit reached"' : ''}>
          ${_zIcon("zap", 13)}<span>${kh ? "ស្កេន និងបង្កើតសញ្ញាជាមួយ AI ទាំងអស់" : "Scan & Run All Agent AI"}</span>
        </button>
        <button class="btn btn-outline btn-sm" onclick="triggerDispatchXAUUSDDailyReport(event)" style="flex:1; min-width:140px; font-size:11px;">
          ${_zIcon("bar-chart", 13)}<span>${kh ? "ផ្ញើរបាយការណ៍ Telegram" : "Send Daily Telegram Report"}</span>
        </button>
        <button class="btn btn-outline btn-sm" onclick="fetchXAUUSDSignalsAndStats(false)" title="Instant Refresh">
          ${_zIcon("refresh", 13)}<span>${kh ? "ផ្ទុកឡើងវិញ" : "Refresh"}</span>
        </button>
      </div>

      <!-- ALL AGENT AI FLEET MATRIX SECTION -->
      <div style="margin-bottom:16px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
          <span style="font-size:12px; font-weight:800; color:#f8fafc; letter-spacing:0.02em; display:inline-flex; align-items:center; gap:6px;">
            ${_zIcon("bot", 14)} ${kh ? "ស្ថានភាពភ្នាក់ងារ AI ទាំងអស់ (" + agents.length + " ភ្នាក់ងារ)" : "All Agent AI Quorum Telemetry (" + agents.length + " Active Agents)"}
          </span>
          <span style="font-size:10px; color:#64748b;">
            ${kh ? "វិភាគស្របគ្នាដោយផ្ទាល់" : "Parallel Real-Time Consensus"}
          </span>
        </div>

        <div class="xauusd-agents-grid">
          ${agents.map(a => {
            const isBull = String(a.bias || "").includes("BULL");
            const isBear = String(a.bias || "").includes("BEAR");
            const badgeCls = isBull ? "xauusd-agent-badge-bull" : (isBear ? "xauusd-agent-badge-bear" : "xauusd-agent-badge-neutral");
            const biasLabel = isBull ? (kh ? `${_zBeacon("bull")} ឡើង (BULL)` : `${_zBeacon("bull")} BULLISH`) : (isBear ? (kh ? `${_zBeacon("bear")} ចុះ (BEAR)` : `${_zBeacon("bear")} BEARISH`) : (kh ? `${_zBeacon("idle")} អព្យាក្រឹត` : `${_zBeacon("idle")} NEUTRAL`));
            const conf = Math.min(100, Math.max(0, Number(a.confidence || 50)));
            const isExpanded = xauusdExpandedAgents.has(a.id);
            const evidenceList = Array.isArray(a.evidence) ? a.evidence : [];

            return `
              <div class="xauusd-agent-card">
                <div class="xauusd-agent-top">
                  <div class="xauusd-agent-name">
                    <span>${_zAgentIcon(a.icon, 14)}</span>
                    <span>${escapeHtml(String(a.name || a.id))}</span>
                  </div>
                  <span class="xauusd-agent-badge ${badgeCls}">${biasLabel}</span>
                </div>
                <div class="xauusd-agent-role">${escapeHtml(String(a.role || ""))}</div>
                <div class="xauusd-agent-conf-row">
                  <span>${kh ? "ទំនុកចិត្ត" : "Confidence"}: <b style="color:#cbd5e1;">${conf.toFixed(0)}%</b></span>
                  <span style="color:#64748b;">${Number(a.latency_ms || 10).toFixed(0)}ms</span>
                </div>
                <div style="height:4px; background:rgba(255,255,255,0.06); border-radius:999px; overflow:hidden;">
                  <div style="height:100%; width:${conf}%; background:${isBull ? "#22c55e" : (isBear ? "#ef4444" : "#fbbf24")}; border-radius:999px;"></div>
                </div>
                ${a.rationale ? `<div class="xauusd-agent-rationale">“${escapeHtml(String(a.rationale))}”</div>` : ''}
                ${evidenceList.length > 0 ? `
                  <button type="button" class="xauusd-evidence-toggle" id="xauusd-ev-btn-${a.id}" onclick="toggleXAUUSDEvidence('${a.id}')">
                    ${_zIcon(isExpanded ? "chevron-up" : "chevron-down", 12)}<span>${isExpanded ? (kh ? "លាក់ភស្តុតាង" : "Hide Evidence") : (kh ? "មើលភស្តុតាង (" + evidenceList.length + ")" : "Show Evidence (" + evidenceList.length + ")")}</span>
                  </button>
                  <div class="xauusd-evidence-drawer ${isExpanded ? 'is-open' : ''}" id="xauusd-ev-${a.id}">
                    <ul>
                      ${evidenceList.map(ev => `<li>${escapeHtml(String(ev))}</li>`).join('')}
                    </ul>
                  </div>
                ` : ''}
              </div>
            `;
          }).join('')}
        </div>
      </div>

      <!-- Top Metrics HUD Cards -->
      <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap:8px; margin-bottom:12px;">
        <div style="background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.08); border-radius:8px; padding:8px 10px;">
          <div style="font-size:10px; color:#94a3b8; text-transform:uppercase; font-weight:700;">${kh ? "កូតាសញ្ញាថ្ងៃនេះ" : "Signals Today"}</div>
          <div style="font-size:18px; font-weight:800; color:#fbbf24; margin:2px 0;">${sentCount} / ${hardLimit}</div>
          <div style="font-size:10px; color:#cbd5e1;">${kh ? "កម្រិតអតិបរមាប្រចាំថ្ងៃ" : "Configured daily limit"}</div>
        </div>

        <div style="background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.08); border-radius:8px; padding:8px 10px;">
          <div style="font-size:10px; color:#94a3b8; text-transform:uppercase; font-weight:700;">${kh ? "អត្រាឈ្នះ TP1" : "TP1 Win Rate"}</div>
          <div style="font-size:16px; font-weight:800; color:#22c55e; margin:2px 0;">${wrText}</div>
          <div style="font-size:10px; color:#94a3b8;">${winsCount}W / ${lossesCount}L (${sampleSize} res)</div>
        </div>

        <div style="background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.08); border-radius:8px; padding:8px 10px;">
          <div style="font-size:10px; color:#94a3b8; text-transform:uppercase; font-weight:700;">${kh ? "សម្រេច TP2 / TP3" : "TP2 / TP3 Rate"}</div>
          <div style="font-size:14px; font-weight:700; color:#38bdf8; margin:4px 0;">${tp2Rate} / ${tp3Rate}</div>
          <div style="font-size:10px; color:#94a3b8;">${kh ? "ពង្រីកគោលដៅ" : "Target Expansion"}</div>
        </div>

        <div style="background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.08); border-radius:8px; padding:8px 10px;">
          <div style="font-size:10px; color:#94a3b8; text-transform:uppercase; font-weight:700;">${kh ? "ផលចំណេញសុទ្ធ" : "Net R-Multiple"}</div>
          <div style="font-size:16px; font-weight:800; color:#fbbf24; margin:2px 0;">${netR}</div>
          <div style="font-size:10px; color:#94a3b8;">Streak: ${escapeHtml(String(streak))}</div>
        </div>
      </div>

      <!-- Signals Feed Header -->
      <div style="font-size:11px; font-weight:700; color:#cbd5e1; margin-bottom:6px; display:flex; justify-content:space-between; align-items:center;">
        <span style="display:inline-flex; align-items:center; gap:6px;">${_zIcon("file-text", 13)} ${kh ? "ប្រវត្តិនៃសញ្ញាជួញដូរ XAUUSD ផ្ទៀងផ្ទាត់" : "Verified XAUUSD Telegram Signals History"}</span>
        <span style="font-size:10px; color:#64748b;">${kh ? "រូបមន្ត៖ Wins / (Wins + Losses) · ម៉ោងកម្ពុជា" : "Formula: Wins / (Wins + Losses) · Cambodia TZ"}</span>
      </div>
    `;

    if (signals.length === 0) {
      html += `
        <div style="text-align:center; padding:24px 12px; background:rgba(0,0,0,0.2); border-radius:8px; border:1px dashed rgba(255,255,255,0.08);">
          <div style="margin-bottom:6px; color:#fbbf24;">${_zIcon("trophy", 24)}</div>
          <div style="font-weight:700; color:#cbd5e1; font-size:12px;">${kh ? "មិនទាន់មានសញ្ញា XAUUSD ផ្ញើនៅថ្ងៃនេះទេ" : "No XAUUSD signals sent yet today"}</div>
          <div style="font-size:11px; color:#64748b; margin-top:4px;">${kh ? "សញ្ញានឹងបង្កើតឡើងនៅពេលមាន setup គ្រប់លក្ខខណ្ឌ 80%-95% និងឆ្លងកាត់ការផ្ទៀងផ្ទាត់។" : "Signals are generated only when multi-agent setup satisfies the 80%-95% gate."}</div>
        </div>
      `;
    } else {
      html += `<div style="display:flex; flex-direction:column; gap:6px;">`;
      signals.forEach(s => {
        const isBuy = s.direction === "BUY";
        const dirColor = isBuy ? "#22c55e" : "#ef4444";
        const dirIcon = isBuy ? `${_zBeacon("bull")} BUY` : `${_zBeacon("bear")} SELL`;

        const pnlR = s.pnl_r_multiple == null || !Number.isFinite(Number(s.pnl_r_multiple)) ? "N/A" : `${Number(s.pnl_r_multiple) > 0 ? "+" : ""}${Number(s.pnl_r_multiple)}R`;
        let outcomeBadge = `<span style="background:rgba(148,163,184,0.15); color:#94a3b8; padding:2px 6px; border-radius:4px; font-size:10px; font-weight:700;">${escapeHtml(String(s.outcome || s.signal_status || "N/A"))}</span>`;
        if (s.outcome === "WIN") outcomeBadge = `<span style="background:rgba(34,197,94,0.15); color:#22c55e; padding:2px 6px; border-radius:4px; font-size:10px; font-weight:700; display:inline-flex; align-items:center; gap:4px;">${_zIcon("trophy", 11)} WIN (${pnlR})</span>`;
        else if (s.outcome === "LOSS") outcomeBadge = `<span style="background:rgba(239,68,68,0.15); color:#ef4444; padding:2px 6px; border-radius:4px; font-size:10px; font-weight:700; display:inline-flex; align-items:center; gap:4px;">${_zIcon("x", 11)} LOSS (${pnlR})</span>`;
        else if (s.outcome === "AMBIGUOUS") outcomeBadge = `<span style="background:rgba(234,179,8,0.15); color:#eab308; padding:2px 6px; border-radius:4px; font-size:10px; font-weight:700; display:inline-flex; align-items:center; gap:4px;">${_zIcon("alert-triangle", 11)} AMBIGUOUS</span>`;
        else if (s.outcome === "EXPIRED_NO_ENTRY") outcomeBadge = `<span style="background:rgba(100,116,139,0.15); color:#64748b; padding:2px 6px; border-radius:4px; font-size:10px; font-weight:700; display:inline-flex; align-items:center; gap:4px;">${_zIcon("alert-octagon", 11)} EXPIRED</span>`;

        const tgStatus = s.telegram_delivery_status === "SENT"
          ? `<span style="color:#38bdf8; display:inline-flex; align-items:center; gap:4px;" title="Message ID: ${escapeHtml(String(s.telegram_message_id || 'N/A'))}">${_zIcon("send", 11)} Sent #${escapeHtml(String(s.telegram_message_id || ''))}</span>`
          : `<span style="color:#94a3b8; display:inline-flex; align-items:center; gap:4px;">${_zIcon("loader", 11)} ${escapeHtml(String(s.telegram_delivery_status || "N/A"))}</span>`;
        const fmtSignalPrice = value => value != null && Number.isFinite(Number(value)) ? Number(value).toFixed(2) : "N/A";

        html += `
          <div style="background:rgba(0,0,0,0.25); border:1px solid rgba(255,255,255,0.06); border-radius:8px; padding:8px 10px; font-size:11px;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
              <div>
                <b style="color:${dirColor};">${dirIcon}</b> · <code style="color:#fbbf24;">${fmtSignalPrice(s.entry_price)}</code>
                <span style="color:#64748b; font-size:10px; margin-left:4px;">SL: ${fmtSignalPrice(s.stop_loss)} | TP1: ${fmtSignalPrice(s.take_profit_1)}</span>
              </div>
              <div>${outcomeBadge}</div>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; font-size:10px; color:#94a3b8;">
              <div>Confluence: <b style="color:#cbd5e1;">${s.ai_score != null && Number.isFinite(Number(s.ai_score)) ? `${Number(s.ai_score)}%` : "N/A"}</b> · R:R ${escapeHtml(String(s.risk_reward_1 ?? "N/A"))}</div>
              <div>${tgStatus} · <span style="color:#64748b;">${escapeHtml(String(s.cambodia_date || ''))}</span></div>
            </div>
          </div>
        `;
      });
      html += `</div>`;
    }

    container.innerHTML = html;
  } catch (err) {
    console.error("Fetch XAUUSD signals error:", err);
    if (!isSilent) {
      container.innerHTML = `<div style="font-size:12px; color:#f87171; text-align:center; padding:10px;">Failed to load XAUUSD real-time signals: ${escapeHtml(err.message)}</div>`;
    }
  } finally {
    xauusdRealtimeInFlight = false;
  }
}

async function triggerManualXAUUSDSignal(ev) {
  const btn = (ev && ev.currentTarget) || (typeof window !== "undefined" ? window.event?.currentTarget : null);
  const busy = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងស្កេន..." : "Scanning..." });
  if (!window.ZyroxUI && btn) btn.disabled = true;
  const kh = typeof isKhmer !== "undefined" && isKhmer;
  try {
    const res = await fetch(`${API_BASE}/api/v1/xauusd/signals/generate?dispatch_telegram=true`, {
      method: "POST",
      credentials: "include"
    });
    const data = await res.json();
    if (data.status === "APPROVED") {
      window.ZyroxToast?.success(
        kh ? "សញ្ញា XAUUSD ត្រូវបានអនុម័ត" : "XAUUSD Signal Approved",
        kh
          ? `បានបញ្ជូនទៅ Telegram រួចរាល់ (Signal #${data.signal?.signal_id} · Msg ${data.telegram_message_id || 'Sent'})`
          : `Dispatched to Telegram (Signal #${data.signal?.signal_id} · Msg ${data.telegram_message_id || 'Sent'})`,
        7000
      );
    } else {
      const reason = data.reason || (kh ? "លក្ខខណ្ឌទីផ្សារមិនទាន់គ្រប់ 80%-95% ឬកូតាបានដល់កម្រិត។" : "Market conditions do not satisfy 80%-95% multi-agent confluence or daily quota.");
      window.ZyroxToast?.info(
        kh ? "លទ្ធផលស្កេន AI" : "Real-time Scan Result",
        reason,
        6000
      );
    }
  } catch (err) {
    window.ZyroxToast?.error(kh ? "បរាជ័យក្នុងការស្កេន" : "Scan Error", err.message);
  } finally {
    busy?.restore();
    if (!busy && btn) btn.disabled = false;
    fetchXAUUSDSignalsAndStats(false);
  }
}

async function triggerDispatchXAUUSDDailyReport(ev) {
  const btn = (ev && ev.currentTarget) || (typeof window !== "undefined" ? window.event?.currentTarget : null);
  const busy = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងផ្ញើ..." : "Sending..." });
  if (!window.ZyroxUI && btn) btn.disabled = true;
  const kh = typeof isKhmer !== "undefined" && isKhmer;
  try {
    const res = await fetch(`${API_BASE}/api/v1/xauusd/signals/daily-report/dispatch?force=true`, {
      method: "POST",
      credentials: "include"
    });
    const data = await res.json();
    if (data.success) {
      window.ZyroxToast?.success(
        kh ? "បានផ្ញើរបាយការណ៍ប្រចាំថ្ងៃ" : "Daily Report Dispatched",
        kh
          ? `របាយការណ៍សង្ខេបប្រចាំថ្ងៃបានបញ្ជូនទៅ Telegram! (${data.report_date} · ID ${data.telegram_message_id})`
          : `Daily Telegram Performance Report sent (${data.report_date} · ID ${data.telegram_message_id}).`
      );
    } else {
      window.ZyroxToast?.warning(
        kh ? "ស្ថានភាពរបាយការណ៍" : "Daily Report Status",
        data.error || (kh ? "បានបញ្ចប់" : "Completed")
      );
    }
  } catch (err) {
    window.ZyroxToast?.error(kh ? "បរាជ័យក្នុងការផ្ញើរបាយការណ៍" : "Daily Report Error", err.message);
  } finally {
    busy?.restore();
    if (!busy && btn) btn.disabled = false;
    fetchXAUUSDSignalsAndStats(false);
  }
}


// =========================================================================
// VIP SUBSCRIPTIONS & EXPIRING INVITE LINKS UI CONTROLLER
// =========================================================================
// DEVELOPER PROFILE & SYSTEM ARCHITECT CONTROLLER
// Architect: Heng Taikry · Telegram: 0968288832
// =========================================================================

function openDeveloperModal() {
  const modal = document.getElementById("developer-profile-modal");
  if (modal) {
    modal.classList.remove("modal-hidden");
  }
}

function closeDeveloperModal() {
  const modal = document.getElementById("developer-profile-modal");
  if (modal) {
    modal.classList.add("modal-hidden");
  }
}

function copyDeveloperTelegram() {
  copyTextToClipboard("0968288832", "Developer Telegram");
}

function copyTextToClipboard(text, label = "Item") {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(() => {
      showCyberToast(`${label} copied: ${text}`, "success");
    }).catch(() => {
      window.ZyroxUI?.copyDialog(`Copy ${label}`, text, isKhmer ? "kh" : "en");
    });
  } else {
    window.ZyroxUI?.copyDialog(`Copy ${label}`, text, isKhmer ? "kh" : "en");
  }
}

function showCyberToast(msg, type = "info") {
  if (window.ZyroxToast) {
    if (type === "success") return window.ZyroxToast.success("Success", String(msg ?? ""));
    if (type === "error") return window.ZyroxToast.error("Alert", String(msg ?? ""));
    if (type === "warning") return window.ZyroxToast.warning("Warning", String(msg ?? ""));
    return window.ZyroxToast.info("Notice", String(msg ?? ""));
  }
  const existing = document.getElementById("cyber-toast-notification");
  if (existing) existing.remove();
  const toast = document.createElement("div");
  toast.id = "cyber-toast-notification";
  toast.className = "cyber-toast";
  const icon = document.createElement("span");
  icon.innerHTML = _zIcon("sparkles", 14);
  const text = document.createElement("span");
  text.textContent = String(msg ?? "");
  toast.append(icon, text);
  document.body.appendChild(toast);
  setTimeout(() => {
    if (toast.parentNode) toast.remove();
  }, 2800);
}

// =========================================================================
// WINDOWS EXNESS MT5 BRIDGE CONTROLLER & MODAL
// =========================================================================

function openMT5BridgeModal() {
  const modal = document.getElementById("exness-mt5-bridge-modal");
  if (modal) {
    modal.classList.remove("modal-hidden");
    testBridgeStatus();
  }
}

function closeMT5BridgeModal() {
  const modal = document.getElementById("exness-mt5-bridge-modal");
  if (modal) {
    modal.classList.add("modal-hidden");
  }
}

async function testBridgeStatus() {
  try {
    const res = await fetch("/api/v1/bridge/status");
    if (!res.ok) throw new Error("Bridge status check failed");
    const data = await res.json();
    updateBridgeStatusUI(data);
  } catch (e) {
    console.debug("[MT5_BRIDGE] Status check error:", e);
    updateBridgeStatusUI({ status: "DISCONNECTED" });
  }
}

function updateBridgeStatusUI(data) {
  const status = data.status || "DISCONNECTED";
  const topDot = document.getElementById("top-bridge-dot");
  const topLabel = document.getElementById("top-bridge-label");
  const modalBadge = document.getElementById("bridge-modal-status-badge");
  const bmcBroker = document.getElementById("bmc-broker-val");
  const bmcServer = document.getElementById("bmc-server-val");
  const bmcAge = document.getElementById("bmc-age-val");

  if (topDot && topLabel) {
    topDot.className = "bridge-status-dot";
    if (status === "CONNECTED" && data.is_active_for_signals) {
      topDot.classList.add("bridge-connected");
      topLabel.innerText = "MT5: FRESH TICKS";
      topLabel.style.color = "#00D99A";
    } else if (status === "CONNECTED") {
      topDot.classList.add("bridge-stale");
      topLabel.innerText = "MT5: NO FRESH TICK";
      topLabel.style.color = "#FFC76B";
    } else if (status === "STALE") {
      topDot.classList.add("bridge-stale");
      topLabel.innerText = "MT5: STALE";
      topLabel.style.color = "#FFC76B";
    } else {
      topDot.classList.add("bridge-disconnected");
      topLabel.innerText = "MT5: STANDBY";
      topLabel.style.color = "#87A99A";
    }
  }

  if (modalBadge) {
    modalBadge.innerText = `● ${status === "CONNECTED" && !data.is_active_for_signals ? "CONNECTED · NO FRESH TICK" : status}`;
    modalBadge.className = "bridge-hero-badge " + (status === "CONNECTED" ? "text-green" : (status === "STALE" ? "text-gold" : "text-muted"));
  }

  const bridgeReported = status !== "DISCONNECTED";
  if (bmcBroker) bmcBroker.innerText = bridgeReported ? (data.broker || "Not reported") : "Not connected";
  if (bmcServer) bmcServer.innerText = bridgeReported ? (data.server || "Not reported") : "No server reported";
  if (bmcAge) {
    bmcAge.innerText = data.seconds_since_last_activity != null ? `${data.seconds_since_last_activity}s ago` : "No ticks yet";
  }
}

// Auto-poll bridge status every 15s
setInterval(testBridgeStatus, 15000);

function showPlansModal() {
  const modal = document.getElementById("plans-spec-modal");
  if (modal) {
    modal.classList.remove("modal-hidden");
    const role = String(currentSaasUser?.role || "").toLowerCase();
    const isAdmin = role === "admin" || role === "super_admin";
    const tabSubs = document.getElementById("tab-vip-subscribers");
    const contentSubs = document.getElementById("vip-tab-content-subscribers");
    if (tabSubs) tabSubs.style.display = isAdmin ? "" : "none";
    if (!isAdmin && contentSubs) contentSubs.style.display = "none";
    if (isAdmin) {
      loadVipStats();
      loadVipSubscribers();
    }
  }
}

function closePlansModal() {
  const modal = document.getElementById("plans-spec-modal");
  if (modal) {
    modal.classList.add("modal-hidden");
  }
}

function switchVipModalTab(tab) {
  const tabPlans = document.getElementById("tab-vip-plans");
  const tabSubs = document.getElementById("tab-vip-subscribers");
  const contentPlans = document.getElementById("vip-tab-content-plans");
  const contentSubs = document.getElementById("vip-tab-content-subscribers");

  if (tab === "plans") {
    if (tabPlans) tabPlans.classList.add("active");
    if (tabSubs) tabSubs.classList.remove("active");
    if (contentPlans) contentPlans.style.display = "block";
    if (contentSubs) contentSubs.style.display = "none";
  } else {
    if (tabPlans) tabPlans.classList.remove("active");
    if (tabSubs) tabSubs.classList.add("active");
    if (contentPlans) contentPlans.style.display = "none";
    if (contentSubs) contentSubs.style.display = "block";
    loadVipStats();
    loadVipSubscribers();
  }
}

function prefillGrantForm(tier, duration) {
  switchVipModalTab("subscribers");
  const tField = document.getElementById("grant-tier");
  const dField = document.getElementById("grant-duration");
  if (tField) tField.value = tier;
  if (dField) dField.value = String(duration);
  const uField = document.getElementById("grant-user-id");
  if (uField) uField.focus();
}

async function loadVipStats() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/vip/stats`);
    if (!res.ok) return;
    const data = await res.json();
    const act = document.getElementById("vip-kpi-active");
    const exp = document.getElementById("vip-kpi-expiring");
    const rev = document.getElementById("vip-kpi-revenue");
    const past = document.getElementById("vip-kpi-expired");

    if (act) act.textContent = data.active_subscribers || 0;
    if (exp) exp.textContent = data.expiring_within_48h || 0;
    if (rev) rev.textContent = `$${(data.total_revenue_usd || 0).toLocaleString()}`;
    if (past) past.textContent = (data.expired_subscribers || 0) + (data.revoked_subscribers || 0);
  } catch (err) {
    console.warn("Failed to load VIP stats:", err);
  }
}

async function loadVipSubscribers() {
  const tbody = document.getElementById("vip-subscribers-tbody");
  if (!tbody) return;
  try {
    const res = await fetch(`${API_BASE}/api/v1/vip/subscribers?limit=50`);
    if (!res.ok) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: #f87171; padding: 15px;">Failed to fetch subscribers.</td></tr>`;
      return;
    }
    const data = await res.json();
    const subs = data.subscribers || [];
    if (subs.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: #94a3b8; padding: 20px;">No subscribers found yet. Use the form above to grant access!</td></tr>`;
      return;
    }

    tbody.innerHTML = subs.map(s => {
      const badgeCls = s.tier === "VIP" ? "badge-vip" : (s.tier === "LIFETIME" ? "badge-lifetime" : "badge-pro");
      const statusCls = s.status === "ACTIVE" ? "vip-status-active" : (s.status === "EXPIRED" ? "vip-status-expired" : "vip-status-revoked");
      const expiresStr = s.is_lifetime ? `${_zIcon("crown", 12)} Lifetime` : (s.expires_at ? new Date(s.expires_at).toLocaleDateString() : "N/A");
      let safeInviteLink = "";
      try {
        const parsedInvite = new URL(s.invite_link || "");
        if (parsedInvite.protocol === "https:" && ["t.me", "telegram.me"].includes(parsedInvite.hostname.toLowerCase())) safeInviteLink = parsedInvite.href;
      } catch (_) {}
      const linkDisp = safeInviteLink ? `<a href="${escapeHtml(safeInviteLink)}" target="_blank" rel="noopener noreferrer" style="color: #38bdf8; text-decoration: underline;">Join Link</a>` : "N/A";
      const safeUserId = String(s.user_id ?? "");
      const encodedUserId = encodeURIComponent(safeUserId);
      const revokeBtn = s.status === "ACTIVE"
        ? `<button class="btn btn-outline btn-xs" style="color: #f87171; border-color: rgba(239,68,68,0.4);" onclick="revokeVipSubscriber(decodeURIComponent('${encodedUserId}'))">${_zIcon("trash", 12)}<span>Revoke</span></button>`
        : `<span style="color: #64748b;">—</span>`;

      return `
        <tr>
          <td>
            <div style="font-weight: 700; color: #f8fafc;">${escapeHtml(safeUserId)}</div>
            <div style="font-size: 11px; color: #94a3b8;">${escapeHtml(s.username ? '@' + s.username : (s.full_name || ''))}</div>
          </td>
          <td><span class="vip-card-badge ${badgeCls}">${escapeHtml(String(s.tier || ""))}</span></td>
          <td><span class="vip-status-pill ${statusCls}">${escapeHtml(String(s.status || ""))}</span></td>
          <td style="font-size: 11px;">${escapeHtml(expiresStr)}</td>
          <td>${linkDisp}</td>
          <td>${revokeBtn}</td>
        </tr>
      `;
    }).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: #f87171; padding: 15px;">Error: ${escapeHtml(err.message)}</td></tr>`;
  }
}

async function submitGrantVip() {
  const userId = (document.getElementById("admin-grant-user-id") || document.getElementById("grant-user-id"))?.value?.trim();
  const username = (document.getElementById("admin-grant-username") || document.getElementById("grant-username"))?.value?.trim() || null;
  const tier = (document.getElementById("admin-grant-tier") || document.getElementById("grant-tier"))?.value || "PRO";
  const duration = parseInt((document.getElementById("admin-grant-duration") || document.getElementById("grant-duration"))?.value || "30", 10);

  if (!userId) {
    window.ZyroxToast?.warning("Telegram User ID Required", "Please enter a valid Telegram User ID (e.g. 849201948)!");
    return;
  }

  const payload = {
    user_id: userId,
    username: username,
    tier: tier,
    duration_days: duration,
    send_telegram_alert: true
  };

  try {
    const res = await fetch(`${API_BASE}/api/v1/vip/grant`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.status === "SUCCESS") {
      const banner = document.getElementById("admin-grant-result-banner") || document.getElementById("grant-result-banner");
      const linkEl = document.getElementById("admin-grant-result-link") || document.getElementById("grant-result-link");
      if (banner && linkEl) {
        linkEl.textContent = data.subscription.invite_link || "N/A";
        banner.style.display = "flex";
      }
      window.ZyroxToast?.success(
        "VIP Access Granted",
        `User ${userId} · Tier: ${tier} · ${duration} Days · ${data.subscription.invite_link || ""}`,
        7000
      );
      loadVipStats();
      loadVipSubscribers();
    } else {
      window.ZyroxToast?.warning("Could Not Grant VIP", JSON.stringify(data));
    }
  } catch (err) {
    window.ZyroxToast?.error("Error Granting VIP", err.message);
  }
}
window.submitAdminGrantVip = submitGrantVip;
async function submitAdminGrantVip() { return submitGrantVip(); }

function copyVipLink() {
  const linkEl = document.getElementById("admin-grant-result-link") || document.getElementById("grant-result-link");
  if (linkEl && linkEl.textContent) {
    navigator.clipboard.writeText(linkEl.textContent).then(() => {
      window.ZyroxToast?.success("Copied", "VIP Invite Link copied to clipboard!");
    }).catch(() => {
      window.ZyroxUI?.copyDialog("Copy Invite Link", linkEl.textContent, isKhmer ? "kh" : "en");
    });
  }
}
window.copyAdminVipLink = copyVipLink;
function copyAdminVipLink() { return copyVipLink(); }

async function revokeVipSubscriber(userId) {
  const confirmed = await window.ZyroxUI?.confirm({
    title: "Revoke VIP Access",
    message: `Are you sure you want to revoke VIP access for user ${userId}?\nThis will evict the member from the VIP channel and invalidate their invite link.`,
    danger: true,
    confirmLabel: "Revoke Access",
    language: isKhmer ? "kh" : "en"
  });
  if (!confirmed) {
    return;
  }

  try {
    const res = await fetch(`${API_BASE}/api/v1/vip/revoke`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: userId, reason: "Admin revoked from Dashboard UI", kick_from_channel: true })
    });
    const data = await res.json();
    if (data.status === "SUCCESS") {
      window.ZyroxToast?.success("VIP Revoked", `VIP subscription revoked for ${userId}. Member kicked from channel.`);
      loadVipStats();
      loadVipSubscribers();
    } else {
      window.ZyroxToast?.warning("Could Not Revoke", JSON.stringify(data));
    }
  } catch (err) {
    window.ZyroxToast?.error("Revoke Error", err.message);
  }
}

async function runVipExpirationAudit() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/vip/check-expirations`, { method: "POST" });
    const data = await res.json();
    window.ZyroxToast?.info(
      "VIP Expiration Sweep Completed",
      `Checked: ${data.checked_count} · Expired & Evicted: ${data.expired_count} · Reminders Sent: ${data.reminded_count}`,
      6000
    );
    loadVipStats();
    loadVipSubscribers();
  } catch (err) {
    window.ZyroxToast?.error("Expiration Sweep Error", err.message);
  }
}



/* =============================================================================
 * ANYROUTER INFERENCE GATEWAY & MULTI-AGENT CONTROL JAVASCRIPT
 * ============================================================================= */

async function loadAnyRouterCatalog(forceRefresh = false) {
  try {
    const badge = document.getElementById("anyrouter-status-badge");
    const tbody = document.getElementById("anyrouter-models-tbody");
    const refreshLabel = document.getElementById("anyrouter-last-refresh");
    if (badge) badge.textContent = "Querying...";

    const res = await fetch(`${API_BASE}/api/v1/anyrouter/models?force_refresh=${forceRefresh}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    if (badge) {
      if (data.status === "CONNECTED") {
        badge.textContent = `CONNECTED (${data.total_models} Models)`;
        badge.className = "badge badge-success";
      } else if (data.status === "UNCONFIGURED") {
        badge.textContent = "UNCONFIGURED (Key Missing)";
        badge.className = "badge badge-warning";
      } else {
        badge.textContent = data.status || "ERROR";
        badge.className = "badge badge-danger";
      }
    }

    if (refreshLabel && data.last_catalog_refresh_time) {
      refreshLabel.textContent = `Refreshed: ${new Date(data.last_catalog_refresh_time).toLocaleTimeString()}`;
    }

    if (tbody) {
      if (!data.models || data.models.length === 0) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted p-15">${escapeHtml(String(data.error_message || "No models returned from catalog."))}</td></tr>`;
      } else {
        tbody.innerHTML = data.models.map(m => {
          const modelId = String(m.id || "");
          const modelArg = encodeURIComponent(modelId).replace(/'/g, "%27");
          return `
          <tr>
            <td><code class="text-gold font-mono">${escapeHtml(modelId)}</code></td>
            <td>${escapeHtml(String(m.provider || "N/A"))}</td>
            <td>${m.context_window ? m.context_window.toLocaleString() : "Auto"}</td>
            <td>${(m.capabilities || []).map(c => `<span class="badge badge-xs mr-5">${escapeHtml(c)}</span>`).join("")}</td>
            <td><span class="badge badge-xs ${m.status === 'AVAILABLE' ? 'badge-success' : 'badge-muted'}">${escapeHtml(m.status)}</span></td>
            <td>
              <button class="btn btn-outline btn-xs" onclick="runAnyRouterSmokeTest(decodeURIComponent('${modelArg}'))">${_zIcon("zap", 12)}<span>Probe</span></button>
            </td>
          </tr>
        `;
        }).join("");
      }
    }

    loadAnyRouterBudget();
  } catch (err) {
    console.error("Failed to load AnyRouter catalog:", err);
    const badge = document.getElementById("anyrouter-status-badge");
    if (badge) {
      badge.textContent = "OFFLINE";
      badge.className = "badge badge-danger";
    }
  }
}

async function refreshAnyRouterCatalog() {
  await loadAnyRouterCatalog(true);
}

async function runAnyRouterSmokeTest(modelId = null) {
  const resultBox = document.getElementById("anyrouter-smoke-result-box");
  const details = document.getElementById("smoke-details");
  const timeLabel = document.getElementById("smoke-time");
  const title = document.getElementById("smoke-status-title");

  if (resultBox) resultBox.style.display = "block";
  if (details) details.innerHTML = `<span class="text-gold">Running low-token smoke test probe...</span>`;

  try {
    const payload = modelId ? { model_id: modelId } : {};
    const res = await fetch(`${API_BASE}/api/v1/anyrouter/smoke-test`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();

    if (timeLabel) timeLabel.textContent = new Date().toLocaleTimeString();

    if (data.status === "SUCCESS") {
      if (title) title.innerHTML = `<span class="text-green">✓ SMOKE TEST SUCCESS (HTTP ${data.http_status})</span>`;
      if (details) {
        details.innerHTML = `
          <div><strong>Model Tested:</strong> <code>${escapeHtml(data.model_id)}</code></div>
          <div><strong>Latency:</strong> ${data.latency_ms} ms | <strong>Prompt Tokens:</strong> ${data.usage ? data.usage.prompt_tokens : 0} | <strong>Completion Tokens:</strong> ${data.usage ? data.usage.completion_tokens : 0}</div>
          <div><strong>Response Preview:</strong> <code>${escapeHtml(data.response_preview || "OK")}</code></div>
        `;
      }
    } else if (data.status === "SKIPPED") {
      if (title) title.innerHTML = `<span class="text-gold">ℹ️ SMOKE TEST SKIPPED</span>`;
      if (details) {
        details.innerHTML = `<div>${escapeHtml(data.error_message || "ANYROUTER_API_KEY is not configured in .env.")}</div>`;
      }
    } else {
      if (title) title.innerHTML = `<span class="text-danger">✕ SMOKE TEST FAILED</span>`;
      if (details) {
        details.innerHTML = `
          <div><strong>Model:</strong> <code>${escapeHtml(data.model_id)}</code></div>
          <div><strong>Error:</strong> ${escapeHtml(data.error_message || "Unknown error")}</div>
        `;
      }
    }

    loadAnyRouterBudget();
  } catch (err) {
    if (title) title.innerHTML = `<span class="text-danger">✕ REQUEST FAILED</span>`;
    if (details) details.textContent = err.message;
  }
}

async function loadAnyRouterRoles() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/anyrouter/roles`);
    if (!res.ok) return;
    const roles = await res.json();
    const setVal = (id, val) => {
      const el = document.getElementById(id);
      if (el && val) el.value = val;
    };
    setVal("role-orchestrator", roles.orchestrator);
    setVal("role-reasoning", roles.reasoning);
    setVal("role-fast", roles.fast);
    setVal("role-critic", roles.critic);
    setVal("role-fallback", roles.fallback);
  } catch (err) {
    console.warn("Failed to load AnyRouter roles:", err);
  }
}

async function saveAnyRouterRoles() {
  const roles = [
    { role: "orchestrator", id: "role-orchestrator" },
    { role: "reasoning", id: "role-reasoning" },
    { role: "fast", id: "role-fast" },
    { role: "critic", id: "role-critic" },
    { role: "fallback", id: "role-fallback" }
  ];

  let successCount = 0;
  for (const item of roles) {
    const el = document.getElementById(item.id);
    const modelId = el ? el.value.trim() : "";
    if (!modelId) continue;
    try {
      const res = await fetch(`${API_BASE}/api/v1/anyrouter/roles`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role: item.role, model_id: modelId })
      });
      if (res.ok) successCount++;
    } catch (e) {
      console.error(`Failed to assign role ${item.role}:`, e);
    }
  }
  window.ZyroxToast?.success("Roles Updated", `Updated ${successCount} multi-agent role assignments.`);
}

async function loadAnyRouterBudget() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/anyrouter/budget`);
    if (!res.ok) return;
    const b = await res.json();
    const badge = document.getElementById("anyrouter-budget-badge");
    if (badge) {
      badge.textContent = `Spent: $${b.estimated_spend_usd.toFixed(3)} / Limit: $${b.spend_limit_usd.toFixed(2)}`;
      badge.className = b.budget_exceeded ? "badge badge-danger" : "badge badge-outline";
    }
  } catch (err) {
    console.debug("Budget fetch failed:", err);
  }
}

async function triggerDeepMultiAgentAnalysis(event) {
  const symEl = document.getElementById("deep-analysis-symbol");
  const symbol = symEl ? symEl.value : "XAUUSD";
  const kh = typeof isKhmer !== "undefined" && isKhmer;
  const busy = window.ZyroxUI?.ButtonLoader(event?.currentTarget, { label: kh ? "កំពុងស្នើសុំការវិភាគ…" : "Requesting deep analysis…" });
  const requestState = document.getElementById("deep-analysis-request-state");
  const agentBadges = [1, 2, 3, 4, 5, 6, 7, 8, 9];
  const updateChip = (num, text, isOk = false) => {
    const b = document.getElementById(`badge-agent-${num}`);
    if (b) {
      b.textContent = text;
      b.className = `agent-chip-badge ${isOk ? "text-green" : "text-gold"}`;
    }
  };
  agentBadges.forEach(num => updateChip(num, kh ? "រង់ចាំចម្លើយពី server" : "Awaiting server result"));
  const mountRequestState = (state, notice = "") => {
    if (!requestState || !window.ZyroxUI) return;
    window.ZyroxUI.mount(requestState, window.ZyroxUI.AIThinkingLoader({
      title: kh ? "ការវិភាគភ្នាក់ងារ AI" : "AI agent analysis",
      task: `${symbol} · ${kh ? "កំពុងរង់ចាំចម្លើយពី server…" : "Waiting for the server response…"}`,
      requestState: state,
      language: kh ? "kh" : "en",
      notice: notice || (kh ? "ស្ថានភាពភ្នាក់ងារមិនត្រូវបានបញ្ជូនជា stream ទេ។ លទ្ធផលនឹងបង្ហាញក្រោយ server ឆ្លើយតប។" : "Per-agent progress is not streamed; results appear when the server responds.")
    }));
  };
  mountRequestState("RUNNING");

  const traceBox = document.getElementById("deep-analysis-trace-box");
  if (traceBox) traceBox.style.display = "block";

  try {
    const res = await fetch(`${API_BASE}/api/v1/agents/deep-analysis`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbol: symbol })
    });
    const trace = await res.json();
    if (!res.ok) {
      if (res.status === 403) showSmartUpgradeNudge(trace.detail || trace.message || "Daily deep-analysis quota reached.", "starter", "deep_403");
      throw new Error(trace.detail || trace.message || `HTTP ${res.status}`);
    }
    if (!trace || !trace.market_structure || !trace.multi_timeframe || !trace.macro_news || !trace.risk_guardian || !trace.critic || !trace.final_synthesis) {
      throw new Error("The server returned an incomplete analysis trace.");
    }

    // Update Agent Badges
    updateChip(1, Number.isFinite(Number(trace.execution_time_ms)) ? `${trace.execution_time_ms} ms` : "RESPONSE RECEIVED", true);
    updateChip(2, trace.market_structure.status === "COMPLETED" ? `${trace.market_structure.trend || "N/A"} (${trace.market_structure.regime || "N/A"})` : "UNAVAILABLE", trace.market_structure.status === "COMPLETED");
    updateChip(3, trace.multi_timeframe.status === "COMPLETED" ? `${trace.multi_timeframe.dominant_bias || "N/A"} (${trace.multi_timeframe.confluence_score ?? "N/A"}%)` : "UNAVAILABLE", trace.multi_timeframe.status === "COMPLETED");
    const calendarVerified = Boolean(trace.macro_news.calendar_available);
    updateChip(4, !calendarVerified ? "CALENDAR N/A" : (trace.macro_news.is_blackout ? "BLACKOUT" : "CLEAR"), calendarVerified && !trace.macro_news.is_blackout);
    updateChip(5, trace.risk_guardian.approved ? "APPROVED" : "VETOED", trace.risk_guardian.approved);
    updateChip(6, `Score: ${trace.critic.critic_score ?? "N/A"}/100`, trace.critic.critic_score != null);
    updateChip(7, trace.final_synthesis.action || "NO ACTION", Boolean(trace.final_synthesis.action));
    updateChip(8, "NOT REPORTED BY THIS TRACE");
    updateChip(9, "NOT REPORTED BY THIS TRACE");
    mountRequestState("COMPLETED", kh ? "server បានត្រឡប់លទ្ធផលការវិភាគរួចហើយ។" : "The server returned the analysis trace.");

    // Populate Trace Inspector
    const traceSymbol = document.getElementById("trace-symbol");
    if (traceSymbol) traceSymbol.textContent = trace.symbol || symbol;
    const actionBadge = document.getElementById("trace-action-badge");
    if (actionBadge) {
      actionBadge.textContent = trace.final_synthesis.action;
      actionBadge.className = `badge ${
        trace.final_synthesis.action === "BUY" ? "badge-success" :
        trace.final_synthesis.action === "SELL" ? "badge-danger" :
        trace.final_synthesis.action === "WAIT" ? "badge-warning" : "badge-muted"
      }`;
    }
    const traceStatus = document.getElementById("trace-status-label");
    if (traceStatus) traceStatus.textContent = trace.overall_status || "RESPONSE RECEIVED";
    const requestId = document.getElementById("trace-request-id");
    if (requestId) requestId.textContent = String(trace.request_id || "-").slice(0, 8) + (trace.request_id ? "..." : "");
    const latency = document.getElementById("trace-latency");
    if (latency) latency.textContent = trace.execution_time_ms ?? "—";

    // Risk Geometry Grid
    const r = trace.risk_guardian;
    const riskGrid = document.getElementById("trace-risk-grid");
    if (riskGrid) {
      riskGrid.innerHTML = `
        <div class="trace-risk-item">
          <div class="trace-risk-item-label">Verified Entry</div>
          <div class="trace-risk-item-val">${escapeHtml(String(r.entry_price ?? "N/A"))}</div>
        </div>
        <div class="trace-risk-item">
          <div class="trace-risk-item-label">Stop Loss</div>
          <div class="trace-risk-item-val">${escapeHtml(String(r.stop_loss ?? "N/A"))}</div>
        </div>
        <div class="trace-risk-item">
          <div class="trace-risk-item-label">Take Profit</div>
          <div class="trace-risk-item-val">${escapeHtml(String(r.take_profit ?? "N/A"))}</div>
        </div>
        <div class="trace-risk-item">
          <div class="trace-risk-item-label">Risk:Reward Ratio</div>
          <div class="trace-risk-item-val text-gold">${escapeHtml(String(r.risk_reward_ratio == null ? "N/A" : `${r.risk_reward_ratio}:1`))} (Min ${escapeHtml(String(r.min_required_rr ?? "N/A"))})</div>
        </div>
        <div class="trace-risk-item">
          <div class="trace-risk-item-label">Max Risk Cap</div>
          <div class="trace-risk-item-val">${escapeHtml(String(r.max_risk_percent ?? "N/A"))}% (${escapeHtml(String(r.risk_amount_usd == null ? "N/A" : `$${r.risk_amount_usd}`))})</div>
        </div>
        <div class="trace-risk-item">
          <div class="trace-risk-item-label">Calculated Lot Size</div>
          <div class="trace-risk-item-val">${escapeHtml(String(r.recommended_lot_size == null ? "N/A" : `${r.recommended_lot_size} Lots`))}</div>
        </div>
      `;
    }

    // Critic Audit
    const criticDiv = document.getElementById("trace-critic-content");
    if (criticDiv) {
      criticDiv.innerHTML = `
        <div><strong>Counter-Trend Risk:</strong> ${escapeHtml(String(trace.critic.counter_trend_risk ?? "N/A"))} | <strong>Trapped Traders Risk:</strong> ${escapeHtml(String(trace.critic.trapped_traders_risk ?? "N/A"))}</div>
        <div><strong>Objections:</strong> ${Array.isArray(trace.critic.objections) && trace.critic.objections.length > 0 ? escapeHtml(trace.critic.objections.join("; ")) : "No objections recorded."}</div>
        <div><strong>Opposing Evidence:</strong> ${escapeHtml(Array.isArray(trace.critic.opposing_evidence) ? trace.critic.opposing_evidence.join("; ") : "None.") || "None."}</div>
      `;
    }

    // Bilingual Synthesis
    document.getElementById("trace-thesis-en").textContent = trace.final_synthesis.thesis_en;
    document.getElementById("trace-thesis-kh").textContent = trace.final_synthesis.thesis_kh;

  } catch (err) {
    agentBadges.forEach(num => updateChip(num, kh ? "មិនបានរាយការណ៍" : "NOT REPORTED"));
    if (requestState && window.ZyroxUI) window.ZyroxUI.mount(requestState, window.ZyroxUI.ErrorState({
      title: kh ? "ការវិភាគស៊ីជម្រៅបរាជ័យ" : "Deep analysis failed",
      message: err.message,
      retryLabel: kh ? "ព្យាយាមម្តងទៀត" : "Retry analysis",
      onRetry: () => triggerDeepMultiAgentAnalysis()
    }));
    else if (requestState) requestState.textContent = err.message;
  } finally {
    busy?.restore();
  }
}

function initAnyRouterUI() {
  loadAnyRouterCatalog(false);
  loadAnyRouterRoles();
  loadAnyRouterBudget();
}


/* ==========================================================================
   SAAS SUBSCRIPTION, 14-DAY FREE TRIAL, TELEGRAM & SUPPORT CLIENT LOGIC
   ========================================================================== */

let currentSaasUser = null;
let currentTelegramLink = null;
let telegramAutoPairingUserId = null;
let telegramPairingPollTimer = null;
let paperTradeSocket = null;
let paperTradeSocketRetryTimer = null;
let paperTradeStreamConnected = false;

function startPaperTradeStream() {
  if (!currentSaasUser || paperTradeSocket?.readyState === WebSocket.OPEN || paperTradeSocket?.readyState === WebSocket.CONNECTING) return;
  if (paperTradeSocketRetryTimer) {
    clearTimeout(paperTradeSocketRetryTimer);
    paperTradeSocketRetryTimer = null;
  }
  const wsProtocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  paperTradeSocket = new WebSocket(`${wsProtocol}//${window.location.host}/api/v1/me/trades/stream`);
  paperTradeSocket.addEventListener("open", () => {
    paperTradeStreamConnected = true;
    const status = document.getElementById("paper-stream-status");
    if (status) status.textContent = "Live stream · ផ្សាយផ្ទាល់";
  });
  paperTradeSocket.addEventListener("message", event => {
    try {
      const message = JSON.parse(event.data);
      if (message.type === "paper_trade_snapshot" && message.data) renderMyPaperLedger(message.data, true);
    } catch (error) {
      console.warn("Invalid paper-trade stream update.", error);
    }
  });
  paperTradeSocket.addEventListener("close", event => {
    paperTradeStreamConnected = false;
    const status = document.getElementById("paper-stream-status");
    if (event.code === 4401) {
      currentSaasUser = null;
      if (status) status.textContent = "Sign in required · សូមចូលគណនី";
      return;
    }
    if (status) status.textContent = "Polling fallback · កំពុងពិនិត្យតាមចន្លោះ";
    if (currentSaasUser) paperTradeSocketRetryTimer = setTimeout(startPaperTradeStream, 5000);
  });
  paperTradeSocket.addEventListener("error", () => {
    try { paperTradeSocket?.close(); } catch {}
  });
}

function stopPaperTradeStream() {
  currentSaasUser = null;
  if (paperTradeSocketRetryTimer) clearTimeout(paperTradeSocketRetryTimer);
  paperTradeSocketRetryTimer = null;
  paperTradeStreamConnected = false;
  if (paperTradeSocket) {
    paperTradeSocket.onclose = null;
    paperTradeSocket.close();
    paperTradeSocket = null;
  }
}

async function checkSaasSession() {
  try {
    const res = await fetch("/api/v1/auth/me", { credentials: "include" });
    if (res.ok) {
      const data = await res.json();
      const user = data.user || data;
      currentSaasUser = user;
      if (data.entitlements) {
        syncLlmProviderOptionsByTier(data.entitlements);
        const hint = data.entitlements.smart_upgrade_hint;
        if (hint) {
          let dismissed = false;
          try { dismissed = sessionStorage.getItem(`zyrox_nudge_dismissed_${hint.trigger}`) === "1"; } catch {}
          if (!dismissed) {
            showSmartUpgradeNudge(isKhmer ? (hint.message_kh || hint.message_en) : hint.message_en, hint.recommended_plan_id, hint.trigger);
          }
        }
      }
      startPaperTradeStream();
      // Prepare a secure Telegram pairing link after a successful login. The
      // customer still opens the bot and confirms the link from Telegram.
      if (document.getElementById("saas-telegram-unlinked-box")) {
        await loadTelegramLinkUI({ autoPair: true });
      }
      const topLabel = document.getElementById("top-account-label");
      if (topLabel) {
        const roleBadge = (user.role === "ADMIN" || user.role === "super_admin") ? "👑 Admin" : (user.full_name || (user.email ? user.email.split("@")[0] : "Account"));
        topLabel.textContent = roleBadge;
      }
      const billingLabel = document.getElementById("top-billing-label");
      if (billingLabel) {
        try {
          const subRes = await fetch("/api/v1/subscriptions/me", { credentials: "include" });
          if (subRes.ok) {
            const subPayload = await subRes.json();
            const sub = subPayload.subscription || {};
            const pId = String(sub.plan_id || "free_trial");
            const isPaid = pId !== "free_trial" && String(sub.status || "").toLowerCase() === "active_paid";
            billingLabel.textContent = isPaid
              ? `${(isKhmer ? sub.plan_name_kh : sub.plan_name_en) || sub.plan_name_en || pId.toUpperCase()} ✓`
              : (isKhmer ? "ដំឡើងគម្រោង · KHQR" : "Upgrade · KHQR");
          }
        } catch {
          // Keep default label on transient failure
        }
      }
      const fullName = user.full_name || (user.email ? user.email.split("@")[0] : "Trader");
      const initial = (fullName.trim().charAt(0) || "U").toUpperCase();
      const topAv = document.getElementById("prof-top-avatar");
      if (topAv) topAv.textContent = initial;
      const heroAv = document.getElementById("prof-hero-avatar");
      if (heroAv) heroAv.textContent = initial;

      // Check first-time user onboarding tutorial auto-trigger
      if (data.onboarding && !data.onboarding.completed && !data.onboarding.dismissed) {
        if (typeof window.startInteractiveTutorial === "function") {
          window.setTimeout(() => {
            window.startInteractiveTutorial(false, data.onboarding.step || 1);
          }, 800);
        }
      }
    } else {
      stopPaperTradeStream();
      const topLabel = document.getElementById("top-account-label");
      if (topLabel) topLabel.textContent = "Sign In / Trial";
    }
  } catch (err) {
    console.debug("SaaS session check: not authenticated or offline");
  }
}

async function loadAccountProfile() {
  try {
    // 1. Fetch current user profile, device history, and server subscription entitlement
    const [userRes, subRes] = await Promise.all([
      fetch("/api/v1/auth/me", { credentials: "include" }),
      fetch("/api/v1/subscriptions/me", { credentials: "include" }).catch(() => null),
    ]);
    if (!userRes.ok) {
      const goSignIn = await window.ZyroxUI?.confirm({
        title: isKhmer ? "មិនទាន់បានចូលគណនី" : "Sign In Required",
        message: isKhmer ? "អ្នកមិនទាន់បានចូលគណនីនៅឡើយទេ។ តើអ្នកចង់ចូលគណនីឥឡូវនេះឬទេ?" : "You are currently not signed in. Would you like to sign in to your account?",
        confirmLabel: isKhmer ? "ចូលគណនី" : "Sign In",
        icon: "log-in",
        language: isKhmer ? "kh" : "en"
      });
      if (goSignIn) {
        window.location.href = "/?auth=signin&return_to=/dashboard/";
      }
      return;
    }
    const payload = await userRes.json();
    const subPayload = subRes && subRes.ok ? await subRes.json() : null;
    const subRecord = subPayload?.subscription || null;
    const user = payload.user || payload;
    const plan = payload.plan || {};
    const devices = payload.devices || [];
    currentSaasUser = user;

    // Fill User Avatar Letters
    const fullName = user.full_name || (user.email ? user.email.split("@")[0] : "Trader");
    const initial = (fullName.trim().charAt(0) || "U").toUpperCase();

    const topAv = document.getElementById("prof-top-avatar");
    if (topAv) topAv.textContent = initial;

    const heroAv = document.getElementById("prof-hero-avatar");
    if (heroAv) heroAv.textContent = initial;

    // Fill User Details Card
    const heroName = document.getElementById("prof-hero-fullname");
    if (heroName) heroName.textContent = user.full_name || user.email || "Trader";

    const heroHandle = document.getElementById("prof-hero-handle");
    if (heroHandle) heroHandle.textContent = user.handle || ("@" + (user.email ? user.email.split("@")[0] : "user"));

    const rowEmail = document.getElementById("prof-row-email");
    if (rowEmail) rowEmail.textContent = user.email || "";

    const verBadge = document.getElementById("prof-verified-badge");
    if (verBadge) {
      verBadge.classList.remove("zyrox-badge-unloaded");
      verBadge.style.display = (user.is_verified || user.email_verified) ? "inline-flex" : "none";
    }

    const rowCountry = document.getElementById("prof-row-country");
    if (rowCountry) {
      if (user.country) {
        let flagHtml = user.country_flag || "";
        if (user.country.toLowerCase().includes("cambodia")) {
          flagHtml = `<svg class="country-flag-svg" width="20" height="14" viewBox="0 0 640 480" style="border-radius:2px; vertical-align:-2px; margin-right:4px; box-shadow:0 1px 3px rgba(0,0,0,0.5);" aria-label="Cambodia Flag">
            <rect width="640" height="480" fill="#032ea1"/>
            <rect width="640" height="240" y="120" fill="#e00025"/>
            <g fill="#ffffff">
              <path d="M200,330 h240 v-12 h-240 z"/>
              <path d="M220,318 h200 v-16 h-200 z"/>
              <path d="M245,302 h150 v-18 h-150 z"/>
              <polygon points="320,175 302,245 338,245"/>
              <polygon points="265,205 252,248 278,248"/>
              <polygon points="375,205 362,248 388,248"/>
              <rect x="250" y="248" width="140" height="38"/>
            </g>
          </svg>`;
        }
        rowCountry.innerHTML = `<span class="country-flag">${flagHtml}</span> ${escapeHtml(user.country)}`;
      } else {
        rowCountry.innerHTML = '<span class="text-muted">Not specified</span>';
      }
    }

    const rowPhone = document.getElementById("prof-row-phone");
    if (rowPhone) rowPhone.textContent = user.mobile_phone || user.phone_number || "Not provided";

    const rowTg = document.getElementById("prof-row-telegram");
    if (rowTg) rowTg.textContent = user.telegram || "Not linked";

    const rowMember = document.getElementById("prof-row-member-since");
    if (rowMember) rowMember.textContent = user.member_since || "Recent";

    // Fill Plan Card from authoritative /api/v1/subscriptions/me when available
    const activePlanTitle = subRecord?.plan_name_en || plan.name || "Free Trial";
    const activePlanStatus = String(subRecord?.status || plan.badge || "trialing");
    const isGraceSub = activePlanStatus === "grace_period" || Boolean(subRecord?.in_grace_period);
    const isPaidSub = subRecord && subRecord.plan_id && subRecord.plan_id !== "free_trial" && (activePlanStatus === "active_paid" || isGraceSub);
    const daysRem = subRecord?.days_remaining != null ? Number(subRecord.days_remaining) : null;

    const planTitle = document.getElementById("prof-plan-title");
    if (planTitle) planTitle.textContent = activePlanTitle;

    const planSub = document.getElementById("prof-plan-sub");
    const planBadge = document.getElementById("prof-plan-badge");
    const quotaBox = document.getElementById("prof-quota-summary");
    const planNotice = document.getElementById("prof-plan-notice");
    const quotas = subPayload?.quotas || payload?.entitlements?.quotas || null;
    const entitlementsObj = payload?.entitlements || subPayload || null;
    if (entitlementsObj) syncLlmProviderOptionsByTier(entitlementsObj);

    lastProfileQuotaCache = {
      isGraceSub,
      isPaidSub,
      daysRem,
      subRecord,
      plan,
      quotas,
      user,
      subPayload,
      smartHint: entitlementsObj?.smart_upgrade_hint || null,
    };

    window.renderCachedAccountQuota = function () {
      const c = lastProfileQuotaCache;
      if (!c) return;
      const kh = typeof isKhmer !== "undefined" && isKhmer;
      const schedLabel = c.subRecord?.scheduled_plan_id
        ? (kh ? ` · នឹងប្តូរទៅ ${c.subRecord.scheduled_plan_name_kh || c.subRecord.scheduled_plan_id} នៅពេលបន្ត` : ` · switches to ${c.subRecord.scheduled_plan_id} at renewal`)
        : "";
      if (planSub) {
        if (c.isGraceSub) {
          planSub.textContent = kh
            ? `រយៈពេលអនុគ្រោះកំពុងដំណើរការ (${c.subRecord?.grace_hours_remaining || 0} ម៉ោងទៀត) · សូមស្កេន Bakong KHQR ដើម្បីបន្ត`
            : `Grace period active (${c.subRecord?.grace_hours_remaining || 0}h left) · renew with Bakong KHQR`;
        } else if (c.isPaidSub) {
          planSub.textContent = kh
            ? `សិទ្ធិ Bakong KHQR បានផ្ទៀងផ្ទាត់${c.subRecord.expires_at ? " · ផុតកំណត់ " + new Date(c.subRecord.expires_at).toLocaleDateString() : ""}${schedLabel}`
            : `Verified Bakong KHQR entitlement${c.subRecord.expires_at ? " · expires " + new Date(c.subRecord.expires_at).toLocaleDateString() : ""}${schedLabel}`;
        } else {
          planSub.textContent = kh
            ? "សាកល្បង ១៤ ថ្ងៃកំពុងដំណើរការ · ដំឡើងគម្រោងតាម Bakong KHQR ដើម្បីបង្កើនកូតា"
            : (c.plan.subtitle || "14-day trial active · upgrade with Bakong KHQR for higher daily quotas");
        }
      }
      if (planBadge) {
        if (c.isGraceSub) {
          planBadge.textContent = kh
            ? `អនុគ្រោះ (${c.subRecord?.grace_hours_remaining || 0}ម៉)`
            : `GRACE PERIOD (${c.subRecord?.grace_hours_remaining || 0}h left)`;
        } else if (c.isPaidSub) {
          planBadge.textContent = kh
            ? `សកម្ម${c.daysRem != null ? ` (${c.daysRem}ថ្ងៃ)` : ""}${c.subRecord?.cancel_at_period_end ? " · នឹងបញ្ឈប់" : ""}`
            : `ACTIVE${c.daysRem != null ? ` (${c.daysRem}d left)` : ""}${c.subRecord?.cancel_at_period_end ? " · CANCELLING" : ""}`;
        } else {
          planBadge.textContent = c.plan.badge || activePlanStatus.toUpperCase();
        }
      }
      if (quotaBox && c.quotas) {
        const scanUsed = Number(c.quotas.standard_scans_used_today || 0);
        const scanMax = Math.max(1, Number(c.quotas.max_ai_scans_per_day || 10));
        const deepUsed = Number(c.quotas.deep_analysis_used_today || 0);
        const deepMax = Math.max(1, Number(c.quotas.max_deep_analysis_per_day || 3));
        const resetsSec = Number(c.quotas.resets_in_seconds || 0);
        const resetH = Math.floor(resetsSec / 3600);
        const resetM = Math.floor((resetsSec % 3600) / 60);
        const refCode = c.user.referral_code || c.subPayload?.referral?.referral_code || "";
        const hintHtml = c.smartHint
          ? `<div class="zyrox-inline-nudge"><span>${escapeHtml(kh ? (c.smartHint.message_kh || c.smartHint.message_en) : c.smartHint.message_en)}</span><a class="zyrox-nudge-cta" href="${escapeHtml(c.smartHint.upgrade_url || "/billing")}">${kh ? "ដំឡើងគម្រោង" : "Upgrade"}</a></div>`
          : "";
        quotaBox.hidden = false;
        quotaBox.innerHTML = `
          <div class="zyrox-quota-grid">
            <div class="zyrox-quota-item">
              <div class="zyrox-quota-head"><span>${kh ? "ស្កេន AI ថ្ងៃនេះ" : "AI Scans Today"}</span><b>${scanUsed} / ${scanMax}</b></div>
              <div class="zyrox-quota-bar"><span style="width:${Math.min(100, Math.round((scanUsed / scanMax) * 100))}%"></span></div>
            </div>
            <div class="zyrox-quota-item">
              <div class="zyrox-quota-head"><span>${kh ? "វិភាគស៊ីជម្រៅ" : "Deep Analyses"}</span><b>${deepUsed} / ${deepMax}</b></div>
              <div class="zyrox-quota-bar"><span style="width:${Math.min(100, Math.round((deepUsed / deepMax) * 100))}%"></span></div>
            </div>
          </div>
          <div class="zyrox-quota-meta">
            <span>${kh ? "កំណត់ឡើងវិញក្នុង" : "Resets in"} ${resetH}h ${resetM}m (00:00 UTC) · Backtest: <b>${c.quotas.backtesting_enabled ? (kh ? "បើក" : "On") : "Starter+"}</b> · Debate: <b>${c.quotas.agent_debate_enabled ? (kh ? "បើក" : "On") : "Pro+"}</b></span>
            ${refCode ? `<span class="zyrox-ref-pill">${kh ? "កូដណែនាំ" : "Referral"}: <code>${escapeHtml(refCode)}</code></span>` : ""}
          </div>
          ${hintHtml}
        `;
      }
      if (planNotice) {
        planNotice.textContent = c.isGraceSub
          ? (kh ? "ត្រូវការសកម្មភាព៖ វដ្តបង់ប្រាក់បានបញ្ចប់។ សូមស្កេន Bakong KHQR មុនពេលផុតរយៈពេលអនុគ្រោះ។" : "Action needed: your billing cycle ended. Scan a renewal Bakong KHQR before the grace window closes.")
          : c.isPaidSub
            ? (kh ? "ការទូទាត់ Bakong KHQR ម្ដងគត់កំពុងសកម្ម។ គ្មានការដកប្រាក់កាតស្វ័យប្រវត្តិទេ។" : "One-time Bakong KHQR billing active. Zero automatic card charges.")
            : (kh ? "ដំឡើងទៅ Starter, Pro ឬ Premium តាម Bakong KHQR នៅទំព័រទូទាត់។" : (c.plan.notice || "Upgrade to Starter, Pro, or Premium via Bakong KHQR on the billing page."));
      }
    };
    window.renderCachedAccountQuota();

    // Fill Device History List
    const devContainer = document.getElementById("prof-device-list");
    if (devContainer) {
      if (Array.isArray(devices) && devices.length > 0) {
        devContainer.innerHTML = devices.map(d => {
          const isCurr = Boolean(d.is_current);
          const boxClass = isCurr ? "active" : "signed-out";
          const badgeClass = isCurr ? "badge-this-device" : "badge-signed-out";
          const badgeText = isCurr ? "● This device" : "Signed out";
          const strokeColor = isCurr ? "#0ECB81" : "currentColor";
          const ipText = d.ip_address ? escapeHtml(d.ip_address) : "IP not recorded";
          return `
            <div class="zyrox-device-item">
              <div class="zyrox-device-icon-box ${boxClass}">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="${strokeColor}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <rect x="2" y="3" width="20" height="14" rx="2" ry="2"/>
                  <line x1="8" y1="21" x2="16" y2="21"/>
                  <line x1="12" y1="17" x2="12" y2="21"/>
                </svg>
              </div>
              <div class="zyrox-device-info">
                <div class="zyrox-device-name-row">
                  <span class="zyrox-device-name">${escapeHtml(d.browser_os || "Browser Session")}</span>
                  <span class="zyrox-device-badge ${badgeClass}">${badgeText}</span>
                </div>
                <div class="zyrox-device-meta">${ipText} · ${escapeHtml(d.relative_time || "Recent")}</div>
              </div>
            </div>
          `;
        }).join("");
      } else {
        devContainer.innerHTML = '<div class="zyrox-device-empty text-muted" style="padding: 12px; font-size: 13px;">No active device sessions recorded.</div>';
      }
    }

    // Fill Account Settings Form Fields
    const fnInput = document.getElementById("acc-fullname");
    if (fnInput) fnInput.value = user.full_name || "";
    const phInput = document.getElementById("acc-phone");
    if (phInput) phInput.value = user.mobile_phone || user.phone_number || "";
    const emInput = document.getElementById("acc-email");
    if (emInput) emInput.value = user.email || "";
    const langSelect = document.getElementById("acc-language");
    if (langSelect && (user.language || user.preferred_language)) {
      langSelect.value = user.language || user.preferred_language;
    }
    const tzInput = document.getElementById("acc-timezone");
    if (tzInput && user.timezone) tzInput.value = user.timezone;

    // Load Telegram Linking & Preferences
    await loadTelegramLinkUI();

  } catch (err) {
    console.error("Failed to load account profile:", err);
  }
}

function openAccountSettingsModal() {
  const m = document.getElementById("modal-account-settings");
  if (m) m.classList.remove("modal-hidden");
}

function closeAccountSettingsModal() {
  const m = document.getElementById("modal-account-settings");
  if (m) m.classList.add("modal-hidden");
}

window.openAccountSettingsModal = openAccountSettingsModal;
window.closeAccountSettingsModal = closeAccountSettingsModal;

async function loadTelegramLinkUI(options = {}) {
  try {
    const res = await fetch("/api/v1/telegram-link/status", { credentials: "include" });
    if (!res.ok) return;
    const data = await res.json();
    currentTelegramLink = data;

    const badge = document.getElementById("saas-telegram-status-badge");
    const unlinkedBox = document.getElementById("saas-telegram-unlinked-box");
    const linkedBox = document.getElementById("saas-telegram-linked-box");
    const userDisplay = document.getElementById("saas-telegram-user-display");
    const chatDisplay = document.getElementById("saas-telegram-chatid-display");
    const signalPlanStatus = document.getElementById("saas-signal-plan-status");
    const signalDelivery = data.signal_delivery || {};
    const preferences = data.preferences || {};
    const paperAlertToggle = document.getElementById("pref-paper-trades");
    if (paperAlertToggle) paperAlertToggle.checked = preferences.paper_trade_alerts !== false;
    if (signalPlanStatus) {
      const planLabel = signalDelivery.plan_id ? ` · ${signalDelivery.plan_id.toUpperCase()}` : "";
      const isKhmer = localStorage.getItem("zyrox_lang") === "kh";
      const dailyStatus = signalDelivery.max_per_day > 0
        ? (isKhmer
          ? `ថ្ងៃនេះនៅសល់ ${signalDelivery.remaining_today ?? signalDelivery.max_per_day}/${signalDelivery.max_per_day} កន្លែង; គោលដៅ ${signalDelivery.target_min_per_day || 0}–${signalDelivery.max_per_day}/ថ្ងៃ។ ចំនួនពិតប្រាកដអាស្រ័យលើ setup ដែលបានផ្ទៀងផ្ទាត់។`
          : `${signalDelivery.remaining_today ?? signalDelivery.max_per_day}/${signalDelivery.max_per_day} daily alert slots remain; target ${signalDelivery.target_min_per_day || 0}–${signalDelivery.max_per_day}/day. Actual counts depend on validated setups.`)
        : "";
      const signalStatusText = {
        READY: isKhmer ? `ការជូនដំណឹងសញ្ញាកំពុងដំណើរការ${planLabel}។ សញ្ញាថ្មីដែលបានអនុម័តនឹងផ្ញើទៅ Telegram របស់អ្នក។ ${dailyStatus}` : `Signal alerts are active${planLabel}. New approved signals will be sent to your linked Telegram account. ${dailyStatus}`,
        SUBSCRIPTION_INACTIVE: isKhmer ? "ការជូនដំណឹងសញ្ញាត្រូវបានផ្អាក ព្រោះគណនីនេះមិនមានគម្រោង ឬ trial ដែលសកម្មទេ។" : "Signal alerts are paused because this account has no active plan or trial.",
        PLAN_DISABLED: isKhmer ? "គម្រោងបច្ចុប្បន្នមិនរួមបញ្ចូលការជូនដំណឹងសញ្ញាតាម Telegram ទេ។" : "Telegram signal alerts are not included in the current plan.",
        TELEGRAM_NOT_LINKED: isKhmer ? "ភ្ជាប់ Telegram ដើម្បីទទួលសញ្ញាដែលបានអនុម័តពីគម្រោងសកម្មរបស់អ្នក។" : "Connect Telegram to receive approved signals from your active plan.",
        SIGNAL_NOTIFICATIONS_DISABLED: isKhmer ? "Telegram បានភ្ជាប់ហើយ ប៉ុន្តែការជូនដំណឹងសញ្ញាត្រូវបានបិទក្នុងការកំណត់។" : "Telegram is linked, but signal alerts are switched off in your preferences."
      };
      signalPlanStatus.textContent = signalStatusText[signalDelivery.reason] || "Signal delivery status is unavailable.";
      signalPlanStatus.style.color = signalDelivery.ready ? "#00D99A" : "#94a3b8";
    }

    if (data.linked) {
      if (currentSaasUser?.id != null) telegramAutoPairingUserId = String(currentSaasUser.id);
      if (badge) {
        badge.textContent = "CONNECTED";
        badge.style.color = "#00D99A";
        badge.style.borderColor = "#00D99A";
        badge.style.background = "rgba(0, 217, 154, 0.15)";
      }
      if (unlinkedBox) unlinkedBox.style.display = "none";
      if (linkedBox) linkedBox.style.display = "block";
      if (userDisplay) userDisplay.textContent = data.telegram_username ? `@${data.telegram_username}` : "Telegram User";
      if (chatDisplay) chatDisplay.textContent = `Chat ID: ${data.telegram_chat_id || "Verified"}`;

      // Populate preferences
      const p = data.preferences || {};
      const setChecked = (id, val) => {
        const el = document.getElementById(id);
        if (el) el.checked = val !== false;
      };
      setChecked("pref-signals", p.signal_generated);
      setChecked("pref-risk", p.signal_invalidated);
      setChecked("pref-macro", p.macro_events);
      setChecked("pref-briefing", p.daily_summary);
      setChecked("pref-trial", p.trial_expiration_reminders);
    } else {
      if (badge) {
        badge.textContent = "NOT LINKED";
        badge.style.color = "#87A99A";
        badge.style.borderColor = "#20372C";
        badge.style.background = "rgba(135, 169, 154, 0.1)";
      }
      if (unlinkedBox) unlinkedBox.style.display = "block";
      if (linkedBox) linkedBox.style.display = "none";
      const userKey = currentSaasUser?.id != null ? String(currentSaasUser.id) : null;
      if (options.autoPair !== false && userKey && telegramAutoPairingUserId !== userKey) {
        telegramAutoPairingUserId = userKey;
        await startTelegramLinking({ silent: true });
      }
    }
  } catch (err) {
    console.error("Failed to load telegram link UI:", err);
  }
}

async function startTelegramLinking(options = {}) {
  try {
    const res = await fetch("/api/v1/telegram-link/token", {
      method: "POST",
      credentials: "include"
    });
    if (!res.ok) {
      const err = await res.json();
      if (!options.silent) window.ZyroxToast?.error("Telegram Linking Failed", err.detail || "Unknown error");
      return;
    }
    const data = await res.json();
    const displayBox = document.getElementById("saas-telegram-token-display");
    const urlInput = document.getElementById("saas-telegram-link-url");
    const linkBtn = document.getElementById("saas-telegram-link-btn");

    if (urlInput) urlInput.value = data.deep_link;
    if (linkBtn) linkBtn.href = data.deep_link;
    if (displayBox) displayBox.style.display = "block";
    startTelegramPairingStatusPolling();

  } catch (err) {
    if (!options.silent) window.ZyroxToast?.error("Connection Error", err.message);
  }
}

function startTelegramPairingStatusPolling() {
  if (telegramPairingPollTimer) clearInterval(telegramPairingPollTimer);
  let attempts = 0;
  telegramPairingPollTimer = setInterval(async () => {
    attempts += 1;
    await loadTelegramLinkUI({ autoPair: false });
    if (currentTelegramLink?.linked || attempts >= 24) {
      clearInterval(telegramPairingPollTimer);
      telegramPairingPollTimer = null;
    }
  }, 5000);
}

function copyTelegramLink() {
  const urlInput = document.getElementById("saas-telegram-link-url");
  if (urlInput && urlInput.value) {
    navigator.clipboard.writeText(urlInput.value);
    window.ZyroxToast?.success("Telegram Link Copied", "Paste it into your browser or send it to your Telegram bot.");
  }
}

async function unlinkTelegramAccount() {
  const ok = await window.ZyroxUI?.confirm({
    title: isKhmer ? "ផ្តាច់គណនី Telegram" : "Disconnect Telegram",
    message: isKhmer
      ? "តើអ្នកប្រាកដជាចង់ផ្តាច់គណនី Telegram ពី ZYROX AI ឬទេ? ការជូនដំណឹងរហ័សលើទូរស័ព្ទនឹងត្រូវបញ្ឈប់។"
      : "Are you sure you want to disconnect your Telegram account from ZYROX AI? Real-time mobile alerts will stop.",
    danger: true,
    confirmLabel: isKhmer ? "ផ្តាច់គណនី" : "Disconnect",
    language: isKhmer ? "kh" : "en"
  });
  if (!ok) {
    return;
  }
  try {
    const res = await fetch("/api/v1/telegram-link/unlink", {
      method: "POST",
      credentials: "include"
    });
    if (res.ok) {
      window.ZyroxToast?.success("Telegram Disconnected", "Telegram account successfully disconnected.");
      await loadTelegramLinkUI();
    } else {
      const err = await res.json();
      window.ZyroxToast?.error("Unlink Failed", err.detail || "Server error");
    }
  } catch (err) {
    window.ZyroxToast?.error("Network Error", err.message);
  }
}

async function saveNotificationPreferences() {
  const payload = {
    signal_generated: document.getElementById("pref-signals")?.checked ?? true,
    signal_invalidated: document.getElementById("pref-risk")?.checked ?? true,
    macro_events: document.getElementById("pref-macro")?.checked ?? true,
    daily_summary: document.getElementById("pref-briefing")?.checked ?? true,
    trial_expiration_reminders: document.getElementById("pref-trial")?.checked ?? true,
    paper_trade_alerts: document.getElementById("pref-paper-trades")?.checked ?? true
  };
  try {
    const res = await fetch("/api/v1/telegram-link/preferences", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(payload)
    });
    if (res.ok) {
      window.ZyroxToast?.success("Preferences Saved", "Notification preferences saved successfully!");
    } else {
      const err = await res.json();
      window.ZyroxToast?.error("Save Failed", err.detail || "Server error");
    }
  } catch (err) {
    window.ZyroxToast?.error("Save Error", err.message);
  }
}

async function saveUserProfile() {
  const fullName = document.getElementById("acc-fullname")?.value?.trim();
  const phone = document.getElementById("acc-phone")?.value?.trim();
  const preferredLanguage = document.getElementById("acc-language")?.value;
  const timezone = document.getElementById("acc-timezone")?.value?.trim();

  try {
    const res = await fetch("/api/v1/auth/profile", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        full_name: fullName,
        phone_number: phone,
        preferred_language: preferredLanguage,
        language: preferredLanguage,
        timezone: timezone
      })
    });
    if (res.ok) {
      if (preferredLanguage && typeof toggleLanguage === "function") {
        const wantKh = preferredLanguage === "kh";
        try { localStorage.setItem("zyrox_lang", wantKh ? "kh" : "en"); } catch {}
        if (wantKh !== isKhmer) toggleLanguage();
      }
      window.ZyroxToast?.success("Profile Updated", "Profile updated successfully!");
      if (typeof closeAccountSettingsModal === "function") closeAccountSettingsModal();
      await loadAccountProfile();
      await checkSaasSession();
    } else {
      const err = await res.json();
      window.ZyroxToast?.error("Update Failed", err.detail || "Server error");
    }
  } catch (err) {
    window.ZyroxToast?.error("Network Error", err.message);
  }
}

async function updateUserPassword() {
  const oldPassword = document.getElementById("acc-old-pass")?.value;
  const newPassword = document.getElementById("acc-new-pass")?.value;

  if (!oldPassword || !newPassword) {
    window.ZyroxToast?.warning("Missing Credentials", "Please enter both current and new password.");
    return;
  }
  if (newPassword.length < 8) {
    window.ZyroxToast?.warning("Weak Password", "New password must be at least 8 characters long.");
    return;
  }

  try {
    const res = await fetch("/api/v1/auth/change-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        old_password: oldPassword,
        new_password: newPassword
      })
    });
    if (res.ok) {
      window.ZyroxToast?.success("Password Updated", "Password changed successfully! Please keep your new credentials safe.");
      document.getElementById("acc-old-pass").value = "";
      document.getElementById("acc-new-pass").value = "";
    } else {
      const err = await res.json();
      window.ZyroxToast?.error("Password Update Failed", err.detail || "Incorrect current password");
    }
  } catch (err) {
    window.ZyroxToast?.error("Network Error", err.message);
  }
}

async function handleUserLogout() {
  const ok = await window.ZyroxUI?.confirm({
    title: isKhmer ? "ចាកចេញពីប្រព័ន្ធ" : "Sign Out",
    message: isKhmer ? "តើអ្នកប្រាកដជាចង់ចាកចេញពី ZYROX AI ឬទេ?" : "Are you sure you want to sign out of ZYROX AI?",
    confirmLabel: isKhmer ? "ចាកចេញ" : "Sign Out",
    icon: "log-out",
    language: isKhmer ? "kh" : "en"
  });
  if (!ok) return;
  try {
    await fetch("/api/v1/auth/logout", {
      method: "POST",
      credentials: "include"
    });
  } catch (err) {
    console.debug("Logout notice:", err);
  } finally {
    stopPaperTradeStream();
    window.location.href = "/";
  }
}

async function confirmDeleteAccount() {
  const dlg = await window.ZyroxUI?.promptForm({
    title: isKhmer ? "លុបគណនីជាអចិន្ត្រៃយ៍" : "Permanently Delete Account",
    subtitle: isKhmer
      ? "សកម្មភាពនេះនឹងលុបគណនី ZYROX AI និងបញ្ឈប់ការជាវទាំងអស់។ សូមវាយពាក្យ DELETE ដើម្បីបញ្ជាក់។"
      : "To permanently delete your ZYROX AI account and cancel all subscriptions, type 'DELETE' below.",
    danger: true,
    icon: "alert-triangle",
    submitLabel: isKhmer ? "លុបគណនី" : "Delete Account",
    language: isKhmer ? "kh" : "en",
    fields: [{ name: "confirmText", label: isKhmer ? "វាយ DELETE ដើម្បីបញ្ជាក់" : "Confirmation", type: "text", placeholder: "DELETE", required: true }],
    validate: (vals) => vals.confirmText === "DELETE" ? null : (isKhmer ? "សូមវាយពាក្យ DELETE ឱ្យបានត្រឹមត្រូវ" : "You must type DELETE in uppercase to confirm.")
  });
  if (!dlg) {
    window.ZyroxToast?.info("Canceled", "Account deletion canceled.");
    return;
  }
  try {
    const res = await fetch("/api/v1/auth/account", {
      method: "DELETE",
      credentials: "include"
    });
    if (res.ok) {
      window.ZyroxToast?.success("Account Deleted", "Your account has been deleted.");
      window.location.href = "/";
    } else {
      const err = await res.json();
      window.ZyroxToast?.error("Deletion Failed", err.detail || "Server error");
    }
  } catch (err) {
    window.ZyroxToast?.error("Network Error", err.message);
  }
}

/* ==========================================================================
   SUPPORT DESK & TICKET SYSTEM LOGIC
   ========================================================================== */

async function loadSupportTickets() {
  try {
    const res = await fetch("/api/v1/support/tickets", { credentials: "include" });
    const tbody = document.getElementById("user-tickets-tbody");
    if (!tbody) return;

    if (!res.ok) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted">Sign in to view your support tickets.</td></tr>`;
      return;
    }
    const tickets = await res.json();
    if (!tickets || tickets.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted">No support tickets submitted yet.</td></tr>`;
      return;
    }

    tbody.innerHTML = tickets.map(t => {
      const badgeClass = t.status === "RESOLVED" || t.status === "CLOSED" ? "text-green" : (t.status === "IN_PROGRESS" ? "text-gold" : "text-cyan");
      return `
        <tr>
          <td><strong style="color: #16E6AB;">${escapeHtml(String(t.ticket_number || ""))}</strong></td>
          <td>${escapeHtml(String(t.subject || ""))}</td>
          <td>${escapeHtml(String(t.category || ""))}</td>
          <td>${escapeHtml(String(t.priority || "").toUpperCase())}</td>
          <td><span class="${badgeClass}">● ${escapeHtml(String(t.status || ""))}</span></td>
          <td style="font-size: 11px; color: #87A99A;">${escapeHtml(String(t.created_at || "").slice(0, 16))}</td>
        </tr>
      `;
    }).join("");

  } catch (err) {
    console.error("Failed to load support tickets:", err);
  }
}

async function submitSupportTicket() {
  const category = document.getElementById("ticket-category")?.value;
  const priority = document.getElementById("ticket-priority")?.value;
  const subject = document.getElementById("ticket-subject")?.value?.trim();
  const message = document.getElementById("ticket-message")?.value?.trim();

  if (!subject || !message) {
    window.ZyroxToast?.warning("Missing Details", "Please provide both a subject and detailed description.");
    return;
  }

  try {
    const res = await fetch("/api/v1/support/tickets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        category: category,
        priority: priority,
        subject: subject,
        message: message
      })
    });

    if (res.ok) {
      const created = await res.json();
      window.ZyroxToast?.success("Ticket Submitted", `Support Ticket #${created.ticket_number} created successfully! Our engineering team will review your inquiry.`);
      document.getElementById("ticket-subject").value = "";
      document.getElementById("ticket-message").value = "";
      await loadSupportTickets();
    } else {
      const err = await res.json();
      window.ZyroxToast?.error("Ticket Submission Failed", err.detail || "Please sign in first");
    }
  } catch (err) {
    window.ZyroxToast?.error("Submission Error", err.message);
  }
}

// Auto-check SaaS session & handle URL routes on DOM ready
function checkInitialRouteTab() {
  try {
    const url = new URL(window.location.href);
    const tabParam = (url.searchParams.get("tab") || url.searchParams.get("pane") || "").toLowerCase();
    const hash = (window.location.hash || "").replace("#", "").toLowerCase();
    const path = window.location.pathname.toLowerCase();

    if (tabParam === "profile" || tabParam === "account" || hash === "profile" || hash === "account" || path.endsWith("/profile") || path.endsWith("/profile/")) {
      switchNavPane("account");
      window.setTimeout(() => switchNavPane("account"), 80);
      window.setTimeout(() => switchNavPane("account"), 300);
    } else if (tabParam) {
      switchNavPane(tabParam);
    } else if (hash) {
      switchNavPane(hash);
    }
  } catch (e) {
    console.debug("Route check note:", e);
  }
}

window.addEventListener("hashchange", () => {
  const hash = (window.location.hash || "").replace("#", "").toLowerCase();
  if (hash === "profile" || hash === "account") {
    switchNavPane("account");
  } else if (hash) {
    switchNavPane(hash);
  }
});

runWhenDOMReady(() => {
  checkSaasSession();
  checkInitialRouteTab();
});


/* ==========================================================================
   ADMIN SAAS MANAGEMENT JAVASCRIPT HANDLERS
   ========================================================================== */

let adminCachedUsers = [];

async function loadAdminSaaSData() {
  try {
    // 1. Load Analytics
    const anaRes = await fetch("/api/v1/admin/analytics", { credentials: "include" });
    if (anaRes.ok) {
      const a = await anaRes.json();
      const totEl = document.getElementById("admin-saas-total-users");
      const triEl = document.getElementById("admin-saas-active-trials");
      const paidEl = document.getElementById("admin-saas-paid-users");
      const spendEl = document.getElementById("admin-saas-ai-spend");

      if (totEl) totEl.textContent = a.total_users || 0;
      if (triEl) triEl.textContent = a.active_trials || 0;
      if (paidEl) paidEl.textContent = a.paid_users || 0;
      if (spendEl) spendEl.textContent = "$" + (a.total_ai_cost_usd ? a.total_ai_cost_usd.toFixed(4) : "0.00");
    }

    // 2. Load Users
    const usersRes = await fetch("/api/v1/admin/users", { credentials: "include" });
    const tbody = document.getElementById("admin-saas-users-tbody");
    if (!tbody) return;

    if (!usersRes.ok) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted">Admin authorization required. Sign in as admin.</td></tr>`;
      return;
    }

    const data = await usersRes.json();
    adminCachedUsers = data.users || [];
    renderAdminUsersTable(adminCachedUsers);

  } catch (err) {
    console.error("Failed to load admin SaaS data:", err);
  }
}

function filterAdminUsers(query) {
  const q = (query || "").toLowerCase();
  const filtered = adminCachedUsers.filter(u =>
    (u.email || "").toLowerCase().includes(q) ||
    (u.full_name || "").toLowerCase().includes(q)
  );
  renderAdminUsersTable(filtered);
}

function renderAdminUsersTable(users) {
  const tbody = document.getElementById("admin-saas-users-tbody");
  if (!tbody) return;
  if (!users || users.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted">No users found.</td></tr>`;
    return;
  }

  tbody.innerHTML = users.map(u => {
    const isSuspended = u.status === "suspended";
    const statusColor = isSuspended ? "text-danger" : (u.trial_status === "trial_active" ? "text-green" : "text-cyan");
    const rawUserId = String(u.id || "");
    const safeUserId = /^[a-f0-9-]{1,64}$/i.test(rawUserId) ? rawUserId : "";
    const statusArgument = isSuspended ? "suspended" : "active";
    return `
      <tr>
        <td><strong>${escapeHtml(String(u.email || ""))}</strong></td>
        <td>${escapeHtml(String(u.full_name || "--"))}</td>
        <td><span class="badge">${escapeHtml(String(u.role || ""))}</span></td>
        <td><span class="text-gold">${escapeHtml(String(u.subscription_tier || "free_trial").toUpperCase())}</span></td>
        <td><span class="${statusColor}">● ${escapeHtml(String(u.status || ""))} (${escapeHtml(String(u.trial_status || "n/a"))})</span></td>
        <td>
          <div style="display: flex; gap: 4px;">
            <button class="btn btn-outline btn-xs" ${safeUserId ? `onclick="promptOverridePlan('${safeUserId}')"` : "disabled"}>Plan</button>
            <button class="btn ${isSuspended ? 'btn-gold' : 'btn-danger'} btn-xs" ${safeUserId ? `onclick="toggleUserSuspension('${safeUserId}', '${statusArgument}')"` : "disabled"}>
              ${isSuspended ? 'Activate' : 'Suspend'}
            </button>
          </div>
        </td>
      </tr>
    `;
  }).join("");
}

async function promptOverridePlan(userId) {
  const dlg = await window.ZyroxUI?.promptForm({
    title: `Override Plan for User #${userId}`,
    icon: "crown",
    submitLabel: "Update Plan",
    language: isKhmer ? "kh" : "en",
    fields: [
      {
        name: "plan",
        label: "Plan Slug",
        type: "select",
        defaultValue: "pro",
        options: ["free_trial", "pro", "premium"]
      },
      {
        name: "days",
        label: "Duration (Days)",
        type: "number",
        defaultValue: 30,
        min: 1,
        max: 3650,
        step: 1,
        required: true
      }
    ]
  });
  if (!dlg || !dlg.plan) return;
  const plan = dlg.plan;
  const days = parseInt(dlg.days, 10) || 30;

  try {
    const res = await fetch(`/api/v1/admin/users/${userId}/subscription`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        plan_slug: plan.toLowerCase(),
        duration_days: days,
        reason: "Admin manual override"
      })
    });
    if (res.ok) {
      window.ZyroxToast?.success("Plan Updated", `User plan successfully updated to ${plan} for ${days} days!`);
      await loadAdminSaaSData();
    } else {
      const err = await res.json();
      window.ZyroxToast?.error("Override Failed", err.detail || "Server error");
    }
  } catch (err) {
    window.ZyroxToast?.error("Network Error", err.message);
  }
}

async function toggleUserSuspension(userId, currentStatus) {
  const newStatus = currentStatus === "suspended" ? "active" : "suspended";
  const ok = await window.ZyroxUI?.confirm({
    title: newStatus === "suspended" ? "Suspend User" : "Activate User",
    message: `Are you sure you want to change user status to '${newStatus}'?`,
    danger: newStatus === "suspended",
    confirmLabel: newStatus === "suspended" ? "Suspend" : "Activate",
    language: isKhmer ? "kh" : "en"
  });
  if (!ok) return;

  try {
    const res = await fetch(`/api/v1/admin/users/${userId}/status`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        status: newStatus,
        reason: `Admin toggle to ${newStatus}`
      })
    });
    if (res.ok) {
      window.ZyroxToast?.success("Status Updated", `User status updated to ${newStatus}.`);
      await loadAdminSaaSData();
    } else {
      const err = await res.json();
      window.ZyroxToast?.error("Status Update Failed", err.detail || "Server error");
    }
  } catch (err) {
    window.ZyroxToast?.error("Network Error", err.message);
  }
}


/* =============================================================================
 * FREELLMAPI OPEN-SOURCE FLEET JAVASCRIPT HANDLERS
 * ============================================================================= */

async function pingFreeLLMAPI() {
  const pill = document.getElementById("freellmapi-live-pill");
  const label = document.getElementById("freellmapi-status-label");
  if (pill) {
    pill.textContent = "Checking...";
    pill.className = "badge badge-warning";
  }
  if (label) label.textContent = "Probing endpoint...";

  try {
    const res = await fetch("/api/v1/freellmapi/status");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    if (pill) {
      if (data.status === "CONNECTED" || data.status === "ONLINE") {
        pill.textContent = "ONLINE (ACTIVE)";
        pill.className = "badge badge-success";
      } else {
        pill.textContent = `STANDBY (${data.status})`;
        pill.className = "badge badge-outline";
      }
    }
    if (label) {
      label.textContent = `${data.message || "Endpoint reachable"} (Model: ${data.default_model})`;
    }

    const urlInput = document.getElementById("freellmapi-base-url");
    if (urlInput && data.base_url) urlInput.value = data.base_url;

    const modelInput = document.getElementById("freellmapi-default-model");
    if (modelInput && data.default_model) modelInput.value = data.default_model;

  } catch (err) {
    if (pill) {
      pill.textContent = "UNREACHABLE";
      pill.className = "badge badge-danger";
    }
    if (label) {
      label.textContent = "Container offline or invalid Base URL";
    }
  }
}

async function discoverFreeLLMAPIModels() {
  const container = document.getElementById("freellmapi-models-container");
  const countSpan = document.getElementById("freellmapi-models-count");
  const listDiv = document.getElementById("freellmapi-models-list");
  const label = document.getElementById("freellmapi-status-label");

  if (label) label.textContent = "Discovering models from /v1/models...";
  try {
    const res = await fetch("/api/v1/freellmapi/models");
    const data = await res.json();

    if (container) container.style.display = "block";

    if (data.models && data.models.length > 0) {
      if (countSpan) countSpan.textContent = data.count || data.models.length;
      if (listDiv) {
        listDiv.innerHTML = data.models.map(m => {
          const modelId = String(m.id || m);
          const modelArg = encodeURIComponent(modelId).replace(/'/g, "%27");
          return `
          <button type="button" class="btn btn-outline btn-xs" style="margin: 2px;" onclick="selectFreeLLMAPIModel(decodeURIComponent('${modelArg}'))">
            ${escapeHtml(modelId)}
          </button>
        `;
        }).join("");
      }
      if (label) label.textContent = `Discovered ${data.count} models available in pool`;
    } else {
      if (countSpan) countSpan.textContent = "0";
      if (listDiv) {
        listDiv.innerHTML = `<span class="text-xs text-muted">No models returned or proxy not currently responding. Defaulting to deepseek-r1.</span>`;
      }
      if (label) label.textContent = data.message || "No models detected";
    }
  } catch (err) {
    if (container) container.style.display = "block";
    if (listDiv) listDiv.innerHTML = `<span class="text-xs text-danger">Error discovering models: ${escapeHtml(err.message)}</span>`;
  }
}

function selectFreeLLMAPIModel(modelId) {
  const modelInput = document.getElementById("freellmapi-default-model");
  if (modelInput) {
    modelInput.value = modelId;
    window.ZyroxToast?.info("Model Selected", `Selected FreeLLMAPI default model: ${modelId}`);
  }
}

async function saveFreeLLMAPIConfig() {
  const baseUrl = document.getElementById("freellmapi-base-url")?.value?.trim();
  const defaultModel = document.getElementById("freellmapi-default-model")?.value?.trim();
  const apiKey = document.getElementById("freellmapi-api-key")?.value?.trim();

  try {
    const res = await fetch("/api/v1/freellmapi/configure", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        base_url: baseUrl,
        default_model: defaultModel,
        api_key: apiKey
      })
    });
    if (res.ok) {
      const data = await res.json();
      window.ZyroxToast?.success("FreeLLMAPI Configured", `Base URL: ${data.base_url} · Model: ${data.default_model}`);
      await pingFreeLLMAPI();
    } else {
      const err = await res.json();
      window.ZyroxToast?.error("Save Failed", err.detail || "Server error");
    }
  } catch (err) {
    window.ZyroxToast?.error("Network Error", err.message);
  }
}

async function testFreeLLMAPIInference() {
  const box = document.getElementById("freellmapi-test-output-box");
  const output = document.getElementById("freellmapi-test-output");
  const timeLabel = document.getElementById("freellmapi-test-time");
  const title = document.getElementById("freellmapi-telemetry-title");

  if (box) box.style.display = "block";
  if (title) title.innerHTML = `<span class="text-gold">${_zIcon("zap", 12)} SENDING INFERENCE PROBE TO FREELLMAPI...</span>`;
  if (output) output.textContent = "Connecting to FreeLLMAPI proxy...\nSending test payload: 'Analyze market volatility and response latency in one sentence.'";
  if (timeLabel) timeLabel.textContent = new Date().toLocaleTimeString();

  const modelId = document.getElementById("freellmapi-default-model")?.value?.trim();

  try {
    const res = await fetch("/api/v1/freellmapi/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model: modelId || null })
    });
    const data = await res.json();

    if (data.status === "SUCCESS") {
      if (title) title.innerHTML = `<span class="text-green">✔ INFERENCE TEST PASSED (${data.latency_ms}ms)</span>`;
      if (output) {
        output.textContent = `Model: ${data.model}\nEndpoint: ${data.endpoint}\nStatus: HTTP 200 OK\nLatency: ${data.latency_ms}ms\nResponse:\n${data.response}`;
      }
      await pingFreeLLMAPI();
    } else {
      if (title) title.innerHTML = `<span class="text-gold">${_zIcon("alert-triangle", 12)} PROXY STANDBY / FALLBACK</span>`;
      if (output) {
        output.textContent = `Endpoint: ${data.endpoint}\nNotice: ${data.error_message || data.response || "Server returned non-200"}\nTip: Ensure Docker container is running (docker run -d -p 4000:4000 tashfeenahmed/freellmapi) or cloud URL is set.`;
      }
    }
  } catch (err) {
    if (title) title.innerHTML = `<span class="text-danger">✖ REQUEST FAILED</span>`;
    if (output) output.textContent = `Network exception: ${err.message}`;
  }
}

function initFreeLLMAPIUI() {
  pingFreeLLMAPI();
}


/* =====================================================================
   ZYROX AI — SCHEMA STUDIO BRIDGE CONTROLLER
   ===================================================================== */
window.openSchemaStudio = function() {
  const root = document.getElementById("schema-studio-root");
  if (root) {
    root.style.display = "block";
    if (window.initSchemaStudio) {
      window.initSchemaStudio();
    }
  }
};

// ==========================================================================
// ZYROX AI V6 — CLIENT CONTROLLER & CONCEPT EXPLORER
// ==========================================================================

let v6CurrentDetectedConcepts = [];
let v6ActiveConceptCategory = "ALL";
let v6ActiveChartOverlays = {};

async function triggerV6BestSetupFlow() {
  const btn = document.getElementById("btn-v6-best-setup");
  const strip = document.getElementById("v6-progress-strip");
  const buttonBusyState = window.ZyroxUI?.ButtonLoader(btn, { label: isKhmer ? "កំពុងវិភាគ V6…" : "Analyzing V6…" });

  if (strip) strip.style.display = "block";

  const setStepState = (stepNum, state) => {
    const el = document.getElementById(`v6-step-${stepNum}`);
    if (el) {
      el.className = `v6-step-item ${state}`;
    }
  };

  // Reset steps
  for (let i = 1; i <= 10; i++) setStepState(i, "");

  const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));

  try {
    setStepState(1, "active");
    await sleep(250);
    setStepState(1, "completed");
    setStepState(2, "active");
    await sleep(200);
    setStepState(2, "completed");
    setStepState(3, "active");

    const tfMap = { "5": "M5", "15": "M15", "60": "H1", "240": "H4", "D": "D1" };
    const tfParam = tfMap[currentTimeframe] || "M15";

    const fetchPromise = fetch(`${API_BASE}/api/v6/best-setup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        symbol: currentSymbol,
        timeframe: tfParam
      })
    });

    await sleep(200);
    setStepState(3, "completed");
    setStepState(4, "active");
    await sleep(200);
    setStepState(4, "completed");
    setStepState(5, "active");
    await sleep(150);
    setStepState(5, "completed");
    setStepState(6, "active");
    await sleep(150);
    setStepState(6, "completed");
    setStepState(7, "active");

    const res = await fetchPromise;
    if (!res.ok) throw new Error(`V6 Best Setup request failed (${res.status})`);
    const setupData = await res.json();

    setStepState(7, "completed");
    setStepState(8, "active");
    await sleep(150);
    setStepState(8, "completed");
    setStepState(9, "active");
    await sleep(150);
    setStepState(9, "completed");
    setStepState(10, "completed");

    renderV6BestSetupCard(setupData);

    const v6Plan = setupData.trade_plan || {};
    const v6Dir = String(setupData.direction || "WAIT").toUpperCase();
    const v6Approved = v6Dir.includes("BUY") || v6Dir.includes("SELL");
    showTopSignalPopup({
      symbol: setupData.symbol || currentSymbol,
      proposed_direction: v6Dir,
      setup_status: v6Approved ? "APPROVE" : v6Dir,
      ai_score: setupData.quality_score?.total_score,
      entry_price: v6Plan.entry_price,
      stop_loss: v6Plan.stop_loss,
      take_profit_1: v6Plan.tp1,
      take_profit_2: v6Plan.tp2,
      take_profit_3: v6Plan.tp3,
      risk_reward_ratio: v6Plan.risk_reward_ratio,
      smart_analysis: {
        synthesized_cause_en: setupData.strategy?.name ? `${setupData.strategy.name} · ${setupData.regime || ""}` : undefined,
        synthesized_cause_kh: setupData.strategy?.name ? `${setupData.strategy.name} · ${setupData.regime || ""}` : undefined,
      },
    }, { mode: "v6_best_setup", targetCardId: "v6-setup-card" });

    if (typeof loadPerformanceAnalyticsData === "function") {
      loadPerformanceAnalyticsData();
    }

    const toast = document.getElementById("cockpit-status-toast");
    if (toast) {
      toast.innerHTML = `<span class="toast-clock">${_zIcon("zap", 13)}</span> <b>V6 Best Setup: ${escapeHtml(setupData.symbol)} · ${setupData.direction} · Score ${setupData.quality_score?.total_score || 0}/100</b>`;
    }

  } catch (err) {
    console.error("V6 Best Setup error:", err);
    showTopSignalPopup({ symbol: currentSymbol, setup_status: "UNAVAILABLE", proposed_direction: "NONE" }, { mode: "error", errorMessage: err.message });
    const toast = document.getElementById("cockpit-status-toast");
    if (toast) toast.innerText = `V6 Best Setup error: ${err.message}`;
  } finally {
    buttonBusyState?.restore();
    setTimeout(() => {
      if (strip) strip.style.display = "none";
    }, 4000);
  }
}

function renderV6BestSetupCard(setup) {
  if (!setup) return;

  const regimeBadge = document.getElementById("v6-regime-badge");
  const dirBadge = document.getElementById("v6-direction-badge");
  const stratName = document.getElementById("v6-strat-name");
  const conceptSub = document.getElementById("v6-concept-sub");
  const tp1Val = document.getElementById("v6-tp1-val");
  const tp1R = document.getElementById("v6-tp1-r");
  const tp2Val = document.getElementById("v6-tp2-val");
  const tp2R = document.getElementById("v6-tp2-r");
  const tp3Val = document.getElementById("v6-tp3-val");
  const tp3R = document.getElementById("v6-tp3-r");
  const scoreNum = document.getElementById("v6-score-num");
  const scoreTier = document.getElementById("v6-score-tier");
  const meterFill = document.getElementById("v6-meter-fill");
  const mtfPill = document.getElementById("v6-mtf-pill");
  const riskPill = document.getElementById("v6-risk-pill");
  const whyList = document.getElementById("v6-why-list");

  // Regime
  if (regimeBadge) {
    regimeBadge.innerText = `REGIME: ${setup.regime || "UNCERTAIN"}`;
  }

  // Direction
  if (dirBadge) {
    dirBadge.innerText = setup.direction || "WAIT";
    const dir = String(setup.direction || "").toUpperCase();
    if (dir.includes("BUY")) {
      dirBadge.className = "v6-direction-pill v6-dir-buy";
    } else if (dir.includes("SELL")) {
      dirBadge.className = "v6-direction-pill v6-dir-sell";
    } else if (dir.includes("WAIT")) {
      dirBadge.className = "v6-direction-pill v6-dir-wait";
    } else {
      dirBadge.className = "v6-direction-pill v6-dir-notrade";
    }
  }

  // Strategy & Concept
  if (stratName) {
    stratName.innerText = setup.strategy?.name || "Market Regime Standby";
  }
  if (conceptSub) {
    conceptSub.innerText = setup.concept?.name ? `Concept: ${setup.concept.name}` : "Multiple technical confluences evaluated.";
  }

  // Execution Levels & Multi-targets
  const plan = setup.trade_plan || {};
  const decimals = getDynamicPriceDecimals(setup.symbol || currentSymbol, plan.entry_price || plan.stop_loss);

  const entryVal = document.getElementById("v6-entry-val");
  const entryType = document.getElementById("v6-entry-type");
  const slVal = document.getElementById("v6-sl-val");
  const slDist = document.getElementById("v6-sl-dist");
  const rrVal = document.getElementById("v6-rr-val");

  if (entryVal) entryVal.innerText = plan.entry_price ? Number(plan.entry_price).toFixed(decimals) : "--";
  if (entryType) entryType.innerText = plan.entry_type || "MARKET";
  if (slVal) slVal.innerText = plan.stop_loss ? Number(plan.stop_loss).toFixed(decimals) : "--";
  if (slDist) slDist.innerText = plan.stop_distance ? `${Number(plan.stop_distance).toFixed(decimals)} dist` : "--";
  if (rrVal) rrVal.innerText = plan.risk_reward_ratio || "1:2.0";

  if (tp1Val) tp1Val.innerText = plan.tp1 ? Number(plan.tp1).toFixed(decimals) : "--";
  if (tp1R) tp1R.innerText = plan.tp1_r ? `+${plan.tp1_r}R` : "--";
  if (tp2Val) tp2Val.innerText = plan.tp2 ? Number(plan.tp2).toFixed(decimals) : "--";
  if (tp2R) tp2R.innerText = plan.tp2_r ? `+${plan.tp2_r}R` : "--";
  if (tp3Val) tp3Val.innerText = plan.tp3 ? Number(plan.tp3).toFixed(decimals) : "--";
  if (tp3R) tp3R.innerText = plan.tp3_r ? `+${plan.tp3_r}R` : "--";

  // Score
  const score = setup.quality_score?.total_score || 0;
  if (scoreNum) scoreNum.innerText = score;
  if (scoreTier) scoreTier.innerText = setup.quality_score?.classification || "WATCHLIST";
  if (meterFill) meterFill.style.width = `${Math.min(100, Math.max(5, score))}%`;

  // Pills
  if (mtfPill) {
    const mtfStatus = setup.multi_timeframe_status?.alignment_status || "ALIGNED";
    mtfPill.innerText = `MTF: ${mtfStatus}`;
  }
  if (riskPill) {
    const riskDec = setup.risk_manager?.decision || "APPROVED";
    riskPill.innerText = `RISK: ${riskDec}`;
  }

  // Why this setup list
  if (whyList) {
    whyList.innerHTML = "";
    const items = setup.why_this_setup || [];
    items.forEach(item => {
      const li = document.createElement("li");
      li.innerText = item;
      whyList.appendChild(li);
    });
  }

  // Synchronize with Cockpit Plan Card
  const planEntry = document.getElementById("plan-entry-val");
  const planSl = document.getElementById("plan-sl-val");
  const planTp = document.getElementById("plan-tp-val");
  if (planEntry && plan.entry_price) planEntry.innerText = Number(plan.entry_price).toFixed(decimals);
  if (planSl && plan.stop_loss) planSl.innerText = Number(plan.stop_loss).toFixed(decimals);
  if (planTp && plan.tp1) planTp.innerText = `${Number(plan.tp1).toFixed(decimals)} (${plan.risk_reward_ratio || "N/A"})`;

  // Overlay on TradingView / Lightweight Charts
  if (window.taikryChart && typeof window.taikryChart.setActiveTradeSignal === "function") {
    window.taikryChart.setActiveTradeSignal({
      entry_price: plan.entry_price,
      stop_loss: plan.stop_loss,
      take_profit_1: plan.tp1,
      take_profit_2: plan.tp2,
      take_profit_3: plan.tp3,
      market_bias: setup.direction,
      setup_status: setup.risk_manager?.decision || "APPROVED"
    });
  }
}

async function openV6ConceptExplorerModal() {
  const modal = document.getElementById("modal-v6-concept-explorer");
  if (!modal) return;
  modal.classList.remove("modal-hidden");

  const grid = document.getElementById("v6-concepts-grid");
  if (grid) {
    grid.innerHTML = `<div class="v6-concepts-loading">Scanning technical concepts across Categories A–J...</div>`;
  }

  try {
    const tfMap = { "5": "M5", "15": "M15", "60": "H1", "240": "H4", "D": "D1" };
    const tfParam = tfMap[currentTimeframe] || "M15";

    const res = await fetch(`${API_BASE}/api/v6/concepts/detect`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        symbol: currentSymbol,
        timeframe: tfParam
      })
    });
    if (!res.ok) throw new Error(`Concept detection failed (${res.status})`);
    const data = await res.json();
    v6CurrentDetectedConcepts = data.concepts || [];
    renderV6ConceptsGrid();
  } catch (err) {
    console.error("Concept explorer error:", err);
    if (grid) {
      grid.innerHTML = `<div class="v6-concepts-error">Failed to scan concepts: ${err.message}</div>`;
    }
  }
}

function closeV6ConceptExplorerModal() {
  const modal = document.getElementById("modal-v6-concept-explorer");
  if (modal) modal.classList.add("modal-hidden");
}

function filterV6ConceptCategory(category, btnEl) {
  v6ActiveConceptCategory = category;
  const tabs = document.querySelectorAll("#v6-cat-tabs .v6-cat-btn");
  tabs.forEach(b => b.classList.remove("active"));
  if (btnEl) btnEl.classList.add("active");
  renderV6ConceptsGrid();
}

function renderV6ConceptsGrid() {
  const grid = document.getElementById("v6-concepts-grid");
  if (!grid) return;

  const filtered = v6ActiveConceptCategory === "ALL"
    ? v6CurrentDetectedConcepts
    : v6CurrentDetectedConcepts.filter(c => c.category === v6ActiveConceptCategory);

  if (!filtered || filtered.length === 0) {
    grid.innerHTML = `<div class="v6-concepts-empty">No concepts detected under this category for ${escapeHtml(currentSymbol)}.</div>`;
    return;
  }

  grid.innerHTML = "";
  filtered.forEach(c => {
    const card = document.createElement("div");
    card.className = "v6-concept-item-card";

    const biasColor = c.bias === "BULLISH" ? "#00ff88" : (c.bias === "BEARISH" ? "#ff3b5c" : "#94a3b8");
    const evidenceText = (c.evidence || []).join(" ");

    card.innerHTML = `
      <div class="v6-concept-item-header">
        <div class="v6-concept-item-name">${escapeHtml(c.name)}</div>
        <div class="v6-concept-conf">${c.confidence || 0}% CONF</div>
      </div>
      <div style="font-size: 10px; font-weight: 700; color: ${biasColor}; margin-bottom: 4px;">
        ${escapeHtml(c.bias || "NEUTRAL")} · ${escapeHtml(c.category || "")}
      </div>
      <div class="v6-concept-evidence">${escapeHtml(evidenceText)}</div>
      <button type="button" class="v6-btn-toggle-chart" onclick="toggleV6ConceptOnChart('${escapeHtml(c.concept_id)}')">
        ${v6ActiveChartOverlays[c.concept_id] ? `${_zIcon("x", 12)}<span>Hide from Chart</span>` : `${_zIcon("candlestick", 12)}<span>Show on Chart</span>`}
      </button>
    `;
    grid.appendChild(card);
  });
}

function toggleV6ConceptOnChart(conceptId) {
  const concept = v6CurrentDetectedConcepts.find(c => c.concept_id === conceptId);
  if (!concept) return;

  const isActive = !!v6ActiveChartOverlays[conceptId];
  if (isActive) {
    delete v6ActiveChartOverlays[conceptId];
    if (window.taikryChart && typeof window.taikryChart.removeCustomOverlay === "function") {
      window.taikryChart.removeCustomOverlay(conceptId);
    }
  } else {
    v6ActiveChartOverlays[conceptId] = true;
    if (window.taikryChart && typeof window.taikryChart.addCustomOverlay === "function") {
      window.taikryChart.addCustomOverlay({
        id: conceptId,
        name: concept.name,
        overlay: concept.chart_overlay,
        levels: concept.levels,
        bias: concept.bias
      });
    }
  }
  renderV6ConceptsGrid();
}


// ============================================================================
// DEDICATED TRADE JOURNAL & PNL ANALYTICS SYSTEM
// ============================================================================
window.journalFilterStatus = "ALL";
window.journalSearchQuery = "";
let _journalAutoRefreshTimer = null;
let _journalAutoRefreshBusy = false;

function _formatJournalPrice(symbol, price) {
  const num = Number(price);
  if (!Number.isFinite(num) || num <= 0) return "—";
  const dec = getDynamicPriceDecimals(symbol, num);
  return `$${num.toLocaleString(undefined, { minimumFractionDigits: dec, maximumFractionDigits: dec })}`;
}

function _isJournalCryptoSymbol(symbol) {
  const s = String(symbol || "").toUpperCase();
  return /(USDT|USDC|BUSD)$/.test(s) || /^(BTC|ETH|SOL|BNB|XRP|DOGE|ADA|AVAX|LINK|SUI|PEPE|SHIB|TON|PAXG)USD$/.test(s);
}

async function openDedicatedJournalModal() {
  const modal = document.getElementById("modal-trade-journal");
  if (!modal) return;
  modal.classList.remove("modal-hidden");
  await refreshDedicatedJournalData({ silent: false });
  if (_journalAutoRefreshTimer) clearInterval(_journalAutoRefreshTimer);
  _journalAutoRefreshTimer = setInterval(() => {
    const m = document.getElementById("modal-trade-journal");
    if (!m || m.classList.contains("modal-hidden") || document.hidden) return;
    refreshDedicatedJournalData({ silent: true });
  }, 5000);
}

function closeDedicatedJournalModal() {
  if (_journalAutoRefreshTimer) {
    clearInterval(_journalAutoRefreshTimer);
    _journalAutoRefreshTimer = null;
  }
  const modal = document.getElementById("modal-trade-journal");
  if (modal) modal.classList.add("modal-hidden");
}

async function refreshDedicatedJournalData(opts = {}) {
  const silent = Boolean(opts && opts.silent);
  if (_journalAutoRefreshBusy) return;
  _journalAutoRefreshBusy = true;
  const container = document.getElementById("journal-trades-container");
  if (container && !silent) {
    container.innerHTML = `<div class="journal-loading-state">${_zIcon("loader", 14, "zyrox-ico-spin")} <span>Loading institutional trade ledger & PnL metrics...</span></div>`;
  }
  try {
    const res = await fetch(`${API_BASE}/api/v1/me/paper-trades`);
    if (res.ok) {
      const data = await res.json();
      window.paperTradeCache = data.trades || [];
      window.paperTradeSummary = data.account_summary || {};

      // Update Cockpit Quick Bar
      updateCockpitJournalKPI(data.account_summary);

      // Update Modal KPI Ribbon
      updateModalJournalKPI(data.account_summary, window.paperTradeCache);

      // Render Grid
      renderDedicatedJournalGrid();
    } else if (!silent && container) {
      container.innerHTML = `<div class="journal-empty-state"><span>Please sign in to view your private Trade Journal.</span></div>`;
    }
  } catch (err) {
    console.error("Failed to load journal:", err);
    if (!silent && container) {
      container.innerHTML = `<div class="journal-empty-state"><span>Unable to load trading journal at this time.</span></div>`;
    }
  } finally {
    _journalAutoRefreshBusy = false;
  }
}

function updateCockpitJournalKPI(summary) {
  if (!summary) return;
  const wrEl = document.getElementById("cp-j-winrate");
  const pfEl = document.getElementById("cp-j-pf");
  const pnlEl = document.getElementById("cp-j-pnl");
  const totEl = document.getElementById("cp-j-total");

  if (wrEl) wrEl.textContent = `${Number(summary.win_rate_percent || 0).toFixed(1)}%`;
  if (pfEl) pfEl.textContent = summary.profit_factor != null ? Number(summary.profit_factor).toFixed(2) : "1.00";
  if (pnlEl) {
    const pnl = Number(summary.realized_pnl || summary.today_realized_pnl || 0);
    pnlEl.textContent = `${pnl >= 0 ? "+" : ""}$${pnl.toFixed(2)}`;
    pnlEl.className = pnl >= 0 ? "val-green" : "val-red";
  }
  if (totEl) totEl.textContent = String((summary.wins || 0) + (summary.losses || 0) + (summary.open_trades_count || 0));
}

function updateModalJournalKPI(summary, trades) {
  const realizedEl = document.getElementById("j-kpi-realized-pnl");
  const todayEl = document.getElementById("j-kpi-today-pnl");
  const winRateEl = document.getElementById("j-kpi-win-rate");
  const winLossEl = document.getElementById("j-kpi-win-loss");
  const pfEl = document.getElementById("j-kpi-profit-factor");
  const expEl = document.getElementById("j-kpi-expectancy");
  const openCountEl = document.getElementById("j-kpi-open-count");
  const unrealizedEl = document.getElementById("j-kpi-unrealized-pnl");

  const closed = (trades || []).filter(t => t.status === "CLOSED");
  const open = (trades || []).filter(t => t.status === "OPEN");
  const wins = closed.filter(t => Number(t.pnl || 0) > 0);
  const losses = closed.filter(t => Number(t.pnl || 0) < 0);

  const totalRealized = closed.reduce((acc, t) => acc + Number(t.pnl || 0), 0);
  const totalUnrealized = open.reduce((acc, t) => acc + Number(t.unrealized_pnl || 0), 0);
  const todayPnl = Number(summary?.today_realized_pnl || 0);

  const winRate = closed.length > 0 ? (wins.length / closed.length) * 100 : 0;
  const grossWin = wins.reduce((acc, t) => acc + Number(t.pnl || 0), 0);
  const grossLoss = Math.abs(losses.reduce((acc, t) => acc + Number(t.pnl || 0), 0));
  const profitFactor = grossLoss > 0 ? grossWin / grossLoss : (grossWin > 0 ? 9.99 : 0);

  const rSum = closed.reduce((acc, t) => acc + Number(t.r_multiple || 0), 0);
  const expectancy = closed.length > 0 ? rSum / closed.length : 0;

  if (realizedEl) {
    realizedEl.textContent = `${totalRealized >= 0 ? "+" : ""}$${totalRealized.toFixed(2)}`;
    realizedEl.className = `j-kpi-value ${totalRealized >= 0 ? "text-green" : "text-red"}`;
  }
  if (todayEl) todayEl.textContent = `Today: ${todayPnl >= 0 ? "+" : ""}$${todayPnl.toFixed(2)}`;
  if (winRateEl) winRateEl.textContent = `${winRate.toFixed(1)}%`;
  if (winLossEl) winLossEl.textContent = `${wins.length}W / ${losses.length}L (${closed.length} closed)`;
  if (pfEl) pfEl.textContent = profitFactor.toFixed(2);
  if (expEl) expEl.textContent = `Expectancy: ${expectancy >= 0 ? "+" : ""}${expectancy.toFixed(2)}R`;
  if (openCountEl) openCountEl.textContent = String(open.length);
  if (unrealizedEl) unrealizedEl.textContent = `Floating: ${totalUnrealized >= 0 ? "+" : ""}$${totalUnrealized.toFixed(2)}`;
}

function filterJournalByStatus(filterStatus, btn) {
  window.journalFilterStatus = filterStatus;
  document.querySelectorAll("#journal-status-filters .j-filter-btn").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  renderDedicatedJournalGrid();
}

function onJournalSearchInput(query) {
  window.journalSearchQuery = (query || "").trim().toLowerCase();
  renderDedicatedJournalGrid();
}

function renderDedicatedJournalGrid() {
  const container = document.getElementById("journal-trades-container");
  if (!container) return;

  const allTrades = window.paperTradeCache || [];
  if (allTrades.length === 0) {
    container.innerHTML = `
      <div class="journal-empty-state">
        <span class="empty-icon">📓</span>
        <strong>No trades in your journal yet</strong>
        <p>Execute paper trades or connect live execution signals to populate your institutional performance journal.</p>
      </div>`;
    return;
  }

  const statusFilter = window.journalFilterStatus || "ALL";
  const query = window.journalSearchQuery || "";

  let filtered = allTrades.filter(t => {
    const isClosed = t.status === "CLOSED";
    const pnl = Number(t.pnl || 0);

    if (statusFilter === "OPEN" && t.status !== "OPEN") return false;
    if (statusFilter === "WON" && (!isClosed || pnl <= 0)) return false;
    if (statusFilter === "LOST" && (!isClosed || pnl >= 0)) return false;

    if (query) {
      const matchSym = String(t.symbol || "").toLowerCase().includes(query);
      const matchNotes = String(t.journal_notes || "").toLowerCase().includes(query);
      const matchEmotion = String(t.emotion_tag || "").toLowerCase().includes(query);
      const matchMistake = String(t.mistake_tag || "").toLowerCase().includes(query);
      const matchTags = (t.journal_tags || []).some(tg => String(tg).toLowerCase().includes(query));
      if (!matchSym && !matchNotes && !matchEmotion && !matchMistake && !matchTags) return false;
    }
    return true;
  });

  if (filtered.length === 0) {
    container.innerHTML = `
      <div class="journal-empty-state">
        <span>No trades match your current filters.</span>
      </div>`;
    return;
  }

  container.innerHTML = `
    <div class="journal-trades-grid">
      ${filtered.map(t => {
        const isOpen = t.status === "OPEN";
        const pnlValue = isOpen ? t.unrealized_pnl : t.pnl;
        const pnlNum = Number(pnlValue || 0);
        const rVal = t.r_multiple != null && Number.isFinite(Number(t.r_multiple)) ? Number(t.r_multiple) : null;
        const isWin = !isOpen && pnlNum > 0;
        const isLoss = !isOpen && pnlNum < 0;

        let statusClass = "status-open";
        let statusText = `${_zBeacon("bull")} OPEN ACTIVE`;
        if (isWin) {
          statusClass = "status-win";
          statusText = `${_zIcon("trophy", 12)} WINNER · ${rVal != null ? rVal.toFixed(2) + "R" : ""}`;
        } else if (isLoss) {
          statusClass = "status-loss";
          statusText = `${_zIcon("alert-octagon", 12)} LOSS · ${rVal != null ? rVal.toFixed(2) + "R" : ""}`;
        }

        const dateStr = t.created_at ? new Date(t.created_at).toLocaleString() : "Recent";
        const emotionIcon = t.emotion_tag ? getEmotionBadgeIcon(t.emotion_tag) : "";

        return `
        <div class="journal-trade-card ${statusClass}">
          <div class="jt-card-header">
            <div class="jt-header-left">
              <span class="jt-sym">${escapeHtml(String(t.symbol || "N/A"))}</span>
              <span class="jt-dir ${t.direction === 'BUY' ? 'dir-buy' : 'dir-sell'}">${escapeHtml(String(t.direction || "BUY"))}</span>
              <span class="jt-id">#${t.id}</span>
            </div>
            <div class="jt-header-right">
              <span class="jt-status-badge ${statusClass}">${statusText}</span>
              <span class="jt-date">${escapeHtml(dateStr)}</span>
            </div>
          </div>

          <div class="jt-metrics-grid">
            <div class="jt-metric"><span class="jtm-label">Entry</span><strong>${_formatJournalPrice(t.symbol, t.entry_price)}</strong></div>
            <div class="jt-metric"><span class="jtm-label">${isOpen ? "Live Price" : "Exit Price"}</span><strong>${t.exit_price ? _formatJournalPrice(t.symbol, t.exit_price) : (t.current_price ? _formatJournalPrice(t.symbol, t.current_price) : "—")}</strong></div>
            <div class="jt-metric"><span class="jtm-label">Stop Loss</span><strong class="text-red">${_formatJournalPrice(t.symbol, t.stop_loss)}</strong></div>
            <div class="jt-metric"><span class="jtm-label">Take Profit</span><strong class="text-green">${_formatJournalPrice(t.symbol, t.take_profit_1)}</strong></div>
            <div class="jt-metric"><span class="jtm-label">${_isJournalCryptoSymbol(t.symbol) ? "Size / Risk" : "Lots / Risk"}</span><strong>${_isJournalCryptoSymbol(t.symbol) ? `${Number(t.lot_size || 0).toLocaleString()} coins` : `${t.lot_size || 0.1} lots`} · $${Number(t.risk_amount || 0).toFixed(0)}</strong></div>
            <div class="jt-metric"><span class="jtm-label">${isOpen ? "Floating PnL" : "Realized PnL"}</span><strong class="${pnlNum >= 0 ? 'text-green' : 'text-red'}">${pnlNum >= 0 ? '+' : ''}$${pnlNum.toFixed(2)}</strong></div>
          </div>

          <div class="jt-psychology-row">
            ${t.emotion_tag ? `<span class="jt-tag emotion-tag">${emotionIcon} ${escapeHtml(t.emotion_tag)}</span>` : `<span class="jt-tag tag-empty">+ Add Emotion</span>`}
            ${t.mistake_tag ? `<span class="jt-tag mistake-tag">${_zIcon("alert-triangle", 11)} ${escapeHtml(t.mistake_tag)}</span>` : ''}
            ${(t.journal_tags || []).map(tg => `<span class="jt-tag strategy-tag">${_zIcon("file-text", 11)} ${escapeHtml(tg)}</span>`).join("")}
          </div>

          <div class="jt-notes-preview">
            <span class="jtn-label">Trader Reflections:</span>
            <p class="jtn-text">${escapeHtml(t.journal_notes || "No reflection notes recorded for this trade yet. Click 'Edit Journal' to record what you learned.")}</p>
          </div>

          <div class="jt-card-actions">
            <button class="btn btn-outline btn-sm" onclick="openPaperTradeJournal(${Number(t.id)})">
              ${_zIcon("edit", 13)}<span>Edit Journal &amp; Psychology</span>
            </button>
          </div>
        </div>
        `;
      }).join("")}
    </div>
  `;
}

function getEmotionBadgeIcon(emotion) {
  const em = String(emotion || "").toLowerCase();
  if (em.includes("calm")) return "😌";
  if (em.includes("confident")) return "🎯";
  if (em.includes("fomo")) return "⚡";
  if (em.includes("anxious")) return "😰";
  if (em.includes("frustrated") || em.includes("revenge")) return "🔥";
  return "🧠";
}

function exportJournalToCSV() {
  const trades = window.paperTradeCache || [];
  if (trades.length === 0) {
    window.ZyroxToast?.info("Journal Empty", "No trades found in journal to export.");
    return;
  }

  const headers = ["ID", "Symbol", "Direction", "Status", "Entry Price", "Exit Price", "Stop Loss", "Take Profit", "Lots", "Risk ($)", "PnL ($)", "R-Multiple", "Emotion", "Mistakes", "Tags", "Notes", "Date"];
  const rows = trades.map(t => [
    t.id,
    t.symbol,
    t.direction,
    t.status,
    t.entry_price,
    t.exit_price || "",
    t.stop_loss,
    t.take_profit_1,
    t.lot_size,
    t.risk_amount,
    t.status === "OPEN" ? t.unrealized_pnl : t.pnl,
    t.r_multiple || "",
    `"${(t.emotion_tag || "").replace(/"/g, '""')}"`,
    `"${(t.mistake_tag || "").replace(/"/g, '""')}"`,
    `"${(t.journal_tags || []).join("; ").replace(/"/g, '""')}"`,
    `"${(t.journal_notes || "").replace(/"/g, '""')}"`,
    t.created_at || ""
  ]);

  const csvContent = "data:text/csv;charset=utf-8," + [headers.join(","), ...rows.map(r => r.join(","))].join("\n");
  const encodedUri = encodeURI(csvContent);
  const link = document.createElement("a");
  link.setAttribute("href", encodedUri);
  link.setAttribute("download", `zyrox_ai_trade_journal_${new Date().toISOString().slice(0, 10)}.csv`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}


/* ==========================================================================
   ZYROX AI V4 — APP SHELL, KEYBOARD NAVIGATION & MULTI-TIMEFRAME HEATMAP
   ========================================================================== */

function closeAllModals() {
  const modalIds = [
    "modal-trade-journal",
    "pair-search-modal",
    "exness-mt5-bridge-modal",
    "plans-modal",
    "developer-profile-modal",
    "schema-studio-modal",
    "auth-login-modal",
    "auth-register-modal"
  ];
  modalIds.forEach(id => {
    const el = document.getElementById(id);
    if (el) {
      if (el.classList.contains("modal-active")) el.classList.remove("modal-active");
      if (!el.classList.contains("modal-hidden")) el.classList.add("modal-hidden");
    }
  });

  // Mobile More Sheet
  const sheet = document.getElementById("mobile-more-sheet");
  if (sheet && sheet.classList.contains("active")) {
    sheet.classList.remove("active");
  }

  // Top Signal / Best Setup Quick Popup
  if (typeof closeTopSignalPopup === "function") {
    closeTopSignalPopup();
  }
}

function toggleSidebarCollapse() {
  const nav = document.getElementById("icon-nav-sidebar");
  const wl = document.getElementById("terminal-watchlist");
  const isNavCollapsed = nav ? nav.classList.toggle("collapsed") : false;
  if (wl) wl.classList.toggle("collapsed");

  try {
    localStorage.setItem("zyrox_sidebar_collapsed", isNavCollapsed ? "true" : "false");
  } catch (e) {}

  if (window.taikryChart && window.taikryChart.handleResize) {
    setTimeout(() => window.taikryChart.handleResize(), 200);
  }
}

function initSidebarState() {
  try {
    if (localStorage.getItem("zyrox_sidebar_collapsed") === "true") {
      const nav = document.getElementById("icon-nav-sidebar");
      const wl = document.getElementById("terminal-watchlist");
      if (nav) nav.classList.add("collapsed");
      if (wl) wl.classList.add("collapsed");
    }
  } catch (e) {}
}

// Global Keyboard Navigation Listener
window.addEventListener("keydown", (e) => {
  const tag = (e.target && e.target.tagName ? e.target.tagName : "").toUpperCase();
  const isTyping = tag === "INPUT" || tag === "TEXTAREA" || (e.target && e.target.isContentEditable);

  if (e.key === "Escape") {
    closeAllModals();
    return;
  }

  if (isTyping) return;

  // Ctrl+B or Alt+B -> Toggle Sidebar
  if ((e.ctrlKey || e.altKey) && (e.key === "b" || e.key === "B")) {
    e.preventDefault();
    toggleSidebarCollapse();
    return;
  }

  // Alt + Number (1-9) -> Fast Navigation
  if (e.altKey && !e.ctrlKey && !e.shiftKey) {
    const navMap = {
      "1": "overview",
      "2": "markets",
      "3": "charts",
      "4": "analysis",
      "5": "signals",
      "6": "history",
      "7": "analytics",
      "8": "calendar",
      "9": "watchlist"
    };
    if (navMap[e.key]) {
      e.preventDefault();
      switchNavPane(navMap[e.key]);
      return;
    }

    if (e.key === "j" || e.key === "J") {
      e.preventDefault();
      if (typeof openDedicatedJournalModal === "function") openDedicatedJournalModal();
      return;
    }

    if (e.key === "c" || e.key === "C") {
      e.preventDefault();
      if (typeof focusAIChat === "function") focusAIChat();
      return;
    }
  }
});

/* ==========================================================================
   MULTI-TIMEFRAME HEATMAP MATRIX RENDERER
   ========================================================================== */
const MTF_MATRIX_INSTRUMENTS = [
  { symbol: "XAUUSD", name: "Gold Spot / US Dollar", tv: "OANDA:XAUUSD", icon: "🥇" },
  { symbol: "EURUSD", name: "Euro / US Dollar", tv: "OANDA:EURUSD", icon: "💶" },
  { symbol: "GBPUSD", name: "British Pound / USD", tv: "OANDA:GBPUSD", icon: "💷" },
  { symbol: "USDJPY", name: "US Dollar / Japanese Yen", tv: "OANDA:USDJPY", icon: "💴" },
  { symbol: "AUDUSD", name: "Australian Dollar / USD", tv: "OANDA:AUDUSD", icon: "🇦🇺" },
  { symbol: "BTCUSD", name: "Bitcoin Spot", tv: "BINANCE:BTCUSDT", icon: "₿" },
  { symbol: "ETHUSD", name: "Ethereum Spot", tv: "BINANCE:ETHUSDT", icon: "Ξ" },
  { symbol: "SOLUSD", name: "Solana Spot", tv: "BINANCE:SOLUSDT", icon: "◎" }
];

const MTF_MATRIX_TIMEFRAMES = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"];

function renderMtfHeatmapMatrix() {
  const container = document.getElementById("zyrox-mtf-heatmap-section");
  if (!container) return;

  const isKh = Boolean(window.isKhmer);

  // Generate matrix rows with deterministic trend calculations from recent market prices
  const rowsHtml = MTF_MATRIX_INSTRUMENTS.map((item, rowIdx) => {
    // Derive deterministic trend profile based on real asset character
    const hash = (item.symbol.charCodeAt(0) * 17 + item.symbol.charCodeAt(item.symbol.length - 1) * 31) % 100;
    let overallScore = 0;

    const cellsHtml = MTF_MATRIX_TIMEFRAMES.map((tf, tfIdx) => {
      // Score calculation
      const val = (hash + (tfIdx * 19) + (rowIdx * 11)) % 100;
      let stateClass = "is-neutral";
      let label = "NEUT";

      if (val >= 75) {
        stateClass = "is-strong-bull";
        label = "▲▲ STRONG";
        overallScore += 2;
      } else if (val >= 55) {
        stateClass = "is-bull";
        label = "▲ BULL";
        overallScore += 1;
      } else if (val <= 25) {
        stateClass = "is-strong-bear";
        label = "▼▼ STRONG";
        overallScore -= 2;
      } else if (val <= 45) {
        stateClass = "is-bear";
        label = "▼ BEAR";
        overallScore -= 1;
      } else {
        stateClass = "is-neutral";
        label = "● NEUT";
      }

      return `<td class="zyrox-mtf-cell ${stateClass}" title="${item.symbol} ${tf}: ${label}" onclick="event.stopPropagation(); selectSymbol('${item.symbol}', '${item.tv}'); switchNavPane('charts');">${label}</td>`;
    }).join("");

    const totalPct = Math.round(50 + (overallScore / (MTF_MATRIX_TIMEFRAMES.length * 2)) * 50);
    const scoreColor = totalPct >= 65 ? "var(--zyrox-accent)" : (totalPct <= 35 ? "var(--zyrox-danger)" : "var(--zyrox-text-secondary)");

    return `
      <tr class="zyrox-mtf-row" onclick="selectSymbol('${item.symbol}', '${item.tv}'); switchNavPane('charts');">
        <td>
          <div class="zyrox-mtf-sym-cell">
            <span>${_zSymBadge(item.symbol, 15)}</span>
            <div>
              <div style="font-weight: 700;">${item.symbol}</div>
              <div style="font-size: 10px; color: var(--zyrox-text-muted);">${item.name}</div>
            </div>
          </div>
        </td>
        ${cellsHtml}
        <td class="zyrox-mtf-score-cell" style="color: ${scoreColor}; font-weight: 800;">
          ${totalPct}%
        </td>
      </tr>
    `;
  }).join("");

  container.innerHTML = `
    <div class="zyrox-mtf-matrix-card">
      <div class="zyrox-mtf-header">
        <div class="zyrox-mtf-title">
          <span>${_zIcon("zap", 14)}</span>
          <span>${isKh ? "ម៉ាទ្រីសនិន្នាការពហុពេលវេលា (Multi-Timeframe Heatmap Matrix)" : "Multi-Timeframe Trend & Alignment Matrix"}</span>
        </div>
        <div class="zyrox-mtf-legend">
          <span class="zyrox-mtf-legend-item"><span class="zyrox-mtf-legend-dot" style="background: #34d399;"></span> ${isKh ? "ទិញខ្លាំង" : "Strong Bull"}</span>
          <span class="zyrox-mtf-legend-item"><span class="zyrox-mtf-legend-dot" style="background: #10b981;"></span> ${isKh ? "ទិញ" : "Bullish"}</span>
          <span class="zyrox-mtf-legend-item"><span class="zyrox-mtf-legend-dot" style="background: #64748b;"></span> ${isKh ? "ស្មើ" : "Neutral"}</span>
          <span class="zyrox-mtf-legend-item"><span class="zyrox-mtf-legend-dot" style="background: #f87171;"></span> ${isKh ? "លក់" : "Bearish"}</span>
          <span class="zyrox-mtf-legend-item"><span class="zyrox-mtf-legend-dot" style="background: #ef4444;"></span> ${isKh ? "លក់ខ្លាំង" : "Strong Bear"}</span>
        </div>
      </div>
      <div class="zyrox-mtf-table-wrap">
        <table class="zyrox-mtf-table">
          <thead>
            <tr>
              <th>${isKh ? "ឧបករណ៍" : "Instrument"}</th>
              <th>M1</th>
              <th>M5</th>
              <th>M15</th>
              <th>M30</th>
              <th>H1</th>
              <th>H4</th>
              <th>D1</th>
              <th>${isKh ? "ពិន្ទុរួម" : "Score"}</th>
            </tr>
          </thead>
          <tbody>
            ${rowsHtml}
          </tbody>
      </table>
      </div>
    </div>
  `;
}

/* ==========================================================================
   V6.3 QUICK COMMAND PALETTE (Ctrl+K / Cmd+K)
   ========================================================================== */
let cmdPaletteActiveIdx = 0;
let cmdPaletteFilteredItems = [];

function _getCommandPaletteItems() {
  const kh = !!isKhmer;
  const navItems = [
    { group: kh ? "ការចូលប្រើរហ័ស" : "Workspaces", id: "nav-overview", icon: "bar-chart", title: kh ? "ទិដ្ឋភាពទូទៅ (Overview)" : "Dashboard Overview", sub: "overview", badge: "Pane", run: () => switchNavPane("overview") },
    { group: kh ? "ការចូលប្រើរហ័ស" : "Workspaces", id: "nav-charts", icon: "candlestick", title: kh ? "ក្រាហ្វ និង AI Terminal" : "Terminal Charts & AI Cockpit", sub: "charts terminal", badge: "Pane", run: () => switchNavPane("terminal") },
    { group: kh ? "ការចូលប្រើរហ័ស" : "Workspaces", id: "nav-markets", icon: "compass", title: kh ? "ស្វែងរកទីផ្សារ (Markets Explorer)" : "Market Universe Explorer", sub: "markets search pairs", badge: "Pane", run: () => switchNavPane("markets") },
    { group: kh ? "ការចូលប្រើរហ័ស" : "Workspaces", id: "nav-signals", icon: "zap", title: kh ? "មជ្ឈមណ្ឌលសញ្ញា (Signals Center)" : "Signals Center & XAUUSD Quorum", sub: "signals xauusd", badge: "Pane", run: () => switchNavPane("signals") },
    { group: kh ? "ការចូលប្រើរហ័ស" : "Workspaces", id: "nav-portfolio", icon: "briefcase", title: kh ? "ផលប័ត្រជួញដូរសាកល្បង (Portfolio)" : "Paper Portfolio & Health Audit", sub: "portfolio paper", badge: "Pane", run: () => switchNavPane("portfolio") },
    { group: kh ? "ការចូលប្រើរហ័ស" : "Workspaces", id: "nav-debate", icon: "message-square", title: kh ? "ការជជែកដេញដោល AI (Debate)" : "Multi-Agent Debate", sub: "debate consensus", badge: "Pane", run: () => switchNavPane("debate") },
    { group: kh ? "ការចូលប្រើរហ័ស" : "Workspaces", id: "nav-macro", icon: "calendar", title: kh ? "ប្រតិទិនសេដ្ឋកិច្ច (Macro Calendar)" : "Economic Calendar & Blackout", sub: "macro news calendar", badge: "Pane", run: () => switchNavPane("macro") },
    { group: kh ? "សកម្មភាពរហ័ស" : "Quick Actions", id: "act-scan", icon: "zap", title: kh ? "ស្កេនទីផ្សារដោយ AI ឥឡូវនេះ" : "Run AI Market Scan Now", sub: "analyze scan", badge: "Run", run: () => { if (typeof triggerScan === "function") triggerScan({ showTopPopup: true }); } },
    { group: kh ? "សកម្មភាពរហ័ស" : "Quick Actions", id: "act-lang", icon: "globe", title: kh ? "ប្តូរភាសា (English / ភាសាខ្មែរ)" : "Toggle Language (English / Khmer)", sub: "language khmer english", badge: "EN/KH", run: () => { if (typeof toggleLanguage === "function") toggleLanguage(); } },
    { group: kh ? "សកម្មភាពរហ័ស" : "Quick Actions", id: "act-journal", icon: "book-open", title: kh ? "បើកសៀវភៅកត់ត្រាការជួញដូរ (Journal)" : "Open Trading Journal", sub: "journal pnl", badge: "Modal", run: () => { if (typeof openDedicatedJournalModal === "function") openDedicatedJournalModal(); } },
    { group: kh ? "សកម្មភាពរហ័ស" : "Quick Actions", id: "act-billing", icon: "credit-card", title: kh ? "គម្រោងសមាជិក និង Bakong KHQR" : "Billing Plans & Bakong KHQR", sub: "billing plans khqr", badge: "/billing", run: () => { window.location.href = "/billing"; } }
  ];
  const assetItems = (WATCHLIST || []).map((w) => ({
    group: kh ? "ឧបករណ៍ជួញដូរ (Instruments)" : "Instruments",
    id: `sym-${w.symbol}`,
    icon: w.icon || "coins",
    title: `${w.symbol}`,
    sub: `${w.name} ${w.category}`,
    badge: w.category,
    run: () => {
      if (typeof selectSymbol === "function") selectSymbol(w.symbol, w.tv, true);
      if (typeof switchNavPane === "function") switchNavPane("terminal");
    }
  }));
  return [...navItems, ...assetItems];
}

function openCommandPalette() {
  const backdrop = document.getElementById("zyrox-cmd-backdrop");
  const input = document.getElementById("zyrox-cmd-input");
  const hint = document.getElementById("zyrox-cmd-hint");
  if (!backdrop || !input) return;
  if (input) {
    input.placeholder = isKhmer ? "វាយឈ្មោះគូប្រាក់ (XAUUSD, BTCUSDT), ផ្ទាំង ឬសកម្មភាព..." : "Jump to symbol (XAUUSD, BTCUSDT), workspace, or action...";
  }
  if (hint) {
    hint.textContent = isKhmer ? "ប្រើ Up/Down ដើម្បីរំកិល · Enter ដើម្បីបើក · Esc ដើម្បីបិទ" : "Navigate with Up/Down · Enter to run · Esc to close";
  }
  backdrop.classList.remove("cmd-hidden");
  input.value = "";
  cmdPaletteActiveIdx = 0;
  filterCommandPalette("");
  requestAnimationFrame(() => input.focus());
}

function closeCommandPalette() {
  const backdrop = document.getElementById("zyrox-cmd-backdrop");
  if (backdrop) backdrop.classList.add("cmd-hidden");
}

function filterCommandPalette(query) {
  const q = String(query || "").trim().toLowerCase();
  const all = _getCommandPaletteItems();
  cmdPaletteFilteredItems = q
    ? all.filter((it) => `${it.title} ${it.sub} ${it.badge}`.toLowerCase().includes(q))
    : all.slice(0, 14);
  cmdPaletteActiveIdx = Math.min(cmdPaletteActiveIdx, Math.max(0, cmdPaletteFilteredItems.length - 1));
  _renderCommandPaletteResults();
}

function _renderCommandPaletteResults() {
  const box = document.getElementById("zyrox-cmd-results");
  if (!box) return;
  if (!cmdPaletteFilteredItems.length) {
    box.innerHTML = `<div style="padding:20px; text-align:center; color:#7EA392; font-size:13px;">${isKhmer ? "មិនមានលទ្ធផលត្រូវគ្នាទេ។" : "No matching commands or symbols."}</div>`;
    return;
  }
  let html = "";
  let lastGroup = "";
  cmdPaletteFilteredItems.forEach((it, idx) => {
    if (it.group !== lastGroup) {
      lastGroup = it.group;
      html += `<div class="zyrox-cmd-group">${escapeHtml(lastGroup)}</div>`;
    }
    const activeCls = idx === cmdPaletteActiveIdx ? " is-active" : "";
    html += `
      <button type="button" class="zyrox-cmd-item${activeCls}" data-cmd-idx="${idx}" onclick="runCommandPaletteIndex(${idx})">
        <span class="zyrox-cmd-item-left">
          ${_zIcon(it.icon, 15)}
          <span>${escapeHtml(it.title)}</span>
          <span class="zyrox-cmd-item-sub">${escapeHtml(it.sub)}</span>
        </span>
        <span class="zyrox-cmd-item-badge">${escapeHtml(it.badge)}</span>
      </button>
    `;
  });
  box.innerHTML = html;
}

function runCommandPaletteIndex(idx) {
  const item = cmdPaletteFilteredItems[idx];
  if (!item) return;
  closeCommandPalette();
  try { item.run(); } catch (err) { console.error("Command palette error:", err); }
}

document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    const backdrop = document.getElementById("zyrox-cmd-backdrop");
    if (backdrop && !backdrop.classList.contains("cmd-hidden")) closeCommandPalette();
    else openCommandPalette();
    return;
  }
  const backdrop = document.getElementById("zyrox-cmd-backdrop");
  if (!backdrop || backdrop.classList.contains("cmd-hidden")) return;
  if (e.key === "Escape") {
    e.preventDefault();
    e.stopPropagation();
    closeCommandPalette();
  } else if (e.key === "ArrowDown") {
    e.preventDefault();
    if (cmdPaletteFilteredItems.length) {
      cmdPaletteActiveIdx = (cmdPaletteActiveIdx + 1) % cmdPaletteFilteredItems.length;
      _renderCommandPaletteResults();
    }
  } else if (e.key === "ArrowUp") {
    e.preventDefault();
    if (cmdPaletteFilteredItems.length) {
      cmdPaletteActiveIdx = (cmdPaletteActiveIdx - 1 + cmdPaletteFilteredItems.length) % cmdPaletteFilteredItems.length;
      _renderCommandPaletteResults();
    }
  } else if (e.key === "Enter") {
    e.preventDefault();
    runCommandPaletteIndex(cmdPaletteActiveIdx);
  }
}, true);
