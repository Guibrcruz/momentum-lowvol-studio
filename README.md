# Momentum × Low Vol — Group CD

A long-only factor-pair research dashboard built for the 2270 group assignment.

Source: https://github.com/Guibrcruz/momentum-lowvol-studio  
Live app: https://momentum-lowvol-studio.streamlit.app

**Group CD:** Gabriel Conceição, Guilherme Cruz, Joana Alves, Francisco Correia,
Luís Moreira, Miguel Monteiro.

The notebook reproduces the MTUM/USMV baseline used in the prospectus. The
dashboard uses the same assumptions by default and lets readers try other
settings. [Notebook](notebook/momentum_lowvol.ipynb) · [Strategy specification](STRATEGY.md)

## The idea

The strategy holds two long-only U.S. equity ETFs:

- **MTUM** — iShares MSCI USA Momentum Factor ETF (momentum sleeve)
- **USMV** — iShares MSCI USA Min Vol Factor ETF (defensive sleeve)

It starts at **70% MTUM / 30% USMV**. At each completed month-end it compares
MTUM's adjusted close with the highest of its last **six month-end closes**.

- if the drawdown is **10% or worse**, cut MTUM to **30%** and hold 70% USMV;
- if the drawdown recovers to **5% or better**, restore **70% MTUM**;
- between −10% and −5%, hold the previous state (deliberate hysteresis).

The signal is evaluated on the month-end adjusted close. Orders execute at the
close of the second U.S. trading session after the signal (t+2). Costs are
**5 bps per side** on traded notional. The static 70/30 mix is the main
comparator and pays the same costs. SPY is the market benchmark.
Calendar month-end is the baseline. The app also tests intervals of 1–12 weeks.

This is **AQR-inspired** in the sense of pairing momentum with a defensive
low-volatility sleeve. It is **not** an AQR style-premia fund and it is **not
market-neutral**: both sleeves are long U.S. equity, and the pair's market beta
is about 0.94.

## Baseline results

Returns run from 2 January 2014 through 27 November 2026. The last monthly
signal is October month-end. November prices through the 27th are used to value
the portfolio. The factor regression uses Ken French data through 30 September
2026. The strategy and static mix include 5 bps per side on traded notional.

| Measure | Strategy | Static 70/30 | SPY |
|---|---:|---:|---:|
| CAGR, net | **13.40%** | 12.61% | 13.09% |
| Average annual return (arithmetic) | 14.11% | 13.50% | 13.79% |
| Volatility | 17.46% | 17.97% | 17.21% |
| Sharpe | **0.70** | 0.64 | 0.69 |
| Beta vs SPY | 0.94 | 0.96 | 1.00 |
| FF5 + momentum alpha (annualized) | **−0.07%** (t −0.05) | −0.00% (t −0.00) | — |
| Information ratio vs SPY | 0.05 | −0.04 | — |
| Tracking error vs SPY | 6.70% | 7.00% | — |
| Maximum drawdown | **−33.77%** | −33.77% | −33.72% |
| Worst rolling 24 months | −18.89% | −20.48% | −14.24% |
| Final value of $100,000 | **$505,268** | $461,830 | $487,948 |

The baseline has 310 trade tickets, 155 rebalance dates and about $1,014 in
modeled trading fees. The same strategy at zero trading fees finishes about
$2,054 higher. The difference in CAGR is 3.57 basis points per year.

**2026 year to date (through 27 November):** strategy **+15.81%**, static 70/30
**+5.22%**, SPY **+7.64%**. The stop fired at the end of July 2026 and the pair
stayed defensive through the momentum reversal. The 2026 episode is part of the
reason the 10%/5% thresholds were chosen, so this is an **in-sample** result.

## Alpha model

Alpha is the annualized intercept from a daily regression of excess returns on
the Fama-French five factors plus momentum:

$$
r_t - r_{f,t} = \alpha + \beta_{Mkt} MktRF_t + \beta_{SMB} SMB_t
+ \beta_{HML} HML_t + \beta_{RMW} RMW_t + \beta_{CMA} CMA_t
+ \beta_{Mom} Mom_t + \varepsilon_t
$$

The regression uses the Fama-French daily risk-free rate. The strategy's factor
loadings are far more informative than the intercept:

| Factor | Strategy beta (t) | Static 70/30 beta (t) |
|---|---:|---:|
| Market (Mkt-RF) | +0.94 (184.8) | +0.95 (185.8) |
| Size (SMB) | −0.11 (−12.0) | −0.12 (−13.0) |
| Value (HML) | +0.03 (3.0) | +0.02 (2.2) |
| Profitability (RMW) | −0.09 (−7.8) | −0.11 (−10.1) |
| Investment (CMA) | +0.02 (1.7) | +0.01 (0.9) |
| Momentum (Mom) | +0.25 (46.8) | +0.25 (47.0) |
| R² | 0.926 | 0.928 |

The FF5 + momentum alpha is **−0.07% (t = −0.05)** for the strategy and
approximately zero for the static mix. The small t-statistics leave little
evidence of factor-adjusted alpha. Market and momentum are the largest positive
factor loadings.

The regression uses 3,205 daily observations from 2 January 2014 through the
fixed **30 September 2026** cutoff. If these factors are unavailable, the
dashboard displays a separately labeled CAPM alpha versus SPY.

## Quick start

```powershell
cd momentum-lowvol-studio
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL Streamlit prints. The first load downloads MTUM, USMV, SPY
and ^IRX from Yahoo Finance, plus the Ken French factor files; later loads use
the Streamlit cache.

Run the checks:

```powershell
python test_momentum_lowvol.py
python test_backtest_engine.py
```

## Notebook

Open the notebook in Google Colab and select **Runtime → Run all**. It downloads
MTUM, USMV, SPY and ^IRX from Yahoo Finance and the Ken French factors from
Dartmouth. The notebook contains the strategy, execution and factor calculations
inline so it can run in a fresh session. [Open in Google Colab](https://colab.research.google.com/github/Guibrcruz/momentum-lowvol-studio/blob/main/notebook/momentum_lowvol.ipynb)

The reproducibility record gives the run time, sample dates, and package
versions. An exact comparison between the app and notebook uses the same
downloaded observations and calendar month-end settings. Historical source
revisions can affect later API pulls.

## Repository layout

```
momentum-lowvol-studio/
├── app.py                     # Streamlit dashboard (entry point)
├── notebook/
│   └── momentum_lowvol.ipynb  # self-contained Colab notebook
├── momentum_lowvol.py         # drawdown state machine, targets and scenario
├── backtest_engine.py         # generic monthly ETF engine and performance metrics
├── factor_model.py            # FF5 + momentum download and regression
├── chart_components.py        # Streamlit custom-component declaration
├── factor_component/          # HTML/CSS/JS chart (TradingView Lightweight Charts)
├── test_momentum_lowvol.py    # state machine, targets and regression checks
├── test_backtest_engine.py    # execution lag, costs and metric checks
├── requirements.txt
├── .streamlit/config.toml
├── README.md
├── STRATEGY.md                # strategy specification and limitations
└── AI_DISCLOSURE.md           # disclosure notes
```

## Data and conventions

- **Prices.** Yahoo Finance adjusted OHLC via `yfinance` with `auto_adjust=True`.
- **Risk-free rate.** The previous available `^IRX` quote is a 13-week T-bill
  discount rate. The backtest infers the price of a 91-day bill on a 360-day
  discount basis, converts it to a 365-day investment yield, and compounds that
  yield to a daily rate over 252 trading sessions.
- **Frequency:** daily prices, monthly signals, 252 trading days per year.
- **Returns:** simple returns for portfolio aggregation.
- **Beta:** daily covariance slope, **not annualized**.
- **Costs.** 5 bps per side on traded notional. The gross run uses zero modeled
  trading fees on the same schedule and targets.
- **Rebalancing.** Monthly targets based on completed months. Weights drift
  between executions.
- **Execution:** month-end close signal, second trading-session close after the signal (t+2).
- **Currency:** USD.
- **Warm-up.** Prices from June 2013 establish the first six-month high.
  The growth curves start at 1 on the 31 December 2013 base close.

## Background

The pairing is motivated by the style-premia literature: momentum and
low-volatility/defensive exposures have different crash risks, and combining
them can reduce the chance that one sleeve dominates the path. The long-only
implementation is a tilt, not a hedge: the pair still carries about 0.94 market
beta, and the two sleeves can fall together in a broad selloff.

The drawdown stop is a risk overlay on the momentum sleeve, not a macro forecast.
It is deliberately slow (month-end) and hysteretic (10% cut, 5% re-risk), which
avoids constant switching but makes it late in a fast crash. The 2020 episode is
the clearest limitation; the 2022 and 2026 episodes are where the rule helped.

## Disclaimer

This is an educational research project. It is not investment advice, and past
performance does not guarantee future results. Yahoo Finance and Ken French data
can contain errors. No taxes, borrow costs or live-trading frictions are modelled.
