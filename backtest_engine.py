"""Generic long-only monthly ETF backtest and performance metrics.

Extracted from the Treasury Yield Trend module so the factor strategy can use
the same accounting without importing Treasury-specific code. The engine holds
one target per month, executes on the close of the lag-th session after the
signal, charges proportional costs on traded notional, and reports the metrics
required by the 2270 brief.
"""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd
import yfinance as yf

TRADING_DAYS = 252
DEFAULT_TICKER = "MTUM"
DEFAULT_BENCHMARK = "SPY"
DEFAULT_RF = "^IRX"



def download_prices(
    tickers: Iterable[str] = (DEFAULT_TICKER,),
    start: str = "2008-01-01",
    end: str = "2026-01-01",
    benchmark: str = DEFAULT_BENCHMARK,
    rf_ticker: str = DEFAULT_RF,
) -> dict[str, pd.DataFrame | pd.DatetimeIndex | None]:
    """Download adjusted OHLC data through Yahoo Finance.

    Returns a dictionary with ``open``, ``close``, ``volume`` and ``calendar``.
    The calendar is the benchmark's trading calendar.
    """
    tickers = list(dict.fromkeys(list(tickers)))
    all_tickers = list(dict.fromkeys(tickers + [benchmark, rf_ticker]))

    raw = yf.download(
        all_tickers,
        start=start,
        end=end,
        auto_adjust=True,
        progress=False,
        threads=True,
        group_by="column",
    )
    if raw is None or raw.empty:
        raise ValueError("Yahoo Finance returned no data. Check the tickers and dates.")

    if isinstance(raw.columns, pd.MultiIndex):
        first_level = list(raw.columns.get_level_values(0))
        if "Close" in first_level:
            close = raw["Close"].copy()
            open_ = raw["Open"].copy()
            high = raw["High"].copy()
            low = raw["Low"].copy()
            volume = raw["Volume"].copy() if "Volume" in first_level else None
        else:
            close = raw.xs("Close", axis=1, level=1).copy()
            open_ = raw.xs("Open", axis=1, level=1).copy()
            high = raw.xs("High", axis=1, level=1).copy()
            low = raw.xs("Low", axis=1, level=1).copy()
            volume = (
                raw.xs("Volume", axis=1, level=1).copy()
                if "Volume" in raw.columns.get_level_values(1)
                else None
            )
    else:
        if "Close" not in raw.columns:
            raise ValueError("Could not find a Close column in the downloaded data.")
        close = raw[["Close"]].copy()
        open_ = raw[["Open"]].copy()
        high = raw[["High"]].copy()
        low = raw[["Low"]].copy()
        volume = raw[["Volume"]].copy() if "Volume" in raw.columns else None
        close.columns = [tickers[0]]
        open_.columns = [tickers[0]]
        high.columns = [tickers[0]]
        low.columns = [tickers[0]]
        if volume is not None:
            volume.columns = [tickers[0]]

    close = close.reindex(columns=all_tickers)
    open_ = open_.reindex(columns=all_tickers)
    high = high.reindex(columns=all_tickers)
    low = low.reindex(columns=all_tickers)
    if volume is not None:
        volume = volume.reindex(columns=all_tickers)

    if benchmark not in close.columns or close[benchmark].dropna().empty:
        raise ValueError(f"No usable data for benchmark {benchmark}.")

    calendar = close[benchmark].dropna().index
    calendar = calendar.tz_localize(None) if calendar.tz is not None else calendar
    close = close.reindex(calendar)
    open_ = open_.reindex(calendar)
    high = high.reindex(calendar)
    low = low.reindex(calendar)
    if volume is not None:
        volume = volume.reindex(calendar)

    return {
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
        "calendar": calendar,
    }


def run_monthly_etf_backtest(
    close: pd.DataFrame,
    targets: pd.DataFrame,
    *,
    lag: int = 2,
    cost_bps: float = 5.0,
    initial_cash: float = 100_000.0,
) -> dict:
    """Execute long-only ETF targets on the close of the lag-th session after each signal.

    The caller supplies adjusted closes on the US equity trading calendar,
    starting with a base close on or before the first signal, and one row of
    target weights per signal. A signal can fall on a nontrading date.
    """
    if not isinstance(lag, int) or lag < 1:
        raise ValueError("The lag must be a positive number of trading sessions.")
    if not 0 <= cost_bps <= 100 or not np.isfinite(initial_cash) or initial_cash <= 0:
        raise ValueError("Use positive initial capital and trading costs between 0 and 100 bps per side.")
    if close.index.has_duplicates or not close.index.is_monotonic_increasing:
        raise ValueError("Price dates must be unique and in ascending order.")
    if len(close) < 2 or targets.empty or targets.index.to_period("M").has_duplicates:
        raise ValueError("Provide at least two price dates and at most one target per month.")
    if targets.index.min() < close.index[0] or targets.columns.has_duplicates:
        raise ValueError("Use unique ETF tickers and begin the price calendar on or before the first signal.")

    prices = close.reindex(columns=targets.columns).to_numpy(dtype=float)
    invalid_price = ~np.isfinite(prices) | (prices <= 0)
    if invalid_price.any():
        day, asset = np.argwhere(invalid_price)[0]
        raise ValueError(f"Missing or invalid adjusted close for {targets.columns[asset]} on {close.index[day]:%Y-%m-%d}.")

    weights = targets.to_numpy(dtype=float)
    totals = weights.sum(axis=1)
    if not np.isfinite(weights).all() or (weights < 0).any() or not np.allclose(totals, 1, rtol=0, atol=1e-8):
        raise ValueError("Each row of target weights must be nonnegative and sum to 100%.")
    weights = weights / totals[:, None]

    execution_days = close.index.searchsorted(targets.index, side="right") + lag - 1
    orders = {day: row for row, day in enumerate(execution_days) if day < len(close)}
    if not orders:
        raise ValueError("There are no executable orders within the price sample.")
    if len(orders) != (execution_days < len(close)).sum():
        raise ValueError("Multiple signals resolve to the same execution date.")

    cash = float(initial_cash)
    shares = np.zeros(len(targets.columns))
    cost = cost_bps / 10_000
    equity_rows = []
    trade_rows = []
    weight_rows = []
    for day, price in enumerate(prices):
        marked_holdings = shares * price
        nav = cash + marked_holdings.sum()
        if day in orders:
            row = orders[day]
            target = weights[row]
            after_fee = nav
            # The iteration is a contraction of at most 1% at allowed fee rates.
            # Solve post-fee NAV so both sides are paid and no cash is borrowed.
            for _ in range(8):
                after_fee = nav - cost * np.abs(target * after_fee - marked_holdings).sum()
            allocation = target * after_fee
            for asset, change in enumerate(allocation - marked_holdings):
                if abs(change) > 1e-10:
                    trade_rows.append((
                        targets.index[row], close.index[day], targets.columns[asset],
                        "buy" if change > 0 else "sell", price[asset], abs(change), abs(change) * cost,
                    ))
            shares = allocation / price
            cash = 0.0
            marked_holdings = allocation
        invested = marked_holdings.sum()
        nav = cash + invested
        weight_rows.append(marked_holdings / nav if nav > 0 else np.zeros(len(targets.columns)))
        equity_rows.append((nav, cash, invested))

    equity = pd.DataFrame(equity_rows, index=close.index, columns=["Equity", "Cash", "Invested"])
    trades = pd.DataFrame(trade_rows, columns=["SignalDate", "ExecDate", "Ticker", "Action", "Price", "Notional", "Fee"])
    daily_weights = pd.DataFrame(weight_rows, index=close.index, columns=targets.columns)
    return {"equity": equity, "trades": trades, "weights": daily_weights}


def performance_metrics(
    equity: pd.Series | pd.DataFrame,
    benchmark: pd.Series,
    rf_daily: pd.Series,
    periods: int = TRADING_DAYS,
) -> dict:
    """Required performance measures plus supporting evidence.

    Alpha is the annualized regression intercept of daily excess returns.
    Beta is the daily covariance slope and is *not* annualized.
    The information ratio is benchmark-relative: mean(active) / std(active).
    """
    if isinstance(equity, pd.DataFrame):
        equity = equity["Equity"]
    equity = equity.astype(float)
    benchmark = benchmark.astype(float).reindex(equity.index)

    returns = equity.pct_change(fill_method=None).dropna()
    bench_returns = benchmark.pct_change(fill_method=None).reindex(returns.index).dropna()
    returns = returns.reindex(bench_returns.index)
    rf = rf_daily.reindex(returns.index).ffill()

    excess = returns - rf
    bench_excess = bench_returns - rf
    years = len(returns) / periods

    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1.0 / years) - 1.0
    bench_cagr = (benchmark.iloc[-1] / benchmark.iloc[0]) ** (1.0 / years) - 1.0
    arithmetic = returns.mean() * periods
    bench_arithmetic = bench_returns.mean() * periods

    vol = returns.std(ddof=1) * np.sqrt(periods)
    bench_vol = bench_returns.std(ddof=1) * np.sqrt(periods)

    sharpe = excess.mean() / excess.std(ddof=1) * np.sqrt(periods)
    bench_sharpe = bench_excess.mean() / bench_excess.std(ddof=1) * np.sqrt(periods)

    beta = np.cov(returns, bench_returns, ddof=1)[0, 1] / np.var(bench_returns, ddof=1)
    alpha_daily = excess.mean() - beta * bench_excess.mean()
    alpha = alpha_daily * periods

    x = np.column_stack([np.ones(len(excess)), bench_excess.to_numpy(float)])
    coef, *_ = np.linalg.lstsq(x, excess.to_numpy(float), rcond=None)
    resid = excess.to_numpy(float) - x @ coef
    dof = len(excess) - 2
    sigma2 = float(resid @ resid) / dof
    se_alpha_daily = np.sqrt(sigma2 * np.linalg.inv(x.T @ x)[0, 0])
    alpha_t = float(coef[0] / se_alpha_daily)

    active = returns - bench_returns
    active_std = active.std(ddof=1)
    tracking_error = active_std * np.sqrt(periods)
    information_ratio = (
        active.mean() / active_std * np.sqrt(periods) if active_std > 0 else np.nan
    )

    cumulative = (1.0 + returns).cumprod()
    drawdown = cumulative / cumulative.cummax() - 1.0
    max_drawdown = float(drawdown.min())
    trough = drawdown.idxmin()
    peak = cumulative.loc[:trough].idxmax()

    return {
        "CAGR": float(cagr),
        "BenchmarkCAGR": float(bench_cagr),
        "ArithmeticReturn": float(arithmetic),
        "BenchmarkArithmeticReturn": float(bench_arithmetic),
        "Volatility": float(vol),
        "BenchmarkVolatility": float(bench_vol),
        "Sharpe": float(sharpe),
        "BenchmarkSharpe": float(bench_sharpe),
        "Beta": float(beta),
        "Alpha": float(alpha),
        "AlphaT": alpha_t,
        "InformationRatio": float(information_ratio),
        "TrackingError": float(tracking_error),
        "MaxDrawdown": max_drawdown,
        "MaxDrawdownPeak": peak,
        "MaxDrawdownTrough": trough,
        "Years": float(years),
        "Observations": int(len(returns)),
    }


def rolling_outcomes(
    equity: pd.Series | pd.DataFrame,
    benchmark: pd.Series,
    window: int = 504,
) -> dict[str, pd.DataFrame | pd.Series]:
    """Overlapping holding-period outcomes, default 24 months (504 days)."""
    if isinstance(equity, pd.DataFrame):
        equity = equity["Equity"]
    equity = equity.astype(float)
    benchmark = benchmark.astype(float).reindex(equity.index)

    strat = (equity.shift(-window) / equity - 1.0).dropna()
    bench = (benchmark.shift(-window) / benchmark - 1.0).dropna().reindex(strat.index)

    summary = pd.DataFrame(
        {
            "Strategy": [
                len(strat), strat.min(), strat.median(), strat.max(), (strat > 0).mean(),
            ],
            "Benchmark": [
                len(bench), bench.min(), bench.median(), bench.max(), (bench > 0).mean(),
            ],
        },
        index=["Windows", "Worst", "Median", "Best", "% Positive"],
    )
    return {"summary": summary, "strategy": strat, "benchmark": bench}
