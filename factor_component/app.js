/* Momentum × Low Vol chart component */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const COLORS = {
    strategy: "#007269",
    static: "#a95421",
    spy: "#67655c",
    mtum: "#285c9c",
    usmv: "#784e9c",
    stop: "#a83f37",
    recovery: "#197653",
  };
  const STRATEGY_LINE_WIDTH = 2;
  const BUY_HOLD_COLORS = { MTUM: COLORS.mtum, USMV: COLORS.usmv };
  const GROWTH_LABELS = {
    strategy: "Strategy",
    static: "Static mix",
    spy: "SPY",
    mtum: "MTUM",
    usmv: "USMV",
  };
  const state = {
    payload: null, view: "growth", range: "max", log: true, chart: null, ro: null, presets: {},
    growthSeries: {},
    growthVisibility: { strategy: true, static: true, spy: true, mtum: false, usmv: false },
    strategySeries: null, buyHoldSeries: [], buyHoldVisible: false,
  };

  function fmtPct(v, digits) {
    if (v == null || !isFinite(v)) return "—";
    return (v * 100).toFixed(digits == null ? 1 : digits) + "%";
  }
  function fmtX(v) {
    if (v == null || !isFinite(v)) return "—";
    return v.toFixed(2) + "x";
  }
  function utcDate(time) {
    if (typeof time === "string") return new Date(time + "T00:00:00Z");
    if (typeof time === "number") return new Date(time * 1000);
    if (time && time.year) return new Date(Date.UTC(time.year, time.month - 1, time.day));
    return null;
  }
  function fmtDate(time) {
    const date = utcDate(time);
    if (!date || isNaN(date.getTime())) return "";
    return date.getUTCDate() + " " + MONTHS[date.getUTCMonth()] + " " + date.getUTCFullYear();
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
  function tickLabel(time, tickType) {
    const date = utcDate(time);
    if (!date || isNaN(date.getTime())) return null;
    const types = LightweightCharts.TickMarkType;
    const year = String(date.getUTCFullYear());
    const month = MONTHS[date.getUTCMonth()];
    if (tickType === types.Year) return year;
    if (tickType === types.Month) return month + " '" + year.slice(-2);
    if (tickType === types.DayOfMonth) return month + " " + date.getUTCDate();
    return null;
  }

  function setFrameHeight() {
    window.parent.postMessage({ isStreamlitMessage: true, type: "streamlit:setFrameHeight", height: 530 }, "*");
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

    const palette = getComputedStyle(document.documentElement);
    const surface = palette.getPropertyValue("--bg").trim();
    const ink = palette.getPropertyValue("--text").trim();
    const muted = palette.getPropertyValue("--muted").trim();
    const border = palette.getPropertyValue("--border").trim();
    const grid = palette.getPropertyValue("--grid").trim();
    const chart = LightweightCharts.createChart(el, {
      width: el.clientWidth,
      height: el.clientHeight,
      layout: {
        background: { type: LightweightCharts.ColorType.Solid, color: surface },
        textColor: muted,
        fontSize: 11,
        fontFamily: "Inter, Segoe UI, system-ui, sans-serif",
        attributionLogo: true,
      },
      grid: { vertLines: { color: grid }, horzLines: { color: grid } },
      crosshair: {
        mode: LightweightCharts.CrosshairMode.Normal,
        vertLine: { color: muted, width: 1, style: LightweightCharts.LineStyle.Dashed, labelBackgroundColor: ink },
        horzLine: { color: muted, width: 1, style: LightweightCharts.LineStyle.Dashed, labelVisible: false },
      },
      rightPriceScale: { borderColor: border, scaleMargins: { top: 0.12, bottom: 0.09 } },
      timeScale: {
        borderColor: border,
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
      handleScale: { axisPressedMouseMove: true, axisDoubleClickReset: false, mouseWheel: true, pinch: true },
      localization: {
        timeFormatter: fmtDate,
        priceFormatter: (v) => v.toFixed(2),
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
    if (state.view === "price") return p.prices[$("priceTicker").value].candles;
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
      color: COLORS.spy,
      lineWidth: 1,
      lineStyle: LightweightCharts.LineStyle.Dashed,
      axisLabelVisible: false,
      title: title || "",
    });
  }

  function trackAxisValues(chart, seriesList) {
    const labels = seriesList.map((series) => {
      const options = series.options();
      const label = series.createPriceLine({
        price: 0, title: options.title, lineVisible: false, axisLabelVisible: false,
      });
      return { series, options, label };
    });
    let previousBar = null;
    chart.subscribeCrosshairMove((param) => {
      const bar = param.time == null ? null : param.logical ?? null;
      if (bar === previousBar) return;
      const hovering = bar !== null;
      const changedMode = hovering !== (previousBar !== null);
      previousBar = bar;

      for (const { series, options, label } of labels) {
        if (changedMode) {
          series.applyOptions({
            title: hovering ? "" : options.title,
            lastValueVisible: !hovering && options.lastValueVisible,
            priceLineVisible: !hovering && options.priceLineVisible,
          });
        }
        const point = hovering ? param.seriesData.get(series) : undefined;
        const value = point?.close ?? point?.value;
        if (!Number.isFinite(value)) {
          label.applyOptions({ axisLabelVisible: false });
          continue;
        }
        const color = point.close == null
          ? point.color ?? options.color ?? options.bottomLineColor
          : point.close >= point.open ? options.upColor : options.downColor;
        label.applyOptions({ price: value, color, axisLabelVisible: true });
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* views                                                               */
  /* ------------------------------------------------------------------ */
  function renderBuyHold(chart, data, summaryLabel) {
    if (!data) return;
    const holdings = Object.entries(BUY_HOLD_COLORS).map(([ticker, color]) => {
      const series = chart.addLineSeries({
        color, lineWidth: 1, visible: state.buyHoldVisible,
        priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false,
        priceFormat: pctFormat(),
      });
      series.setData(data[ticker].points);
      return { ticker, color, series };
    });
    state.buyHoldSeries = holdings.map(({ series }) => series);

    function updateLegend(param) {
      const hovering = Boolean(param && param.time);
      const labels = holdings.map(({ ticker, color, series }) => {
        const value = hovering ? param.seriesData.get(series)?.value : data[ticker].summary;
        return "<span style='color:" + color + "'>" + ticker + "</span> <b>" + fmtPct(value) + "</b>";
      });
      $("buyHoldLegend").innerHTML = (hovering ? "" : summaryLabel + " · ") + labels.join(" · ");
    }
    chart.subscribeCrosshairMove(updateLegend);
    updateLegend();
  }

  function renderGrowth(chart) {
    const { growth } = state.payload;
    // Draw the static mix over the strategy, with gaps that reveal the teal line.
    const curves = {
      spy: { points: growth.spy, summary: growth.final.spy },
      mtum: growth.buyHold?.MTUM,
      usmv: growth.buyHold?.USMV,
      strategy: { points: growth.strategy, summary: growth.final.strategy },
      static: { points: growth.static, summary: growth.final.static },
    };
    for (const [key, curve] of Object.entries(curves)) {
      if (!curve?.points?.length) continue;
      const axisValue = key === "strategy" || key === "spy";
      const series = chart.addLineSeries({
        color: COLORS[key],
        lineWidth: key === "strategy" ? STRATEGY_LINE_WIDTH : 1,
        lineStyle: key === "static" ? LightweightCharts.LineStyle.LargeDashed : LightweightCharts.LineStyle.Solid,
        visible: state.growthVisibility[key],
        priceLineVisible: false,
        lastValueVisible: axisValue,
        crosshairMarkerVisible: key !== "mtum" && key !== "usmv",
        title: axisValue ? GROWTH_LABELS[key] : "",
      });
      series.setData(curve.points);
      state.growthSeries[key] = { series, summary: curve.summary };
    }
    for (const input of $("growthOptions").querySelectorAll("input")) {
      input.disabled = !state.growthSeries[input.value];
      input.checked = !input.disabled && state.growthVisibility[input.value];
    }
    const strategy = state.growthSeries.strategy?.series;
    const spy = state.growthSeries.spy?.series;
    if (strategy) addBaseline(chart, strategy, 1.0, "1.0x");
    chart.priceScale("right").applyOptions({
      mode: state.log ? LightweightCharts.PriceScaleMode.Logarithmic : LightweightCharts.PriceScaleMode.Normal,
    });
    chart.applyOptions({ localization: { priceFormatter: (v) => v.toFixed(2) + "x" } });
    trackAxisValues(chart, [strategy, spy].filter(Boolean));
    chart.subscribeCrosshairMove(setGrowthLegend);
    setGrowthLegend();
  }

  function setGrowthLegend(param) {
    const legend = $("legend");
    const labels = [];
    for (const [key, label] of Object.entries(GROWTH_LABELS)) {
      const curve = state.growthSeries[key];
      if (!curve || !state.growthVisibility[key]) continue;
      const value = param?.time ? param.seriesData.get(curve.series)?.value : curve.summary;
      labels.push("<span style='color:" + COLORS[key] + "'>" + label + "</span> <b>" + fmtX(value) + "</b>");
    }
    if (!labels.length) {
      legend.textContent = "Select an equity curve to display.";
      return;
    }
    if (param?.time) labels.push("<span class='muted'>" + fmtDate(param.time) + "</span>");
    legend.innerHTML = labels.join(" · ");
  }

  function renderPrice(chart) {
    const ticker = $("priceTicker").value;
    const prices = state.payload.prices[ticker];
    const trades = $("showAllTrades").checked
      ? prices.trades
      : prices.trades.filter((trade) => trade.regimeChange);
    const candles = chart.addCandlestickSeries({
      upColor: COLORS.recovery,
      downColor: COLORS.stop,
      borderVisible: false,
      wickUpColor: COLORS.recovery,
      wickDownColor: COLORS.stop,
      priceLineVisible: true,
      priceLineColor: COLORS.mtum,
      priceLineStyle: LightweightCharts.LineStyle.Dotted,
      priceFormat: { type: "price", precision: 2, minMove: 0.01 },
    });
    candles.setData(prices.candles);
    const markers = trades.map((t) => ({
      time: t.execDate,
      position: t.action === "buy" ? "belowBar" : "aboveBar",
      color: t.action === "buy" ? COLORS.recovery : COLORS.stop,
      shape: t.action === "buy" ? "arrowUp" : "arrowDown",
      text: "",
      size: 1,
    }));
    candles.setMarkers(markers);
    const tradeByDate = {};
    for (const t of trades) tradeByDate[t.execDate] = t;
    chart.applyOptions({ localization: { priceFormatter: (v) => v.toFixed(2) } });
    trackAxisValues(chart, [candles]);
    chart.subscribeCrosshairMove((param) => {
      if (!param.time) { setPriceLegend(ticker, prices.candles, trades); return; }
      const c = param.seriesData.get(candles);
      if (c) {
        const trade = tradeByDate[timeKey(param.time)];
        const tradeText = trade
          ? " · <span style='color:" + (trade.action === "buy" ? COLORS.recovery : COLORS.stop) + "'>" +
            trade.action.toUpperCase() + " @ " + trade.price.toFixed(2) + "</span>"
          : "";
        $("legend").innerHTML =
          "O <b>" + c.open.toFixed(2) + "</b> H <b>" + c.high.toFixed(2) + "</b> L <b>" + c.low.toFixed(2) +
          "</b> C <b>" + c.close.toFixed(2) + "</b>" + tradeText +
          " · <span class='muted'>" + fmtDate(param.time) + "</span>";
      } else {
        setPriceLegend(ticker, prices.candles, trades);
      }
    });
    setPriceLegend(ticker, prices.candles, trades);
  }

  function setPriceLegend(ticker, candles, trades) {
    const last = candles[candles.length - 1];
    const buys = trades.filter((t) => t.action === "buy").length;
    const sells = trades.filter((t) => t.action === "sell").length;
    $("legend").innerHTML =
      "<b>" + ticker + "</b> " + (last ? last.close.toFixed(2) : "—") +
      " · <span style='color:" + COLORS.strategy + "'>" + buys + " buys</span>" +
      " / <span style='color:" + COLORS.stop + "'>" + sells + " sells</span>";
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
    trackAxisValues(chart, [m, u]);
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
    trackAxisValues(chart, [s]);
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
    renderBuyHold(chart, p.drawdown.buyHold, "Max drawdown");
    const s = chart.addBaselineSeries({
      baseValue: { type: "price", price: 0 },
      topLineColor: COLORS.strategy,
      topFillColor1: "rgba(0,114,105,.08)",
      topFillColor2: "rgba(0,114,105,.02)",
      bottomLineColor: COLORS.strategy,
      bottomFillColor1: "rgba(0,114,105,.04)",
      bottomFillColor2: "rgba(0,114,105,.12)",
      lineWidth: STRATEGY_LINE_WIDTH,
      visible: state.growthVisibility.strategy,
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
    trackAxisValues(chart, [s, b]);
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
    renderBuyHold(chart, p.rolling.buyHold, "Median");
    const s = chart.addLineSeries({ color: COLORS.strategy, lineWidth: STRATEGY_LINE_WIDTH, visible: state.growthVisibility.strategy, priceLineVisible: false, lastValueVisible: true, title: "Strategy", priceFormat: pctFormat() });
    const f = chart.addLineSeries({ color: COLORS.static, lineWidth: 1, lineStyle: LightweightCharts.LineStyle.LargeDashed, priceLineVisible: false, lastValueVisible: false, title: "Static mix", priceFormat: pctFormat() });
    state.strategySeries = s;
    s.setData(p.rolling.strategy);
    f.setData(p.rolling.static);
    b.setData(p.rolling.spy);
    addBaseline(chart, s, 0, "0%");
    chart.applyOptions({ localization: { priceFormatter: (v) => (v * 100).toFixed(0) + "%" } });
    trackAxisValues(chart, [s, b]);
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
      price: $("priceTicker").value + " price and executed trades",
      weights: "Momentum vs low-vol weight",
      signal: "Momentum drawdown and stop",
      drawdown: "Drawdown from peak",
      rolling: "Rolling 24-month return",
    };
    const notes = {
      growth: "All series start at $1. Strategy returns are net of trading costs.",
      price: ($("showAllTrades").checked ? "All scheduled rebalance trades" : "Regime-change trades") +
        " · Adjusted OHLC · Full log in Trades & costs",
      weights: "Daily weights after each rebalance · MTUM vs USMV",
      signal: "MTUM close at each signal vs its trailing month-end high · dashed lines = stop and re-risk",
      drawdown: "Negative values are declines from the previous peak",
      rolling: "Returns cover overlapping 504-trading-day windows",
    };
    $("chartTitle").textContent = titles[view] || "";
    $("chartNote").textContent = notes[view] || "";
    $("logBtn").hidden = view !== "growth";
    $("growthOptions").hidden = view !== "growth";
    const priceOptions = $("priceOptions");
    priceOptions.hidden = view !== "price";
    if (priceOptions.hidden) priceOptions.open = false;

    state.growthSeries = {};
    state.strategySeries = null;
    state.buyHoldSeries = [];
    if (view === "growth") renderGrowth(chart);
    else if (view === "price") renderPrice(chart);
    else if (view === "weights") renderWeights(chart);
    else if (view === "signal") renderSignal(chart);
    else if (view === "drawdown") renderDrawdown(chart);
    else renderRolling(chart);
    $("strategyToggle").hidden = !state.strategySeries;
    $("strategyToggle").textContent = state.growthVisibility.strategy ? "Hide strategy" : "Show strategy";
    $("buyHoldToggle").hidden = !state.buyHoldSeries.length;
    $("buyHoldLegend").hidden = !state.buyHoldSeries.length || !state.buyHoldVisible;

    applyRange();
  }

  /* ------------------------------------------------------------------ */
  /* controls / boot                                                     */
  /* ------------------------------------------------------------------ */
  function sendCurveSelection() {
    window.parent.postMessage({
      isStreamlitMessage: true,
      type: "streamlit:setComponentValue",
      dataType: "json",
      value: Object.keys(GROWTH_LABELS).filter((key) => state.growthVisibility[key]),
    }, "*");
  }

  function bind() {
    $("chart").addEventListener("dblclick", (event) => {
      if (event.target.closest("a")) return;
      state.range = "max";
      applyRange();
    });
    const priceOptions = $("priceOptions");
    $("priceOptionsForm").addEventListener("change", render);
    document.addEventListener("click", (event) => {
      if (!priceOptions.contains(event.target)) priceOptions.open = false;
    });
    priceOptions.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && priceOptions.open) {
        event.preventDefault();
        priceOptions.open = false;
        priceOptions.querySelector("summary").focus();
      }
    });
    const growthOptions = $("growthOptions");
    for (const [key, label] of Object.entries(GROWTH_LABELS)) {
      const input = document.createElement("input");
      input.type = "checkbox";
      input.value = key;
      input.style.accentColor = COLORS[key];
      input.addEventListener("change", () => {
        state.growthVisibility[key] = input.checked;
        state.growthSeries[key]?.series.applyOptions({ visible: input.checked });
        setGrowthLegend();
        sendCurveSelection();
      });
      const option = document.createElement("label");
      option.append(input, label);
      growthOptions.append(option);
    }
    const buyHoldToggle = $("buyHoldToggle");
    buyHoldToggle.addEventListener("click", () => {
      state.buyHoldVisible = !state.buyHoldVisible;
      for (const series of state.buyHoldSeries) {
        series.applyOptions({ visible: state.buyHoldVisible });
      }
      buyHoldToggle.setAttribute("aria-pressed", String(state.buyHoldVisible));
      $("buyHoldLegend").hidden = !state.buyHoldVisible;
    });
    const strategyToggle = $("strategyToggle");
    strategyToggle.addEventListener("click", () => {
      if (!state.strategySeries) return;
      const visible = !state.growthVisibility.strategy;
      state.growthVisibility.strategy = visible;
      state.strategySeries.applyOptions({ visible });
      strategyToggle.textContent = visible ? "Hide strategy" : "Show strategy";
      sendCurveSelection();
    });
    const viewButtons = document.querySelectorAll("#viewbar button");
    viewButtons.forEach((button) => {
      button.addEventListener("click", () => {
        if (state.view === button.dataset.view) return;
        state.view = button.dataset.view;
        viewButtons.forEach((item) => {
          const active = item === button;
          item.classList.toggle("active", active);
          item.setAttribute("aria-pressed", String(active));
        });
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
      $("logBtn").setAttribute("aria-pressed", String(state.log));
      if (state.chart && state.view === "growth") {
        state.chart.priceScale("right").applyOptions({
          mode: state.log ? LightweightCharts.PriceScaleMode.Logarithmic : LightweightCharts.PriceScaleMode.Normal,
        });
      }
    });
    window.addEventListener("resize", () => {
      if (state.chart) {
        const el = $("chart");
        state.chart.applyOptions({ width: el.clientWidth, height: el.clientHeight });
        applyRange();
      }
    });
  }

  function applyPayload(payload, selectedCurves) {
    // Reruns can arrive after another toggle, so only restore selection on mount.
    if (!state.payload && Array.isArray(selectedCurves)) {
      for (const key of Object.keys(GROWTH_LABELS)) {
        state.growthVisibility[key] = selectedCurves.includes(key);
      }
    }
    if (state.chart && JSON.stringify(payload) === JSON.stringify(state.payload)) return;
    if (state.payload?.priceOptionsRevision !== payload.priceOptionsRevision) {
      $("priceOptionsForm").reset();
      $("priceOptions").open = false;
    }
    state.payload = payload;
    render();
  }

  window.addEventListener("message", (event) => {
    const data = event.data;
    if (!data || data.type !== "streamlit:render") return;
    const { payload, selectedCurves } = data.args || {};
    if (payload) applyPayload(payload, selectedCurves);
  });

  function boot() {
    window.parent.postMessage({ isStreamlitMessage: true, type: "streamlit:componentReady", apiVersion: 1 }, "*");
    setFrameHeight();
    bind();
    const el = $("chart");
    if (el && !el.dataset.ready) {
      el.dataset.ready = "1";
      el.innerHTML = '<div class="loading">Loading strategy…</div>';
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
