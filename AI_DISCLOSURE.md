# AI disclosure

DeepSeek v4.1 Flash 1017, via OpencodeGo:

- Used for writing the code of the strategy.
- Suggested the momentum drawdown stop rule we used

Codex:

- Used for reviewing and simplifying the code
- Used for assisting with data analysis and final checks against the written report
- Creating the app

The idea for the strategy is entirely our credit. Several ideas were tested using DeepSeek to make the selection process much faster, and eventually the idea of an AQR style factor hedging strategy using momentum and low volatility tracking ETFS came up.

Hedging was a strong word, but is what we described to DeepSeek. After testing the idea we thought "divesification" was a better way to describe it.

DeepSeek's code can be a bit spaghetti. We opted to use it for the beginning because it works at lightning speed and allowed us to test several ideas quickly. As such, we then used Codex mainly to clean the code (removing unused functions, variables, inefficient code, etc.) and to create the app.

Note that even with the use of AI tools, we were still present in every stage, providing feedback, critiques, and forcing our ideas into our AI tools even if they disagreed.

Another note: Copilot is listed as a contributor in our repo. He did not do anything besides helping us with some GitHub struggles after one of us accidentally merged code that was like 5 commits behind into the main branch. He was unsuccesful.
