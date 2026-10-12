# Kalendarz (KAL)

**Cel:** Twój własny kalendarz, który jest źródłem prawdy i działa na Twoim komputerze. Ma wszystko, co oferują Google Calendar, Outlook i aplikacje typu Fantastical, a do tego grafik zmian, dostępność, sen po nocce i asystenta. Google i Outlook to tylko konta, z którymi kalendarz się synchronizuje, a nie miejsce, w którym „mieszkają” Twoje dane.

**Stan (12.10.2026):** etap 2 zbudowany: własny kalendarz w panelu i w telefonie (CalDAV). Status: ✅ zbudowane, 🔨 częściowo (brakująca część opisana w wierszu), 📋 zaplanowane na późniejszy etap.

Etapy odnoszą się do [planu budowy](../plan-budowy.md): **2** = własny kalendarz, **3** = integracje, **4** = planer, **5** = AI, **6** = poczta, **7** = kontakty i spotkania, **9** = opcje dodatkowe.

## Widoki

| ID | Funkcja | Szczegóły | Etap | Status |
|---|---|---|---|---|
| KAL-01 | Widoki czasu | dzień, 3 dni, tydzień, tydzień roboczy, miesiąc, rok, dowolne N dni (2–14) | 2 | ✅ |
| KAL-02 | Agenda i harmonogram | lista nadchodzących wydarzeń z grupowaniem po dniach; oś czasu kilku kalendarzy obok siebie | 2 | 🔨 agenda ✅; oś czasu kilku kalendarzy obok siebie jeszcze nie |
| KAL-03 | Warstwy kalendarzy | wiele kalendarzy z kolorami, pokaż/ukryj, grupy (Praca, Prywatne, Grafik, Rodzina, Święta) | 2 | 🔨 kolory i pokaż/ukryj ✅; grupy kalendarzy jeszcze nie |
| KAL-04 | Grafik w kalendarzu | zmiany jako zablokowane bloki + kolorowy pasek dnia (D/N/O); okno snu po nocce widoczne jako półprzezroczysty blok | 2 | ✅ |
| KAL-05 | Druga strefa czasowa | dwie kolumny godzin (np. Londyn + Warszawa), wydarzenie w innej strefie pokazane w obu | 2 | ✅ |
| KAL-06 | Święta | Anglia i Walia (gov.uk) oraz Polska jako osobne kalendarze do włączenia | 2 | ✅ |
| KAL-07 | Pogoda w kalendarzu | ikona i temperatura przy dniu (prognoza do 14 dni), deszcz przy wydarzeniach na zewnątrz | 2 | 🔨 ikona i temperatura przy dniu ✅; ostrzeżenie o deszczu przy wydarzeniu jeszcze nie |
| KAL-08 | Wygoda | numery tygodni, początek tygodnia, linia „teraz”, mini-kalendarz, „idź do daty”, skróty klawiaturowe, gęstość widoku | 2 | 🔨 wszystko poza wyborem gęstości widoku |
| KAL-09 | Edycja myszą i dotykiem | przeciągnij, zmień długość, kopiuj/wklej, duplikuj, przenieś do innego kalendarza, zaznacz kilka i edytuj razem | 2 | 🔨 przeciąganie, zmiana długości, duplikowanie, zmiana kalendarza ✅; kopiuj/wklej i zaznaczanie kilku jeszcze nie |
| KAL-10 | Druk i PDF | wydruk/eksport PDF dowolnego widoku (np. miesiąc z grafikiem na lodówkę) | 2 | ✅ (Drukuj / PDF w statystykach albo Ctrl+P) |
| KAL-11 | Wyszukiwarka i filtry | pełnotekstowo po tytule, opisie, miejscu, uczestnikach; filtry po kalendarzu, kategorii, dacie | 2 | ✅ |

## Wydarzenia

| ID | Funkcja | Szczegóły | Etap | Status |
|---|---|---|---|---|
| KAL-20 | Pełne wydarzenie | tytuł, opis z formatowaniem, miejsce, kategoria i etykiety, kolor, widoczność (prywatne/publiczne), zajętość (zajęty / wolny / wstępnie / poza biurem), linki, notatki | 2 | 🔨 wszystko poza formatowaniem opisu (zwykły tekst) i wieloma etykietami (jedna kategoria) |
| KAL-21 | Rodzaje czasu | całodniowe, wielodniowe, przez północ; osobna strefa dla początku i końca (lot Londyn → Warszawa) | 2 | ✅ |
| KAL-22 | Cykliczność (pełne RFC 5545) | co N dni, tygodni (wybrane dni), miesięcy (dzień miesiąca, n-ty dzień tygodnia, ostatni dzień, ostatni piątek), lat; koniec po N razach, w dacie albo nigdy; dodatkowe daty | 2 | ✅ (dodatkowe daty RDATE z importu i telefonu; w edytorze bez osobnego pola) |
| KAL-23 | Wyjątki w serii | zmień jedno wystąpienie / to i następne / wszystkie; usuń jedno; przesuń jedno | 2 | ✅ |
| KAL-24 | **Cykl zależny od grafiku** | „w każdy mój wolny dzień o 10:00”, „pierwszy dzień po nockach”, „w dni zmian dziennych o 19:30”; przelicza się sam, gdy zmienisz grafik | 2 | ✅ |
| KAL-25 | Szybkie dodawanie tekstem | „jutro 15 dentysta 30 min”, „co drugi wtorek 18 siłownia”, „pt 9:30 call z Markiem #praca”; parser PL/EN bez AI, z AI dla trudnych zdań | 2 / 5 | ✅ bez AI; 5: AI |
| KAL-26 | Szablony wydarzeń | np. „Siłownia 1,5 h, kategoria Zdrowie, przypomnienie 30 min” | 2 | ✅ |
| KAL-27 | Kategorie i etykiety | własne, z kolorami i ikonami; filtry i statystyki po kategoriach | 2 | ✅ |
| KAL-28 | Przypomnienia | wiele na wydarzenie (push, panel, e-mail), domyślne per kalendarz i kategoria, drzemka | 2 | 🔨 push (ntfy) i przypomnienia w telefonie, domyślne per kalendarz ✅; e-mail (6), domyślne per kategoria i drzemka jeszcze nie |
| KAL-29 | Załączniki | pliki i linki do dokumentów, maili, zadań | 2 / 7 | 🔨 linki ✅; pliki: etap 7 |
| KAL-30 | Miejsce, dojazd i bufory | adres z mapą (OpenStreetMap); szacowany czas dojazdu; automatyczne bloki dojazdu; „wyjdź teraz” z zapasem; bufor przed/po | 2 (bufory), 4 (dojazd) | 🔨 bufory ✅; mapa i dojazd: etap 4 |
| KAL-31 | Spotkania online | link Meet / Teams / Zoom rozpoznany z opisu; przycisk „Dołącz” (2); „dodaj Meet / Zoom / Teams” przy tworzeniu wydarzenia ([spotkania](08-spotkania.md), etap 3) | 2 / 3 | ✅ „Dołącz” na pulpicie i w planie dnia; 3: tworzenie spotkań |
| KAL-32 | Odliczanie | „urlop za 12 dni” na pulpicie dla wybranych wydarzeń | 2 | ✅ |
| KAL-33 | Historia i kosz | historia zmian każdego wydarzenia z „Cofnij”; kosz 30 dni z przywracaniem | 2 | ✅ (historia całego kalendarza z „Cofnij”) |
| KAL-34 | Zadania w kalendarzu | zadania z terminem widoczne w kalendarzu; przeciągnięcie zadania do siatki = blok czasu | 4 | 📋 |
| KAL-35 | Urodziny i rocznice | z kontaktów, z przypomnieniem kilka dni wcześniej | 7 | 📋 |

## Zaproszenia i ustalanie terminów

| ID | Funkcja | Szczegóły | Etap | Status |
|---|---|---|---|---|
| KAL-40 | Uczestnicy | organizator, uczestnicy, odpowiedzi (tak / nie / może), uczestnicy opcjonalni | 2 | ✅ |
| KAL-41 | Wysyłanie zaproszeń | standardowe zaproszenia iCalendar (iTIP/iMIP) mailem z wybranego konta; aktualizacje i odwołania | 6 | 📋 |
| KAL-42 | Odpowiadanie na zaproszenia | Akceptuj / Odrzuć / Może / Zaproponuj inny termin, z podglądem kolizji z grafikiem i snem po nocce | 3 (Google/Outlook), 6 (z poczty) | 📋 |
| KAL-43 | Szukanie wspólnego terminu | Twoja dostępność (zmiany, sen, wydarzenia) + zajętość uczestników tam, gdzie konto ją udostępnia; ranking propozycji | 4 | 📋 |
| KAL-44 | Strona rezerwacji (jak Calendly) | inni wybierają wolny termin z puli, którą ustalasz; grafik i sen są automatycznie wyłączone | 9 (opcja) | 📋 |

Strona rezerwacji wymaga wystawienia jednej strony do internetu, np. przez Tailscale Funnel. Dlatego jest opcją, którą sam włączasz. Reszta systemu pozostaje niewidoczna z zewnątrz.

## Dostępność i czas

| ID | Funkcja | Szczegóły | Etap | Status |
|---|---|---|---|---|
| KAL-50 | Godziny i miejsce pracy | poza grafikiem: np. stałe dyżury; widoczne dla planera i szukania terminów | 2 | 📋 na razie godziny pracy wynikają z grafiku |
| KAL-51 | Poza biurem | blok „poza biurem” (urlop z grafiku tworzy go sam); opcjonalna autoodpowiedź w poczcie | 2 / 6 | 🔨 zajętość „poza biurem” ✅; blok z urlopu w grafiku i autoodpowiedź jeszcze nie |
| KAL-52 | Bloki skupienia i regeneracji | ręczne i automatyczne (planer); sen po nocce jako chroniony blok | 2 / 4 | 🔨 sen po nocce jako chroniony blok ✅; automatyczne bloki: etap 4 |
| KAL-53 | Wykrywanie kolizji | wydarzenie vs wydarzenie, zmiana, sen po nocce, dojazd; ostrzeżenie przed podwójną rezerwacją | 2 | ✅ (dojazd: etap 4) |
| KAL-54 | Statystyki czasu | godziny na kategorię i kalendarz, obciążenie tygodnia, porównanie z poprzednimi tygodniami, raport PDF/CSV | 2 | ✅ |

## Udostępnianie i synchronizacja

| ID | Funkcja | Szczegóły | Etap | Status |
|---|---|---|---|---|
| KAL-60 | **Kalendarz w telefonie (serwer CalDAV)** | asystent udostępnia swoje kalendarze przez CalDAV; widzisz je w natywnym kalendarzu i **widżetach** telefonu (Android: aplikacja DAVx⁵; iPhone: wbudowane konto CalDAV); zmiany z telefonu wracają do asystenta | 2 | ✅ |
| KAL-61 | Udostępnianie osobie | tylko wolny/zajęty, szczegóły albo edycja; dla wybranego kalendarza; możliwość unieważnienia | 2 | 🔨 link: tylko zajętość albo szczegóły, z unieważnieniem ✅; dostęp z edycją dla drugiej osoby jeszcze nie |
| KAL-62 | Link tylko do odczytu | subskrypcja `.ics` (np. grafik dla partnera), z możliwością unieważnienia | 2 | ✅ |
| KAL-63 | Subskrypcje zewnętrzne | dowolny link `.ics` (sport, szkoła, wydarzenia), odświeżanie co X godzin | 2 | ✅ |
| KAL-64 | Import / eksport | `.ics`, CSV; pełny eksport wszystkich danych | 2 | 🔨 import/eksport `.ics`, eksport CSV, pełna kopia bazy ✅; import CSV jeszcze nie |
| KAL-65 | Google Calendar dwukierunkowo | wybierasz, które kalendarze Google synchronizować; zmiany w obie strony; brak duplikatów (powiązania ID + wersje) | 3 | 📋 |
| KAL-66 | Outlook dwukierunkowo | jak wyżej przez Microsoft Graph | 3 | 📋 |
| KAL-67 | Inne kalendarze CalDAV | iCloud, Fastmail, Nextcloud | 3 | 📋 |
| KAL-68 | Import z My Shift Planner | patrz [konta i integracje](16-konta-integracje.md#my-shift-planner) | 3 | 📋 |

## Prywatność

| ID | Funkcja | Szczegóły | Etap | Status |
|---|---|---|---|---|
| KAL-70 | Wydarzenia prywatne | nie trafiają do udostępnień ani do AI w chmurze (jeśli jej używasz); dla innych widać tylko „zajęty” | 2 | ✅ (AI: etap 5) |
| KAL-71 | Rozdział kont | wydarzenia z konta firmowego nie wyciekają do udostępnień prywatnych i odwrotnie | 3 | 📋 |

## Jak to działa w środku

- Model danych zgodny z iCalendar (UID, DTSTART/DTEND ze strefą, RRULE, EXDATE, RDATE, RECURRENCE-ID), więc import, eksport i CalDAV działają bez strat.
- Rozwijanie serii przez sprawdzoną bibliotekę `python-dateutil` (RFC 5545), a nie własny parser; `.ics` przez bibliotekę `icalendar`.
- Każde wydarzenie ma powiązania z kontami zewnętrznymi (ID, ETag/wersja), dzięki czemu synchronizacja nie tworzy duplikatów.
- Serwer CalDAV: wbudowany w asystenta (`/dav/`, hasła aplikacji dla telefonów), dostępny w sieci domowej przez Tailscale.

## Co ustawiasz sam
Kalendarze (nazwa, kolor, domyślne przypomnienia, widoczność), kategorie i etykiety, szablony, strefy czasowe, początek tygodnia, godziny pracy, bufory, które kalendarze synchronizować z Google/Outlook, udostępnienia, subskrypcje, widoki domyślne.

## Gotowe, gdy
- Seria „co 2. wtorek” z jednym przesuniętym wystąpieniem przechodzi przez zmianę czasu, eksport `.ics`, import i synchronizację z Google bez zmian.
- Wydarzenie dodane na telefonie (CalDAV) pojawia się w panelu, a dodane w panelu pojawia się w telefonie.
- Po 100 cyklach synchronizacji z Google nie ma ani jednego duplikatu.
- Kolizja wydarzenia ze zmianą albo snem po nocce jest zawsze oznaczona.
