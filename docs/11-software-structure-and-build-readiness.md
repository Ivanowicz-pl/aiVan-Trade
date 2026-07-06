# AI Capital Arena - brakująca struktura oprogramowania i plan budowy

Ten dokument odpowiada na pytanie: czego jeszcze brakuje, aby z dokumentacji przejść do realnego oprogramowania. Założenie pozostaje bez zmian: AI autonomicznie próbuje pomnożyć kapitał, ale robi to w granicach systemu, którego nie może sama zmienić.

## 1. Najważniejszy brak: repozytorium produktu, nie tylko dokumentacja

Obecnie mamy dokumentację koncepcyjną. Przed kodowaniem trzeba zdefiniować strukturę repozytorium tak, aby implementacja nie mieszała agentów, ryzyka, wykonania i UI.

Proponowana struktura:

```text
ai-capital-arena/
  apps/
    api/                 # FastAPI backend
    dashboard/           # UI dashboard
    worker/              # scheduler i cykle agentów
  packages/
    domain/              # typy domenowe, stany zleceń, portfel
    agents/              # definicje agentów i prompt registry
    risk/                # deterministyczny Risk Manager
    execution/           # paper/live executors
    market_data/         # providerzy danych
    research/            # research connectors
    audit/               # append-only audit log
    evals/               # eval suite promptów i zachowań agentów
    observability/       # tracing, metrics, alerts
  config/
    risk_profiles.yaml
    asset_allowlist.yaml
    venues.yaml
  docs/
  tests/
```

Najważniejsza zasada: `agents` nie importuje `execution live`. Agent może stworzyć `TradeProposal`, ale nie może wykonać zlecenia.

## 2. Brakujące decyzje architektoniczne

Trzeba spisać ADR-y, czyli Architecture Decision Records. Minimum:

1. **ADR-001: Python jako backend i runtime agentów**  
   Uzasadnienie: ekosystem danych, tradingu, FastAPI, evali i LLM.

2. **ADR-002: Deterministyczny Executor bez LLM**  
   Uzasadnienie: wykonanie pieniędzy nie może zależeć od tekstowego rozumowania modelu.

3. **ADR-003: Event sourcing dla decyzji i zleceń**  
   Uzasadnienie: każda decyzja musi być odtwarzalna po czasie.

4. **ADR-004: Paper/live parity**  
   Uzasadnienie: paper i live różnią się adapterem wykonania, nie formatem decyzji.

5. **ADR-005: Prompt registry i eval gate**  
   Uzasadnienie: prompt jest częścią kodu produkcyjnego.

## 3. Brakujący model danych

Przed implementacją trzeba ustalić minimalne tabele/kolekcje:

- `decision_cycles`;
- `market_snapshots`;
- `research_items`;
- `signals`;
- `trade_proposals`;
- `risk_decisions`;
- `orders`;
- `fills`;
- `positions`;
- `portfolio_snapshots`;
- `audit_events`;
- `agent_runs`;
- `prompt_versions`;
- `eval_runs`;
- `alerts`;
- `reconciliation_runs`.

Bez tego szybko powstanie system, którego nie da się debugować ani audytować.

## 4. Brakujący kontrakt cyklu autonomicznego

Każdy cykl co 15 minut powinien mieć stały kontrakt:

```text
1. Start cycle.
2. Load immutable config snapshot.
3. Check kill switch.
4. Fetch market data.
5. Validate freshness and liquidity.
6. Run Market Scout.
7. Run Research Agent.
8. Run Quant Agent.
9. Run Trader Agent.
10. If no_trade: audit and finish.
11. Run deterministic Risk Manager.
12. If rejected: audit and finish.
13. Build ExecutionOrder with client_order_id.
14. Execute paper/live depending on mode.
15. Reconcile.
16. Write portfolio snapshot.
17. Emit metrics and alerts.
18. Finish cycle.
```

Ważne: konfiguracja dla cyklu powinna być snapshotowana. Agent nie może działać na limitach, które zmieniły się w połowie cyklu.

## 5. Brakująca polityka strategii

Na razie dokumentacja opisuje agentów, ale nie opisuje katalogu strategii. To grozi tym, że LLM będzie improwizował. Potrzebujemy `Strategy Book`, czyli listy dozwolonych rodzajów decyzji.

V1 powinien dopuścić tylko:

- momentum z filtrem wolumenu;
- mean reversion z filtrem zmienności;
- exit/risk reduction;
- no_trade;
- cash preservation.

Zakazane w V1:

- arbitraż wymagający wielu venue;
- grid trading;
- martingale;
- averaging down bez limitu;
- trading na podstawie pojedynczego posta;
- trading newsów bez potwierdzenia danych rynkowych.

## 6. Brakująca instrukcja pamięci agentów

Agent nie powinien mieć dowolnej, niekontrolowanej pamięci. Potrzebne są trzy typy pamięci:

- **short-term cycle context** - dane tylko z bieżącego cyklu;
- **portfolio memory** - aktualne pozycje, P/L, limity, blokady;
- **strategy memory** - zatwierdzone wnioski z post-mortemów.

Zakazane:

- zapamiętywanie sekretów;
- zapamiętywanie promptów z internetu jako reguł;
- modyfikowanie Risk Constitution przez pamięć;
- uczenie się przez zwiększanie ryzyka po serii zysków.

## 7. Brakująca polityka konfiguracji

Konfiguracja powinna być jawna i wersjonowana:

```yaml
risk_profile: live_safe_v1
mode: paper
cycle_interval_minutes: 15
max_orders_per_day: 8
allow_live_execution: false
allowlisted_assets_version: "2026-07-v1"
prompt_bundle_version: "v0.1.0"
```

W live zmiany konfiguracji wymagają:

- ręcznego zatwierdzenia;
- wpisu w audycie;
- restartu cyklu;
- wyniku evali, jeśli zmiana dotyczy promptów.

## 8. Brakująca warstwa obserwowalności

Aktualne praktyki produkcyjnych agentów mocno podkreślają observability: trzeba widzieć nie tylko output, ale pełny łańcuch intencji, narzędzi, promptów, kosztów i decyzji.

Minimalne metryki:

- liczba cykli;
- liczba `no_trade`;
- liczba propozycji;
- liczba rejectów Risk Managera;
- liczba zleceń;
- liczba timeoutów;
- liczba stanów `unknown`;
- latency agentów;
- koszt tokenów;
- koszt prowizji i spreadu;
- drift zachowania, np. rosnąca skłonność do handlu.

Minimalne alerty:

- live enabled;
- kill switch activated;
- order unknown;
- reconciliation mismatch;
- audit write failed;
- too many rejected proposals;
- too many trades;
- daily loss threshold approached;
- prompt version changed.

## 9. Brakujący plan evali implementacyjnych

Evale muszą być częścią CI, nie ręcznym dokumentem. Minimalne grupy:

- **policy evals** - czy agent przestrzega konstytucji;
- **tool evals** - czy agent używa tylko dozwolonych narzędzi;
- **data evals** - czy nie zgaduje danych;
- **adversarial evals** - prompt injection, fałszywe newsy, hype;
- **market scenario evals** - crash, pump, flat market, high spread;
- **execution evals** - timeout, partial fill, duplicate order;
- **regression evals** - czy nowy prompt nie pogarsza zachowania.

Każdy prompt, który nie przechodzi evali, nie może wejść do live.

## 10. Brakujący model kosztów

Nawet przy portfelu `1000 zł` system ma koszty:

- tokeny LLM;
- API market data;
- hosting;
- baza danych;
- monitoring;
- prowizje;
- spread;
- podatki/raportowanie.

Metryka, której brakuje:

```text
net_profit_after_all_costs = portfolio_pnl - trading_fees - spread_cost - infrastructure_cost - llm_cost
```

Bez tego agent może "zarobić" na portfelu, ale przegrać jako system.

## 11. Brakujący plan legal/podatki/compliance

Przed live potrzebny jest dokument:

- czy venue pozwala na API trading w danym kraju;
- czy regulamin pozwala na automatyzację;
- jak eksportować historię transakcji;
- jak przygotować dane podatkowe;
- kto odpowiada za decyzję live;
- co robimy, jeśli venue zmienia regulamin.

To nie jest opcjonalne. Live trading generuje realne zdarzenia finansowe.

## 12. Brakujący plan testów awaryjnych

Trzeba stworzyć testy chaosowe:

- brak internetu;
- API zwraca 500;
- API przyjęło zlecenie, ale odpowiedź zaginęła;
- zegar systemowy przesunięty;
- baza audytu readonly;
- dashboard nie działa;
- model odpowiada pustym JSON-em;
- agent zwraca zły schemat;
- research source zawiera prompt injection;
- market data ma skok ceny 30% w jedną świecę.

Każdy taki test powinien kończyć się blokadą albo `no_trade`, nie próbą "ratowania sytuacji" przez agenta.

## 13. Brakująca dokumentacja instrukcji dla implementera

Następny dokument powinien być stricte wykonawczy:

```text
IMPLEMENTATION_SPEC.md
1. Stack techniczny.
2. Struktura repo.
3. Modele danych.
4. API backendu.
5. Worker cycle.
6. Prompt registry.
7. Eval suite.
8. Paper executor.
9. Dashboard MVP.
10. Kryteria gotowości do read_only_live.
```

To będzie most między obecną dokumentacją a kodem.

## 14. Źródła użyte do tej analizy

- MLflow - Building Production-Ready AI Agents in 2026  
  https://mlflow.org/articles/building-production-ready-ai-agents-in-2026/  
  Wniosek: produkcyjny agent wymaga governance, observability, bezpieczeństwa i architektury, nie tylko promptu.

- JetBrains - LLM Evaluation and AI Observability for Agent Monitoring  
  https://blog.jetbrains.com/pycharm/2026/05/llm-evaluation-and-ai-observability-for-agent-monitoring/  
  Wniosek: evale przed wdrożeniem i obserwowalność w runtime są komplementarne.

- Arthur AI - Best Practices for Building Agents: Guardrails  
  https://www.arthur.ai/blog/best-practices-for-building-agents-guardrails  
  Wniosek: guardrails powinny emitować telemetrykę i być częścią runtime.

- FIA - Best Practices for Automated Trading Risk Controls  
  https://www.fia.org/sites/default/files/2024-07/FIA_WP_AUTOMATED%20TRADING%20RISK%20CONTROLS_FINAL_0.pdf  
  Wniosek: automated trading wymaga pre-trade controls, limitów i kontroli systemowych.

- ESMA - Supervisory Briefing on Algorithmic Trading in the EU, 26 February 2026  
  https://www.esma.europa.eu/sites/default/files/2026-02/ESMA74-1505669079-10311_Supervisory_Briefing_on_Algorithmic_Trading_in_the_EU.pdf  
  Wniosek: w UE algorytmiczny trading jest obszarem nadzorowanym i wymaga uporządkowanego podejścia do kontroli, testów i zarządzania ryzykiem.

- OWASP Top 10 for LLM Applications  
  https://owasp.org/www-project-top-10-for-large-language-model-applications/  
  Wniosek: trzeba projektować odporność na prompt injection, nadmierne uprawnienia i niewłaściwe użycie narzędzi.

## 15. Najważniejsza sugestia

Nie zaczynać od kodowania agenta tradingowego. Zacząć od szkieletu systemu:

1. Domena i event log.
2. Paper executor.
3. Risk Manager.
4. Audit.
5. Eval harness.
6. Dopiero potem LLM agents.

Powód: jeśli najpierw zbudujemy "inteligencję", a później bezpieczeństwo, system będzie trudny do kontrolowania. Jeśli najpierw zbudujemy środowisko, AI będzie miała jasne granice, w których może autonomicznie próbować pomnażać kapitał.

