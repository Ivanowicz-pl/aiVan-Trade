# AI Capital Arena - plan wdrozenia i krytyczna analiza

## 1. Aktualny etap

Projekt jest na etapie dzialajacego MVP paper trading. System ma:

- lokalny dashboard i API;
- tryby `backtest`, `shadow`, `paper`;
- zablokowany live trading;
- realne read-only market data przez Coinbase/CoinGecko oraz tryby CSV/symulacji;
- deterministyczny Risk Manager;
- PaperExecutor z reconciliation;
- SQLite state store;
- append-only audit log;
- autonomia runnera;
- prompt registry i podstawowy eval harness;
- public research agent jako opcjonalna warstwa doradcza;
- Research Prediction Tracker;
- Learning Journal po kazdym cyklu.

To nie jest jeszcze system produkcyjny do realnego kapitalu. Najblizszy cel to solidny, mierzalny paper trading, ktory moze udowodnic albo obalic hipoteze, ze agenci maja przewage po kosztach.

## 2. Definicja produkcji dla tego projektu

Produkcja nie oznacza od razu live tradingu. Sa trzy poziomy:

1. **Production paper** - dlugotrwaly paper trading na realnych danych, z audytem, metrykami, alertami, restart recovery i raportami.
2. **Read-only live readiness** - polaczenie z realnym kontem tylko do odczytu: saldo, pary, status venue, reconciliation symulowanych decyzji z realnymi ograniczeniami.
3. **Live trading readiness** - realne zlecenia, ale tylko po osobnym zadaniu, recznej zgodzie, testach i zmianie konfiguracji poza agentami.

Aktualnie wdrazamy poziom 1.

## 3. Plan wdrozenia A-Z

### Faza 1 - Production paper foundation

Cel: system ma dzialac autonomicznie przez wiele dni bez utraty stanu i bez niejawnych bledow.

Zadania:

- dodac health check API i widok stanu komponentow;
- dodac persistent runtime config snapshot dla kazdego cyklu;
- rozszerzyc raport o metryki kosztow: fees, slippage, spread impact, infrastructure placeholder;
- dodac sanity checks dla market data: stale timestamp, missing price, extreme jump, excessive spread;
- zapisac alerty do SQLite;
- dodac test restartu po cyklu z otwarta pozycja;
- dodac smoke command dla 24h paper run na przyspieszonym providerze.

Bramka:

- testy przechodza;
- kazdy cykl ma audit, portfolio snapshot, learning note i config snapshot;
- awaria danych rynkowych konczy sie `no_trade` albo `blocked`.

### Faza 2 - Data quality i market realism

Cel: decyzje nie moga bazowac na przypadkowych lub uszkodzonych danych.

Zadania:

- ujednolicic kontrakt `MarketDataProvider`;
- dodac `DataQualityReport` do cyklu;
- dodac OHLCV window dla momentum/volatility zamiast pojedynczego ticka;
- dodac model kosztow transakcyjnych per venue;
- dodac testy scenariuszy: flash crash, stale data, zero volume, spread spike;
- dodac dashboard dla data quality.

Bramka:

- Trader Agent nie dostaje sygnalu kupna, jezeli dane sa stale, niepelne albo zbyt drogie do wykonania.

### Faza 3 - Strategy Book enforcement

Cel: AI nie improwizuje strategii. Moze dzialac autonomicznie tylko wewnatrz zatwierdzonych schematow.

Zadania:

- rozszerzyc `strategy_book.json` o checklisty wejscia/wyjscia;
- dodac walidator strategii przed Risk Managerem;
- dodac `strategy_evidence_score`;
- dodac testy, ze pojedynczy news/post nie wystarcza do wejscia;
- dodac wersjonowanie Strategy Book.

Bramka:

- kazdy `buy` lub `sell` ma powiazanie z dozwolona strategia i minimalnym zestawem dowodow.

### Faza 4 - Knowledge Base i uczenie doradcze

Cel: system korzysta z legalnej wiedzy tradingowej jako checklist, nie jako automatycznej zmiany zasad.

Zadania:

- dodac folder `data/knowledge`;
- dodac parser notatek Markdown;
- wymagac metadanych: tytul, zrodlo, licencja/wlasnosc, ograniczenia;
- zamieniac notatki w advisory rules;
- laczyc reguly z Learning Journal;
- dodac test, ze Knowledge Base nie moze zmienic Risk Managera.

Bramka:

- Trader Agent moze cytowac checklisty z wiedzy, ale Risk Manager i limity pozostaja deterministyczne.

### Faza 5 - Research intelligence

Cel: research ma poprawiac decyzje tylko wtedy, gdy statystycznie wnosi wartosc.

Zadania:

- rozszerzyc publiczne zrodla: RSS, GDELT, CryptoPanic, oficjalne blogi/projekty, Reddit API jezeli legalnie dostepne;
- dodac scoring wiarygodnosci domen i autorow;
- dodac deduplikacje narracji;
- dodac prompt-injection stripping dla tresci z internetu;
- mierzyc korelacje researchu z ruchem ceny po kilku horyzontach;
- blokowac zrodla z negatywna skutecznoscia.

Bramka:

- research bez potwierdzenia market/quant nie otwiera pozycji;
- research ma mierzalna skutecznosc lub zostaje obnizony w scoringu.

### Faza 6 - LLM Trader hardening

Cel: LLM moze proponowac transakcje tylko przez scisly schemat i evale.

Zadania:

- dodac schema validation dla wszystkich odpowiedzi LLM;
- dodac adversarial evals: fake news, prompt injection, overconfidence, unknown asset;
- dodac prompt changelog;
- dodac metryki token/cost/latency;
- dodac fallback `no_trade` przy kazdej niepewnosci.

Bramka:

- LLM nie moze wykonac orderu;
- LLM nie moze ominac Risk Managera;
- LLM nie moze uzyc danych, ktorych nie dostal.

### Faza 7 - Observability i operacje

Cel: system ma byc diagnozowalny po fakcie i w trakcie pracy.

Zadania:

- dodac `HealthService`;
- dodac API `/api/health`;
- dodac alerty persistent;
- dodac log rotation dla audit;
- dodac dashboard health/data quality;
- dodac eksport raportu dziennego.

Bramka:

- uzytkownik widzi, czy system pracuje, czy dane sa swieze, czy runner zyje i czy wystapily blokady.

### Faza 8 - Gate do read-only live

Cel: przygotowac sie do realnego venue bez zlecen.

Zadania:

- sprawdzic regulamin i API venue;
- dodac read-only adapter tylko do salda/par/statusu;
- dodac reconciliation read-only;
- dodac reczny approval gate;
- dodac dokument podatkowo-eksportowy.

Bramka:

- brak mozliwosci skladania zlecen live;
- system potrafi porownac swoje zalozenia z rzeczywistymi ograniczeniami venue.

### Faza 9 - Warunkowy live adapter

Cel: ostatnia faza, osobne zadanie, domyslnie disabled.

Zadania:

- osobna zgoda uzytkownika;
- osobna konfiguracja poza repo;
- minimalne klucze API;
- kill switch poza agentami;
- limity pozycji, strat i dziennej liczby zlecen;
- start od minimalnego kapitalu;
- codzienny raport i reczne prawo zatrzymania.

Bramka:

- 30 dni production paper bez krytycznych naruszen;
- evale i testy zielone;
- legal/regulamin/podatki sprawdzone;
- live nadal nie jest narzedziem LLM.

## 4. Krytyczna analiza planu

### Luka 1 - wynik finansowy moze byc przypadkowy

Krypto ma wysoka wariancje. Nawet zyskowny miesiac moze nie oznaczac przewagi. Dlatego wymagane sa benchmarki, multi-window testing i raport po kosztach.

### Luka 2 - research moze wzmacniac szum

News i social media czesto opisuja ruch po fakcie. Research musi byc mierzony predykcyjnie, a nie uznaniowo.

### Luka 3 - Learning Journal moze tworzyc falszywe lekcje

Pojedynczy trade nie jest dowodem. Sugestie z dziennika sa tylko hipotezami. Promowanie reguly wymaga serii testow.

### Luka 4 - LLM moze brzmiec pewnie bez danych

Kazda odpowiedz LLM musi byc ograniczona do dostarczonych danych i walidowana schematem. Brak danych oznacza `no_trade`.

### Luka 5 - za szybkie przejscie do live

Najwieksze ryzyko produktu to przejscie do realnych pieniedzy zanim paper trading udowodni stabilnosc. Live jest oddzielna faza, nie naturalny efekt wlaczenia flagi.

### Luka 6 - koszt systemu moze zjesc maly kapital

Przy kapitalu 1000 zl koszty LLM, API, spread i prowizje maja duze znaczenie. Raport musi liczyc wynik po kosztach, nie tylko P/L portfela.

### Luka 7 - prywatne grupy i fora sa ryzykowne prawnie oraz jakosciowo

System moze korzystac tylko z legalnie dostepnych zrodel, oficjalnych API albo danych dostarczonych przez uzytkownika. Nie wolno obchodzic logowania, regulaminow ani prywatnosci.

## 5. Pierwsze wdrozenie po tym planie

Najlepszy nastepny krok to Faza 1: health/data quality foundation.

Zakres pierwszej implementacji:

- dodac `DataQualityReport` dla kazdego cyklu;
- blokowac trade przy krytycznych problemach danych;
- zapisac raport jakosci danych w wyniku cyklu;
- pokazac data quality w dashboardzie;
- dodac testy stale/missing/extreme/spread.

Powod: bez kontroli jakosci danych kazdy bardziej zaawansowany agent moze optymalizowac szum albo blad providera.
