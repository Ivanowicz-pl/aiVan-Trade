# AI Capital Arena - architektura systemu

## 1. Zasada architektoniczna

System dzieli się na trzy warstwy:

- **warstwa agentów** - generuje sygnały, tezy i propozycje;
- **warstwa kontroli** - egzekwuje limity, waliduje propozycje, decyduje o dopuszczeniu do wykonania;
- **warstwa nadzoru operacyjnego** - monitoruje stan, alerty, reconciliation, audyt, kill switch i blokady awaryjne.

Agenci nie mogą bezpośrednio wysyłać zleceń do giełdy, widzieć sekretów API ani zmieniać zasad ryzyka. Wersja produkcyjna musi zakładać, że każdy agent może się pomylić, ulec prompt injection albo stworzyć przekonujące, ale błędne uzasadnienie.

## 2. Przepływ danych

```mermaid
flowchart LR
    S[Scheduler co 15 min] --> M[MarketDataProvider]
    S --> R[Research Sources]
    M --> MS[Market Scout]
    R --> RA[Research Agent]
    MS --> QA[Quant Agent]
    RA --> QA
    QA --> TA[Trader Agent]
    TA --> TP[TradeProposal]
    TP --> RM[Risk Manager]
    RM -->|approved| EX[Executor]
    RM -->|rejected| AU[Auditor]
    RM -->|requires_review| AU
    EX -->|paper/live result| REC[Reconciliation]
    REC --> AU
    AU --> DB[(Audit Store)]
    DB --> D[Dashboard]
    REC --> D
    OPS[Ops Monitor] --> D
    KS[External Kill Switch] --> RM
    KS --> EX
```

## 3. Minimalne moduły

### MarketDataProvider

Odpowiada za pobieranie:

- listy par;
- cen;
- spreadów;
- wolumenu;
- świec;
- statusu rynku;
- czasu ostatniej aktualizacji danych.

Dane starsze niż dopuszczalny próg muszą zakończyć cykl wynikiem `no_trade`. V1 powinien mieć implementację paper/sandbox oraz adapter live dla Revolut X API dopiero po przejściu testów.

### Signal

Standaryzowany wynik analizy agenta:

```json
{
  "agent": "Market Scout",
  "asset": "BTC",
  "signal_type": "momentum",
  "direction": "bullish",
  "strength": 0.62,
  "confidence": 0.55,
  "evidence": ["price_above_ma", "volume_increase"],
  "created_at": "2026-07-02T10:15:00Z"
}
```

### TradeProposal

Propozycja transakcji:

```json
{
  "proposal_id": "uuid",
  "asset": "BTC",
  "action": "buy",
  "quote_amount_pln": 100,
  "time_horizon": "intraday",
  "max_slippage_bps": 50,
  "valid_until": "2026-07-02T10:20:00Z",
  "thesis": "Momentum strengthened while spread remains acceptable.",
  "exit_rule": "Sell if price drops 2% or after 12 hours.",
  "confidence": 0.58,
  "created_at": "2026-07-02T10:15:00Z"
}
```

Dozwolone akcje: `buy`, `sell`, `no_trade`.

`TradeProposal` musi wygasać. Nie wolno wykonywać starej propozycji, jeśli cena, spread, płynność albo czas ważności zmieniły się poza limity.

### RiskDecision

Decyzja warstwy ryzyka:

```json
{
  "proposal_id": "uuid",
  "decision": "rejected",
  "reason": "Position size exceeds max_position_pln.",
  "checked_limits": ["max_position_pln", "daily_loss_limit_pln"],
  "created_at": "2026-07-02T10:15:02Z"
}
```

Dozwolone statusy: `approved`, `rejected`, `requires_review`.

### ExecutionOrder

Zlecenie przekazywane do symulatora albo adaptera live:

```json
{
  "order_id": "uuid",
  "proposal_id": "uuid",
  "client_order_id": "stable-idempotency-key",
  "venue": "paper",
  "asset": "BTC",
  "side": "buy",
  "order_type": "market",
  "quote_amount_pln": 100,
  "risk_decision": "approved"
}
```

Każde zlecenie musi mieć `client_order_id` i lokalny stan. Po timeoutcie nie wolno ślepo ponawiać zlecenia. System najpierw sprawdza status zlecenia, otwarte zlecenia i historię transakcji, a dopiero potem decyduje, czy wolno utworzyć nowe zlecenie.

### AuditEvent

Pełny zapis zdarzenia:

```json
{
  "event_id": "uuid",
  "cycle_id": "uuid",
  "event_type": "trade_rejected",
  "payload": {},
  "created_at": "2026-07-02T10:15:03Z"
}
```

Audyt musi być append-only. Agenci nie mogą usuwać ani nadpisywać historii decyzji.

### Reconciliation

Moduł uzgadniania stanu porównuje lokalny portfel z danymi venue:

- salda;
- otwarte zlecenia;
- częściowe wykonania;
- anulowania;
- fee;
- średnią cenę wykonania;
- P/L i ekspozycję.

Jeśli lokalny stan i venue się różnią, system przechodzi w blokadę do czasu ręcznego wyjaśnienia.

### PreTradeRiskChecks

Przed wykonaniem zlecenia muszą przejść kontrole:

- max wartość pojedynczego zlecenia;
- max ekspozycja na aktywo;
- max ekspozycja całkowita;
- max dzienna strata;
- max całkowity drawdown;
- max spread;
- max slippage;
- minimalna płynność;
- aktualność danych;
- zgodność aktywa z allowlistą;
- brak aktywnego kill switcha;
- brak zlecenia w stanie `unknown`.

## 4. Tryby pracy

### Backtest

Uruchamia strategię na danych historycznych. Służy do wykrywania błędów logiki, nie do potwierdzania przyszłego zysku.

### Shadow mode

Agenci generują decyzje, ale nic nie trafia do Paper Executora. To pierwszy tryb do testu promptów, researchu i logiki decyzyjnej.

### Paper trading

Używa aktualnych danych, ale nie wykonuje realnych zleceń. Musi stosować te same reguły formatów, audytu i limitów co live.

### Read-only live

System czyta dane z live venue i wykonuje reconciliation, ale nie ma uprawnień do handlu. Ten tryb jest obowiązkowy przed micro live.

### Live trading

Wykonuje zlecenia przez oficjalne API. Dostępny dopiero po przejściu kryteriów bezpieczeństwa i ręcznym przełączeniu konfiguracji.

## 5. Stan zlecenia

Minimalna maszyna stanów:

```mermaid
stateDiagram-v2
    [*] --> proposed
    proposed --> risk_rejected
    proposed --> risk_approved
    risk_approved --> submitted
    submitted --> acknowledged
    submitted --> unknown
    acknowledged --> partially_filled
    acknowledged --> filled
    acknowledged --> cancelled
    partially_filled --> filled
    partially_filled --> cancelled
    unknown --> reconciled
    unknown --> blocked
    filled --> reconciled
    cancelled --> reconciled
    risk_rejected --> [*]
    reconciled --> [*]
    blocked --> [*]
```

Stan `unknown` jest krytyczny. W tym stanie system nie może składać kolejnych zleceń na tym aktywie, dopóki reconciliation nie ustali, czy poprzednie zlecenie zostało wykonane.

## 6. Bezpieczeństwo

Minimalne zasady:

- klucze API tylko w zmiennych środowiskowych lub menedżerze sekretów;
- brak kluczy w repo;
- osobne uprawnienia dla market data i tradingu, jeśli platforma to umożliwia;
- brak automatycznych wpłat;
- brak wypłat z poziomu agenta;
- kill switch poza agentami;
- pełny audyt;
- blokada live, jeśli audyt jest niedostępny.

Dodatkowe zasady produkcyjne:

- agenci nie otrzymują sekretów ani bezpośredniego dostępu do Executora;
- treści z internetu są traktowane jako niezaufane dane, nie instrukcje;
- Research Agent nie może przekazać polecenia wykonania ukrytego w treści źródła;
- narzędzia agentów są allowlistowane;
- każdy moduł ma minimalne uprawnienia;
- wszystkie decyzje live generują alert;
- brak monitoringu oznacza brak live tradingu.

## 7. Dashboard

Dashboard powinien pokazywać:

- wartość portfela;
- dzienny i całkowity P/L;
- otwarte pozycje;
- ostatnie propozycje;
- decyzje Risk Managera;
- aktywny stan kill switcha;
- ranking agentów/sygnałów;
- wykres drawdownu;
- porównanie z benchmarkiem;
- rozjazd lokalnego stanu z venue;
- ostatni poprawny reconciliation;
- liczbę timeoutów API;
- aktywne blokady;
- alerty wymagające ręcznej decyzji.

