"""Generic long-only scheduled ETF backtest and performance metrics.

Extracted from the Treasury Yield Trend module so the factor strategy can use
the same accounting without importing Treasury-specific code. The engine applies
scheduled targets, executes on the close of the lag-th session after the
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


def discount_yield_to_daily_return(
    discount_yield_percent: pd.Series,
    *,
    bill_days: int = 91,
    periods: int = TRADING_DAYS,
) -> pd.Series:
    """Approximate daily investment returns from a Treasury-bill discount quote.

    ``^IRX`` is a bank-discount quote, not a total-return series. Convert the
    quoted discount to an implied bill price, then to an annualized investment
    yield before converting it to a daily compound rate.
    """
    discount = discount_yield_percent.astype(float) / 100.0
    price_fraction = 1.0 - discount * bill_days / 360.0
    # A negative secondary-market yield implies a price above par.
    if (price_fraction <= 0).any():
        raise ValueError("Treasury bill discount yields must imply a positive price.")
    investment_yield = (1.0 / price_fraction - 1.0) * (365.0 / bill_days)
    if (investment_yield <= -1.0).any():
        raise ValueError("Treasury bill investment yields must exceed -100%.")
    return (1.0 + investment_yield) ** (1.0 / periods) - 1.0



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
    """Run at most one scheduled target per calendar month."""
    if isinstance(targets.index, pd.DatetimeIndex) and targets.index.to_period("M").has_duplicates:
        raise ValueError("Provide at most one target per month.")
    return run_scheduled_etf_backtest(close, targets, lag=lag, cost_bps=cost_bps, initial_cash=initial_cash)


def run_scheduled_etf_backtest(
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
    if (
        len(close) < 2
        or targets.empty
        or not isinstance(targets.index, pd.DatetimeIndex)
        or targets.index.has_duplicates
        or not targets.index.is_monotonic_increasing
    ):
        raise ValueError("Provide at least two price dates and unique, ascending target dates.")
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
    if (
        equity.index.has_duplicates
        or not equity.index.is_monotonic_increasing
        or not np.isfinite(equity.to_numpy()).all()
        or (equity <= 0).any()
    ):
        raise ValueError("Equity values must be finite, positive, and have unique ascending dates.")
    if not np.isfinite(benchmark.to_numpy()).all() or (benchmark <= 0).any():
        raise ValueError("Benchmark prices must be finite and positive on every equity date.")

    returns = equity.pct_change(fill_method=None).dropna()
    bench_returns = benchmark.pct_change(fill_method=None).reindex(returns.index)
    rf = rf_daily.reindex(returns.index).ffill()
    if len(returns) < 3 or not np.isfinite(returns.to_numpy()).all():
        raise ValueError("At least four valid equity observations are required.")
    if not np.isfinite(bench_returns.to_numpy()).all():
        raise ValueError("Benchmark returns must be available on every equity return date.")
    if not np.isfinite(rf.to_numpy()).all():
        raise ValueError("Risk-free returns must be available on every equity return date.")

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

    drawdown = equity / equity.cummax() - 1.0
    max_drawdown = float(drawdown.min())
    trough = drawdown.idxmin()
    peak = equity.loc[:trough].idxmax()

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


def calendar_year_returns(values: pd.DataFrame) -> pd.DataFrame:
    """Return each year-end value against the last available close before that year.

    The first observation year is omitted only when there is no prior close to
    measure it from; later years include the first eligible calendar year.
    """
    if not isinstance(values.index, pd.DatetimeIndex):
        raise TypeError("Calendar returns require a DatetimeIndex.")
    if values.index.has_duplicates or not values.index.is_monotonic_increasing:
        raise ValueError("Calendar-return dates must be unique and ascending.")
    rows = {}
    for year, observations in values.groupby(values.index.year):
        prior = values.loc[values.index < observations.index[0]]
        if prior.empty:
            continue
        rows[year] = observations.iloc[-1] / prior.iloc[-1] - 1.0
    return pd.DataFrame.from_dict(rows, orient="index", columns=values.columns).rename_axis("Year")
