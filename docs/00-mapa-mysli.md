# AI Capital Arena - mapa myśli

Cel dokumentu: uchwycić cały eksperyment w jednej strukturze. Projekt nie zakłada "pewnego zarabiania". Zakłada test, czy autonomiczne agenty, działające pod twardymi limitami, potrafią długoterminowo poprawić wynik portfela albo przynajmniej nie zniszczyć kapitału.

```mermaid
mindmap
  root((AI Capital Arena))
    Cel
      Test autonomii AI
      Pomnażanie portfela
      Paper trading przed live
      Realny kapitał: 1000 zł
    Rynek
      Crypto spot
      Top 20 aktywów
      Decyzja co 15 minut
      Revolut X API jako domyślny live venue
    Agenci
      Market Scout
        Ceny
        Wolumen
        Spread
        Momentum
      Research Agent
        Newsy
        Social signals
        Ryzyka narracyjne
      Quant Agent
        Zmienność
        Drawdown
        EV
        Korelacje
      Trader Agent
        Buy
        Sell
        No trade
        Teza transakcji
      Risk Manager
        Limity
        Blokady
        Kill switch
      Executor
        Paper execution
        Live API
        Brak decyzji własnych
      Auditor
        Log decyzji
        Dane wejściowe
        Wynik
        Post-mortem
    Zasady ryzyka
      Max pozycja 250 zł
      Max strata dzienna 150 zł
      Max drawdown 500 zł
      Zero lewara
      Zero futures
      Zero opcji
      Tylko spot
    System
      Scheduler 15 min
      Market data
      Decision engine
      Risk layer
      Execution adapter
      Audit log
      Dashboard
    Etapy
      Dokumentacja
      Symulator
      Backtest
      Paper trading
      Review
      Micro live
    Metryki
      Return
      Max drawdown
      Sharpe
      Win rate
      Profit factor
      Liczba no trade
      Decyzje zablokowane
    Ryzyka
      Utrata kapitału
      Overtrading
      Halucynacje
      Slippage
      Awaria API
      Błędny news
      Zmiana regulaminu
      Kradzież kluczy
```

## Główne obszary

1. **Eksperyment finansowy** - sprawdzamy zachowanie systemu, nie dowodzimy, że AI potrafi stale wygrywać z rynkiem.
2. **Autonomia ograniczona konstytucją ryzyka** - agenci mogą decydować o transakcjach, ale nie mogą zmieniać limitów, kluczy, dopłat ani zasad bezpieczeństwa.
3. **Paper first** - live trading jest dopiero etapem po zaliczeniu symulacji i paper tradingu.
4. **Audytowalność** - każda decyzja musi mieć zapis danych wejściowych, hipotezy, decyzji, wyniku i powodu ewentualnej blokady.
5. **No trade jako poprawna decyzja** - system nie może być premiowany za samą aktywność.

## Aktualizacja po risk review

Pierwotne limity `250 zł` na pozycję, `150 zł` straty dziennej i `500 zł` drawdownu są traktowane jako profil agresywny dla paper tradingu lub późniejszego opt-in. Pierwsze live uruchomienie powinno iść przez etapowy rollout: `50 zł`, `250 zł`, `500 zł`, a dopiero później pełny portfel `1000 zł` jako limit salda eksperymentu.

Do mapy systemu należy dodać trzy elementy jako obowiązkowe: `client_order_id`, `reconciliation` i stan zlecenia `unknown`, który blokuje dalszy handel do czasu wyjaśnienia.
