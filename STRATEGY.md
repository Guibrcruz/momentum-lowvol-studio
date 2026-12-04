# Strategy specification — Momentum × Low Vol

**Group CD:** Gabriel Conceição, Guilherme Cruz, Joana Alves, Francisco Correia,
Luís Moreira, Miguel Monteiro.

This specification defines the baseline for Group CD's 2270 Financial Modeling
strategy and dashboard.

## Baseline rule

Start with a target of 70% MTUM and 30% USMV. At each completed month-end,
cut MTUM to 30% when its drawdown from the highest of its last six month-end
closes reaches 10%. Restore the 70% target when that drawdown recovers to 5% or
less. Execute at the second trading close after the signal and charge 5 bps
per side on traded notional.

## Universe

| Role | Ticker | Fund | Why |
|---|---|---|---|
| Momentum sleeve | MTUM | iShares MSCI USA Momentum Factor ETF | Large, liquid, long-lived U.S. momentum exposure |
| Defensive sleeve | USMV | iShares MSCI USA Min Vol Factor ETF | Lower-volatility U.S. equity exposure |
| Benchmark | SPY | SPDR S&P 500 ETF | Same currency, same calendar, total-return proxy |
| Risk-free | ^IRX | 13-week T-bill discount rate | Daily risk-free proxy |

Both sleeves are long-only U.S. equity. The pair is not market-neutral and does
not short momentum or low volatility.

## Signal and state

Let $P_t$ be MTUM's adjusted month-end close and $H_t$ the highest of its last
six completed month-end closes, including $P_t$. Compute the drawdown as follows.

$$
D_t = \frac{P_t}{H_t} - 1
$$

The state machine is:

- Start risk-on: 70% MTUM / 30% USMV.
- If risk-on and $D_t \le -10\%$, switch to risk-off: 30% MTUM / 70% USMV.
- If risk-off and $D_t \ge -5\%$, switch back to risk-on.
- Otherwise hold the previous state.

The band between −10% and −5% is deliberate hysteresis. It prevents the rule
from switching on every small drawdown and keeps the pair invested most of the
time. The cost is that the rule is slow at the start of a fast crash.

## Weights

| State | MTUM | USMV |
|---|---:|---:|
| Risk-on | 70% | 30% |
| Risk-off | 30% | 70% |

The static comparator holds 70% MTUM / 30% USMV every month and pays the same
costs. The strategy's risk-off allocation is not a hedge in the market-neutral
sense; it is a rotation from momentum to low volatility, and both legs can fall
in a broad selloff.

## Rebalance and execution

- **Signal.** Use the last trading close of each completed month. Signals carry
  the calendar month-end date, including when that date falls on a weekend.
- **Execution.** Fill at the close of the second U.S. trading session after the
  signal (t+2). Weights drift between executions.
- **Sensitivity controls.** The app can test one to three sessions of execution
  lag and checks every one to twelve weeks. The baseline uses calendar
  month-end and t+2 close.

## Costs

- **5 bps per side** on traded notional, covering commission, spread and
  slippage. The static comparator pays the same rate.
- The app compares gross and net results with the same prices, target weights,
  and schedule. The zero-fee run isolates the effect of modeled trading fees.
- The baseline pays about **$1,014** in fees on $100,000 of initial capital.
  The zero-fee run finishes approximately **$2,054** higher and has a CAGR
  **3.57 basis points** higher per year.
- Sensitivity: 0, 5, 10, 20 and 30 bps per side in the Trades & costs tab.

## Benchmark

- **Market benchmark.** SPY adjusted-price total return.
- **Factor allocation comparator.** Static 70/30 MTUM/USMV on the same
  schedule and with the same fee rate as the strategy.
- **Single-fund comparators.** Buy-and-hold MTUM and buy-and-hold USMV.

## Sample and data

- **Sample.** Daily returns from 2 January 2014 through 27 November 2026.
  The growth curves use the 31 December 2013 base close. October month-end is
  the last monthly signal. November prices through the 27th value the
  portfolio.
- **Warm-up.** Prices from June 2013 establish the first six-month high.
- **Source.** Yahoo Finance adjusted OHLC via `yfinance` with `auto_adjust=True`.
- **Factor data.** Ken French daily five factors plus momentum, with a fixed
  cutoff of 30 September 2026. The app labels the CAPM estimate if it needs to
  fall back to a single-factor model versus SPY.
- **Frequency:** daily prices, monthly signals, 252 trading days per year.
- **Currency:** USD.

## Performance measures

- CAGR is geometric. Annualized average return is the daily arithmetic mean
  multiplied by 252.
- Volatility is the annualized standard deviation of daily returns.
- Sharpe uses daily excess returns over the previous available ^IRX quote,
  converted from a 91-day bill discount rate to a daily investment return.
- Beta is the daily regression slope versus SPY and is **not annualized**.
- Alpha is the annualized intercept from the FF5 + momentum regression using
  the Fama-French daily risk-free rate.
- Information ratio is annualized active return divided by annualized tracking
  error versus SPY.
- Maximum drawdown is the worst peak-to-trough decline of the daily equity
  curve. The rolling 24-month window is 504 trading days.

## Baseline results

The notebook reproduces the performance measures for the strategy and its
comparators. [Baseline results](README.md#baseline-results) · [Notebook](notebook/momentum_lowvol.ipynb)

2026 year to date through 27 November: strategy **+15.81%**, static **+5.22%**,
SPY **+7.64%**. The stop fired at the end of July 2026 and the pair stayed
defensive. This episode is in-sample.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-11-29 | Use MTUM + USMV rather than MTUM + VLUE | The goal is drawdown control, not the strongest negative correlation. Low volatility is the more direct defensive hedge; the value pair was tested but had a weaker risk/return profile in this setup. |
| 2026-11-29 | Reject macro regime switching (SPY 10-month moving average, VIX) | It whipsawed in 2026: it stayed risk-on through the summer and flipped near the end of November, giving a negative 2026 return. The signal also imports an external macro forecast the client cannot verify. |
| 2026-11-29 | Reject execution-time signal cancellation | No stable edge. The anchored version hurt at every lag, and the rolling lag-2 gain was only at the 84th percentile of a placebo distribution. |
| 2026-11-29 | Adopt a drawdown stop with hysteresis | A 10% cut and a 5% re-risk band avoids constant switching. The rule reacts to the momentum sleeve's own impairment rather than forecasting the market. |
| 2026-11-29 | Report FF5 + momentum alpha | The regression accounts for the strategy's factor exposures alongside market exposure. |
| 2026-12-01 | Set the execution lag to t+2 close | The notebook and app use a two-session execution lag for the published baseline. |

## Alternatives tested

- **MTUM + VLUE:** lower active correlation with the momentum sleeve, but a
  weaker Sharpe and drawdown path in the tested setup. Rejected in favour of the
  defensive sleeve.
- **Macro switching:** SPY 10-month moving average and VIX-based risk-off
  overlays. Both whipsawed in 2026 and did not improve the path.
- **Execution-time cancellation:** delaying or cancelling the t+2 order based on
  the next day's move. No stable improvement; the result was within placebo
  noise.
- **Static 70/30:** the robust core. The overlay improves 2022 and 2026 but does
  not improve the COVID drawdown.

## Known limitations

- **In-sample thresholds.** The 10%/5% thresholds were chosen after inspecting
  the 2026 episode. The 2026 result is not out-of-sample evidence.
- **The maximum drawdown is the same as the static mix.** COVID crashed inside
  one month; the month-end stop fired after the trough and then missed part of
  the April rebound. A daily or intraday stop would change the result but would
  also introduce more whipsaw and execution assumptions.
- **Only seven regime switches.** The sample is about 12 years. The state
  machine's average run is long, so the performance difference is driven by a
  small number of episodes.
- **Long-only equity beta.** The pair's beta is about 0.94. It is not a hedge
  against a broad equity selloff, and both sleeves can fall together.
- **Momentum crash risk.** Momentum can reverse sharply; the stop is slow.
- **Low-vol crowding.** USMV can become expensive or correlated with duration
  and quality factors in a rate shock.
- **Factor-adjusted alpha.** The estimate is −0.07% (t −0.05). The sample
  provides little evidence of a factor-adjusted return premium for the overlay.
- **Data and frictions.** Yahoo Finance and Ken French data can contain errors;
  taxes, borrow costs, fund tracking error and live execution are not modelled.

## AQR context

AQR's style premia approach combines value, momentum, carry and defensive
(quality/low-volatility) exposures across asset classes, typically long/short
and market-neutral. This strategy borrows only the **momentum + defensive**
pairing and implements it long-only in U.S. equity ETFs. It is therefore a
**tilt**, not an AQR-style market-neutral portfolio. The value + momentum pair is
the canonical negative-correlation combination in the literature; the group
tested a long-only value sleeve but chose low volatility because the client's
problem is drawdown control, not factor diversification for its own sake.
