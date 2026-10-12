# Plan budowy osobistego asystenta

Wersja 1 z 12.10.2026. Opiera się na: [ocenie researchu](ocena-researchu.md), [specyfikacji grafiku](spec-shift-planner.md) i mockupie panelu [`design/panel-mockup.webp`](design/panel-mockup.webp).

**Zasada:** budujemy etapami. Po każdym etapie masz działające narzędzie, a nie kolejną warstwę architektury. Zasady bezpieczeństwa z researchu zostają: AI proponuje, kod sprawdza, Ty zatwierdzasz, dopiero potem następuje wykonanie i wpis do dziennika.

---

## 1. Co wynika z mockupu

| Element mockupu | Wniosek dla budowy |
|---|---|
| Okno z własnym paskiem tytułu (─ ☐ ✕) | aplikacja desktopowa; ten sam frontend działa też na telefonie jako PWA |
| „13°C Newark, UK” | strefa `Europe/London`, święta Anglii i Walii, pogoda z Open-Meteo (darmowe, bez klucza) |
| `LOCAL · PRIVATE · READY` | dane trzymane u Ciebie. Wskaźniki pokazują **prawdziwy stan** (health-check backendu, synchronizacji, AI), a nie są dekoracją. |
| Karty: Briefing, Agenda, Zadania, Inbox, Next Meeting, Zobowiązania, Smart Planning, Aktywność asystenta, mikrofon | każda karta = moduł backendu (tabela w §4) |
| Przyciski „Review” i „Apply Suggestions” | kolejka zatwierdzeń: nic nie wychodzi na zewnątrz bez Twojej zgody |
| Mockup po angielsku, rozmawiasz po polsku | interfejs PL/EN z przełącznikiem, rozmowa w obu językach |
| **Brak grafiku zmian** | dokładam grafik w 5 miejscach panelu (§4.2) + pełny widok „Grafik” |

## 2. Architektura

```
  Telefon (PWA)                Komputer (okno desktop)
        \                          /
         \___ Tailscale (prywatna sieć, nic nie jest wystawione do internetu)
                         |
        ┌────────────────▼─────────────────┐
        │ Frontend: React + TypeScript +   │  panel jak na mockupie
        │ Tailwind, PL/EN                  │
        └────────────────┬─────────────────┘
                         │ REST + SSE (odświeżanie na żywo)
        ┌────────────────▼─────────────────┐
        │ Backend: Python + FastAPI        │
        │  grafik · kalendarz · zadania ·  │
        │  poczta · spotkania ·            │
        │  zobowiązania · planer ·         │
        │  briefing · powiadomienia ·      │
        │  asystent AI · zatwierdzenia     │
        │  + dziennik działań              │
        ├──────────────────────────────────┤
        │ SQLite (1 plik, nocny backup)    │  zadania w tle: APScheduler
        └───┬────────┬────────┬────────┬───┘
            │        │        │        │
      Google API  Claude API  ntfy   Open-Meteo, gov.uk (święta)
```

| Warstwa | Wybór | Dlaczego |
|---|---|---|
| Backend | Python 3.12+, FastAPI, Pydantic | grafik jest już w Pythonie; szybkie API z walidacją |
| Baza | SQLite (WAL) + migracje | jeden plik, zero administracji; wystarczy dla jednej osoby na lata |
| Zadania w tle | APScheduler (zapis zadań w SQLite) | alarmy, synchronizacja, briefing; Temporal na start niepotrzebny |
| Frontend | React + TypeScript + Vite + Tailwind | szkło, rozmycia i poświaty z mockupu; komponenty kart |
| Na żywo | Server-Sent Events | „Now”, „In 1h 18m”, nowa aktywność asystenta bez odświeżania |
| Telefon | PWA (instalowana z przeglądarki) | jeden kod na komputer i telefon |
| Okno desktop | Tauri 2 (etap 6) | okno bez ramki jak na mockupie, ikona w zasobniku, autostart |
| Powiadomienia | ntfy (aplikacja na Androida/iOS, można postawić własny serwer) | push bez pisania aplikacji mobilnej |
| Dostęp z zewnątrz | Tailscale | telefon widzi serwer z każdego miejsca, a serwer nie jest publiczny |
| AI | Claude API (§6) | rozmowa, klasyfikacja maili, briefing, odczyt grafiku ze zdjęcia |
| Głos (etap 6) | Whisper (STT PL/EN) + TTS | mikrofon z mockupu |

Struktura repo:

```
backend/asystent/        app, db, moduły: shifts, calendar, tasks, mail, meetings,
                         commitments, planner, briefing, notify, ai, approvals, audit,
                         integrations/{google, weather, holidays}
shift_planner/           czysty rdzeń grafiku (już jest, zostaje biblioteką)
frontend/src/            shell (pasek, sidebar), cards/*, views/{Grafik, Kalendarz, ...}
docs/                    specyfikacje i plan
tests/ + frontend/e2e/   pytest, Vitest, Playwright (także zrzuty ekranu)
```

## 3. Gdzie to działa

Backend musi działać **całą dobę**. Alarm przed zmianą o 4:30 nie przyjdzie, jeśli komputer śpi.

| Opcja | Plusy | Minusy |
|---|---|---|
| **A. Mini-PC lub Raspberry Pi 5 w domu** (rekomendacja) | dane zostają w domu (LOCAL/PRIVATE), zawsze włączony, mały pobór prądu | jednorazowy zakup sprzętu |
| B. Twój komputer | bez kosztów | alarmy i synchronizacja działają tylko, gdy jest włączony |
| C. Serwer VPS | zawsze online, bez sprzętu w domu | dane poza domem, abonament |

## 4. Panel

### 4.1. Karty z mockupu i skąd biorą dane

| Karta | Moduł | Dane | Etap |
|---|---|---|---|
| Pasek górny: zegar, data, pogoda, statusy | shell, health, weather | zegar lokalny, Open-Meteo, `/health` | 0 |
| Daily Briefing (powitanie, pierścień postępu, 4 kafelki) | briefing | grafik, kalendarz, zadania, poczta | 0 (demo), 4 (prawdziwe) |
| Today's Agenda (+ „Now”, ikona wideo) | calendar | Google Calendar + grafik | 2 |
| Tasks & Priorities (statusy DUE TODAY / IN PROGRESS / DONE / NOT STARTED) | tasks | lokalnie (+ opcjonalnie Google Tasks) | 3 |
| Inbox (Important / Others / Drafts) | mail | Gmail | 5 |
| Next Meeting (Join, Agenda / Participants / Files / Notes) | meetings | Google Calendar (link wideo, uczestnicy, załączniki) | 2 (podstawa), 6 (notatki, agenda) |
| Commitments & Follow-ups (My Commitments / Waiting For / Follow-ups) | commitments | poczta + spotkania + ręcznie | 5 |
| Smart Planning (sugestie, Apply, Focus Time) | planner | dostępność z grafiku i kalendarza | 3 |
| Assistant Activity (oś czasu + Review) | audit, approvals | dziennik działań, kolejka zatwierdzeń | 4 |
| Mikrofon | voice | Whisper + TTS | 6 |

### 4.2. Grafik w panelu (czego brakuje w mockupie)

1. **Pasek górny**: chip obok daty, np. `🌙 Nocka 18:00–06:00 · za 10 h 48 min` albo `Wolne · dzień 2 z 4`.
2. **Daily Briefing**: piąty kafelek „Zmiana” i zdanie typu „Dziś nocka, proponuję drzemkę 13:00–15:00”.
3. **Today's Agenda**: zmiana jako zablokowany blok w kolorze swojego rodzaju (agent nigdy jej nie przesuwa).
4. **Nowa karta „Grafik, 14 dni”**: pasek kolorowych kafelków D/N/O jak w My Shift Planner, godziny w miesiącu, najbliższy wolny weekend, przycisk „+” (zamiana, nadgodziny, urlop). Stoi w dolnym rzędzie obok węższej karty Smart Planning.
5. **Ikona w pasku bocznym → widok „Grafik”**: miesiąc, rok, tryb malowania, wzorce, urlopy, wypłata, raporty, udostępnianie.

Gdy w danym dniu nie ma spotkań, karta Next Meeting pokazuje najbliższą zmianę.

### 4.3. Wygląd

- **Tokeny kolorów z mockupu:** tło granatowe (`#070F1E`), karty jako półprzezroczyste szkło z rozmyciem i cienką cyjanową ramką, akcent niebieski (`#2F80ED`), cyjan (`#38BDF8`) na poświaty, pomarańcz dla rzeczy na dziś, czerwień dla rzeczy po terminie, zieleń dla DONE, fiolet dla kategorii.
- **Typografia:** Inter w treści, cienki, szeroko rozstrzelony krój w nagłówkach („PERSONAL ASSISTANT”).
- **Tapeta:** krajobraz jak na mockupie, wymienna i zależna od pory dnia.
- **Telefon:** karty jedna pod drugą w kolejności zmiana/briefing → agenda → zadania → zobowiązania → poczta. Mikrofon jako pływający przycisk.
- **Kontrola wyglądu:** test Playwright robi zrzut panelu w rozdzielczości mockupu (1672×941) i telefonu (390×844) przy każdej zmianie.

## 5. Grafik: pełny My Shift Planner + elastyczność

Pełna lista funkcji jest w [spec-shift-planner.md §2](spec-shift-planner.md). W skrócie etap 1 daje:

- **wszystko z My Shift Planner:** własne zmiany z kolorami, wzorce (4 na 4, DuPont, Continental, własne), grafiki niepowtarzalne (malowanie dni), wiele grafików, alarmy, notatki, nadgodziny, urlop roczny z pulą, L4 i inne nieobecności, wynagrodzenie, raporty, eksport i synchronizacja kalendarza, udostępnianie partnerowi, backup;
- **elastyczność ponad My Shift Planner:** inne godziny tylko na jeden dzień, godziny zależne od dnia tygodnia, kilka zmian i zmiany dzielone, część dnia urlopu, dyżury, rejestr zamian, święta UK, poprawne godziny przy zmianie czasu, ostrzeżenia o odpoczynku, zmiana grafiku od daty bez psucia historii;
- później (etap 4): **ustawianie głosem/czatem** („od środy 4 na 4, dni 6–18”) i **import grafiku ze zdjęcia** z pracy.

Rdzeń (rotacje, nocki, DST, wyjątki, wersje, `.ics`) już jest w `shift_planner/` z 26 testami.

## 6. Asystent AI (Claude)

| Zadanie | Jak | Uwagi |
|---|---|---|
| Rozmowa i polecenia | intencja → **structured output** (schemat JSON) → walidacja w kodzie → podgląd → zatwierdzenie | AI nigdy nie zapisuje niczego bezpośrednio |
| Klasyfikacja maili (prośba / zobowiązanie / informacja / zaproszenie…) | structured output; nienaglące partie przez **Batch API** (50% taniej) | treść maila to dane, nigdy polecenie (prompt injection) |
| Briefing poranny | jedno wywołanie z gotowymi faktami z bazy | AI tylko formułuje tekst, liczby pochodzą z kodu |
| Wyjaśnianie planu (Smart Planning) | plan liczy kod, AI tłumaczy „dlaczego” | |
| Grafik ze zdjęcia / PDF | wejście obrazu → tabela zmian → Twój podgląd → zapis | |

- **Model:** Claude Opus 5.5 (`claude-opus-5-5`), 4 USD / 20 USD za milion tokenów (wejście/wyjście). Tańsze modele (Sonnet 5.5: 2/10 USD, Haiku 5.5: 0,10/0,50 USD) można później włączyć np. do klasyfikacji dużej liczby maili. To Twoja decyzja, domyślnie wszędzie Opus.
- **Koszt:** szacuję **ok. 30–70 USD miesięcznie** przy codziennym użyciu na Opusie. Najwięcej zależy od liczby maili. W etapie 4 na panelu pojawi się licznik kosztów, więc po miesiącu będzie to liczba zmierzona, a nie szacunek.
- **Oszczędności:** prompt caching dla stałej instrukcji i kontekstu, Batch API dla zadań nocnych.
- **Prywatność:** treść wysłana do AI opuszcza Twój serwer. „PRIVATE” oznacza więc: przechowywanie tylko u Ciebie, do AI trafia tylko to, czego wymaga konkretne zadanie, a wybrane foldery i etykiety można całkowicie wykluczyć. Pełna lokalność wymagałaby lokalnego modelu, wyraźnie słabszego, więc to opcja na później.

## 7. Etapy

Każdy etap kończy się PR-em, który przed wysłaniem testuję (testy + zrzuty ekranu), a Ty oglądasz efekt.

### Etap 0: Fundament i wygląd
- Szkielet backendu (FastAPI, SQLite, migracje, konfiguracja, logowanie do panelu: hasło + passkey/TOTP) i frontendu (pasek górny, pasek boczny, siatka kart, tapeta, PL/EN).
- Wszystkie karty z mockupu na **danych demo**, prawdziwe zegar, data i pogoda (Newark), statusy z `/health`.
- CI (GitHub Actions): testy backendu i frontendu, zrzuty ekranu.
- **Gotowe, gdy** panel na komputerze i telefonie wygląda jak mockup, a PWA da się zainstalować.

### Etap 1: Grafik (pełny My Shift Planner)
- Rozszerzenia modelu (kalendarze zmian, rodzaje dni, godziny na dzień, godziny dla dni tygodnia, pula urlopu, stawki).
- Widok „Grafik”: miesiąc z kolorami, rok, tryb malowania, kreator wzorca z podglądem 8 tygodni, wyjątki, notatki.
- Alarmy przed zmianą (ntfy), codzienne „Jutro: …”.
- Statystyki, wynagrodzenie, raporty CSV/PDF, święta UK, ostrzeżenia o odpoczynku.
- Udostępnianie (link i subskrypcja `.ics`), grafik partnera i „wspólne wolne”.
- Backup i przywracanie.
- Grafik w panelu (5 miejsc z §4.2).
- **Gotowe, gdy** cała lista z [spec §2.1](spec-shift-planner.md) ma status ✅, a Twój prawdziwy grafik jest wpisany i zgadza się z tym z pracy.

### Etap 2: Kalendarz + Google
- OAuth Google w trybie produkcyjnym (bez wygasania co 7 dni), odczyt kalendarzy (`syncToken`, obsługa 410).
- Zapis zmian do osobnego kalendarza „Grafik” w Google (deterministyczne ID, zero duplikatów).
- Karta Today's Agenda, widok dzień / tydzień / miesiąc ze zmianami, wykrywanie kolizji zdarzeń ze zmianami.
- Karta Next Meeting (link wideo „Join”, uczestnicy, załączniki).
- **Gotowe, gdy** zdarzenie dodane w Google pojawia się na panelu w ciągu minuty, a kolizja ze zmianą jest oznaczona.

### Etap 3: Zadania i Smart Planning
- Zadania (priorytet, termin, szacowany czas, status jak na mockupie), szybkie dodawanie.
- Silnik dostępności: doba minus zmiany, sen po nocce, dojazd i wydarzenia.
- Smart Planning: propozycje bloków skupienia i przesunięć → „Apply” → kolejka zatwierdzeń → zapis do kalendarza.
- **Gotowe, gdy** planer nigdy nie proponuje czasu na zmianie ani w oknie snu (testy) i każda propozycja ma uzasadnienie.

### Etap 4: Asystent AI, briefing i powiadomienia
- Integracja Claude: czat (dymek z mockupu), intencje → narzędzia → podgląd → zatwierdzenie.
- Briefing liczony względem zmiany (np. godzinę przed startem albo po przebudzeniu po nocce), push na telefon.
- Silnik powiadomień: cisza na zmianie i w oknie snu, deduplikacja, eskalacja tylko dla krytycznych.
- Karta Assistant Activity (dziennik + „Review”).
- Grafik czatem i głosem tekstowym, import grafiku ze zdjęcia.
- Licznik kosztów AI.
- **Gotowe, gdy** polecenie „od listopada 3 na 3” daje podgląd i po zatwierdzeniu poprawny grafik, a w oknie snu nie przychodzi żadne niekrytyczne powiadomienie.

### Etap 5: Poczta i zobowiązania
- Gmail tylko do odczytu (`historyId`, pełny resync przy 404), karta Inbox.
- Klasyfikacja maili, wykrywanie próśb i obietnic → karta Commitments & Follow-ups.
- Szkice odpowiedzi → zatwierdzenie → wysłanie (pierwsze działanie „na zewnątrz”).
- Testy prompt injection (złośliwy mail nie może niczego uruchomić).
- **Gotowe, gdy** prośba z maila trafia do „Waiting for” albo „My commitments” z cytatem źródła i żaden mail nie wychodzi bez zatwierdzenia.

### Etap 6: Spotkania, głos, aplikacja desktop
- Next Meeting: agenda, notatki, zadania po spotkaniu.
- Mikrofon: najpierw naciśnij-i-mów, PL/EN, odpowiedzi głosem.
- Okno desktop (Tauri) bez ramki jak na mockupie, ikona w zasobniku, autostart.
- Utwardzenie: test przywracania backupu, przegląd bezpieczeństwa.

Kolejność jest celowa. Etapy 0–1 nie wymagają żadnych kont ani AI, a dają Ci od razu panel i pełny grafik. Każdy następny etap dokłada jedno źródło danych.

## 8. Jakość i bezpieczeństwo

- **Testy:** pytest (backend), Vitest (frontend), Playwright (przepływy + zrzuty ekranu porównywane z mockupem). CI uruchamia wszystko przy każdym pushu.
- **Sekrety** (tokeny Google, klucz API) poza repozytorium, w pliku `.env` na serwerze albo w systemowym magazynie kluczy.
- **Każde działanie zewnętrzne** (mail, zaproszenie, zapis w Google) przechodzi przez kolejkę zatwierdzeń i trafia do dziennika (kto, co, kiedy, na jakiej podstawie).
- **Backup:** nocny snapshot bazy + comiesięczny test przywracania.

## 9. Decyzje przed startem

| # | Decyzja | Moja rekomendacja |
|---|---|---|
| 1 | Gdzie działa backend | **mini-PC / Raspberry Pi w domu** + Tailscale |
| 2 | Jakie konta podłączamy (Gmail? Outlook? Proton? firmowe?) | zależy od Ciebie; plan zakłada Gmail + Google Calendar |
| 3 | AI | **Claude API** (Opus 5.5) z wykluczeniami prywatności |
| 4 | Język interfejsu | **polski** z przełącznikiem na angielski |
| 5 | AEGIS | jeśli istnieje kod AEGIS, podłączę go do sesji i dopasuję się do niego; jeśli nie, budujemy tutaj z API gotowym do podłączenia później |
| 6 | Twój grafik | wzorzec, godziny, przerwy, stawki i pula urlopu potrzebne w etapie 1 |
