const money = new Intl.NumberFormat("pl-PL", {
  style: "currency",
  currency: "PLN",
  maximumFractionDigits: 2,
});

const number = new Intl.NumberFormat("pl-PL", {
  maximumFractionDigits: 2,
});

let currentState = null;
let currentReport = null;
let activeHistoryFilter = "all";
let lastRefreshAt = null;

const $ = (id) => document.getElementById(id);
const safe = (value, fallback = "-") => (value === null || value === undefined || value === "" ? fallback : value);
const pct = (value) => (value === null || value === undefined ? "-" : `${(value * 100).toFixed(1)}%`);
const asMoney = (value) => money.format(Number(value || 0));
const cssClassForDelta = (value) => (Number(value || 0) >= 0 ? "pos" : "neg");
const shortId = (value) => (value ? String(value).slice(0, 8) : "-");
const ACTION_LABELS = {
  buy: "KUPNO",
  sell: "SPRZEDAŻ",
  no_trade: "BRAK TRANSAKCJI",
};
const STATUS_LABELS = {
  approved: "zatwierdzone",
  rejected: "odrzucone",
  filled: "wypełnione",
  no_trade: "brak transakcji",
  risk_rejected: "odrzucone przez ryzyko",
  shadow_no_execution: "shadow bez egzekucji",
  market_data_unavailable_no_trade: "brak danych rynku",
  running: "aktywny",
  waiting: "czeka",
  stale: "zatrzymany",
  idle: "bezczynny",
  failed: "błąd",
  ok: "ok",
  warning: "uwaga",
  review: "przegląd",
};
const DIRECTION_LABELS = {
  neutral: "neutralnie",
  bullish: "wzrostowo",
  bearish: "spadkowo",
  positive: "pozytywnie",
  negative: "negatywnie",
};
const TAG_LABELS = {
  benchmark_underperformance: "słabiej od benchmarku",
  filled: "wypełnione",
  negative_unrealized: "ujemny niezrealizowany PnL",
  risk_rejected: "odrzucone przez ryzyko",
  no_trade: "brak transakcji",
};
const AGENT_LABELS = {
  market: "Rynek",
  quant: "Quant",
  research: "Research",
  trader: "Trader",
  risk: "Ryzyko",
  executor: "Egzekutor",
  auditor: "Audytor",
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("pl-PL", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) return "-";
  const safeSeconds = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(safeSeconds / 60);
  const rest = safeSeconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
}

function nextCycleRemainingSeconds(state) {
  const runner = state?.runner;
  if (!runner || runner.status !== "running" || !runner.heartbeat_at || !runner.interval_seconds) return null;
  const heartbeat = new Date(runner.heartbeat_at).getTime();
  if (Number.isNaN(heartbeat)) return null;
  return heartbeat + Number(runner.interval_seconds) * 1000 - Date.now();
}

function renderRunnerStatus(state) {
  const runner = state?.runner;
  if (!runner) {
    $("runner-state").textContent = "brak";
    $("next-cycle").textContent = "-";
    return;
  }
  $("runner-state").textContent = `${labelStatus(runner.status)} ${runner.cycles_completed ?? 0}/${runner.cycles_target ?? "-"}`;
  const remaining = nextCycleRemainingSeconds(state);
  $("next-cycle").textContent = runner.status === "running" || runner.status === "waiting" ? formatDuration((remaining ?? 0) / 1000) : labelStatus(runner.status);
}

async function fetchJson(url, options = {}) {
  const headers = options.headers || {};
  const adminToken = localStorage.getItem("AI_CAPITAL_ADMIN_TOKEN");
  if (adminToken) headers["X-Admin-Token"] = adminToken;
  const response = await fetch(url, { ...options, headers });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

function badgeClass(kind) {
  return `badge ${kind || "neutral"}`;
}

function labelAction(action) {
  return ACTION_LABELS[action] || String(action || "-").replaceAll("_", " ").toUpperCase();
}

function labelStatus(status) {
  return STATUS_LABELS[status] || String(status || "-").replaceAll("_", " ");
}

function labelDirection(direction) {
  return DIRECTION_LABELS[direction] || String(direction || "neutral").replaceAll("_", " ");
}

function labelTag(tag) {
  return TAG_LABELS[tag] || String(tag || "").replaceAll("_", " ");
}

function translateText(value) {
  let text = String(value || "");
  const replacements = [
    ["No thesis captured.", "Brak zapisanej tezy."],
    ["No reason captured.", "Brak zapisanego powodu."],
    ["No cycle yet", "Brak cyklu"],
    ["Risk Manager rejected the proposal.", "Risk Manager odrzucił propozycję."],
    ["Proposal passed deterministic risk checks.", "Propozycja przeszła deterministyczne kontrole ryzyka."],
    ["No trade proposal; execution not required.", "Brak propozycji transakcji; egzekucja nie jest wymagana."],
    ["Paper trade filled:", "Transakcja paper wypełniona:"],
    ["Check whether entry price was hurt by spread/slippage or weak confirmation.", "Sprawdź, czy cena wejścia ucierpiała przez spread, slippage albo słabe potwierdzenie."],
    ["Track whether drawdown is caused by entry timing or excessive position size.", "Sprawdź, czy drawdown wynika z timingu wejścia albo zbyt dużej pozycji."],
    ["Agent underperformed benchmarks:", "Agent był słabszy od benchmarków:"],
    ["shows positive momentum with acceptable volatility using read-only market data.", "pokazuje pozytywny momentum przy akceptowalnej zmienności na danych tylko do odczytu."],
    ["using read-only market data.", "na danych tylko do odczytu."],
    ["Market data unavailable:", "Dane rynkowe niedostępne:"],
    ["Trade cooldown is active.", "Cooldown po transakcji jest aktywny."],
    ["No filled trades; verify whether signals are too strict or market data is unavailable.", "Brak wypełnionych transakcji; sprawdź, czy sygnały są zbyt restrykcyjne albo dane rynkowe są niedostępne."],
    ["No cycles were executed.", "Nie wykonano żadnych cykli."],
  ];
  replacements.forEach(([from, to]) => {
    text = text.replaceAll(from, to);
  });
  return text;
}

function renderState(state) {
  currentState = state;
  const portfolio = state.portfolio || {};
  const cycles = state.cycles || [];
  const latest = state.latest_cycle || cycles[cycles.length - 1] || null;
  const realized = Number(portfolio.realized_pnl_pln || 0);
  const unrealized = Number(portfolio.unrealized_pnl_pln || 0);
  const totalPnl = realized + unrealized;

  $("mode-badge").textContent = `TRYB ${String(state.mode || "paper").toUpperCase()}`;
  $("data-provider").textContent = safe(state.market_data_provider).toUpperCase();
  $("last-cycle").textContent = latest ? formatTime(latest.cycle?.finished_at || latest.cycle?.started_at) : "Brak cykli";
  $("audit-state").textContent = state.audit_ok ? "Łańcuch zweryfikowany" : "Problem audytu";
  renderRunnerStatus(state);

  const systemHealthy = state.audit_ok && (!state.runner || !["failed", "stale"].includes(state.runner.status));
  $("system-status").textContent = systemHealthy ? "Działa" : "Wymaga uwagi";
  $("system-status").className = badgeClass(systemHealthy ? "ok" : "warn");

  $("portfolio-value").textContent = asMoney(portfolio.total_value_pln);
  $("paper-balance").textContent = `Gotówka paper ${asMoney(portfolio.cash_pln)}`;
  $("daily-pnl").textContent = asMoney(totalPnl);
  $("daily-pnl").className = cssClassForDelta(totalPnl);
  $("total-pnl").textContent = asMoney(totalPnl);
  $("total-pnl").className = cssClassForDelta(totalPnl);
  $("drawdown").textContent = asMoney(portfolio.max_drawdown_pln);

  renderTopKpisFromReport(currentReport, state);
  renderRisk(state);
  renderLatest(latest);
  renderCharts(state);
  renderBenchmarks(state.benchmarks, state.benchmark_deltas);
  renderAgents(state);
  renderPositions(state.positions || []);
  renderHistory(cycles);
  renderResearch(state.latest_research, state.public_web_research_enabled, latest);
  renderTraderIntel(state.trader_intel);
  renderResearchPrediction(state.research_prediction);
  renderDataQuality(state.data_quality || latest?.data_quality || null);
  renderOpportunities(state.opportunities);
  renderAlerts(state.persistent_alerts || state.alerts || []);
  renderLearningJournal(state.learning_notes || cycles.map((cycle) => cycle.learning_note).filter(Boolean));
  renderReadiness(currentReport, state);
}

function renderTopKpisFromReport(report, state) {
  const metrics = report?.metrics || {};
  const cycles = state.cycles || [];
  const filled = cycles.filter((cycle) => cycle.execution_status === "filled");
  const winners = filled.filter((cycle) => Number(cycle.portfolio?.realized_pnl_pln || 0) + Number(cycle.portfolio?.unrealized_pnl_pln || 0) >= 0);
  const winRate = metrics.win_rate ?? (filled.length ? winners.length / filled.length : null);
  const trades = metrics.trades ?? filled.length;

  $("win-rate").textContent = winRate === null || winRate === undefined ? "-" : pct(winRate);
  $("trade-count").textContent = `${trades || 0} transakcji`;
  $("fees-paid").textContent = `Koszty ${asMoney(metrics.total_trading_cost_pln ?? metrics.fees_paid_pln ?? 0)}`;
}

function renderRisk(state) {
  const profile = state.risk_profile || {};
  const portfolio = state.portfolio || {};
  const exposure = Number(portfolio.positions_value_pln || 0);
  const maxExposure = Number(profile.max_total_exposure_pln || 0);
  const exposurePct = maxExposure > 0 ? Math.min(100, (exposure / maxExposure) * 100) : 0;
  const rejected = (state.cycles || []).filter((cycle) => cycle.risk_decision?.decision === "rejected");
  const rejectedTrades = rejected.filter((cycle) => cycle.proposal?.action !== "no_trade");
  const riskOk = rejectedTrades.length === 0;

  $("risk-status").textContent = riskOk ? "Chroniony" : "Blokuje";
  $("risk-status").className = riskOk ? "pos" : "neg";
  $("risk-detail").textContent = riskOk ? "Ryzykowna egzekucja niedozwolona" : `${rejectedTrades.length} odrzuconych propozycji`;
  $("risk-badge").textContent = riskOk ? "Aktywny" : "Blokuje";
  $("risk-badge").className = badgeClass(riskOk ? "ok" : "warn");

  const rows = [
    ["Bieżąca ekspozycja", asMoney(exposure), exposurePct],
    ["Maks. dozwolona ekspozycja", asMoney(maxExposure), 100],
    ["Limit dziennej straty", asMoney(profile.daily_loss_limit_pln), 100],
    ["Limit ryzyka na transakcję", asMoney(profile.max_position_pln), 100],
    ["Zlecenia dziennie", safe(profile.max_orders_per_day), 100],
    ["Minimalna pewność", safe(profile.min_confidence), Number(profile.min_confidence || 0) * 100],
  ];

  $("risk-profile").innerHTML = rows
    .map(
      ([label, value, width]) => `
        <div class="risk-row">
          <header><span class="muted">${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></header>
          <div class="risk-meter"><span style="width:${Math.max(5, Math.min(100, Number(width || 0)))}%"></span></div>
        </div>
      `,
    )
    .join("");

  $("risk-rejections").innerHTML = rejectedTrades.length
    ? rejectedTrades
        .slice(-4)
        .reverse()
        .map(
          (cycle) => `
            <div class="compact-item">
              <header>
                <strong>${escapeHtml(labelAction(cycle.proposal?.action))} ${escapeHtml(cycle.proposal?.asset || "")}</strong>
                <span class="badge warn">Odrzucone</span>
              </header>
              <span class="muted">${escapeHtml(translateText(cycle.risk_decision?.reason || "Risk Manager rejected the proposal."))}</span>
            </div>
          `,
        )
        .join("")
    : `<div class="empty-state">Brak odrzuconych propozycji transakcji. Kontrole ryzyka są aktywne.</div>`;
}

function renderLatest(cycle) {
  const status = $("cycle-status");
  const node = $("latest-decision");
  if (!cycle) {
    status.textContent = "Bezczynny";
    status.className = badgeClass();
    $("last-action").textContent = "BRAK DANYCH";
    $("last-confidence").textContent = "Uruchom cykl paper";
    node.innerHTML = `<div class="empty-state">Uruchom cykl paper, aby wygenerować pierwsze decyzje.</div>`;
    return;
  }

  const proposal = cycle.proposal || {};
  const decision = cycle.risk_decision || {};
  const action = proposal.action || "no_trade";
  const approved = decision.decision === "approved";
  const className = action === "no_trade" ? "no-trade" : approved ? "approved" : "rejected";

  status.textContent = labelStatus(cycle.execution_status);
  status.className = badgeClass(approved ? "ok" : action === "no_trade" ? "neutral" : "warn");
  $("last-action").textContent = `${labelAction(action)} ${proposal.asset || ""}`.trim();
  $("last-confidence").textContent = `Pewność ${safe(proposal.confidence)}`;

  node.innerHTML = `
    <div class="decision-card ${className}">
      <strong>${escapeHtml(labelAction(action))} ${escapeHtml(proposal.asset || "")}</strong>
      <p>${escapeHtml(translateText(proposal.thesis || "No thesis captured."))}</p>
      <p class="muted">Strategia: ${escapeHtml(proposal.strategy || "-")} | Pewność: ${escapeHtml(proposal.confidence ?? "-")}</p>
      <p class="muted">Ryzyko: ${escapeHtml(labelStatus(decision.decision))} | ${escapeHtml(translateText(decision.reason || "-"))}</p>
    </div>
  `;
}

function chartEmpty(message) {
  return `<div class="empty-state">${escapeHtml(message)}</div>`;
}

function renderLineChart(nodeId, points, options = {}) {
  const node = $(nodeId);
  if (!points || points.length < 2) {
    node.innerHTML = chartEmpty(options.empty || "Brak danych - uruchom więcej cykli paper.");
    return;
  }
  const width = 640;
  const height = 190;
  const pad = 20;
  const values = points.map((point) => Number(point.value || 0));
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const path = points
    .map((point, index) => {
      const x = pad + (index / (points.length - 1)) * (width - pad * 2);
      const y = height - pad - ((Number(point.value || 0) - min) / range) * (height - pad * 2);
      return `${index === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const zeroY =
    min < 0 && max > 0
      ? height - pad - ((0 - min) / range) * (height - pad * 2)
      : null;
  const markers = (options.markers || [])
    .map((marker) => {
      if (marker.index < 0 || marker.index >= points.length) return "";
      const x = pad + (marker.index / (points.length - 1)) * (width - pad * 2);
      const y = height - pad - ((Number(points[marker.index].value || 0) - min) / range) * (height - pad * 2);
      const color = marker.kind === "buy" ? "#28c76f" : marker.kind === "sell" ? "#ff5c72" : "#f5a524";
      return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="4.5" fill="${color}" />`;
    })
    .join("");
  node.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(options.label || "chart")}">
      <path d="M${pad},${height - pad} L${width - pad},${height - pad}" stroke="rgba(237,244,248,.14)" />
      ${zeroY ? `<path d="M${pad},${zeroY.toFixed(1)} L${width - pad},${zeroY.toFixed(1)}" stroke="rgba(245,165,36,.35)" stroke-dasharray="4 4" />` : ""}
      <path d="${path}" fill="none" stroke="${options.color || "#5aa7ff"}" stroke-width="3" stroke-linecap="round" />
      ${markers}
      <text x="${pad}" y="18" fill="#91a4b7" font-size="12">${escapeHtml(asMoney(max))}</text>
      <text x="${pad}" y="${height - 8}" fill="#91a4b7" font-size="12">${escapeHtml(asMoney(min))}</text>
    </svg>
  `;
}

function renderCharts(state) {
  const cycles = state.cycles || [];
  const starting = Number(state.portfolio?.total_value_pln || 0) - Number(state.portfolio?.realized_pnl_pln || 0) - Number(state.portfolio?.unrealized_pnl_pln || 0);
  const equity = cycles.map((cycle, index) => ({
    label: index + 1,
    value: Number(cycle.portfolio?.total_value_pln || 0),
  }));
  const pnl = cycles.map((cycle, index) => ({
    label: index + 1,
    value: Number(cycle.portfolio?.realized_pnl_pln || 0) + Number(cycle.portfolio?.unrealized_pnl_pln || 0),
  }));
  const drawdown = cycles.map((cycle, index) => ({
    label: index + 1,
    value: -Math.abs(Number(cycle.portfolio?.max_drawdown_pln || 0)),
  }));
  const assetPoints = [];
  const markers = [];
  cycles.forEach((cycle) => {
    const proposal = cycle.proposal || {};
    const snapshot = (cycle.snapshots || []).find((item) => item.asset === proposal.asset) || (cycle.snapshots || [])[0];
    if (!snapshot) return;
    const index = assetPoints.length;
    assetPoints.push({ label: proposal.asset || snapshot.asset, value: snapshot.price_pln });
    if (proposal.action === "buy" || proposal.action === "sell") {
      markers.push({ index, kind: proposal.action });
    }
  });

  $("chart-status").textContent = cycles.length >= 2 ? `${cycles.length} cykle` : "Oczekiwanie na dane";
  $("chart-status").className = badgeClass(cycles.length >= 2 ? "info" : "neutral");
  renderLineChart("equity-chart", equity, { label: "Krzywa kapitału", color: "#5aa7ff" });
  renderLineChart("pnl-chart", pnl, { label: "PnL w czasie", color: "#28c76f" });
  renderLineChart("drawdown-chart", drawdown, { label: "Drawdown", color: "#ff5c72" });
  renderLineChart("asset-chart", assetPoints, {
    label: "Cena aktywa z markerami decyzji",
    color: "#a78bfa",
    markers,
    empty: starting ? "Brak historii cen aktywów - uruchom więcej cykli paper." : "Brak danych - uruchom więcej cykli paper.",
  });
}

function renderBenchmarks(benchmarks, deltas) {
  const node = $("benchmarks");
  const entries = [
    ["hold_cash", "Gotówka"],
    ["buy_and_hold_btc", "BTC buy and hold"],
    ["buy_and_hold_eth", "ETH buy and hold"],
    ["equal_weight_top20", "Top 20 równo ważone"],
    ["random_after_costs", "Losowa po kosztach"],
  ];
  if (!benchmarks || Object.keys(benchmarks).length === 0) {
    $("benchmark-status").textContent = "Brak danych benchmarków";
    node.innerHTML = `<div class="empty-state">Brak danych benchmarków.</div>`;
    return;
  }
  $("benchmark-status").textContent = "Śledzenie";
  $("benchmark-status").className = badgeClass("info");
  const values = Object.values(benchmarks).map(Number);
  const max = Math.max(...values, 1);
  node.innerHTML = entries
    .map(([key, label]) => {
      if (!(key in benchmarks)) {
        return `
          <article class="benchmark-card">
            <header><span class="muted">${escapeHtml(label)}</span><span class="badge neutral">Przygotowane</span></header>
            <strong>-</strong>
            <small class="muted">Brak danych.</small>
            <div class="mini-bar"><span style="width:8%"></span></div>
          </article>
        `;
      }
      const value = Number(benchmarks[key] || 0);
      const delta = Number(deltas?.[key] || 0);
      return `
        <article class="benchmark-card">
          <header><span class="muted">${escapeHtml(label)}</span><span class="badge ${delta >= 0 ? "ok" : "warn"}">${delta >= 0 ? "+" : ""}${escapeHtml(asMoney(delta))}</span></header>
          <strong>${escapeHtml(asMoney(value))}</strong>
          <small class="muted">Różnica vs agent</small>
          <div class="mini-bar"><span style="width:${Math.max(8, Math.min(100, (value / max) * 100))}%"></span></div>
        </article>
      `;
    })
    .join("");
}

function renderAgents(state) {
  const latest = state.latest_cycle;
  const signals = latest?.signals || [];
  const proposal = latest?.proposal || {};
  const risk = latest?.risk_decision || {};
  const names = ["market", "quant", "research", "trader", "risk", "executor", "auditor"];
  const details = {
    market: agentFromSignals(signals, "market", latest),
    quant: agentFromSignals(signals, "quant", latest),
    research: {
      status: state.public_web_research_enabled ? "running" : "idle",
      activity: state.public_web_research_enabled ? "Publiczny research włączony" : "Publiczny research wyłączony",
      output: researchSummary(state.latest_research),
      confidence: researchConfidence(state.latest_research),
    },
    trader: {
      status: proposal.action ? "running" : "idle",
      activity: latest ? formatTime(proposal.created_at || latest.cycle?.finished_at) : "Brak cyklu",
      output: proposal.action ? `${labelAction(proposal.action)} ${proposal.asset || ""}` : "Oczekiwanie na propozycję",
      confidence: proposal.confidence,
    },
    risk: {
      status: risk.decision === "rejected" && proposal.action !== "no_trade" ? "warning" : latest ? "ok" : "idle",
      activity: latest ? formatTime(risk.created_at || latest.cycle?.finished_at) : "Brak cyklu",
      output: translateText(risk.reason || "Deterministyczna ochrona gotowa"),
      confidence: null,
    },
    executor: {
      status: latest?.execution_status === "filled" ? "ok" : latest?.execution_status?.includes("error") ? "failed" : latest ? "idle" : "idle",
      activity: latest ? formatTime(latest.cycle?.finished_at) : "Brak cyklu",
      output: latest ? labelStatus(latest.execution_status) : "Brak próby egzekucji",
      confidence: null,
    },
    auditor: {
      status: state.audit_ok ? "ok" : "failed",
      activity: latest ? formatTime(latest.cycle?.finished_at) : "Brak cyklu",
      output: state.audit_ok ? "Łańcuch hash zweryfikowany" : "Łańcuch audytu do sprawdzenia",
      confidence: null,
    },
  };

  $("agents").innerHTML = names
    .map((name) => {
      const item = details[name];
      return `
        <article class="agent-card ${escapeHtml(item.status)}">
          <header>
            <span class="agent-name"><span class="agent-dot"></span>${escapeHtml(AGENT_LABELS[name] || name)}</span>
            <span class="badge ${item.status === "ok" || item.status === "running" ? "ok" : item.status === "warning" ? "warn" : item.status === "failed" ? "danger" : "neutral"}">${escapeHtml(labelStatus(item.status))}</span>
          </header>
          <span class="muted">${escapeHtml(item.activity)}</span>
          <strong>${escapeHtml(item.output)}</strong>
          <small class="muted">${item.confidence === null || item.confidence === undefined ? "Brak wyniku" : `Pewność ${escapeHtml(item.confidence)}`}</small>
        </article>
      `;
    })
    .join("");
}

function agentFromSignals(signals, name, latest) {
  const signal = signals.find((item) => String(item.agent_name || "").toLowerCase().includes(name));
  if (!latest) {
    return { status: "idle", activity: "Brak cyklu", output: "Oczekiwanie na pierwszy run", confidence: null };
  }
  if (!signal) {
    return { status: "idle", activity: formatTime(latest.cycle?.finished_at), output: "Brak sygnału", confidence: null };
  }
  return {
    status: signal.policy_flags?.length ? "warning" : "running",
    activity: formatTime(signal.created_at || latest.cycle?.finished_at),
    output: `${labelDirection(signal.direction)} ${signal.asset || "rynek"}`,
    confidence: signal.confidence,
  };
}

function researchSummary(research) {
  const summaries = research?.summaries || [];
  if (!summaries.length) return "Brak wpływu researchu";
  const top = summaries[0];
  return `${top.asset} ${top.sentiment || "neutral"}`;
}

function researchConfidence(research) {
  const summaries = research?.summaries || [];
  if (!summaries.length) return null;
  return summaries[0].confidence;
}

function renderPositions(positions) {
  const node = $("positions");
  if (!positions.length) {
    node.innerHTML = `<div class="empty-state">Brak otwartych pozycji paper.</div>`;
    return;
  }
  node.innerHTML = positions
    .map(
      (position) => `
        <div class="compact-item">
          <header>
            <strong>${escapeHtml(position.asset)}</strong>
            <span class="${cssClassForDelta(position.unrealized_pnl_pln)}">${escapeHtml(asMoney(position.unrealized_pnl_pln))}</span>
          </header>
          <span class="muted">Wartość ${escapeHtml(asMoney(position.market_value_pln))} | Ilość ${escapeHtml(number.format(position.quantity || 0))}</span>
        </div>
      `,
    )
    .join("");
}

function renderHistory(cycles) {
  const node = $("history");
  const rows = cycles
    .slice()
    .reverse()
    .filter((cycle) => {
      if (activeHistoryFilter === "all") return true;
      if (activeHistoryFilter === "rejected") return cycle.risk_decision?.decision === "rejected";
      if (activeHistoryFilter === "errors") return String(cycle.execution_status || "").includes("error") || String(cycle.execution_status || "").includes("unavailable");
      return cycle.proposal?.action === activeHistoryFilter;
    });

  if (!rows.length) {
    node.innerHTML = `<div class="empty-state">Uruchom cykl paper, aby wygenerować pierwsze decyzje.</div>`;
    return;
  }

  node.innerHTML = rows
    .map((cycle) => {
      const proposal = cycle.proposal || {};
      const decision = cycle.risk_decision || {};
      const order = cycle.order || {};
      const fill = cycle.fill || {};
      const price = fill.price_pln || (cycle.snapshots || []).find((item) => item.asset === proposal.asset)?.price_pln;
      const size = fill.quantity ? `${number.format(fill.quantity)} units` : asMoney(proposal.quote_amount_pln || 0);
      return `
        <div class="decision-row">
          <span class="muted">${escapeHtml(formatTime(cycle.cycle?.finished_at || cycle.cycle?.started_at))}</span>
          <div><strong>${escapeHtml(labelAction(proposal.action))}</strong><br><span class="muted">${escapeHtml(proposal.asset || "portfel")}</span></div>
          <div>${escapeHtml(price ? asMoney(price) : "-")}<br><span class="muted">${escapeHtml(size)}</span></div>
          <div>${escapeHtml(translateText(proposal.thesis || "No reason captured."))}</div>
          <div>
            <span class="badge ${decision.decision === "approved" ? "ok" : proposal.action === "no_trade" ? "neutral" : "warn"}">${escapeHtml(labelStatus(decision.decision))}</span>
            <br><span class="muted">${escapeHtml(labelStatus(cycle.execution_status))}</span>
            <br><span class="muted">audit ${escapeHtml(shortId(order.client_order_id || cycle.cycle?.cycle_id))}</span>
          </div>
        </div>
      `;
    })
    .join("");
}

function renderResearch(research, enabled, latest) {
  const status = $("research-status");
  const node = $("research-feed");
  status.textContent = enabled ? "Włączony" : "Wyłączony";
  status.className = badgeClass(enabled ? "ok" : "neutral");
  const summaries = research?.summaries || [];
  const items = research?.items || [];
  const influenced = latest?.signals?.some((signal) => String(signal.agent_name || "").toLowerCase().includes("research"));

  if (!enabled) {
    node.innerHTML = `<div class="empty-state">Publiczny research jest wyłączony dla tego uruchomienia.</div>`;
    return;
  }
  if (!summaries.length && !items.length) {
    node.innerHTML = `<div class="empty-state">Brak publicznych notatek researchu.</div>`;
    return;
  }
  const summaryHtml = summaries
    .slice(0, 4)
    .map(
      (summary) => `
        <div class="research-summary">
          <strong>${escapeHtml(summary.asset)} ${escapeHtml(summary.sentiment || "neutral")}</strong>
          <small>Pewność ${escapeHtml(summary.confidence ?? "-")} | Nowość ${escapeHtml(summary.novelty ?? "-")} | Wpływ ${influenced ? "tak" : "jeszcze nie"}</small>
        </div>
      `,
    )
    .join("");
  const itemHtml = items
    .slice(0, 8)
    .map(
      (item) => `
        <a class="research-item" href="${escapeHtml(item.url || "#")}" target="_blank" rel="noreferrer">
          <strong>${escapeHtml(item.title || item.asset || "Research note")}</strong>
          <small>${escapeHtml(item.domain || item.source || "-")} | ${escapeHtml(item.published_at || "-")}</small>
        </a>
      `,
    )
    .join("");
  node.innerHTML = `${summaryHtml}${itemHtml}`;
}

function renderResearchPrediction(prediction) {
  const status = $("prediction-status");
  const node = $("research-prediction");
  if (!prediction) {
    status.textContent = "Bezczynny";
    status.className = badgeClass();
    node.innerHTML = `<dt>Status</dt><dd>-</dd>`;
    return;
  }
  const accuracy = prediction.accuracy === null ? "-" : `${(prediction.accuracy * 100).toFixed(1)}%`;
  status.textContent = prediction.completed ? accuracy : "Zbieranie danych";
  status.className = badgeClass(prediction.accuracy !== null && prediction.accuracy >= 0.55 ? "ok" : "neutral");
  node.innerHTML = [
    ["Horyzont", `${prediction.horizon_cycles} cykle`],
    ["Oczekujące", prediction.pending],
    ["Zakończone", prediction.completed],
    ["Poprawne", prediction.correct],
    ["Trafność", accuracy],
  ]
    .map(([key, value]) => `<dt>${escapeHtml(key)}</dt><dd>${escapeHtml(value)}</dd>`)
    .join("");
}

function renderTraderIntel(intel) {
  const status = $("trader-intel-status");
  const node = $("trader-intel");
  if (!status || !node) return;
  if (!intel) {
    status.textContent = "Brak danych";
    status.className = badgeClass("neutral");
    node.innerHTML = `<div class="empty-state">Brak danych Trader Intel.</div>`;
    return;
  }
  const counts = intel.counts || {};
  const scores = intel.scores || [];
  const signals = intel.signals || [];
  const outcomes = intel.outcomes || [];
  status.textContent = intel.enabled ? "Aktywny paper" : "Wylaczony";
  status.className = badgeClass(intel.enabled ? "info" : "neutral");
  if (!signals.length && !scores.length) {
    node.innerHTML = `
      <div class="compact-item">
        <header>
          <strong>Gotowe do obserwacji</strong>
          <span class="badge neutral">0 sygnalow</span>
        </header>
        <span class="muted">Dodaj publiczne sygnaly do data/trader_intel/manual_signals.json. Wplyw na decyzje: ${escapeHtml(intel.decision_influence || "disabled")}.</span>
      </div>
    `;
    return;
  }
  const topScores = scores
    .slice(0, 5)
    .map(
      (score) => `
        <div class="compact-item">
          <header>
            <strong>${escapeHtml(score.trader_id)}</strong>
            <span class="badge ${score.sample_quality === "strong" ? "ok" : "warn"}">${escapeHtml(score.sample_quality || "weak")}</span>
          </header>
          <span class="muted">score ${escapeHtml(score.final_score ?? 0)} | accuracy ${escapeHtml(score.directional_accuracy ?? "-")} | avg net ${escapeHtml(score.avg_net_move_bps ?? "-")} bps</span>
        </div>
      `,
    )
    .join("");
  node.innerHTML = `
    <div class="compact-item">
      <header>
        <strong>Stan obserwacji</strong>
        <span class="badge info">paper-only</span>
      </header>
      <span class="muted">Sygnaly ${escapeHtml(counts.signals || 0)} | outcome ${escapeHtml(counts.outcomes || 0)} | score ${escapeHtml(counts.scores || 0)} | ostatnie wyniki ${escapeHtml(outcomes.length)}</span>
    </div>
    ${topScores || `<div class="empty-state">Brak ocenionych traderow. Potrzebne sa zakonczone outcome'y.</div>`}
  `;
}

function renderDataQuality(report) {
  const status = $("data-quality-status");
  const node = $("data-quality");
  if (!report) {
    status.textContent = "Oczekiwanie";
    status.className = badgeClass("neutral");
    node.innerHTML = `<div class="empty-state">Brak raportu jakości danych.</div>`;
    return;
  }
  const kind = report.status === "ok" ? "ok" : report.status === "blocked" ? "danger" : "warn";
  status.textContent = labelStatus(report.status);
  status.className = badgeClass(kind);
  const issues = report.issues || [];
  if (!issues.length) {
    node.innerHTML = `
      <div class="compact-item">
        <strong>${escapeHtml(report.checked_assets || 0)} aktywów sprawdzonych</strong>
        <span class="badge ok">bez błędów krytycznych</span>
      </div>
    `;
    return;
  }
  node.innerHTML = issues
    .slice(0, 8)
    .map(
      (issue) => `
        <div class="compact-item">
          <strong>${escapeHtml(issue.code)} ${escapeHtml(issue.asset || "")}</strong>
          <span class="badge ${issue.severity === "critical" ? "danger" : "warn"}">${escapeHtml(issue.severity)}</span>
          <small>${escapeHtml(issue.message)}</small>
        </div>
      `,
    )
    .join("");
}

function renderOpportunities(opportunities) {
  const status = $("opportunity-status");
  const node = $("opportunities");
  if (!status || !node) return;
  if (!opportunities) {
    status.textContent = "Brak danych";
    status.className = badgeClass("neutral");
    node.innerHTML = `<div class="empty-state">Brak danych o kandydatach.</div>`;
    return;
  }
  const counts = opportunities.counts || {};
  const missed = Number(counts.missed_opportunities || 0);
  status.textContent = missed ? `${missed} stracone` : "Zbieranie";
  status.className = badgeClass(missed ? "warn" : "info");
  const blockers = opportunities.top_blockers || [];
  const candidates = opportunities.candidates || [];
  const latestCandidates = candidates
    .slice(0, 5)
    .map(
      (candidate) => `
        <div class="compact-item">
          <header>
            <strong>${escapeHtml(candidate.asset)} score ${escapeHtml(candidate.score ?? "-")}</strong>
            <span class="badge ${candidate.would_trade ? "ok" : "neutral"}">${candidate.would_trade ? "tradeable" : "blocked"}</span>
          </header>
          <span class="muted">ratio ${escapeHtml(candidate.reward_cost_ratio ?? "-")} | expected ${escapeHtml(candidate.expected_move_bps ?? "-")} bps | cost ${escapeHtml(candidate.estimated_cost_bps ?? "-")} bps</span>
          <small>${escapeHtml((candidate.blockers || []).join(", ") || "bez blokad")}</small>
        </div>
      `,
    )
    .join("");
  const blockerHtml = blockers
    .slice(0, 5)
    .map(([name, value]) => `<span class="tag">${escapeHtml(name)} ${escapeHtml(value)}</span>`)
    .join("");
  node.innerHTML = `
    <div class="compact-item">
      <header>
        <strong>Kandydaci ${escapeHtml(counts.candidates || 0)} | Outcome ${escapeHtml(counts.outcomes || 0)}</strong>
        <span class="badge ${missed ? "warn" : "info"}">${escapeHtml(missed)} missed</span>
      </header>
      <div class="tags">${blockerHtml || `<span class="tag">brak blokad</span>`}</div>
    </div>
    ${latestCandidates || `<div class="empty-state">Uruchom kilka cykli, aby zebrać kandydatów.</div>`}
  `;
}

function renderAlerts(alerts) {
  const status = $("alerts-status");
  const node = $("alerts");
  const critical = alerts.filter((alert) => alert.severity === "critical").length;
  status.textContent = alerts.length ? `${alerts.length} alertów` : "Brak alertów";
  status.className = badgeClass(critical ? "danger" : alerts.length ? "warn" : "ok");
  if (!alerts.length) {
    node.innerHTML = `<div class="empty-state">Brak utrwalonych alertów operacyjnych.</div>`;
    return;
  }
  node.innerHTML = alerts
    .slice(0, 8)
    .map(
      (alert) => `
        <div class="compact-item">
          <header>
            <strong>${escapeHtml(alert.code || "alert")}</strong>
            <span class="badge ${alert.severity === "critical" ? "danger" : alert.severity === "warning" ? "warn" : "neutral"}">${escapeHtml(alert.severity || "info")}</span>
          </header>
          <span class="muted">${escapeHtml(translateText(alert.message || ""))}</span>
        </div>
      `,
    )
    .join("");
}

function renderLearningJournal(notes) {
  const status = $("learning-status");
  const node = $("learning-journal");
  status.textContent = notes.length ? `${notes.length} notatki` : "Doradczy";
  status.className = badgeClass(notes.length ? "info" : "neutral");
  if (!notes.length) {
    node.innerHTML = `<div class="empty-state">Brak wpisów w Learning Journal.</div>`;
    return;
  }
  node.innerHTML = notes
    .slice(0, 8)
    .map((note, index) => {
      const tags = (note.tags || []).map((tag) => `<span class="tag">${escapeHtml(labelTag(tag))}</span>`).join("");
      const suggestions = (note.suggestions || []).map((item) => `<li>${escapeHtml(translateText(item))}</li>`).join("");
      const notesHtml = (note.notes || []).map((item) => `<p>${escapeHtml(translateText(item))}</p>`).join("");
      return `
        <article class="learning-note ${index === 0 ? "open" : ""}">
          <button class="learning-summary" type="button">
            <strong>${escapeHtml(labelAction(note.action))} ${escapeHtml(note.asset || "")}</strong>
            <span class="badge neutral">${escapeHtml(labelStatus(note.execution_status || "review"))}</span>
          </button>
          <div class="learning-body">
            ${notesHtml || `<p>Brak szczegółowych notatek.</p>`}
            ${suggestions ? `<ul>${suggestions}</ul>` : ""}
            <div class="tags">${tags}</div>
          </div>
        </article>
      `;
    })
    .join("");
}

function renderReadiness(report, state) {
  const liveDisabled = !(report?.production_gate?.live_trading_allowed);
  const items = [
    ["Monitoring jakości danych", state.audit_ok ? "gotowe" : "w trakcie"],
    ["Backtesting wielookresowy", (report?.metrics?.cycles || 0) > 20 ? "w trakcie" : "brak"],
    ["Silniejsze źródła researchu", state.public_web_research_enabled ? "w trakcie" : "brak"],
    ["Baza wiedzy", "w trakcie"],
    ["Ocena edge", state.research_prediction?.completed ? "w trakcie" : "brak"],
    ["Walidacja modelu decyzji", "w trakcie"],
    ["Utwardzenie produkcyjne", "brak"],
    ["Adapter live", liveDisabled ? "celowo wyłączony" : "brak"],
  ];
  $("readiness").innerHTML = items
    .map(([label, status]) => {
      const kind = status === "gotowe" ? "ok" : status === "celowo wyłączony" ? "danger" : status === "w trakcie" ? "warn" : "neutral";
      return `
        <div class="readiness-item">
          <span>${escapeHtml(label)}</span>
          <span class="badge ${kind}">${escapeHtml(status)}</span>
        </div>
      `;
    })
    .join("");
}

function renderReport(report) {
  currentReport = report;
  renderTopKpisFromReport(report, currentState || { cycles: [] });
  renderReadiness(report, currentState || {});
}

async function refreshReport() {
  const report = await fetchJson("/api/report");
  renderReport(report);
}

async function refresh() {
  const [state, report] = await Promise.all([fetchJson("/api/state"), fetchJson("/api/report")]);
  lastRefreshAt = new Date();
  currentReport = report;
  renderState(state);
  renderReport(report);
}

async function run(cycles = 1, mode = "paper") {
  const buttons = Array.from(document.querySelectorAll("button"));
  buttons.forEach((button) => (button.disabled = true));
  $("system-status").textContent = "Uruchamianie cyklu";
  $("system-status").className = badgeClass("info");
  try {
    await fetchJson(`/api/run?cycles=${cycles}&mode=${mode}`, { method: "POST" });
    await refresh();
  } finally {
    buttons.forEach((button) => (button.disabled = false));
  }
}

document.addEventListener("click", (event) => {
  const learningButton = event.target.closest(".learning-summary");
  if (learningButton) {
    learningButton.closest(".learning-note")?.classList.toggle("open");
  }
  const filterButton = event.target.closest(".filter");
  if (filterButton) {
    activeHistoryFilter = filterButton.dataset.filter || "all";
    document.querySelectorAll(".filter").forEach((button) => button.classList.toggle("active", button === filterButton));
    renderHistory(currentState?.cycles || []);
  }
});

$("run-one").addEventListener("click", () => run(1, "paper"));
$("run-ten").addEventListener("click", () => run(10, "paper"));
$("shadow").addEventListener("click", () => run(1, "shadow"));

setInterval(() => {
  if (currentState) renderRunnerStatus(currentState);
}, 1000);

setInterval(() => {
  refresh().catch((error) => {
    $("system-status").textContent = "Błąd odświeżania";
    $("system-status").className = badgeClass("warn");
    console.error(error);
  });
}, 30000);

refresh().catch((error) => {
  document.body.innerHTML = `<main class="app-shell"><div class="panel"><h1>Nie udało się załadować dashboardu</h1><pre>${escapeHtml(error.stack || error.message)}</pre></div></main>`;
});
