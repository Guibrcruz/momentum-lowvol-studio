# Group CD: Momentum x Low volatility factor hedging.

Guilherme Cruz, Joana Alves, Gabriel Conceição, Luís Moreira, Miguel Monteiro, Francisco Correia

Live app: https://momentum-lowvol-studio.streamlit.app
GitHub repo: https://github.com/Guibrcruz/momentum-lowvol-studio

Strategy Jupytr notebook: momentum_lowvol.ipynb

## Idea

Similar to what AQR does, we created a strategy that trades ETFs tracking two factors:

- USMV for low volatility
- MTUM for momentum

The idea came from the recent reversal in Momentum throughout October, which also weighed heavily on the S&P 500. During this time, minimum variance outperformed, hence why we explored these two factors.

We portflio using both, that switches its allocations between the two based on risk.

The main risk we identified was momentum reversals (as happened recently), so we opted to use MTUM's drawdown as our signal. We settled for the following rules for the target allocation (MTUM/USMV):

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

Returns are loaded starting in 3 June 2013 to get the  six-month lookback period for the strategy's first signal.


## Alpha model

Given our strategy tracks two commonly used factors (momentum and minimum variance), which are well known to explain returns, we used a Fama-French FF5 model + momentum to assess our risk-adjusted returns, rather than optiing for capm.

With out default parameters, we it not to be statistically different from 0 (-0,07% with  t=-0.05). This is to be expected, and shows some robustness in our results.

## Quick start

Open the notebook and select **Runtime → Run all**. It installs `yfinance` and downloads the required data. [Open in Google Colab](https://colab.research.google.com/github/Guibrcruz/momentum-lowvol-studio/blob/main/notebook/momentum_lowvol.ipynb)

From the repository root, install the app dependencies and start Streamlit.

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL printed by Streamlit.

[Detailed strategy specification](STRATEGY.md)
