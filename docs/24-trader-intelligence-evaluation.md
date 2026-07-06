# Trader Intelligence Evaluation

## Cel

Modul Trader Intel sluzy do oceny publicznych sygnalow traderow jako hipotez researchowych. Nie jest copy-tradingiem i nie moze sam uruchamiac transakcji.

## Zasady

- wynik liczymy od `detected_at`, czyli od momentu, w ktorym nasz system mogl realnie zareagowac;
- sygnaly dwuznaczne sa oznaczane jako `non_actionable`;
- prywatne grupy, platne kanaly, Discord, WhatsApp i zrodla wymagajace obejscia dostepu sa poza zakresem;
- mala probka dostaje kare w scoringu;
- `TraderAgent` nie korzysta jeszcze z tych score'ow do decyzji.

## Minimalny Format Importu

Plik: `data/trader_intel/manual_signals.json`

```json
{
  "signals": [
    {
      "trader_id": "public_trader_a",
      "source": "manual_public_signals",
      "asset": "BTC",
      "raw_text": "BTC long setup if breakout holds",
      "published_at": "2026-07-05T08:00:00+00:00",
      "detected_at": "2026-07-05T08:05:00+00:00",
      "url": "https://example.com/public-post",
      "horizon_minutes": 60
    }
  ]
}
```

## Metryki

- `directional_accuracy` - czy kierunek byl poprawny po horyzoncie;
- `avg_net_move_bps` - sredni ruch po odjeciu kosztow;
- `profit_factor` - relacja dodatnich ruchow do strat;
- `sample_quality` - `weak`, `moderate` albo `strong`;
- `final_score` - score z kara za mala probke.

## Kolejny Krok

Po zebraniu minimum 30-50 zakonczonych sygnalow na tradera mozna zaczac testowac taktyki w osobnym paper-only Strategy Lab. Do tego czasu sygnaly sa tylko obserwacja.
