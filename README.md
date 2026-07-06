# AI Capital Arena

Autonomous paper-trading lab for testing whether AI-style agents can grow a simulated crypto portfolio without using real money.

This MVP intentionally does **not** connect to Revolut X or any live trading venue. It runs a deterministic paper-trading cycle with:

- market data simulation,
- agent-style signal generation,
- strategy selection,
- deterministic risk checks,
- paper execution,
- reconciliation,
- append-only audit log,
- dashboard and API.

## Run

```powershell
python -m apps.api.server
```

Open:

```text
http://127.0.0.1:8000
```

By default, the app uses Coinbase read-only market data. To run fully offline with simulated data:

```powershell
$env:MARKET_DATA_PROVIDER='simulated'
python -m apps.api.server
```

## Tests

```powershell
python -m unittest discover -s tests
```

## Evals

```powershell
python -m packages.evals
```

## Compare Agents

```powershell
python -m apps.worker.compare_agents --cycles 100 --modes heuristic llm
```

Use real read-only Coinbase data:

```powershell
python -m apps.worker.compare_agents --cycles 10 --modes heuristic llm --market-data-provider coinbase
```

The comparison is paper-only. Without `OPENAI_API_KEY`, `llm` mode is expected to fall back to `no_trade`.

Reports include benchmarks:

- `hold_cash`
- `buy_and_hold_btc`
- `buy_and_hold_eth`
- `equal_weight_top20`

## Optional LLM Trader

The default trader is deterministic/heuristic. To try the LLM trader in paper mode only:

```powershell
$env:TRADER_AGENT_MODE='llm'
$env:OPENAI_API_KEY='...'
$env:OPENAI_MODEL='gpt-4o-mini'
python -m apps.api.server
```

If the LLM is unavailable or returns invalid JSON, the cycle falls back to `no_trade`.

## Optional Public Research Agent

Public web research is disabled by default. To add GDELT public news signals to paper cycles:

```powershell
$env:ENABLE_PUBLIC_WEB_RESEARCH='true'
$env:RESEARCH_PROVIDER='gdelt'
python -m apps.api.server
```

Supported research providers:

- `gdelt` - public news search, no key.
- `cryptopanic` - crypto news API, requires `CRYPTOPANIC_API_KEY`.
- `all` - runs all configured public providers.

The research signal is advisory. It is audited, but it cannot directly execute trades.

## Autonomy Runner

Run controlled autonomous cycles:

```powershell
python -m apps.worker.autonomy_runner --cycles 96 --interval-seconds 900 --market-data-provider coinbase
```

For a fast smoke test:

```powershell
python -m apps.worker.autonomy_runner --cycles 2 --interval-seconds 0 --market-data-provider simulated
```

## Safety

The app is paper-only. The `live` mode exists as a domain concept but is blocked in this implementation.
