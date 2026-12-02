"""Momentum x Low Vol factor-pair strategy.

A long-only pair of MTUM and USMV. The momentum sleeve is cut when its own
month-end close falls far enough below its trailing high, and restored after a
partial recovery. The hysteresis is deliberate: it avoids switching on every
small drawdown and keeps the pair invested most of the time.

The generic monthly ETF engine and performance measures live in
``backtest_engine.py`` so the strategy, tests and dashboard use one accounting.
"""

from __future__ import annotations

from typing import Mapping

import numpy as np
import pandas as pd

from backtest_engine import (
    TRADING_DAYS,
    discount_yield_to_daily_return,
    download_prices,
    performance_metrics,
    rolling_outcomes,
    run_monthly_etf_backtest,
    run_scheduled_etf_backtest,
)
from factor_model import ff5_momentum_regression

MOMENTUM = "MTUM"
LOW_VOL = "USMV"
FACTOR_TICKERS = (MOMENTUM, LOW_VOL)
FACTOR_BENCHMARK = "SPY"
FACTOR_RF = "^IRX"
FACTOR_START = "2014-01-01"
# The Yahoo Finance API confirmed the final trading close for November 2026.
FACTOR_END = "2026-11-30"
FACTOR_LAST_CLOSE = "2026-11-30"
FACTOR_WARMUP_START = "2013-06-01"

FACTOR_BASELINE = {
    "mtum_weight": 0.70,
    "drawdown_stop": 0.10,
    "recovery": 0.05,
    "lookback_months": 6,
    "cost_bps": 5.0,
    "lag": 2,
}


def download_factor_data() -> dict:
    """Adjusted OHLC for MTUM, USMV, SPY and the risk-free proxy."""
    # The sample ends at the documented close. FACTOR_END labels the month.
    end_exclusive = (pd.Timestamp(FACTOR_LAST_CLOSE) + pd.Timedelta(days=1)).date().isoformat()
    return download_prices(
        FACTOR_TICKERS,
        start=FACTOR_WARMUP_START,
        end=end_exclusive,
        benchmark=FACTOR_BENCHMARK,
        rf_ticker=FACTOR_RF,
    )


def monthly_closes(close: pd.DataFrame) -> pd.DataFrame:
    """Completed month-end adjusted closes for the two factor sleeves.

    Exclude a trailing partial month when the sample ends before its final
    weekday session. Earlier months remain included because later observations
    establish that those months have completed.
    """
    monthly = close.loc[:, list(FACTOR_TICKERS)].resample("ME").last()
    if not close.empty:
        last_date = pd.Timestamp(close.index[-1]).normalize()
        calendar_month_end = last_date + pd.offsets.MonthEnd(0)
        expected_last_weekday = pd.offsets.BMonthEnd().rollback(calendar_month_end)
        if last_date < expected_last_weekday:
            monthly = monthly.loc[monthly.index.to_period("M") < last_date.to_period("M")]
    monthly.index = monthly.index.to_period("M").to_timestamp("M")
    return monthly


def weekly_signal_closes(close: pd.Series, weeks: int) -> pd.Series:
    """Sample completed Friday weeks on a fixed cadence, using actual trading dates."""
    if isinstance(weeks, bool) or not isinstance(weeks, (int, np.integer)) or not 1 <= weeks <= 12:
        raise ValueError("Rebalance frequency must be a whole number from 1 to 12 weeks.")
    if close.empty:
        return close

    weekly = close.resample("W-FRI").last()
    anchor = pd.offsets.Week(weekday=4).rollforward(pd.Timestamp(FACTOR_START))
    elapsed_weeks = (weekly.index - anchor).days // 7
    eligible = (weekly.index <= close.index[-1]) & (elapsed_weeks % weeks == 0)
    signals = weekly.loc[eligible].dropna()
    last_sessions = close.dropna().index.to_series().resample("W-FRI").last()
    return signals.set_axis(pd.DatetimeIndex(last_sessions.reindex(signals.index), name=close.index.name))


def drawdown_states(
    monthly_close: pd.Series,
    *,
    lookback_months: int = 6,
    drawdown_stop: float = 0.10,
    recovery: float = 0.05,
    signal_close: pd.Series | None = None,
) -> tuple[pd.Series, pd.Series]:
    """Return the risk-on/off state and the drawdown from the trailing high.

    State 1 is risk-on (the normal momentum weight); state 0 is risk-off.
    The state changes only when the drawdown crosses the stop or the recovery
    threshold, so a value between the two holds the previous state.
    Weekly signals use only month-end highs available by the signal date.
    """
    if lookback_months < 1:
        raise ValueError("The high lookback must be at least one month.")
    if not 0 < drawdown_stop < 1:
        raise ValueError("The drawdown stop must be between 0% and 100%.")
    if not 0 < recovery < drawdown_stop:
        raise ValueError("The recovery threshold must be positive and below the stop.")

    high = monthly_close.rolling(int(lookback_months)).max()
    if signal_close is None:
        signal_close = monthly_close
    else:
        high = high.reindex(signal_close.index, method="ffill")
    drawdown = (signal_close / high - 1.0).clip(upper=0.0)

    states = []
    current = 1
    # Treat a close exactly at a threshold as a crossing despite roundoff.
    stop_level = -drawdown_stop + 1e-12
    recovery_level = -recovery - 1e-12
    for value in drawdown:
        if pd.isna(value):
            states.append(np.nan)
            continue
        if current == 1 and value <= stop_level:
            current = 0
        elif current == 0 and value >= recovery_level:
            current = 1
        states.append(current)

    state = pd.Series(states, index=drawdown.index).dropna().astype(int)
    return state, drawdown.loc[state.index]


def factor_targets(
    monthly_close: pd.DataFrame,
    *,
    mtum_weight: float = FACTOR_BASELINE["mtum_weight"],
    lookback_months: int = FACTOR_BASELINE["lookback_months"],
    drawdown_stop: float = FACTOR_BASELINE["drawdown_stop"],
    recovery: float = FACTOR_BASELINE["recovery"],
    signal_close: pd.Series | None = None,
) -> tuple[pd.Series, pd.Series, pd.DataFrame]:
    """Build the scheduled targets from the momentum drawdown state."""
    if not 0 < mtum_weight < 1:
        raise ValueError("The momentum weight must be between 0% and 100%.")

    state, drawdown = drawdown_states(
        monthly_close[MOMENTUM],
        lookback_months=lookback_months,
        drawdown_stop=drawdown_stop,
        recovery=recovery,
        signal_close=signal_close,
    )
    weight = pd.Series(
        np.where(state == 1, mtum_weight, 1.0 - mtum_weight),
        index=state.index,
        name=MOMENTUM,
    )
    targets = pd.DataFrame(
        {
            MOMENTUM: weight,
            LOW_VOL: 1.0 - weight,
        },
        index=state.index,
    )
    return state, drawdown, targets


def run_factor_scenario(
    close: pd.DataFrame,
    *,
    mtum_weight: float = FACTOR_BASELINE["mtum_weight"],
    lookback_months: int = FACTOR_BASELINE["lookback_months"],
    drawdown_stop: float = FACTOR_BASELINE["drawdown_stop"],
    recovery: float = FACTOR_BASELINE["recovery"],
    cost_bps: float = FACTOR_BASELINE["cost_bps"],
    lag: int = FACTOR_BASELINE["lag"],
    initial_cash: float = 100_000.0,
    rebalance_weeks: int | None = None,
) -> dict:
    """Run both portfolios on the selected schedule, defaulting to month-end."""
    close = close.loc[:FACTOR_END]
    monthly = monthly_closes(close)
    signals = None if rebalance_weeks is None else weekly_signal_closes(close[MOMENTUM], rebalance_weeks)
    state, drawdown, targets = factor_targets(
        monthly,
        mtum_weight=mtum_weight,
        lookback_months=lookback_months,
        drawdown_stop=drawdown_stop,
        recovery=recovery,
        signal_close=signals,
    )

    base = pd.Timestamp(FACTOR_START) - pd.Timedelta(days=1)
    prices = close.loc[base:FACTOR_END]
    targets = targets.loc[base:FACTOR_END]
    if targets.empty:
        raise ValueError(f"Price history is too short for a {lookback_months}-month lookback.")
    static_targets = pd.DataFrame(
        [{MOMENTUM: mtum_weight, LOW_VOL: 1.0 - mtum_weight}] * len(targets),
        index=targets.index,
    )

    backtest = run_monthly_etf_backtest if rebalance_weeks is None else run_scheduled_etf_backtest
    strategy = backtest(prices, targets, lag=lag, cost_bps=cost_bps, initial_cash=initial_cash)
    static = backtest(prices, static_targets, lag=lag, cost_bps=cost_bps, initial_cash=initial_cash)
    gross_strategy = (
        backtest(prices, targets, lag=lag, cost_bps=0, initial_cash=initial_cash)
        if cost_bps
        else strategy
    )
    gross_static = (
        backtest(prices, static_targets, lag=lag, cost_bps=0, initial_cash=initial_cash)
        if cost_bps
        else static
    )

    spy = prices[FACTOR_BENCHMARK]
    rf_quote = close[FACTOR_RF].ffill().shift(1)
    rf_daily = discount_yield_to_daily_return(rf_quote).loc[prices.index]

    return {
        "strategy": strategy,
        "static": static,
        "gross_strategy": gross_strategy,
        "gross_static": gross_static,
        "spy": spy,
        "rf_daily": rf_daily,
        "state": state.loc[base:FACTOR_END],
        "drawdown": drawdown.loc[base:FACTOR_END],
        "targets": targets,
        "mtum_weight": float(mtum_weight),
        "lookback_months": int(lookback_months),
        "drawdown_stop": float(drawdown_stop),
        "recovery": float(recovery),
    }


def factor_metrics(
    result: Mapping, factors: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Report the same performance measures for the notebook and Streamlit.

    When ``factors`` is supplied, alpha is the FF5 + momentum intercept;
    otherwise the table falls back to the CAPM alpha and labels it explicitly.
    """
    spy = result["spy"]
    rf_daily = result["rf_daily"]
    static_label = f"Static {result['mtum_weight']:.0%}/{1 - result['mtum_weight']:.0%}"
    columns = {}
    for label, key in [("Momentum x Low Vol", "strategy"), (static_label, "static")]:
        equity = result[key]["equity"]
        net = performance_metrics(equity, spy, rf_daily)
        gross = performance_metrics(result[f"gross_{key}"]["equity"], spy, rf_daily)
        rolling = rolling_outcomes(equity, spy)["summary"]
        row = {
            "Maximum drawdown": net["MaxDrawdown"],
            "Worst rolling 24 months": rolling.loc["Worst", "Strategy"],
            "Net Sharpe": net["Sharpe"],
            "Gross Sharpe": gross["Sharpe"],
            "Annualized average return": net["ArithmeticReturn"],
            "Annualized volatility": net["Volatility"],
            "Beta vs SPY": net["Beta"],
            "Information ratio vs SPY": net["InformationRatio"],
        }
        if factors is not None:
            alpha = ff5_momentum_regression(equity["Equity"].pct_change(), factors)
            row["Alpha, FF5 + momentum"] = alpha["alpha"]
            row["Alpha t-stat, FF5 + momentum"] = alpha["alpha_t"]
        else:
            row["CAPM alpha vs SPY"] = net["Alpha"]
            row["CAPM alpha t-stat"] = net["AlphaT"]
        columns[label] = row
    return pd.DataFrame(columns)
