# Briefing i proaktywność (BRF)

**Cel:** asystent sam mówi, co ważne, we właściwym momencie i bez spamu. To karta „Daily Briefing” i dymek „I've prepared your day…” z mockupu.

Etap: **5** (pełne), **1** (codzienne „Jutro: N 18–06”).

## Briefingi

| ID | Funkcja | Szczegóły |
|---|---|---|
| BRF-01 | Poranny briefing względem zmiany | przy dziennej X min przed wyjściem; po nocce po przebudzeniu; w dzień wolny o Twojej godzinie |
| BRF-02 | Zawartość z mockupu | powitanie, pierścień postępu dnia, liczniki: priorytety, spotkania, follow-upy, nowe wiadomości + zmiana i pogoda |
| BRF-03 | Podsumowanie dnia | co zrobione, co zostało, na co czekasz, co przesunąć na jutro |
| BRF-04 | Przegląd tygodnia | w wybrany dzień wolny: grafik na tydzień, terminy, obciążenie, propozycje |
| BRF-05 | Przed nocką | „za 3 h nocka: jedzenie, drzemka, wyjście 17:20” |
| BRF-06 | Kanały | panel, push, głos (odczyt), opcjonalnie e-mail |

Liczby w briefingu liczy kod. AI tylko układa z nich zdania, więc nie może pomylić liczby spotkań.

## Wykrywacze (proaktywność)

| ID | Wykrywa | Przykład |
|---|---|---|
| BRF-20 | zagrożony termin | „raport na czwartek, a do tego czasu masz tylko nocki” |
| BRF-21 | kolizja | „dentysta w piątek o 10 wypada w oknie snu po nocce” |
| BRF-22 | brak przygotowania | „spotkanie jutro, nie ma agendy ani notatek” |
| BRF-23 | nieodpowiedziana prośba | „Sarah czeka na odpowiedź od 3 dni” |
| BRF-24 | szansa | „jutro 3 h wolnego okna, a masz zadanie P1 na 2 h” |
| BRF-25 | zdrowie zmianowe | za mało snu przed nocką, „quick return”, 5. nocka z rzędu |
| BRF-26 | pogoda | deszcz/oblodzenie w czasie dojazdu na zmianę |
| BRF-27 | nieaktualne dane | „Outlook nie synchronizuje się od 6 h” |
| BRF-28 | urodziny i rocznice | z kontaktów |

## Kontrola szumu
- Limit powiadomień proaktywnych dziennie, deduplikacja, łączenie w jedno.
- Przy każdej podpowiedzi przyciski „nie pokazuj więcej takich” i „przypomnij później”.
- Cisza na zmianie i w oknie snu, a krytyczne przechodzą ([powiadomienia](12-powiadomienia.md)).

## Co ustawiasz sam
Pora i zawartość każdego briefingu, które wykrywacze są włączone, limit dzienny, kanały.

## Gotowe, gdy
Briefing przychodzi o właściwej porze dla każdego typu dnia (dzienna, nocka, wolne), a liczby w nim zgadzają się z danymi w 100% testów.
