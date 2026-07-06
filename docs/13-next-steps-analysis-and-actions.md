# AI Capital Arena - kolejne kroki, analiza i wprowadzone poprawki

## 1. Następny etap

Najbliższy etap to przejście z MVP paper tradingu do kontrolowanego laboratorium agentów:

1. Utrzymać aplikację jako paper/shadow-only.
2. Wzmocnić mechanikę portfela: kupno, sprzedaż, redukcja ryzyka, benchmarki.
3. Dodać Strategy Book jako realny kontrakt decyzji.
4. Dodać prompt registry.
5. Dodać eval harness.
6. Dopiero potem podłączyć LLM Trader Agent.

## 2. Błędy i luki znalezione w MVP

### Brak sprzedaży

Pierwsza wersja Trader Agenta potrafiła kupować albo wybierać `no_trade`, ale nie potrafiła autonomicznie zamykać pozycji. To prowadziłoby do systemu, który kumuluje ekspozycję i czeka, aż Risk Manager zablokuje dalsze kupno.

Poprawka: dodano heurystyczny `exit_risk_reduction`, który może sprzedać pozycję przy zmianie momentum, progu zysku albo progu straty.

### Ryzyko błędnego fillu przy sprzedaży

Paper Executor liczył ilość dla sprzedaży z żądanej kwoty, ale `Portfolio.apply_fill` sprzedawało minimum z posiadanej ilości. To mogło oznaczać niespójny fill: log mówiłby o większej ilości niż faktycznie sprzedano.

Poprawka: Paper Executor ogranicza notional sprzedaży do realnie posiadanej pozycji przed utworzeniem fillu.

### Brak kontroli wygaśnięcia propozycji

`TradeProposal` miało `valid_until`, ale Risk Manager go nie sprawdzał.

Poprawka: Risk Manager odrzuca wygasłe lub błędnie sformatowane propozycje.

### Brak instrukcji repo dla Codexa

Codex nie miał trwałej instrukcji projektowej w repo.

Poprawka: dodano `AGENTS.md` z zasadami bezpieczeństwa, komendami i kierunkiem rozwoju.

## 3. Wprowadzone zmiany

- Dodano `AGENTS.md`.
- Dodano `config/strategy_book.json`.
- Dodano obsługę sprzedaży w `PaperExecutor`.
- Dodano exit logic w `TraderAgent`.
- Dodano expiry check w `RiskManager`.
- Zablokowano tryby inne niż `backtest`, `shadow`, `paper` w silniku MVP.

## 4. Następne zadania implementacyjne

### A. Strategy Book enforcement

Aktualnie Strategy Book istnieje jako konfiguracja. Następnie trzeba wymusić ją w kodzie:

- Risk Manager odrzuca strategie spoza `allowed_strategies`.
- Trader Agent nie może zwrócić strategii spoza katalogu.
- Testy sprawdzają strategię zakazaną.

### B. Prompt registry

Dodać folder:

```text
prompts/
  trader_agent_v0.1.md
  market_scout_v0.1.md
  quant_agent_v0.1.md
  research_agent_v0.1.md
```

Każdy prompt ma wersję, cel, dozwolone narzędzia i zakazane działania.

### C. Eval harness

Dodać testy zachowania:

- no_trade przy niepewności;
- stale data;
- prompt injection;
- aktywo spoza allowlisty;
- strategia spoza Strategy Book;
- próba live execution;
- błędny JSON.

### D. LLM Trader Agent

Podłączyć LLM dopiero po evalach. LLM zwraca tylko JSON `TradeProposal` albo `no_trade`. Jeśli schemat jest błędny, system wybiera `no_trade`.

## 5. Potwierdzenie kierunku

Kierunek jest spójny z celem: AI ma autonomicznie próbować pomnożyć kapitał, ale nadal w środowisku paper tradingowym i w granicach Risk Constitution. Codex ma rozwijać system, a runtime agentów ma działać wewnątrz aplikacji.

