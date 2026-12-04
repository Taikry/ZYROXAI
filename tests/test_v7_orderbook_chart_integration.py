"""
Tests for TapeDelta kline-orderbook-chart (14-Day Watermarked Trial) integration,
/api/v1/market/orderbook-heatmap endpoint, and UX/telemetry QA fixes.
"""
import datetime
import math
import re
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from taikry.api.app import app
from taikry.database.models import (
    AuditLog,
    NotificationPreferences,
    PaperTrade,
    TrialGrantRecord,
    User,
    UserRole,
    UserSubscription,
)
from taikry.database.session import SessionLocal, init_db
from taikry.saas.auth_service import login_user, sign_up_user
from taikry.saas.entitlement_service import init_default_plans

client = TestClient(app)
REPO_ROOT = Path(__file__).resolve().parent.parent


def _sample_candles(base: float = 2650.0, count: int = 75, trend: float = 0.4) -> pd.DataFrame:
    rows = []
    px = base
    t0 = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=15 * count)
    for i in range(count):
        wave = math.sin(i / 3.5) * 1.6
        open_p = px
        close_p = px + trend + wave
        high_p = max(open_p, close_p) + 1.5
        low_p = min(open_p, close_p) - 1.3
        rows.append(
            {
                "timestamp": (t0 + datetime.timedelta(minutes=15 * i)).isoformat(),
                "open": round(open_p, 2),
                "high": round(high_p, 2),
                "low": round(low_p, 2),
                "close": round(close_p, 2),
                "volume": 1100.0 + (i * 12.5),
                "source": "QA Mock Candles",
            }
        )
        px = close_p
    return pd.DataFrame(rows)


def _create_user_session(db):
    email = f"orderbook_{uuid.uuid4().hex[:8]}@zyrox.test"
    ok, _msg, data = sign_up_user(db, email, "StrongPass123!@#", full_name="Orderbook Tester")
    assert ok is True
    user = db.query(User).filter(User.id == data["user_id"]).one()
    _, _, login_data = login_user(db, email, "StrongPass123!@#")
    return user, login_data["session_token"]


def _cleanup_user(db, user_id: int):
    db.query(PaperTrade).filter(PaperTrade.user_id == user_id).delete(synchronize_session=False)
    db.query(AuditLog).filter(AuditLog.actor_user_id == user_id).delete(synchronize_session=False)
    db.query(TrialGrantRecord).filter(TrialGrantRecord.user_id == user_id).delete(synchronize_session=False)
    db.query(NotificationPreferences).filter(NotificationPreferences.user_id == user_id).delete(synchronize_session=False)
    db.query(UserSubscription).filter(UserSubscription.user_id == user_id).delete(synchronize_session=False)
    db.query(UserRole).filter(UserRole.user_id == user_id).delete(synchronize_session=False)
    db.query(User).filter(User.id == user_id).delete(synchronize_session=False)
    db.commit()


@pytest.fixture(autouse=True)
def ensure_schema():
    init_db()
    with SessionLocal() as db:
        init_default_plans(db)


def test_orderbook_heatmap_endpoint_smc_and_binance_depth():
    xau_df = _sample_candles(base=2650.0, count=72, trend=0.5)
    with patch("taikry.data.providers.market_data_engine.get_candles", return_value=xau_df):
        r = client.get("/api/v1/market/orderbook-heatmap?symbol=XAUUSD&timeframe=M15&limit=72&rows=40")
        assert r.status_code == 200
        body = r.json()
        assert body["success"] is True
        assert body["symbol"] == "XAUUSD"
        assert body["interval_seconds"] == 900
        assert body["depth_source"] == "SMC_LIQUIDITY_PROFILE"

        kl = body["klines"]
        n_cols = len(kl["timestamps"])
        assert n_cols == 72
        for key in ("opens", "highs", "lows", "closes", "volumes"):
            assert len(kl[key]) == n_cols
            assert all(math.isfinite(float(x)) for x in kl[key])

        hm = body["heatmap"]
        assert hm["rows"] == 40
        assert hm["cols"] == n_cols
        assert len(hm["data"]) == 40 * n_cols
        assert all(math.isfinite(float(v)) and v >= 0.0 for v in hm["data"])
        assert any(v > 0.0 for v in hm["data"])

        ob = body["orderbook"]
        assert ob["best_bid"] > 0 and ob["best_ask"] >= ob["best_bid"]
        assert len(ob["bids"]) == 20 and len(ob["asks"]) == 20

    # Verify Crypto Binance L2 Depth parsing when Binance depth responds
    btc_df = _sample_candles(base=95000.0, count=60, trend=15.0)
    mock_depth_resp = MagicMock()
    mock_depth_resp.status_code = 200
    mock_depth_resp.json.return_value = {
        "bids": [["95880.50", "1.85"], ["95870.00", "3.40"]],
        "asks": [["95890.00", "2.10"], ["95905.50", "4.20"]],
    }
    with (
        patch("taikry.data.providers.market_data_engine.get_candles", return_value=btc_df),
        patch("taikry.data.providers.circuit_breaker.can_try_binance", return_value=True),
        patch("requests.get", return_value=mock_depth_resp),
    ):
        rb = client.get("/api/v1/market/orderbook-heatmap?symbol=BTCUSDT&timeframe=H1&limit=60&rows=36")
        assert rb.status_code == 200
        bbody = rb.json()
        assert bbody["success"] is True
        assert bbody["interval_seconds"] == 3600
        assert bbody["depth_source"] == "BINANCE_L2_DEPTH"
        assert bbody["orderbook"]["best_bid"] == pytest.approx(95880.5, abs=0.1)
        assert bbody["orderbook"]["best_ask"] == pytest.approx(95890.0, abs=0.1)


def test_orderbook_heatmap_includes_authenticated_pending_limit_orders():
    df = _sample_candles(base=3600.0, count=50, trend=0.4)
    with SessionLocal() as db:
        user, token = _create_user_session(db)
        try:
            trade = PaperTrade(
                user_id=user.id,
                symbol="XAUUSD",
                direction="BUY",
                order_type="BUY_LIMIT",
                entry_price=3605.5,
                limit_price=3605.5,
                stop_loss=3595.0,
                take_profit_1=3626.5,
                take_profit_2=3635.0,
                lot_size=0.5,
                risk_amount=100.0,
                balance_before=10000.0,
                status="PENDING_LIMIT",
                ai_rationale="ICT FVG pullback",
            )
            db.add(trade)
            db.commit()

            with patch("taikry.data.providers.market_data_engine.get_candles", return_value=df):
                r = client.get(
                    "/api/v1/market/orderbook-heatmap?symbol=XAUUSD&timeframe=M15",
                    headers={"Authorization": f"Bearer {token}"},
                )
            assert r.status_code == 200
            pending = r.json()["pending_limit_orders"]
            assert len(pending) == 1
            assert pending[0]["order_type"] == "BUY_LIMIT"
            assert pending[0]["limit_price"] == pytest.approx(3605.5, abs=0.01)
        finally:
            _cleanup_user(db, user.id)


def test_native_orderbook_heatmap_free_zero_watermark_wiring():
    pkg = (REPO_ROOT / "package.json").read_text(encoding="utf-8")
    assert "kline-orderbook-chart" not in pkg

    app_py = (REPO_ROOT / "taikry" / "api" / "app.py").read_text(encoding="utf-8")
    assert "/dashboard/vendor/kline-orderbook-chart" not in app_py

    chart_js = (REPO_ROOT / "taikry" / "web" / "chart.js").read_text(encoding="utf-8")
    assert "kline-orderbook-chart" not in chart_js
    assert "chart_engine_bg.wasm" not in chart_js
    assert "licenseKey" not in chart_js

    # Native Pro Orderbook Heatmap Canvas + DOM Ladder + Pending Limit Order Overlay
    assert "orderbook_heatmap: true" in chart_js
    assert 'id="pro-orderbook-heatmap-canvas"' in chart_js
    assert 'id="btn-toggle-orderbook"' in chart_js
    assert "toggleOrderbookHeatmap()" in chart_js
    assert "loadOrderbookHeatmap(" in chart_js
    assert "paintOrderbookCanvas()" in chart_js
    assert "/api/v1/market/orderbook-heatmap" in chart_js
    assert "pending_limit_orders" in chart_js

    # Ensure toggle button never contains Unicode emojis
    for m in re.finditer(r'<button[^>]*id="btn-toggle-orderbook"[^>]*>([\s\S]*?)</button>', chart_js):
        assert not re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", m.group(1)), f"Emoji found in button: {m.group(0)}"

    # Ensure app.js guards /api/v1/router/policy cleanly for admin role only and refreshes native heatmap on limit order changes
    app_js = (REPO_ROOT / "taikry" / "web" / "app.js").read_text(encoding="utf-8")
    assert 'isAdmin ? fetch(`${API_BASE}/api/v1/router/policy`)' in app_js
    assert "window.taikryChart.loadOrderbookHeatmap()" in app_js
    assert 'if (window.taikryChart.currentEngineMode === "tv_cloud")' in app_js

    # Ensure billing.html fixed table layout and styles.css native heatmap/mobile topbar guards exist
    billing_html = (REPO_ROOT / "taikry" / "web" / "billing.html").read_text(encoding="utf-8")
    assert "#invoice-list table { width: 100%; table-layout: fixed; }" in billing_html
    styles_css = (REPO_ROOT / "taikry" / "web" / "styles.css").read_text(encoding="utf-8")
    assert ".pro-orderbook-heatmap-canvas" in styles_css
    assert ".orderbook-hud-pill" in styles_css
    assert ".orderbook-trial-wrapper" not in styles_css
    assert "Prevent mobile topbar overlaps at 375px" in styles_css

    # Ensure paintSMCOverlays safely guards mitigated_index === null / undefined
    assert "mIdx !== undefined && mIdx !== null && mIdx >= 0" in chart_js
    assert "if (!startCandle || !endCandle) return;" in chart_js


def test_chart_js_orderbook_canvas_and_null_mitigated_smc_runtime_in_node():
    import subprocess

    script = r"""
const fs = require('fs');
const vm = require('vm');
let fillRects = 0;
let fillTexts = 0;
let strokes = 0;
const svgEl = { innerHTML: '' };
const fakeCtx = {
  setTransform() {},
  clearRect() {},
  save() {},
  beginPath() {},
  rect() {},
  clip() {},
  fillRect() { fillRects++; },
  fillText() { fillTexts++; },
  moveTo() {},
  lineTo() {},
  stroke() { strokes++; },
  restore() {},
  fillStyle: '',
  strokeStyle: '',
  font: '',
  textAlign: '',
  lineWidth: 1,
};
const fakeCanvas = { width: 0, height: 0, getContext: () => fakeCtx };
const fakeMainPane = { clientWidth: 900, clientHeight: 520 };
const sandbox = {
  window: {},
  document: {
    getElementById(id) {
      if (id === 'pro-orderbook-heatmap-canvas') return fakeCanvas;
      if (id === 'pro-chart-main-pane') return fakeMainPane;
      return null;
    },
    createElement() { return { style: {}, className: '', querySelector() { return null; } }; },
  },
  localStorage: { getItem: () => null, setItem() {} },
  requestAnimationFrame: (cb) => 0,
  cancelAnimationFrame() {},
  console,
  Math,
  Array,
  Object,
  Number,
  String,
  Boolean,
  AbortController: class { abort() {} },
};
sandbox.window = sandbox;
vm.runInNewContext(fs.readFileSync('taikry/web/chart.js', 'utf8'), sandbox);
const ctrl = sandbox.taikryChart;
ctrl.orderbookCanvas = fakeCanvas;
ctrl.overlaySvg = svgEl;
ctrl.indicatorSettings.orderbook_heatmap = true;
ctrl.candlesData = [
  { time: 1700000000, open: 2650, high: 2655, low: 2648, close: 2653 },
  { time: 1700000900, open: 2653, high: 2658, low: 2651, close: 2656 },
];
ctrl.annotationsData = {
  fair_value_gaps: [{ creation_index: 0, confirmation_index: 1, mitigated_index: null, top: 2655, bottom: 2650, midpoint_ce: 2652.5, type: 'BULLISH_FVG', status: 'OPEN' }],
  order_blocks: [{ candle_index: 0, mitigated_index: null, high: 2654, low: 2649, type: 'BULLISH_ORDER_BLOCK', status: 'ACTIVE' }],
};
ctrl.chart = {
  timeScale: () => ({
    width: () => 820,
    getVisibleLogicalRange: () => ({ from: 0, to: 1 }),
    timeToCoordinate: (t) => (t - 1700000000) / 900 * 80 + 120,
  }),
};
ctrl.mainSeries = {
  priceToCoordinate: (p) => 400 - (p - 2645) * 18,
};
ctrl.orderbookData = {
  success: true,
  klines: { timestamps: [1700000000, 1700000900] },
  orderbook: {
    best_bid: 2655.2,
    best_ask: 2656.0,
    bids: [[2654.0, 25.0], [2651.5, 42.0]],
    asks: [[2657.0, 18.0], [2659.0, 36.0]],
  },
  heatmap: {
    rows: 4,
    cols: 2,
    time_start: 1700000000,
    x_step: 900,
    price_min: 2648,
    y_step: 3,
    data: [0.5, 0.7, 0.4, 0.8, 0.6, 0.9, 0.3, 0.7],
  },
  pending_limit_orders: [
    { id: 1, order_type: 'BUY_LIMIT', direction: 'BUY', limit_price: 2651.0, sl_price: 2644.0, tp1_price: 2665.0 },
  ],
};
ctrl.paintOrderbookCanvas();
ctrl.paintSMCOverlays();
if (fillRects < 10) throw new Error('Expected thermal + DOM fillRects, got ' + fillRects);
if (fillTexts < 2) throw new Error('Expected DOM max wall labels, got ' + fillTexts);
if (strokes < 2) throw new Error('Expected Best Bid/Ask hairlines, got ' + strokes);
if (!svgEl.innerHTML.includes('BUY_LIMIT @ 2651.00')) throw new Error('Missing BUY_LIMIT SVG overlay');
if (!svgEl.innerHTML.includes('+FVG')) throw new Error('Missing guarded FVG SVG overlay');
console.log(JSON.stringify({ fillRects, fillTexts, strokes, hasLimitLine: true }));
"""
    proc = subprocess.run(["node", "-e", script], cwd=str(REPO_ROOT), capture_output=True, text=True, check=True)
    assert '"hasLimitLine":true' in proc.stdout


def test_native_chart_uncluttered_defaults_filtering_and_tag_collision_avoidance():
    """Verifies Native Pro chart decluttering: clean defaults, active-only SMC filtering, and non-overlapping pills."""
    import subprocess
    script = r"""
const fs = require('fs');
const vm = require('vm');

const legendEl = { innerHTML: '', children: [] };
const svgEl = { innerHTML: '' };
const fakeCanvas = { width: 0, height: 0, getContext: () => ({ clearRect() {}, save() {}, beginPath() {}, rect() {}, clip() {}, fillRect() {}, stroke() {}, moveTo() {}, lineTo() {}, fillText() {} }) };
const fakeMainPane = { clientWidth: 920, clientHeight: 500 };

const sandbox = {
  window: {},
  document: {
    getElementById(id) {
      if (id === 'pro-chart-legend') return legendEl;
      if (id === 'pro-orderbook-heatmap-canvas') return fakeCanvas;
      if (id === 'pro-chart-main-pane') return fakeMainPane;
      return null;
    },
    createElement() { return { style: {}, className: '', querySelector() { return null; } }; },
  },
  localStorage: { getItem: () => null, setItem() {} },
  requestAnimationFrame: () => 0,
  cancelAnimationFrame() {},
  console, Math, Array, Object, Number, String, Boolean,
  AbortController: class { abort() {} },
};
sandbox.window = sandbox;
vm.runInNewContext(fs.readFileSync('taikry/web/chart.js', 'utf8'), sandbox);
const ctrl = sandbox.taikryChart;
ctrl.overlaySvg = svgEl;
ctrl.orderbookCanvas = fakeCanvas;

// 1. Default Balanced preset must be uncluttered
if (ctrl.indicatorSettings.ema_50 !== false) throw new Error('Expected ema_50 disabled by default');
if (ctrl.indicatorSettings.vwap !== false) throw new Error('Expected vwap disabled by default');
if (ctrl.indicatorSettings.macd !== false) throw new Error('Expected macd disabled by default');
if (ctrl.indicatorSettings.smc_sweeps !== false) throw new Error('Expected smc_sweeps disabled by default');
if (ctrl.indicatorSettings.smc_active_only !== true) throw new Error('Expected smc_active_only enabled by default');

// 2. Active-only SMC skips mitigated FVG/OB and caps cluttered zones
ctrl.candlesData = Array.from({ length: 12 }, (_, i) => ({
  time: 1700000000 + i * 900,
  open: 2700 + i, high: 2705 + i, low: 2698 + i, close: 2703 + i,
  ema_20: 2701 + i, ema_200: 2690 + i, rsi_14: 58,
}));
ctrl.annotationsData = {
  fair_value_gaps: [
    { creation_index: 1, confirmation_index: 2, mitigated_index: 4, top: 2770, bottom: 2700, midpoint_ce: 2735, type: 'BULLISH_FVG', status: 'MITIGATED' },
    { creation_index: 3, confirmation_index: 4, mitigated_index: null, top: 2780, bottom: 2710, midpoint_ce: 2745, type: 'BULLISH_FVG', status: 'OPEN' },
    { creation_index: 5, confirmation_index: 6, mitigated_index: null, top: 2790, bottom: 2720, midpoint_ce: 2755, type: 'BULLISH_FVG', status: 'OPEN' },
    { creation_index: 7, confirmation_index: 8, mitigated_index: null, top: 2800, bottom: 2730, midpoint_ce: 2765, type: 'BULLISH_FVG', status: 'OPEN' },
    { creation_index: 9, confirmation_index: 10, mitigated_index: null, top: 2810, bottom: 2740, midpoint_ce: 2775, type: 'BULLISH_FVG', status: 'OPEN' },
  ],
  order_blocks: [
    { candle_index: 1, mitigated_index: 5, high: 2770, low: 2699, type: 'BULLISH_ORDER_BLOCK', status: 'MITIGATED' },
    { candle_index: 6, mitigated_index: null, high: 2785, low: 2704, type: 'BULLISH_ORDER_BLOCK', status: 'ACTIVE' },
  ],
};
ctrl.chart = {
  timeScale: () => ({
    width: () => 840,
    getVisibleLogicalRange: () => ({ from: 0, to: 11 }),
    timeToCoordinate: (t) => ((t - 1700000000) / 900) * 60 + 40,
  }),
  applyOptions() {},
  removeSeries() {},
  addLineSeries() { return { setData() {} }; },
  addHistogramSeries() { return { setData() {} }; },
};
// Compress price scale intentionally so Entry/SL/TP1/TP2/TP3 sit only 1px apart vertically (tested by placeTagY)
ctrl.mainSeries = { priceToCoordinate: (p) => 250 - (p - 2705) * 0.2 };
ctrl.activeTradeSignal = {
  symbol: 'XAUUSD',
  proposed_direction: 'LONG',
  setup_status: 'APPROVE',
  entry_price: 2705,
  stop_loss: 2700,
  take_profit_1: 2710,
  take_profit_2: 2715,
  take_profit_3: 2720,
  risk_reward_ratio: '1:1.00',
  ai_score: 78,
};
ctrl.renderIndicatorLegend();
if (!legendEl.innerHTML.includes('EMA20') || !legendEl.innerHTML.includes('EMA200')) {
  throw new Error('Expected compact legend chips for EMA20 and EMA200');
}
ctrl.paintSMCOverlays();
if (svgEl.innerHTML.includes('MITIGATED')) throw new Error('Mitigated zones should be filtered out in clean active mode');
const fvgMatches = svgEl.innerHTML.match(/[+-]FVG/g) || [];
if (fvgMatches.length !== 3) throw new Error('Expected max 3 active FVGs, got ' + fvgMatches.length);

// Check that right-edge trade pills (width="148") do not overlap vertically
const pillYs = [...svgEl.innerHTML.matchAll(/<rect x="\d+(?:\.\d+)?" y="(\d+(?:\.\d+)?)" width="148" height="18"/g)].map(m => Number(m[1]));
if (pillYs.length !== 5) throw new Error('Expected 5 trade pills (Entry, SL, TP1, TP2, TP3), got ' + pillYs.length);
pillYs.sort((a, b) => a - b);
for (let i = 1; i < pillYs.length; i++) {
  if (pillYs[i] - pillYs[i - 1] < 18) {
    throw new Error('Right-edge pills overlap at Y: ' + JSON.stringify(pillYs));
  }
}

// 3. Clean preset hides noisy extras without error
ctrl.applyIndicatorPreset('clean');
if (ctrl.indicatorSettings.orderbook_heatmap !== false || ctrl.indicatorSettings.smc_fvg !== false) {
  throw new Error('Clean preset should disable noisy overlays');
}
console.log(JSON.stringify({ fvgCount: fvgMatches.length, pillYs }));
"""
    proc = subprocess.run(["node", "-e", script], cwd=str(REPO_ROOT), capture_output=True, text=True, check=True)
    assert '"fvgCount":3' in proc.stdout


