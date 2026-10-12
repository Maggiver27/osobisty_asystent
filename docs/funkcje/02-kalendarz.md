# Kalendarz (KAL)

**Cel:** Twój własny kalendarz, który jest źródłem prawdy i działa na Twoim komputerze. Ma wszystko, co oferują Google Calendar, Outlook i aplikacje typu Fantastical, a do tego grafik zmian, dostępność, sen po nocce i asystenta. Google i Outlook to tylko konta, z którymi kalendarz się synchronizuje, a nie miejsce, w którym „mieszkają” Twoje dane.

Etapy odnoszą się do [planu budowy](../plan-budowy.md): **2** = własny kalendarz, **3** = integracje, **4** = planer, **5** = AI, **6** = poczta, **7** = kontakty i spotkania, **9** = opcje dodatkowe.

## Widoki

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| KAL-01 | Widoki czasu | dzień, 3 dni, tydzień, tydzień roboczy, miesiąc, rok, dowolne N dni (2–14) | 2 |
| KAL-02 | Agenda i harmonogram | lista nadchodzących wydarzeń z grupowaniem po dniach; oś czasu kilku kalendarzy obok siebie | 2 |
| KAL-03 | Warstwy kalendarzy | wiele kalendarzy z kolorami, pokaż/ukryj, grupy (Praca, Prywatne, Grafik, Rodzina, Święta) | 2 |
| KAL-04 | Grafik w kalendarzu | zmiany jako zablokowane bloki + kolorowy pasek dnia (D/N/O); okno snu po nocce widoczne jako półprzezroczysty blok | 2 |
| KAL-05 | Druga strefa czasowa | dwie kolumny godzin (np. Londyn + Warszawa), wydarzenie w innej strefie pokazane w obu | 2 |
| KAL-06 | Święta | Anglia i Walia (gov.uk) oraz Polska jako osobne kalendarze do włączenia | 2 |
| KAL-07 | Pogoda w kalendarzu | ikona i temperatura przy dniu (prognoza do 14 dni), deszcz przy wydarzeniach na zewnątrz | 2 |
| KAL-08 | Wygoda | numery tygodni, początek tygodnia, linia „teraz”, mini-kalendarz, „idź do daty”, skróty klawiaturowe, gęstość widoku | 2 |
| KAL-09 | Edycja myszą i dotykiem | przeciągnij, zmień długość, kopiuj/wklej, duplikuj, przenieś do innego kalendarza, zaznacz kilka i edytuj razem | 2 |
| KAL-10 | Druk i PDF | wydruk/eksport PDF dowolnego widoku (np. miesiąc z grafikiem na lodówkę) | 2 |
| KAL-11 | Wyszukiwarka i filtry | pełnotekstowo po tytule, opisie, miejscu, uczestnikach; filtry po kalendarzu, kategorii, dacie | 2 |

## Wydarzenia

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| KAL-20 | Pełne wydarzenie | tytuł, opis z formatowaniem, miejsce, kategoria i etykiety, kolor, widoczność (prywatne/publiczne), zajętość (zajęty / wolny / wstępnie / poza biurem), linki, notatki | 2 |
| KAL-21 | Rodzaje czasu | całodniowe, wielodniowe, przez północ; osobna strefa dla początku i końca (lot Londyn → Warszawa) | 2 |
| KAL-22 | Cykliczność (pełne RFC 5545) | co N dni, tygodni (wybrane dni), miesięcy (dzień miesiąca, n-ty dzień tygodnia, ostatni dzień, ostatni piątek), lat; koniec po N razach, w dacie albo nigdy; dodatkowe daty | 2 |
| KAL-23 | Wyjątki w serii | zmień jedno wystąpienie / to i następne / wszystkie; usuń jedno; przesuń jedno | 2 |
| KAL-24 | **Cykl zależny od grafiku** | „w każdy mój wolny dzień o 10:00”, „pierwszy dzień po nockach”, „w dni zmian dziennych o 19:30”; przelicza się sam, gdy zmienisz grafik | 2 |
| KAL-25 | Szybkie dodawanie tekstem | „jutro 15 dentysta 30 min”, „co drugi wtorek 18 siłownia”, „pt 9:30 call z Markiem #praca”; parser PL/EN bez AI, z AI dla trudnych zdań | 2 / 5 |
| KAL-26 | Szablony wydarzeń | np. „Siłownia 1,5 h, kategoria Zdrowie, przypomnienie 30 min” | 2 |
| KAL-27 | Kategorie i etykiety | własne, z kolorami i ikonami; filtry i statystyki po kategoriach | 2 |
| KAL-28 | Przypomnienia | wiele na wydarzenie (push, panel, e-mail), domyślne per kalendarz i kategoria, drzemka | 2 |
| KAL-29 | Załączniki | pliki i linki do dokumentów, maili, zadań | 2 / 7 |
| KAL-30 | Miejsce, dojazd i bufory | adres z mapą (OpenStreetMap); szacowany czas dojazdu; automatyczne bloki dojazdu; „wyjdź teraz” z zapasem; bufor przed/po | 2 (bufory), 4 (dojazd) |
| KAL-31 | Spotkania online | link Meet / Teams / Zoom rozpoznany z opisu; przycisk „Dołącz” (2); „dodaj Meet / Zoom / Teams” przy tworzeniu wydarzenia ([spotkania](08-spotkania.md), etap 3) | 2 / 3 |
| KAL-32 | Odliczanie | „urlop za 12 dni” na pulpicie dla wybranych wydarzeń | 2 |
| KAL-33 | Historia i kosz | historia zmian każdego wydarzenia z „Cofnij”; kosz 30 dni z przywracaniem | 2 |
| KAL-34 | Zadania w kalendarzu | zadania z terminem widoczne w kalendarzu; przeciągnięcie zadania do siatki = blok czasu | 4 |
| KAL-35 | Urodziny i rocznice | z kontaktów, z przypomnieniem kilka dni wcześniej | 7 |

## Zaproszenia i ustalanie terminów

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| KAL-40 | Uczestnicy | organizator, uczestnicy, odpowiedzi (tak / nie / może), uczestnicy opcjonalni | 2 |
| KAL-41 | Wysyłanie zaproszeń | standardowe zaproszenia iCalendar (iTIP/iMIP) mailem z wybranego konta; aktualizacje i odwołania | 6 |
| KAL-42 | Odpowiadanie na zaproszenia | Akceptuj / Odrzuć / Może / Zaproponuj inny termin, z podglądem kolizji z grafikiem i snem po nocce | 3 (Google/Outlook), 6 (z poczty) |
| KAL-43 | Szukanie wspólnego terminu | Twoja dostępność (zmiany, sen, wydarzenia) + zajętość uczestników tam, gdzie konto ją udostępnia; ranking propozycji | 4 |
| KAL-44 | Strona rezerwacji (jak Calendly) | inni wybierają wolny termin z puli, którą ustalasz; grafik i sen są automatycznie wyłączone | 9 (opcja) |

Strona rezerwacji wymaga wystawienia jednej strony do internetu, np. przez Tailscale Funnel. Dlatego jest opcją, którą sam włączasz. Reszta systemu pozostaje niewidoczna z zewnątrz.

## Dostępność i czas

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| KAL-50 | Godziny i miejsce pracy | poza grafikiem: np. stałe dyżury; widoczne dla planera i szukania terminów | 2 |
| KAL-51 | Poza biurem | blok „poza biurem” (urlop z grafiku tworzy go sam); opcjonalna autoodpowiedź w poczcie | 2 / 6 |
| KAL-52 | Bloki skupienia i regeneracji | ręczne i automatyczne (planer); sen po nocce jako chroniony blok | 2 / 4 |
| KAL-53 | Wykrywanie kolizji | wydarzenie vs wydarzenie, zmiana, sen po nocce, dojazd; ostrzeżenie przed podwójną rezerwacją | 2 |
| KAL-54 | Statystyki czasu | godziny na kategorię i kalendarz, obciążenie tygodnia, porównanie z poprzednimi tygodniami, raport PDF/CSV | 2 |

## Udostępnianie i synchronizacja

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| KAL-60 | **Kalendarz w telefonie (serwer CalDAV)** | asystent udostępnia swoje kalendarze przez CalDAV; widzisz je w natywnym kalendarzu i **widżetach** telefonu (Android: aplikacja DAVx⁵; iPhone: wbudowane konto CalDAV); zmiany z telefonu wracają do asystenta | 2 |
| KAL-61 | Udostępnianie osobie | tylko wolny/zajęty, szczegóły albo edycja; dla wybranego kalendarza; możliwość unieważnienia | 2 |
| KAL-62 | Link tylko do odczytu | subskrypcja `.ics` (np. grafik dla partnera), z możliwością unieważnienia | 2 |
| KAL-63 | Subskrypcje zewnętrzne | dowolny link `.ics` (sport, szkoła, wydarzenia), odświeżanie co X godzin | 2 |
| KAL-64 | Import / eksport | `.ics`, CSV; pełny eksport wszystkich danych | 2 |
| KAL-65 | Google Calendar dwukierunkowo | wybierasz, które kalendarze Google synchronizować; zmiany w obie strony; brak duplikatów (powiązania ID + wersje) | 3 |
| KAL-66 | Outlook dwukierunkowo | jak wyżej przez Microsoft Graph | 3 |
| KAL-67 | Inne kalendarze CalDAV | iCloud, Fastmail, Nextcloud | 3 |
| KAL-68 | Import z My Shift Planner | patrz [konta i integracje](16-konta-integracje.md#my-shift-planner) | 3 |

## Prywatność

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| KAL-70 | Wydarzenia prywatne | nie trafiają do udostępnień ani do AI w chmurze (jeśli jej używasz); dla innych widać tylko „zajęty” | 2 |
| KAL-71 | Rozdział kont | wydarzenia z konta firmowego nie wyciekają do udostępnień prywatnych i odwrotnie | 3 |

## Jak to działa w środku

- Model danych zgodny z iCalendar (UID, DTSTART/DTEND ze strefą, RRULE, EXDATE, RDATE, RECURRENCE-ID), więc import, eksport i CalDAV działają bez strat.
- Rozwijanie serii przez sprawdzone biblioteki (`python-dateutil`, `recurring-ical-events`), a nie własny parser.
- Każde wydarzenie ma powiązania z kontami zewnętrznymi (ID, ETag/wersja), dzięki czemu synchronizacja nie tworzy duplikatów.
- Serwer CalDAV: wbudowany lub oparty na Radicale (decyzja na początku etapu 2), zawsze za Tailscale.

## Co ustawiasz sam
Kalendarze (nazwa, kolor, domyślne przypomnienia, widoczność), kategorie i etykiety, szablony, strefy czasowe, początek tygodnia, godziny pracy, bufory, które kalendarze synchronizować z Google/Outlook, udostępnienia, subskrypcje, widoki domyślne.

## Gotowe, gdy
- Seria „co 2. wtorek” z jednym przesuniętym wystąpieniem przechodzi przez zmianę czasu, eksport `.ics`, import i synchronizację z Google bez zmian.
- Wydarzenie dodane na telefonie (CalDAV) pojawia się w panelu, a dodane w panelu pojawia się w telefonie.
- Po 100 cyklach synchronizacji z Google nie ma ani jednego duplikatu.
- Kolizja wydarzenia ze zmianą albo snem po nocce jest zawsze oznaczona.
