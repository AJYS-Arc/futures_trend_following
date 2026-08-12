# Futures Trend-Following Strategy Comparison

Build, backtest, and compare sector-neutral relative trend-following and absolute trend-following strategies across a diversified universe of CME futures using Databento market data.

## Project Group

- **Tech Lead**: Aiden Shin
- **Communication Lead**: Enrique Zambrano Valero
- **Design Leads**: Bangjie Xu & Huarun Dai

## Project Objective

This project compares two systematic trend-following approaches across CME futures markets:

1. **Sector-neutral relative trend-following**

   - Rank contracts within each sector by trend strength.
   - Go long the strongest-trending contracts.
   - Go short the weakest-trending contracts.
   - Keep each sector sleeve dollar-neutral.

2. **Absolute trend-following**

   - Evaluate each contract independently within each sector.
   - Go long contracts with positive trend scores.
   - Go short contracts with negative trend scores.
   - Allow sector directional exposure when many contracts trend in the same direction.

The main research question is whether relative ranking within sectors or absolute trend direction produces stronger portfolio-level performance after controlling for volatility, turnover, drawdowns, sector exposure, and transaction costs.

## Data

This project uses CME futures data from Databento's `GLBX.MDP3` dataset.

The implemented universe includes futures across:

- FX
- Energy
- Metals
- Rates
- Equity index futures
- Agriculture and livestock

The futures universe and sector classifications are defined in:

```text
config/universe.yaml
```

The data pipeline downloads contract definitions, settlement prices, and open interest. It then builds open-interest-rolled continuous futures return series.

## Methodology

The project follows this workflow:

1. Define the CME futures universe and sector classifications.
2. Download contract definitions, settlement prices, and open interest from Databento.
3. Build open-interest-rolled continuous futures return series.
4. Compute volatility-scaled trend scores.
5. Construct sector-neutral relative trend-following weights.
6. Construct absolute trend-following weights.
7. Run both strategies through the same backtest engine.
8. Compare performance using return, risk, drawdown, turnover, cost, and exposure metrics.
9. Generate final tables and charts.

## Trend Signal

The baseline trend signal is:

```text
Trend Score = Trailing Compounded Futures Return / Annualized Trailing Volatility
```

The baseline lookback is 252 trading days. The signal code also supports 60-day and 120-day lookbacks for sensitivity analysis, but the 252-day lookback is the predefined baseline.

## Portfolio Construction

### Sector-Neutral Relative Trend-Following

The sector-neutral strategy ranks contracts within each sector. It goes long the strongest contracts and short the weakest contracts while keeping each sector sleeve dollar-neutral. This isolates relative trend strength within each sector.

### Absolute Trend-Following

The absolute strategy trades each contract based on the sign of its own trend score within each sector. Positive scores receive long positions and negative scores receive short positions. This allows the sector portfolios to take broader directional exposure when many markets trend in the same direction.

### Common Backtest Framework

Both strategies use the same backtest framework:

- Monthly target-weight updates
- One-trading-day signal lag
- Shared return panel
- Shared transaction-cost assumptions
- Gross and net return tracking
- Turnover calculation
- Missing-return handling
- Sector exposure diagnostics
- Volatility-scaled portfolio construction

## Performance Metrics

The project computes:

- Cumulative return
- Annualized return
- Annualized volatility
- Sharpe ratio
- Sortino ratio
- Maximum drawdown
- Maximum drawdown duration
- Average turnover
- Annualized turnover
- Gross annualized return
- Net annualized return
- Transaction-cost drag
- Total transaction costs
- Portfolio concentration

## Baseline Results

The latest baseline report produced the following results:

| Metric                  | Sector-Neutral | Absolute |
| ----------------------- | -------------: | -------: |
| Cumulative Return       |         -20.3% |    63.8% |
| Annualized Return       |          -1.4% |     3.1% |
| Annualized Volatility   |           8.7% |     9.5% |
| Sharpe Ratio            |         -0.160 |    0.326 |
| Sortino Ratio           |         -0.232 |    0.445 |
| Max Drawdown            |         -40.9% |   -18.3% |
| Max Drawdown Duration   |     2,894 days | 986 days |
| Average Turnover        |           8.2% |     5.4% |
| Annualized Turnover     |         20.546 |   13.591 |
| Transaction Cost Drag   |           0.2% |     0.1% |
| Total Transaction Costs |           3.3% |     2.2% |
| Concentration           |          0.095 |    0.140 |

In this backtest, the absolute trend-following strategy outperformed the sector-neutral relative trend-following strategy. The absolute strategy produced a positive cumulative return, positive Sharpe ratio, stronger Sortino ratio, and materially smaller maximum drawdown. The sector-neutral strategy had negative cumulative performance and a deeper drawdown.

## Repository Structure

```text
futures_trend_following/
|- config/
|  |- universe.yaml
|- src/
|  |- data_download/
|  |  |- download_functions.py
|  |  |- set_client.py
|  |- rolling_data/
|  |  |- rolling_function.py
|  |  |- visualize.py
|  |- signals/
|  |  |- trend.py
|  |- strategies/
|  |  |- absolute.py
|  |  |- sector_neutral.py
|  |- backtest/
|  |  |- engine.py
|  |  |- run.py
|  |- analysis/
|  |  |- metrics.py
|  |  |- plots.py
|  |  |- report.py
|  |- universe.py
|- results/
|- tests/
|- requirements.txt
|- .env.example
|- README.md
```

## Setup

Clone the repository:

```bash
git clone https://github.com/AJYS-Arc/futures_trend_following.git
cd futures_trend_following
```

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Databento Configuration

The full data pipeline requires a Databento API key.

Copy the example environment file:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Add your key to `.env`:

```text
DATABENTO_API_KEY=your_key_here
```

The `.env` file is git-ignored and should not be committed.

## How to Run

Synthetic smoke test:

```bash
python -m src.backtest.run --synthetic
```

Full real-data pipeline:

The Databento download step can take 24–48 hours. After the data is downloaded, the rolling, backtest, and report steps run from the saved local files.

```bash
python -m src.data_download.download_functions
python -m src.rolling_data.rolling_function
python -m src.backtest.run
python -m src.analysis.report
```

## Outputs

Main outputs are written to:

```text
results/
```

Expected outputs:

```text
results/metrics.csv
results/strategy_returns.parquet
results/equity_curves.png
results/drawdowns.png
results/turnover.png
results/transaction_cost_drag.png
results/sector_exposure_absolute.png
results/sector_exposure_sector-neutral.png
```

## Validation

Run the test suite:

```bash
pytest -q
```

Current validation result:

```text
47 passed
```

Optional compile check:

```bash
python -m py_compile src/backtest/run.py src/analysis/plots.py src/analysis/report.py src/data_download/download_functions.py
```

Check for whitespace issues:

```bash
git diff --check
```

## Conclusion

The absolute trend-following strategy performed better than the sector-neutral relative trend-following strategy in the baseline backtest.

The result suggests that allowing sector portfolios to take directional exposure based on each market's own trend was more effective than forcing relative long-short positioning within each sector for this sample and implementation.

The main limitations are the use of settlement/open-interest based rolling, simplified transaction costs, and sensitivity to the chosen trend lookback, volatility target, and roll assumptions. Further work could test additional lookbacks, alternative roll rules, contract-level cost assumptions, and strategy-level out-of-sample robustness.