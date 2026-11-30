# Strategy specification — Momentum × Low Vol

**Group CD:** Gabriel Conceição, Guilherme Cruz, Joana Alves, Francisco Correia,
Luís Moreira, Miguel Monteiro.

**Status:** candidate strategy for the 2270 group assignment. The group has not
yet formally replaced the SPHQ quality-trend strategy in `strategy-brief.md`.
Treat every number here as a reproducible research result, not as an approved
submission.

## One-sentence rule

Hold 70% MTUM and 30% USMV; at each month-end, cut MTUM to 30% if its close is
10% or more below its trailing six-month high, and restore 70% after the
drawdown recovers to 5%; execute at the next close and charge 5 bps per side.

## Universe

| Role | Ticker | Fund | Why |
|---|---|---|---|
| Momentum sleeve | MTUM | iShares MSCI USA Momentum Factor ETF | Large, liquid, long-lived U.S. momentum exposure |
| Defensive sleeve | USMV | iShares MSCI USA Min Vol Factor ETF | Low-volatility equity exposure; the risk hedge |
| Benchmark | SPY | SPDR S&P 500 ETF | Same currency, same calendar, total-return proxy |
| Risk-free | ^IRX | 13-week T-bill discount rate | Daily risk-free proxy |

Both sleeves are long-only U.S. equity. The pair is not market-neutral and does
not short momentum or low volatility.

## Signal and state

Let $P_t$ be MTUM's adjusted month-end close and $H_t$ its trailing six-month
high. The drawdown is:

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

- **Signal:** last trading day of each month, using the adjusted close.
- **Execution:** close of the second U.S. trading session after month-end (t+2).
- **Holding period:** until the next monthly signal; weights drift in between.
- **No intra-month trading.**
- **No look-ahead:** the signal uses data available at the month-end close and
  the order executes at a later close. The dashboard's lag control can test t+1,
  t+2 and t+3; the baseline is t+2.

## Costs

- **5 bps per side** on traded notional, covering commission, spread and
  slippage. The static comparator pays the same rate.
- Gross and net results are both available in the dashboard.
- The baseline costs about **$994** on $100,000 over the full sample.
- Sensitivity: 0, 5, 10, 20 and 30 bps per side in the Trades & costs tab.

## Benchmark

- **Primary:** SPY total return.
- **Comparator:** static 70/30 MTUM/USMV with the same costs.
- The 2270 brief's current policy benchmark is 50% SPY / 50% T-bill; it is not
  implemented in this dashboard and must be added if the group keeps that
  client mandate.

## Sample and data

- **Sample:** 2 January 2014 to 27 November 2026 (last traded close; the final
  month is labelled 30 November 2026).
- **Warm-up:** prices from June 2013 for the six-month high.
- **Source:** Yahoo Finance via `yfinance`, `auto_adjust=True`.
- **Factor data:** Ken French daily five factors plus momentum; currently ends
  30 September 2026.
- **Frequency:** daily prices, monthly signals, 252 trading days per year.
- **Currency:** USD.

## Performance measures

- CAGR is geometric.
- Volatility is the annualized standard deviation of daily returns.
- Sharpe uses daily excess returns over ^IRX.
- Beta is the daily regression slope versus SPY and is **not annualized**.
- Alpha is the annualized intercept from the FF5 + momentum regression using
  the Fama-French daily risk-free rate.
- Information ratio is annualized active return divided by annualized tracking
  error versus SPY.
- Maximum drawdown is the worst peak-to-trough decline of the daily equity
  curve; the rolling 24-month window is 504 trading days.

## Baseline results

| Measure | Strategy | Static 70/30 | SPY |
|---|---:|---:|---:|
| CAGR, net | 13.39% | 12.61% | 13.09% |
| Volatility | 17.45% | 17.97% | 17.21% |
| Sharpe | 0.70 | 0.65 | 0.69 |
| Beta vs SPY | 0.94 | 0.96 | 1.00 |
| FF5 + momentum alpha | −0.07% (t −0.05) | −0.01% (t −0.00) | — |
| Maximum drawdown | −33.77% | −33.77% | −33.72% |
| Worst rolling 24 months | −18.73% | −20.50% | −14.24% |
| Final value of $100,000 | $504,907 | $461,702 | $487,948 |

2026 year to date through 27 November: strategy **+14.72%**, static **+5.20%**,
SPY **+7.64%**. The stop fired at the end of July 2026 and the pair stayed
defensive. This episode is in-sample.

## Decision log

| Date | Decision | Why |
|---|---|---|
| 2026-11-29 | Use MTUM + USMV rather than MTUM + VLUE | The goal is drawdown control, not the strongest negative correlation. Low volatility is the more direct defensive hedge; the value pair was tested but had a weaker risk/return profile in this setup. |
| 2026-11-29 | Reject macro regime switching (SPY 10-month moving average, VIX) | It whipsawed in 2026: it stayed risk-on through the summer and flipped near the end of November, giving a negative 2026 return. The signal also imports an external macro forecast the client cannot verify. |
| 2026-11-29 | Reject execution-time signal cancellation | No stable edge. The anchored version hurt at every lag, and the rolling lag-2 gain was only at the 84th percentile of a placebo distribution. |
| 2026-11-29 | Adopt a drawdown stop with hysteresis | A 10% cut and a 5% re-risk band avoids constant switching. The rule reacts to the momentum sleeve's own impairment rather than forecasting the market. |
| 2026-11-29 | Set the baseline at 70/30, 10%/5%, 6 months, 5 bps, t+1 | The defaults reproduce the research baseline. The sidebar exposes each assumption so the group can test alternatives. |
| 2026-11-30 | Change baseline execution to t+2 close | The dashboard, strategy defaults and notebook now use the second trading session after month-end. Notebook results were regenerated with that lag. |
| 2026-11-29 | Report FF5 + momentum alpha | The strategy deliberately takes momentum and low-vol exposure; a CAPM alpha is misspecified. The factor-adjusted alpha is approximately zero, which is the honest result. |

The group must confirm these decisions. The decision log is not evidence that
all members approved them.

## Alternatives tested

- **MTUM + VLUE:** lower active correlation with the momentum sleeve, but a
  weaker Sharpe and drawdown path in the tested setup. Rejected in favour of the
  defensive sleeve.
- **Macro switching:** SPY 10-month moving average and VIX-based risk-off
  overlays. Both whipsawed in 2026 and did not improve the path.
- **Execution-time cancellation:** delaying or cancelling the t+1 order based on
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
- **Alpha is zero.** The FF5 + momentum alpha is −0.07% (t −0.05). The return is
  factor exposure, not manager skill. The overlay's case is risk management, not
  alpha.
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

## Open questions for the group

1. **Client and risk limit.** The current 2270 brief says a retail satellite
   with a maximum drawdown of about 20%. This strategy's maximum drawdown is
   −33.77%. Change the client/risk limit, or add a risk overlay (volatility
   target, trend filter, partial cash) that actually respects the limit?
2. **Benchmark.** SPY only, or the brief's 50% SPY / 50% T-bill policy
   benchmark? The dashboard currently shows SPY and the static 70/30 mix.
3. **Sample.** 2014–2026 (current), 2012–2025, or 2010–2025? MTUM and USMV list
   in 2011, so a 2010 start is not feasible without proxies.
4. **Costs and execution.** 5 bps and t+2 close (current), or the brief's 10 bps
   and t+2 open? Rerun all numbers after choosing.
5. **Rebalance frequency.** Monthly is the baseline. Test quarterly if the
   group wants lower turnover; do not assume it improves the result.
6. **Risk overlay.** If the client's 20% drawdown limit is fixed, the current
   rule does not meet it. A volatility target or a faster stop needs its own
   out-of-sample test and cost assumptions.
7. **AI permission and ownership.** Confirm instructor permission for an
   AI-assisted strategy idea and assign each group member a section to verify.
8. **Submission integration.** Rebuild the notebook and prospectus from this
   strategy; do not paste these numbers into the SPHQ documents.
