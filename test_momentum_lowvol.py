"""Checks for the Momentum x Low Vol state machine and target builder."""

import numpy as np
import pandas as pd

import factor_model as fm
import momentum_lowvol as ml


def test_drawdown_hysteresis():
    index = pd.date_range("2020-01-31", periods=10, freq="ME")
    prices = pd.Series([100, 100, 100, 100, 100, 100, 85, 88, 92, 96], index=index)
    state, drawdown = ml.drawdown_states(
        prices,
        lookback_months=6,
        drawdown_stop=0.10,
        recovery=0.05,
    )
    # The first five months are the lookback warm-up.
    assert state.tolist() == [1, 0, 0, 0, 1]
    assert np.isclose(drawdown.loc[index[6]], -0.15)
    assert np.isclose(drawdown.loc[index[8]], -0.08)
    assert np.isclose(drawdown.loc[index[9]], -0.04)


def test_hysteresis_holds_between_thresholds():
    index = pd.date_range("2020-01-31", periods=9, freq="ME")
    prices = pd.Series([100, 100, 100, 100, 100, 100, 85, 92, 96], index=index)
    state, _ = ml.drawdown_states(
        prices,
        lookback_months=6,
        drawdown_stop=0.10,
        recovery=0.05,
    )
    # 92 is inside the -10% / -5% band: the prior risk-off state is held.
    assert state.tolist() == [1, 0, 0, 1]


def test_targets_swap_and_sum_to_one():
    index = pd.date_range("2020-01-31", periods=9, freq="ME")
    prices = pd.DataFrame(
        {
            "MTUM": [100, 100, 100, 100, 100, 100, 85, 92, 96],
            "USMV": [100, 100, 100, 100, 100, 100, 100, 100, 100],
        },
        index=index,
    )
    state, drawdown, targets = ml.factor_targets(
        prices,
        mtum_weight=0.70,
        lookback_months=6,
        drawdown_stop=0.10,
        recovery=0.05,
    )
    assert state.tolist() == [1, 0, 0, 1]
    assert np.allclose(targets.sum(axis=1), 1.0)
    assert np.allclose(targets["MTUM"], [0.70, 0.30, 0.30, 0.70])
    assert np.allclose(targets["USMV"], [0.30, 0.70, 0.70, 0.30])
    assert len(drawdown) == len(state)


def test_month_end_signals_exclude_the_partial_release_month():
    dates = pd.to_datetime(["2026-09-30", "2026-10-30", "2026-11-27", "2026-11-30"])
    prices = pd.DataFrame({"MTUM": [100, 105, 88, 91], "USMV": [100, 101, 102, 103]}, index=dates)

    release_months = ml.monthly_closes(prices.loc[:ml.FACTOR_END])
    assert release_months.index.strftime("%Y-%m-%d").tolist() == ["2026-09-30", "2026-10-31"]
    assert release_months.iloc[-1]["MTUM"] == 105

    completed_months = ml.monthly_closes(prices)
    assert completed_months.index[-1] == pd.Timestamp("2026-11-30")
    assert completed_months.iloc[-1]["MTUM"] == 91


def test_weekly_closes_use_the_last_session_of_completed_weeks():
    index = pd.bdate_range("2020-04-06", "2020-04-20").drop(pd.Timestamp("2020-04-10"))
    prices = pd.Series(np.arange(len(index), dtype=float), index=index)

    signals = ml.weekly_signal_closes(prices, 1)

    expected_dates = pd.to_datetime(["2020-04-09", "2020-04-17"])
    pd.testing.assert_series_equal(signals, prices.loc[expected_dates])


def test_weekly_checks_use_known_month_end_high_and_inclusive_thresholds():
    months = pd.date_range("2020-01-31", periods=8, freq="ME")
    monthly = pd.Series([200, 100, 100, 100, 100, 100, 100, 140], index=months)
    weeks = pd.to_datetime(["2020-08-07", "2020-08-14", "2020-08-21", "2020-08-28", "2020-09-04"])
    weekly = pd.Series([92, 90, 92, 95, 120], index=weeks)

    state, drawdown = ml.drawdown_states(monthly, signal_close=weekly)

    assert state.tolist() == [1, 0, 0, 1, 0]
    np.testing.assert_allclose(drawdown, [-0.08, -0.10, -0.08, -0.05, 120 / 140 - 1])


def test_ff5_momentum_regression_recovers_loadings():
    rng = np.random.default_rng(7)
    index = pd.bdate_range("2020-01-02", periods=500)
    x = pd.DataFrame(
        rng.normal(0.0, 0.008, size=(len(index), len(fm.FACTOR_COLUMNS))),
        index=index,
        columns=fm.FACTOR_COLUMNS,
    )
    x["Mkt-RF"] = rng.normal(0.0004, 0.010, len(index))
    x["RF"] = 0.0001
    true_betas = {
        "Mkt-RF": 1.10,
        "SMB": 0.20,
        "HML": -0.10,
        "RMW": 0.05,
        "CMA": 0.02,
        "Mom": 0.30,
    }
    alpha_daily = 0.0002
    noise = rng.normal(0.0, 0.002, len(index))
    total = x["RF"] + alpha_daily + sum(
        x[name] * beta for name, beta in true_betas.items()
    ) + noise

    stats = fm.ff5_momentum_regression(total, x)
    assert abs(stats["alpha"] - alpha_daily * 252) < 0.03
    for name, beta in true_betas.items():
        assert abs(stats["betas"][name] - beta) < 0.15
    assert stats["n"] == len(index)
    assert stats["r2"] > 0.80


def test_regression_accepts_equity_frame():
    rng = np.random.default_rng(11)
    index = pd.bdate_range("2020-01-02", periods=300)
    x = pd.DataFrame(
        rng.normal(0.0, 0.008, size=(len(index), len(fm.FACTOR_COLUMNS))),
        index=index,
        columns=fm.FACTOR_COLUMNS,
    )
    x["RF"] = 0.0001
    total = x["RF"] + 0.0001 + 0.9 * x["Mkt-RF"] + rng.normal(0.0, 0.002, len(index))
    frame = pd.DataFrame({"Equity": total, "Cash": 0.0, "Invested": 1.0}, index=index)
    stats = fm.ff5_momentum_regression(frame, x)
    assert stats["n"] == len(index)
    assert np.isfinite(stats["alpha"])
    assert np.isfinite(stats["alpha_t"])


def test_invalid_recovery_is_rejected():
    prices = pd.Series(
        [100, 100, 90],
        index=pd.date_range("2020-01-31", periods=3, freq="ME"),
    )
    try:
        ml.drawdown_states(
            prices,
            lookback_months=6,
            drawdown_stop=0.10,
            recovery=0.10,
        )
    except ValueError:
        pass
    else:
        raise AssertionError("A recovery threshold at or above the stop must be rejected.")


if __name__ == "__main__":
    test_drawdown_hysteresis()
    test_hysteresis_holds_between_thresholds()
    test_targets_swap_and_sum_to_one()
    test_month_end_signals_exclude_the_partial_release_month()
    test_weekly_closes_use_the_last_session_of_completed_weeks()
    test_weekly_checks_use_known_month_end_high_and_inclusive_thresholds()
    test_ff5_momentum_regression_recovers_loadings()
    test_regression_accepts_equity_frame()
    test_invalid_recovery_is_rejected()
    print("Momentum x Low Vol checks passed.")
