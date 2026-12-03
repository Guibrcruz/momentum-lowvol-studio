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
  const ETF_KEYS = ["spy", "mtum", "usmv"];
  const COMPARISON_VIEWS = ["growth", "drawdown", "rolling"];
  const SERIES_LABELS = {
    strategy: "Strategy",
    static: "Static mix",
    spy: "SPY",
    mtum: "MTUM",
    usmv: "USMV",
  };
  const state = {
    payload: null, view: "growth", range: "max", log: true, chart: null, ro: null, presets: {},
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
  function fmtPrice(v) {
    return Number.isFinite(v) ? v.toFixed(2) : "—";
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
        const point = hovering && series.options().visible ? param.seriesData.get(series) : undefined;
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
    return "<span style='color:" + color + "'>" + label + "</span> <b>" + value + "</b>";
  }

  function showLegend(labels, time) {
    if (time) labels.push("<span class='muted'>" + fmtDate(time) + "</span>");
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

    const growth = view === "growth";
    const summary = growth ? data.final : view === "drawdown" ? data.max : {
      strategy: data.summary.strategy.Median,
      static: data.summary.static.Median,
      spy: data.summary.spy.Median,
    };
    // Put the thin dashed static mix above the strategy when the curves overlap.
    const curves = {
      spy: { points: data.spy, summary: summary.spy },
      mtum: data.buyHold?.MTUM,
      usmv: data.buyHold?.USMV,
      strategy: { points: data.strategy, summary: summary.strategy },
      static: { points: data.static, summary: summary.static },
    };
    for (const [key, curve] of Object.entries(curves)) {
      if (!curve?.points?.length) continue;
      const axisValue = key === "strategy" || key === "spy";
      const options = {
        color: COLORS[key],
        lineWidth: key === "strategy" ? STRATEGY_LINE_WIDTH : 1,
        lineStyle: key === "static" ? LightweightCharts.LineStyle.LargeDashed : LightweightCharts.LineStyle.Solid,
        visible: state.visibility[key],
        priceLineVisible: false,
        lastValueVisible: axisValue,
        crosshairMarkerVisible: key !== "mtum" && key !== "usmv",
        title: axisValue ? SERIES_LABELS[key] : "",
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
    const spy = state.comparison.spy?.series;
    if (growth) {
      if (strategy) addBaseline(strategy, 1, "1.0x");
      chart.priceScale("right").applyOptions({
        mode: state.log ? LightweightCharts.PriceScaleMode.Logarithmic : LightweightCharts.PriceScaleMode.Normal,
      });
    }
    if (view === "rolling" && strategy) addBaseline(strategy, 0, "0%");
    chart.applyOptions({ localization: { priceFormatter: growth ? fmtX : (v) => fmtPct(v, 0) } });
    trackAxisValues(chart, [strategy, spy].filter(Boolean));
    chart.subscribeCrosshairMove(setComparisonLegend);
    setComparisonLegend();
  }

  function setComparisonLegend(param) {
    const view = state.view;
    const format = view === "growth" ? fmtX : fmtPct;
    const labels = [];
    for (const [key, label] of Object.entries(SERIES_LABELS)) {
      const curve = state.comparison[key];
      if (!curve || !state.visibility[key]) continue;
      const value = param?.time ? param.seriesData.get(curve.series)?.value : curve.summary;
      labels.push(legendValue(label, COLORS[key], format(value)));
    }
    if (!labels.length) {
      $("legend").textContent = "Select a series to display.";
      return;
    }
    if (!param?.time && view === "drawdown") labels.unshift("Max drawdown");
    if (!param?.time && view === "rolling") {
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

  function updatePriceOptions() {
    const select = $("priceTicker");
    const showTrades = state.visibility.strategy || state.visibility.static;
    const available = new Set(
      Object.entries(state.payload.prices)
        .filter(([ticker, data]) => data.candles.length
          && (state.visibility[ticker.toLowerCase()] || (showTrades && ticker !== "SPY")))
        .map(([ticker]) => ticker)
    );
    for (const option of select.querySelectorAll("option")) {
      option.disabled = !available.has(option.value);
      option.hidden = option.disabled;
    }
    if (!available.has(select.value)) select.value = available.values().next().value ?? "";
    select.disabled = !available.size;
    $("showAllTrades").disabled = !showTrades || !select.value || select.value === "SPY";
  }

  function renderPrice(chart) {
    const ticker = $("priceTicker").value;
    const prices = state.payload.prices[ticker];
    if (!prices?.candles?.length) {
      $("legend").textContent = "Select a portfolio or ETF to show prices.";
      return;
    }
    const allTrades = $("showAllTrades").checked;
    const portfolios = [
      ["strategy", prices.trades],
      ["static", prices.staticTrades],
    ].filter(([key, trades]) => state.visibility[key] && trades && ticker !== "SPY")
      .map(([key, trades]) => [key, allTrades ? trades : trades.filter((trade) => trade.regimeChange)]);
    const trades = portfolios.flatMap(([key, rows]) => rows.map((row) => ({ ...row, key })));
    trades.sort((a, b) => a.execDate.localeCompare(b.execDate));

    const candles = chart.addCandlestickSeries({
      upColor: COLORS.recovery,
      downColor: COLORS.stop,
      borderVisible: false,
      wickUpColor: COLORS.recovery,
      wickDownColor: COLORS.stop,
      priceLineVisible: true,
      priceLineColor: COLORS[ticker.toLowerCase()],
      priceLineStyle: LightweightCharts.LineStyle.Dotted,
      priceFormat: { type: "price", precision: 2, minMove: 0.01 },
    });
    candles.setData(prices.candles);
    candles.setMarkers(trades.map((trade) => ({
      time: trade.execDate,
      position: trade.action === "buy" ? "belowBar" : "aboveBar",
      color: COLORS[trade.key],
      shape: trade.action === "buy" ? "arrowUp" : "arrowDown",
      text: "",
      size: 1,
    })));

    const priceLines = [];
    for (const key of ETF_KEYS) {
      const fund = SERIES_LABELS[key];
      const points = state.payload.prices[fund]?.candles;
      if (fund === ticker || !state.visibility[key] || !points?.length) continue;
      const series = chart.addLineSeries({
        color: COLORS[key], lineWidth: 1, title: fund, priceLineVisible: false,
      });
      series.setData(points.map(({ time, close }) => ({ time, value: close })));
      priceLines.push({ fund, key, series, close: points.at(-1).close });
    }

    const tradesByDate = new Map();
    for (const trade of trades) {
      const rows = tradesByDate.get(trade.execDate) || [];
      rows.push(trade);
      tradesByDate.set(trade.execDate, rows);
    }
    const totals = portfolios.map(([key, rows]) => {
      const buys = rows.filter((trade) => trade.action === "buy").length;
      return legendValue(SERIES_LABELS[key], COLORS[key], buys + " buys / " + (rows.length - buys) + " sells");
    });

    function updateLegend(param) {
      const candle = param?.time ? param.seriesData.get(candles) : prices.candles.at(-1);
      const labels = ["<b>" + ticker + "</b> " + fmtPrice(candle?.close)];
      if (param?.time && candle) {
        labels[0] = "<b>" + ticker + "</b> O <b>" + fmtPrice(candle.open) + "</b> H <b>" +
          fmtPrice(candle.high) + "</b> L <b>" + fmtPrice(candle.low) + "</b> C <b>" +
          fmtPrice(candle.close) + "</b>";
      }
      for (const line of priceLines) {
        const value = param?.time ? param.seriesData.get(line.series)?.value : line.close;
        labels.push(legendValue(line.fund, COLORS[line.key], fmtPrice(value)));
      }
      if (param?.time) {
        for (const trade of tradesByDate.get(timeKey(param.time)) || []) {
          labels.push(legendValue(SERIES_LABELS[trade.key], COLORS[trade.key],
            trade.action.toUpperCase() + " @ " + fmtPrice(trade.price)));
        }
      } else {
        labels.push(...totals);
      }
      showLegend(labels, param?.time);
    }
    chart.applyOptions({ localization: { priceFormatter: fmtPrice } });
    trackAxisValues(chart, [candles, ...priceLines.map((line) => line.series)]);
    chart.subscribeCrosshairMove(updateLegend);
    updateLegend();
  }

  function renderWeights(chart) {
    const p = state.payload.weights;
    const display = [];
    for (const [key, weights] of [["strategy", p], ["static", p.static]]) {
      if (!state.visibility[key] || !weights) continue;
      const strategy = key === "strategy";
      for (const ticker of ["mtum", "usmv"]) {
        const color = COLORS[ticker];
        const series = chart.addLineSeries({
          color,
          lineWidth: strategy ? 2 : 1,
          lineStyle: strategy ? LightweightCharts.LineStyle.Solid : LightweightCharts.LineStyle.LargeDashed,
          lineType: LightweightCharts.LineType.WithSteps,
          priceLineVisible: false,
          lastValueVisible: strategy,
          title: strategy ? SERIES_LABELS[ticker] : "",
          priceFormat: pctFormat(0),
        });
        const points = weights[ticker];
        series.setData(points);
        display.push({
          label: (strategy ? "Strategy " : "Static ") + SERIES_LABELS[ticker],
          series, color, value: points.at(-1)?.value,
        });
      }
    }

    const holdings = ETF_KEYS.filter((key) => state.visibility[key]);
    if (holdings.length) {
      const color = COLORS[holdings.length === 1 ? holdings[0] : "spy"];
      const series = chart.addLineSeries({
        color, lineWidth: 1, lineStyle: LightweightCharts.LineStyle.Dotted,
        priceLineVisible: false, lastValueVisible: false, priceFormat: pctFormat(0),
      });
      series.setData(p.mtum.map(({ time }) => ({ time, value: 1 })));
      display.push({ label: holdings.map((key) => SERIES_LABELS[key]).join(" / "), series, color, value: 1 });
    }

    if (!display.length) {
      $("legend").textContent = "Select a portfolio or ETF to show weights.";
      return;
    }

    function updateLegend(param) {
      const labels = display.map(({ label, series, color, value }) =>
        legendValue(label, color, fmtPct(param?.time ? param.seriesData.get(series)?.value : value))
      );
      showLegend(labels, param?.time);
    }
    chart.applyOptions({ localization: { priceFormatter: (v) => fmtPct(v, 0) } });
    const axes = display.map(({ series }) => series).filter((series) => series.options().lastValueVisible);
    trackAxisValues(chart, axes);
    chart.subscribeCrosshairMove(updateLegend);
    updateLegend();
  }

  function renderSignal(chart) {
    const strategy = state.visibility.strategy;
    if (!strategy && !state.visibility.mtum) {
      $("legend").textContent = "Select Strategy or MTUM to show the drawdown signal.";
      return;
    }
    const signal = state.payload.signal;
    const s = chart.addLineSeries({
      color: COLORS.stop,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "MTUM drawdown",
      priceFormat: pctFormat(),
    });
    s.setData(signal.drawdown);
    if (strategy) {
      for (const [threshold, title, color] of [
        [signal.thresholds.stop, "stop", COLORS.stop],
        [signal.thresholds.recovery, "re-risk", COLORS.recovery],
      ]) {
        s.createPriceLine({
          price: threshold, title, color, lineWidth: 1,
          lineStyle: LightweightCharts.LineStyle.Dashed, axisLabelVisible: true,
        });
      }
      s.setMarkers(signal.markers.map((m) => {
        const riskOff = m.state === "Risk-off";
        return {
          time: m.time,
          position: riskOff ? "belowBar" : "aboveBar",
          color: riskOff ? COLORS.stop : COLORS.recovery,
          shape: riskOff ? "arrowDown" : "arrowUp",
          text: "",
          size: 1,
        };
      }));
    }
    function updateLegend(param) {
      const current = signal.current;
      const value = param?.time ? param.seriesData.get(s)?.value : current.drawdown;
      const labels = ["MTUM drawdown <b>" + fmtPct(value) + "</b>"];
      if (!param?.time) {
        if (strategy) {
          const color = current.state === "Risk-off" ? COLORS.stop : COLORS.recovery;
          labels.push("<span style='color:" + color + "'>" + current.state + "</span>");
        }
        labels.push("high <b>" + fmtPrice(current.high || NaN) + "</b>");
      }
      showLegend(labels, param?.time);
    }
    chart.applyOptions({ localization: { priceFormatter: (v) => fmtPct(v, 0) } });
    trackAxisValues(chart, [s]);
    chart.subscribeCrosshairMove(updateLegend);
    updateLegend();
  }

  function render() {
    const p = state.payload;
    if (!p || !window.LightweightCharts) return;
    const view = state.view;
    if (view === "price") updatePriceOptions();
    const chart = createChart();
    if (!chart) return;

    const priceTicker = $("priceTicker").value;
    const tradeFilter = $("showAllTrades");
    const tradeNote = tradeFilter.disabled ? "" : (tradeFilter.checked
      ? "All rebalance trades · " : "Trades on strategy switch dates · ");
    const titles = {
      growth: "Growth of $1",
      price: priceTicker ? priceTicker + (tradeFilter.disabled ? " price" : " price and executed trades") : "Prices and trades",
      weights: "Momentum vs low-vol weight",
      signal: "Momentum drawdown and stop",
      drawdown: "Drawdown from peak",
      rolling: "Rolling 24-month return",
    };
    const notes = {
      growth: "All series start at $1. Strategy returns are net of trading costs.",
      price: tradeNote + "Adjusted prices in USD · Other selected ETFs show closing prices",
      weights: "Weights drift between rebalances · Dashed lines show the static mix · Buy-and-hold ETFs stay at 100%",
      signal: "MTUM drawdown uses its trailing month-end high. Strategy adds thresholds and switches.",
      drawdown: "Negative values are declines from the previous peak",
      rolling: "Returns cover overlapping 504-trading-day windows",
    };
    $("chartTitle").textContent = titles[view] || "";
    $("chartNote").textContent = notes[view] || "";
    $("logBtn").hidden = view !== "growth";
    $("seriesOptions").hidden = false;
    const priceOptions = $("priceOptions");
    priceOptions.hidden = view !== "price";
    if (priceOptions.hidden) priceOptions.open = false;

    state.comparison = {};
    if (COMPARISON_VIEWS.includes(view)) renderComparison(chart);
    else if (view === "price") renderPrice(chart);
    else if (view === "weights") renderWeights(chart);
    else renderSignal(chart);
    for (const input of $("seriesOptions").querySelectorAll("input")) {
      const key = input.value;
      const outsideSignal = view === "signal" && key !== "strategy" && key !== "mtum";
      input.disabled = outsideSignal || (COMPARISON_VIEWS.includes(view) && !state.comparison[key]);
      input.parentElement.title = outsideSignal ? "Drawdown stop uses Strategy and MTUM." : "";
      input.checked = state.visibility[key];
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
        state.visibility[key] = input.checked;
        const curve = state.comparison[key];
        if (curve) {
          curve.series.applyOptions({ visible: input.checked });
          setComparisonLegend();
        } else {
          render();
        }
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
      for (const key of Object.keys(SERIES_LABELS)) {
        state.visibility[key] = selectedCurves.includes(key);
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
