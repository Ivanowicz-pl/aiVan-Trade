# AI Capital Arena - faktyczne dane rynkowe read-only

## 1. Decyzja po analizie źródeł

Sprawdzono publiczne źródła danych:

- CoinGecko `/coins/markets`;
- Coinbase Exchange public ticker;
- Kraken public ticker;
- Binance public spot data.

Pierwsza implementacja użyła CoinGecko, bo daje ceny w PLN i dane Top20 w jednym zapytaniu. W praktycznym teście pojawił się jednak `HTTP 429 Too Many Requests`, więc dodano cache i bezpieczny fallback do `no_trade`.

Następnie dodano Coinbase jako domyślny provider read-only, bo publiczne tickery i publiczny kurs USD/PLN zadziałały stabilnie bez klucza API.

## 2. Co działa teraz

Program może działać na faktycznych danych z Coinbase:

- ceny z Coinbase Exchange public ticker;
- bid/ask z Coinbase;
- 24h open/high/low/volume z Coinbase stats;
- USD/PLN z publicznego Coinbase exchange-rates;
- paper trading bez realnych zleceń;
- Risk Manager nadal zatwierdza każdą propozycję;
- LLM nadal nie ma narzędzia wykonania zleceń.

Domyślny provider aplikacji: `coinbase`.

Tryb offline:

```powershell
$env:MARKET_DATA_PROVIDER='simulated'
python -m apps.api.server
```

Porównanie na realnych danych:

```powershell
python -m apps.worker.compare_agents --cycles 2 --modes heuristic --market-data-provider coinbase
```

## 3. Wynik testu

Po kalibracji zmienności dla realnego crypto agent wykonał paper transakcje na faktycznych danych Coinbase.

Wynik przykładowy:

- 2 cykle;
- 2 paper buy;
- aktywo: `XRP`;
- wynik: `-11.02 zł`;
- drawdown: `11.02 zł`;
- bez realnych pieniędzy.

To jest poprawny wynik testowy: system nie ma udawać zysku. Ma realistycznie pokazywać, kiedy strategia traci po kosztach.

## 4. Znalezione problemy

### CoinGecko rate limit

CoinGecko działał ręcznie, ale porównywarka trafiła w limit `429`. Dodano cache i bezpieczny `no_trade` przy braku danych.

### Zbyt konserwatywny filtr zmienności

Próg `250 bps` był dobry dla symulatora, ale zbyt niski dla realnego crypto. Agent nie handlował, bo realna 24h zmienność była traktowana jako `risk_off`.

Poprawka: dla `is_real_data=True` Quant Agent używa szerszego progu `900 bps`.

### Benchmarki przy krótkim oknie

Przy kilku cyklach ceny z cache mogą się nie zmienić, więc benchmarki są płaskie. To normalne. Sensowny test realnych danych wymaga dłuższego czasu albo historycznego replayu.

## 5. Słabe strony obecnej wersji

- Coinbase nie obsługuje wszystkich aktywów z pierwotnej Top20 allowlisty.
- Ceny są przeliczane przez USD/PLN, nie bezpośrednie pary PLN.
- Provider jest REST polling, nie WebSocket.
- Brakuje historycznych danych do replayu.
- Brakuje wielogodzinnego/dziennego testu ciągłego.
- Strategia heurystyczna jest bardzo prosta i może overtradować.

## 6. Następne kroki

1. Dodać multi-seed/multi-window evaluation.
2. Dodać tryb long-running paper run, np. cykl co 15 minut.
3. Dodać historyczny provider CSV.
4. Dodać raport dzienny.
5. Dodać koszt transakcyjny i benchmark deltas do dashboardu bardziej czytelnie.

## 7. Źródła

- CoinGecko `/coins/markets`: https://docs.coingecko.com/reference/coins-markets
- Coinbase Exchange API overview: https://docs.cdp.coinbase.com/exchange/introduction/welcome
- Coinbase product ticker: https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-ticker
- Kraken public ticker: https://docs.kraken.com/api-reference/market-data/get-ticker-information
- Binance spot API docs: https://developers.binance.com/docs/binance-spot-api-docs

