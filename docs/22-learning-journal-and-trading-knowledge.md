# Learning Journal i wiedza tradingowa

## Cel

System ma po kazdym cyklu zapisywac retrospekcje:

- co zrobil;
- czy trade zostal wykonany;
- czy Risk Manager go zablokowal;
- czy pozycja ma negatywny unrealized P/L;
- czy agent przegrywa z benchmarkami;
- jakie sugestie warto sprawdzic w kolejnych testach.

## Granica bezpieczenstwa

Learning Journal jest doradczy. Nie moze sam:

- zmieniac limitow ryzyka;
- zmieniac kluczy API;
- wlaczac live tradingu;
- zwiekszac pozycji;
- promowac strategii bez testow.

## Ksiazki i materialy tradingowe

Mozemy dodac warstwe `Trading Knowledge Base`, ale legalnie:

- Twoje notatki;
- legalnie licencjonowane fragmenty;
- public domain;
- krotkie cytaty w ramach limitow;
- wlasne streszczenia i reguly.

Nie nalezy wrzucac do repo pelnych chronionych prawem ksiazek, pirackich PDF-ow ani platnych kursow bez licencji.

## Jak to ma dzialac docelowo

1. Uzytkownik dodaje notatke markdown do `data/knowledge`.
2. System wyciaga reguly tradingowe.
3. Reguly trafiaja do `trading_knowledge_base.json` albo osobnego indeksu.
4. Trader Agent moze uzyc ich jako checklisty.
5. Zadna regola z ksiazki nie omija Risk Managera.

## Nastepny krok

Dodac ingestion plikow markdown z `data/knowledge` i test, ze wiedza jest tylko advisory.
