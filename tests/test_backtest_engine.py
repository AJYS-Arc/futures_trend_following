"""Focused tests for the shared backtesting engine in Issue #9."""

import numpy as np
import pandas as pd
import pytest

from src.backtest.engine import backtest


def test_one_day_lag_prevents_lookahead():
    dates = pd.bdate_range("2026-01-05", periods=4)

    returns = pd.DataFrame(
        {"A": [0.50, 0.50, 0.50, 0.50]},
        index=dates,
    )

    weights = pd.DataFrame(
        {"A": [1.0, -1.0, -1.0, -1.0]},
        index=dates,
    )

    result = backtest(
        weights,
        returns,
        rebalance=None,
        cost_bps=0,
    )

    expected = pd.Series(
        [0.0, 0.50, -0.50, -0.50],
        index=dates,
    )

    pd.testing.assert_series_equal(
        result["gross_returns"],
        expected,
    )


def test_turnover_and_costs_are_applied_when_positions_change():
    dates = pd.bdate_range("2026-01-05", periods=4)

    returns = pd.DataFrame(
        {"A": [0.0, 0.0, 0.0, 0.0]},
        index=dates,
    )

    weights = pd.DataFrame(
        {"A": [1.0, 1.0, -1.0, -1.0]},
        index=dates,
    )

    result = backtest(
        weights,
        returns,
        rebalance=None,
        cost_bps=10,
    )

    expected_turnover = pd.Series(
        [0.0, 1.0, 0.0, 2.0],
        index=dates,
    )

    expected_costs = expected_turnover * 0.001

    pd.testing.assert_series_equal(
        result["turnover"],
        expected_turnover,
    )

    pd.testing.assert_series_equal(
        result["transaction_costs"],
        expected_costs,
    )

    pd.testing.assert_series_equal(
        result["returns"],
        -expected_costs,
    )


def test_missing_returns_are_recorded_and_renormalized_without_backfill():
    dates = pd.bdate_range("2026-01-05", periods=3)

    returns = pd.DataFrame(
        {
            "A": [0.0, 0.10, 0.0],
            "B": [0.0, np.nan, 0.0],
        },
        index=dates,
    )

    weights = pd.DataFrame(
        {
            "A": [0.5, 0.5, 0.5],
            "B": [0.5, 0.5, 0.5],
        },
        index=dates,
    )

    result = backtest(
        weights,
        returns,
        rebalance=None,
        cost_bps=0,
        missing_return_policy="renormalize",
    )

    assert result["gross_returns"].iloc[1] == pytest.approx(0.10)
    assert result["missing_exposure"].iloc[1] == pytest.approx(0.50)
    assert result["return_coverage"].iloc[1] == pytest.approx(0.50)


def test_explicit_month_end_rebalance_holds_weights_between_dates():
    dates = pd.bdate_range(
        "2026-01-29",
        "2026-02-27",
    )

    returns = pd.DataFrame(
        {"A": 0.0},
        index=dates,
    )

    weights = pd.DataFrame(
        {"A": 1.0},
        index=dates,
    )

    weights.loc[
        pd.Timestamp("2026-02-10"):,
        "A",
    ] = -1.0

    result = backtest(
        weights,
        returns,
        rebalance_dates=[
            pd.Timestamp("2026-01-31"),
            pd.Timestamp("2026-02-28"),
        ],
        cost_bps=0,
    )

    # Weekend month ends map backward to Jan. 30 and Feb. 27.
    # The January target is applied on the next trading day and remains
    # unchanged throughout February until the next rebalance is applied.
    assert (
        result["weights"]
        .loc[pd.Timestamp("2026-02-02"), "A"]
        == 1.0
    )

    assert (
        result["weights"]
        .loc[pd.Timestamp("2026-02-26"), "A"]
        == 1.0
    )


def test_unknown_weight_symbol_is_rejected():
    dates = pd.bdate_range(
        "2026-01-05",
        periods=2,
    )

    returns = pd.DataFrame(
        {"A": [0.0, 0.0]},
        index=dates,
    )

    weights = pd.DataFrame(
        {"B": [1.0, 1.0]},
        index=dates,
    )

    with pytest.raises(
        ValueError,
        match="absent from returns",
    ):
        backtest(weights, returns)
