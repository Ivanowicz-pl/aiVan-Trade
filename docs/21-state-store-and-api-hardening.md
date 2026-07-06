# State store i API hardening

## Co zmieniono

Dodano trwały `SQLiteStateStore`, który zapisuje:

- wyniki cykli decyzyjnych;
- stan portfela;
- decyzje Risk Managera;
- zlecenia;
- fille;
- research items.

Audit JSONL pozostaje append-only dziennikiem integralności. SQLite jest warstwą operacyjną do odtwarzania stanu i szybkich zapytań.

## Restart procesu

Serwer API uruchamia engine ze `STATE_DB_PATH`. Domyślnie:

```powershell
data/state.db
```

Po restarcie engine odtwarza ostatni stan portfela i ostatnie cykle z SQLite.

## API

Mutujące wykonanie cyklu zostało przeniesione na:

```text
POST /api/run?cycles=1&mode=paper
```

`GET /api/run` zwraca `405` i nie wykonuje transakcji paper.

Jeżeli ustawisz:

```powershell
$env:ADMIN_API_TOKEN='sekret'
```

to `POST /api/run` wymaga nagłówka:

```text
X-Admin-Token: sekret
```

Dashboard czyta token z `localStorage` pod kluczem:

```text
AI_CAPITAL_ADMIN_TOKEN
```

## Pozostałe ryzyka

- SQLite nie zastępuje jeszcze pełnego event sourcingu.
- Nie ma jeszcze scheduler/runner z pause/resume.
- Nie ma jeszcze UI do konfiguracji tokena.
- Nie ma jeszcze migracji schematu wersjonowanych jak w produkcyjnej aplikacji.

## Następny krok

Dodano `AutonomyRunner`:

- cykl co 15 minut;
- blokada równoległych runów;
- heartbeat;
- status w dashboardzie;
- zapis statusu runnera w SQLite.

Brakuje jeszcze pełnego `pause/resume/stop` jako komend kontrolnych.
