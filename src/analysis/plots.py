"""Issue #11 — Visualization: equity curves, drawdowns, sector exposure.
Kept dependencies to metrics.py"""
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
"""
Plotting functions for visualizing backtest results.  results should follow format 
results = {
    "Sector Neutral": sector_neutral_result,
    "Absolute Momentum": absolute_momentum_result,
}
"""
from src.analysis.metrics import equity_curve, sector_exposure
"""
Need to update depending on the results directory structure.  This is a temporary solution to avoid hardcoding the path.
"""

RESULTS_DIR = Path(__file__).resolve().parent.parent.parent / "results" 


def _save(fig, path: Path) -> Path:
    """Save a Matplotlib figure and return the output path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fig.tight_layout()
    fig.savefig(path, dpi=140, bbox_inches="tight")
    plt.close(fig)

    return path
"""
Plot equity curves gross and net returns 
"""
def plot_equity_curves(results: Mapping[str, dict], path: Path | None = None):
    fig, ax = plt.subplots(figsize=(10, 5))
    for name, result in results.items():
        equity_curve(result["gross_returns"]).plot(ax=ax, label=f"{name} (gross)", lw=1.6, ls="--", alpha=0.5)
        equity_curve(result["net_returns"]).plot(ax=ax, label=f"{name} (net)", lw=1.6)  
    ax.set_title("Gross and Net Equity Curves")
    ax.set_xlabel("Date")
    ax.set_ylabel("Growth of $1")
    ax.legend()
    ax.grid(alpha=0.3)
    return _save(fig, path or RESULTS_DIR / "equity_curves.png")
"""
Plot drawdowns 
"""
def plot_drawdowns(results: Mapping[str, dict], path: Path | None = None):
    fig, ax = plt.subplots(figsize=(10, 4))
    for name, result in results.items():
        eq = equity_curve(result["returns"])
        dd = eq / eq.cummax() - 1
        dd.plot(ax=ax, label=name, lw=1.2)
    ax.set_title("Drawdown")
    ax.set_ylabel("Peak-to-trough")
    ax.legend()
    ax.grid(alpha=0.3)
    return _save(fig, path or RESULTS_DIR / "drawdowns.png")

"""Plot net and gross sector exposure in one figure."""
def plot_sector_exposure(
    result: dict,
    sectors,
    name: str,
    path: Path | None = None,
) -> Path:
    weights = result["weights"]
    """dependent on the sector_exposure function"""
    net_exposure = sector_exposure(
        weights,
        sectors,
    )

    gross_exposure = sector_exposure(
        weights.abs(),
        sectors,
    )

    fig, (net_ax, gross_ax) = plt.subplots(
        nrows=2,
        ncols=1,
        figsize=(10, 7),
        sharex=True,
    )

    positive_net = net_exposure.clip(lower=0.0)
    negative_net = net_exposure.clip(upper=0.0)

    positive_net.plot.area(
        ax=net_ax,
        linewidth=0,
        stacked=True,
        alpha=0.6,
    )

    negative_net.plot.area(
        ax=net_ax,
        linewidth=0,
        stacked=True,
        alpha=0.6,
        legend=False,
    )

    net_ax.axhline(0.0, linewidth=0.8)
    net_ax.set_title(f"Sector Exposure Over Time — {name}")
    net_ax.set_ylabel("Net exposure")
    net_ax.legend(
        loc="upper left",
        fontsize=8,
        ncol=3,
    )
    net_ax.grid(alpha=0.3)

    # Gross exposure is always non-negative.
    gross_exposure.plot.area(
        ax=gross_ax,
        linewidth=0,
        stacked=True,
        alpha=0.6,
    )

    gross_ax.set_xlabel("Date")
    gross_ax.set_ylabel("Gross exposure")
    gross_ax.legend(
        loc="upper left",
        fontsize=8,
        ncol=3,
    )
    gross_ax.grid(alpha=0.3)

    filename = (
        f"sector_exposure_"
        f"{name.lower().replace(' ', '_')}.png"
    )

    return _save(
        fig,
        path or RESULTS_DIR / filename,
    )
"""
Plot daily portfolio turnover.
"""
def plot_turnover(
    results: Mapping[str, dict],
    path: Path | None = None,
) -> Path:
    """Plot daily portfolio turnover."""
    fig, ax = plt.subplots(figsize=(10, 4))

    for name, result in results.items():
        result["turnover"].plot(
            ax=ax,
            label=name,
            linewidth=1.1,
        )

    ax.set_title("Portfolio Turnover")
    ax.set_xlabel("Date")
    ax.set_ylabel("One-way turnover")
    ax.legend()
    ax.grid(alpha=0.3)

    return _save(
        fig,
        path or RESULTS_DIR / "turnover.png",
    )

"""
Plot the cumulative equity difference caused by transaction costs.
"""
def plot_cost_drag(
    results: Mapping[str, dict],
    path: Path | None = None,
) -> Path:
    """Plot the cumulative equity difference caused by transaction costs."""
    fig, ax = plt.subplots(figsize=(10, 4))

    for name, result in results.items():
        gross_equity = equity_curve(result["gross_returns"])
        net_equity = equity_curve(result["net_returns"])

        cost_drag = gross_equity - net_equity

        cost_drag.plot(
            ax=ax,
            label=name,
            linewidth=1.3,
        )

    ax.set_title("Cumulative Transaction-Cost Drag")
    ax.set_xlabel("Date")
    ax.set_ylabel("Gross equity minus net equity")
    ax.legend()
    ax.grid(alpha=0.3)

    return _save(
        fig,
        path or RESULTS_DIR / "transaction_cost_drag.png",
    )
"""
based on metrics csv with columns: strategy, lookback, metric
"""

def plot_parameter_robustness(
    metrics: pd.DataFrame | Path,
    metric: str ,
    path: Path | None = None,
) -> Path:
    """Compare a performance metric across trend-score lookbacks."""
    if isinstance(metrics, Path):
        metrics = pd.read_csv(metrics)

    required_columns = {
        "strategy",
        "lookback",
        metric,
    }

    missing_columns = required_columns.difference(metrics.columns)

    if missing_columns:
        raise ValueError(
            "Metrics table is missing columns: "
            f"{sorted(missing_columns)}"
        )

    plot_data = metrics[
        metrics["lookback"].isin([60, 120, 252])
    ].copy()

    if plot_data.empty:
        raise ValueError(
            "No metrics found for the 60-, 120-, or 252-day lookbacks."
        )

    fig, ax = plt.subplots(figsize=(9, 5))

    for strategy, group in plot_data.groupby("strategy"):
        group = group.sort_values("lookback")

        label = (
            f"{strategy.replace('_', ' ').title()} "
        )


        ax.plot(
            group["lookback"],
            group[metric],
            marker="o",
            linewidth=1.6,
            linestyle=linestyle,
            label=label,
        )

        for lookback, value in zip(
            group["lookback"],
            group[metric],
        ):
            if pd.notna(value):
                ax.annotate(
                    f"{value:.2f}",
                    xy=(lookback, value),
                    xytext=(0, 7),
                    textcoords="offset points",
                    ha="center",
                    fontsize=8,
                )

    ax.set_title(
        "Trend-Score Parameter Robustness — "
        f"{metric.replace('_', ' ').title()}"
    )
    ax.set_xlabel("Trend-score lookback window")
    ax.set_ylabel(metric.replace("_", " ").title())
    ax.set_xticks([60, 120, 252])
    ax.axhline(0.0, linewidth=0.8)
    ax.legend()
    ax.grid(alpha=0.3)

    return _save(
        fig,
        path
        or RESULTS_DIR
        / f"parameter_robustness_{metric}.png",
    )



