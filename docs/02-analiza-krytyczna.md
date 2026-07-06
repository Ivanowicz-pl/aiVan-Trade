# AI Capital Arena - analiza krytyczna

Ten dokument celowo przyjmuje surowe podejście. Jego celem jest wyłapanie błędów zanim projekt dotknie realnych pieniędzy.

## 1. Największa iluzja: AI nie oznacza przewagi

Model językowy potrafi dobrze streszczać, klasyfikować i planować, ale to nie znaczy, że potrafi przewidywać rynek. Rynki finansowe są konkurencyjne, pełne profesjonalnych uczestników i algorytmów. Sam fakt, że agent czyta więcej informacji niż człowiek, nie daje automatycznie przewagi.

Błąd do uniknięcia: traktowanie przekonującego uzasadnienia agenta jako dowodu, że transakcja ma dodatnie EV.

## 2. Największe ryzyko: overtrading

Decyzja co `15 minut` oznacza 96 potencjalnych cykli dziennie. To może sprowokować agenta do nadmiernej aktywności. Przy małym kapitale spread, prowizje i błędy wejścia/wyjścia mogą zniszczyć wynik nawet wtedy, gdy część decyzji kierunkowych jest poprawna.

Zasada: `no_trade` musi być domyślnie akceptowalnym wynikiem.

## 3. Mały kapitał nie usuwa ryzyka systemowego

`1000 zł` ogranicza stratę nominalną, ale nie ogranicza ryzyka błędów:

- błędne zapętlenie zleceń;
- złożenie wielu zleceń zamiast jednego;
- pomylenie waluty bazowej i kwotowanej;
- złe zaokrąglenie ilości;
- wykonanie transakcji przy awarii market data;
- zakup aktywa o niskiej płynności.

Wniosek: najpierw symulator i paper trading z tym samym formatem zleceń.

## 4. Research może szkodzić

Informacje z internetu są opóźnione, zmanipulowane albo sprzeczne. Fora i social media często wzmacniają narracje już obecne w cenie. Agent może uznać popularny post za ważny sygnał, mimo że jest to szum.

Zasada: Research Agent nie może samodzielnie zwiększać rozmiaru pozycji. Może tylko wspierać, osłabiać albo blokować tezę.

## 5. Rynek crypto ma pułapki

Typowe problemy:

- gwałtowne luki płynności;
- duże spready na mniej płynnych parach;
- manipulacje ceną;
- nagłe newsy regulacyjne;
- awarie giełd;
- problemy z wypłatami;
- brak stabilności korelacji.

V1 obejmuje `Top 20 crypto`, ale to nadal nie znaczy, że wszystkie pary są równie bezpieczne.

## 6. Agresywne limity są naprawdę agresywne

Przy kapitale `1000 zł`:

- max pozycja `250 zł` to 25% portfela;
- max strata dzienna `150 zł` to 15% portfela;
- max drawdown `500 zł` to 50% portfela.

To jest eksperyment wysokiego ryzyka. Jeśli celem byłaby ochrona kapitału, limity powinny być niższe. W tym projekcie akceptujemy agresję, ale dokumentacja musi jasno mówić, że utrata znaczącej części portfela jest realna.

## 7. Autonomia nie może obejmować zasad autonomii

Agent nie może:

- zwiększać limitów;
- zmieniać częstotliwości decyzji;
- dopłacać środków;
- modyfikować kluczy API;
- wyłączać audytu;
- wyłączać kill switcha;
- zmieniać Risk Constitution.

Jeśli agent może zmienić reguły gry, eksperyment przestaje być kontrolowany.

## 8. Wynik finansowy może być przypadkiem

Po 30 dniach dodatni wynik nie musi oznaczać, że system działa. Może oznaczać szczęśliwy okres rynku. Ujemny wynik też nie zawsze oznacza, że system jest bezwartościowy, jeśli zachował dyscyplinę i ograniczył straty.

Ocena musi obejmować:

- jakość decyzji według danych dostępnych w momencie decyzji;
- zgodność z limitami;
- powtarzalność;
- drawdown;
- porównanie z benchmarkiem, np. buy-and-hold BTC/ETH lub portfelem równoważonym.

## 9. Najbardziej prawdopodobne scenariusze porażki

1. System handluje zbyt często i traci na kosztach.
2. Agent myli narrację z sygnałem.
3. Risk Manager jest zbyt miękki.
4. Brak audytu uniemożliwia naukę.
5. Błąd API powoduje złe zlecenie.
6. Zmienność rynku przekracza założenia.
7. Użytkownik ręcznie zmienia zasady po serii strat lub zysków.
8. System działa dobrze w paper tradingu, ale live wynik psuje slippage i spread.

## 10. Surowy wniosek

Największą wartością projektu nie jest szybki zysk. Największą wartością jest zbudowanie kontrolowanego laboratorium decyzji autonomicznych. Dopiero jeśli system potrafi przetrwać, wyjaśniać decyzje i konsekwentnie trzymać limity, można rozmawiać o realnym kapitale.

## 11. Dodatkowy wniosek po hardeningu

Pierwotna analiza zbyt słabo akcentowała ryzyko wykonania zleceń. W produkcyjnym systemie trzeba traktować `Executor`, `Reconciliation`, `Audit` i `Risk Manager` jako ważniejsze niż samą inteligencję agentów. Agent, który dobrze analizuje rynek, nadal może zniszczyć portfel, jeśli system dwa razy ponowi zlecenie po timeoutcie albo policzy ekspozycję na nieaktualnym saldzie.

Minimalne poprawki konieczne przed live:

- `client_order_id` dla każdego zlecenia;
- zakaz ślepego retry po timeoutcie;
- blokada stanu `unknown`;
- reconciliation sald i otwartych zleceń;
- etapowy rollout live;
- bezpieczniejszy profil limitów na pierwsze uruchomienie;
- izolacja agentów od sekretów i narzędzi wykonawczych;
- traktowanie treści z internetu jako niezaufanych danych.
