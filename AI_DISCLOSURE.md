# AI disclosure

This disclosure covers the Momentum × Low Vol notebook and its optional
Streamlit app for the 2270 Financial Modeling group assignment.

## Tools and purposes

| Tool | Purpose |
|---|---|
| DeepSeek V4.1 Flash via OpenCode | Helped design and implement the strategy and develop the original Streamlit dashboard, chart component, factor model, tests, and documentation. |
| OpenAI Codex | Assisted with the shared ETF backtest engine, Streamlit revisions, notebook cleanup and charts, and comparisons between the app and notebook. |
| GitHub Copilot | Assisted with integrating dashboard changes into the main branch. |
| Claude Opus 5.5 | Assisted with Figure 1 and Table A1, the prospectus growth chart and performance table reproduced in the notebook. |

The group's prompts for the app covered reviewing the Methodology text,
improving the layout of the Performance and Risk tables, and accounting for
which strategies and benchmarks users select when displaying table columns.
Historical inputs came from Yahoo Finance and the Ken French Data Library.

## How the outputs were checked

- The strategy and backtest test scripts checked the drawdown thresholds,
  allocation weights, trade timing, transaction costs, and regression results.
- Every notebook code cell ran in a fresh local Jupyter kernel using the live
  Yahoo Finance and Ken French data feeds.
- The notebook and app outputs were compared using the same sample dates and
  baseline settings. The dashboard checks exercised baseline and custom
  scenarios and checked the Performance and Risk tables with different
  curve selections.

The group is responsible for understanding the code, justifying the strategy,
and explaining the conclusions in the prospectus. The assignment asks groups
to consult the instructors before using AI for strategy idea generation or
complete solutions.

## Prospectus disclosure

> We used DeepSeek V4.1 Flash via OpenCode to help design and implement the
> strategy and build the original Streamlit app, tests, and documentation.
> We used OpenAI Codex for the shared backtest engine, dashboard revisions,
> and notebook cleanup. Our prompts for the dashboard covered reviewing the
> Methodology text and improving how the Performance and Risk tables present
> the selected strategies and benchmarks. GitHub Copilot assisted with
> integrating dashboard changes, and Claude Opus 5.5 assisted with Figure 1
> and Table A1. We checked the outputs with backtest and regression tests,
> ran the notebook in a fresh local Jupyter kernel using the live data
> sources, and compared its results with the app over the same dates and
> settings. Our group is responsible for the strategy and its interpretation.
