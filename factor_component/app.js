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
  const COMPARISON_VIEWS = ["growth", "drawdown", "rolling", "distribution"];
  const SERIES_LABELS = {
    strategy: "Strategy",
    static: "Static mix",
    spy: "SPY",
    mtum: "MTUM",
    usmv: "USMV",
  };
  const state = {
    payload: null, view: "growth", range: "max", log: true, chart: null, ro: null, presets: {},
    showRebalanceTrades: false,
    comparison: {},
    visibility: { strategy: true, static: true, spy: true, mtum: false, usmv: false },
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

  // The distribution uses numeric return-bin centers on the horizontal scale.
  class ReturnBinScale {
    options() { return this.chartOptions; }
    setOptions(options) { this.chartOptions = options; }
    preprocessData() {}
    updateFormatter() {}
    createConverterToInternalObj() { return (center) => center; }
    convertHorzItemToInternal(center) { return center; }
    key(center) { return center; }
    cacheKey(center) { return center; }
    formatHorzItem(center) { return `${center}%`; }
    formatTickmark(mark) { return this.formatHorzItem(mark.time); }
    maxTickMarkWeight(marks) {
      return marks.reduce((weight, mark) => Math.max(weight, mark.weight), 0);
    }
    fillWeightsForPoints(points, start) {
      for (let index = start; index < points.length; index += 1) {
        points[index].timeWeight = points[index].time % 10 === 0 ? 2 : 1;
      }
    }
  }

  function setFrameHeight() {
    const height = state.view === "distribution" ? 330 : 530;
    window.parent.postMessage({ isStreamlitMessage: true, type: "streamlit:setFrameHeight", height }, "*");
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
    const distribution = state.view === "distribution";
    const options = {
      width: el.clientWidth,
      height: el.clientHeight,
      layout: {
        background: { type: LightweightCharts.ColorType.Solid, color: surface },
        textColor: muted,
        fontSize: 11,
        fontFamily: getComputedStyle(document.body).fontFamily,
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
        timeFormatter: distribution ? undefined : fmtDate,
        priceFormatter: (v) => v.toFixed(2),
      },
    };
    const chart = distribution
      ? LightweightCharts.createChartEx(el, new ReturnBinScale(), options)
      : LightweightCharts.createChart(el, options);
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
    if (state.view === "price") return p.prices[$("priceTicker").value]?.candles || [];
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
    const scale = state.chart.timeScale();
    if (state.view === "distribution") {
      state.chart.priceScale("right").applyOptions({ autoScale: true });
      scale.fitContent();
      return;
    }
    const series = activeSeries();
    if (!series.length) return;
    state.presets = presetRanges(series);
    if (state.range === "max") {
      state.chart.priceScale("right").applyOptions({ autoScale: true });
      scale.fitContent();
    } else {
      scale.setVisibleLogicalRange(state.presets[state.range]);
    }
    syncRangeButtons(scale.getVisibleLogicalRange());
  }

  function addBaseline(series, value, title) {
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
      const endTitle = options.lastValueVisible ? options.title : "";
      const label = series.createPriceLine({
        price: 0, title: options.title, lineVisible: false, axisLabelVisible: false,
      });
      if (endTitle !== options.title) series.applyOptions({ title: endTitle });
      return { series, options, endTitle, label };
    });
    let previousBar = null;
    chart.subscribeCrosshairMove((param) => {
      const bar = param.time == null ? null : param.logical ?? null;
      if (bar === previousBar) return;
      const hovering = bar !== null;
      const changedMode = hovering !== (previousBar !== null);
      previousBar = bar;

      for (const { series, options, endTitle, label } of labels) {
        if (changedMode) {
          series.applyOptions({
            title: hovering ? "" : endTitle,
            lastValueVisible: !hovering && options.lastValueVisible,
            priceLineVisible: !hovering && options.priceLineVisible,
          });
        }
        // The chart hides labels with their series. Keep hidden values current for toggles.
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
  function legendValue(label, color, value) {
    const name = "<span style='color:" + color + "'>" + label + "</span>";
    return value == null ? name : name + " <b>" + value + "</b>";
  }

  function showLegend(labels, time) {
    if (time != null) {
      const distribution = state.view === "distribution";
      const halfWidth = distribution ? state.payload.distribution.binWidth / 2 : 0;
      const label = distribution ? `${time - halfWidth}% to ${time + halfWidth}% return` : fmtDate(time);
      labels.push("<span class='muted'>" + label + "</span>");
    }
    $("legend").innerHTML = labels.join(" · ");
  }

  function renderComparison(chart) {
    const view = state.view;
    const data = state.payload[view];
    if (view === "rolling" && data.summary.windows === 0) {
      $("legend").textContent = "";
      const notice = document.createElement("div");
      notice.className = "loading";
      notice.textContent = "24-month returns need at least 505 trading closes.";
      $("chart").appendChild(notice);
      return;
    }

    const distribution = view === "distribution";
    const growth = view === "growth";
    const summary = view === "rolling" ? {
      strategy: data.summary.strategy.Median,
      static: data.summary.static.Median,
      spy: data.summary.spy.Median,
    } : data.final ?? data.max;
    // Put the thin dashed static mix above the strategy when the curves overlap.
    const curves = distribution ? data.curves : {
      spy: { points: data.spy, summary: summary.spy },
      mtum: data.buyHold?.MTUM,
      usmv: data.buyHold?.USMV,
      strategy: { points: data.strategy, summary: summary.strategy },
      static: { points: data.static, summary: summary.static },
    };
    for (const key of ["spy", "mtum", "usmv", "strategy", "static"]) {
      const curve = curves[key];
      if (!curve?.points?.length) continue;
      const options = {
        color: COLORS[key],
        lineWidth: key === "strategy" ? STRATEGY_LINE_WIDTH : 1,
        lineStyle: key === "static" ? LightweightCharts.LineStyle.LargeDashed : LightweightCharts.LineStyle.Solid,
        visible: distribution || state.visibility[key],
        priceLineVisible: false,
        lastValueVisible: !distribution,
        crosshairMarkerVisible: true,
        title: SERIES_LABELS[key],
      };
      if (!growth) options.priceFormat = pctFormat();

      let series;
      if (view === "drawdown" && key === "strategy") {
        series = chart.addBaselineSeries({
          ...options,
          baseValue: { type: "price", price: 0 },
          topLineColor: COLORS.strategy,
          topFillColor1: "rgba(0,114,105,.08)",
          topFillColor2: "rgba(0,114,105,.02)",
          bottomLineColor: COLORS.strategy,
          bottomFillColor1: "rgba(0,114,105,.04)",
          bottomFillColor2: "rgba(0,114,105,.12)",
        });
      } else {
        series = chart.addLineSeries(options);
      }
      series.setData(curve.points);
      state.comparison[key] = { series, summary: curve.summary };
    }
    const strategy = state.comparison.strategy?.series;
    if (growth) {
      if (strategy) addBaseline(strategy, 1, "1.0x");
      chart.priceScale("right").applyOptions({
        mode: state.log ? LightweightCharts.PriceScaleMode.Logarithmic : LightweightCharts.PriceScaleMode.Normal,
      });
    }
    if (view === "rolling" && strategy) addBaseline(strategy, 0, "0%");
    chart.applyOptions({ localization: { priceFormatter: growth ? fmtX : (v) => fmtPct(v, 0) } });
    trackAxisValues(chart, Object.values(state.comparison).map(({ series }) => series));
    chart.subscribeCrosshairMove(setComparisonLegend);
    setComparisonLegend();
  }

  function setComparisonLegend(param) {
    const view = state.view;
    const distribution = view === "distribution";
    const format = view === "growth" ? fmtX : fmtPct;
    const hovered = param?.time != null;
    const labels = [];
    for (const [key, label] of Object.entries(SERIES_LABELS)) {
      const curve = state.comparison[key];
      if (!curve || (!distribution && !state.visibility[key])) continue;
      const value = hovered ? param.seriesData.get(curve.series)?.value : curve.summary;
      labels.push(legendValue(label, COLORS[key], distribution && !hovered ? null : format(value)));
    }
    if (!labels.length) {
      $("legend").textContent = "Select a series to display.";
      return;
    }
    if (!hovered && view === "drawdown") labels.unshift("Max drawdown");
    if (!hovered && view === "rolling") {
      const { summary } = state.payload.rolling;
      labels.unshift("Median");
      if (state.visibility.strategy) {
        labels.push("Strategy range <b>" + fmtPct(summary.strategy.Worst) +
          " to " + fmtPct(summary.strategy.Best) + "</b>");
      }
      labels.push("<span class='muted'>" + summary.windows.toLocaleString() + " windows</span>");
    }
    showLegend(labels, param?.time);
  }

  function renderPrice(chart) {
    const ticker = $("priceTicker").value;
    const prices = state.payload.prices[ticker];
    const trades = state.showRebalanceTrades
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

  function render() {
    if (!state.payload || !window.LightweightCharts) return;
    const chart = createChart();
    if (!chart) return;

    const view = state.view;
    const comparison = COMPARISON_VIEWS.includes(view);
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
      price: (state.showRebalanceTrades ? "All scheduled rebalance trades" : "Regime-change trades") +
        " · Adjusted OHLC · Full log in Trades & costs",
      weights: "Daily weights after each rebalance · MTUM vs USMV",
      signal: "MTUM close at each signal vs its trailing month-end high · dashed lines = stop and re-risk",
      drawdown: "Negative values are declines from the previous peak",
      rolling: "Returns cover overlapping 504-trading-day windows",
    };
    $("chartTitle").textContent = titles[view] || "";
    $("chartNote").textContent = notes[view] || "";
    $("logBtn").hidden = view !== "growth";
    const seriesOptions = $("seriesOptions");
    seriesOptions.hidden = !comparison || view === "distribution";
    const priceOptions = $("priceOptions");
    priceOptions.hidden = view !== "price";
    if (priceOptions.hidden) priceOptions.open = false;
    const rebalanceTrades = $("rebalanceTradesBtn");
    rebalanceTrades.hidden = priceOptions.hidden;
    rebalanceTrades.setAttribute("aria-pressed", String(state.showRebalanceTrades));

    state.comparison = {};
    if (comparison) {
      renderComparison(chart);
      for (const input of seriesOptions.querySelectorAll("input")) {
        input.disabled = !state.comparison[input.value];
        input.checked = state.visibility[input.value];
      }
    } else if (view === "price") {
      renderPrice(chart);
    } else if (view === "weights") {
      renderWeights(chart);
    } else {
      renderSignal(chart);
    }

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
      value: Object.keys(SERIES_LABELS).filter((key) => state.visibility[key]),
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
    $("rebalanceTradesBtn").addEventListener("click", () => {
      state.showRebalanceTrades = !state.showRebalanceTrades;
      render();
    });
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
    const seriesOptions = $("seriesOptions");
    for (const [key, label] of Object.entries(SERIES_LABELS)) {
      const input = document.createElement("input");
      input.type = "checkbox";
      input.value = key;
      input.style.accentColor = COLORS[key];
      input.addEventListener("change", () => {
        const curve = state.comparison[key];
        if (!curve) return;
        state.visibility[key] = input.checked;
        curve.series.applyOptions({ visible: input.checked });
        setComparisonLegend();
        sendCurveSelection();
      });
      const option = document.createElement("label");
      option.append(input, label);
      seriesOptions.append(option);
    }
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
  }

  function applyPayload(payload, selectedCurves) {
    // Reruns can arrive after another toggle, so only restore selection on mount.
    if (!state.payload && Array.isArray(selectedCurves)) {
      for (const key of Object.keys(SERIES_LABELS)) {
        state.visibility[key] = selectedCurves.includes(key);
      }
    }
    if (state.chart && JSON.stringify(payload) === JSON.stringify(state.payload)) return;
    if (state.payload?.priceOptionsRevision !== payload.priceOptionsRevision) {
      $("priceOptionsForm").reset();
      $("priceOptions").open = false;
      state.showRebalanceTrades = false;
    }
    state.payload = payload;
    render();
  }

  window.addEventListener("message", (event) => {
    const data = event.data;
    if (!data || data.type !== "streamlit:render") return;
    const { payload, selectedCurves, view } = data.args || {};
    if (view === "distribution" && state.view !== "distribution") {
      state.view = "distribution";
      $("app").classList.add("distribution-chart");
      document.title = "Distribution of monthly returns chart";
      setFrameHeight();
    }
    if (payload) applyPayload(payload, selectedCurves);
  });

  async function boot() {
    const font = getComputedStyle(document.body).fontFamily;
    await document.fonts.load(`11px ${font}`).catch(() => []);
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
