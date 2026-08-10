"""Issue #10 — Performance and risk metrics.

Computes return, risk, drawdown, turnover, transaction cost, concentration,
and sector exposure metrics for strategy backtest results.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def _clean_returns(returns: pd.Series) -> pd.Series:
    return pd.Series(returns).astype(float).dropna()


def equity_curve(returns: pd.Series) -> pd.Series:
    returns = pd.Series(returns).astype(float).fillna(0.0)
    return (1.0 + returns).cumprod()


def cumulative_return(returns: pd.Series) -> float:
    returns = _clean_returns(returns)
    if returns.empty:
        return np.nan
    return float((1.0 + returns).prod() - 1.0)


def annualized_return(returns: pd.Series, periods_per_year: int = TRADING_DAYS) -> float:
    returns = _clean_returns(returns)
    if returns.empty:
        return np.nan

    total_growth = float((1.0 + returns).prod())
    if total_growth <= 0:
        return np.nan

    return float(total_growth ** (periods_per_year / len(returns)) - 1.0)


def annualized_volatility(returns: pd.Series, periods_per_year: int = TRADING_DAYS) -> float:
    returns = _clean_returns(returns)
    if len(returns) < 2:
        return 0.0
    return float(returns.std(ddof = 1) * np.sqrt(periods_per_year))


def annualized_vol(returns: pd.Series, periods_per_year: int = TRADING_DAYS) -> float:
    return annualized_volatility(returns, periods_per_year = periods_per_year)


def sharpe_ratio(returns: pd.Series, rf: float = 0.0, periods_per_year: int = TRADING_DAYS) -> float:
    ann_return = annualized_return(returns, periods_per_year = periods_per_year)
    ann_vol = annualized_volatility(returns, periods_per_year = periods_per_year)

    if ann_vol == 0 or np.isnan(ann_vol):
        return np.nan

    return float((ann_return - rf) / ann_vol)


def sortino_ratio(returns: pd.Series, rf: float = 0.0, periods_per_year: int = TRADING_DAYS) -> float:
    returns = _clean_returns(returns)
    downside = returns[returns < 0]

    if len(downside) < 2:
        return np.nan

    downside_vol = float(downside.std(ddof = 1) * np.sqrt(periods_per_year))
    if downside_vol == 0 or np.isnan(downside_vol):
        return np.nan

    ann_return = annualized_return(returns, periods_per_year = periods_per_year)
    return float((ann_return - rf) / downside_vol)


def drawdown_series(returns: pd.Series) -> pd.Series:
    eq = equity_curve(returns)
    if eq.empty:
        return pd.Series(dtype = float)
    return eq / eq.cummax() - 1.0


def max_drawdown(returns: pd.Series) -> float:
    dd = drawdown_series(returns)
    if dd.empty:
        return np.nan
    return float(dd.min())


def drawdown_duration(returns: pd.Series) -> int:
    dd = drawdown_series(returns)
    if dd.empty:
        return 0

    max_duration = 0
    current_duration = 0

    for value in dd:
        if value < 0:
            current_duration += 1
            max_duration = max(max_duration, current_duration)
        else:
            current_duration = 0

    return int(max_duration)


def average_turnover(turnover: pd.Series) -> float:
    turnover = pd.Series(turnover).astype(float).dropna()
    if turnover.empty:
        return 0.0
    return float(turnover.mean())


def annualized_turnover(turnover: pd.Series, periods_per_year: int = TRADING_DAYS) -> float:
    turnover = pd.Series(turnover).astype(float).dropna()
    if turnover.empty:
        return 0.0
    return float(turnover.mean() * periods_per_year)


def transaction_cost_drag(gross_returns: pd.Series, net_returns: pd.Series,
                          periods_per_year: int = TRADING_DAYS) -> float:
    gross_ann = annualized_return(gross_returns, periods_per_year = periods_per_year)
    net_ann = annualized_return(net_returns, periods_per_year = periods_per_year)

    if np.isnan(gross_ann) or np.isnan(net_ann):
        return np.nan

    return float(gross_ann - net_ann)


def total_transaction_costs(transaction_costs: pd.Series | None) -> float:
    if transaction_costs is None:
        return np.nan

    costs = pd.Series(transaction_costs).astype(float).dropna()
    if costs.empty:
        return 0.0

    return float(costs.sum())


def concentration(weights: pd.DataFrame) -> float:
    """Average Herfindahl concentration of absolute portfolio weights."""
    if weights is None or weights.empty:
        return np.nan

    abs_weights = weights.astype(float).abs()
    gross = abs_weights.sum(axis = 1).replace(0.0, np.nan)
    normalized = abs_weights.div(gross, axis = 0).fillna(0.0)
    hhi = (normalized ** 2).sum(axis = 1)

    return float(hhi.mean())


def sector_exposure(weights: pd.DataFrame, sectors: pd.Series | dict) -> pd.DataFrame:
    """Net sector exposure by date."""
    if weights is None or weights.empty:
        return pd.DataFrame(index = getattr(weights, "index", None))

    sector_map = pd.Series(sectors).reindex(weights.columns).fillna("Unknown")
    return weights.astype(float).T.groupby(sector_map).sum().T


def average_sector_exposure(weights: pd.DataFrame, sectors: pd.Series | dict) -> pd.Series:
    exposures = sector_exposure(weights, sectors)
    if exposures.empty:
        return pd.Series(dtype = float)
    return exposures.abs().mean()


def _get_returns(result: dict) -> tuple[pd.Series, pd.Series]:
    gross_returns = result.get("gross_returns")
    net_returns = result.get("net_returns")

    if gross_returns is None and net_returns is None:
        returns = result.get("returns", pd.Series(dtype = float))
        gross_returns = returns
        net_returns = returns
    elif gross_returns is None:
        gross_returns = net_returns
    elif net_returns is None:
        net_returns = gross_returns

    gross_returns = pd.Series(gross_returns).astype(float)
    net_returns = pd.Series(net_returns).astype(float)

    return gross_returns, net_returns


def summarize(result: dict, name: str, rf: float = 0.0, sectors: pd.Series | dict | None = None,
              periods_per_year: int = TRADING_DAYS) -> dict:
    gross_returns, net_returns = _get_returns(result)
    turnover = result.get("turnover", pd.Series(0.0, index = net_returns.index))
    transaction_costs = result.get("transaction_costs")
    weights = result.get("weights")

    row = {
        "Strategy": name,
        "Cumulative Return": cumulative_return(net_returns),
        "Annualized Return": annualized_return(net_returns, periods_per_year = periods_per_year),
        "Annualized Vol": annualized_volatility(net_returns, periods_per_year = periods_per_year),
        "Annualized Volatility": annualized_volatility(net_returns, periods_per_year = periods_per_year),
        "Sharpe Ratio": sharpe_ratio(net_returns, rf = rf, periods_per_year = periods_per_year),
        "Sortino Ratio": sortino_ratio(net_returns, rf = rf, periods_per_year = periods_per_year),
        "Max Drawdown": max_drawdown(net_returns),
        "Max Drawdown Duration": drawdown_duration(net_returns),
        "Average Turnover": average_turnover(turnover),
        "Annualized Turnover": annualized_turnover(turnover, periods_per_year = periods_per_year),
        "Gross Annualized Return": annualized_return(gross_returns, periods_per_year = periods_per_year),
        "Net Annualized Return": annualized_return(net_returns, periods_per_year = periods_per_year),
        "Transaction Cost Drag": transaction_cost_drag(gross_returns, net_returns, periods_per_year = periods_per_year),
        "Total Transaction Costs": total_transaction_costs(transaction_costs),
        "Concentration": concentration(weights) if weights is not None else np.nan,
    }

    if sectors is not None and weights is not None:
        avg_sector = average_sector_exposure(weights, sectors)
        for sector, exposure in avg_sector.items():
            row[f"Avg Abs Exposure: {sector}"] = float(exposure)

    return row


def comparison_table(results: dict[str, dict], rf: float = 0.0, sectors: pd.Series | dict | None = None,
                     periods_per_year: int = TRADING_DAYS) -> pd.DataFrame:

    rows = [summarize(result, name, rf = rf, sectors = sectors, periods_per_year = periods_per_year) for name, result in results.items()]

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame(rows).set_index("Strategy")


def save_metrics(metrics: pd.DataFrame, path: str | Path = "results/metrics.csv") -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents = True, exist_ok = True)
    metrics.to_csv(output_path)
    return output_path


def build_and_save_metrics(results: dict[str, dict], path: str | Path = "results/metrics.csv", rf: float = 0.0,
                           sectors: pd.Series | dict | None = None,
                           periods_per_year: int = TRADING_DAYS) -> pd.DataFrame:
    metrics = comparison_table(results, rf = rf, sectors = sectors, periods_per_year = periods_per_year)
    save_metrics(metrics, path = path)
    return metrics