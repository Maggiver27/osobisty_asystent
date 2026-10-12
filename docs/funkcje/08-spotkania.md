# Spotkania i połączenia wideo (SPO)

**Cel:** pełny cykl spotkania (przygotowanie, połączenie, przebieg, ustalenia, follow-up) z obsługą **Zoom, Google Meet i Microsoft Teams**. To karta „Next Meeting” z mockupu z przyciskiem „Join”.

Etapy: **3** = karta spotkania, linki i tworzenie spotkań wideo; **5** = AI; **7** = przygotowanie, notatki, transkrypcje.

## Połączenia wideo

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| SPO-01 | Rozpoznawanie linków | Zoom, Google Meet, Microsoft Teams, Webex, Jitsi, Whereby; z opisu, miejsca lub danych konferencji wydarzenia; także numer i hasło spotkania | 3 |
| SPO-02 | „Dołącz” jednym kliknięciem | otwiera aplikację Zoom / Teams (bezpośredni link) albo Meet w przeglądarce, od razu z kodem i hasłem; przycisk aktywny X min przed | 3 |
| SPO-03 | Powiadomienie „za 2 min” | z przyciskiem „Dołącz” na komputerze i telefonie | 3 |
| SPO-04 | **Tworzenie spotkania Google Meet** | przy tworzeniu wydarzenia: „dodaj Meet”; link powstaje przez Google Calendar (konto Google) | 3 |
| SPO-05 | **Tworzenie spotkania Zoom** | „dodaj Zoom”: tworzy spotkanie na Twoim koncie Zoom (własna aplikacja OAuth na Twoim koncie); zmiana godziny lub odwołanie wydarzenia aktualizuje albo usuwa spotkanie w Zoom | 3 |
| SPO-06 | **Tworzenie spotkania Teams** | przez Microsoft Graph dla konta służbowego/szkolnego; dla prywatnego konta Microsoft sprawdzimy możliwości w etapie 3 | 3 |
| SPO-07 | Domyślny dostawca | per kalendarz albo kategoria (np. praca → Teams, prywatne → Meet, klienci → Zoom) | 3 |
| SPO-08 | Stały pokój | Twój osobisty link Zoom (PMI) albo stały link Meet do szybkich rozmów | 3 |
| SPO-09 | „Spóźnię się” | szkic krótkiej wiadomości do uczestników (mail albo czat spotkania tam, gdzie się da) → zatwierdzenie | 6 |
| SPO-10 | Kolizja ze zmianą | spotkanie online w czasie zmiany albo snu po nocce jest oznaczone przy tworzeniu i przy zaproszeniu | 3 |

## Karta i przebieg spotkania

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| SPO-20 | Karta „Następne spotkanie” | odliczanie („In 1h 18m”), godziny, dostawca wideo, „Dołącz”, zakładki Agenda / Uczestnicy / Pliki / Notatki | 3 |
| SPO-21 | Gdy nie ma spotkań | karta pokazuje najbliższą zmianę albo ważne wydarzenie | 3 |
| SPO-22 | Przygotowanie | X min przed: kim są uczestnicy, poprzednie ustalenia, otwarte zobowiązania, powiązane maile i pliki | 7 |
| SPO-23 | Agenda | punkty z czasem (jak w mockupie), szablony, wysłanie agendy uczestnikom (z zatwierdzeniem) | 7 |
| SPO-24 | Notatki w trakcie | notatki przypięte do spotkania, timer punktów agendy | 7 |

## Nagrania, transkrypcje, ustalenia

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| SPO-30 | Transkrypcje z Zoom | pobranie nagrania i transkrypcji z chmury Zoom do notatek spotkania; wymaga planu Zoom z nagrywaniem w chmurze | 7 |
| SPO-31 | Transkrypcje z Google Meet | pobranie transkrypcji przez Meet API tam, gdzie konto je tworzy (pełne funkcje mają konta Workspace; dla prywatnego Gmaila sprawdzimy w etapie 7) | 7 |
| SPO-32 | **Transkrypcja lokalna** | działa z każdą platformą: dźwięk z komputera + mikrofon → Whisper na Twojej karcie graficznej; tylko po Twoim włączeniu i z informacją dla uczestników; nagranie kasowane po transkrypcji (ustawiane) | 7 |
| SPO-33 | Ustalenia po spotkaniu | lokalne AI wyciąga decyzje, zadania, zobowiązania i otwarte pytania jako propozycje do zatwierdzenia; „powinniśmy zrobić X” nie jest decyzją | 7 |
| SPO-34 | Protokół i follow-up | szkic podsumowania dla uczestników → zatwierdzenie → wysyłka | 7 |
| SPO-35 | Organizowanie spotkania | szukanie terminu (KAL-43), propozycje, zaproszenia z linkiem wideo, potwierdzenia | 4 / 6 |
| SPO-36 | Statystyki | ile czasu w spotkaniach tygodniowo, z kim, na której platformie | 7 |

## Co ustawiasz sam
Domyślny dostawca wideo per kalendarz/kategoria, konta Zoom/Google/Microsoft, stały pokój, kiedy pokazać „Dołącz” i powiadomienie, czy używać transkrypcji (chmura / lokalna / wcale), czy kasować nagrania, szablony agend.

## Gotowe, gdy
- Wydarzenie z „dodaj Meet” albo „dodaj Zoom” ma działający link.
- Przesunięcie wydarzenia przesuwa spotkanie w Zoom, a jego usunięcie usuwa spotkanie.
- „Dołącz” otwiera właściwą aplikację dla Zoom, Meet i Teams (test na przykładowych linkach).
- Każda decyzja i zadanie z transkrypcji mają cytat.
