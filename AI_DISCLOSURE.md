# AI disclosure

DeepSeek v4.1 Flash 1017, via OpencodeGo:

- Used for writing the code of the strategy.

Codex (GPT-6.2 Sol and GPT-6.2 Astra):

- Used for reviewing and simplifying the code
- Used for assisting with data analysis and final checks against the written report
- Creating the app

Claude (Anthropic):

- Claude Code (Claude Opus 5.5): produced Figure 1 and Table 1 in this notebook and helped with version control
- Claude, through claude.ai: reviewed drafts of the prospectus against the brief and suggested edits to the wording and the captions
- We checked its output by re-running the notebook from the top and confirming that every value in Figure 1 and Table 1 matched the backtest results; the group decided which text edits to keep

The idea for the strategy is entirely our credit. Several ideas were tested using DeepSeek to make the selection process much faster, and eventually the idea of an AQR style factor hedging strategy using momentum and low volatility tracking ETFS came up.

Hedging was a strong word, but is what we described to DeepSeek. After testing the idea we thought "divesification" was a better way to describe it.

DeepSeek's code can be a bit spaghetti. We opted to use it for the beginning because it works at lightning speed and allowed us to test several ideas quickly. As such, we then used Codex mainly to clean the code (removing unused functions, variables, inefficient code, etc.) and to create the app.

Note that even with the use of AI tools, we were still present in every stage, providing feedback, critiques, and forcing our ideas into our AI tools even if they disagreed.

Another note: Copilot is listed as a contributor in our repo. He did not do anything besides helping us with some GitHub struggles after one of us accidentally merged code that was like 5 commits behind into the main branch. He was unsuccesful. Claude also appears as a contributor, because the commits Claude Code made for us (Figure 1, Table 1 and a notebook clean-up) are co-authored by it.
