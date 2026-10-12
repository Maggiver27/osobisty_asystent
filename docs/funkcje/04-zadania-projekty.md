# Zadania i projekty (ZAD)

**Cel:** Twój własny system zadań i projektów na poziomie enterprise, tak jak kalendarz. Jest źródłem prawdy i działa na Twoim komputerze. Łączy to, co najlepsze w aplikacjach do zadań (Todoist, TickTick, Microsoft To Do, Things, OmniFocus), w narzędziach do projektów (Asana, ClickUp, Jira, MS Project) i w metodach pracy (GTD, macierz Eisenhowera, „3 najważniejsze”). Do tego zna Twój grafik, kalendarz, maile i spotkania. Todoist i inne aplikacje to tylko źródła importu albo synchronizacji, a nie wzór, do którego się ograniczamy.

Etapy z [planu budowy](../plan-budowy.md): **4** = zadania i projekty, **5** = AI, **6** = poczta, **7** = spotkania i notatki.

## Zadanie: pełny model

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-01 | Pola zadania | tytuł, opis (formatowanie, checklisty), projekt, sekcja, rodzic, etykiety, priorytet, status, termin, deadline, start („nie wcześniej niż”), szacunek czasu, czas faktyczny, energia, kontekst, miejsce, kolor, załączniki, linki | 4 |
| ZAD-02 | Termin, deadline i start osobno | „kiedy planuję” ≠ „ostateczny termin” ≠ „od kiedy w ogóle można”; zadanie z przyszłym startem jest ukryte do tego dnia | 4 |
| ZAD-03 | Podzadania bez limitu głębokości | z własnymi terminami i postępem; postęp rodzica liczony z dzieci | 4 |
| ZAD-04 | Checklisty | szybkie punkty w zadaniu, bez osobnych zadań | 4 |
| ZAD-05 | Priorytety | P1–P4 + opcjonalnie pilność, wpływ, wysiłek, ryzyko (macierz Eisenhowera liczona sama) | 4 |
| ZAD-06 | **Energia i kontekst** | energia: wysoka / niska; kontekst: `@dom`, `@praca`, `@telefon`, `@komputer`, `@sklep`; asystent proponuje zadania pasujące do chwili („po nocce: tylko niska energia”) | 4 |
| ZAD-07 | Statusy własne | domyślnie: do zrobienia / w toku / czekam / zablokowane / zrobione / anulowane; własne statusy per projekt (kolumny tablicy) | 4 |
| ZAD-08 | Pola własne | tekst, liczba, kwota, data, wybór, osoba, link; per projekt (np. „numer zamówienia”, „koszt”) | 4 |
| ZAD-09 | Zależności | blokuje / zablokowane przez, także między projektami; zablokowane nie trafiają do planu | 4 |
| ZAD-10 | Delegowanie | „Tomek ma to zrobić” → zadanie w „Czekam na” z terminem i przypomnieniem; opcjonalnie szkic maila do zatwierdzenia | 4 / 6 |
| ZAD-11 | Załączniki i powiązania | pliki, notatki, maile, wydarzenia, osoby, zmiany z grafiku | 4 / 7 |
| ZAD-12 | Komentarze i dziennik zadania | Twoje notatki z postępu + automatyczna historia zmian | 4 |

## Powtarzanie i czas

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-20 | Pełne powtarzanie | jak w kalendarzu (KAL-22): co N dni/tygodni/miesięcy/lat, n-ty dzień tygodnia, ostatni dzień miesiąca, dni robocze, koniec po N razach lub w dacie | 4 |
| ZAD-21 | Powtarzanie od ukończenia | „3 dni po ostatnim zrobieniu” (np. podlewanie, sprzątanie) | 4 |
| ZAD-22 | **Powtarzanie wg grafiku** | „w każdy wolny dzień”, „dzień po nockach”, „przed każdą nocką”, „pierwszy dzień bloku dniówek” | 4 |
| ZAD-23 | Wyjątki w serii | pomiń jedno wystąpienie, przesuń jedno, zmień od teraz | 4 |
| ZAD-24 | Przypomnienia | o godzinie, X przed terminem, wielokrotne, powtarzane do odhaczenia; cisza na zmianie i we śnie | 4 |
| ZAD-25 | Przypomnienia „przy okazji” | gdy wolny dzień, gdy zmiana się kończy, gdy jesteś przy komputerze (aktywny panel) | 4 |
| ZAD-26 | Timer i Pomodoro | start/stop na zadaniu, Pomodoro z przerwami, tryb skupienia (wycisza powiadomienia) | 4 |
| ZAD-27 | Śledzenie czasu | czas faktyczny vs szacunek; raport, gdzie idzie czas | 4 |
| ZAD-28 | Blok czasu w kalendarzu | przeciągnij zadanie do kalendarza albo pozwól [planerowi](05-planer.md) je ułożyć; zmiana bloku aktualizuje zadanie | 4 |

## Organizacja i metody pracy

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-30 | Obszary → projekty → sekcje | obszary życia (Praca, Dom, Zdrowie, Finanse…), projekty i podprojekty bez limitu, sekcje; kolory, ikony, archiwizacja | 4 |
| ZAD-31 | Skrzynka (Inbox) | wszystko szybko złapane, do późniejszego uporządkowania | 4 |
| ZAD-32 | GTD | następne działania, czekam na, kiedyś/może, przegląd tygodniowy z listą kontrolną | 4 |
| ZAD-33 | „3 najważniejsze dziś” | karta Priorities z mockupu: wybierasz (albo asystent proponuje) 3 rzeczy na dziś | 4 |
| ZAD-34 | Mój dzień | ręczny wybór zadań na dziś (jak Microsoft To Do), z sugestiami | 4 |
| ZAD-35 | Etykiety i filtry | dowolne etykiety; język zapytań (`dziś & p1`, `@telefon & !zablokowane`, `#Praca & 7 dni & energia:niska`), zapisane filtry jako widoki | 4 |
| ZAD-36 | Szablony | zadania i całe projekty z szablonu, z przesunięciem terminów od daty startu | 4 |
| ZAD-37 | Listy | zakupy, pakowanie, „przed nocką”: odhaczanie bez terminów, z kategoriami | 4 |
| ZAD-38 | Nawyki | „siłownia 3× w tygodniu”, serie, statystyki; planer szuka miejsca w wolne dni | 4 |
| ZAD-39 | Cele | cele kwartalne/roczne (OKR) z powiązanymi projektami i postępem | 4 |

## Projekty (poziom enterprise)

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-40 | Kamienie milowe i rezultaty | daty, kryteria ukończenia, postęp | 4 |
| ZAD-41 | Oś czasu (Gantt) | zadania i kamienie milowe na osi czasu z zależnościami; przeciąganie zmienia daty | 4 |
| ZAD-42 | Typy zależności | koniec→start, start→start, koniec→koniec, z opóźnieniem („+2 dni”) | 4 |
| ZAD-43 | Ścieżka krytyczna | które zadania przesuwają koniec projektu | 4 |
| ZAD-44 | Plan bazowy vs prognoza | pierwotne terminy zostają w historii, prognoza liczona na bieżąco | 4 |
| ZAD-45 | Obciążenie | ile pracy w tygodniu vs dostępny czas (z grafiku); ostrzeżenie o przeładowaniu | 4 |
| ZAD-46 | Ryzyka i decyzje | lista ryzyk i decyzji projektu, z datą i źródłem | 4 |
| ZAD-47 | Raport projektu | postęp, opóźnienia, burndown, eksport PDF | 4 |

## Widoki

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-50 | Dziś / Nadchodzące / Zaległe / Bez terminu | z uwzględnieniem zmiany: w dzień z nocką tylko to, co realne | 4 |
| ZAD-51 | Lista | grupowanie i sortowanie po dowolnym polu | 4 |
| ZAD-52 | Tablica (kanban) | kolumny = statusy albo dowolne pole; limity WIP | 4 |
| ZAD-53 | Kalendarz | zadania na dniach obok wydarzeń i zmian | 4 |
| ZAD-54 | Oś czasu (Gantt) | ZAD-41 | 4 |
| ZAD-55 | Tabela | jak arkusz: kolumny z polami własnymi, edycja w miejscu | 4 |
| ZAD-56 | Macierz Eisenhowera | pilne/ważne, przeciąganie między ćwiartkami | 4 |
| ZAD-57 | **Widok wg grafiku** | dni oznaczone D/N/O, a przy każdym zadania dopasowane do typu dnia | 4 |
| ZAD-58 | Przegląd tygodniowy | prowadzony krok po kroku: skrzynka, zaległe, czekam na, projekty bez następnego działania | 4 |

## Dodawanie zadań z każdego miejsca

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-60 | Szybkie dodawanie tekstem | „jutro 9 zadzwoń do Tomka p1 #Dom @telefon 15min energia:niska” rozpoznaje datę, priorytet, projekt, etykietę, czas, energię; PL i EN; parser bez AI | 4 |
| ZAD-61 | Skrót globalny na komputerze | okienko szybkiego dodawania z dowolnego programu | 4 / 8 |
| ZAD-62 | Udostępnij do asystenta (telefon) | z dowolnej aplikacji w telefonie (strona, zdjęcie, tekst) → zadanie | 4 |
| ZAD-63 | Mail → zadanie | przekazanie maila na `twójadres+zadanie@…` albo przycisk w skrzynce | 6 |
| ZAD-64 | Czat i głos | „przypomnij mi w sobotę kupić prezent dla mamy” | 5 / 8 |
| ZAD-65 | Ze spotkań | action items po spotkaniu jako propozycje | 7 |

## Automatyzacje

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-70 | Reguły „jeśli… to…” | np. „gdy zadanie #Praca ma deadline < 2 dni → P1”, „gdy ukończę X → utwórz Y”, „zaległe z wczoraj → na najbliższy wolny dzień” | 4 |
| ZAD-71 | Przenieś zaległe | jednym kliknięciem albo automatycznie, wg Twojej reguły | 4 |
| ZAD-72 | Edycja zbiorcza | zaznacz wiele → projekt, termin, priorytet, etykieta, status | 4 |

## AI w zadaniach (lokalnie)

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-80 | „Co mam teraz zrobić?” | wybór wg czasu do zmiany, energii, kontekstu i priorytetu, z uzasadnieniem | 5 |
| ZAD-81 | Rozbicie zadania na kroki | propozycja podzadań do zatwierdzenia | 5 |
| ZAD-82 | Szacowanie czasu | propozycja na podstawie podobnych ukończonych zadań | 5 |
| ZAD-83 | Porządkowanie skrzynki | propozycje projektu, etykiet i terminów dla wielu zadań naraz | 5 |

## Telefon, synchronizacja, import

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-90 | **Zadania w telefonie (CalDAV)** | zadania widoczne w aplikacjach telefonu: Android przez DAVx⁵ (np. Tasks.org, jtx Board), iPhone w Przypomnieniach; zmiany wracają do asystenta | 4 |
| ZAD-91 | Wtyczki import/synchronizacja | **Todoist** (API v1), **Microsoft To Do**, **Google Tasks** na start; kolejne (TickTick, Trello, Notion, Asana…) jako wtyczki według potrzeby | 4 |
| ZAD-92 | Migracja jednorazowa | przeniesienie wszystkiego z wybranej aplikacji, po którym przestaje być potrzebna | 4 |
| ZAD-93 | Import/eksport plików | CSV, JSON, Markdown, iCalendar (VTODO) | 4 |
| ZAD-94 | Współdzielona lista | np. zakupy z partnerem: link do edycji lub CalDAV | 4 |

## Historia i bezpieczeństwo

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| ZAD-95 | Historia i „Cofnij” | każda zmiana zapisana, z cofaniem | 4 |
| ZAD-96 | Kosz i archiwum | kosz 30 dni, archiwum ukończonych z wyszukiwaniem | 4 |
| ZAD-97 | Statystyki | ukończone dziennie i tygodniowo, czas, zaległe, cele, passa, trafność szacunków | 4 |
| ZAD-98 | Prywatne zadania | nie trafiają do udostępnień ani do AI w chmurze | 4 |

## Co ustawiasz sam
Obszary, projekty, sekcje, statusy, pola własne, etykiety, konteksty, filtry i widoki, szablony, reguły automatyzacji, nawyki, cele, domyślne przypomnienia, które aplikacje synchronizować albo migrować.

## Gotowe, gdy
- Szybkie dodawanie poprawnie rozpoznaje ≥ 100 przykładowych zdań PL/EN (test).
- Zadanie dodane w telefonie (CalDAV) jest w panelu i odwrotnie.
- Zadanie „w każdy wolny dzień” przelicza się samo po zmianie grafiku.
- Synchronizacja z Todoist / To Do / Google Tasks nie tworzy duplikatów (test 100 cykli).
- Ścieżka krytyczna i prognoza projektu zgadzają się z obliczeniem ręcznym na przykładzie testowym.
