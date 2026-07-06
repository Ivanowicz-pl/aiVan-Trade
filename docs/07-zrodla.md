# AI Capital Arena - źródła i notatki

Źródła należy traktować jako materiał projektowy, nie jako gwarancję zgodności prawnej lub inwestycyjnej. Przed live tradingiem trzeba ponownie sprawdzić aktualne regulaminy, dostępność API i lokalne wymagania prawne.

## Revolut X

- Revolut X REST API  
  https://developer.revolut.com/docs/api/revolut-x-crypto-exchange  
  Notatka: oficjalna dokumentacja API dla Revolut X. Ważna dla przyszłego adaptera live, autoryzacji, endpointów i wykonywania zleceń. Dokumentacja wskazuje użycie kluczy Ed25519, co wzmacnia wymaganie bezpiecznego zarządzania sekretami.

- Revolut X public market data  
  https://developer.revolut.com/docs/x-api/public-market-data  
  Notatka: źródło do projektowania `MarketDataProvider`, listy par, cen, danych rynkowych i walidacji świeżości danych.

- Revolut X product page and risk context  
  https://www.revolut.com/revolut-x/  
  Notatka: materiał kontekstowy o produkcie. Przed wdrożeniem live trzeba sprawdzić aktualne ostrzeżenia i warunki korzystania.

## Ryzyko autonomicznego tradingu

- FIA - Best Practices for Automated Trading Risk Controls  
  https://www.fia.org/sites/default/files/2024-07/FIA_WP_AUTOMATED%20TRADING%20RISK%20CONTROLS_FINAL_0.pdf  
  Notatka: mocne źródło dla pre-trade controls, granicznych limitów, kontroli lokalnych i ochrony przed niezamierzoną aktywnością rynkową.

- Alpaca - Risks of Automated Trading Systems  
  https://alpaca.markets/learn/risks-automated-trading-systems  
  Notatka: praktyczne ostrzeżenie przed awariami, connectivity issues, errant orders, missing orders i duplicate orders.

- Bank of England / AI trading agents and kill switches  
  https://www.ft.com/content/61ccaf26-e0cf-41af-afc6-f5eb43e4e568  
  Notatka: źródło branżowe wskazujące potrzebę kill switchy i kontroli przy systemach AI działających na rynkach.

- ESMA  
  https://www.esma.europa.eu/  
  Notatka: europejski kontekst regulacyjny dla rynków finansowych, tradingu algorytmicznego i ryzyka inwestycyjnego. Przed live trzeba sprawdzić aktualne publikacje i wytyczne.

- Chicago Fed - How to Keep Markets Safe in the Era of High-Speed Trading  
  https://www.chicagofed.org/publications/chicago-fed-letter/2012/october-303  
  Notatka: opisuje znaczenie pre-trade risk checks i kontroli zanim zlecenie dotrze do rynku.

## Bezpieczeństwo agentów AI

- OWASP Top 10 for Large Language Model Applications  
  https://owasp.org/www-project-top-10-for-large-language-model-applications/  
  Notatka: ramy ryzyk dla aplikacji LLM, szczególnie nadmierna autonomia, nadmierne uprawnienia, prompt injection i podatności supply chain.

- OWASP Top 10 for Agentic Applications 2026 - omówienie Auth0  
  https://auth0.com/blog/owasp-top-10-agentic-applications-lessons/  
  Notatka: przydatne nazewnictwo ryzyk agentowych: goal hijack, tool misuse, identity and privilege abuse, insecure inter-agent communication.

## Alternatywne venue i paper trading

- Alpaca  
  https://alpaca.markets/  
  Notatka: popularne API brokerskie z paper tradingiem. Dobre jako alternatywa, jeśli Revolut X nie spełni wymagań technicznych lub regulaminowych.

- Coinbase Advanced / API  
  https://docs.cdp.coinbase.com/  
  Notatka: potencjalny alternatywny venue dla crypto z oficjalnym API.

- Binance API  
  https://developers.binance.com/  
  Notatka: szeroko używane API crypto, ale wymaga osobnej analizy dostępności, regulaminu, kraju i ryzyka.

## Źródła techniczne do dalszego etapu

- OpenAI Agents SDK  
  https://openai.github.io/openai-agents-python/  
  Notatka: kandydat do implementacji agentów, narzędzi, handoffów i guardrails.

- LangGraph  
  https://github.com/langchain-ai/langgraph  
  Notatka: kandydat do implementacji stanowego workflow agentów i kontrolowanego przepływu decyzji.

- LangChain Academy - LangGraph  
  https://academy.langchain.com/  
  Notatka: materiał edukacyjny do projektowania agentów i workflowów.

## Zasada aktualizacji źródeł

Przed przejściem do live tradingu trzeba ponownie sprawdzić:

- aktualne endpointy Revolut X API;
- typy zleceń i minimalne kwoty;
- limity rate limiting;
- wymagania podpisywania zapytań;
- regulamin użycia API;
- ryzyka i ostrzeżenia platformy;
- lokalne ograniczenia prawne;
- dostępność konta i par dla użytkownika;
- możliwość rozdzielenia uprawnień read-only i trade;
- zachowanie API przy timeoutach, partial fills i anulowaniach.

