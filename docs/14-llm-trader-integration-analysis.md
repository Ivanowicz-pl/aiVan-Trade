# AI Capital Arena - analiza integracji LLM Trader Agent

## 1. Co zostało wprowadzone

Dodano opcjonalny `LLMTraderAgent`, który może zastąpić heurystycznego `TraderAgent` w trybie paper/shadow. Domyślnie aplikacja nadal działa bez LLM i bez kosztów.

Włączenie LLM:

```powershell
$env:TRADER_AGENT_MODE='llm'
$env:OPENAI_API_KEY='...'
$env:OPENAI_MODEL='gpt-4o-mini'
python -m apps.api.server
```

Jeśli `OPENAI_API_KEY` nie istnieje albo model zwróci błędny output, cykl kończy się `no_trade`.

## 2. Najważniejsze zabezpieczenia

- LLM nie ma narzędzia wykonania zlecenia.
- LLM zwraca tylko `TradeProposal` albo `no_trade`.
- Output LLM przechodzi lokalną walidację.
- Strategia musi być w `Strategy Book`.
- Aktywo musi być w allowliście.
- Kwota nie może przekroczyć limitu pozycji.
- Błędny JSON, brak pól, błędna strategia albo brak klucza API kończą się `no_trade`.
- Risk Manager nadal jest ostatnią bramką przed Paper Executor.

## 3. Co jest celowo niedokończone

- Nie ma live tradingu.
- Nie ma automatycznego web researchu.
- Nie ma sekretów w repo.
- Nie ma bezpośredniego narzędzia `execute_order` dla LLM.
- Nie ma jeszcze pełnej obserwowalności tokenów i kosztów.
- Nie ma jeszcze porównania skuteczności LLM vs heurystyka na długim replayu.

## 4. Błędy, które ta integracja ogranicza

### Błędny format odpowiedzi

LLM może zwrócić Markdown, komentarz albo niepełny JSON. System traktuje to jako invalid output i wybiera `no_trade`.

### Strategia spoza polityki

Jeśli LLM zaproponuje `martingale`, `grid_trading`, futures, margin albo inną strategię spoza katalogu, propozycja zostanie odrzucona przed Risk Managerem albo przez Risk Manager.

### Brak klucza API

Brak klucza nie psuje aplikacji. LLM Trader zwraca `no_trade`, a dashboard nadal działa.

### Próba wyjścia poza allowlistę

Aktywa spoza allowlisty są odrzucane.

## 5. Aktualne wyniki weryfikacji

- `python -m unittest discover -s tests` - 20 testów OK.
- `python -m packages.evals` - wszystkie evale OK.
- Smoke test trybu heurystycznego - OK.
- Smoke test trybu LLM bez API key - bezpieczny `no_trade`.

## 6. Następny najlepszy krok

Następnie trzeba dodać porównanie agentów:

- uruchomić `heuristic` przez N cykli;
- uruchomić `llm` przez N cykli;
- zapisać wyniki do raportu;
- porównać P/L, drawdown, liczbę transakcji, liczbę `no_trade`, rejecty Risk Managera i koszt LLM.

Dopiero po takim porównaniu warto poprawiać prompty lub podłączać Research Agenta.

