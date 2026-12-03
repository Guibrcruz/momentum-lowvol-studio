"""Checks for the generic monthly ETF engine and performance measures."""

import numpy as np
import pandas as pd

from backtest_engine import performance_metrics, run_monthly_etf_backtest, run_scheduled_etf_backtest


def test_lag_and_costs():
    index = pd.bdate_range("2020-01-01", periods=80)
    close = pd.DataFrame(
        {
            "AAA": np.linspace(100.0, 120.0, len(index)),
            "BBB": np.linspace(100.0, 105.0, len(index)),
        },
        index=index,
    )
    signal_dates = pd.to_datetime(["2020-01-31", "2020-02-28", "2020-03-31"])
    targets = pd.DataFrame(
        {"AAA": [1.0, 0.5, 0.0], "BBB": [0.0, 0.5, 1.0]},
        index=signal_dates,
    )

    free = run_monthly_etf_backtest(close, targets, lag=1, cost_bps=0.0)
    paid = run_monthly_etf_backtest(close, targets, lag=1, cost_bps=10.0)

    assert free["equity"]["Equity"].iloc[-1] > paid["equity"]["Equity"].iloc[-1]
    assert paid["trades"]["Fee"].sum() > 0
    assert paid["equity"]["Equity"].iloc[0] == 100_000.0
    weight_sums = paid["weights"].sum(axis=1)
    assert np.allclose(weight_sums[weight_sums > 0], 1.0)

    first = paid["trades"].iloc[0]
    assert first["SignalDate"] == signal_dates[0]
    assert first["ExecDate"] > first["SignalDate"]

    lag2 = run_monthly_etf_backtest(close, targets, lag=2, cost_bps=0.0)
    first_lag2 = lag2["trades"].iloc[0]
    expected_lag2 = index[index.searchsorted(signal_dates[0], side="right") + 1]
    assert first_lag2["SignalDate"] == signal_dates[0]
    assert first_lag2["ExecDate"] == expected_lag2


def test_scheduled_targets_can_trade_twice_in_one_month():
    index = pd.bdate_range("2020-01-01", "2020-01-31")
    close = pd.DataFrame({"AAA": 100.0, "BBB": 100.0}, index=index)
    signals = pd.to_datetime(["2020-01-03", "2020-01-10"])
    targets = pd.DataFrame({"AAA": [1.0, 0.0], "BBB": [0.0, 1.0]}, index=signals)

    with np.testing.assert_raises(ValueError):
        run_monthly_etf_backtest(close, targets)
    trades = run_scheduled_etf_backtest(close, targets, lag=2)["trades"]
    assert trades["ExecDate"].unique().tolist() == [pd.Timestamp("2020-01-07"), pd.Timestamp("2020-01-14")]


def test_performance_metrics_recovers_beta():
    rng = np.random.default_rng(3)
    index = pd.bdate_range("2020-01-02", periods=500)
    bench_returns = rng.normal(0.0004, 0.010, len(index))
    equity_returns = (
        0.0002 + 1.3 * bench_returns + rng.normal(0.0, 0.002, len(index))
    )
    equity = pd.Series(100_000.0 * np.cumprod(1.0 + equity_returns), index=index)
    benchmark = pd.Series(100_000.0 * np.cumprod(1.0 + bench_returns), index=index)
    rf = pd.Series(0.0, index=index)

    metrics = performance_metrics(equity, benchmark, rf)

    assert abs(metrics["Beta"] - 1.3) < 0.10
    assert abs(metrics["Alpha"] - 0.0002 * 252) < 0.03
    assert np.isfinite(metrics["AlphaT"])
    assert metrics["Observations"] == len(index) - 1
    assert metrics["MaxDrawdown"] <= 0


if __name__ == "__main__":
    test_lag_and_costs()
    test_scheduled_targets_can_trade_twice_in_one_month()
    test_performance_metrics_recovers_beta()
    print("Backtest engine checks passed.")
