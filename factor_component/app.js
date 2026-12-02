/* Momentum × Low Vol chart component */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const COLORS = {
    strategy: "#00c2a8",
    static: "#ffab40",
    spy: "#9aa4b2",
    mtum: "#4c8dff",
    usmv: "#f0b90b",
    stop: "#ef5350",
    recovery: "#26a69a",
  };
  const STRATEGY_LINE_WIDTH = 2;
  const BUY_HOLD_COLORS = { MTUM: COLORS.mtum, USMV: "#be98ff" };
  const state = {
    payload: null, view: "growth", range: "max", log: true, chart: null, ro: null, presets: {},
    strategySeries: null, strategyVisible: true, buyHoldSeries: [], buyHoldVisible: false,
  };

  function fmtPct(v, digits) {
    if (v == null || !isFinite(v)) return "—";
    return (v * 100).toFixed(digits == null ? 1 : digits) + "%";
  }
  function fmtX(v) {
    if (v == null || !isFinite(v)) return "—";
    return v.toFixed(2) + "x";
  }
  function fmtNumber(v) {
    return Number.isFinite(v) ? v.toFixed(2) : "—";
  }
  function fmtDate(time) {
    if (!time) return "";
    if (typeof time === "string") {
      const d = new Date(time + "T00:00:00Z");
      return d.getUTCDate() + " " + MONTHS[d.getUTCMonth()] + " " + d.getUTCFullYear();
    }
    if (time.year) return time.day + " " + MONTHS[time.month - 1] + " " + time.year;
    return "";
  }
  function timeKey(time) {
    if (typeof time === "string") return time;
    if (time && time.year) {
      return time.year + "-" + String(time.month).padStart(2, "0") + "-" + String(time.day).padStart(2, "0");
    }
    return "";
  }
  function isoDate(d) {
    return d.getUTCFullYear() + "-" + String(d.getUTCMonth() + 1).padStart(2, "0") + "-" + String(d.getUTCDate()).padStart(2, "0");
  }
  function lastTime(series) {
    return series && series.length ? series[series.length - 1].time : null;
  }
  function pctFormat(digits) {
    return {
      type: "custom",
      formatter: (v) => (v * 100).toFixed(digits == null ? 1 : digits) + "%",
      minMove: 0.0001,
    };
  }
  function tickLabel(time) {
    let d;
    if (typeof time === "string") d = new Date(time + "T00:00:00Z");
    else if (time && time.year) d = new Date(Date.UTC(time.year, time.month - 1, time.day));
    else if (typeof time === "number") d = new Date(time * 1000);
    else return "";
    if (isNaN(d.getTime())) return "";
    const month = d.getUTCMonth();
    const year = d.getUTCFullYear();
    if (month !== 0 && state.range !== "1y") return "";
    return month === 0 ? String(year) : MONTHS[month] + " '" + String(year).slice(-2);
  }

  function setFrameHeight() {
    window.parent.postMessage({ isStreamlitMessage: true, type: "streamlit:setFrameHeight", height: 610 }, "*");
  }

  /* ------------------------------------------------------------------ */
  /* chart                                                               */
  /* ------------------------------------------------------------------ */
  function createChart() {
    const el = $("chart");
    if (!el) return null;
    if (state.ro) {
      state.ro.disconnect();
      state.ro = null;
    }
    if (state.chart) {
      try { state.chart.remove(); } catch (e) { /* ignore */ }
      state.chart = null;
    }
    el.innerHTML = "";

    const chart = LightweightCharts.createChart(el, {
      width: el.clientWidth,
      height: el.clientHeight,
      layout: {
        background: { type: LightweightCharts.ColorType.Solid, color: "#0b0e11" },
        textColor: "#8b96a8",
        fontSize: 10,
        fontFamily: "Inter, Segoe UI, system-ui, sans-serif",
        attributionLogo: true,
      },
      grid: { vertLines: { color: "#141a23" }, horzLines: { color: "#141a23" } },
      crosshair: {
        mode: LightweightCharts.CrosshairMode.Normal,
        vertLine: { color: "#3a4556", width: 1, style: LightweightCharts.LineStyle.Dashed, labelBackgroundColor: "#1c2330" },
        horzLine: { color: "#3a4556", width: 1, style: LightweightCharts.LineStyle.Dashed, labelBackgroundColor: "#1c2330" },
      },
      rightPriceScale: { borderColor: "#232b38", scaleMargins: { top: 0.14, bottom: 0.09 } },
      timeScale: {
        borderColor: "#232b38",
        timeVisible: false,
        secondsVisible: false,
        rightOffset: 0,
        barSpacing: 5,
        // With both edges fixed, the zoom-out limit fits every chart point.
        fixLeftEdge: true,
        fixRightEdge: true,
        lockVisibleTimeRangeOnResize: true,
        tickMarkFormatter: tickLabel,
      },
      handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
      handleScale: { axisPressedMouseMove: true, mouseWheel: true, pinch: true },
      localization: {
        priceFormatter: (v) => v.toFixed(2),
      },
      watermark: {
        visible: true,
        text: "MOMENTUM × LOW VOL",
        color: "rgba(255,255,255,.025)",
        fontSize: 42,
        fontFamily: "Inter, Segoe UI, sans-serif",
        horzAlign: "center",
        vertAlign: "center",
      },
    });
    state.chart = chart;
    chart.timeScale().subscribeVisibleLogicalRangeChange(syncRangeButtons);

    state.ro = new ResizeObserver(() => {
      if (!state.chart) return;
      const box = $("chart");
      state.chart.applyOptions({ width: box.clientWidth, height: box.clientHeight });
      applyRange();
    });
    state.ro.observe(el);
    return chart;
  }

  function activeSeries() {
    const p = state.payload;
    if (!p) return [];
    if (state.view === "price") return p.prices.candles;
    if (state.view === "weights") return p.weights.mtum;
    if (state.view === "signal") return p.signal.drawdown;
    if (state.view === "drawdown") return p.drawdown.strategy;
    if (state.view === "rolling") return p.rolling.strategy;
    return p.growth.strategy;
  }

  function presetRanges(series) {
    const last = timeKey(lastTime(series));
    const end = new Date(last + "T00:00:00Z");
    const to = series.length - 1;
    const ranges = { max: { from: 0, to } };
    for (const years of [5, 3, 1]) {
      const start = new Date(Date.UTC(end.getUTCFullYear() - years, end.getUTCMonth(), end.getUTCDate()));
      const startStr = isoDate(start);
      const from = series.findIndex((d) => timeKey(d.time) >= startStr);
      ranges[years + "y"] = { from: Math.max(0, from), to };
    }
    return ranges;
  }

  function syncRangeButtons(visible) {
    const matches = (key) => {
      const preset = state.presets[key];
      return visible && preset && Math.abs(visible.from - preset.from) < 0.000001
        && Math.abs(visible.to - preset.to) < 0.000001;
    };
    const active = matches(state.range) ? state.range : Object.keys(state.presets).find(matches);
    for (const button of document.querySelectorAll("#rangeGroup button")) {
      const selected = button.dataset.range === active;
      button.classList.toggle("active", selected);
      button.setAttribute("aria-pressed", String(selected));
    }
  }

  function applyRange() {
    if (!state.chart || !state.payload) return;
    const series = activeSeries();
    if (!series.length) return;
    state.presets = presetRanges(series);
    const scale = state.chart.timeScale();
    if (state.range === "max") {
      state.chart.priceScale("right").applyOptions({ autoScale: true });
      scale.fitContent();
    } else {
      scale.setVisibleLogicalRange(state.presets[state.range]);
    }
    syncRangeButtons(scale.getVisibleLogicalRange());
  }

  function addBaseline(chart, series, value, title) {
    series.createPriceLine({
      price: value,
      color: "#3a4556",
      lineWidth: 1,
      lineStyle: LightweightCharts.LineStyle.Dashed,
      axisLabelVisible: false,
      title: title || "",
    });
  }

  /* ------------------------------------------------------------------ */
  /* views                                                               */
  /* ------------------------------------------------------------------ */
  function renderBuyHold(chart, data, format, summaryLabel, priceFormat) {
    if (!data) return;
    const holdings = Object.entries(BUY_HOLD_COLORS).map(([ticker, color]) => {
      const series = chart.addLineSeries({
        color, lineWidth: 1, visible: state.buyHoldVisible,
        priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false,
        ...(priceFormat && { priceFormat }),
      });
      series.setData(data[ticker].points);
      return { ticker, color, series };
    });
    state.buyHoldSeries = holdings.map(({ series }) => series);

    function updateLegend(param) {
      const hovering = Boolean(param && param.time);
      const labels = holdings.map(({ ticker, color, series }) => {
        const value = hovering ? param.seriesData.get(series)?.value : data[ticker].summary;
        return "<span style='color:" + color + "'>" + ticker + "</span> <b>" + format(value) + "</b>";
      });
      $("buyHoldLegend").innerHTML = (hovering || !summaryLabel ? "" : summaryLabel + " · ") + labels.join(" · ");
    }
    chart.subscribeCrosshairMove(updateLegend);
    updateLegend();
  }

  function renderGrowth(chart) {
    const p = state.payload;
    const b = chart.addLineSeries({ color: COLORS.spy, lineWidth: 1, priceLineVisible: false, lastValueVisible: true, title: "SPY" });
    renderBuyHold(chart, p.growth.buyHold, fmtX, "");
    const s = chart.addLineSeries({ color: COLORS.strategy, lineWidth: STRATEGY_LINE_WIDTH, visible: state.strategyVisible, priceLineVisible: false, lastValueVisible: true, title: "Strategy" });
    // Draw the static mix over the strategy, with gaps that reveal the teal line.
    const f = chart.addLineSeries({ color: COLORS.static, lineWidth: 1, lineStyle: LightweightCharts.LineStyle.LargeDashed, priceLineVisible: false, lastValueVisible: false, title: "" });
    state.strategySeries = s;
    s.setData(p.growth.strategy);
    f.setData(p.growth.static);
    b.setData(p.growth.spy);
    addBaseline(chart, s, 1.0, "1.0x");
    chart.priceScale("right").applyOptions({
      mode: state.log ? LightweightCharts.PriceScaleMode.Logarithmic : LightweightCharts.PriceScaleMode.Normal,
    });
    chart.applyOptions({ localization: { priceFormatter: (v) => v.toFixed(2) + "x" } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setGrowthLegend(); return; }
      const sv = param.seriesData.get(s), fv = param.seriesData.get(f), bv = param.seriesData.get(b);
      $("legend").innerHTML =
        "<span style='color:" + COLORS.strategy + "'>Strategy</span> <b>" + fmtX(sv && sv.value) + "</b>" +
        " · <span style='color:" + COLORS.static + "'>Static mix</span> <b>" + fmtX(fv && fv.value) + "</b>" +
        " · <span style='color:" + COLORS.spy + "'>SPY</span> <b>" + fmtX(bv && bv.value) + "</b>" +
        " · <span class='muted'>" + fmtDate(param.time) + "</span>";
    });
    setGrowthLegend();
  }

  function setGrowthLegend() {
    const f = state.payload.growth.final;
    $("legend").innerHTML =
      "<span style='color:" + COLORS.strategy + "'>Strategy</span> <b>" + fmtX(f.strategy) + "</b>" +
      " · <span style='color:" + COLORS.static + "'>Static mix</span> <b>" + fmtX(f.static) + "</b>" +
      " · <span style='color:" + COLORS.spy + "'>SPY</span> <b>" + fmtX(f.spy) + "</b>";
  }

  function renderPrice(chart) {
    const p = state.payload;
    const candles = chart.addCandlestickSeries({
      upColor: "#26a69a",
      downColor: "#ef5350",
      borderVisible: false,
      wickUpColor: "#26a69a",
      wickDownColor: "#ef5350",
      priceLineVisible: true,
      priceLineColor: "#4c8dff",
      priceLineStyle: LightweightCharts.LineStyle.Dotted,
      priceFormat: { type: "price", precision: 2, minMove: 0.01 },
    });
    candles.setData(p.prices.candles);
    const markers = p.prices.trades.map((t) => ({
      time: t.execDate,
      position: t.action === "buy" ? "belowBar" : "aboveBar",
      color: t.action === "buy" ? "#26a69a" : "#ef5350",
      shape: t.action === "buy" ? "arrowUp" : "arrowDown",
      text: "",
      size: 1,
    }));
    candles.setMarkers(markers);
    const tradeByDate = {};
    for (const t of p.prices.trades) tradeByDate[t.execDate] = t;
    chart.applyOptions({ localization: { priceFormatter: (v) => v.toFixed(2) } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setPriceLegend(); return; }
      const c = param.seriesData.get(candles);
      if (c) {
        const trade = tradeByDate[timeKey(param.time)];
        const tradeText = trade
          ? " · <span style='color:" + (trade.action === "buy" ? "#26a69a" : "#ef5350") + "'>" +
            trade.action.toUpperCase() + " @ " + trade.price.toFixed(2) + "</span>"
          : "";
        $("legend").innerHTML =
          "O <b>" + c.open.toFixed(2) + "</b> H <b>" + c.high.toFixed(2) + "</b> L <b>" + c.low.toFixed(2) +
          "</b> C <b>" + c.close.toFixed(2) + "</b>" + tradeText +
          " · <span class='muted'>" + fmtDate(param.time) + "</span>";
      } else {
        setPriceLegend();
      }
    });
    setPriceLegend();
  }

  function setPriceLegend() {
    const p = state.payload.prices;
    const last = p.candles[p.candles.length - 1];
    const buys = p.trades.filter((t) => t.action === "buy").length;
    const sells = p.trades.filter((t) => t.action === "sell").length;
    $("legend").innerHTML =
      "<b>" + p.ticker + "</b> " + (last ? last.close.toFixed(2) : "—") +
      " · <span style='color:" + COLORS.strategy + "'>" + buys + " buys</span>" +
      " / <span style='color:#ef5350'>" + sells + " sells</span>";
  }

  function renderWeights(chart) {
    const p = state.payload;
    const m = chart.addLineSeries({
      color: COLORS.mtum,
      lineWidth: 2,
      lineType: LightweightCharts.LineType.WithSteps,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "MTUM",
      priceFormat: pctFormat(0),
    });
    const u = chart.addLineSeries({
      color: COLORS.usmv,
      lineWidth: 2,
      lineType: LightweightCharts.LineType.WithSteps,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "USMV",
      priceFormat: pctFormat(0),
    });
    m.setData(p.weights.mtum);
    u.setData(p.weights.usmv);
    chart.applyOptions({ localization: { priceFormatter: (v) => (v * 100).toFixed(0) + "%" } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setWeightsLegend(); return; }
      const mv = param.seriesData.get(m), uv = param.seriesData.get(u);
      $("legend").innerHTML =
        "MTUM <b>" + fmtPct(mv && mv.value) + "</b>" +
        " · USMV <b>" + fmtPct(uv && uv.value) + "</b>" +
        " · <span class='muted'>" + fmtDate(param.time) + "</span>";
    });
    setWeightsLegend();
  }

  function setWeightsLegend() {
    const c = state.payload.weights.current;
    $("legend").innerHTML =
      "MTUM <b>" + fmtPct(c.mtum) + "</b>" +
      " · USMV <b>" + fmtPct(c.usmv) + "</b>";
  }

  function renderSignal(chart) {
    const p = state.payload;
    const s = chart.addLineSeries({
      color: COLORS.stop,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "MTUM drawdown",
      priceFormat: pctFormat(),
    });
    s.setData(p.signal.drawdown);
    s.createPriceLine({
      price: p.signal.thresholds.stop,
      color: COLORS.stop,
      lineWidth: 1,
      lineStyle: LightweightCharts.LineStyle.Dashed,
      axisLabelVisible: true,
      title: "stop",
    });
    s.createPriceLine({
      price: p.signal.thresholds.recovery,
      color: COLORS.recovery,
      lineWidth: 1,
      lineStyle: LightweightCharts.LineStyle.Dashed,
      axisLabelVisible: true,
      title: "re-risk",
    });
    const markers = p.signal.markers.map((m) => ({
      time: m.time,
      position: m.state === "Risk-off" ? "belowBar" : "aboveBar",
      color: m.state === "Risk-off" ? COLORS.stop : COLORS.recovery,
      shape: m.state === "Risk-off" ? "arrowDown" : "arrowUp",
      text: "",
      size: 1,
    }));
    s.setMarkers(markers);
    chart.applyOptions({ localization: { priceFormatter: (v) => (v * 100).toFixed(0) + "%" } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setSignalLegend(); return; }
      const v = param.seriesData.get(s);
      $("legend").innerHTML =
        "MTUM drawdown <b>" + fmtPct(v && v.value) + "</b>" +
        " · <span class='muted'>" + fmtDate(param.time) + "</span>";
    });
    setSignalLegend();
  }

  function setSignalLegend() {
    const c = state.payload.signal.current;
    $("legend").innerHTML =
      "MTUM drawdown <b>" + fmtPct(c.drawdown) + "</b>" +
      " · <span style='color:" + (c.state === "Risk-off" ? COLORS.stop : COLORS.recovery) + "'>" + c.state + "</span>" +
      " · high <b>" + (c.high ? c.high.toFixed(2) : "—") + "</b>";
  }

  function renderDrawdown(chart) {
    const p = state.payload;
    const b = chart.addLineSeries({ color: COLORS.spy, lineWidth: 1, priceLineVisible: false, lastValueVisible: true, title: "SPY", priceFormat: pctFormat() });
    renderBuyHold(chart, p.drawdown.buyHold, fmtPct, "Max drawdown", pctFormat());
    const s = chart.addBaselineSeries({
      baseValue: { type: "price", price: 0 },
      topLineColor: "rgba(0,194,168,.9)",
      topFillColor1: "rgba(0,194,168,.08)",
      topFillColor2: "rgba(0,194,168,.02)",
      bottomLineColor: COLORS.strategy,
      bottomFillColor1: "rgba(0,194,168,.04)",
      bottomFillColor2: "rgba(0,194,168,.13)",
      lineWidth: STRATEGY_LINE_WIDTH,
      visible: state.strategyVisible,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "Strategy",
      priceFormat: pctFormat(),
    });
    const f = chart.addLineSeries({ color: COLORS.static, lineWidth: 1, lineStyle: LightweightCharts.LineStyle.LargeDashed, priceLineVisible: false, lastValueVisible: false, title: "Static mix", priceFormat: pctFormat() });
    state.strategySeries = s;
    s.setData(p.drawdown.strategy);
    f.setData(p.drawdown.static);
    b.setData(p.drawdown.spy);
    chart.applyOptions({ localization: { priceFormatter: (v) => (v * 100).toFixed(0) + "%" } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setDrawdownLegend(); return; }
      const sv = param.seriesData.get(s), fv = param.seriesData.get(f), bv = param.seriesData.get(b);
      $("legend").innerHTML =
        "<span style='color:" + COLORS.strategy + "'>Strategy</span> <b>" + fmtPct(sv && sv.value) + "</b>" +
        " · <span style='color:" + COLORS.static + "'>Static mix</span> <b>" + fmtPct(fv && fv.value) + "</b>" +
        " · <span style='color:" + COLORS.spy + "'>SPY</span> <b>" + fmtPct(bv && bv.value) + "</b>" +
        " · <span class='muted'>" + fmtDate(param.time) + "</span>";
    });
    setDrawdownLegend();
  }

  function setDrawdownLegend() {
    const m = state.payload.drawdown.max;
    $("legend").innerHTML =
      "Max drawdown · <span style='color:" + COLORS.strategy + "'>Strategy</span> <b>" + fmtPct(m.strategy) + "</b>" +
      " · <span style='color:" + COLORS.static + "'>Static mix</span> <b>" + fmtPct(m.static) + "</b>" +
      " · <span style='color:" + COLORS.spy + "'>SPY</span> <b>" + fmtPct(m.spy) + "</b>";
  }

  function renderRolling(chart) {
    const p = state.payload;
    if (p.rolling.summary.windows === 0) {
      $("legend").textContent = "";
      const notice = document.createElement("div");
      notice.className = "loading";
      notice.textContent = "24-month returns need at least 505 trading closes.";
      $("chart").appendChild(notice);
      return;
    }
    const b = chart.addLineSeries({ color: COLORS.spy, lineWidth: 1, priceLineVisible: false, lastValueVisible: true, title: "SPY", priceFormat: pctFormat() });
    renderBuyHold(chart, p.rolling.buyHold, fmtPct, "Median", pctFormat());
    const s = chart.addLineSeries({ color: COLORS.strategy, lineWidth: STRATEGY_LINE_WIDTH, visible: state.strategyVisible, priceLineVisible: false, lastValueVisible: true, title: "Strategy", priceFormat: pctFormat() });
    const f = chart.addLineSeries({ color: COLORS.static, lineWidth: 1, lineStyle: LightweightCharts.LineStyle.LargeDashed, priceLineVisible: false, lastValueVisible: false, title: "Static mix", priceFormat: pctFormat() });
    state.strategySeries = s;
    s.setData(p.rolling.strategy);
    f.setData(p.rolling.static);
    b.setData(p.rolling.spy);
    addBaseline(chart, s, 0, "0%");
    chart.applyOptions({ localization: { priceFormatter: (v) => (v * 100).toFixed(0) + "%" } });
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setRollingLegend(); return; }
      const sv = param.seriesData.get(s), fv = param.seriesData.get(f), bv = param.seriesData.get(b);
      $("legend").innerHTML =
        "<span style='color:" + COLORS.strategy + "'>Strategy</span> <b>" + fmtPct(sv && sv.value) + "</b>" +
        " · <span style='color:" + COLORS.static + "'>Static mix</span> <b>" + fmtPct(fv && fv.value) + "</b>" +
        " · <span style='color:" + COLORS.spy + "'>SPY</span> <b>" + fmtPct(bv && bv.value) + "</b>" +
        " · <span class='muted'>" + fmtDate(param.time) + "</span>";
    });
    setRollingLegend();
  }

  function setRollingLegend() {
    const r = state.payload.rolling.summary;
    $("legend").innerHTML =
      "<span style='color:" + COLORS.strategy + "'>Strategy</span> · Median <b>" + fmtPct(r.strategy["Median"]) + "</b>" +
      " · Worst <b>" + fmtPct(r.strategy["Worst"]) + "</b>" +
      " · Best <b>" + fmtPct(r.strategy["Best"]) + "</b>" +
      " · <span class='muted'>" + r.windows.toLocaleString() + " windows</span>";
  }

  function render() {
    const p = state.payload;
    if (!p || !window.LightweightCharts) return;
    const chart = createChart();
    if (!chart) return;

    const view = state.view;
    const titles = {
      growth: "Growth of $1",
      price: p.prices.ticker + " price and executed trades",
      weights: "Momentum vs low-vol weight",
      signal: "Momentum drawdown and stop",
      drawdown: "Drawdown from peak",
      rolling: "Rolling 24-month return",
    };
    const notes = {
      growth: "Teal = strategy (net) · orange dashed = static mix · gray = SPY" + (state.log ? " · log scale" : " · linear scale"),
      price: "Adjusted OHLC · " + p.prices.mode + "; full log in Trades & costs",
      weights: "Daily weights after each rebalance · MTUM vs USMV",
      signal: "MTUM month-end close vs its trailing high · dashed lines = stop and re-risk",
      drawdown: "Negative values are declines from the previous peak",
      rolling: "Overlapping 504-trading-day returns; windows are not independent",
    };
    const viewNotes = {
      growth: "All series start at 1",
      price: "Selected ETF only",
      weights: "MTUM vs USMV",
      signal: "Drawdown stop",
      drawdown: "Peak-to-trough",
      rolling: "24-month horizon",
    };
    $("chartTitle").textContent = titles[view] || "";
    $("chartNote").textContent = notes[view] || "";
    $("logBtn").style.display = view === "growth" ? "" : "none";
    $("viewNote").textContent = viewNotes[view] || "";
    $("strategySub").textContent =
      p.params.mtum_weight + "% MTUM · " + p.params.derisk + "/" + p.params.rerisk + "% stop · " +
      p.params.cost.toFixed(0) + " bps · t+" + p.params.lag;

    state.strategySeries = null;
    state.buyHoldSeries = [];
    if (view === "growth") renderGrowth(chart);
    else if (view === "price") renderPrice(chart);
    else if (view === "weights") renderWeights(chart);
    else if (view === "signal") renderSignal(chart);
    else if (view === "drawdown") renderDrawdown(chart);
    else renderRolling(chart);
    $("strategyToggle").hidden = !state.strategySeries;
    $("buyHoldToggle").hidden = !state.buyHoldSeries.length;
    $("buyHoldLegend").hidden = !state.buyHoldSeries.length || !state.buyHoldVisible;

    $("dataDate").textContent = p.meta.sampleShort;
    $("statsLine").textContent =
      "CAGR " + fmtPct(p.metrics.CAGR, 2) + " · Vol " + fmtPct(p.metrics.Volatility, 2) +
      " · Sharpe " + fmtNumber(p.metrics.Sharpe) + " · Beta " + fmtNumber(p.metrics.Beta) +
      " · Max DD " + fmtPct(p.metrics.MaxDrawdown, 2);
    applyRange();
  }

  /* ------------------------------------------------------------------ */
  /* controls / boot                                                     */
  /* ------------------------------------------------------------------ */
  function bind() {
    const buyHoldToggle = $("buyHoldToggle");
    buyHoldToggle.addEventListener("click", () => {
      state.buyHoldVisible = !state.buyHoldVisible;
      for (const series of state.buyHoldSeries) {
        series.applyOptions({ visible: state.buyHoldVisible });
      }
      buyHoldToggle.classList.toggle("active", state.buyHoldVisible);
      buyHoldToggle.setAttribute("aria-pressed", String(state.buyHoldVisible));
      $("buyHoldLegend").hidden = !state.buyHoldVisible;
    });
    const strategyToggle = $("strategyToggle");
    strategyToggle.addEventListener("click", () => {
      if (!state.strategySeries) return;
      state.strategyVisible = !state.strategyVisible;
      state.strategySeries.applyOptions({ visible: state.strategyVisible });
      strategyToggle.textContent = state.strategyVisible ? "Hide strategy" : "Show strategy";
    });
    document.querySelectorAll("#viewbar button").forEach((b) => {
      b.addEventListener("click", () => {
        if (state.view === b.dataset.view) return;
        document.querySelectorAll("#viewbar button").forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
        state.view = b.dataset.view;
        render();
      });
    });
    document.querySelectorAll("#rangeGroup button").forEach((b) => {
      b.addEventListener("click", () => {
        state.range = b.dataset.range;
        applyRange();
      });
    });
    $("logBtn").addEventListener("click", () => {
      state.log = !state.log;
      $("logBtn").classList.toggle("active", state.log);
      if (state.chart && state.view === "growth") {
        state.chart.priceScale("right").applyOptions({
          mode: state.log ? LightweightCharts.PriceScaleMode.Logarithmic : LightweightCharts.PriceScaleMode.Normal,
        });
        $("chartNote").textContent =
          "Teal = strategy (net) · orange dashed = static mix · gray = SPY" +
          (state.log ? " · log scale" : " · linear scale");
      }
    });
    window.addEventListener("resize", () => {
      if (state.chart) {
        const el = $("chart");
        state.chart.applyOptions({ width: el.clientWidth, height: el.clientHeight });
        applyRange();
      }
    });
    $("logBtn").classList.toggle("active", state.log);
  }

  function keepSidebarOpen() {
    try {
      const doc = window.parent.document;
      const sidebar = doc.querySelector('[data-testid="stSidebar"]');
      if (!sidebar || sidebar.getBoundingClientRect().width >= 50) return;
      const button = doc.querySelector('[data-testid="stExpandSidebarButton"]');
      if (button) button.click();
    } catch (e) {
      /* The component can also run outside the Streamlit page. */
    }
  }

  function pinSidebar() {
    keepSidebarOpen();
    setTimeout(keepSidebarOpen, 150);
    setTimeout(keepSidebarOpen, 600);
  }

  function applyPayload(payload) {
    state.payload = payload;
    render();
    pinSidebar();
  }

  window.addEventListener("message", (event) => {
    const data = event.data;
    if (!data || data.type !== "streamlit:render") return;
    const payload = data.args && data.args.payload;
    if (payload) applyPayload(payload);
  });

  function boot() {
    window.parent.postMessage({ isStreamlitMessage: true, type: "streamlit:componentReady", apiVersion: 1 }, "*");
    setFrameHeight();
    bind();
    pinSidebar();
    const el = $("chart");
    if (el && !el.dataset.ready) {
      el.dataset.ready = "1";
      el.innerHTML = '<div class="loading">Loading strategy…</div>';
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
