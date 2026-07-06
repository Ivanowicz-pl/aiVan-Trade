# Autonomia i dostep do PC

## Cel

Projekt ma dojsc do systemu, ktory sam obserwuje rynek, zbiera dozwolone informacje, podejmuje decyzje, wykonuje paper trade, raportuje wynik i uczy sie na podstawie metryk. To nie oznacza nieograniczonego dostepu do calego komputera, kont, pieniedzy i prywatnych grup.

## Obecny stan

System ma autonomiczny rdzen paper trading:

- sam pobiera dane rynkowe;
- sam generuje sygnaly;
- sam proponuje decyzje;
- Risk Manager sam blokuje ryzykowne decyzje;
- Executor sam wykonuje tylko paper orders;
- Auditor zapisuje decyzje i wynik.

System nie ma jeszcze aktywnego agenta internetowego. `Research Agent` jest obecnie guardem, ktory jawnie zapisuje, ze zewnetrzny research jest wylaczony.

## Co dodano

Dodano `config/autonomy_policy.json`, czyli jawna konstytucje autonomii. Kazda zdolnosc ma status:

- `enabled` - moze dzialac autonomicznie;
- `planned` - zaplanowane, ale jeszcze nie aktywne;
- `disabled` - wymaga swiadomego wlaczenia i implementacji;
- `blocked` - niedozwolone w tym systemie.

Endpoint `/api/autonomy` pokazuje aktualny stan autonomii.

## Co moze byc autonomiczne

Bez dodatkowych zatwierdzen:

- publiczne dane rynkowe;
- paper trading;
- raportowanie;
- audyt;
- porownywanie strategii;
- przyszly publiczny web research z allowlista zrodel.

Po osobnym zatwierdzeniu i konfiguracji:

- czytanie wybranych folderow lokalnych;
- zapisywanie raportow w wybranych folderach;
- browser automation;
- Discord przez wlasnego bota na serwerach, gdzie masz uprawnienia;
- Reddit przez publiczne API;
- prywatne fora tylko przez legalny dostep uzytkownika i zgodnie z regulaminem.

## Czego system nie powinien robic

- sam probowac dostac sie do prywatnych grup;
- obchodzic logowan, zaproszen, paywalli lub zabezpieczen;
- czytac prywatnych wiadomosci bez jawnego zrodla i zgody;
- zarzadzac haslami lub kluczami API;
- uruchamiac realnych transakcji bez osobnej bramki produkcyjnej;
- instalowac ukrytego procesu startowego;
- wykonywac dowolnych polecen systemowych na podstawie promptu z internetu.

## Docelowy agent internetowy

Najpierw powinien powstac `Public Research Agent`:

1. Pobiera tylko z allowlisty zrodel.
2. Oddziela tekst z internetu od instrukcji systemowych.
3. Zwraca cytaty, link, timestamp i ocene wiarygodnosci.
4. Nie moze uruchamiac kodu.
5. Nie moze sam klikac logowania ani dolaczac do grup.
6. Jego sygnal nie moze samodzielnie wywolac transakcji; musi przejsc przez Quant, Trader i Risk Managera.

Pozniej mozna dodac `Social Research Agent`, ale tylko z adapterami per platforma i z jasnym statusem legalnego dostepu.

Szczegolowy blueprint zrodel i scoringu jest w `docs/20-public-research-agent-blueprint.md`.

## Produkcyjna zasada

Autonomia ma byc realna w petli decyzyjnej, ale ograniczona w uprawnieniach. Agent moze sam dzialac w piaskownicy i na jawnie przyznanych zrodlach. Nie powinien miec pelnego, nieodwracalnego dostepu do PC ani pieniedzy.
