/* ZYROX AI — accessible, dependency-free loading and state components. */
(function (root) {
  "use strict";

  const stateLabels = {
    IDLE: "Idle",
    QUEUED: "Queued",
    RUNNING: "Running",
    COMPLETED: "Completed",
    FAILED: "Failed",
    SKIPPED: "Skipped"
  };
  const stateLabelsKh = {
    IDLE: "រង់ចាំ",
    QUEUED: "កំពុងរង់ចាំជួរ",
    RUNNING: "កំពុងដំណើរការ",
    COMPLETED: "បានបញ្ចប់",
    FAILED: "បរាជ័យ",
    SKIPPED: "រំលង"
  };

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function mount(host, component) {
    if (!host || !component) return null;
    host.replaceChildren(component);
    return component;
  }

  function Spinner(label = "Loading") {
    const spinner = element("span", "zyrox-spinner");
    spinner.setAttribute("aria-hidden", "true");
    spinner.dataset.label = label;
    return spinner;
  }

  const APP_STARTUP_STAGES = [
    { id: "app", en: "Loading application workspace", kh: "កំពុងផ្ទុកកន្លែងធ្វើការកម្មវិធី", pct: 15 },
    { id: "auth", en: "Authenticating security session", kh: "កំពុងផ្ទៀងផ្ទាត់សម័យសុវត្ថិភាព", pct: 35 },
    { id: "profile", en: "Loading account profile & paper balance", kh: "កំពុងផ្ទុកប្រវត្តិរូប និងសមតុល្យ Paper", pct: 55 },
    { id: "market", en: "Connecting live market feeds & calendar", kh: "កំពុងតភ្ជាប់សេវាទិន្នន័យទីផ្សារផ្ទាល់", pct: 75 },
    { id: "workspace", en: "Initializing native financial chart engine", kh: "កំពុងដំណើរការម៉ាស៊ីនក្រាហ្វិកហិរញ្ញវត្ថុ", pct: 90 },
    { id: "ready", en: "Terminal Ready", kh: "ផ្ទាំងជួញដូររួចរាល់", pct: 100 }
  ];

  function FullScreenLoader(options = {}) {
    const isKh = options.language === "kh";
    const rootNode = element("div", "zyrox-fullscreen-loader");
    rootNode.setAttribute("role", "status");
    rootNode.setAttribute("aria-live", "polite");
    rootNode.setAttribute("aria-busy", "true");

    const brand = element("div", "zyrox-loader-brand");
    const logo = element("img", "zyrox-loader-logo");
    logo.src = options.logo || "assets/brand/zyrox-logo-loop.svg";
    logo.alt = "ZYROX AI";
    logo.onerror = function () {
      if (logo.src.indexOf("zyrox-logo-icon.svg") === -1) {
        logo.src = "assets/brand/zyrox-logo-icon.svg";
      }
    };
    brand.append(logo, element("span", "zyrox-loader-brand-name", "ZYROX AI"));

    const spinner = Spinner(options.status || (isKh ? "កំពុងរៀបចំកន្លែងធ្វើការ" : "Preparing your workspace"));
    const titleEl = element("h1", "zyrox-loader-title", options.title || (isKh ? "កំពុងរៀបចំកន្លែងធ្វើការ" : "Preparing your workspace"));
    const copyEl = element("p", "zyrox-loader-copy", options.status || (isKh ? "កំពុងតភ្ជាប់ទៅសេវាទីផ្សារផ្ទាល់…" : "Connecting to live services…"));

    rootNode.append(brand, spinner, titleEl, copyEl);

    // Percentage indicator
    const pctEl = element("div", "zyrox-loader-pct", "15%");
    rootNode.append(pctEl);

    // Progress Bar
    const progressTrack = element("div", "zyrox-progress-track");
    const progressFill = element("div", "zyrox-progress-fill");
    progressFill.style.width = "15%";
    progressTrack.append(progressFill);
    rootNode.append(progressTrack);

    // Staged list
    const stagesList = element("div", "zyrox-loader-stages");
    APP_STARTUP_STAGES.forEach((stage, idx) => {
      const item = element("div", `zyrox-loader-stage-item${idx === 0 ? " is-active" : ""}`);
      item.dataset.stageIndex = String(idx);
      const bullet = element("span", "zyrox-stage-bullet", String(idx + 1));
      const lbl = element("span", "zyrox-stage-label", isKh ? stage.kh : stage.en);
      item.append(bullet, lbl);
      stagesList.append(item);
    });
    rootNode.append(stagesList);

    const actionHost = element("div", "zyrox-loader-actions");
    actionHost.hidden = true;
    rootNode.append(actionHost);

    rootNode._status = copyEl;
    rootNode._actionHost = actionHost;
    rootNode._pctEl = pctEl;
    rootNode._progressFill = progressFill;
    rootNode._stagesList = stagesList;

    rootNode.setStage = function (stageIdx, customMsg) {
      const safeIdx = Math.max(0, Math.min(APP_STARTUP_STAGES.length - 1, Number(stageIdx) || 0));
      const targetStage = APP_STARTUP_STAGES[safeIdx];
      const pct = targetStage.pct;

      if (pctEl) pctEl.textContent = `${pct}%`;
      if (progressFill) progressFill.style.width = `${pct}%`;
      if (copyEl) copyEl.textContent = customMsg || (isKh ? targetStage.kh : targetStage.en);

      const items = stagesList.querySelectorAll(".zyrox-loader-stage-item");
      items.forEach((it, idx) => {
        const bullet = it.querySelector(".zyrox-stage-bullet");
        if (idx < safeIdx) {
          it.className = "zyrox-loader-stage-item is-done";
          if (bullet) bullet.textContent = "✓";
        } else if (idx === safeIdx) {
          it.className = "zyrox-loader-stage-item is-active";
          if (bullet) bullet.textContent = String(idx + 1);
        } else {
          it.className = "zyrox-loader-stage-item";
          if (bullet) bullet.textContent = String(idx + 1);
        }
      });
    };

    return rootNode;
  }

  function PageLoader(options = {}) {
    const box = element("div", "zyrox-page-loader");
    box.setAttribute("role", "status");
    box.setAttribute("aria-live", "polite");
    box.append(Spinner(options.label || "Loading page"));
    box.append(element("span", "zyrox-state-copy", options.label || "Loading page…"));
    return box;
  }

  function SectionLoader(options = {}) {
    const box = element("div", "zyrox-section-loader");
    box.setAttribute("role", "status");
    box.setAttribute("aria-live", "polite");
    box.append(Spinner(options.label || "Loading section"));
    box.append(element("span", "zyrox-state-copy", options.label || "Loading section…"));
    return box;
  }

  function SkeletonLoader(options = {}) {
    const lines = Math.max(1, Math.min(8, Number(options.lines) || 3));
    const box = element("div", `zyrox-skeleton ${options.className || ""}`.trim());
    box.setAttribute("aria-hidden", "true");
    for (let index = 0; index < lines; index += 1) {
      const line = element("span", "zyrox-skeleton-line");
      if (index === lines - 1) line.classList.add("zyrox-skeleton-line-short");
      box.append(line);
    }
    return box;
  }

  function ChartSkeleton(options = {}) {
    const chart = element("div", "zyrox-chart-skeleton");
    chart.setAttribute("aria-hidden", "true");
    const label = options.language === "kh" ? "កំពុងផ្ទុកទិន្នន័យទៀនដែលបានផ្ទៀងផ្ទាត់" : "Loading verified candles";
    chart.append(element("span", "zyrox-chart-skeleton-label", options.label || label));
    const candles = element("div", "zyrox-chart-skeleton-candles");
    const bars = [
      [10, 56, 8, 25, -9, true], [16, 46, 12, 33, -11, false],
      [22, 51, 10, 30, -10, true], [28, 39, 13, 39, -13, true],
      [34, 43, 9, 28, -9, false], [40, 32, 14, 42, -14, true],
      [46, 36, 10, 31, -10, false], [52, 26, 14, 44, -15, true],
      [58, 31, 9, 28, -9, true], [64, 20, 13, 41, -14, false],
      [70, 25, 10, 32, -11, true], [76, 15, 14, 43, -14, true],
      [82, 20, 9, 29, -9, false], [88, 10, 13, 40, -13, true]
    ];
    bars.forEach(([x, top, body, wick, wickTop, bullish]) => {
      const candle = element("span", `zyrox-chart-candle${bullish ? " is-up" : " is-down"}`);
      candle.style.left = `${x}%`;
      candle.style.top = `${top}%`;
      candle.style.height = `${body}%`;
      candle.style.setProperty("--wick-top", `${wickTop}px`);
      candle.style.setProperty("--wick-height", `${wick}px`);
      candles.append(candle);
    });
    chart.append(candles, element("span", "zyrox-chart-scan-line"));
    chart.append(element("span", "zyrox-chart-skeleton-axis zyrox-chart-skeleton-axis-y"));
    chart.append(element("span", "zyrox-chart-skeleton-axis zyrox-chart-skeleton-axis-x"));
    return chart;
  }

  function TableSkeleton(options = {}) {
    const rows = Math.max(1, Math.min(10, Number(options.rows) || 4));
    const columns = Math.max(1, Math.min(8, Number(options.columns) || 4));
    const table = element("div", "zyrox-table-skeleton");
    table.setAttribute("aria-hidden", "true");
    for (let rowIndex = 0; rowIndex < rows; rowIndex += 1) {
      const row = element("div", `zyrox-table-skeleton-row${rowIndex === 0 ? " is-header" : ""}`);
      row.style.gridTemplateColumns = `repeat(${columns}, minmax(0, 1fr))`;
      for (let columnIndex = 0; columnIndex < columns; columnIndex += 1) {
        row.append(element("span", "zyrox-skeleton-line"));
      }
      table.append(row);
    }
    return table;
  }

  function CardSkeleton(options = {}) {
    const card = element("div", "zyrox-card-skeleton");
    card.setAttribute("aria-hidden", "true");
    card.append(element("span", "zyrox-card-skeleton-mark"));
    card.append(SkeletonLoader({ lines: options.lines || 3 }));
    return card;
  }

  function ButtonLoader(button, options = {}) {
    if (!button) return { restore() { } };
    const original = {
      children: Array.from(button.childNodes).map(node => node.cloneNode(true)),
      disabled: button.disabled,
      ariaBusy: button.getAttribute("aria-busy")
    };
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    button.classList.add("is-busy");
    button.replaceChildren(Spinner(options.label || "Working"), element("span", "", options.label || "Working…"));
    let restored = false;
    return {
      restore() {
        if (restored) return;
        restored = true;
        button.replaceChildren(...original.children);
        button.disabled = original.disabled;
        button.classList.remove("is-busy");
        if (original.ariaBusy === null) button.removeAttribute("aria-busy");
        else button.setAttribute("aria-busy", original.ariaBusy);
      }
    };
  }

  function ProgressLoader(options = {}) {
    const wrap = element("div", "zyrox-progress-loader");
    const label = options.label || "In progress";
    wrap.setAttribute("role", "status");
    wrap.setAttribute("aria-live", "polite");
    wrap.append(Spinner(label), element("span", "zyrox-state-copy", label));
    if (Number.isFinite(options.value) && options.value >= 0 && options.value <= 100) {
      wrap.setAttribute("role", "progressbar");
      wrap.setAttribute("aria-valuemin", "0");
      wrap.setAttribute("aria-valuemax", "100");
      wrap.setAttribute("aria-valuenow", String(Math.round(options.value)));
      wrap.append(element("span", "zyrox-progress-track"));
      const fill = element("span", "zyrox-progress-fill");
      fill.style.width = `${Math.round(options.value)}%`;
      wrap.querySelector(".zyrox-progress-track").append(fill);
    }
    return wrap;
  }

  function displayTime(value) {
    if (!value) return "";
    const timestamp = new Date(value);
    return Number.isNaN(timestamp.getTime()) ? "" : timestamp.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  }

  function SignalRadar(options = {}) {
    const radar = element("span", "zyrox-signal-radar");
    radar.setAttribute("aria-hidden", "true");
    radar.append(element("span", "zyrox-radar-ring ring-outer"));
    radar.append(element("span", "zyrox-radar-ring ring-inner"));
    radar.append(element("span", "zyrox-radar-sweep"));
    radar.append(element("span", "zyrox-radar-ping"));
    const symbol = String(options.symbol || "AI").replace(/[^a-z0-9]/gi, "").slice(0, 5) || "AI";
    radar.append(element("span", "zyrox-radar-symbol", symbol));
    return radar;
  }

  function AIThinkingLoader(options = {}) {
    const panel = element("section", "zyrox-ai-thinking");
    panel.setAttribute("aria-live", "polite");
    panel.setAttribute("aria-busy", options.requestState === "RUNNING" ? "true" : "false");
    const heading = element("div", "zyrox-ai-thinking-heading");
    const titleGroup = element("div", "zyrox-ai-thinking-title-group");
    titleGroup.append(element("h3", "", options.title || "AI analysis activity"));
    titleGroup.append(element("p", "", options.task || "Live state reported by the analysis service."));
    const labels = options.language === "kh" ? stateLabelsKh : stateLabels;
    const overall = element("span", `zyrox-state-badge state-${String(options.requestState || "IDLE").toLowerCase()}`, labels[options.requestState] || labels.IDLE);
    if (options.radarSymbol) {
      const main = element("div", "zyrox-ai-thinking-main");
      main.append(SignalRadar({ symbol: options.radarSymbol }), titleGroup);
      heading.append(main, overall);
    } else {
      heading.append(titleGroup, overall);
    }
    panel.append(heading);

    const agents = Array.isArray(options.agents) ? options.agents : [];
    if (agents.length) {
      const grid = element("div", "zyrox-agent-state-grid");
      agents.forEach(agent => {
        const agentState = String(agent.execution_state || "IDLE").toUpperCase();
        const safeState = Object.prototype.hasOwnProperty.call(stateLabels, agentState) ? agentState : "IDLE";
        const card = element("article", `zyrox-agent-state state-${safeState.toLowerCase()}`);
        const row = element("div", "zyrox-agent-state-row");
        row.append(element("span", "zyrox-agent-state-name", agent.name || agent.agent_name || agent.agent_id || "Agent"));
        row.append(element("span", `zyrox-state-badge state-${safeState.toLowerCase()}`, labels[safeState]));
        card.append(row);
        const task = safeState === "RUNNING" || safeState === "QUEUED" ? agent.current_task : (agent.last_task || agent.current_task);
        if (task) card.append(element("p", "zyrox-agent-task", task));
        const time = safeState === "RUNNING" ? displayTime(agent.last_started_at) : displayTime(agent.last_completed_at);
        if (time) card.append(element("time", "zyrox-agent-time", `${safeState === "RUNNING" ? "Started" : "Updated"} ${time}`));
        if (safeState === "FAILED" && agent.last_error) card.append(element("p", "zyrox-agent-error", agent.last_error));
        grid.append(card);
      });
      panel.append(grid);
    } else {
      panel.append(element("p", "zyrox-ai-no-telemetry", options.emptyMessage || "Waiting for live agent telemetry from the server."));
    }

    if (options.notice) panel.append(element("p", "zyrox-ai-telemetry-note", options.notice));
    return panel;
  }

  function PaymentProcessingLoader(options = {}) {
    const box = element("div", "zyrox-payment-processing");
    box.setAttribute("role", "status");
    box.setAttribute("aria-live", "assertive");
    box.setAttribute("aria-busy", "true");
    box.append(Spinner("Verifying your payment"));
    box.append(element("strong", "", options.title || "Verifying your payment securely…"));
    box.append(element("p", "", options.detail || "The server will confirm the transaction before access changes."));
    return box;
  }

  function EmptyState(options = {}) {
    const box = element("div", "zyrox-empty-state");
    box.setAttribute("role", "status");
    box.append(element("span", "zyrox-empty-icon", options.icon || "◇"));
    box.append(element("strong", "", options.title || "Nothing to show yet"));
    if (options.message) box.append(element("p", "", options.message));
    return box;
  }

  function ErrorState(options = {}) {
    const box = element("div", "zyrox-error-state");
    box.setAttribute("role", "alert");
    box.append(element("strong", "", options.title || "This section could not be loaded"));
    if (options.message) box.append(element("p", "", options.message));
    if (typeof options.onRetry === "function") {
      const retry = element("button", "zyrox-retry-button");
      retry.type = "button";
      if (root.ZyroxIcons && typeof root.ZyroxIcons.setButtonState === "function") {
        root.ZyroxIcons.setButtonState(retry, "refresh", options.retryLabel || "Try again");
      } else {
        retry.textContent = options.retryLabel || "Try again";
      }
      retry.addEventListener("click", options.onRetry, { once: true });
      box.append(retry);
    }
    return box;
  }

  function beginStartup(options = {}) {
    let overlay = document.getElementById("zyrox-startup-loader");
    if (!overlay) return Promise.resolve();

    let renderedLoader;
    try {
      renderedLoader = FullScreenLoader(options);
      renderedLoader.id = overlay.id;
      overlay.replaceWith(renderedLoader);
      overlay = renderedLoader;
    } catch (e) {
      console.warn("Could not enhance startup loader, keeping base element:", e);
    }

    const timeoutMs = Math.max(1000, Number(options.timeoutMs) || 3500);
    let finished = false;
    let timeoutId;

    const dismiss = () => {
      if (finished) return;
      finished = true;
      clearTimeout(timeoutId);
      if (typeof root.dismissStartupLoader === "function") {
        root.dismissStartupLoader();
      }
      if (overlay) {
        overlay.setAttribute("aria-busy", "false");
        overlay.setAttribute("data-dismissed", "true");
        overlay.classList.add("is-dismissed");
        overlay.style.display = "none";
        window.setTimeout(() => {
          if (overlay && overlay.parentNode) overlay.parentNode.removeChild(overlay);
        }, 100);
      }
    };

    const showTimeout = () => {
      if (finished) return;
      dismiss();
    };

    timeoutId = window.setTimeout(showTimeout, timeoutMs);
    const tasks = Array.isArray(options.tasks) ? options.tasks : [];

    // Advance through the 6 stages dynamically as promises resolve
    if (renderedLoader && typeof renderedLoader.setStage === "function") {
      renderedLoader.setStage(1); // Stage 1: Authenticating session
      let settled = 0;
      tasks.forEach(t => {
        Promise.resolve(t).finally(() => {
          settled += 1;
          const nextStage = Math.min(4, 1 + settled);
          renderedLoader.setStage(nextStage);
        });
      });
    }

    return Promise.allSettled(tasks).then(() => {
      if (renderedLoader && typeof renderedLoader.setStage === "function") {
        renderedLoader.setStage(5, options.language === "kh" ? "ផ្ទាំងជួញដូររួចរាល់" : "Ready");
      }
      window.setTimeout(() => {
        if (!finished) dismiss();
      }, 350);
    }).catch(() => {
      dismiss();
    });
  }

  /* =========================================================================
     ZYROX TOAST NOTIFICATION ENGINE
     ========================================================================= */
  const ZyroxToast = (function () {
    let container = null;
    const MAX_TOASTS = 4;
    const recentToasts = new Map();
    const DEDUP_MS = 2000;

    function getContainer() {
      if (!container || !document.body.contains(container)) {
        container = document.getElementById("zyrox-toast-container");
        if (!container) {
          container = element("div");
          container.id = "zyrox-toast-container";
          container.setAttribute("role", "region");
          container.setAttribute("aria-label", "Notifications");
          container.setAttribute("aria-live", "polite");
          document.body.appendChild(container);
        }
      }
      return container;
    }

    function show(options = {}) {
      const type = options.type || "info";
      const title = options.title || (type.charAt(0).toUpperCase() + type.slice(1));
      const message = options.message || "";
      const durationMs = options.durationMs || (type === "error" ? 6000 : 4000);
      const symbol = options.symbol || "";
      const isGold = options.isGold || (String(symbol).toUpperCase().includes("XAU"));

      // Deduplication
      const dedupKey = `${type}:${title}:${message}`;
      const now = Date.now();
      if (recentToasts.has(dedupKey) && (now - recentToasts.get(dedupKey)) < DEDUP_MS) {
        return null;
      }
      recentToasts.set(dedupKey, now);

      const host = getContainer();

      // Enforce max 4 visible toasts
      while (host.children.length >= MAX_TOASTS) {
        dismissToast(host.firstElementChild);
      }

      const toast = element("div", `zyrox-toast is-${type}${isGold ? " is-gold" : ""}`);
      toast.setAttribute("role", type === "error" ? "alert" : "status");

      const iconMap = {
        success: "✓",
        error: "✕",
        warning: "⚠",
        info: "ℹ",
        signal: isGold ? "★" : "◆"
      };

      const icon = element("span", "zyrox-toast-icon", iconMap[type] || "ℹ");
      const content = element("div", "zyrox-toast-content");

      const titleEl = element("div", "zyrox-toast-title", title);
      if (symbol) {
        const badge = element("span", `zyrox-toast-sym-badge${isGold ? " is-gold" : ""}`, symbol);
        titleEl.appendChild(badge);
      }

      const msgEl = element("div", "zyrox-toast-message", message);
      content.appendChild(titleEl);
      content.appendChild(msgEl);

      const closeBtn = element("button", "zyrox-toast-close", "×");
      closeBtn.type = "button";
      closeBtn.setAttribute("aria-label", "Close notification");
      closeBtn.onclick = () => dismissToast(toast);

      const progress = element("div", "zyrox-toast-progress");
      progress.style.transition = `transform ${durationMs}ms linear`;

      toast.appendChild(icon);
      toast.appendChild(content);
      toast.appendChild(closeBtn);
      toast.appendChild(progress);
      host.appendChild(toast);

      requestAnimationFrame(() => {
        toast.classList.add("is-visible");
        progress.style.transform = "scaleX(0)";
      });

      let timerId;
      let remaining = durationMs;
      let start = Date.now();

      function startTimer() {
        start = Date.now();
        timerId = window.setTimeout(() => dismissToast(toast), remaining);
      }

      function pauseTimer() {
        window.clearTimeout(timerId);
        remaining -= (Date.now() - start);
      }

      toast.addEventListener("mouseenter", pauseTimer);
      toast.addEventListener("mouseleave", startTimer);

      startTimer();
      return toast;
    }

    function dismissToast(t) {
      if (!t || t.classList.contains("is-hiding")) return;
      t.classList.remove("is-visible");
      t.classList.add("is-hiding");
      window.setTimeout(() => {
        if (t.parentNode) t.parentNode.removeChild(t);
      }, 300);
    }

    return Object.freeze({
      show,
      success: (title, message, dur) => show({ type: "success", title, message, durationMs: dur }),
      error: (title, message, dur) => show({ type: "error", title, message, durationMs: dur }),
      warning: (title, message, dur) => show({ type: "warning", title, message, durationMs: dur }),
      info: (title, message, dur) => show({ type: "info", title, message, durationMs: dur }),
      signal: (sym, title, message, dur) => show({ type: "signal", symbol: sym, title, message, durationMs: dur, isGold: String(sym).includes("XAU") })
    });
  })();

  /* =========================================================================
     PIPELINE STAGE LOADER FOR SMART ANALYSIS & BEST SETUP
     ========================================================================= */
  const PIPELINE_STAGES = [
    { id: "candles", label: "Ingesting verified OHLCV market candles", labelKh: "កំពុងទាញយកទៀនតម្លៃដែលបានផ្ទៀងផ្ទាត់" },
    { id: "mtf", label: "Multi-Timeframe Trend & Momentum Matrix", labelKh: "កំពុងវិភាគទិសដៅ និងសន្ទុះពហុពេលវេលា" },
    { id: "smc", label: "SMC Order Blocks & Liquidity Mapping", labelKh: "កំពុងកំណត់ Order Block & សន្ទនីយភាព SMC" },
    { id: "risk", label: "Risk Gate & Volatility Spread Validation", labelKh: "កំពុងត្រួតពិនិត្យហានិភ័យ និង Spread" },
    { id: "consensus", label: "Multi-Agent Consensus & Plan Execution", labelKh: "កំពុងបង្កើតផែនការជួញដូរស្របតាមស្ថាប័ន" }
  ];

  function PipelineLoader(options = {}) {
    const isKh = options.language === "kh";
    const box = element("div", "zyrox-pipeline-loader");
    box.setAttribute("role", "status");
    box.setAttribute("aria-live", "polite");

    const header = element("div", "zyrox-pipeline-header");
    header.appendChild(Spinner(isKh ? "កំពុងវិភាគ..." : "Running AI Analysis..."));
    header.appendChild(element("strong", "", isKh ? "ដំណើរការវិភាគពហុភ្នាក់ងារ AI" : "Autonomous AI Analysis Pipeline"));
    box.appendChild(header);

    const list = element("div", "zyrox-loader-stages");
    const currentIdx = Math.max(0, Math.min(PIPELINE_STAGES.length - 1, Number(options.currentStage) || 0));

    PIPELINE_STAGES.forEach((stg, idx) => {
      const item = element("div", `zyrox-loader-stage-item${idx < currentIdx ? " is-done" : (idx === currentIdx ? " is-active" : "")}`);
      item.dataset.stageIndex = String(idx);
      const bullet = element("span", "zyrox-stage-bullet", idx < currentIdx ? "✓" : String(idx + 1));
      const lbl = element("span", "zyrox-stage-label", isKh ? stg.labelKh : stg.label);
      item.appendChild(bullet);
      item.appendChild(lbl);
      list.appendChild(item);
    });

    box.appendChild(list);

    box.updateStage = function (stageIdx) {
      const items = list.querySelectorAll(".zyrox-loader-stage-item");
      items.forEach((it, idx) => {
        const bullet = it.querySelector(".zyrox-stage-bullet");
        if (idx < stageIdx) {
          it.className = "zyrox-loader-stage-item is-done";
          if (bullet) bullet.textContent = "✓";
        } else if (idx === stageIdx) {
          it.className = "zyrox-loader-stage-item is-active";
          if (bullet) bullet.textContent = String(idx + 1);
        } else {
          it.className = "zyrox-loader-stage-item";
          if (bullet) bullet.textContent = String(idx + 1);
        }
      });
    };

    return box;
  }

  function _dlgIsKh(lang) {
    if (lang === 'kh' || lang === 'km') return true;
    if (lang === 'en') return false;
    try {
      const saved = (localStorage.getItem('zyrox_lang') || localStorage.getItem('zyrox_language') || document.documentElement.lang || '').toLowerCase();
      return saved === 'kh' || saved === 'km';
    } catch (_) {
      return false;
    }
  }

  function _dlgEsc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function _dlgIcon(name, size) {
    const px = size || 18;
    if (root.ZyroxIcons && typeof root.ZyroxIcons.html === 'function') {
      return root.ZyroxIcons.html(name, { size: px });
    }
    if (name === 'alert-triangle' || name === 'shield-alert') {
      return '<svg class="zyrox-ico" width="' + px + '" height="' + px + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>';
    }
    if (name === 'x' || name === 'close') {
      return '<svg class="zyrox-ico" width="' + px + '" height="' + px + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';
    }
    if (name === 'check') {
      return '<svg class="zyrox-ico" width="' + px + '" height="' + px + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>';
    }
    return '<svg class="zyrox-ico" width="' + px + '" height="' + px + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>';
  }

  function _ensureDialogStyles() {
    if (document.getElementById('zyrox-uikit-dialog-styles')) return;
    const style = document.createElement('style');
    style.id = 'zyrox-uikit-dialog-styles';
    const hasMainCss = !!document.querySelector('link[href*="styles.css"]');
    let css = [
      '.zyrox-dialog-backdrop{position:fixed;inset:0;z-index:100500;display:flex;align-items:center;justify-content:center;padding:18px;background:rgba(4,9,7,0.78);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);opacity:0;transition:opacity .18s ease;}',
      '.zyrox-dialog-backdrop.is-open{opacity:1;}',
      '.zyrox-dialog-card{width:100%;max-width:460px;background:linear-gradient(165deg,rgba(16,27,22,0.97),rgba(10,17,14,0.98));border:1px solid rgba(36,72,56,0.95);border-radius:16px;box-shadow:0 24px 64px rgba(0,0,0,0.65),0 0 0 1px rgba(0,217,154,0.08) inset;color:#EAFFF5;font-family:"Plus Jakarta Sans","Kantumruy Pro",system-ui,sans-serif;overflow:hidden;transform:translateY(10px) scale(0.98);transition:transform .2s cubic-bezier(.16,1,.3,1);}',
      '.zyrox-dialog-backdrop.is-open .zyrox-dialog-card{transform:translateY(0) scale(1);}',
      '.zyrox-dialog-card.is-danger{border-color:rgba(244,63,94,0.45);box-shadow:0 24px 64px rgba(0,0,0,0.68),0 0 0 1px rgba(244,63,94,0.12) inset;}',
      '.zyrox-dialog-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;padding:18px 20px 12px;border-bottom:1px solid rgba(255,255,255,0.07);}',
      '.zyrox-dialog-title-wrap{display:flex;align-items:center;gap:10px;min-width:0;}',
      '.zyrox-dialog-badge{width:34px;height:34px;border-radius:10px;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;background:rgba(0,217,154,0.14);color:#00D99A;border:1px solid rgba(0,217,154,0.3);}',
      '.zyrox-dialog-card.is-danger .zyrox-dialog-badge{background:rgba(244,63,94,0.14);color:#FB7185;border-color:rgba(244,63,94,0.34);}',
      '.zyrox-dialog-card.is-gold .zyrox-dialog-badge{background:rgba(245,158,11,0.14);color:#FBBF24;border-color:rgba(245,158,11,0.34);}',
      '.zyrox-dialog-title{margin:0;font-size:15px;font-weight:700;line-height:1.35;color:#F0FFF8;}',
      '.zyrox-dialog-close{background:transparent;border:1px solid transparent;color:#87A99A;width:30px;height:30px;border-radius:8px;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;transition:background .15s,color .15s;}',
      '.zyrox-dialog-close:hover{background:rgba(255,255,255,0.06);color:#EAFFF5;}',
      '.zyrox-dialog-body{padding:16px 20px 8px;display:flex;flex-direction:column;gap:12px;max-height:70vh;overflow-y:auto;}',
      '.zyrox-dialog-msg{margin:0;font-size:13.5px;line-height:1.6;color:#B8D4C7;white-space:pre-line;word-break:break-word;}',
      '.zyrox-dialog-field{display:flex;flex-direction:column;gap:6px;}',
      '.zyrox-dialog-label{font-size:12px;font-weight:600;color:#9FC4B3;letter-spacing:.02em;}',
      '.zyrox-dialog-hint{font-size:11px;color:#789889;}',
      '.zyrox-dialog-input,.zyrox-dialog-select,.zyrox-dialog-textarea{width:100%;box-sizing:border-box;background:#08100D;border:1px solid rgba(40,76,60,0.95);border-radius:10px;padding:10px 12px;color:#EAFFF5;font-size:13.5px;font-family:inherit;outline:none;transition:border-color .15s,box-shadow .15s;}',
      '.zyrox-dialog-textarea{min-height:84px;resize:vertical;font-family:"JetBrains Mono",monospace;font-size:12.5px;}',
      '.zyrox-dialog-input:focus,.zyrox-dialog-select:focus,.zyrox-dialog-textarea:focus{border-color:#00D99A;box-shadow:0 0 0 3px rgba(0,217,154,0.14);}',
      '.zyrox-dialog-check-row{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid rgba(40,76,60,0.6);cursor:pointer;font-size:13px;color:#CFE7DC;}',
      '.zyrox-dialog-check-row input{accent-color:#00D99A;width:16px;height:16px;margin:0;cursor:pointer;}',
      '.zyrox-dialog-error{font-size:12px;color:#FB7185;background:rgba(244,63,94,0.1);border:1px solid rgba(244,63,94,0.28);border-radius:8px;padding:8px 10px;display:none;}',
      '.zyrox-dialog-error.is-visible{display:block;}',
      '.zyrox-dialog-actions{display:flex;justify-content:flex-end;flex-wrap:wrap;gap:10px;padding:14px 20px 18px;}',
      '.zyrox-dialog-btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;padding:9px 16px;border-radius:10px;font-size:13px;font-weight:700;font-family:inherit;cursor:pointer;border:1px solid transparent;transition:transform .12s ease,background .15s ease,border-color .15s ease;}',
      '.zyrox-dialog-btn:active{transform:scale(0.98);}',
      '.zyrox-dialog-btn-ghost{background:rgba(255,255,255,0.04);border-color:rgba(255,255,255,0.12);color:#B8D4C7;}',
      '.zyrox-dialog-btn-ghost:hover{background:rgba(255,255,255,0.09);color:#FFFFFF;}',
      '.zyrox-dialog-btn-primary{background:linear-gradient(135deg,#00D99A,#10B981);color:#04120C;border-color:rgba(0,217,154,0.4);}',
      '.zyrox-dialog-btn-primary:hover{filter:brightness(1.06);}',
      '.zyrox-dialog-btn-danger{background:linear-gradient(135deg,#F43F5E,#E11D48);color:#FFFFFF;border-color:rgba(244,63,94,0.5);}',
      '.zyrox-dialog-btn-danger:hover{filter:brightness(1.06);}'
    ].join('\n');

    if (!hasMainCss) {
      css += '\n' + [
        '#zyrox-toast-container{position:fixed;top:20px;right:20px;z-index:100600;display:flex;flex-direction:column;gap:10px;max-width:420px;width:calc(100vw - 40px);pointer-events:none;}',
        '.zyrox-toast{pointer-events:auto;background:rgba(16,22,27,0.95);-webkit-backdrop-filter:blur(16px);backdrop-filter:blur(16px);border:1px solid rgba(36,64,52,0.9);border-left:4px solid #00D99A;border-radius:12px;padding:12px 14px;box-shadow:0 16px 36px rgba(0,0,0,0.48);display:flex;align-items:flex-start;gap:12px;transform:translateX(110%);opacity:0;transition:transform .28s cubic-bezier(.16,1,.3,1),opacity .28s ease;position:relative;overflow:hidden;color:#EAFFF5;font-family:"Plus Jakarta Sans","Kantumruy Pro",sans-serif;}',
        '.zyrox-toast.is-visible{transform:translateX(0);opacity:1;}',
        '.zyrox-toast.is-hiding{transform:translateX(120%);opacity:0;}',
        '.zyrox-toast.is-success{border-left-color:#10B981;}',
        '.zyrox-toast.is-error{border-left-color:#F43F5E;}',
        '.zyrox-toast.is-warning{border-left-color:#F59E0B;}',
        '.zyrox-toast.is-info{border-left-color:#38BDF8;}',
        '.zyrox-toast-icon{font-size:18px;line-height:1;flex-shrink:0;margin-top:2px;display:inline-flex;align-items:center;}',
        '.zyrox-toast-content{flex:1;min-width:0;}',
        '.zyrox-toast-title{font-size:13px;font-weight:700;color:#F0FFF8;margin-bottom:2px;display:flex;align-items:center;gap:6px;}',
        '.zyrox-toast-message{font-size:12px;color:#A5C4B6;line-height:1.45;word-break:break-word;}',
        '.zyrox-toast-close{background:none;border:none;color:#87A99A;cursor:pointer;padding:0 4px;font-size:16px;line-height:1;}',
        '.zyrox-toast-close:hover{color:#FFFFFF;}',
        '.zyrox-toast-progress{position:absolute;bottom:0;left:0;height:2px;background:rgba(255,255,255,0.2);width:100%;transform-origin:left;}'
      ].join('\n');
    }
    style.textContent = css;
    document.head.appendChild(style);
  }

  function confirmDialog(options) {
    const opts = typeof options === 'string' ? { message: options } : (options || {});
    _ensureDialogStyles();
    const kh = _dlgIsKh(opts.language);
    const danger = !!opts.danger;
    const toneClass = danger ? ' is-danger' : (opts.tone === 'gold' ? ' is-gold' : '');
    const title = opts.title || (danger ? (kh ? 'បញ្ជាក់សកម្មភាពសំខាន់' : 'Confirm Action') : (kh ? 'សូមបញ្ជាក់' : 'Confirmation'));
    const confirmLabel = opts.confirmLabel || (kh ? 'បញ្ជាក់' : 'Confirm');
    const cancelLabel = opts.cancelLabel || (kh ? 'បោះបង់' : 'Cancel');
    const iconName = opts.icon || (danger ? 'alert-triangle' : 'shield');
    const prevFocus = document.activeElement;

    return new Promise((resolve) => {
      const backdrop = document.createElement('div');
      backdrop.className = 'zyrox-dialog-backdrop';
      backdrop.setAttribute('role', 'dialog');
      backdrop.setAttribute('aria-modal', 'true');
      backdrop.innerHTML =
        '<div class="zyrox-dialog-card' + toneClass + '">' +
          '<div class="zyrox-dialog-head">' +
            '<div class="zyrox-dialog-title-wrap">' +
              '<span class="zyrox-dialog-badge">' + _dlgIcon(iconName, 17) + '</span>' +
              '<h3 class="zyrox-dialog-title">' + _dlgEsc(title) + '</h3>' +
            '</div>' +
            '<button type="button" class="zyrox-dialog-close" aria-label="Close">' + _dlgIcon('x', 15) + '</button>' +
          '</div>' +
          '<div class="zyrox-dialog-body">' +
            '<p class="zyrox-dialog-msg">' + _dlgEsc(opts.message || '') + '</p>' +
          '</div>' +
          '<div class="zyrox-dialog-actions">' +
            '<button type="button" class="zyrox-dialog-btn zyrox-dialog-btn-ghost" data-dlg-cancel>' + _dlgEsc(cancelLabel) + '</button>' +
            '<button type="button" class="zyrox-dialog-btn ' + (danger ? 'zyrox-dialog-btn-danger' : 'zyrox-dialog-btn-primary') + '" data-dlg-ok>' +
              _dlgIcon(danger ? 'alert-triangle' : 'check', 14) + '<span>' + _dlgEsc(confirmLabel) + '</span>' +
            '</button>' +
          '</div>' +
        '</div>';

      let settled = false;
      function finish(result) {
        if (settled) return;
        settled = true;
        document.removeEventListener('keydown', onKey, true);
        backdrop.classList.remove('is-open');
        setTimeout(() => backdrop.remove(), 170);
        try { if (prevFocus && typeof prevFocus.focus === 'function') prevFocus.focus(); } catch (_) {}
        resolve(result);
      }
      function onKey(e) {
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); finish(false); }
        else if (e.key === 'Enter' && backdrop.contains(document.activeElement) && !document.activeElement.hasAttribute('data-dlg-cancel')) {
          e.preventDefault(); e.stopPropagation(); finish(true);
        }
      }

      backdrop.querySelector('[data-dlg-ok]').addEventListener('click', () => finish(true));
      backdrop.querySelector('[data-dlg-cancel]').addEventListener('click', () => finish(false));
      backdrop.querySelector('.zyrox-dialog-close').addEventListener('click', () => finish(false));
      backdrop.addEventListener('click', (e) => { if (e.target === backdrop) finish(false); });
      document.addEventListener('keydown', onKey, true);
      document.body.appendChild(backdrop);
      requestAnimationFrame(() => {
        backdrop.classList.add('is-open');
        const focusEl = danger ? backdrop.querySelector('[data-dlg-cancel]') : backdrop.querySelector('[data-dlg-ok]');
        if (focusEl) focusEl.focus();
      });
    });
  }

  function promptForm(options) {
    const opts = options || {};
    _ensureDialogStyles();
    const kh = _dlgIsKh(opts.language);
    const title = opts.title || (kh ? 'បញ្ចូលព័ត៌មាន' : 'Enter Details');
    const submitLabel = opts.submitLabel || (kh ? 'បញ្ជាក់' : 'Submit');
    const cancelLabel = opts.cancelLabel || (kh ? 'បោះបង់' : 'Cancel');
    const iconName = opts.icon || 'sliders';
    const danger = !!opts.danger;
    const toneClass = danger ? ' is-danger' : '';
    const fields = Array.isArray(opts.fields) && opts.fields.length ? opts.fields : [{
      name: opts.name || 'value',
      label: opts.label || '',
      type: opts.type || 'text',
      defaultValue: opts.defaultValue != null ? opts.defaultValue : '',
      placeholder: opts.placeholder || '',
      required: opts.required !== false,
      readonly: !!opts.readonly,
      selectAll: !!opts.selectAll,
      hint: opts.hint || '',
      minLength: opts.minLength,
      min: opts.min,
      max: opts.max,
      step: opts.step,
      options: opts.options
    }];
    const prevFocus = document.activeElement;

    const fieldsHtml = fields.map((f, idx) => {
      const id = 'zyrox-dlg-f-' + idx + '-' + Date.now();
      const labelHtml = f.label ? '<label class="zyrox-dialog-label" for="' + id + '">' + _dlgEsc(f.label) + (f.required ? ' *' : '') + '</label>' : '';
      const hintHtml = f.hint ? '<div class="zyrox-dialog-hint">' + _dlgEsc(f.hint) + '</div>' : '';
      if (f.type === 'checkbox') {
        const checked = f.defaultValue ? ' checked' : '';
        return '<label class="zyrox-dialog-check-row"><input id="' + id + '" type="checkbox" data-field-name="' + _dlgEsc(f.name) + '"' + checked + '><span>' + _dlgEsc(f.label || f.name) + '</span></label>' + hintHtml;
      }
      if (f.type === 'select') {
        const optHtml = (f.options || []).map((o) => {
          const val = typeof o === 'object' ? o.value : o;
          const lbl = typeof o === 'object' ? o.label : o;
          const sel = String(val) === String(f.defaultValue != null ? f.defaultValue : '') ? ' selected' : '';
          return '<option value="' + _dlgEsc(val) + '"' + sel + '>' + _dlgEsc(lbl) + '</option>';
        }).join('');
        return '<div class="zyrox-dialog-field">' + labelHtml + '<select id="' + id + '" class="zyrox-dialog-select" data-field-name="' + _dlgEsc(f.name) + '">' + optHtml + '</select>' + hintHtml + '</div>';
      }
      if (f.type === 'textarea') {
        return '<div class="zyrox-dialog-field">' + labelHtml + '<textarea id="' + id + '" class="zyrox-dialog-textarea" data-field-name="' + _dlgEsc(f.name) + '" placeholder="' + _dlgEsc(f.placeholder || '') + '"' + (f.readonly ? ' readonly' : '') + '>' + _dlgEsc(f.defaultValue != null ? f.defaultValue : '') + '</textarea>' + hintHtml + '</div>';
      }
      const attrs = [
        'id="' + id + '"',
        'class="zyrox-dialog-input"',
        'type="' + _dlgEsc(f.type || 'text') + '"',
        'data-field-name="' + _dlgEsc(f.name) + '"',
        'value="' + _dlgEsc(f.defaultValue != null ? f.defaultValue : '') + '"',
        f.placeholder ? 'placeholder="' + _dlgEsc(f.placeholder) + '"' : '',
        f.readonly ? 'readonly' : '',
        f.min != null ? 'min="' + _dlgEsc(f.min) + '"' : '',
        f.max != null ? 'max="' + _dlgEsc(f.max) + '"' : '',
        f.step != null ? 'step="' + _dlgEsc(f.step) + '"' : '',
        f.minLength != null ? 'minlength="' + _dlgEsc(f.minLength) + '"' : ''
      ].filter(Boolean).join(' ');
      return '<div class="zyrox-dialog-field">' + labelHtml + '<input ' + attrs + '>' + hintHtml + '</div>';
    }).join('');

    return new Promise((resolve) => {
      const backdrop = document.createElement('div');
      backdrop.className = 'zyrox-dialog-backdrop';
      backdrop.setAttribute('role', 'dialog');
      backdrop.setAttribute('aria-modal', 'true');
      backdrop.innerHTML =
        '<div class="zyrox-dialog-card' + toneClass + '">' +
          '<div class="zyrox-dialog-head">' +
            '<div class="zyrox-dialog-title-wrap">' +
              '<span class="zyrox-dialog-badge">' + _dlgIcon(iconName, 17) + '</span>' +
              '<h3 class="zyrox-dialog-title">' + _dlgEsc(title) + '</h3>' +
            '</div>' +
            '<button type="button" class="zyrox-dialog-close" aria-label="Close">' + _dlgIcon('x', 15) + '</button>' +
          '</div>' +
          '<form class="zyrox-dialog-form" novalidate>' +
            '<div class="zyrox-dialog-body">' +
              (opts.subtitle ? '<p class="zyrox-dialog-msg">' + _dlgEsc(opts.subtitle) + '</p>' : '') +
              fieldsHtml +
              '<div class="zyrox-dialog-error" data-dlg-error></div>' +
            '</div>' +
            '<div class="zyrox-dialog-actions">' +
              (opts.hideCancel ? '' : '<button type="button" class="zyrox-dialog-btn zyrox-dialog-btn-ghost" data-dlg-cancel>' + _dlgEsc(cancelLabel) + '</button>') +
              '<button type="submit" class="zyrox-dialog-btn ' + (danger ? 'zyrox-dialog-btn-danger' : 'zyrox-dialog-btn-primary') + '">' +
                _dlgIcon('check', 14) + '<span>' + _dlgEsc(submitLabel) + '</span>' +
              '</button>' +
            '</div>' +
          '</form>' +
        '</div>';

      const errEl = backdrop.querySelector('[data-dlg-error]');
      let settled = false;
      function finish(result) {
        if (settled) return;
        settled = true;
        document.removeEventListener('keydown', onKey, true);
        backdrop.classList.remove('is-open');
        setTimeout(() => backdrop.remove(), 170);
        try { if (prevFocus && typeof prevFocus.focus === 'function') prevFocus.focus(); } catch (_) {}
        resolve(result);
      }
      function onKey(e) {
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); finish(null); }
      }

      backdrop.querySelector('.zyrox-dialog-form').addEventListener('submit', (e) => {
        e.preventDefault();
        errEl.classList.remove('is-visible');
        errEl.textContent = '';
        const values = {};
        for (const f of fields) {
          const el = backdrop.querySelector('[data-field-name="' + f.name + '"]');
          if (!el) continue;
          if (f.type === 'checkbox') {
            values[f.name] = !!el.checked;
            continue;
          }
          const raw = el.value;
          const trimmed = f.trim === false ? raw : String(raw || '').trim();
          if (f.required && !trimmed) {
            errEl.textContent = (f.label || f.name) + (kh ? ' មិនអាចទទេបានទេ។' : ' is required.');
            errEl.classList.add('is-visible');
            el.focus();
            return;
          }
          if (f.minLength && trimmed.length < f.minLength) {
            errEl.textContent = (f.label || f.name) + (kh ? (' ត្រូវមានយ៉ាងតិច ' + f.minLength + ' តួអក្សរ។') : (' must be at least ' + f.minLength + ' characters.'));
            errEl.classList.add('is-visible');
            el.focus();
            return;
          }
          if (f.type === 'number' && trimmed !== '') {
            const num = Number(trimmed);
            if (isNaN(num) || (f.min != null && num < f.min) || (f.max != null && num > f.max)) {
              errEl.textContent = kh ? 'តម្លៃលេខមិនត្រឹមត្រូវ។' : 'Please enter a valid number within range.';
              errEl.classList.add('is-visible');
              el.focus();
              return;
            }
            values[f.name] = num;
          } else {
            values[f.name] = trimmed;
          }
        }
        if (typeof opts.validate === 'function') {
          const vErr = opts.validate(values);
          if (vErr) {
            errEl.textContent = vErr;
            errEl.classList.add('is-visible');
            return;
          }
        }
        finish(values);
      });

      const cancelBtn = backdrop.querySelector('[data-dlg-cancel]');
      if (cancelBtn) cancelBtn.addEventListener('click', () => finish(null));
      backdrop.querySelector('.zyrox-dialog-close').addEventListener('click', () => finish(null));
      backdrop.addEventListener('click', (e) => { if (e.target === backdrop) finish(null); });
      document.addEventListener('keydown', onKey, true);
      document.body.appendChild(backdrop);
      requestAnimationFrame(() => {
        backdrop.classList.add('is-open');
        const firstInput = backdrop.querySelector('input:not([type="checkbox"]), select, textarea');
        if (firstInput) {
          firstInput.focus();
          if (fields[0] && fields[0].selectAll && typeof firstInput.select === 'function') {
            firstInput.select();
          }
        }
      });
    });
  }

  function copyDialog(title, text, language) {
    const kh = _dlgIsKh(language);
    return promptForm({
      title: title || (kh ? 'ចម្លងទិន្នន័យ' : 'Copy Text'),
      subtitle: kh ? 'សូមចម្លងអត្ថបទខាងក្រោមដោយដៃ (Ctrl+C / Cmd+C)៖' : 'Copy the value below manually (Ctrl+C / Cmd+C):',
      icon: 'copy',
      submitLabel: kh ? 'បិទ' : 'Done',
      hideCancel: true,
      language,
      fields: [{
        name: 'text',
        label: '',
        type: 'textarea',
        defaultValue: text || '',
        readonly: true,
        required: false,
        selectAll: true
      }]
    });
  }

  root.ZyroxToast = ZyroxToast;

  root.ZyroxUI = Object.freeze({
    mount, Spinner, FullScreenLoader, PageLoader, SectionLoader, SkeletonLoader,
    ChartSkeleton, TableSkeleton, CardSkeleton, ButtonLoader, AIThinkingLoader,
    PaymentProcessingLoader, ProgressLoader, SignalRadar, EmptyState, ErrorState,
    PipelineLoader, ZyroxToast, beginStartup,
    confirm: confirmDialog, promptForm, copyDialog
  });
})(window);
