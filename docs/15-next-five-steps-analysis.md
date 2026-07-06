# AI Capital Arena - 5 następnych kroków, logika, słabe strony i zmiany

## 1. Pięć następnych kroków

### Krok 1: Porównywarka agentów

Logika: nie wiemy, czy LLM jest lepszy od heurystyki. Trzeba porównać `heuristic`, `llm` i później kolejne wersje promptów na tym samym rynku, seedzie i liczbie cykli.

Słaba strona: symulowany rynek nie dowodzi skuteczności na prawdziwych danych. Mimo to pozwala wykryć overtrading, brak `no_trade`, błędy Risk Managera i koszty.

Wdrożenie: dodano `apps.worker.compare_agents`.

### Krok 2: Raport metryk

Logika: samo P/L jest za płytkie. Potrzebujemy return, drawdown, liczbę tradeów, `no_trade`, rejecty, fee i pozycje końcowe.

Słaba strona: metryki mogą premiować przypadkowy rynek. Dlatego trzeba używać ich porównawczo i na wielu seedach.

Wdrożenie: dodano `packages.analysis.metrics`.

### Krok 3: Benchmarki buy-and-hold

Logika: agent nie jest dobry, jeśli przegrywa z prostym `hold cash`, BTC albo ETH.

Słaba strona: benchmarki na symulatorze są mniej wiarygodne niż na danych historycznych.

Status: następny podkrok, jeszcze nie wdrożony w pełni.

### Krok 4: Replay/backtest na danych historycznych

Logika: trzeba testować na danych, których agent nie generuje sam.

Słaba strona: backtest grozi overfittingiem i nie oddaje idealnie spreadu/slippage.

Status: następny większy etap.

### Krok 5: Koszt LLM i obserwowalność

Logika: LLM może poprawić decyzje, ale przegrać kosztowo. Trzeba liczyć koszt tokenów, latency i liczbę fallbacków.

Słaba strona: bez realnego klucza API część kosztów będzie tylko szacowana.

Status: po porównywarce agentów.

## 2. Co było warto zmienić teraz

Najbardziej opłacalna zmiana to porównywarka agentów, bo daje obiektywną odpowiedź na pytanie, czy kolejne wersje AI poprawiają wynik. Bez niej można poprawiać prompty na ślepo.

## 3. Wprowadzone zmiany

- Dodano `packages.analysis.metrics`.
- Dodano `apps.worker.compare_agents`.
- Dodano możliwość ustawienia `market_seed` w `ArenaEngine`.
- Dodano komendę do README.

## 4. Jak używać

```powershell
python -m apps.worker.compare_agents --cycles 100 --modes heuristic llm
```

Bez `OPENAI_API_KEY` tryb `llm` powinien wybierać `no_trade`, więc porównanie pokaże przede wszystkim, że fallback jest bezpieczny.

## 5. Najważniejszy wniosek

Teraz rozwój powinien być eksperymentalny, nie intuicyjny: każda zmiana agenta albo promptu powinna być porównana raportem. Jeśli nie poprawia metryk albo zwiększa drawdown/overtrading, nie powinna iść dalej.

