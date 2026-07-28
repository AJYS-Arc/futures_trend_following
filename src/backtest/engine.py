"""Shared backtesting engine for the trend-following strategies.

The engine applies target weights with a one-trading-day lag, holds positions
between rebalance dates, applies configurable transaction costs, and handles
missing contract returns without backfilling future information.
"""
from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd


_MISSING_RETURN_POLICIES = {"renormalize", "cash"}


def _validate_frame(frame: pd.DataFrame, name: str) -> None:
    """Validate a dates-by-symbols numeric DataFrame."""
    if not isinstance(frame, pd.DataFrame):
        raise TypeError(f"{name} must be a pandas DataFrame.")
    if frame.empty:
        raise ValueError(f"{name} cannot be empty.")
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise TypeError(f"{name} must use a pandas DatetimeIndex.")
    if frame.index.has_duplicates or frame.columns.has_duplicates:
        raise ValueError(f"{name} cannot contain duplicate dates or symbols.")
    if not frame.index.is_monotonic_increasing:
        raise ValueError(f"{name} dates must be sorted in increasing order.")


def _resolve_rebalance_dates(
    calendar: pd.DatetimeIndex,
    rebalance: str | None,
    rebalance_dates: Iterable[pd.Timestamp] | None,
) -> pd.DatetimeIndex:
    """Return actual trading dates on which target weights may change."""
    if rebalance_dates is not None:
        requested = pd.DatetimeIndex(
            pd.to_datetime(list(rebalance_dates))
        ).sort_values()

        if requested.empty:
            raise ValueError("rebalance_dates cannot be empty.")

        # Map weekends and holidays to the latest available trading date at or
        # before the requested date. This never uses future information.
        locations = calendar.get_indexer(requested, method="pad")
        valid = locations[locations >= 0]

        return pd.DatetimeIndex(calendar[valid]).drop_duplicates()

    if rebalance is None:
        return calendar

    try:
        observed_dates = pd.Series(calendar, index=calendar)
        dates = observed_dates.resample(rebalance).last().dropna()
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Invalid rebalance frequency: {rebalance!r}."
        ) from exc

    return pd.DatetimeIndex(dates.to_numpy()).drop_duplicates()


def backtest(
    weights: pd.DataFrame,
    returns: pd.DataFrame,
    rebalance: str | None = "M",
    cost_bps: float = 1.0,
    *,
    rebalance_dates: Iterable[pd.Timestamp] | None = None,
    missing_return_policy: str = "renormalize",
) -> dict[str, pd.Series | pd.DataFrame]:
    """Run a strategy through the shared portfolio backtest.

    Parameters
    ----------
    weights
        Target weights indexed by signal date, with one column per contract.
    returns
        Daily simple returns indexed by trading date.
    rebalance
        Pandas offset alias used to select the final observed trading date in
        each rebalance period. Use None to permit daily target changes.
    cost_bps
        One-way transaction cost in basis points per unit of turnover.
    rebalance_dates
        Optional explicit rebalance dates. Non-trading dates map to the most
        recent available trading date. When supplied, this overrides
        rebalance.
    missing_return_policy
        "renormalize" scales the contribution of available contracts to
        preserve the day's intended gross exposure. "cash" leaves missing
        exposure uninvested. Neither policy backfills missing returns.

    Returns
    -------
    dict
        Daily net and gross returns, turnover, transaction costs, applied and
        target weight histories, and missing-return exposure diagnostics.
    """
    _validate_frame(weights, "weights")
    _validate_frame(returns, "returns")

    if not np.isfinite(float(cost_bps)) or cost_bps < 0:
        raise ValueError(
            "cost_bps must be a finite non-negative number."
        )

    if missing_return_policy not in _MISSING_RETURN_POLICIES:
        raise ValueError(
            "missing_return_policy must be either 'renormalize' or 'cash'."
        )

    numeric_weights = weights.apply(pd.to_numeric, errors="coerce")
    numeric_returns = returns.apply(pd.to_numeric, errors="coerce")

    if np.isinf(numeric_weights.to_numpy(dtype=float)).any():
        raise ValueError("weights cannot contain infinite values.")

    if np.isinf(numeric_returns.to_numpy(dtype=float)).any():
        raise ValueError("returns cannot contain infinite values.")

    unknown_symbols = numeric_weights.columns.difference(
        numeric_returns.columns
    )

    if len(unknown_symbols):
        raise ValueError(
            "weights contain symbols absent from returns: "
            f"{unknown_symbols.tolist()}"
        )

    # The return panel defines the common calendar and tradable symbol set.
    # Include off-calendar target dates before carrying targets forward so a
    # Friday or weekend signal can become available on the next trading day.
    expanded_index = numeric_weights.index.union(
        numeric_returns.index
    ).sort_values()

    daily_targets = (
        numeric_weights.reindex(expanded_index)
        .ffill()
        .reindex(
            index=numeric_returns.index,
            columns=numeric_returns.columns,
        )
        .fillna(0.0)
    )

    dates = _resolve_rebalance_dates(
        numeric_returns.index,
        rebalance,
        rebalance_dates,
    )

    target_weights = (
        daily_targets.loc[daily_targets.index.intersection(dates)]
        .reindex(numeric_returns.index)
        .ffill()
        .fillna(0.0)
    )

    # A signal formed on date t first affects P&L on the next trading date.
    applied_weights = target_weights.shift(1).fillna(0.0)

    available = numeric_returns.notna()
    available_weights = applied_weights.where(available, 0.0)

    intended_gross = applied_weights.abs().sum(axis=1)
    available_gross = available_weights.abs().sum(axis=1)

    missing_exposure = (
        intended_gross - available_gross
    ).clip(lower=0.0)

    coverage = pd.Series(
        1.0,
        index=numeric_returns.index,
        dtype=float,
    )

    active = intended_gross > 0

    coverage.loc[active] = (
        available_gross.loc[active]
        / intended_gross.loc[active]
    )

    raw_contribution = (
        applied_weights * numeric_returns.fillna(0.0)
    ).sum(axis=1)

    if missing_return_policy == "renormalize":
        scale = pd.Series(
            0.0,
            index=numeric_returns.index,
            dtype=float,
        )

        usable = available_gross > 0

        scale.loc[usable] = (
            intended_gross.loc[usable]
            / available_gross.loc[usable]
        )

        gross_returns = raw_contribution * scale
    else:
        gross_returns = raw_contribution

    # Turnover and costs occur when the lagged portfolio is actually applied.
    prior_weights = applied_weights.shift(1).fillna(0.0)

    turnover = (
        applied_weights - prior_weights
    ).abs().sum(axis=1)

    transaction_costs = (
        turnover * (float(cost_bps) / 10_000.0)
    )

    net_returns = gross_returns - transaction_costs

    return {
        "returns": net_returns,
        "net_returns": net_returns,
        "gross_returns": gross_returns,
        "turnover": turnover,
        "transaction_costs": transaction_costs,
        "weights": applied_weights,
        "target_weights": target_weights,
        "missing_exposure": missing_exposure,
        "return_coverage": coverage,
    }
