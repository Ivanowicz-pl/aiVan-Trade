# AI Capital Arena - risk review i hardening produkcyjny

## 1. Najważniejsze znalezione ryzyka

### Krytyczne

1. **Ryzyko duplikatu zlecenia**  
   Timeout po wysłaniu zlecenia może oznaczać, że zlecenie zostało przyjęte, mimo że aplikacja nie dostała odpowiedzi. Ślepe retry może podwoić pozycję.

2. **Brak reconciliation jako bramki bezpieczeństwa**  
   Lokalny stan portfela może różnić się od venue przez częściowe wykonania, fee, anulowania albo błędy API. Bez uzgadniania system może liczyć ryzyko na fałszywych danych.

3. **Zbyt szybkie przejście do pełnego live**  
   `1000 zł` jest małą kwotą nominalnie, ale pełna autonomia od pierwszego dnia utrudnia wykrycie błędów wykonania.

4. **Nadmierne uprawnienia agentów**  
   Agent analizujący internet może zostać podatny na prompt injection, jeśli treści z zewnętrznych źródeł są traktowane jak instrukcje.

### Wysokie

1. **Overtrading przy cyklu 15 minut**  
   96 cykli dziennie wymaga limitu liczby zleceń, cooldownu i metryki `no_trade`.

2. **Agresywne limity live**  
   `250 zł` na pozycję i `500 zł` drawdownu to profile wysokiego ryzyka. Do pierwszego live należy użyć bezpieczniejszego profilu.

3. **Stale market data**  
   W crypto kilkadziesiąt sekund może wystarczyć, by sygnał przestał być aktualny. Propozycje muszą wygasać.

4. **Slippage i spread**  
   Paper trading bez realistycznych kosztów wykonania zawyży wynik.

### Średnie

1. **Zła interpretacja researchu**  
   Agent może brać popularną narrację za przewagę informacyjną.

2. **Brak benchmarku cash**  
   System musi być porównany nie tylko z BTC/ETH, ale też z decyzją trzymania gotówki.

3. **Brak testów podatkowo-księgowych**  
   Nawet mały live test tworzy historię transakcji, która może mieć konsekwencje podatkowe.

## 2. Produkcyjne zmiany obniżające ryzyko

### Execution safety

- Każde zlecenie ma `client_order_id`.
- `client_order_id` jest zapisany lokalnie przed wysłaniem do API.
- Retry po timeoutcie jest zakazane, dopóki system nie sprawdzi statusu zlecenia.
- Stan `unknown` blokuje nowe zlecenia na danym aktywie.
- Częściowe wykonania aktualizują ekspozycję natychmiast.

### Risk controls

- Pierwszy live używa profilu bezpiecznego: `100 zł` max pozycja, `50 zł` max strata dzienna, `250 zł` max drawdown.
- Profil agresywny pozostaje tylko dla paper tradingu albo późniejszego opt-in.
- Dodać limit dziennych zleceń live: `8`.
- Dodać cooldown po stracie: `60 minut`.
- Dodać max spread, max slippage i minimalną płynność.

### Agent security

- Agenci nie widzą sekretów.
- Agenci nie mają narzędzia `execute_order`.
- Zewnętrzne treści są oznaczane jako niezaufane.
- Polecenia znalezione w newsach, forach lub stronach są ignorowane jako instrukcje.
- Research Agent może tworzyć tylko streszczenia i sygnały, nie zlecenia.

### Operations

- Brak alertów oznacza brak live.
- Brak audytu oznacza brak live.
- Brak reconciliation oznacza brak live.
- Każde naruszenie Risk Constitution wymaga ręcznego post-mortem.

## 3. Nowe bramki rolloutowe

1. **Shadow mode** - agenci generują decyzje, ale nic nie trafia do Paper Executora.
2. **Paper mode** - decyzje są wykonywane w symulatorze z kosztami.
3. **Read-only live** - aplikacja czyta saldo i rynek z venue, ale nie ma uprawnień trade.
4. **Micro live** - max aktywna ekspozycja `50 zł` przez 7 dni.
5. **Limited live** - max aktywna ekspozycja `250 zł` przez 14 dni.
6. **Standard live** - max aktywna ekspozycja `500 zł`.
7. **Full experiment** - saldo portfela `1000 zł`, nadal bez pełnej ekspozycji w jednej pozycji.

## 4. Decyzje, które nadal wymagają ostrożności

- Wybór finalnego venue po sprawdzeniu aktualnego regulaminu i dostępności API.
- Ustalenie dokładnej listy Top 20 aktywów na dzień startu testu.
- Ustalenie limitów spreadu i slippage po analizie realnych danych z venue.
- Decyzja, czy Research Agent ma korzystać z social media, bo tam ryzyko manipulacji i prompt injection jest największe.

## 5. Wniosek produkcyjny

Projekt może być sensownym laboratorium autonomii finansowej, ale tylko jeśli traktuje wykonanie zleceń jak system krytyczny. Największe ryzyko nie leży w tym, że agent źle przewidzi cenę. Największe ryzyko leży w tym, że system złoży zlecenie dwa razy, policzy ryzyko na złych danych albo pozwoli agentowi ominąć warstwę kontroli.

