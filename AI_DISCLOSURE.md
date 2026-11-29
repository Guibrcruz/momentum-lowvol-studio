# AI disclosure — Momentum × Low Vol

The 2270 brief permits generative AI for explanations, writing and coding, but
the group must own the strategy and understand every calculation. This file
records what was used here. Do not submit it unchanged without checking it
against the group's actual process.

## Tools and purposes

| Tool | Used for |
|---|---|
| **DeepSeek V4.1 Flash via OpenCode** | Implemented the Momentum × Low Vol strategy module, Streamlit dashboard, chart component, factor model, tests and documentation; ran the local and deployed verification. |
| **Codex (earlier work)** | Assisted with the generic monthly ETF backtest engine and the Treasury Yield Trend page. The engine was extracted into `backtest_engine.py` for this repository. |
| **Yahoo Finance / `yfinance`** | Price and risk-free data. No AI-generated prices. |
| **Ken French Data Library** | Fama-French five factors plus momentum. No AI-generated factor data. |

The AI did not:

- invent prices, returns, factor values or dates;
- place trades or connect to a broker;
- verify the strategy out of sample;
- write the group's final interpretation or submission without review.

## Verification performed

- `python test_momentum_lowvol.py` — drawdown hysteresis, target weights, input
  validation and the FF5 + momentum regression on synthetic data.
- `python test_backtest_engine.py` — execution lag, transaction costs, weight
  accounting and beta/alpha recovery on synthetic data.
- Local Streamlit run — all six chart views, KPI cards, factor table, Performance
  / Risk / Trades / Method tabs, a custom stop scenario and reset to baseline.
- Independent regression check — the FF5 + momentum alpha was reproduced outside
  the Streamlit page before being wired into the dashboard.
- Deployed check — `https://momentum-lowvol-studio.streamlit.app` loads, the
  baseline and a custom stop scenario recompute, and reset returns to baseline.
- Live FXR Studio check — the older page still loads, the alpha updates with a
  custom scenario and the Treasury page is unchanged.

These checks reduce coding errors; they do not make the strategy out of sample.

## Group responsibilities

1. **Read the code.** At minimum, review `momentum_lowvol.py` (signal and
   targets), `backtest_engine.py` (execution and costs), `factor_model.py`
   (alpha) and the KPI logic in `app.py`.
2. **Confirm instructor permission.** The 2270 brief says not to submit an
   AI-generated strategy idea without instructor permission. The group must
   confirm this before adopting the strategy.
3. **Recompute the numbers.** If this strategy goes into the 2270 notebook, every
   number in the prospectus must come from that notebook, not from this README.
4. **Choose the client and conventions.** The current brief's 20% drawdown limit
   is not met by this strategy's −33.77% maximum drawdown. The group must resolve
   that before writing the client sections.
5. **Own the interpretation.** The alpha is zero; the case for the strategy is
   factor exposure and risk management. The group should be able to explain why
   that is still interesting, and why it is not alpha.

## Suggested disclosure paragraph

> We used DeepSeek V4.1 Flash via OpenCode to help design and implement the
> Momentum × Low Vol strategy, dashboard and tests, and to draft supporting
> documentation. We used Codex earlier for the generic monthly ETF backtest
> engine. We reviewed the code, reran the calculations in the submitted
> notebook, and verified the reported metrics. The strategy idea was developed
> with AI assistance; we confirmed with the instructor that this use is
> permitted. All investment interpretations and the final submission are our
> own.

Adapt the last two sentences to what actually happened. If the group did not
confirm instructor permission, do not claim that it did.
