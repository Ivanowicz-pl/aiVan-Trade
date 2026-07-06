# Implementacja kolejnych krokow

## Zakres

Ten etap zmienia projekt z jednorazowego demo w narzedzie do regularnych testow paper trading:

- dlugi run w interwale 15 minut;
- raport po runie;
- CSV provider do powtarzalnych backtestow;
- OHLCV CSV provider do testow na swiecach historycznych;
- multi-window evaluation;
- raport w API i dashboardzie;
- cooldown transakcji i egzekwowanie limitu straty dziennej w Risk Managerze.

## Decyzje

Domyslny live-like provider pozostaje read-only Coinbase. CSV provider sluzy do powtarzalnych testow, bo dane z Coinbase i CoinGecko sa snapshotami i nie tworza niezaleznych okien testowych.

Risk Manager zostal wzmocniony, bo sama liczba zlecen dziennie nie wystarcza do kontroli overtradingu. `cooldown_cycles_after_trade` wymusza przerwe po zatwierdzonej transakcji, a `daily_loss_limit_pln` blokuje kolejne zlecenia po spadku portfela wzgledem kapitalu startowego sesji.

## Nowe komendy

```powershell
python -m apps.worker.long_run --cycles 96 --interval-seconds 900 --market-data-provider coinbase
python -m apps.worker.long_run --cycles 5 --interval-seconds 0 --market-data-provider csv
python -m apps.worker.long_run --cycles 5 --interval-seconds 0 --market-data-provider ohlcv_csv
python -m apps.worker.multi_window --cycles 100 --seeds 11 22 33 44 55 --modes heuristic llm --market-data-provider simulated
```

Dashboard pobiera raport z `/api/report` i pokazuje metryki runu, obserwacje oraz fakt, ze live trading pozostaje zablokowany.

## Slabe strony

- CSV sample jest syntetyczny i sluzy tylko do testu kontraktu providera.
- OHLCV sample tez jest syntetyczny; produkcyjnie trzeba podpiac prawdziwy eksport historycznych swiec.
- Coinbase daje faktyczne dane rynkowe, ale nie historyczne serie OHLCV dla pelnego backtestu w tej wersji.
- `daily_loss_limit_pln` jest na razie limitem sesji, nie kalendarzowego dnia z resetem o konkretnej godzinie.
- Multi-window na providerach live nie jest statystycznie niezalezne.

## Nastepne poprawki produkcyjne

- dodac historyczny OHLCV provider z pelnym cache;
- dodac scheduler i watchdog procesu;
- dodac widok raportow w dashboardzie;
- dodac test integralnosci raportu z audit logiem;
- porownywac strategie nie tylko po zysku, ale po risk-adjusted return.
