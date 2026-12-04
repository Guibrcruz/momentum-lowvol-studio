"""MTUM-USMV Factor Diversification — Group CD's 2270 research dashboard.

The drawdown-stop rule and backtest live in ``momentum_lowvol.py``. This page
only builds the visual payload, KPI cards, tables and controls. The default
scenario is the 70/30 MTUM/USMV pair with a 10% stop and a 5% re-risk level.
"""
from __future__ import annotations

from datetime import date
from html import escape

import numpy as np
import pandas as pd
import streamlit as st

import factor_model as fm
import momentum_lowvol as ml
from backtest_engine import performance_metrics, rolling_outcomes
from chart_components import factor_chart

BASELINE = {
    "mtum_weight": 70,
    "derisk": 10,
    "rerisk": 5,
    "lookback": 6,
    "cost": 5.0,
    "lag": 2,
    "capital": 100_000,
    "rebalance_period": "Calendar month-end",
}
TICKERS = ["MTUM", "USMV"]
CURVE_LABELS = {
    "strategy": "Strategy",
    "static": "Static mix",
    "spy": "SPY",
    **{ticker.lower(): ticker for ticker in TICKERS},
}
DEFAULT_CURVES = ("strategy", "static", "spy")
MONTHLY_RETURN_BIN_WIDTH = 2  # Percentage points.
APP_NAME = "MTUM-USMV Factor Diversification"
GROUP_NAME = "Group CD"
DATA_VERSION = ml.FACTOR_LAST_CLOSE
FF5_MOMENTUM_END = "2026-09-30"

st.set_page_config(
    page_title=APP_NAME,
    layout="wide",
    initial_sidebar_state="auto",
)

st.html(
    """
    <style>
    :root {
        --dashboard-paper: #f4f3ed;
        --dashboard-panel: #ecebe3;
        --dashboard-surface: #faf9f4;
        --dashboard-ink: #3d3a2a;
        --dashboard-muted: #615d50;
        --dashboard-border: #d3d2ca;
        --dashboard-accent: #bb5a38;
        --dashboard-accent-text: #874225;
    }
    .stApp {background: var(--dashboard-paper); color: var(--dashboard-ink);}
    [data-testid="stHeader"] {background: var(--dashboard-paper); z-index: 1000;}
    [data-testid="stToolbarActions"], [data-testid="stAppDeployButton"] {display: none;}
    [data-testid="stExpandSidebarButton"] {
        gap: .35rem; padding: 0 .65rem; border: 1px solid var(--dashboard-border); border-radius: 8px;
        color: var(--dashboard-ink); background: var(--dashboard-surface);
    }
    [data-testid="stExpandSidebarButton"]::after {content: "Scenario settings"; font-size: .78rem;}
    [data-testid="stLayoutWrapper"]:has(> .st-key-header-menus) {display: contents;}
    .st-key-header-menus {
        position: fixed;
        top: .65rem;
        right: clamp(.85rem, 3vw, 2.6rem);
        z-index: 1001;
        width: max-content !important;
        min-width: 0;
        gap: .45rem;
    }
    .st-key-header-menus [data-testid="stPopoverButton"],
    :is(.st-key-header-menus, .st-key-sensitivity-action) .stButton button {
        min-height: 2.35rem;
        padding: .3rem .65rem;
        border: 1px solid #bab5a6;
        border-radius: 8px;
        background: var(--dashboard-surface);
        color: var(--dashboard-ink);
        font-size: .85rem;
        font-weight: 600;
        white-space: nowrap;
    }
    .st-key-header-menus [data-testid="stPopoverButton"] p,
    :is(.st-key-header-menus, .st-key-sensitivity-action) .stButton button p {
        color: inherit; font-size: inherit; line-height: 1.2;
    }
    .st-key-header-menus [data-testid="stPopoverButton"]:hover {
        border-color: var(--dashboard-accent);
        color: var(--dashboard-accent-text);
    }
    :is(.st-key-header-menus, .st-key-sensitivity-action) .stButton button {
        border-color: var(--dashboard-accent-text);
        background: var(--dashboard-accent-text);
        color: #fff;
    }
    :is(.st-key-header-menus, .st-key-sensitivity-action) .stButton button:hover {
        border-color: #6b331d;
        background: #6b331d;
        color: #fff;
    }
    .st-key-header-menus .stButton button:disabled {
        border-color: var(--dashboard-border);
        background: var(--dashboard-panel);
        color: var(--dashboard-muted);
        cursor: default;
    }
    #MainMenu, footer {visibility: hidden;}
    .block-container {padding: 4.1rem clamp(.85rem, 3vw, 2.6rem) 2.5rem; max-width: 1580px;}
    h1, h2, h3 {color: var(--dashboard-ink); letter-spacing: -.025em;}
    p, li, .stMarkdown {color: var(--dashboard-muted);}
    [data-testid="stSidebar"] {background: #e8e7dd; border-right: 1px solid var(--dashboard-border);}
    [data-testid="stSidebar"] h2 {font-size: 1.15rem; padding: 0;}
    [data-testid="stSidebar"] h4 {font-size: .82rem; padding: .15rem 0 0; color: var(--dashboard-muted);}
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {line-height: 1.4;}
    [data-testid="stMetric"] {padding: .2rem .1rem .35rem;}
    [data-testid="stMetricValue"] {
        color: var(--dashboard-ink); font-size: clamp(1.2rem, 2.1vw, 1.7rem);
        letter-spacing: -.035em; font-variant-numeric: tabular-nums;
    }
    .st-key-overview [data-testid="stMetricValue"] {font-size: clamp(1.55rem, 3vw, 2.4rem);}
    [data-testid="stMetricLabel"] p {color: var(--dashboard-muted); font-size: .86rem;}
    .baseline-delta {
        display: flex; align-items: baseline; flex-wrap: wrap; gap: .15rem .5rem;
        padding: 0 .1rem .35rem; color: var(--dashboard-muted); font-size: .85rem;
        font-variant-numeric: tabular-nums;
    }
    .baseline-delta-badge {
        padding: .12rem .45rem; border-radius: 99px; background: var(--dashboard-panel);
    }
    .baseline-delta-badge.favorable {background: #e2efe6; color: #197653;}
    .baseline-delta-badge.unfavorable {background: #f5e3df; color: #a83f37;}
    :is(.st-key-overview, .st-key-performance-metrics, .st-key-trade-stats) [data-testid="stHorizontalBlock"] {
        display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .7rem 1rem;
    }
    .st-key-performance-metrics [data-testid="stHorizontalBlock"] {grid-template-columns: repeat(5, minmax(0, 1fr));}
    :is(.st-key-overview, .st-key-performance-metrics, .st-key-trade-stats) [data-testid="stColumn"] {
        width: auto !important; min-width: 0;
    }
    :is(.st-key-risk-drawdowns, .st-key-risk-rolling, .st-key-factor-exposures) [data-testid="stHorizontalBlock"] {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 10rem), 1fr)); gap: .85rem 1rem;
    }
    .st-key-risk-rolling [data-testid="stHorizontalBlock"] {grid-template-columns: repeat(4, minmax(0, 1fr));}
    .st-key-factor-exposures [data-testid="stHorizontalBlock"] {grid-template-columns: repeat(3, minmax(0, 1fr));}
    @container (max-width: 37rem) {
        :is(.st-key-risk-rolling, .st-key-factor-exposures) [data-testid="stHorizontalBlock"] {
            grid-template-columns: repeat(2, minmax(0, 1fr));
        }
    }
    :is(.st-key-risk-drawdowns, .st-key-risk-rolling, .st-key-factor-exposures) [data-testid="stColumn"] {
        width: auto !important; min-width: 0;
    }
    :is(.st-key-risk-drawdowns, .st-key-risk-rolling, .st-key-factor-exposures) [data-testid="stMetricValue"] {
        font-size: clamp(1.45rem, 2.4vw, 2.05rem);
    }
    .stTabs {container-type: inline-size;}
    .stTabs [role="tablist"] {
        flex-wrap: wrap; gap: .4rem 1.25rem;
        border-bottom: 1px solid var(--dashboard-border);
    }
    .stTabs [role="tab"] {
        min-height: 3rem; padding: .5rem .875rem;
        color: var(--dashboard-muted); font-size: 1rem; font-weight: 600;
    }
    .stTabs [role="tab"] p {color: inherit; font-size: 1rem; line-height: 1.25;}
    .stTabs [role="tab"][aria-selected="true"] {color: var(--dashboard-accent-text);}
    @container (max-width: 34rem) {
        .stTabs [role="tablist"] {
            display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .4rem .75rem;
        }
        .stTabs [role="tab"] {
            width: 100%; min-width: 0; padding-inline: .5rem;
            justify-content: center; text-align: center; white-space: normal;
        }
    }
    [data-testid="stDataFrame"] {border: 1px solid var(--dashboard-border); border-radius: 10px;}
    .performance-comparison {
        overflow-x: auto; border: 1px solid var(--dashboard-border); border-radius: 10px;
        background: var(--dashboard-surface);
    }
    .performance-comparison:focus-visible {outline: 2px solid var(--dashboard-accent); outline-offset: 3px;}
    .performance-comparison table {
        width: 100%; border-spacing: 0; color: var(--dashboard-ink);
        font-size: .9rem; font-variant-numeric: tabular-nums;
    }
    .performance-comparison :is(th, td) {padding: .5rem .85rem; border-bottom: 1px solid #e8e5db;}
    .performance-comparison thead th {
        padding-block: .72rem; background: var(--dashboard-panel); font-size: 1.125rem; font-weight: 700;
    }
    .performance-comparison :is(thead th, td) {text-align: right; white-space: nowrap;}
    .performance-comparison :is(th[scope="row"], th:first-child) {text-align: left;}
    .performance-comparison :is(th[scope="row"], thead th:first-child) {
        position: sticky; left: 0; z-index: 1; min-width: 13.5rem;
    }
    .performance-comparison th[scope="row"] {font-weight: 550;}
    .performance-comparison td {min-width: 7rem;}
    .performance-comparison tbody tr {--row-fill: var(--dashboard-surface); --strategy-fill: #edf4ef;}
    .performance-comparison tbody tr:hover {--row-fill: #f0eee6; --strategy-fill: #e2eee7;}
    .performance-comparison tbody :is(th[scope="row"], td) {background: var(--row-fill);}
    .performance-comparison thead th[data-series="strategy"] {background: #deebe4; color: #24564e;}
    .performance-comparison tbody td[data-series="strategy"] {
        background: var(--strategy-fill); color: #24564e; font-weight: 650;
    }
    .performance-comparison tbody th[scope="rowgroup"] {
        background: #f0eee5; color: var(--dashboard-muted);
        font-size: 1rem; font-weight: 700;
    }
    .performance-comparison tbody:last-child tr:last-child > * {border-bottom: 0;}
    .performance-swatch {
        display: inline-block; width: .5rem; height: .5rem; margin-right: .4rem;
        border-radius: 50%; background: var(--series-color); vertical-align: .04em;
    }
    .performance-comparison [data-series="strategy"] {--series-color: #007269;}
    .performance-comparison [data-series="static"] {--series-color: #a95421;}
    .performance-comparison [data-series="spy"] {--series-color: #67655c;}
    .performance-comparison [data-series="mtum"] {--series-color: #285c9c;}
    .performance-comparison [data-series="usmv"] {--series-color: #784e9c;}
    @container (max-width: 39rem) {
        .performance-comparison :is(th, td) {padding-inline: .6rem;}
        .performance-comparison :is(th[scope="row"], thead th:first-child) {min-width: 9.75rem;}
        .performance-comparison td {min-width: 6rem;}
    }
    .allocation-figure {
        --allocation-mtum: #285c9c;
        --allocation-usmv: #784e9c;
        --allocation-cash: #67655c;
        margin: 0; padding: .85rem 1rem 1rem;
        background: var(--dashboard-surface); border: 1px solid var(--dashboard-border); border-radius: 10px;
    }
    .allocation-summary {
        display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap;
        gap: .35rem 1rem; padding-bottom: .65rem; border-bottom: 1px solid var(--dashboard-border);
        color: var(--dashboard-muted); font-size: .85rem;
    }
    .allocation-regime {border-radius: 99px; padding: .3rem .8rem; font-size: 1rem; font-weight: 650;}
    .allocation-regime.risk-on {background: #e2efe6; color: #197653;}
    .allocation-regime.risk-off {background: #f5e3df; color: #a83f37;}
    .allocation-charts {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 9.25rem), 1fr));
        gap: 1.15rem; margin-top: .8rem;
    }
    .allocation-chart {display: grid; justify-items: center; align-content: start; gap: .6rem;}
    .allocation-label {color: var(--dashboard-ink); font-size: .93rem; font-weight: 650; text-align: center;}
    .allocation-donut {position: relative; width: min(100%, 9.5rem); aspect-ratio: 1; border-radius: 50%;}
    .allocation-donut::after {
        content: ""; position: absolute; inset: 24%; border-radius: 50%; background: var(--dashboard-surface);
    }
    .allocation-values {
        display: flex; flex-wrap: wrap; justify-content: center; gap: .25rem .75rem;
        color: var(--dashboard-muted); font-size: .88rem; font-variant-numeric: tabular-nums;
    }
    .allocation-values strong {color: var(--dashboard-ink);}
    .allocation-value {display: inline-flex; align-items: center; gap: .3rem; white-space: nowrap;}
    .allocation-swatch {width: .55rem; height: .55rem; border-radius: 2px; background: var(--holding-color);}
    .allocation-figure .mtum {--holding-color: var(--allocation-mtum);}
    .allocation-figure .usmv {--holding-color: var(--allocation-usmv);}
    .allocation-figure .cash {--holding-color: var(--allocation-cash);}
    @container (max-width: 45rem) {
        .st-key-risk-history [data-testid="stHorizontalBlock"] {flex-direction: column;}
        .st-key-risk-history [data-testid="stColumn"] {width: 100% !important; flex: auto;}
    }
    [data-testid="stExpander"] {background: var(--dashboard-panel); border-radius: 9px;}
    .stButton button {
        background: var(--dashboard-surface); color: var(--dashboard-ink); border: 1px solid #bab5a6;
        border-radius: 8px; font-size: .82rem;
    }
    .stButton button:hover {border-color: var(--dashboard-accent); color: var(--dashboard-accent-text);}
    .dashboard-header {
        display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: wrap;
        gap: .6rem 1.25rem; padding-bottom: .15rem;
    }
    .dashboard-title h1 {margin: 0; padding: 0; font-size: clamp(1.8rem, 4vw, 2.9rem); line-height: 1.1;}
    .dashboard-title p {margin: .45rem 0 0; color: var(--dashboard-muted); font-size: .86rem;}
    .scenario-summary {display: grid; justify-items: end; gap: .4rem; padding-top: .2rem;}
    .scenario-state {
        color: #514d3e; background: var(--dashboard-panel); border: 1px solid var(--dashboard-border);
        border-radius: 99px; padding: .24rem .65rem; font-size: .75rem; font-weight: 700;
    }
    .scenario-state.custom {color: var(--dashboard-accent-text); background: #f1e2d9; border-color: #d9b8a8;}
    .scenario-summary p {margin: 0; color: var(--dashboard-muted); font-size: .78rem; font-variant-numeric: tabular-nums;}
    div[data-testid="stAlert"] {border-radius: 9px;}
    @media (max-width: 900px) {
        .st-key-performance-metrics [data-testid="stHorizontalBlock"] {grid-template-columns: repeat(3, minmax(0, 1fr));}
    }
    @media (max-width: 620px) {
        .block-container {padding-top: 3.65rem;}
        :is(.st-key-overview, .st-key-performance-metrics, .st-key-trade-stats) [data-testid="stHorizontalBlock"] {
            grid-template-columns: repeat(2, minmax(0, 1fr));
        }
        .scenario-summary {justify-items: start;}
    }
    @media (max-width: 760px) {
        .st-key-header-menus {right: .6rem; gap: .3rem;}
        .st-key-header-menus :is([data-testid="stPopoverButton"], .stButton button),
        .st-key-sensitivity-action .stButton button {
            padding-inline: .4rem; font-size: .78rem;
        }
    }
    @media (max-width: 590px) {
        .block-container {padding-top: 7.3rem;}
        .st-key-header-menus {
            top: 3.1rem; left: 0; right: 0; width: auto !important;
            display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
            align-items: stretch; padding: .3rem .6rem .5rem;
            background: var(--dashboard-paper); border-bottom: 1px solid var(--dashboard-border);
        }
        .st-key-header-menus > [data-testid="stLayoutWrapper"] {width: 100% !important; min-width: 0;}
        .st-key-header-menus :is([data-testid="stPopoverButton"], .stButton button) {
            width: 100%; min-width: 0; height: 2.7rem; white-space: normal;
        }
        .st-key-sensitivity-action .stButton button {height: 2.7rem;}
    }
    </style>
    <script>
    (() => {
        // Streamlit paints dataframe headings on a dedicated Glide canvas.
        const context = CanvasRenderingContext2D.prototype;
        const font = Object.getOwnPropertyDescriptor(context, "font");
        if (!font?.set || font.set.name === "setTableHeaderFont") return;

        Object.defineProperty(context, "font", {
            ...font,
            set: function setTableHeaderFont(value) {
                const isHeader = this.canvas.previousElementSibling?.matches('canvas[data-testid="data-grid-canvas"]');
                if (isHeader && typeof value === "string") {
                    value = `700 ${value.replace(/^(?:normal|bold|[1-9]00) +/, "")}`;
                }
                font.set.call(this, value);
            },
        });
    })();
    </script>
    """,
    unsafe_allow_javascript=True,
)


# --------------------------------------------------------------------------- #
# Data and scenario
# --------------------------------------------------------------------------- #
@st.cache_data(ttl=3600, show_spinner="Downloading factor ETFs…")
def load_inputs(data_version: str) -> dict:
    # The sample cutoff is part of the cache key.
    return ml.download_factor_data()


@st.cache_data(ttl=86400, show_spinner="Downloading Fama-French factors…")
def load_factors(end: str) -> pd.DataFrame:
    factors = fm.download_french_factors().loc[:end]
    if pd.Timestamp(end) not in factors.index:
        raise ValueError(f"Fama-French factors are needed through {end} for the research sample.")
    return factors


@st.cache_data(show_spinner=False)
def run_scenario(
    close: pd.DataFrame,
    mtum_weight: int,
    derisk: int,
    rerisk: int,
    lookback: int,
    cost: float,
    lag: int,
    capital: float,
    rebalance_weeks: int | None,
) -> dict:
    # Include the price snapshot in the cache key.
    return ml.run_factor_scenario(
        close,
        mtum_weight=mtum_weight / 100.0,
        lookback_months=int(lookback),
        drawdown_stop=derisk / 100.0,
        recovery=rerisk / 100.0,
        cost_bps=float(cost),
        lag=int(lag),
        initial_cash=float(capital),
        rebalance_weeks=rebalance_weeks,
    )


@st.cache_data(show_spinner=False)
def sensitivity(
    close: pd.DataFrame,
    mtum_weight: int,
    derisk: int,
    rerisk: int,
    lookback: int,
    cost: float,
    lag: int,
    capital: float,
    rebalance_weeks: int | None,
) -> dict:
    def one(cost_bps: float, lookback_months: int, stop: float, recovery: float) -> dict:
        try:
            result = ml.run_factor_scenario(
                close,
                mtum_weight=mtum_weight / 100.0,
                lookback_months=int(lookback_months),
                drawdown_stop=float(stop) / 100.0,
                recovery=float(recovery) / 100.0,
                cost_bps=float(cost_bps),
                lag=int(lag),
                initial_cash=float(capital),
                rebalance_weeks=rebalance_weeks,
            )
            metrics = performance_metrics(
                result["strategy"]["equity"], result["spy"], result["rf_daily"]
            )
        except (ValueError, np.linalg.LinAlgError) as exc:
            return {"error": str(exc)}
        return {
            "cagr": metrics["CAGR"],
            "sharpe": metrics["Sharpe"],
            "maxdd": metrics["MaxDrawdown"],
        }

    return {
        "cost": [
            {"label": value, **one(value, lookback, derisk, rerisk)}
            for value in [0, 5, 10, 20, 30]
        ],
        "lookback": [
            {"label": value, **one(cost, value, derisk, rerisk)}
            for value in [3, 6, 9, 12]
        ],
        "stop": [
            {"label": value, **one(cost, lookback, value, value / 2.0)}
            for value in [5, 8, 10, 12, 15, 20]
        ],
    }


# --------------------------------------------------------------------------- #
# Formatting helpers
# --------------------------------------------------------------------------- #
def line(series: pd.Series, digits: int = 6) -> list[dict]:
    return [
        {"time": d.strftime("%Y-%m-%d"), "value": round(float(v), digits)}
        for d, v in series.items()
        if pd.notna(v)
    ]


def candles(
    open_: pd.Series, high: pd.Series, low: pd.Series, close: pd.Series
) -> list[dict]:
    rows = []
    for d in close.index:
        o, h, l, c = open_.get(d), high.get(d), low.get(d), close.get(d)
        if any(pd.isna(x) for x in (o, h, l, c)):
            continue
        rows.append(
            {
                "time": d.strftime("%Y-%m-%d"),
                "open": round(float(o), 4),
                "high": round(float(h), 4),
                "low": round(float(l), 4),
                "close": round(float(c), 4),
            }
        )
    return rows


def clean_metrics(metrics: dict) -> dict:
    out = {}
    for key, value in metrics.items():
        if isinstance(value, pd.Timestamp):
            out[key] = value.strftime("%Y-%m-%d")
        elif isinstance(value, (float, np.floating)):
            numeric = float(value)
            out[key] = numeric if np.isfinite(numeric) else None
        elif isinstance(value, (int, np.integer)):
            out[key] = int(value)
        else:
            out[key] = value
    return out


def format_metric(value: float | None, spec: str) -> str:
    return format(value, spec) if value is not None and np.isfinite(value) else "—"


def show_comparison_table(
    table: pd.DataFrame,
    row_label: str | None = "Measure",
    *,
    formats: str | dict[str, str] | None = None,
    columns: dict | None = None,
    height: str = "content",
) -> None:
    shades = pd.DataFrame("background-color: #faf9f4", index=table.index, columns=table.columns)
    shades.iloc[1::2] = "background-color: #eeede6"
    if "Strategy" in table:
        shades["Strategy"] = "background-color: #e4efe9; color: #24564e"
        shades.loc[table.index[1::2], "Strategy"] = "background-color: #dcebe3; color: #24564e"
    styled = table.style.apply(lambda _: shades, axis=None).format(formats, na_rep="—")

    column_config = {name: st.column_config.Column(alignment="right") for name in table.columns}
    if row_label is not None:
        column_config["_index"] = st.column_config.Column(row_label, alignment="left", pinned=True)
    column_config.update(columns or {})
    st.dataframe(
        styled,
        width="stretch",
        height=height,
        row_height=35,
        hide_index=row_label is None,
        column_config=column_config,
    )


def show_performance_comparison(
    table: pd.DataFrame, selected_curves: list[str], groups: dict[str, tuple[str, ...]]
) -> None:
    columns = list(zip(table.columns, selected_curves))
    column_headers = "".join(
        f'<th scope="col" data-series="{key}"><span class="performance-swatch" aria-hidden="true"></span>'
        f'{escape(label)}</th>'
        for label, key in columns
    )
    sections = []
    for group, measures in groups.items():
        rows = [f'<tr><th scope="rowgroup" colspan="{len(columns) + 1}">{escape(group)}</th></tr>']
        for measure in measures:
            cells = "".join(
                f'<td data-series="{key}">{escape(table.at[measure, label])}</td>' for label, key in columns
            )
            rows.append(f'<tr><th scope="row">{escape(measure)}</th>{cells}</tr>')
        sections.append('<tbody>' + "".join(rows) + '</tbody>')

    st.html(
        '<div class="performance-comparison" role="region" aria-label="Portfolio performance comparison" tabindex="0">'
        '<table aria-label="Portfolio performance comparison"><thead><tr><th scope="col">Measure</th>'
        f'{column_headers}</tr></thead>'
        + "".join(sections)
        + '</table></div>'
    )


def show_allocation_figure(
    target: pd.Series, current: pd.Series, average: pd.Series, *, risk_on: bool, as_of: date
) -> None:
    regime = "Risk-on" if risk_on else "Risk-off"
    allocations = (("Target", target), ("Current (drifted)", current), ("Average (invested days)", average))
    charts = []
    for label, allocation in allocations:
        holdings = [(ticker, float(allocation[ticker])) for ticker in TICKERS]
        cash = 1 - sum(weight for _, weight in holdings)
        if cash >= 0.00005:
            holdings.append(("Cash", cash))
        values = "".join(
            f'<span class="allocation-value {holding.lower()}">'
            f'<span class="allocation-swatch" aria-hidden="true"></span>{holding} <strong>{weight:.2%}</strong></span>'
            for holding, weight in holdings
        )
        slices = []
        start = 0.0
        for holding, weight in holdings:
            end = min(start + weight, 1.0)
            slices.append(f"var(--allocation-{holding.lower()}) {start:.6%} {end:.6%}")
            start = end
        gradient = ", ".join(slices)
        charts.append(
            f'<div class="allocation-chart"><span class="allocation-label">{label}</span>'
            f'<div class="allocation-donut" aria-hidden="true" style="background: conic-gradient({gradient})"></div>'
            f'<div class="allocation-values">{values}</div></div>'
        )
    st.html(
        '<figure class="allocation-figure" aria-label="Target, current and average strategy allocation">'
        '<figcaption class="allocation-summary">'
        f'<span class="allocation-regime {regime.lower()}">{regime}</span>'
        f'<span>As of {as_of:%d %b %Y}</span></figcaption>'
        '<div class="allocation-charts">' + "".join(charts) + '</div></figure>'
    )


def style_sensitivity_value(value: float, reference: float | None, spec: str) -> str:
    if reference is None or not np.isfinite([value, reference]).all():
        return ""
    if format(value, spec) == format(reference, spec):
        return ""
    if value > reference:
        return "background-color: #e2efe6; color: #197653"
    return "background-color: #f5e3df; color: #a83f37"


def metric_difference(
    value: float | None, benchmark: float | None, unit: str, precision: int | None = None
) -> tuple[float, str] | None:
    if value is None or benchmark is None or not np.isfinite([value, benchmark]).all():
        return None
    if precision is None:
        precision = 0 if unit == "$" else 2
    scale = 100 if unit == "pp" else 1
    difference = round((value - benchmark) * scale, precision)
    magnitude = f"{abs(difference):,.{precision}f}"
    amount = f"${magnitude}" if unit == "$" else f"{magnitude} {unit}".rstrip()
    sign = "+" if difference > 0 else "-" if difference < 0 else ""
    return difference, sign + amount


def spy_delta(
    value: float | None, benchmark: float | None, unit: str = "", *, lower_is_better: bool = False
) -> dict:
    comparison = metric_difference(value, benchmark, unit)
    if comparison is None:
        return {}
    difference, amount = comparison
    color = "inverse" if lower_is_better else "normal"
    return {
        "delta": amount,
        "delta_color": color if difference else "off",
        "delta_arrow": "auto" if difference else "off",
        "delta_description": "vs SPY",
    }


def show_baseline_delta(
    column,
    value: float | None,
    reference: float | None,
    unit: str = "",
    *,
    precision: int | None = None,
    lower_is_better: bool = False,
    directional_only: bool = False,
) -> None:
    comparison = metric_difference(value, reference, unit, precision)
    if comparison is None:
        return
    difference, amount = comparison
    tone = ""
    if difference:
        arrow = "↑" if difference > 0 else "↓"
        amount = f'<span aria-hidden="true">{arrow}</span> {amount}'
        if not directional_only:
            tone = "favorable" if (difference > 0) != lower_is_better else "unfavorable"
    column.html(
        f'<div class="baseline-delta"><span class="baseline-delta-badge {tone}">{amount}</span>'
        '<span>vs Baseline</span></div>'
    )


def monthly_return_distribution(curves: dict[str, pd.Series], selected: list[str]) -> dict:
    monthly = ml.completed_month_end_closes(pd.DataFrame(curves))
    returns = monthly.pct_change(fill_method=None).mul(100)
    returns = returns.where(np.isfinite(returns)).dropna(how="all")
    if returns.empty:
        return {}

    # Keep the same bins when checkboxes change and anchor a bin at zero.
    width = MONTHLY_RETURN_BIN_WIDTH
    half_width = width / 2
    lower = int(np.floor((returns.min().min() + half_width) / width)) - 1
    upper = int(np.floor((returns.max().max() + half_width) / width)) + 1
    centers = np.arange(lower, upper + 1) * width
    edges = np.append(centers - half_width, centers[-1] + half_width)
    distribution = {}
    for key in selected:
        sample = returns[key].dropna().to_numpy()
        if sample.size:
            counts, _ = np.histogram(sample, bins=edges)
            distribution[key] = {
                "points": [
                    {"time": int(center), "value": float(share)}
                    for center, share in zip(centers, counts / sample.size)
                ],
            }
    return distribution


def trade_summary(trades: pd.DataFrame, equity: pd.Series) -> dict:
    if trades.empty:
        return {
            "Trades": 0,
            "Rebalances": 0,
            "TotalFees": 0.0,
            "Turnover": 0.0,
            "AverageTrade": 0.0,
        }
    years = len(equity) / 252
    return {
        "Trades": int(len(trades)),
        "Rebalances": int(trades["ExecDate"].nunique()),
        "TotalFees": float(trades["Fee"].sum()),
        "Turnover": float(trades["Notional"].sum() / equity.mean() / years) if years else 0.0,
        "AverageTrade": float(trades["Notional"].mean()),
    }


def map_to_trading(index: pd.DatetimeIndex, dates: pd.DatetimeIndex) -> pd.DatetimeIndex:
    positions = index.searchsorted(dates, side="right") - 1
    positions = np.clip(positions, 0, len(index) - 1)
    return index[positions]


def build_payload(
    result: dict,
    prices: dict,
    curves: dict[str, pd.Series],
    *,
    drawdown_stop: float,
    recovery: float,
) -> dict:
    strategy = curves["strategy"]
    static = curves["static"]
    spy = curves["spy"]
    rolling = rolling_outcomes(strategy, spy)
    rolling_static = rolling_outcomes(static, spy)

    growth_s = strategy / strategy.iloc[0]
    growth_f = static / static.iloc[0]
    growth_b = spy / spy.iloc[0]
    dd_s = growth_s / growth_s.cummax() - 1.0
    dd_f = growth_f / growth_f.cummax() - 1.0
    dd_b = growth_b / growth_b.cummax() - 1.0

    buy_hold = {"growth": {}, "drawdown": {}, "rolling": {}}
    buy_hold_rolling = {}
    for ticker in TICKERS:
        key = ticker.lower()
        close = curves[key]
        growth = close / close.iloc[0]
        drawdown = growth / growth.cummax() - 1.0
        rolling_hold = rolling_outcomes(strategy, close)
        outcome = rolling_hold["benchmark"]
        buy_hold_rolling[key] = clean_metrics(
            rolling_hold["summary"]["Benchmark"].drop("Windows").to_dict()
        )
        for view, series, summary in (
            ("growth", growth, growth.iloc[-1]),
            ("drawdown", drawdown, drawdown.min()),
            ("rolling", outcome, outcome.median()),
        ):
            buy_hold[view][ticker] = {
                "points": line(series),
                "summary": float(summary) if pd.notna(summary) else None,
            }

    weights = result["strategy"]["weights"].reindex(strategy.index).fillna(0.0)
    weight_payload = {
        "mtum": line(weights["MTUM"]),
        "usmv": line(weights["USMV"]),
        "current": {
            "mtum": float(weights["MTUM"].iloc[-1]),
            "usmv": float(weights["USMV"].iloc[-1]),
        },
    }

    start = strategy.index[0]
    state = result["state"].loc[start:]
    drawdown = result["drawdown"].loc[start:]
    mapped = map_to_trading(strategy.index, drawdown.index)
    signal_series = pd.Series(drawdown.to_numpy(), index=mapped).groupby(level=0).last()
    state_series = pd.Series(state.to_numpy(), index=mapped).groupby(level=0).last()

    markers = []
    previous = None
    for date, value in state_series.items():
        if value != previous:
            markers.append(
                {
                    "time": date.strftime("%Y-%m-%d"),
                    "state": "Risk-on" if int(value) == 1 else "Risk-off",
                }
            )
            previous = value

    current_dd = float(signal_series.iloc[-1])
    current_mtum = float(
        prices["close"]["MTUM"].reindex(strategy.index).ffill().iloc[-1]
    )
    current_high = current_mtum / (1.0 + current_dd) if current_dd > -1 else np.nan
    signal_payload = {
        "drawdown": line(signal_series),
        "markers": markers,
        "thresholds": {
            "stop": -drawdown_stop,
            "recovery": -recovery,
        },
        "current": {
            "drawdown": current_dd,
            "state": "Risk-on" if int(state_series.iloc[-1]) == 1 else "Risk-off",
            "high": float(current_high) if np.isfinite(current_high) else 0.0,
        },
    }

    targets = result["targets"]
    switch_dates = targets.index[
        (targets.diff().abs().sum(axis=1).fillna(1.0) > 1e-9)
    ]
    trades = result["strategy"]["trades"]
    trades_by_ticker = {ticker: [] for ticker in TICKERS}
    for row in trades.itertuples(index=False):
        trades_by_ticker[row.Ticker].append(
            {
                "execDate": row.ExecDate.strftime("%Y-%m-%d"),
                "action": row.Action,
                "price": round(float(row.Price), 4),
                "regimeChange": row.SignalDate in switch_dates,
            }
        )
    return {
        "growth": {
            "strategy": line(growth_s),
            "static": line(growth_f),
            "spy": line(growth_b),
            "buyHold": buy_hold["growth"],
            "final": {
                "strategy": float(growth_s.iloc[-1]),
                "static": float(growth_f.iloc[-1]),
                "spy": float(growth_b.iloc[-1]),
            },
        },
        "drawdown": {
            "strategy": line(dd_s),
            "static": line(dd_f),
            "spy": line(dd_b),
            "buyHold": buy_hold["drawdown"],
            "max": {
                "strategy": float(dd_s.min()),
                "static": float(dd_f.min()),
                "spy": float(dd_b.min()),
            },
        },
        "weights": weight_payload,
        "signal": signal_payload,
        "prices": {
            ticker: {
                "candles": candles(
                    prices["open"][ticker].reindex(strategy.index),
                    prices["high"][ticker].reindex(strategy.index),
                    prices["low"][ticker].reindex(strategy.index),
                    prices["close"][ticker].reindex(strategy.index),
                ),
                "trades": trades_by_ticker[ticker],
            }
            for ticker in TICKERS
        },
        "rolling": {
            "strategy": line(rolling["strategy"]),
            "static": line(rolling_static["strategy"]),
            "spy": line(rolling["benchmark"]),
            "buyHold": buy_hold["rolling"],
            "summary": {
                "windows": int(rolling["summary"].loc["Windows", "Strategy"]),
                "strategy": clean_metrics(rolling["summary"]["Strategy"].drop("Windows").to_dict()),
                "static": clean_metrics(rolling_static["summary"]["Strategy"].drop("Windows").to_dict()),
                "spy": clean_metrics(rolling["summary"]["Benchmark"].drop("Windows").to_dict()),
                **buy_hold_rolling,
            },
        },
    }


# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
for key, value in BASELINE.items():
    if key not in st.session_state:
        st.session_state[key] = value


def reset_defaults() -> None:
    for key, value in BASELINE.items():
        st.session_state[key] = value
    st.session_state["price_options_revision"] = st.session_state.get("price_options_revision", 0) + 1


def save_curve_selection() -> None:
    selection = st.session_state.get("factor_chart")
    if isinstance(selection, (list, tuple)):
        st.session_state["selected_curves"] = [key for key in CURVE_LABELS if key in selection]


with st.sidebar:
    st.header("Scenario settings")
    st.markdown("#### Strategy")
    mtum_weight = st.slider(
        "MTUM weight when risk-on (%)",
        50,
        90,
        step=5,
        key="mtum_weight",
        help="Risk-off uses 100% minus this. The baseline is 70% MTUM / 30% USMV.",
    )
    derisk = st.slider(
        "Drawdown stop (%)",
        5,
        25,
        step=1,
        key="derisk",
        help="Cut momentum when MTUM closes this far below its trailing month-end high on a signal date.",
    )
    max_rerisk = min(20, derisk - 1)
    previous_max_rerisk = st.session_state.get("max_rerisk", max_rerisk)
    st.session_state["max_rerisk"] = max_rerisk
    previous_rerisk = st.session_state["rerisk"]
    # Changing the slider bounds changes its widget ID. Carry over the valid value.
    st.session_state["rerisk"] = min(previous_rerisk, max_rerisk)
    rerisk = st.slider(
        "Re-risk after recovery (%)",
        1,
        max_rerisk,
        step=1,
        key="rerisk",
        help="Restore momentum after it recovers this far from the high. It must be below the stop.",
    )
    if previous_max_rerisk != max_rerisk or previous_rerisk != rerisk:
        message = f"With the drawdown stop at {derisk}%, the re-risk range is now **1%–{max_rerisk}%**."
        if previous_rerisk != rerisk:
            message += f" Re-risk adjusted from {previous_rerisk}% to **{rerisk}%**."
        st.caption(message)
    lookback = st.slider(
        "High lookback (months)",
        3,
        12,
        step=1,
        key="lookback",
        help="Number of completed month-end closes used to find MTUM's trailing high.",
    )
    st.markdown("#### Rebalancing")
    weekly_periods = {
        f"{weeks} {'week' if weeks == 1 else 'weeks'}": weeks for weeks in range(1, 13)
    }
    rebalance_periods = list(weekly_periods)
    rebalance_periods.insert(4, BASELINE["rebalance_period"])
    rebalance_period = st.select_slider(
        "Rebalancing period",
        options=rebalance_periods,
        key="rebalance_period",
        help="Calendar month-end is the baseline. Week intervals check on the last trading session of each scheduled week.",
    )

rebalance_weeks = weekly_periods.get(rebalance_period)
if rebalance_weeks is None:
    schedule_label = rebalance_period
    regime_unit = "months"
else:
    schedule_label = f"Every {rebalance_period}"
    regime_unit = "checks"

with st.container(key="header-menus", width="content", horizontal=True, vertical_alignment="center"):
    with st.popover("Execution & Capital"):
        cost = st.slider(
            "Transaction cost (bps per side)",
            0,
            30,
            step=1,
            key="cost",
            help="Commission, spread and slippage. The baseline is 5 bps.",
        )
        lag = st.slider(
            "Execution lag (trading sessions)",
            1,
            3,
            step=1,
            key="lag",
            help="Trade at the close of the selected trading session after the signal.",
        )
        capital_was_invalid = st.session_state["capital"] is None
        if capital_was_invalid:
            st.session_state["capital"] = st.session_state.get("last_valid_capital", BASELINE["capital"])
        capital = st.number_input(
            "Initial capital (USD)",
            10_000,
            1_000_000,
            value=None,
            step=10_000,
            key="capital",
        )
        st.session_state["last_valid_capital"] = capital
        if capital_was_invalid:
            st.caption("Using the last valid capital amount. Enter $10,000 to $1,000,000.")
    baseline = (
        int(mtum_weight) == BASELINE["mtum_weight"]
        and int(derisk) == BASELINE["derisk"]
        and int(rerisk) == BASELINE["rerisk"]
        and int(lookback) == BASELINE["lookback"]
        and abs(float(cost) - BASELINE["cost"]) < 1e-9
        and int(lag) == BASELINE["lag"]
        and int(capital) == int(BASELINE["capital"])
        and rebalance_weeks is None
    )
    st.button("Reset Baseline", type="primary", on_click=reset_defaults, disabled=baseline)

# --------------------------------------------------------------------------- #
# Run
# --------------------------------------------------------------------------- #
try:
    prices_data = load_inputs(DATA_VERSION)
    scenario_inputs = {
        "mtum_weight": int(mtum_weight),
        "derisk": int(derisk),
        "rerisk": int(rerisk),
        "lookback": int(lookback),
        "cost": float(cost),
        "lag": int(lag),
        "capital": float(capital),
        "rebalance_weeks": rebalance_weeks,
    }
    result = run_scenario(prices_data["close"], **scenario_inputs)
except Exception as exc:
    st.error(f"Could not run the backtest: {exc}")
    st.stop()

equity = result["strategy"]["equity"]["Equity"]
first_return = equity.index[1].date()
equity_curves = {
    "strategy": equity,
    "static": result["static"]["equity"]["Equity"],
    "spy": result["spy"],
    **{ticker.lower(): prices_data["close"][ticker].reindex(equity.index) for ticker in TICKERS},
}
payload = build_payload(
    result,
    prices_data,
    equity_curves,
    drawdown_stop=derisk / 100.0,
    recovery=rerisk / 100.0,
)
payload["priceOptionsRevision"] = st.session_state.get("price_options_revision", 0)
last_close = equity.index[-1].date()

selected_curves = st.session_state.get("selected_curves", list(DEFAULT_CURVES))
show_strategy = "strategy" in selected_curves
headline = clean_metrics(performance_metrics(equity, result["spy"], result["rf_daily"]))
with np.errstate(invalid="ignore", divide="ignore"):
    curve_metrics = {
        key: (
            headline
            if key == "strategy"
            else clean_metrics(
                performance_metrics(equity_curves[key], result["spy"], result["rf_daily"])
            )
        )
        for key in selected_curves
    }
curve_rolling = {key: payload["rolling"]["summary"][key] for key in selected_curves}
final_values = {
    key: float(capital) * equity_curves[key].iloc[-1] / equity_curves[key].iloc[0]
    for key in selected_curves
}
baseline_equity = None
baseline_metrics = {}
baseline_worst = None
baseline_final_value = None
if show_strategy and not baseline:
    baseline_inputs = {key: value for key, value in BASELINE.items() if key != "rebalance_period"}
    try:
        baseline_result = run_scenario(prices_data["close"], **baseline_inputs, rebalance_weeks=None)
    except (ValueError, np.linalg.LinAlgError):
        baseline_result = None  # The selected schedule may work on a shorter history than the baseline.
    if baseline_result is not None:
        baseline_equity = baseline_result["strategy"]["equity"]["Equity"]
        baseline_metrics = performance_metrics(
            baseline_equity, baseline_result["spy"], baseline_result["rf_daily"]
        )
        baseline_worst = rolling_outcomes(
            baseline_equity, baseline_result["spy"]
        )["summary"].at["Worst", "Strategy"]
        baseline_final_value = BASELINE["capital"] * baseline_equity.iloc[-1] / baseline_equity.iloc[0]

# --------------------------------------------------------------------------- #
# Header and chart
# --------------------------------------------------------------------------- #
st.markdown(
    f"""
    <div class="dashboard-header">
      <div class="dashboard-title">
        <h1>{APP_NAME}</h1>
        <p>{GROUP_NAME} · MTUM and USMV · {first_return:%b %Y}–{last_close:%d %b %Y}</p>
      </div>
      <div class="scenario-summary">
        <span class="scenario-state {'baseline' if baseline else 'custom'}">
          {'Baseline' if baseline else 'Custom scenario'}
        </span>
        <p>{mtum_weight}% MTUM risk-on · {derisk}% stop · {rerisk}% re-risk · {lookback}m high</p>
        <p>{schedule_label} · {cost:.0f} bps per side · t+{lag} close</p>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if last_close < pd.Timestamp(ml.FACTOR_LAST_CLOSE).date():
    st.warning(f"Price history is available through {last_close:%d %B %Y}. Results use this shorter sample.")

spy_metrics = curve_metrics.get("spy", {})
with st.container(key="overview"):
    if show_strategy:
        growth_stat, risk_stat, sharpe_stat, value_stat = [col.container(gap=None) for col in st.columns(4)]
        growth_stat.metric(
            "CAGR, net",
            format_metric(headline["CAGR"], ".2%"),
            help="Compound annual growth rate after transaction costs.",
            **spy_delta(headline["CAGR"], spy_metrics.get("CAGR"), "pp"),
        )
        show_baseline_delta(growth_stat, headline["CAGR"], baseline_metrics.get("CAGR"), "pp")
        risk_stat.metric(
            "Max drawdown",
            format_metric(headline["MaxDrawdown"], ".2%"),
            help=f"{headline['MaxDrawdownPeak']} to {headline['MaxDrawdownTrough']}.",
            **spy_delta(headline["MaxDrawdown"], spy_metrics.get("MaxDrawdown"), "pp"),
        )
        show_baseline_delta(risk_stat, headline["MaxDrawdown"], baseline_metrics.get("MaxDrawdown"), "pp")
        sharpe_stat.metric(
            "Sharpe ratio",
            format_metric(headline["Sharpe"], ".2f"),
            help="Annualized excess return per unit of risk.",
            **spy_delta(headline["Sharpe"], spy_metrics.get("Sharpe")),
        )
        show_baseline_delta(sharpe_stat, headline["Sharpe"], baseline_metrics.get("Sharpe"))
        value_stat.metric(
            "Final value",
            f"${final_values['strategy']:,.0f}",
            help=f"Portfolio value from ${capital:,.0f} starting capital.",
            **spy_delta(final_values["strategy"], final_values.get("spy"), "$"),
        )
        show_baseline_delta(value_stat, final_values["strategy"], baseline_final_value, "$")

factor_chart(
    payload=payload,
    selectedCurves=selected_curves,
    default=selected_curves,
    key="factor_chart",
    on_change=save_curve_selection,
)

with st.container():
    if "mtum" in selected_curves or "usmv" in selected_curves:
        st.caption("The ETF buy-and-hold comparisons use dividend-adjusted prices before trading costs.")
    if show_strategy and result["targets"].index[0] > equity.index[0]:
        first_trade = result["strategy"]["trades"]["ExecDate"].min()
        st.caption(
            f"The first eligible signal is {result['targets'].index[0]:%d %B %Y}. "
            f"The first trade is {first_trade:%d %B %Y}. "
            "The strategy holds cash until then."
        )

# --------------------------------------------------------------------------- #
# Factor regressions
# --------------------------------------------------------------------------- #
# Alpha is the FF5 + momentum intercept. The Ken French files lag the price
# sample by a month or two, so the regression sample is reported explicitly.
factor_stats = {}
factor_error = None
try:
    factors = load_factors(FF5_MOMENTUM_END)
    factor_stats = {
        key: fm.ff5_momentum_regression(curve.pct_change(), factors)
        for key, curve in equity_curves.items()
        if key in selected_curves or key in ("strategy", "static")
    }
except Exception as exc:  # keep the page usable if the factor site is down
    factor_error = str(exc)

if factor_stats:
    strategy_alpha = factor_stats["strategy"]
    static_alpha = factor_stats["static"]
    strategy_sig_text = (
        "statistically significant"
        if abs(strategy_alpha["alpha_t"]) >= 1.96
        else "not statistically significant"
    )
    static_sig_text = (
        "statistically significant"
        if abs(static_alpha["alpha_t"]) >= 1.96
        else "not statistically significant"
    )
    alpha_kpi_label = "Alpha, FF5+MOM"
    alpha_kpi_value = strategy_alpha["alpha"]
    baseline_alpha = None
    if baseline_equity is not None:
        try:
            baseline_alpha = fm.ff5_momentum_regression(baseline_equity.pct_change(), factors)["alpha"]
        except (ValueError, np.linalg.LinAlgError):
            pass  # Keep the comparison on the same alpha model.
    alpha_kpi_help = (
        f"Annualized FF5 + momentum intercept; t = {strategy_alpha['alpha_t']:.2f}, "
        f"{strategy_sig_text} at the 5% level. "
        f"Factor sample {strategy_alpha['start']} to {strategy_alpha['end']}."
    )
else:
    alpha_kpi_label = "Alpha vs SPY (CAPM)"
    alpha_kpi_value = headline["Alpha"]
    baseline_alpha = baseline_metrics.get("Alpha")
    alpha_kpi_help = (
        f"Annualized CAPM intercept, t = {format_metric(headline['AlphaT'], '.2f')}. "
        "The Fama-French factors were unavailable."
    )

if factor_error:
    st.warning(
        f"Fama-French factors could not be loaded ({factor_error}). "
        "Alpha falls back to CAPM vs SPY."
    )

if factor_stats:
    alpha_model_text = (
        "**Alpha model:** alpha is the annualized intercept from a daily regression of excess "
        "returns on the six Fama-French factors: market (Mkt-RF), size (SMB), value (HML), "
        "profitability (RMW), investment (CMA) and momentum (Mom). The regression uses the "
        "Fama-French daily risk-free rate. The regression sample runs from "
        f"{strategy_alpha['start']} to "
        f"{strategy_alpha['end']} ({strategy_alpha['n']:,} daily observations), slightly "
        "shorter than the price sample. This is not a CAPM alpha."
    )
    alpha_reading_text = (
        f"**What the alpha says:** the FF5 + momentum alpha is {strategy_alpha['alpha']:.2%} "
        f"(t {strategy_alpha['alpha_t']:.2f}) for the strategy and {static_alpha['alpha']:.2%} "
        f"(t {static_alpha['alpha_t']:.2f}) for the static mix. The strategy alpha is "
        f"{strategy_sig_text} and the static alpha is {static_sig_text} at the 5% level. "
        "The pair's return is explained by its loadings, especially momentum "
        f"({strategy_alpha['betas']['Mom']:+.2f}, t {strategy_alpha['t_stats']['Mom']:+.1f}), "
        "not by an intercept. The drawdown overlay changes the path and the risk, not the "
        "factor-adjusted alpha."
    )
else:
    alpha_model_text = (
        "**Alpha model:** the Fama-French files could not be loaded, so the alpha shown is the "
        "single-factor CAPM intercept vs SPY. Reload the page to retry the FF5 + momentum model."
    )
    alpha_reading_text = ""

# --------------------------------------------------------------------------- #
# Tabs
# --------------------------------------------------------------------------- #
tab_perf, tab_risk, tab_trades, tab_method = st.tabs(["Performance", "Risk", "Trades & costs", "Methodology"])

with tab_perf:
    st.subheader("Headline measures")
    if show_strategy:
        strategy_worst = curve_rolling["strategy"]["Worst"]
        spy_worst = curve_rolling.get("spy", {}).get("Worst")
        with st.container(key="performance-metrics"):
            c1, c2, c3, c4, c5 = [col.container(gap=None) for col in st.columns(5)]
            c1.metric(
                "Volatility",
                format_metric(headline["Volatility"], ".2%"),
                help="Annualized standard deviation of daily returns.",
                **spy_delta(headline["Volatility"], spy_metrics.get("Volatility"), "pp", lower_is_better=True),
            )
            show_baseline_delta(
                c1, headline["Volatility"], baseline_metrics.get("Volatility"), "pp", lower_is_better=True
            )
            c2.metric("Beta vs SPY", format_metric(headline["Beta"], ".2f"), help="Daily regression slope.")
            show_baseline_delta(c2, headline["Beta"], baseline_metrics.get("Beta"), directional_only=True)
            c3.metric(alpha_kpi_label, format_metric(alpha_kpi_value, ".2%"), help=alpha_kpi_help)
            show_baseline_delta(c3, alpha_kpi_value, baseline_alpha, "pp")
            c4.metric(
                "IR vs SPY",
                format_metric(headline["InformationRatio"], ".2f"),
                help="Active return per unit of tracking error vs SPY.",
            )
            show_baseline_delta(c4, headline["InformationRatio"], baseline_metrics.get("InformationRatio"))
            c5.metric(
                "Worst 24 months",
                format_metric(strategy_worst, ".2%"),
                help="Worst overlapping 24-month return in the sample.",
                **spy_delta(strategy_worst, spy_worst, "pp"),
            )
            show_baseline_delta(c5, strategy_worst, baseline_worst, "pp")

    if selected_curves:
        perf_columns = {}
        static_label = f"Static {int(mtum_weight)}/{100 - int(mtum_weight)}"
        alpha_label = "Alpha, annualized (FF5 + MOM)" if factor_stats else "Alpha vs SPY (CAPM fallback)"
        groups = {
            "Returns": ("CAGR", "Average annual return (arithmetic)", "Final value"),
            "Risk": (
                "Volatility", "Maximum drawdown", "Worst 24-month return", "Beta vs SPY (daily slope)",
                "Tracking error vs SPY",
            ),
            "Risk-adjusted performance": ("Sharpe ratio", "Information ratio vs SPY", alpha_label),
        }
        for key, measures in curve_metrics.items():
            if factor_stats:
                alpha = factor_stats[key]["alpha"]
                alpha_t = factor_stats[key]["alpha_t"]
            else:
                alpha = measures["Alpha"] if key != "spy" else None
                alpha_t = measures["AlphaT"]
            alpha_text = (
                f"{format_metric(alpha, '.2%')} (t {format_metric(alpha_t, '.2f')})"
                if alpha is not None else "—"
            )
            label = static_label if key == "static" else CURVE_LABELS[key]
            perf_columns[label] = {
                "CAGR": format_metric(measures["CAGR"], ".2%"),
                "Average annual return (arithmetic)": format_metric(measures["ArithmeticReturn"], ".2%"),
                "Final value": f"${final_values[key]:,.0f}",
                "Volatility": format_metric(measures["Volatility"], ".2%"),
                "Maximum drawdown": format_metric(measures["MaxDrawdown"], ".2%"),
                "Worst 24-month return": format_metric(curve_rolling[key]["Worst"], ".2%"),
                "Beta vs SPY (daily slope)": format_metric(measures["Beta"], ".2f"),
                "Tracking error vs SPY": format_metric(measures["TrackingError"], ".2%") if key != "spy" else "—",
                "Sharpe ratio": format_metric(measures["Sharpe"], ".2f"),
                "Information ratio vs SPY": format_metric(measures["InformationRatio"], ".2f"),
                alpha_label: alpha_text,
            }
        perf = pd.DataFrame(perf_columns)
        show_performance_comparison(perf, selected_curves, groups)
        st.caption(f"Final values use {capital:,.0f} USD of starting capital.")

        if factor_stats:
            st.subheader("Factor exposures")
            primary_key = selected_curves[0]
            peer_keys = selected_curves[1:]
            exposure_specs = {
                **{factor: (fm.FACTOR_LABELS[factor], "+.2f", "+.1f") for factor in fm.FACTOR_COLUMNS},
                "alpha": ("Alpha, annualized", ".2%", ".2f"),
                "r2": ("R²", ".3f", None),
                "n": ("Observations", ",d", None),
            }
            exposures = {}
            for key in selected_curves:
                stats = factor_stats[key]
                exposures[key] = {
                    **{factor: (stats["betas"][factor], stats["t_stats"][factor]) for factor in fm.FACTOR_COLUMNS},
                    "alpha": (stats["alpha"], stats["alpha_t"]),
                    "r2": (stats["r2"], None),
                    "n": (stats["n"], None),
                }
            st.caption(f"Headline values for **{CURVE_LABELS[primary_key]}**.")
            with st.container(key="factor-exposures"):
                columns = st.columns(len(exposure_specs))
                for (measure, (label, spec, t_spec)), col in zip(exposure_specs.items(), columns):
                    estimate, t_stat = exposures[primary_key][measure]
                    with col.container(gap=None):
                        st.metric(label, format_metric(estimate, spec))
                        if t_spec is not None:
                            st.caption(f"t-statistic {format_metric(t_stat, t_spec)}")
                        for key in peer_keys:
                            peer_estimate, peer_t = exposures[key][measure]
                            detail = f" (t {format_metric(peer_t, t_spec)})" if t_spec is not None else ""
                            st.caption(f"{CURVE_LABELS[key]} **{format_metric(peer_estimate, spec)}**{detail}")
            sample = factor_stats[primary_key]
            st.caption(
                "Daily excess returns regressed on the Fama-French five factors plus momentum. "
                "Alpha is annualized. "
                f"The factor sample runs from {sample['start']} to {sample['end']}."
            )

        st.subheader("Distribution of monthly returns")
        distribution = monthly_return_distribution(equity_curves, selected_curves)
        if distribution:
            factor_chart(
                payload={"distribution": {"curves": distribution, "binWidth": MONTHLY_RETURN_BIN_WIDTH}},
                view="distribution",
                key="monthly_return_distribution",
            )
            st.caption(
                "The horizontal axis shows monthly returns. The vertical axis shows the share of months "
                f"in each {MONTHLY_RETURN_BIN_WIDTH}-percentage-point bin."
            )
        else:
            st.info("The distribution needs at least one return between two month-end closes.")
    else:
        st.info("Select an equity curve to see headline measures.")

    if show_strategy:
        st.subheader("Strategy allocation")
        daily_weights = result["strategy"]["weights"]
        invested_weights = daily_weights.loc[daily_weights.sum(axis=1).gt(0)]
        target = result["targets"].iloc[-1]
        show_allocation_figure(
            target,
            daily_weights.iloc[-1],
            invested_weights.mean(),
            risk_on=bool(result["state"].iloc[-1]),
            as_of=last_close,
        )

with tab_risk:
    if selected_curves:
        st.subheader("Drawdown comparison")
        with st.container(key="risk-drawdowns"):
            for key, col in zip(selected_curves, st.columns(len(selected_curves))):
                measures = curve_metrics[key]
                peak = pd.Timestamp(measures["MaxDrawdownPeak"])
                trough = pd.Timestamp(measures["MaxDrawdownTrough"])
                with col.container(gap=None):
                    st.metric(
                        CURVE_LABELS[key],
                        format_metric(measures["MaxDrawdown"], ".2%"),
                        help="Maximum drawdown with its peak and trough dates.",
                    )
                    st.caption(f"{peak:%d %b %Y} → {trough:%d %b %Y}")

        st.subheader("Overlapping 24-month returns")
        window_count = payload["rolling"]["summary"]["windows"]
        if window_count:
            outcome_labels = {
                "Worst": "Worst window",
                "Median": "Median window",
                "Best": "Best window",
                "% Positive": "Positive windows",
            }
            primary_key = selected_curves[0]
            peer_keys = selected_curves[1:]
            primary_rolling = curve_rolling[primary_key]
            spy_rolling = curve_rolling.get("spy", {}) if primary_key != "spy" else {}
            st.caption(f"Headline values for **{CURVE_LABELS[primary_key]}**.")
            with st.container(key="risk-rolling"):
                for (outcome, label), col in zip(outcome_labels.items(), st.columns(len(outcome_labels))):
                    spec = ".1%" if outcome == "% Positive" else ".2%"
                    value = primary_rolling[outcome]
                    with col.container(gap=None):
                        st.metric(
                            label,
                            format_metric(value, spec),
                            **spy_delta(value, spy_rolling.get(outcome), "pp"),
                        )
                        for key in peer_keys:
                            peer = format_metric(curve_rolling[key][outcome], spec)
                            st.caption(f"{CURVE_LABELS[key]} **{peer}**")
            st.caption(f"{window_count:,} overlapping windows, which share many of the same observations.")
        else:
            st.info("24-month returns need at least 505 trading closes.")
    else:
        st.info("Select an equity curve to see risk measures.")

    if show_strategy:
        st.subheader("Drawdown-stop history")
        signal_state = result["state"]
        signal_dd = result["drawdown"]
        risk_on = int((signal_state == 1).sum())
        risk_off = int((signal_state == 0).sum())
        regime_table = pd.DataFrame(
            {
                regime_unit.capitalize(): [risk_on, risk_off],
                "Share": [risk_on / len(signal_state), risk_off / len(signal_state)],
            },
            index=["Risk-on", "Risk-off"],
        )
        changes = signal_state[signal_state != signal_state.shift()]
        switch_rows = [
            {
                "Date": d.date(),
                "State": "Risk-on" if int(value) == 1 else "Risk-off",
                "MTUM drawdown": f"{signal_dd.loc[d]:.2%}",
            }
            for d, value in changes.items()
        ]
        with st.container(key="risk-history"):
            regime_col, signals_col = st.columns([1, 1.45], gap="medium")
            with regime_col:
                st.markdown("#### Time in each regime")
                show_comparison_table(
                    regime_table,
                    "Regime",
                    columns={
                        "Share": st.column_config.ProgressColumn(
                            "Share of checks", min_value=0, max_value=1, format="percent", color="#007269"
                        ),
                    },
                )
                st.caption(
                    f"At the latest signal on {signal_dd.index[-1]:%d %B %Y}, MTUM stood "
                    f"**{signal_dd.iloc[-1]:.2%}** from its trailing high. "
                    f"The state was **{'Risk-on' if int(signal_state.iloc[-1]) == 1 else 'Risk-off'}**. "
                    f"The stop is **{int(derisk)}%**, and the re-risk threshold is **{int(rerisk)}%**."
                )
            with signals_col:
                st.markdown("#### Signal history")
                show_comparison_table(
                    pd.DataFrame(switch_rows),
                    row_label=None,
                    columns={
                        "Date": st.column_config.DateColumn("Signal date", format="DD MMM YYYY", alignment="left"),
                        "State": st.column_config.Column(alignment="left"),
                        "MTUM drawdown": st.column_config.Column(alignment="left"),
                    },
                    height="auto",
                )
                st.caption(
                    "The rule uses scheduled closes and orders follow the execution lag. "
                    "The portfolio can suffer larger drawdowns between checks because both sleeves hold equities."
                )

with tab_trades:
    st.subheader("Trade log")
    trades = result["strategy"]["trades"]
    trade_totals = trade_summary(trades, equity)
    gross_equity = equity
    gross_cagr = headline["CAGR"]
    if cost:
        gross = run_scenario(prices_data["close"], **(scenario_inputs | {"cost": 0.0}))
        gross_equity = gross["strategy"]["equity"]["Equity"]
        gross_cagr = performance_metrics(gross_equity, result["spy"], result["rf_daily"])["CAGR"]
    annualized_cost_impact = (gross_cagr - headline["CAGR"]) * 10_000
    gross_final = gross_equity.iloc[-1]
    net_final = equity.iloc[-1]
    with st.container(key="trade-stats"):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(":material/swap_horiz: Trades", trade_totals["Trades"])
        c2.metric(":material/balance: Rebalances", trade_totals["Rebalances"])
        c3.metric(
            ":material/repeat: Traded notional / NAV",
            f"{trade_totals['Turnover']:.2f}x/yr",
            help="Total buy and sell notional divided by average NAV and sample years.",
        )
        c4.metric(
            ":material/payments: Annualized cost impact",
            f"{annualized_cost_impact:.2f} bps",
            help="Gross CAGR minus net CAGR using the same prices, target weights and trade timing.",
        )
    st.caption(
        f"Total costs were **\\${trade_totals['TotalFees']:,.0f}** on **\\${capital:,.0f}** of initial capital. "
        f"The average ticket was **\\${trade_totals['AverageTrade']:,.0f}**. The static mix is charged the same "
        "cost assumption at each scheduled rebalance."
    )
    st.caption(
        f"The strategy finished at **\\${gross_final:,.2f}** before trading fees and "
        f"**\\${net_final:,.2f}** after fees, a modeled difference of **\\${gross_final - net_final:,.2f}**."
    )

    if trades.empty:
        st.info("No trades in this scenario.")
    else:
        show = trades[["SignalDate", "ExecDate", "Ticker", "Action", "Price", "Notional", "Fee"]].copy()
        show["SignalDate"] = pd.to_datetime(show["SignalDate"]).dt.date
        show["ExecDate"] = pd.to_datetime(show["ExecDate"]).dt.date
        show["Action"] = show["Action"].str.title()
        action_colors = {"Buy": "color: #197653", "Sell": "color: #a83f37"}
        trade_log = show.style.map(action_colors.get, subset=["Action"]).format(
            {column: "${:,.2f}" for column in ("Price", "Notional", "Fee")}
        )
        st.dataframe(
            trade_log,
            column_config={
                "SignalDate": "Signal Date",
                "ExecDate": "Execution Date",
                "Price": "Price (USD/share)",
                "Notional": "Notional (USD)",
                "Fee": "Fee (USD)",
            },
            width="stretch",
            hide_index=True,
        )

    st.subheader("Cost, lookback and stop sensitivity")
    show_sensitivity = st.session_state.get("show_sensitivity", False)
    with st.container(key="sensitivity-action"):
        st.button(
            "Hide sensitivity analysis" if show_sensitivity else "Run sensitivity analysis",
            type="primary",
            key="sensitivity-toggle",
            on_click=st.session_state.update,
            kwargs={"show_sensitivity": not show_sensitivity},
        )
    if show_sensitivity:
        sens = sensitivity(
            prices_data["close"],
            int(mtum_weight),
            int(derisk),
            int(rerisk),
            int(lookback),
            float(cost),
            int(lag),
            float(capital),
            rebalance_weeks,
        )
        st.caption("Green is better and red is worse versus the current scenario. A smaller drawdown is better.")
        measures = {
            "CAGR": ("cagr", headline["CAGR"], ".2%"),
            "Sharpe": ("sharpe", headline["Sharpe"], ".2f"),
            "Max DD": ("maxdd", headline["MaxDrawdown"], ".2%"),
        }
        for key, label in [
            ("cost", "Cost (bps/side)"),
            ("lookback", "Lookback (months)"),
            ("stop", "Stop (recovery = half)"),
        ]:
            rows = sens[key]
            table = pd.DataFrame(
                {name: [item.get(field) for item in rows] for name, (field, _, _) in measures.items()},
                index=pd.Index([item["label"] for item in rows], name=label),
                dtype=float,
            ).replace([np.inf, -np.inf], np.nan)
            if any("error" in item for item in rows):
                table["Status"] = [item.get("error", "") for item in rows]
            styled = table.style.format(
                {name: "{:" + spec + "}" for name, (_, _, spec) in measures.items()}, na_rep="—"
            )
            for name, (_, reference, spec) in measures.items():
                styled.map(style_sensitivity_value, subset=[name], reference=reference, spec=spec)
            st.dataframe(styled, width="stretch")

with tab_method:
    st.subheader("The rule")
    st.write(
        "At each scheduled check, compare MTUM's close with the highest of its recent completed "
        "month-end closes. If the strategy is "
        "risk-on and the drawdown is at or below the stop, switch to risk-off. If it is risk-off "
        "and the drawdown recovers to the re-risk threshold or better, switch back to risk-on. "
        "Otherwise hold the current state. The default is 70% MTUM / 30% USMV when risk-on, "
        "30% MTUM / 70% USMV when risk-off, a 10% stop and a 5% recovery. The hysteresis means a "
        "drawdown between -10% and -5% holds the prior state."
    )
    st.markdown(
        "**Why the stop is on the factor's own price:** it does not forecast a macro regime. It "
        "reacts to the momentum sleeve's own impairment, which is the risk we are trying to "
        "control. The low-vol sleeve is the defensive leg. The trade-off is that the rule is late "
        "at the start of a fast crash and can whipsaw at a V-shaped bottom."
    )
    st.markdown(
        "**Execution.** The baseline checks at calendar month-end. Intervals in weeks use the last "
        "trading close of each scheduled Friday-ending week and the month-end high known by that date. "
        "The weekly cadence is anchored to the first Friday on or after the stated sample start. "
        f"The baseline executes at the close of the t+{BASELINE['lag']} U.S. trading session after the signal. "
        "The static comparator uses the selected schedule and pays the same costs."
    )
    st.markdown(
        f"""
        **Default:** {BASELINE['mtum_weight']}% MTUM / {100 - BASELINE['mtum_weight']}% USMV when risk-on;
        {100 - BASELINE['mtum_weight']}% MTUM / {BASELINE['mtum_weight']}% USMV when risk-off. Stop
        **{BASELINE['derisk']}%**, re-risk **{BASELINE['rerisk']}%**, high lookback
        **{BASELINE['lookback']} months**, cost **{BASELINE['cost']:.0f} bps** per side, execution
        **t+{BASELINE['lag']}** close.

        **Data.** Yahoo Finance adjusted OHLC for MTUM, USMV and SPY, with ^IRX for the
        risk-free rate. Returns run from {first_return:%d %B %Y} through {last_close:%d %B %Y}.
        The submitted price cutoff is {pd.Timestamp(ml.FACTOR_LAST_CLOSE):%d %B %Y}. Calendar
        month-end signals use completed months. The FF5 + momentum factor cutoff is
        {pd.Timestamp(FF5_MOMENTUM_END):%d %B %Y}.

        **Metric definitions:** CAGR is geometric; volatility uses 252 trading days; Sharpe uses
        daily excess returns; beta is a daily regression slope and is **not** annualized; alpha is
        defined below; the information ratio is annualized active return divided by annualized
        tracking error.

        **Limitations:** the 10%/5% thresholds were chosen after inspecting the 2026 episode, so
        they are in-sample. The sample has only about 12 years and seven switches, and it contains
        one fast COVID crash where the stop was too late to reduce the maximum drawdown. Both ETFs
        are long U.S. equity, so the pair still carries market beta and is not market-neutral. No
        taxes, tracking error or borrow costs. The static pair is the robust core; the timing
        overlay should be judged over many regimes, not one turn.
        """
    )
    st.markdown(alpha_model_text)
    if alpha_reading_text:
        st.markdown(alpha_reading_text)
    st.info(
        "This is an educational research dashboard. It is not investment advice, and past "
        "performance does not guarantee future results."
    )
    st.markdown(
        "**Generative AI:** the factor-pair strategy, page and component were implemented with "
        "DeepSeek V4.1 Flash via OpenCode. The calculations remain in `momentum_lowvol.py`, "
        "`backtest_engine.py` and `factor_model.py`; they are not generated by the UI. See "
        "`AI_DISCLOSURE.md` for the full disclosure; the group must review and own the strategy."
    )

st.caption(
    f"{GROUP_NAME} · {APP_NAME} · Data: Yahoo Finance · "
    "Charting: TradingView Lightweight Charts · Historical simulation, not investment advice."
)
