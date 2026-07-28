import numpy as np
import pandas as pd

from src.analysis.metrics import (
    annualized_return,
    annualized_turnover,
    annualized_volatility,
    average_turnover,
    build_and_save_metrics,
    comparison_table,
    concentration,
    cumulative_return,
    drawdown_duration,
    equity_curve,
    max_drawdown,
    save_metrics,
    sector_exposure,
    sharpe_ratio,
    sortino_ratio,
    transaction_cost_drag,
)


def test_equity_curve_and_cumulative_return():
    returns = pd.Series([0.01, 0.02, -0.01])
    expected_curve = pd.Series([1.01, 1.0302, 1.019898])

    assert np.allclose(equity_curve(returns), expected_curve)
    assert np.isclose(cumulative_return(returns), 0.019898)


def test_annualized_return_and_volatility():
    returns = pd.Series([0.01, 0.02, -0.01, 0.005])

    assert annualized_return(returns) > 0
    assert annualized_volatility(returns) > 0


def test_sharpe_and_sortino_ratio():
    returns = pd.Series([0.01, -0.02, 0.015, -0.005, 0.01])

    assert not np.isnan(sharpe_ratio(returns))
    assert not np.isnan(sortino_ratio(returns))


def test_max_drawdown_and_drawdown_duration():
    returns = pd.Series([0.10, -0.10, -0.10, 0.25, 0.01])

    assert np.isclose(max_drawdown(returns), -0.19)
    assert drawdown_duration(returns) == 2


def test_turnover_metrics():
    turnover = pd.Series([0.0, 0.10, 0.20, 0.0])

    assert np.isclose(average_turnover(turnover), 0.075)
    assert np.isclose(annualized_turnover(turnover), 0.075 * 252)


def test_transaction_cost_drag():
    gross_returns = pd.Series([0.01] * 252)
    net_returns = pd.Series([0.009] * 252)

    assert transaction_cost_drag(gross_returns, net_returns) > 0


def test_concentration():
    weights = pd.DataFrame(
        {
            "ES": [0.50, 1 / 3],
            "NQ": [-0.50, 1 / 3],
            "ZN": [0.00, 1 / 3],
        }
    )

    expected = (0.50 + (1 / 3)) / 2
    assert np.isclose(concentration(weights), expected)


def test_sector_exposure():
    weights = pd.DataFrame(
        {
            "ES": [0.30, 0.10],
            "NQ": [0.20, -0.20],
            "ZN": [-0.50, 0.10],
        },
        index = pd.date_range("2024-01-01", periods = 2),
    )
    sectors = pd.Series({"ES": "Equity", "NQ": "Equity", "ZN": "Rates"})

    exposures = sector_exposure(weights, sectors)

    assert np.isclose(exposures.loc[weights.index[0], "Equity"], 0.50)
    assert np.isclose(exposures.loc[weights.index[0], "Rates"], -0.50)
    assert np.isclose(exposures.loc[weights.index[1], "Equity"], -0.10)
    assert np.isclose(exposures.loc[weights.index[1], "Rates"], 0.10)


def test_comparison_table():
    dates = pd.date_range("2024-01-01", periods = 4)
    result = {
        "gross_returns": pd.Series([0.01, 0.02, -0.01, 0.005], index = dates),
        "net_returns": pd.Series([0.009, 0.019, -0.011, 0.004], index = dates),
        "turnover": pd.Series([0.0, 0.1, 0.2, 0.0], index = dates),
        "transaction_costs": pd.Series([0.0, 0.001, 0.001, 0.0], index = dates),
        "weights": pd.DataFrame({"ES": [0.5, 0.5, 0.4, 0.4], "ZN": [-0.5, -0.5, -0.6, -0.6]}, index = dates),
    }

    table = comparison_table({"Test Strategy": result})

    assert "Test Strategy" in table.index
    assert "Cumulative Return" in table.columns
    assert "Annualized Return" in table.columns
    assert "Sharpe Ratio" in table.columns
    assert "Max Drawdown" in table.columns
    assert "Transaction Cost Drag" in table.columns
    assert "Concentration" in table.columns


def test_save_metrics(tmp_path):
    metrics = pd.DataFrame({"Sharpe Ratio": [1.2], "Max Drawdown": [-0.1]}, index = ["Strategy A"])
    output_path = tmp_path / "metrics.csv"

    saved_path = save_metrics(metrics, path = output_path)
    loaded = pd.read_csv(saved_path, index_col = 0)

    assert saved_path.exists()
    assert np.isclose(loaded.loc["Strategy A", "Sharpe Ratio"], 1.2)


def test_build_and_save_metrics(tmp_path):
    dates = pd.date_range("2024-01-01", periods = 3)
    result = {
        "returns": pd.Series([0.01, -0.005, 0.002], index = dates),
        "turnover": pd.Series([0.0, 0.1, 0.0], index = dates),
    }

    output_path = tmp_path / "metrics.csv"
    table = build_and_save_metrics({"Simple Strategy": result}, path = output_path)

    assert output_path.exists()
    assert "Simple Strategy" in table.index