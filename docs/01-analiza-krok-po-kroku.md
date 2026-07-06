# AI Capital Arena - analiza krok po kroku

## 1. Idea

AI Capital Arena to eksperyment z autonomicznymi agentami finansowymi. Agenci otrzymują najpierw portfel symulowany, a później potencjalnie realne `1000 zł`. Ich zadaniem jest obserwować rynek crypto spot, analizować dane, podejmować decyzje co `15 minut` i próbować pomnażać kapitał.

Projekt ma charakter badawczo-inżynieryjny. Nie jest poradą inwestycyjną i nie powinien być przedstawiany jako system gwarantujący zysk.

## 2. Hipoteza

Hipoteza główna:

> Zespół agentów, działający pod twardą warstwą ryzyka, może podejmować lepsze decyzje niż losowy lub impulsywny trading ręczny, szczególnie wtedy, gdy umie nie handlować.

Hipotezy pomocnicze:

- Agent może wykrywać krótkoterminowe anomalie: momentum, zmienność, zmianę wolumenu, spread.
- Agent researchowy może wykrywać informacje, które jeszcze nie zostały w pełni uwzględnione w cenie.
- Risk Manager może znacząco poprawić przeżywalność portfela przez blokowanie złych transakcji.
- Paper trading z tymi samymi limitami co live może odsłonić większość błędów systemowych przed użyciem realnych środków.

## 3. Rynek

V1 dotyczy crypto spot, ponieważ:

- rynek działa 24/7;
- istnieją oficjalne API do market data i zleceń;
- aktywa są płynne, szczególnie największe kryptowaluty;
- łatwo mierzyć wynik portfela;
- można zacząć od małego kapitału.

Zakres V1: `Top 20 crypto` według kapitalizacji lub dostępności/płynności na wybranym venue. Lista aktywów musi być zamrożona dla danego okresu testowego, aby wynik nie był zniekształcony ciągłym dobieraniem zwycięzców po fakcie.

## 4. Dlaczego Revolut X API

Domyślną platformą live jest Revolut X API, bo jest blisko założenia "osobny portfel dla AI" i zapewnia oficjalną ścieżkę integracji API. System nie może automatyzować UI aplikacji Revolut ani wykonywać działań przez klikanie interfejsu.

Jeśli Revolut X API, regulamin, dostępność konta lub ograniczenia par okażą się problemem, dokumentacja dopuszcza adapter alternatywny: Alpaca, Coinbase Advanced, Binance lub inny broker/giełda z oficjalnym API i możliwością kontrolowania uprawnień.

## 5. Agenci

### Market Scout

Zbiera dane rynkowe:

- cena;
- spread;
- wolumen;
- zmienność;
- momentum;
- ostatnie świece;
- odchylenie od średnich.

Wynikiem jest zestaw sygnałów rynkowych, nie decyzja o transakcji.

### Research Agent

Analizuje informacje z internetu:

- newsy;
- komunikaty giełd;
- informacje o awariach, hackach, listingach i delistingach;
- nastroje z publicznych forów i kanałów społecznościowych, jeśli zgodne z regulaminami źródeł;
- ostrzeżenia regulacyjne.

Nie może wykonywać transakcji. Jego zadaniem jest ocenić, czy istnieje informacyjny powód do działania albo blokady.

### Quant Agent

Liczy parametry:

- zmienność;
- drawdown;
- korelacje;
- trend;
- risk/reward;
- oczekiwany zakres ruchu;
- koszt spreadu i prowizji;
- wpływ transakcji na portfel.

### Trader Agent

Tworzy `TradeProposal`:

- `buy`;
- `sell`;
- `no_trade`.

Każda propozycja musi mieć tezę, dane wspierające, warunek wyjścia i poziom pewności. `No trade` jest pełnoprawnym wynikiem.

### Risk Manager

Risk Manager nie optymalizuje zysku. Jego rolą jest blokować decyzje, które naruszają konstytucję ryzyka. Musi działać deterministycznie tam, gdzie limity są liczbowe.

### Executor

Executor wykonuje wyłącznie zatwierdzone zlecenia. Nie generuje własnych tez i nie może omijać Risk Managera.

### Auditor

Auditor zapisuje:

- dane wejściowe;
- sygnały;
- propozycję;
- decyzję ryzyka;
- wykonanie;
- wynik;
- powód błędu lub blokady.

## 6. Przepływ decyzji

1. Scheduler uruchamia cykl co `15 minut`.
2. Market Scout pobiera i normalizuje dane rynkowe.
3. Research Agent pobiera i streszcza istotne informacje.
4. Quant Agent liczy parametry ryzyka i jakości okazji.
5. Trader Agent generuje maksymalnie jedną propozycję transakcji albo `no_trade`.
6. Risk Manager ocenia propozycję.
7. Executor wykonuje tylko zatwierdzone zlecenie.
8. Auditor zapisuje pełny ślad decyzji.

## 7. Metryki sukcesu

Metryki finansowe:

- total return;
- max drawdown;
- dzienny P/L;
- Sharpe ratio;
- profit factor;
- win rate;
- average win / average loss.

Metryki jakościowe:

- liczba decyzji `no_trade`;
- liczba decyzji zablokowanych przez Risk Managera;
- zgodność decyzji z konstytucją ryzyka;
- procent decyzji z kompletnym audytem;
- liczba awarii wykonania.

## 8. Warunek przejścia do live

Live trading z realnym `1000 zł` może zostać rozważony dopiero, gdy:

- paper trading działa minimum 30 dni;
- 100% decyzji ma zapis audytowy;
- system nie wykonał zlecenia bez zgody Risk Managera;
- kill switch został przetestowany;
- system umie zatrzymać trading po przekroczeniu limitu straty;
- błędy API nie powodują ponawiania zleceń bez kontroli;
- portfel nie przekroczył dopuszczalnego drawdownu w paper tradingu.

Po risk review ten warunek jest zaostrzony: przed live potrzebny jest jeszcze tryb `read_only_live`, test reconciliation z realnym venue, test timeoutu po wysłaniu zlecenia, alerty poza aplikacją i ręczna zgoda na aktywację uprawnień trade.

Pierwsze live nie powinno używać agresywnych limitów. Zalecany profil startowy to max `100 zł` na pozycję, max `50 zł` straty dziennej, max `250 zł` drawdownu, max `8` zleceń live dziennie i etapowy rollout aktywnej ekspozycji.

## 9. Produkcyjny wniosek

Największym ryzykiem nie jest błędna prognoza ceny, tylko błąd systemowy: duplikat zlecenia, złe saldo, stale data, częściowe wykonanie bez aktualizacji ekspozycji albo agent próbujący działać poza warstwą kontroli. Dlatego warstwa wykonania musi być bardziej konserwatywna niż warstwa analizy.
