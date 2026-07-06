# AI Capital Arena - plan krok po kroku

## Faza 0: dokumentacja i decyzje

1. Utrzymać dokumentację w `/docs`.
2. Zamrozić założenia V1: crypto spot, Top 20, cykl 15 minut, paper first, Revolut X jako domyślny live adapter.
3. Spisać Risk Constitution jako dokument nadrzędny.
4. Zdefiniować kryteria przejścia z paper do live.
5. Przyjąć, że produkcyjne live używa bezpieczniejszego profilu limitów niż paper trading.

Kryterium ukończenia: dokumentacja jest kompletna i akceptuje ryzyko utraty znaczącej części portfela.

## Faza 1: fundament techniczny

1. Utworzyć backend z modułami domenowymi: market data, signals, proposals, risk, execution, audit.
2. Dodać bazę danych dla cykli decyzyjnych, propozycji, decyzji ryzyka, zleceń i audytu.
3. Zaimplementować scheduler co 15 minut.
4. Zaimplementować tryb `paper` jako domyślny.
5. Zablokować tryb `live` flagą konfiguracyjną.
6. Dodać stan zleceń, `client_order_id`, reconciliation i blokadę stanu `unknown`.
7. Dodać alerty operacyjne przed jakimkolwiek live adapterem.

Kryterium ukończenia: system może uruchomić cykl bez realnych zleceń i zapisać pełny audyt.

## Faza 2: dane i symulator

1. Zaimplementować `MarketDataProvider` dla danych rynkowych.
2. Zdefiniować listę Top 20 aktywów dla testu.
3. Dodać symulację spreadu i prowizji.
4. Dodać benchmark: buy-and-hold BTC, buy-and-hold ETH, równoważony koszyk Top 20, hold cash.
5. Dodać walidację brakujących i sprzecznych danych.
6. Dodać kontrolę stale data: jeśli dane są zbyt stare, cykl kończy się `no_trade`.
7. Dodać symulację timeoutów, częściowych wykonań i rozjazdu sald.

Kryterium ukończenia: paper trading liczy P/L, pozycje, drawdown i benchmark.

## Faza 3: agenci

1. Market Scout generuje sygnały techniczne.
2. Research Agent generuje krótkie streszczenia newsów i ostrzeżenia.
3. Quant Agent liczy parametry ryzyka.
4. Trader Agent generuje `TradeProposal` albo `no_trade`.
5. Auditor zapisuje pełną ścieżkę decyzji.
6. Narzędzia agentów działają na allowliście i nie zawierają narzędzia wykonania zlecenia.

Kryterium ukończenia: każdy cykl ma komplet: dane, sygnały, propozycję, decyzję ryzyka i audyt.

## Faza 4: Risk Manager

1. Zaimplementować limity z Risk Constitution.
2. Dodać blokady dla braku danych, błędnego P/L i aktywnego kill switcha.
3. Dodać testy przekroczenia pozycji, straty dziennej i drawdownu.
4. Dodać wymóg `approved` przed przekazaniem do Executora.
5. Dodać pre-trade checks: spread, slippage, liquidity, stale data, allowlista aktywów, max liczba zleceń dziennie.
6. Dodać circuit breakers: seria strat, zbyt wiele odrzuceń, zbyt wiele timeoutów, brak reconciliation.

Kryterium ukończenia: żadna propozycja nie może dojść do wykonania bez decyzji Risk Managera.

## Faza 5: dashboard

1. Pokazać wartość portfela.
2. Pokazać P/L dzienny i całkowity.
3. Pokazać otwarte pozycje.
4. Pokazać ostatnie decyzje.
5. Pokazać blokady Risk Managera.
6. Dodać stan kill switcha.
7. Dodać porównanie z benchmarkiem.
8. Dodać stan reconciliation, timeoutów, alertów i zleceń `unknown`.

Kryterium ukończenia: użytkownik może zrozumieć, co agent zrobił, dlaczego i czy lokalny stan zgadza się z venue.

## Faza 6: paper trading 30 dni

1. Uruchomić system w trybie paper.
2. Nie zmieniać limitów w trakcie testu, chyba że wykryto błąd bezpieczeństwa.
3. Co tydzień wykonać review decyzji.
4. Porównać wynik z benchmarkami.
5. Oznaczyć błędy agentów i błędy systemu osobno.
6. Wymusić testy awaryjne: timeout, partial fill, brak danych, aktywny kill switch.

Kryterium ukończenia: 30 dni działania bez naruszeń architektury bezpieczeństwa.

## Faza 7: przygotowanie live

1. Sprawdzić aktualne warunki Revolut X API i regulamin.
2. Utworzyć osobne konto/portfel tylko dla eksperymentu, jeśli platforma to umożliwia.
3. Wygenerować klucze API z minimalnymi uprawnieniami.
4. Najpierw użyć klucza tylko do odczytu, jeśli platforma pozwala rozdzielić uprawnienia.
5. Dopiero po testach reconciliation włączyć uprawnienie trade.
6. Przetestować live adapter na minimalnych kwotach lub w sandboxie, jeśli dostępny.
7. Przetestować timeout po wysłaniu zlecenia i upewnić się, że system nie tworzy duplikatu.
8. Włączyć live tylko ręcznym przełączeniem konfiguracji.

Kryterium ukończenia: live adapter nie wykonuje nic bez zatwierdzonego `RiskDecision`.

## Faza 8: realne 1000 zł

1. Wpłacić maksymalnie `1000 zł`, ale nie udostępniać od razu całości jako aktywnej ekspozycji.
2. Uruchomić live etapami: `50 zł`, potem `250 zł`, potem `500 zł`, dopiero później pełny portfel jako limit salda.
3. Uruchomić live z bezpieczniejszym profilem limitów, nie z profilem agresywnym.
4. Monitorować pierwsze 24 godziny szczególnie uważnie.
5. Zatrzymać system przy pierwszym naruszeniu audytu, limitów, reconciliation lub wykonania.
6. Po 7 i 30 dniach zrobić post-mortem.

Kryterium ukończenia: system działa bez naruszeń, nawet jeśli wynik finansowy jest ujemny.

## Faza 9: review produkcyjne

1. Porównać wynik z benchmarkami i z decyzją `hold cash`.
2. Sprawdzić wszystkie odrzucone i wykonane transakcje.
3. Ocenić koszty spreadu, slippage i fee.
4. Sprawdzić, czy agent nie nadużywa jednej narracji.
5. Zaktualizować Risk Constitution tylko ręcznie i z opisem powodu.

Kryterium ukończenia: dalsze zwiększenie ryzyka jest oparte na danych, nie na emocji po zysku lub stracie.

