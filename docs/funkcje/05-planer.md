# Planer i dostępność (PLN)

**Cel:** to, co robią Motion i Reclaim, ale z Twoim grafikiem w centrum. Planer wie, kiedy pracujesz, kiedy śpisz po nocce i ile realnie masz siły. Zadania układa w wolnych oknach i przeplanowuje je, gdy coś się zmieni. Plan liczy kod, a AI tylko go tłumaczy.

Etapy: **4** = planer, **5** = wyjaśnienia AI.

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| PLN-01 | Silnik dostępności | doba − zmiany − sen po nocce − dojazd − wydarzenia − bufory = wolne okna | 4 |
| PLN-02 | Jakość czasu | okna oznaczone: pełna energia / po nocce / krótkie (< 30 min); zadania wymagające skupienia tylko w „pełnej energii” | 4 |
| PLN-03 | Blokowanie czasu ręczne | przeciągasz zadanie do kalendarza i powstaje blok | 4 |
| PLN-04 | Auto-planowanie | zadania z szacunkiem i terminem układane w wolne okna wg priorytetu, terminu, zależności i preferencji | 4 |
| PLN-05 | Przeplanowanie przy zmianach | zmiana grafiku, nowe spotkanie albo nieukończone zadanie przesuwa tylko to, czego dotyczy zmiana, a nie cały tydzień | 4 |
| PLN-06 | Bloki chronione | bloki skupienia, sen, rodzina; planer ich nie rusza | 4 |
| PLN-07 | Nawyki | „siłownia 3× w tygodniu, 1,5 h, w dni wolne lub przed dzienną zmianą”; planer sam szuka miejsca | 4 |
| PLN-08 | Smart Planning (karta z mockupu) | 1–3 propozycje dnia + „Apply” (przechodzi przez kolejkę zatwierdzeń) + „See details” | 4 |
| PLN-09 | Zaplanuj mi dzień / tydzień | jeden przycisk albo polecenie; podgląd przed zatwierdzeniem | 4 / 5 |
| PLN-10 | Ostrzeżenia | przeładowany dzień, zagrożony deadline, za mało snu przed nocką, „quick return” | 4 |
| PLN-11 | Wyjaśnienia | „dlaczego tutaj?” dla każdej propozycji (reguły + opis AI) | 4 / 5 |
| PLN-12 | Szukanie terminu spotkania | dla kalendarza: najlepsze okna z rankingiem (KAL-43) | 4 |
| PLN-13 | Tryb „ciężki tydzień” | po serii nocek planer sam zmniejsza ilość planowanej pracy własnej | 4 |

## Jak to działa w środku
- Najpierw heurystyka: szybka i przewidywalna. OR-Tools CP-SAT wchodzi dopiero, gdy heurystyka przestanie wystarczać (dużo zadań z zależnościami).
- Twarde ograniczenia (zmiana, sen, wydarzenia „zajęty”) nigdy nie są łamane. Preferencje (pora dnia, długość bloków) są miękkie i ważone.
- Każdy plan ma zapis: dane wejściowe, wynik, powód. Ten sam stan zawsze daje ten sam plan.

## Co ustawiasz sam
Godziny skupienia, ile godzin pracy własnej dziennie maksymalnie, preferowana pora (rano / wieczór), długość snu po nocce, bufory, dni bez planowania, agresywność przeplanowania (pytaj zawsze / małe zmiany sam), nawyki.

## Gotowe, gdy
- Planer w testach nigdy nie stawia bloku na zmianie, w oknie snu ani na wydarzeniu „zajęty”.
- Dodanie jednego spotkania przesuwa tylko kolidujące bloki.
- Każda propozycja ma czytelne uzasadnienie.
