# Zadania i projekty (ZAD)

**Cel:** wszystko, co ma Todoist, i więcej. Zadania znają Twój grafik, kalendarz, maile i spotkania. Todoist jest podłączony dwukierunkowo przez okres przejściowy albo na stałe, jeśli wolisz.

Etapy: **4** = zadania + Todoist + planer, **5** = AI, **6** = poczta, **7** = spotkania i notatki.

## Dodawanie i organizacja

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-01 | Szybkie dodawanie tekstem | „jutro 9 zadzwoń do Tomka p1 #Dom @telefon 15min” rozpoznaje termin, priorytet, projekt, etykietę i czas; PL i EN | 4 |
| ZAD-02 | Skrzynka (Inbox) | wszystko, czego jeszcze nie przypisałeś; przegląd i porządkowanie | 4 |
| ZAD-03 | Projekty, podprojekty, sekcje | dowolna głębokość, kolory, ikony, archiwizacja | 4 |
| ZAD-04 | Podzadania i checklisty | wielopoziomowe podzadania, szybkie checklisty w zadaniu | 4 |
| ZAD-05 | Etykiety | dowolne (`@telefon`, `@komputer`, `@sklep`, `@po-nocce`), z kolorami | 4 |
| ZAD-06 | Priorytety | P1–P4 (jak Todoist) + opcjonalnie wpływ, wysiłek, ryzyko | 4 |
| ZAD-07 | Termin i deadline osobno | „kiedy chcę to zrobić” vs „ostateczny termin”; godzina; czas trwania i szacunek | 4 |
| ZAD-08 | Powtarzanie | „co 2 tygodnie w pon”, „ostatniego dnia miesiąca”, „3 dni po ukończeniu”, „co roku 14.02” | 4 |
| ZAD-09 | **Powtarzanie wg grafiku** | „w każdy wolny dzień”, „dzień po nockach”, „przed każdą nocką: przygotuj jedzenie” | 4 |
| ZAD-10 | Zależności | „blokuje / zablokowane przez”; zablokowane zadania nie trafiają do planu | 4 |
| ZAD-11 | Szablony | projekty i listy z szablonu (np. „przed urlopem”, „przeprowadzka”), z przesunięciem terminów | 4 |
| ZAD-12 | Listy (np. zakupy) | lista z odhaczaniem, bez terminów, z kategoriami sklepu | 4 |

## Widoki i praca z zadaniami

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-20 | Dziś / Nadchodzące | z uwzględnieniem zmiany: na dzień z nocką pokazuje tylko to, co realne | 4 |
| ZAD-21 | Lista, tablica (kanban), kalendarz | każdy projekt w wybranym widoku; przeciąganie między kolumnami | 4 |
| ZAD-22 | Filtry jak w Todoist | zapisane zapytania, np. `dziś & p1`, `@telefon & !zablokowane`, `#Praca & 7 dni` | 4 |
| ZAD-23 | Statusy | do zrobienia / w toku / zablokowane / zrobione (+ opcjonalnie „do weryfikacji” dla ważnych) | 4 |
| ZAD-24 | Komentarze i załączniki | notatki, pliki, linki do maili, wydarzeń, osób | 4 / 7 |
| ZAD-25 | Edycja zbiorcza | zaznacz kilka → przenieś, zmień termin, priorytet, etykietę | 4 |
| ZAD-26 | Przenieś zaległe | „przenieś wszystkie zaległe na najbliższy wolny dzień” jednym kliknięciem | 4 |
| ZAD-27 | Archiwum, kosz, historia | ukończone z datą; kosz 30 dni; historia zmian z „Cofnij” | 4 |
| ZAD-28 | Statystyki | ukończone dziennie i tygodniowo, cele, passa (jak Todoist Karma), czas szacowany vs faktyczny | 4 |
| ZAD-29 | Nawyki | np. „siłownia 3× w tygodniu”; śledzenie serii, planer szuka miejsca w wolne dni | 4 |

## Przypomnienia i kontekst

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-30 | Przypomnienia | o godzinie, X przed terminem, wielokrotne; push i panel; z ciszą na zmianie i we śnie | 4 |
| ZAD-31 | Zadania z maili | asystent proponuje zadanie z maila (z cytatem); dodaje je dopiero po Twoim zatwierdzeniu | 6 |
| ZAD-32 | Zadania ze spotkań | „action items” po spotkaniu jako propozycje | 7 |
| ZAD-33 | Zadania czatem i głosem | „przypomnij mi w sobotę kupić prezent dla mamy” | 5 |
| ZAD-34 | Blok czasu w kalendarzu | przeciągnij zadanie do kalendarza albo pozwól planerowi je ułożyć ([planer](05-planer.md)) | 4 |

## Integracje

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-40 | **Todoist dwukierunkowo** | projekty, sekcje, etykiety, priorytety, terminy, deadline, powtarzanie, ukończenia, komentarze; przez oficjalne API v1; wybierasz projekty do synchronizacji | 4 |
| ZAD-41 | Migracja z Todoist | jednorazowe przeniesienie wszystkiego, po którym Todoist przestaje być potrzebny | 4 |
| ZAD-42 | Google Tasks, Microsoft To Do | import albo synchronizacja | 4 |
| ZAD-43 | Eksport | CSV, JSON, Markdown | 4 |

## Jak to działa w środku
- Todoist: API v1 (stare REST v2 i Sync v9 zostały wycofane). Synchronizacja przyrostowa z kursorem. Przy konflikcie wygrywa nowsza zmiana, a konflikt trafia do dziennika.
- Rozpoznawanie dat w szybkim dodawaniu: parser regułowy PL/EN (bez AI) z testami. AI tylko dla nietypowych zdań.

## Co ustawiasz sam
Projekty, sekcje, etykiety, priorytety, filtry, szablony, domyślne przypomnienia, cele dzienne, które projekty Todoist synchronizować, nawyki.

## Gotowe, gdy
- Każda składnia szybkiego dodawania z testów (min. 100 przykładów PL/EN) daje właściwy termin, priorytet i projekt.
- Zadanie dodane w Todoist pojawia się w asystencie, a ukończone w asystencie jest ukończone w Todoist, bez duplikatów.
- Zadanie „w każdy wolny dzień” przelicza się samo po zmianie grafiku.
