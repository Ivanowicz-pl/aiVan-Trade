# AI Capital Arena - benchmarki, test i kolejne kroki

## 1. Co wdrożono

Dodano benchmarki do silnika, dashboardu i porównywarki agentów:

- `hold_cash`;
- `buy_and_hold_btc`;
- `buy_and_hold_eth`;
- `equal_weight_top20`.

Benchmarki są liczone na tym samym symulowanym rynku co agent, więc raport pokazuje nie tylko, czy agent zarobił, ale też czy miał przewagę nad prostymi strategiami pasywnymi.

## 2. Wynik testu 10 cykli

Komenda:

```powershell
python -m apps.worker.compare_agents --cycles 10 --modes heuristic llm
```

Wynik:

- `heuristic`: `+22.43 zł`;
- `llm` bez klucza API: `0.00 zł`, same `no_trade`;
- `buy_and_hold_btc`: `+584.92 zł`;
- `buy_and_hold_eth`: `+488.14 zł`;
- `equal_weight_top20`: `-22.97 zł`.

## 3. Analiza

Heurystyka pokonała:

- gotówkę;
- koszyk Top 20.

Heurystyka przegrała z:

- buy-and-hold BTC;
- buy-and-hold ETH.

To jest bardzo ważny sygnał. Sam dodatni P/L nie wystarcza. Jeśli rynek BTC/ETH mocno rośnie, agent aktywny może wyglądać dobrze, ale nadal przegrywać z prostym trzymaniem aktywa.

## 4. Słabe strony obecnego testu

- Rynek jest nadal symulowany.
- Jeden seed i 10 cykli to za mało.
- LLM bez klucza API jest tylko fallbackiem `no_trade`, więc nie oceniamy jeszcze realnego LLM.
- Benchmark Top20 jest liczony na sztucznym koszyku, nie na realnym indeksie.
- Brakuje wielu seedów i statystyki wyników.

## 5. Co dobrze byłoby zmienić

### Najpilniejsze

Dodać multi-seed evaluation:

- uruchomić ten sam zestaw agentów na wielu seedach;
- liczyć medianę wyniku;
- liczyć najgorszy drawdown;
- liczyć ile razy agent wygrywa z benchmarkami;
- raportować nie tylko jeden przypadek.

### Następne

Dodać historyczny replay/backtest z CSV, bo symulator może premiować zachowania, które nie działają na realnych danych.

## 6. Kolejne kroki

1. Multi-seed benchmark runner.
2. Raport zwycięstw/przegranych względem każdego benchmarku.
3. Eksport raportu do JSON.
4. Historyczny CSV market data provider.
5. Dashboard z benchmark deltas.

## 7. Weryfikacja

- `python -m unittest discover -s tests` - 25 testów OK.
- `python -m packages.evals` - wszystkie evale OK.
- `python -m apps.worker.compare_agents --cycles 10 --modes heuristic llm` - raport działa i zawiera benchmarki.

