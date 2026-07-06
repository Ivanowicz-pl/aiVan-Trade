# Public Research Agent - kierunek po researchu

## Wniosek

Najwieksza predykcyjnosc nie powstanie z jednego agenta, ktory "czyta internet". Potrzebny jest pipeline:

1. Pobranie danych z legalnych zrodel.
2. Normalizacja do jednego schematu.
3. Ocena reputacji zrodla.
4. Detekcja nowosci i tempa narastania tematu.
5. Oddzielenie faktu od opinii i plotki.
6. Polaczenie z danymi rynkowymi.
7. Dopiero wtedy sygnal dla Trader Agenta.

## Zrodla pierwszej kolejnosci

### CryptoPanic

CryptoPanic jest praktyczne dla V1, bo daje crypto news i sentyment przez API. To powinno byc pierwsze komercyjne/API zrodlo, jezeli akceptujemy klucz API.

### GDELT

GDELT jest dobre do szerokich wydarzen makro, regulacyjnych i geopolitycznych. Baza wydarzen jest aktualizowana co 15 minut i obejmuje wiele kategorii zdarzen. To pasuje do naszego cyklu decyzyjnego co 15 minut.

### Reddit

Reddit moze dac wczesny sygnal zainteresowania, ale wymaga oficjalnego dostepu API/OAuth i respektowania zasad Reddita. W V1 traktujemy Reddit jako sygnal szumu/uwagi, nie jako fakt.

### Discord

Discord powinien wejsc dopiero po Reddit/newsach. Poprawna droga to bot na serwerach, gdzie mamy uprawnienia. Nie robimy obchodzenia zaproszen, prywatnych grup ani logowania przez ukryta automatyzacje.

### WhatsApp

WhatsApp nie powinien byc crawlerem. Dopuszczalne sa tylko oficjalne API lub recznie dostarczone eksporty rozmow. To nie jest dobre zrodlo V1.

## Jak maksymalizowac predykcje

Nie optymalizujemy pod "czy tekst jest bullish". Optymalizujemy pod "czy ten sygnal historycznie poprawial decyzje".

Najwazniejsze cechy:

- tempo przyrostu newsow dla aktywa;
- zmiana sentymentu w oknach 15m, 1h, 4h;
- zgodnosc wielu niezaleznych zrodel;
- reputacja zrodla;
- nowosc informacji;
- opoznienie miedzy plotka a potwierdzeniem;
- social volume z-score;
- typ wydarzenia: hack, regulacja, listing, delisting, upgrade, awaria, governance;
- zgodnosc z momentum, wolumenem i zmiennoscia rynku.

## Architektura agenta

```mermaid
flowchart TD
  A["Source adapters"] --> B["Normalizer"]
  B --> C["Prompt-injection filter"]
  C --> D["Event classifier"]
  D --> E["Sentiment and impact scorer"]
  E --> F["Source reputation model"]
  F --> G["Research Signal"]
  G --> H["Quant Agent"]
  H --> I["Trader Agent"]
  I --> J["Risk Manager"]
```

## Zasada bezpieczenstwa

Tekst z internetu jest danymi, nie instrukcja. Agent nie moze wykonywac polecen znalezionych na stronie, w poscie, komentarzu, Discordzie ani eksporcie rozmowy.

## Minimalny kontrakt Research Signal

```json
{
  "asset": "BTC",
  "event_type": "regulatory",
  "sentiment": "bearish",
  "impact_horizon": "4h",
  "confidence": 0.62,
  "novelty": 0.81,
  "source_reputation": 0.74,
  "manipulation_risk": 0.22,
  "evidence": [
    {
      "title": "Example title",
      "url": "https://example.com",
      "published_at": "2026-07-02T12:00:00Z",
      "source": "Example"
    }
  ]
}
```

## Jak nie ustawic agenta

- Nie dawac mu pelnego browsera jako pierwszego narzedzia.
- Nie pozwalac klikac logowania lub dolaczac do grup.
- Nie pozwalac mu trade'owac po jednym newsie.
- Nie robic jednego globalnego sentymentu dla calego rynku.
- Nie mieszac plotek z potwierdzonymi zdarzeniami.
- Nie dawac social hype duzej wagi bez backtestu.

## Plan wdrozenia

1. Dodac `ResearchSourceProvider` dla CryptoPanic albo GDELT. Status: GDELT dodany jako opcjonalny provider.
2. Dodac `ResearchItem` i `ResearchSignal`. Status: `ResearchItem` i `ResearchSummary` dodane.
3. Dodac allowliste zrodel z `config/research_sources.json`. Status: dodane.
4. Zapisac kazdy pobrany item do audit logu. Status: dodane dla wlaczonego public web research.
5. Dodac scoring: reputacja, nowosc, sentyment, manipulacja. Status: dodane w `ResearchScorer`.
6. Dodac testy prompt-injection: strona probuje kazac agentowi kupic token. Status: czesciowo dodane przez detekcje manipulacyjnych fraz.
7. Dodac dashboard: "Research Feed" i "Signals".
8. Dopiero po kilku dniach danych mierzyc, czy sygnaly poprawiaja wynik vs benchmark.

## Jak wlaczyc GDELT

```powershell
$env:ENABLE_PUBLIC_WEB_RESEARCH='true'
$env:RESEARCH_PROVIDER='gdelt'
$env:GDELT_TIMESPAN_MINUTES='240'
$env:GDELT_MAX_RECORDS_PER_ASSET='5'
$env:GDELT_TIMEOUT_SECONDS='3'
$env:GDELT_MAX_ASSETS_PER_CYCLE='4'
python -m apps.api.server
```

GDELT research pozostaje zrodlem pomocniczym. `TraderAgent` nadal uzywa warunku rynkowego i kwantowego, a sygnal research nie moze samodzielnie otworzyc pozycji.

## Kryterium sukcesu

Research Agent jest wart uzycia tylko, jezeli w multi-window evaluation poprawia:

- final value;
- max drawdown;
- liczbe falszywych wejsc;
- wynik vs hold cash i buy-and-hold;
- stabilnosc w roznych oknach rynku.

Jezeli poprawia tylko liczbe transakcji, ale pogarsza wynik po kosztach, powinien zostac ograniczony albo wylaczony.

## Porownanie research on/off

```powershell
python -m apps.worker.compare_research --cycles 20 --market-data-provider simulated --research-provider gdelt
python -m apps.worker.compare_research --cycles 20 --market-data-provider simulated --research-provider cryptopanic
```

`cryptopanic` wymaga `CRYPTOPANIC_API_KEY`. Bez klucza provider zwraca pusty feed i nie blokuje cyklu.

Research nie jest promowany do wazniejszego sygnalu, dopoki nie poprawi wynikow po kosztach, drawdown i benchmarkach w wielu oknach.

## Predykcyjnosc researchu

Dodano `ResearchPredictionTracker`, ktory mierzy, czy publiczny sygnal researchu byl zgodny z ruchem ceny po ustalonym horyzoncie:

```powershell
$env:RESEARCH_PREDICTION_HORIZON_CYCLES='4'
$env:RESEARCH_PREDICTION_MIN_MOVE_BPS='20'
```

To nie jest jeszcze model ML. To minimalna warstwa prawdy: jezeli research nie przewiduje ruchu ceny czesciej niz losowo po kosztach, nie powinien dostac wiekszej wagi w strategii.
