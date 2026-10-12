# Konta i integracje (INT)

**Cel:** każde zewnętrzne źródło podłącza się przez ten sam system wtyczek. Dodanie nowego konta lub usługi nie zmienia reszty asystenta.

## Ekran „Konta”

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| INT-01 | Dodaj konto | wybierasz typ i logujesz się (OAuth albo hasło aplikacji dla IMAP) | 3 |
| INT-02 | Uprawnienia konta | co wolno: czytać / szkice / wysyłać / zapisywać w kalendarzu / zadaniach | 3 |
| INT-03 | Etykieta i kolor | Praca / Prywatne / własne | 3 |
| INT-04 | Status | działa / błąd / zaloguj ponownie / limit; czas ostatniej synchronizacji | 3 |
| INT-05 | Wstrzymaj, usuń | usunięcie konta kasuje jego dane u Ciebie (z potwierdzeniem) | 3 |
| INT-06 | Wykluczenia z AI | konto, folder lub kalendarz oznaczone jako prywatne | 5 |

## Lista integracji

| Źródło | Co | Jak | Etap |
|---|---|---|---|
| **Google** | Calendar (dwukierunkowo), Meet, Gmail, Tasks, Kontakty | oficjalne API, OAuth w trybie produkcyjnym | 3 (kalendarz), 4 (Tasks), 6 (Gmail), 7 (kontakty) |
| **Microsoft / Outlook** | poczta, kalendarz (dwukierunkowo), Teams, To Do, kontakty | Microsoft Graph | 3, 4, 6, 7 |
| **Aplikacje do zadań** | Todoist (API v1), Microsoft To Do, Google Tasks na start; TickTick, Trello, Notion, Asana i inne jako kolejne wtyczki; synchronizacja dwukierunkowa albo jednorazowa migracja | oficjalne API | 4 |
| **Zadania w telefonie** | Twoje zadania w aplikacjach telefonu (Android: Tasks.org / jtx Board przez DAVx⁵; iPhone: Przypomnienia) | wbudowany serwer CalDAV (VTODO) | 4 |
| **Google Meet** | tworzenie linku przy wydarzeniu; transkrypcje tam, gdzie konto je tworzy | Google Calendar API (+ Meet API) | 3, 7 |
| **Zoom** | tworzenie, zmiana i usuwanie spotkań; nagrania i transkrypcje na planie z nagrywaniem w chmurze | własna aplikacja OAuth na Twoim koncie Zoom | 3, 7 |
| **Microsoft Teams** | tworzenie spotkań (konto służbowe; prywatne do sprawdzenia) | Microsoft Graph | 3 |
| **Inne wideo** | Webex, Jitsi, Whereby: rozpoznawanie linków i „Dołącz” | bez logowania | 3 |
| **My Shift Planner** | import grafiku | patrz niżej | 3 |
| **Proton** | poczta | patrz niżej | 6 |
| **Inne poczty** | IMAP/SMTP | hasło aplikacji | 6 |
| **Inne kalendarze** | iCloud, Fastmail, Nextcloud | CalDAV (klient) | 3 |
| **Subskrypcje** | dowolny link `.ics` | odświeżanie co X godzin | 2 |
| **Telefon: kalendarz** | Twoje kalendarze i grafik w telefonie i jego widżetach | wbudowany serwer CalDAV + DAVx⁵ (Android) / konto CalDAV (iPhone) | 2 |
| **Telefon: kontakty** | książka kontaktów w telefonie | serwer CardDAV | 7 |
| **Powiadomienia** | push | ntfy (opcjonalnie własny serwer) | 1 |
| **Czat z telefonu** | rozmowa z asystentem | panel PWA; opcjonalnie bot Telegram | 5 |
| **Pogoda** | prognoza do 14 dni | Open-Meteo (bez klucza) | 0 |
| **Święta** | Anglia i Walia, Polska | gov.uk JSON, polski kalendarz liczony algorytmem | 1 |
| **AI lokalne** | modele językowe, embeddingi | Twoja istniejąca Ollama (wspólna z AEGIS) | 5 |
| **AI w chmurze** (opcja) | Claude | Claude API | 5 |
| **Sieć** | dostęp z telefonu | Tailscale | 0 |
| **AEGIS** | Twój system | REST API + strumień zdarzeń + token | 0 (API), 9 (zdarzenia) |

## My Shift Planner

Asystent ma zastąpić My Shift Planner. Na okres przejściowy są trzy drogi przeniesienia grafiku:

1. **Przez kalendarz telefonu.** Jeśli My Shift Planner (Pro) synchronizuje zmiany z kalendarzem telefonu (na Androidzie zwykle kalendarz Google), asystent czyta te zdarzenia i **sam rozpoznaje wzorzec**. Szuka rodzajów zmian po godzinach i nazwach, długości cyklu i dnia startu. Pokazuje propozycję („wygląda na 2D 2N 4O od 14.10, z 3 wyjątkami”) do zatwierdzenia. To, co nie pasuje do wzorca, staje się wyjątkami.
2. **Zrzut ekranu lub zdjęcie** widoku miesiąca z My Shift Planner → odczyt przez AI (AI-08) → podgląd → zatwierdzenie.
3. **Ręcznie w kreatorze wzorca:** ok. 2 minuty.

Formatu kopii zapasowej My Shift Planner nie znamy (nie jest publiczny), więc nie obiecuję importu z pliku kopii.

## Proton

Na darmowym planie Proton nie daje automatycznego dostępu (brak Bridge/IMAP, przekierowania i udostępniania kalendarza linkiem). Opcje:

| Opcja | Jak | Koszt |
|---|---|---|
| **A. Darmowy (domyślnie)** | ważne maile przekazujesz ręcznie na `twójadres+asystent@gmail.com`; asystent oznacza je jako „z Protona” | 0 |
| **B. Proton Mail Plus** | Bridge na Twoim komputerze → konektor IMAP; plus kalendarz przez link | ok. 4–5 USD/mies. |
| C. Nieoficjalne biblioteki | odradzam: ryzyko blokady konta, hasło w obcym kodzie | – |

Przejście z A na B to tylko dodanie konta na ekranie „Konta”.

## Jak dodać nową integrację (dla Ciebie lub AEGIS)
Każda wtyczka implementuje ten sam kontrakt:
- `capabilities()`: co umie,
- `fetch_changes(cursor)`: zmiany od ostatniej synchronizacji,
- `get(id)`: pojedynczy zasób,
- `execute(action)`: zatwierdzone działanie, z kluczem idempotencji.

Wtyczka ma własny stan synchronizacji, obsługę limitów, ponownego logowania i błędów. Dokumentacja dla twórców wtyczek powstanie w etapie 9.

## Gotowe, gdy
- Każde konto pokazuje prawdziwy status.
- Utrata dostępu (np. odwołany token) jest wykrywana w ciągu jednej synchronizacji i kończy się powiadomieniem „zaloguj ponownie”, a nie cichą utratą danych.
- Import z kalendarza telefonu poprawnie rozpoznaje wzorzec 2D 2N 4O z wyjątkami (test na danych przykładowych).
