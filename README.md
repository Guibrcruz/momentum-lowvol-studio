# Momentum × Low Vol — Dynamic Factor Allocation

**Group CD**

Guilherme Cruz, Joana Alves, Gabriel Conceição, Luís Moreira, Miguel Monteiro, Francisco Correia

Live app: https://momentum-lowvol-studio.streamlit.app
GitHub repo: https://github.com/Guibrcruz/momentum-lowvol-studio

[Strategy Jupyter notebook](notebook/momentum_lowvol.ipynb)

## Idea

The strategy dynamically allocates between two factor ETFs.

- USMV for low volatility
- MTUM for momentum

The October 2026 momentum reversal motivated the strategy. The portfolio uses MTUM's drawdown to adjust its target weights between momentum and low volatility. The weights below are listed in MTUM/USMV order.

- Switch to 30/70 (risk-off) when MTUM's adjusted month-end close is at least 10% below the highest of its last six completed month-end closes.
- Risk-on: 70/30. Default state. Once in risk-off, only switches back if drawdown recovers to at least -5%.


## Execution

The app and notebook use the same execution assumptions by default.

- The signal uses the adjusted close on the last trading day of each completed month.
- Orders execute at the close of the second trading day after the signal.
- Transaction costs are 5 bps per side on the value traded.

The strategy restores its target weights at each scheduled execution, including months when the risk state stays the same.


## Backtest

The sample period runs from 2 January 2014 to 27 November 2026.

Price data starts on 3 June 2013 to provide the six-month lookback for the first signal.


## Alpha model

We estimate factor-adjusted alpha using the Fama–French five-factor model augmented with momentum.

Under the baseline settings, the estimated annualized alpha is −0.07% (t-statistic: −0.05). The regression provides little evidence that alpha differs from zero. The notebook evaluates robustness separately through sensitivity tests for transaction costs, execution lag, lookback length, and the drawdown stop.

## Quick start

Open the notebook and select **Runtime → Run all**. It installs `yfinance` and downloads the required data. [Open in Google Colab](https://colab.research.google.com/github/Guibrcruz/momentum-lowvol-studio/blob/main/notebook/momentum_lowvol.ipynb)

From the repository root, install the app dependencies and start Streamlit.

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL printed by Streamlit.

[Detailed strategy specification](STRATEGY.md)
