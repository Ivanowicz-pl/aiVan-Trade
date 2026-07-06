# AI Capital Arena - Codex Instructions

This repository is a paper-first autonomous AI capital experiment.

## Non-negotiable Safety Rules

- Do not implement live trading unless the user explicitly asks for a separate live-trading task.
- Do not add real broker/exchange API credentials.
- Do not store secrets in the repo.
- Do not let an LLM directly execute orders.
- Keep `RiskManager`, `PaperExecutor`, audit, and reconciliation deterministic.
- Any live-oriented code must default to disabled.
- If behavior is uncertain, prefer `no_trade`, `rejected`, or `blocked`.

## Current MVP

- Runtime: Python standard library.
- Server: `python -m apps.api.server`.
- Tests: `python -m unittest discover -s tests`.
- Dashboard: `http://127.0.0.1:8000`.
- Supported modes: `backtest`, `shadow`, `paper`.
- Live mode is intentionally blocked.

## Engineering Rules

- Keep domain models explicit and serializable.
- Every autonomous cycle must write audit events.
- Every execution order must have `client_order_id`.
- `TradeProposal` must be validated by `RiskManager` before execution.
- Paper and future live modes should share domain contracts; only the execution adapter should differ.
- Add tests for every risk-control change.

## Next Build Direction

1. Improve paper trading realism.
2. Add Strategy Book enforcement.
3. Add prompt registry and eval harness.
4. Add LLM Trader Agent behind schema validation.
5. Keep all LLM behavior paper/shadow-only until evals and docs say otherwise.

