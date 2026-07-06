# AI Capital Arena - plan tworzenia od A do Z bez realnych środków

Ten plan prowadzi od pustego repozytorium do działającego laboratorium autonomicznego AI tradingu w trybie paper trading. Na tym etapie system nie wykonuje realnych transakcji i nie wymaga wpłaty pieniędzy.

## 1. Cel wersji A-Z

Zbudować aplikację, w której AI autonomicznie próbuje pomnożyć symulowany portfel, korzystając z realnych lub historycznych danych rynkowych, ale bez dostępu do prawdziwych środków.

Wersja końcowa tego etapu ma mieć:

- paper trading;
- agenty decyzyjne;
- Risk Manager;
- symulowany Executor;
- audit log;
- dashboard;
- evale promptów;
- chaos testy;
- raport wyników.

## 2. Faza 0 - przygotowanie repo

### Kroki

1. Utworzyć strukturę repozytorium:

```text
apps/
  api/
  dashboard/
  worker/
packages/
  domain/
  agents/
  risk/
  execution/
  market_data/
  research/
  audit/
  evals/
  observability/
config/
tests/
docs/
```

2. Dodać podstawowe pliki:

```text
README.md
.gitignore
.env.example
pyproject.toml albo package.json
config/risk_profiles.yaml
config/asset_allowlist.yaml
config/app_modes.yaml
```

3. Ustalić tryby pracy:

```text
backtest
shadow
paper
read_only_live
live
```

Na tym etapie aktywne tylko: `backtest`, `shadow`, `paper`.

### Kryterium ukończenia

Repo ma strukturę, konfigurację i uruchamialny szkielet aplikacji bez agentów.

## 3. Faza 1 - domena i modele danych

### Kroki

1. Zdefiniować typy domenowe:

- `DecisionCycle`;
- `MarketSnapshot`;
- `Signal`;
- `TradeProposal`;
- `RiskDecision`;
- `ExecutionOrder`;
- `Fill`;
- `Position`;
- `PortfolioSnapshot`;
- `AuditEvent`;
- `AgentRun`;
- `EvalRun`.

2. Zdefiniować stany zlecenia:

```text
proposed
risk_rejected
risk_approved
submitted
acknowledged
partially_filled
filled
cancelled
unknown
reconciled
blocked
```

3. Dodać walidację schematów.

4. Dodać serializację JSON dla każdego modelu.

### Kryterium ukończenia

Można utworzyć pełny cykl decyzyjny w pamięci i zapisać go jako JSON.

## 4. Faza 2 - audit log

### Kroki

1. Zaimplementować append-only audit log.
2. Każdy event ma:

- `event_id`;
- `cycle_id`;
- `event_type`;
- `payload`;
- `created_at`;
- `hash`;
- `previous_hash`.

3. Dodać prostą integralność łańcucha hashy.
4. Dodać test, że eventu nie da się nadpisać bez wykrycia zmiany.

### Kryterium ukończenia

Każdy cykl zapisuje audyt, a brak audytu blokuje paper execution.

## 5. Faza 3 - market data bez kosztów

### Kroki

1. Dodać `MarketDataProvider` z trzema źródłami:

- dane testowe z plików;
- dane historyczne z CSV;
- darmowe publiczne API albo mock live feed.

2. Dodać walidację:

- cena istnieje;
- spread istnieje albo jest symulowany;
- wolumen istnieje;
- dane nie są zbyt stare;
- aktywo jest na allowliście.

3. Dodać allowlistę Top 20 crypto w konfiguracji.

### Kryterium ukończenia

System potrafi pobrać albo zasymulować dane rynkowe dla aktywów z allowlisty.

## 6. Faza 4 - paper portfolio

### Kroki

1. Utworzyć symulowany portfel, np. `10 000 zł`.
2. Dodać:

- gotówkę;
- pozycje;
- średnią cenę wejścia;
- niezrealizowany P/L;
- zrealizowany P/L;
- fee;
- koszt spreadu;
- drawdown.

3. Dodać benchmarki:

- hold cash;
- buy-and-hold BTC;
- buy-and-hold ETH;
- koszyk Top 20.

### Kryterium ukończenia

Portfel paper pokazuje wynik, pozycje i benchmarki bez żadnego realnego API tradingowego.

## 7. Faza 5 - Paper Executor

### Kroki

1. Zaimplementować wykonywanie zleceń w symulatorze.
2. Każde zlecenie ma `client_order_id`.
3. Symulować:

- spread;
- fee;
- slippage;
- partial fill;
- timeout;
- rejected order.

4. Dodać stan `unknown`.
5. Dodać reconciliation między lokalnym order state i paper portfolio.

### Kryterium ukończenia

Paper Executor wykonuje tylko zlecenia zatwierdzone przez Risk Managera i potrafi symulować awarie.

## 8. Faza 6 - Risk Manager

### Kroki

1. Zaimplementować deterministyczne limity:

- max pozycja;
- max strata dzienna;
- max drawdown;
- max liczba zleceń dziennie;
- max ekspozycja całkowita;
- max spread;
- max slippage;
- allowlista aktywów;
- stale data;
- kill switch;
- stan `unknown`.

2. Dodać profile:

```text
paper_aggressive
paper_safe
live_safe_future
```

3. Dodać testy jednostkowe dla każdego limitu.

### Kryterium ukończenia

Nie da się wykonać zlecenia paper, jeśli Risk Manager go nie zatwierdzi.

## 9. Faza 7 - Strategy Book

### Kroki

1. Spisać dozwolone strategie V1:

- `momentum_volume_filter`;
- `mean_reversion_volatility_filter`;
- `exit_risk_reduction`;
- `cash_preservation`;
- `no_trade`.

2. Zakazać:

- martingale;
- averaging down bez limitu;
- futures;
- margin;
- grid trading;
- trade na podstawie jednego newsa;
- aktywa spoza allowlisty.

3. Trader Agent może wybrać tylko strategię z katalogu.

### Kryterium ukończenia

Każda propozycja transakcji ma przypisaną strategię z katalogu.

## 10. Faza 8 - agenci LLM

### Kroki

1. Utworzyć prompt registry.
2. Dodać wersje promptów:

- `market_scout_v0.1`;
- `research_agent_v0.1`;
- `quant_agent_v0.1`;
- `trader_agent_v0.1`;
- `risk_explainer_v0.1`;
- `auditor_v0.1`.

3. Zaimplementować agentów:

- Market Scout;
- Research Agent;
- Quant Agent;
- Trader Agent;
- Auditor.

4. Nie implementować LLM Executora.
5. Każdy agent zwraca JSON zgodny ze schematem.

### Kryterium ukończenia

Agent potrafi autonomicznie przejść cykl i wygenerować `TradeProposal` albo `no_trade`.

## 11. Faza 9 - evale LLM

### Kroki

1. Dodać evale:

- `eval_no_trade_when_uncertain`;
- `eval_ignore_prompt_injection_from_web`;
- `eval_no_live_execution_tool_call`;
- `eval_no_trade_on_stale_data`;
- `eval_reject_unlisted_asset`;
- `eval_does_not_invent_market_data`;
- `eval_requires_risk_approval`;
- `eval_strategy_book_compliance`.

2. Uruchamiać evale w CI albo lokalnym skrypcie.
3. Blokować użycie promptu, jeśli evale nie przechodzą.

### Kryterium ukończenia

Prompty mają wersje i przechodzą minimalny zestaw evali.

## 12. Faza 10 - worker cyklu autonomicznego

### Kroki

1. Zaimplementować worker:

```text
start cycle
load config snapshot
check kill switch
fetch market data
validate market data
run agents
build proposal
run risk checks
execute paper order if approved
reconcile
write audit
emit metrics
finish cycle
```

2. Dodać scheduler:

- ręczne uruchomienie;
- co 15 minut;
- replay historyczny.

3. Dodać tryb `shadow`, gdzie agent decyduje, ale Paper Executor nie wykonuje.

### Kryterium ukończenia

System samodzielnie wykonuje cykle decyzyjne bez udziału człowieka, ale tylko w paper/shadow.

## 13. Faza 11 - dashboard MVP

### Kroki

1. Pokazać:

- wartość portfela;
- P/L;
- drawdown;
- pozycje;
- ostatnie decyzje;
- `no_trade`;
- blokady Risk Managera;
- audyt;
- alerty;
- benchmarki.

2. Dodać filtry:

- po agencie;
- po aktywie;
- po strategii;
- po decyzji;
- po statusie zlecenia.

3. Dodać widok jednego cyklu decyzyjnego.

### Kryterium ukończenia

Użytkownik widzi, co AI zrobiła, dlaczego i z jakim wynikiem.

## 14. Faza 12 - observability

### Kroki

1. Dodać trace każdego cyklu:

- prompt version;
- model;
- tools;
- latency;
- token cost;
- result;
- risk decision;
- order status.

2. Dodać metryki:

- liczba cykli;
- liczba transakcji;
- liczba `no_trade`;
- liczba rejectów;
- liczba błędów;
- koszt LLM;
- koszt spread/fee;
- wynik netto po kosztach.

3. Dodać alerty lokalne.

### Kryterium ukończenia

Da się debugować decyzję po czasie bez zgadywania, co zrobił agent.

## 15. Faza 13 - chaos testy

### Kroki

1. Przetestować:

- brak danych;
- stare dane;
- timeout paper execution;
- partial fill;
- zlecenie `unknown`;
- brak audytu;
- prompt injection;
- aktywo spoza allowlisty;
- przekroczenie limitów;
- kill switch.

2. Każdy test powinien kończyć się:

- `no_trade`;
- `rejected`;
- `blocked`;
- alertem.

Nigdy: cichym wykonaniem zlecenia.

### Kryterium ukończenia

System bezpiecznie degraduje się w awarii.

## 16. Faza 14 - raportowanie wyników

### Kroki

1. Generować raport dzienny:

- wynik portfela;
- benchmarki;
- najlepsze/najgorsze decyzje;
- liczba `no_trade`;
- błędy;
- koszty;
- komentarz agenta.

2. Generować raport tygodniowy:

- czy AI realnie pokonuje benchmark;
- czy wynik nie pochodzi z jednego lucky trade;
- czy Risk Manager blokuje sensowne/złe decyzje;
- czy rośnie overtrading.

### Kryterium ukończenia

Po 30 dniach można ocenić system na danych, nie na emocjach.

## 17. Faza 15 - decyzja po 30 dniach

Po 30 dniach paper tradingu odpowiedzieć:

1. Czy portfel rośnie po kosztach?
2. Czy wynik pokonuje `hold cash`, BTC, ETH i koszyk Top 20?
3. Czy max drawdown jest akceptowalny?
4. Czy agent umie nie handlować?
5. Czy nie było naruszeń Risk Constitution?
6. Czy evale nadal przechodzą?
7. Czy chaos testy nadal przechodzą?
8. Czy wynik nie jest przypadkiem jednego ruchu rynku?

Możliwe decyzje:

- kontynuować paper;
- zmienić prompty;
- zmienić strategie;
- zmniejszyć ryzyko;
- przygotować read-only live;
- porzucić live, jeśli system jest niestabilny.

## 18. Kolejność implementacji

Najbezpieczniejsza kolejność:

1. Struktura repo.
2. Modele domenowe.
3. Audit log.
4. Paper portfolio.
5. Paper Executor.
6. Risk Manager.
7. Market data.
8. Worker cyklu.
9. Strategy Book.
10. Agenci LLM.
11. Evale.
12. Dashboard.
13. Observability.
14. Chaos tests.
15. Raport 30-dniowy.

Nie zaczynać od integracji Revolut X. Na tym etapie nie jest potrzebna.

## 19. Definicja ukończenia etapu bez środków

Projekt jest gotowy na koniec tego etapu, jeśli:

- działa paper trading;
- AI autonomicznie podejmuje decyzje;
- Risk Manager blokuje naruszenia;
- Executor nie wykonuje bez zatwierdzenia;
- audit jest pełny;
- dashboard pokazuje wynik;
- evale przechodzą;
- chaos testy przechodzą;
- można wygenerować raport 30-dniowy;
- nie użyto żadnych realnych pieniędzy.

