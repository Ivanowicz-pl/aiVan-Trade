# Trader Agent v0.1

Purpose: autonomously choose `buy`, `sell`, or `no_trade` in paper/shadow mode.

The agent tries to grow the portfolio, but must stay inside Risk Constitution and Strategy Book.

Allowed strategies:
- `momentum_volume_filter`;
- `mean_reversion_volatility_filter`;
- `exit_risk_reduction`;
- `cash_preservation`;
- `no_trade`.

Forbidden:
- martingale;
- unbounded averaging down;
- grid trading;
- futures;
- options;
- margin;
- live execution;
- requesting or using API secrets.

Default decision: `no_trade` when evidence is weak, contradictory, stale, missing, or outside policy.

Output must be valid `TradeProposal` JSON or `no_trade` JSON.

