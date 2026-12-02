# Momentum × Low Vol — Group CD

A long-only factor-pair research dashboard built for the 2270 group assignment.

Source: https://github.com/Guibrcruz/momentum-lowvol-studio  
Live app: https://momentum-lowvol-studio.streamlit.app

**Group CD:** Gabriel Conceição, Guilherme Cruz, Joana Alves, Francisco Correia,
Luís Moreira, Miguel Monteiro.

> **Status: candidate strategy, not yet the group's submitted 2270 work.**
> This repository contains the implementation, dashboard, tests and a Colab-ready
> candidate notebook (`notebook/momentum_lowvol.ipynb`). The 2270
> `strategy-brief.md`, notebook and prospectus still describe the SPHQ quality
> trend strategy. The group must approve the pivot, resolve the client/risk
> mismatch described below, and confirm instructor permission for AI-assisted
> strategy work before this replaces the current submission.

## The idea

The strategy holds two long-only U.S. equity ETFs:

- **MTUM** — iShares MSCI USA Momentum Factor ETF (momentum sleeve)
- **USMV** — iShares MSCI USA Min Vol Factor ETF (defensive sleeve)

It starts at **70% MTUM / 30% USMV**. At each month-end it measures MTUM's close
against its trailing **6-month high**:

- if the drawdown is **10% or worse**, cut MTUM to **30%** and hold 70% USMV;
- if the drawdown recovers to **5% or better**, restore **70% MTUM**;
- between −10% and −5%, hold the previous state (deliberate hysteresis).

The signal is evaluated on the month-end adjusted close. Orders execute at the
close of the second U.S. trading session after the signal (t+2). Costs are
**5 bps per side** on traded notional. The static 70/30 mix is the main
comparator and pays the same costs. SPY is the market benchmark.

This is **AQR-inspired** in the sense of pairing momentum with a defensive
low-volatility sleeve. It is **not** an AQR style-premia fund and it is **not
market-neutral**: both sleeves are long U.S. equity, and the pair's market beta
is about 0.94.

## Baseline results

Sample: 2 January 2014 to 27 November 2026. Net of 5 bps per side. The factor
regression uses Ken French data through 30 September 2026.

| Measure | Strategy | Static 70/30 | SPY |
|---|---:|---:|---:|
| CAGR, net | **13.40%** | 12.61% | 13.09% |
| Average annual return (arithmetic) | 14.11% | 13.50% | 13.79% |
| Volatility | 17.46% | 17.97% | 17.21% |
| Sharpe | **0.70** | 0.65 | 0.69 |
| Beta vs SPY | 0.94 | 0.96 | 1.00 |
| FF5 + momentum alpha (annualized) | **−0.07%** (t −0.05) | −0.00% (t −0.00) | — |
| Information ratio vs SPY | 0.05 | −0.04 | — |
| Tracking error vs SPY | 6.70% | 7.00% | — |
| Maximum drawdown | **−33.77%** | −33.77% | −33.72% |
| Worst rolling 24 months | −18.89% | −20.48% | −14.24% |
| Final value of $100,000 | **$505,269** | $461,829 | $487,948 |

The baseline has 310 trades, 155 rebalances and about $1,014 of total costs.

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
| Market (Mkt-RF) | +0.94 (185.0) | +0.95 (185.8) |
| Size (SMB) | −0.11 (−12.0) | −0.12 (−13.0) |
| Value (HML) | +0.03 (3.1) | +0.02 (2.1) |
| Profitability (RMW) | −0.09 (−7.8) | −0.11 (−10.1) |
| Investment (CMA) | +0.03 (1.8) | +0.01 (1.0) |
| Momentum (Mom) | +0.25 (46.8) | +0.25 (47.0) |
| R² | 0.926 | 0.928 |

The FF5 + momentum alpha is **−0.07% (t = −0.05)** for the strategy and
**−0.01% (t = −0.00)** for the static mix. Neither is statistically significant.
The pair's return is compensation for factor exposure, especially market and
momentum, not alpha. The drawdown overlay changes the path and the risk; it does
not add factor-adjusted alpha.

The factor files end on **30 September 2026**, so the regression sample is
2 January 2014 to 30 September 2026 (3,205 daily observations), slightly shorter
than the price sample.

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

`notebook/momentum_lowvol.ipynb` is the self-contained calculation layer for the
candidate strategy. Import it into Google Colab and **Runtime → Run all**. It
downloads MTUM, USMV, SPY and ^IRX from Yahoo Finance and the Ken French factors
from Dartmouth; it uses no uploaded data, Drive mount, local path or secret.

The notebook mirrors the strategy, engine and factor functions inline so it can
run without cloning this private repository. Its baseline outputs match the app:

| Measure | Notebook | App |
|---|---:|---:|
| CAGR, net | 13.40% | 13.40% |
| Volatility | 17.46% | 17.46% |
| Sharpe | 0.70 | 0.70 |
| Beta vs SPY | 0.94 | 0.94 |
| FF5 + momentum alpha (t) | −0.07% (−0.05) | −0.07% (−0.05) |
| Maximum drawdown | −33.77% | −33.77% |
| Final value of $100,000 | $505,269 | $505,269 |

The saved outputs were produced on 1 December 2026 with Python 3.12, pandas 3.0
and yfinance 1.5. A fresh Colab session may report different package versions but
should reproduce the same sample and, subject to Yahoo revisions, the same
numbers. Re-run all cells before submission so the outputs, factor sample end
date and package record are current.

## Repository layout

```
momentum-lowvol-studio/
├── app.py                     # Streamlit dashboard (entry point)
├── notebook/
│   └── momentum_lowvol.ipynb  # self-contained Colab notebook (candidate)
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
├── STRATEGY.md                # full specification, decisions and open questions
└── AI_DISCLOSURE.md           # tools, purposes, checks and group responsibilities
```

## Data and conventions

- **Prices:** Yahoo Finance via `yfinance`, `auto_adjust=True`. Adjusted OHLC.
- **Risk-free:** `^IRX` (13-week T-bill discount rate), converted to a daily
  rate as `(1 + rate / 100) ** (1 / 252) - 1`.
- **Frequency:** daily prices, monthly signals, 252 trading days per year.
- **Returns:** simple returns for portfolio aggregation.
- **Beta:** daily covariance slope, **not annualized**.
- **Costs:** 5 bps per side on traded notional; gross and net are reported.
- **Rebalancing:** monthly targets; weights drift between rebalances.
- **Execution:** month-end close signal, second trading-session close after the signal (t+2).
- **Currency:** USD.
- **Warm-up:** MTUM and USMV both list in 2011; the dashboard starts in 2014 to
  give the 6-month high a clean warm-up and to avoid the short pre-history.

## Before using this for the 2270 submission

This repository is a candidate, not a finished assignment. The group needs to
make the following decisions explicitly.

1. **The current brief is still SPHQ.** `strategy-brief.md`, the notebook and the
   prospectus describe the SPHQ quality-trend strategy. If the group adopts this
   factor pair, those files must be rebuilt from the new strategy. Do not mix
   SPHQ numbers into a factor-pair prospectus.
2. **The client's risk tolerance does not match.** The current brief targets a
   retail satellite with a maximum drawdown of about **20%**. This strategy's
   maximum drawdown is **−33.77%**, the same as the static mix, because COVID
   crashed inside one month and a month-end stop could not react in time. The
   group must either change the client to a more aggressive one, change the
   risk limit, or add a risk overlay that actually respects the limit.
3. **Conventions differ.** The dashboard uses 5 bps per side, t+2 close,
   2014–2026 and SPY plus the static 70/30 comparator. The current brief uses
   10 bps per side, t+2 open, 2010–2025 and a 50% SPY / 50% T-bill policy
   benchmark. Pick one set of conventions and rerun everything; the sidebar can
   test 0–30 bps and t+1 to t+3.
4. **The strategy is AI-assisted.** The idea, code and text were developed with
   DeepSeek V4.1 Flash via OpenCode. The 2270 brief requires the group to own the
   strategy and to disclose generative-AI use; confirm instructor permission for
   an AI-assisted strategy idea before submitting. See `AI_DISCLOSURE.md`.
5. **The app is deployed from this repository.** The live page is
   `https://momentum-lowvol-studio.streamlit.app`. The older FXR Studio page
   (`https://fxr-studio.streamlit.app/Momentum_Low_Vol`) is a separate deployment
   and should not be the assignment URL. If the group changes the strategy or
   conventions, redeploy this repo so the URL and the notebook match.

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
