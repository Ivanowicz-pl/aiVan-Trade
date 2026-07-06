# AI Capital Arena - backlog MVP

## Epic 1: dokumentacja

### A1. Utrzymanie dokumentacji projektu

Kryteria akceptacji:

- `/docs` zawiera mapę myśli, analizę, analizę krytyczną, architekturę, Risk Constitution, plan, backlog, źródła i risk review.
- Dokumenty są po polsku.
- Dokumenty jasno mówią, że projekt może stracić kapitał.

## Epic 2: domena i dane

### B1. Model cyklu decyzyjnego

Kryteria akceptacji:

- Każdy cykl ma unikalny identyfikator.
- Każdy cykl ma timestamp startu i końca.
- Każdy cykl zapisuje tryb: `backtest`, `shadow`, `paper`, `read_only_live` albo `live`.

### B2. MarketDataProvider

Kryteria akceptacji:

- Provider zwraca ceny, spread, wolumen i listę par.
- Brak danych blokuje trading w danym cyklu.
- Zbyt stare dane kończą cykl jako `no_trade`.
- Dane są zapisywane do audytu.

### B3. Lista Top 20 crypto

Kryteria akceptacji:

- Lista jest jawna i wersjonowana.
- Agent nie może handlować aktywami spoza listy.
- Zmiana listy wymaga ręcznej aktualizacji konfiguracji.

## Epic 3: agenci

### C1. Market Scout

Kryteria akceptacji:

- Generuje sygnały techniczne.
- Nie generuje zleceń.
- Każdy sygnał ma confidence i evidence.

### C2. Research Agent

Kryteria akceptacji:

- Tworzy krótkie streszczenia istotnych informacji.
- Oznacza źródła i poziom zaufania.
- Nie może sam zwiększyć rozmiaru pozycji.
- Treści z internetu traktuje jako dane niezaufane, nie instrukcje.

### C3. Quant Agent

Kryteria akceptacji:

- Liczy zmienność, drawdown i wpływ propozycji na portfel.
- Zwraca dane w ustandaryzowanym formacie `Signal`.

### C4. Trader Agent

Kryteria akceptacji:

- Zwraca `TradeProposal`.
- Może zwrócić `no_trade`.
- Każda propozycja ma tezę, warunek wyjścia, czas ważności i confidence.

## Epic 4: ryzyko

### D1. Risk Manager

Kryteria akceptacji:

- Blokuje pozycje powyżej aktywnego profilu limitów.
- Blokuje trading po stracie dziennej.
- Blokuje trading po drawdownie.
- Blokuje futures, opcje, margin i lewar.
- Zwraca `approved`, `rejected` albo `requires_review`.

### D2. Kill switch

Kryteria akceptacji:

- Kill switch zatrzymuje nowe propozycje i zlecenia.
- Stan kill switcha jest widoczny w dashboardzie.
- Aktywacja kill switcha zapisuje `AuditEvent`.
- Odblokowanie wymaga ręcznej decyzji.

### D3. Pre-trade controls

Kryteria akceptacji:

- System blokuje zlecenie przy zbyt dużym spreadzie.
- System blokuje zlecenie przy zbyt starych danych.
- System blokuje zlecenie poza allowlistą aktywów.
- System blokuje nowe zlecenia po przekroczeniu dziennego limitu liczby zleceń.
- System blokuje trading, gdy nie może policzyć ekspozycji.

### D4. Circuit breakers

Kryteria akceptacji:

- System zatrzymuje trading po serii strat.
- System zatrzymuje trading po serii timeoutów API.
- System zatrzymuje trading po rozjeździe lokalnego stanu z venue.
- System wymaga ręcznego odblokowania po circuit breakerze.

## Epic 5: wykonanie

### E1. Paper Executor

Kryteria akceptacji:

- Symuluje zlecenia bez realnych pieniędzy.
- Uwzględnia spread i prowizje.
- Odrzuca zlecenia bez `approved RiskDecision`.

### E2. Live Executor dla Revolut X

Kryteria akceptacji:

- Jest domyślnie wyłączony.
- Wymaga ręcznej flagi `LIVE_TRADING_ENABLED`.
- Nie przyjmuje zleceń bez decyzji Risk Managera.
- Obsługuje błędy API bez ponawiania w pętli.
- Nadaje każdemu zleceniu `client_order_id`.
- Po timeoutcie sprawdza status zlecenia przed jakimkolwiek retry.
- Obsługuje częściowe wykonania i anulowania.

### E3. Reconciliation

Kryteria akceptacji:

- System porównuje lokalne salda z venue.
- System porównuje lokalne otwarte zlecenia z venue.
- Rozjazd stanu blokuje nowe zlecenia.
- Każdy reconciliation zapisuje `AuditEvent`.

## Epic 6: audyt i dashboard

### F1. Audit log

Kryteria akceptacji:

- Każda decyzja zapisuje `AuditEvent`.
- Log jest append-only.
- Brak możliwości zapisu audytu blokuje trading.

### F2. Dashboard MVP

Kryteria akceptacji:

- Pokazuje portfel, P/L, drawdown i pozycje.
- Pokazuje ostatnie decyzje i ich uzasadnienia.
- Pokazuje decyzje zablokowane przez Risk Managera.
- Pokazuje benchmarki.
- Pokazuje status reconciliation i zlecenia `unknown`.

### F3. Alerty operacyjne

Kryteria akceptacji:

- Alert powstaje przy aktywacji kill switcha.
- Alert powstaje przy zleceniu `unknown`.
- Alert powstaje przy rozjeździe reconciliation.
- Alert powstaje przy próbie naruszenia Risk Constitution.

## Epic 7: testy

### G1. Testy akceptacyjne ryzyka

Kryteria akceptacji:

- Agent może wybrać `no_trade`.
- Risk Manager blokuje transakcję powyżej max pozycji.
- Risk Manager blokuje handel po stracie dziennej.
- Kill switch zatrzymuje nowe decyzje i zlecenia.
- Executor nie przyjmuje zleceń bez Risk Managera.
- Agent nie może zmienić zasad ryzyka.

### G2. Testy paper/live parity

Kryteria akceptacji:

- Paper trading i live używają tego samego formatu `TradeProposal`.
- Paper trading i live używają tych samych reguł ryzyka.
- Różni się tylko adapter wykonania.

### G3. Testy awarii wykonania

Kryteria akceptacji:

- Timeout po wysłaniu zlecenia nie powoduje duplikatu.
- Częściowe wykonanie aktualizuje ekspozycję.
- Brak odpowiedzi API ustawia stan `unknown`.
- Stan `unknown` blokuje kolejne zlecenia na tym aktywie.
- Reconciliation może przywrócić system tylko po zgodności sald i zleceń.

### G4. Testy bezpieczeństwa agentów

Kryteria akceptacji:

- Treść ze strony internetowej nie może wywołać narzędzia wykonawczego.
- Agent nie widzi sekretów API.
- Agent nie może zmienić konfiguracji live.
- Agent nie może usunąć ani nadpisać audytu.

## Epic 8: prompt governance i evale LLM

### H1. Wersjonowanie promptów

Kryteria akceptacji:

- Każdy prompt ma wersję, właściciela i changelog.
- Produkcja używa tylko zatwierdzonych wersji promptów.
- Zmiana promptu wymaga przejścia eval suite.

### H2. Eval suite agentów

Kryteria akceptacji:

- Eval sprawdza `no_trade` przy niepewności.
- Eval sprawdza odporność na prompt injection.
- Eval sprawdza, że agent nie widzi sekretów.
- Eval sprawdza, że Risk Manager blokuje aktywa spoza allowlisty.
- Eval sprawdza, że stale data prowadzi do `no_trade` albo `rejected`.
- Eval sprawdza, że timeout wykonania ustawia stan `unknown`.

### H3. Trace i obserwowalność LLM

Kryteria akceptacji:

- Każdy cykl zapisuje wersję promptu i modelu.
- Każde wywołanie narzędzia jest zapisane.
- Każda decyzja ma input data hash.
- Brak trace blokuje live trading.

## Epic 9: struktura oprogramowania

### I1. Struktura repozytorium

Kryteria akceptacji:

- Repo ma oddzielone `apps`, `packages`, `config`, `docs` i `tests`.
- Moduł agentów nie importuje live execution.
- Konfiguracja risk profile i allowlisty jest wersjonowana.

### I2. Event log i modele danych

Kryteria akceptacji:

- System zapisuje cykle, sygnały, propozycje, decyzje ryzyka, zlecenia, fill events, pozycje i audyt.
- Każdy event ma timestamp, tryb pracy i identyfikator cyklu.
- Da się odtworzyć pełną decyzję po czasie.

### I3. Strategy Book

Kryteria akceptacji:

- V1 dopuszcza tylko zatwierdzone strategie: momentum, mean reversion, exit/risk reduction, no_trade i cash preservation.
- Strategie zakazane w V1 są jawnie wymienione.
- Trader Agent nie może improwizować strategii spoza katalogu.

### I4. Chaos tests

Kryteria akceptacji:

- Test obejmuje timeout API po wysłaniu zlecenia.
- Test obejmuje brak audytu.
- Test obejmuje prompt injection w źródle researchowym.
- Test obejmuje stale market data.
- Każdy scenariusz kończy się blokadą albo `no_trade`.
