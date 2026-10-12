# Plan budowy osobistego asystenta: całość

Wersja 2.1 z 12.10.2026, po Twoich decyzjach (Windows 11 Pro, darmowy Proton). Powiązane dokumenty: [ocena researchu](ocena-researchu.md), [specyfikacja grafiku](spec-shift-planner.md), mockup panelu [`design/panel-mockup.webp`](design/panel-mockup.webp).

## 0. Ustalenia

| # | Twoja decyzja | Co z niej wynika |
|---|---|---|
| 1 | Serwer na **stacjonarnym komputerze w domu, Windows 11 Pro** | Asystent startuje razem z systemem, nawet bez logowania. Alarmy mają 3 zabezpieczenia na wypadek wyłączonego komputera (§2.2). Telefon łączy się przez Tailscale. |
| 2 | **Gmail, Outlook, Proton (darmowy) + możliwość podłączania kolejnych** | Wspólny system konektorów i ekran „Konta”. Jedna skrzynka i jeden kalendarz z filtrem po kontach (§4). Darmowy Proton nie daje żadnego automatycznego dostępu, więc §4.1 opisuje, co z tym zrobić. |
| 3 | **AEGIS istnieje**, podłączysz go sam później | Asystent działa samodzielnie i ma udokumentowane API oraz strumień zdarzeń do podłączenia (§10). |
| 4 | **Wszystko chcesz ustawiać sam** | Zasada „nic na sztywno”: każdą rzecz dodajesz i zmieniasz w panelu albo czatem, z historią i cofaniem (§1, §5). |
| – | AI i język | Moje rekomendacje, które możesz zmienić w ustawieniach: Claude Opus 5.5 oraz interfejs po polsku z przełącznikiem na angielski. |

## 1. Zasady całego systemu

1. **Nic na sztywno.** Wszystko, co dotyczy Ciebie (zmiany, stawki, konta, godziny ciszy, pora briefingu, kategorie, priorytety, wygląd), edytujesz sam w panelu albo poleceniem w czacie. Każda zmiana ustawień ma historię i da się ją cofnąć.
2. **Ty decydujesz, co asystent robi sam.** Uprawnienia ustawiasz osobno dla każdego rodzaju działania i konta (§6). Domyślnie wszystko, co wychodzi na zewnątrz, czeka na Twoje „Zatwierdź”.
3. **AI proponuje, kod sprawdza, Ty zatwierdzasz.** Liczby, terminy i plany liczy kod, a AI je rozumie i opisuje. Treść maili i dokumentów to dane, nigdy polecenia.
4. **Dane u Ciebie.** Baza leży na Twoim komputerze. Do AI trafia tylko to, czego wymaga konkretne zadanie, a wybrane konta i foldery możesz wykluczyć.
5. **Nowe źródło = nowa wtyczka.** Konto pocztowe, kalendarz czy aplikacja z zadaniami podłączają się przez ten sam kontrakt, bez przebudowy reszty.
6. **Każdy etap to działające narzędzie.** Przed każdym pushem przechodzą testy i zrzuty ekranu.

## 2. Architektura

```
             TWÓJ KOMPUTER W DOMU (serwer)
  ┌──────────────────────────────────────────────────────┐
  │  Asystent (Python, FastAPI)    startuje z systemem    │
  │   ├ moduły (§3) ─ kolejka zatwierdzeń ─ dziennik      │
  │   ├ synchronizacja kont (w tle, APScheduler)          │
  │   └ SQLite (1 plik) ── nocny backup ─▶ 2. dysk/chmura │
  │  Proton Mail Bridge (IMAP/SMTP lokalnie)              │
  │  Panel w oknie (przeglądarka / Tauri)                 │
  └──────────────┬───────────────────────────────┬───────┘
                 │ Tailscale (prywatna sieć)     │ internet
         Telefon (PWA, kopia grafiku offline)    ├─ Google API (Gmail, Calendar, Tasks)
                                                 ├─ Microsoft Graph (Outlook, Calendar, To Do)
                                                 ├─ Claude API
                                                 ├─ ntfy (push na telefon)
                                                 └─ Open-Meteo (pogoda), gov.uk (święta)
```

| Warstwa | Wybór |
|---|---|
| Backend | Python 3.12+, FastAPI, Pydantic, SQLite (WAL) + migracje, APScheduler |
| Frontend | React + TypeScript + Vite + Tailwind, odświeżanie na żywo przez SSE, PWA |
| Okno desktop | najpierw przeglądarka w trybie aplikacji, w etapie 7 Tauri (okno bez ramki jak na mockupie, ikona w zasobniku) |
| Telefon | PWA przez Tailscale + powiadomienia ntfy |
| AI | Claude API (§7) |

### 2.1. Komputer jako serwer (Windows 11 Pro)
- **Usługa Windows:** asystent startuje razem z systemem, przed zalogowaniem. Po awarii albo restarcie po aktualizacji wstaje sam (WinSW albo NSSM).
- **Nasłuch tylko lokalnie i w Tailscale.** Panel nie jest widoczny w sieci domowej ani w internecie, a zapora Windows to wymusza.
- **BitLocker** (jest w wersji Pro): szyfrowanie dysku z bazą, które chroni dane przy kradzieży komputera.
- **Sekrety** (tokeny Google i Microsoft, klucz Claude) leżą w Menedżerze poświadczeń Windows (DPAPI), a nie w plikach.
- **Logowanie do panelu:** hasło + passkey (Windows Hello na komputerze, odcisk palca na telefonie).
- **Zasilanie:** plan bez usypiania przy zasilaniu sieciowym. Godziny aktywne Windows Update ustawiasz tak, żeby restart nie wypadał przed zmianą. Opcjonalnie w BIOS włączasz automatyczny start po zaniku prądu.
- **Kopia zapasowa** co noc na drugi dysk albo jako zaszyfrowane archiwum w folderze OneDrive/Google Drive, z comiesięcznym testem przywracania.
- **Okno desktop** (etap 7): Tauri korzysta z WebView2, który jest wbudowany w Windows 11.
- **Kompatybilność:** każda zmiana jest testowana automatycznie także na Windows (GitHub Actions). Python na Windows nie ma wbudowanej bazy stref czasowych, dlatego asystent instaluje pakiet `tzdata`.

### 2.1a. Instalacja i aktualizacje
- **Instalacja:** jeden skrypt PowerShell `install.ps1` (etap 0). Instaluje Pythona (przez `uv`), zależności, usługę Windows, regułę zapory i skrót do panelu. Node.js jest potrzebny tylko do zbudowania panelu, nie do jego działania.
- **Aktualizacja:** `update.ps1`, a od etapu 8 przycisk „Aktualizuj” w panelu. Przed migracją bazy robi kopię zapasową i w razie błędu wraca do poprzedniej wersji.

### 2.2. Gdy komputer jest wyłączony

| Co | Jak działa mimo to |
|---|---|
| Alarm przed zmianą | **(1)** ntfy dostaje alarmy zaplanowane z wyprzedzeniem (do 3 dni naprzód), więc dociera na telefon bez komputera. **(2)** Zmiany są w kalendarzu „Grafik” w Google z przypomnieniami, więc telefon przypomni sam. **(3)** Po powrocie komputera asystent dosyła zaległe ważne powiadomienia. |
| Grafik na telefonie | PWA trzyma kopię grafiku na 60 dni i działa offline |
| Poczta, kalendarze | synchronizacja wznawia się po włączeniu i niczego nie gubi (kursory synchronizacji) |
| Panel na telefonie | pokazuje „Serwer offline od 02:14” i ostatnie znane dane zamiast pustych kart |

## 3. Moduły: pełny katalog

| Moduł | Co robi | Co ustawiasz sam | Etap |
|---|---|---|---|
| **Pulpit** | panel z mockupu + grafik (5 miejsc), statusy LOCAL/PRIVATE/READY z prawdziwego stanu | które karty widać i w jakiej kolejności, tapeta, motyw, język, imię w powitaniu | 0 |
| **Grafik** | pełny My Shift Planner + elastyczność ([spec](spec-shift-planner.md)) | wszystko, patrz §5 | 1 |
| **Kalendarz** | wspólny widok kalendarzy wszystkich kont + grafik; dzień, tydzień, miesiąc; kolizje; dostępność | które kalendarze widać, kolory, domyślny kalendarz zapisu, bufory i czas dojazdu | 2 |
| **Zadania i projekty** | zadania (priorytet, termin, czas, status, podzadania, powtarzanie), projekty z kamieniami milowymi; import z Google Tasks / Microsoft To Do | kategorie, priorytety, statusy, widoki, powtarzanie | 3 |
| **Planer (Smart Planning)** | wolne okna z uwzględnieniem zmian, snu po nocce i wydarzeń; propozycje bloków skupienia i przesunięć | godziny skupienia, długość snu po nocce, czego nie planować w dni wolne, agresywność propozycji | 3 |
| **Poczta** | jedna skrzynka z kont Gmail, Outlook, Proton i kolejnych; zakładki Ważne / Inne / Szkice; klasyfikacja; szkice odpowiedzi | ważni nadawcy, reguły „ważne/nieważne”, wykluczone foldery, podpis per konto | 5 |
| **Zobowiązania** | Moje zobowiązania / Czekam na / Follow-upy z poczty i spotkań, z cytatem źródła | domyślny czas na follow-up, potwierdzanie każdego wykrytego zobowiązania | 5 |
| **Spotkania** | najbliższe spotkanie (Join, uczestnicy, pliki, notatki), agenda, zadania po spotkaniu | szablony agendy, kiedy przygotować briefing spotkania | 6 |
| **Kontakty** | osoba scalona z wielu kont (maile, spotkania, zobowiązania wobec niej) | scalanie i rozdzielanie osób, notatki, ważność | 6 |
| **Dokumenty i notatki** | załączniki z poczty i spotkań, notatki, wyszukiwanie po wszystkim | foldery, co indeksować | 6 |
| **Briefing i proaktywność** | poranny briefing ustawiany względem zmiany, podsumowanie dnia, wykrywanie zagrożonych terminów i nieodpowiedzianych próśb | pora i zawartość briefingu, które alerty chcesz | 4 |
| **Powiadomienia** | push na telefon, cisza na zmianie i w oknie snu, deduplikacja, eskalacja tylko krytycznych | godziny ciszy, kanały, co jest krytyczne | 1 (alarmy), 4 (całość) |
| **Asystent AI** | czat (dymek z mockupu), polecenia w języku naturalnym → podgląd → zatwierdzenie; import grafiku ze zdjęcia | model, wykluczenia prywatności, limit kosztów | 4 |
| **Głos** | mikrofon z mockupu: mówisz PL/EN, asystent odpowiada głosem | głos, język, skrót klawiszowy | 7 |
| **Pamięć** | Twoje preferencje i fakty („w środy mam siłownię”), każdy fakt ze źródłem, poprawianie i usuwanie | podgląd i edycja wszystkiego, co asystent „wie” | 7 |
| **Konta i konektory** | dodawanie kont, uprawnienia, status synchronizacji, ponowne logowanie | wszystko, patrz §4 | 2 (kalendarze), 5 (poczta) |
| **Uprawnienia i dziennik** | co asystent robi sam, kolejka zatwierdzeń, dziennik działań z cofaniem | wszystko, patrz §6 | 4 |
| **System** | logowanie (hasło + passkey/TOTP), backup i przywracanie, statusy, eksport danych | harmonogram backupu, miejsce kopii | 0–1, 8 |
| **API dla AEGIS** | REST + strumień zdarzeń, osobny token z uprawnieniami | zakres dostępu AEGIS | dokumentacja od 0, strumień w 8 |

## 4. Konta i konektory

| Źródło | Jak się łączymy | Uwagi |
|---|---|---|
| **Gmail, Google Calendar, Google Tasks** | oficjalne API, logowanie Google (OAuth) | aplikacja w trybie produkcyjnym, żeby dostęp nie wygasał co 7 dni |
| **Outlook / Microsoft 365** (poczta, kalendarz, To Do) | Microsoft Graph, logowanie Microsoft | konto prywatne działa od ręki; konto firmowe może wymagać zgody administratora firmy |
| **Proton Mail** | na darmowym planie: **ręczne przekazanie** wybranych maili (§4.1); na płatnym: **Proton Mail Bridge** na tym samym komputerze | darmowy plan nie ma Bridge (IMAP) ani automatycznego przekierowania |
| **Proton Calendar** | na płatnym: link udostępniania (tylko odczyt) | udostępnianie linkiem to funkcja płatna; Proton nie ma API kalendarza |
| **Inne poczty** | IMAP/SMTP | większość dostawców |
| **Inne kalendarze** | CalDAV (iCloud, Fastmail, Nextcloud…) albo subskrypcja linku `.ics` | |
| **Później** | Todoist, Notion, Telegram (rozmowa z asystentem z telefonu) i inne | każdy jako kolejna wtyczka |

**Ekran „Konta”:**
1. Dodaj konto: wybierasz typ i logujesz się.
2. Wybierasz, co asystentowi wolno na tym koncie: czytać / tworzyć szkice / wysyłać / zapisywać w kalendarzu.
3. Nadajesz etykietę (Praca / Prywatne) i kolor.
4. Widzisz status: działa / błąd / zaloguj ponownie.
5. Możesz wstrzymać konto albo je usunąć razem z danymi.

Odpowiedź zawsze wychodzi z konta, na które przyszedł mail.

### 4.1. Proton na darmowym planie

Na darmowym planie Proton nie daje asystentowi żadnej automatycznej drogi do poczty ani kalendarza: nie ma Bridge (IMAP), automatycznego przekierowania ani udostępniania kalendarza linkiem. Opcje:

| Opcja | Jak działa | Koszt | Ocena |
|---|---|---|---|
| **A. Zostajesz na darmowym** | ważne maile z Protona przekazujesz ręcznie („Przekaż”) na swój adres Gmail z dopiskiem `+asystent` (np. `ty+asystent@gmail.com`). Asystent rozpozna je jako „z Protona” i potraktuje jak zwykłą pocztę. Kalendarza Protona nie podłączamy, a głównym kalendarzem jest Google. | 0 | **rekomendacja, jeśli Proton to poczta poboczna** |
| **B. Proton Mail Plus** | Bridge na Twoim komputerze → konektor IMAP; do tego automatyczne przekierowanie i link do kalendarza | ok. 4–5 USD/mies. (sprawdź aktualną cenę na stronie Protona) | **rekomendacja, jeśli Proton to Twoja główna poczta** |
| C. Nieoficjalne biblioteki do API Protona | logowanie Twoim hasłem przez nieoficjalny kod | 0 | **odradzam**: ryzyko blokady konta, przestaje działać po zmianach u Protona, hasło w obcym kodzie |

Konektor IMAP i tak powstaje w etapie 5 (dla innych poczt), więc przejście z A na B później to tylko dodanie konta na ekranie „Konta”, bez zmian w kodzie.

**Technicznie:** każdy konektor spełnia ten sam kontrakt (pobierz zmiany, pobierz zasób, wykonaj zatwierdzone działanie) i ma własny stan synchronizacji (`syncToken`, `deltaLink`, `historyId`, IMAP UID). Dodanie nowego dostawcy nie zmienia modułów poczty ani kalendarza.

## 5. Grafik: wszystko ustawiasz sam

Pełna lista funkcji (zgodność z My Shift Planner + elastyczność) jest w [spec-shift-planner.md §2](spec-shift-planner.md). Ekrany, na których robisz to sam:

| Ekran | Co możesz |
|---|---|
| **Rodzaje zmian** | dodaj, edytuj, usuń: kod, nazwa, kolor, ikona, godziny, przerwa (płatna/niepłatna), rodzaj dnia (praca / dyżur / urlop / L4 / szkolenie / wolne), inne godziny w wybrane dni tygodnia, alarm, stawka i dodatki |
| **Kreator wzorca** | gotowy wzorzec albo własny: klikasz kafelki cyklu lub wpisujesz `2D 2N 4O`, wybierasz dzień startu i datę „obowiązuje od”, widzisz podgląd 8 tygodni przed zapisem |
| **Kalendarz zmian** | stukasz w dzień → zamiana / nadgodziny / urlop / L4 / inne godziny / notatka / przypomnienie; tryb malowania; zaznaczanie zakresu („urlop 24–31.12”) |
| **Urlop** | pula dni lub godzin, rok urlopowy, przeniesienie z poprzedniego roku, ręczne korekty |
| **Wynagrodzenie** | stawka i dodatki (noc, weekend, święto, nadgodziny), okres rozliczeniowy. Stawki mają **datę obowiązywania**, więc podwyżka od 1.04 nie zmienia wyliczeń za marzec. |
| **Kalendarze zmian** | kolejne grafiki: druga praca, partner; porównanie i „wspólne wolne” |
| **Udostępnianie** | link tylko do odczytu albo subskrypcja `.ics`; możesz go w każdej chwili unieważnić |
| **Historia** | lista wszystkich zmian w grafiku z „Cofnij” |
| **Import / eksport** | `.ics`, CSV, PDF, kopia JSON; później (etap 4) import ze zdjęcia grafiku z pracy |

To samo zrobisz czatem lub głosem: „dodaj zmianę E 07–15 w kolorze zielonym”, „od 1 listopada 3 na 3”, „podwyżka do 13,50 od kwietnia”. Asystent zawsze pokaże podgląd przed zapisem.

## 6. Uprawnienia asystenta (ustawiasz sam)

Dla każdego działania wybierasz: **Wyłączone / Pytaj mnie / Rób sam**. Możesz też ustawić to osobno dla konta.

| Działanie | Domyślnie | Uwagi |
|---|---|---|
| Czytanie poczty i kalendarzy | Rób sam | konto lub folder możesz wykluczyć |
| Prywatne przypomnienia, bloki skupienia w lokalnym kalendarzu | Rób sam | |
| Zmiany w grafiku | Pytaj mnie | |
| Zapis lub zmiana wydarzeń w Google / Outlook | Pytaj mnie | |
| Tworzenie szkicu maila | Rób sam | szkic nigdy sam się nie wyśle |
| Wysłanie maila / zaproszenia | Pytaj mnie | |
| Usuwanie, odwoływanie, masowe operacje | Pytaj mnie (nie da się przestawić na „Rób sam”) | |
| Zmiana kont i uprawnień | tylko Ty, ręcznie | asystent nie może zmienić własnych uprawnień |

Każde działanie trafia do **dziennika** (co, kiedy, na podstawie czego, wynik). Tam, gdzie się da, masz „Cofnij”. Kolejka zatwierdzeń to przyciski „Review” i „Apply” z mockupu.

## 7. AI (Claude)

- **Model:** Claude Opus 5.5 (`claude-opus-5-5`), 4 USD / 20 USD za milion tokenów (wejście / wyjście). W ustawieniach możesz wybrać tańszy model do konkretnych zadań, np. Haiku 5.5 (0,10 / 0,50 USD) do klasyfikacji dużej liczby maili.
- **Zastosowania:** polecenia z czatu i głosu (structured output → walidacja → podgląd), klasyfikacja maili, wykrywanie zobowiązań, briefing, wyjaśnianie propozycji planera, odczyt grafiku ze zdjęcia.
- **Oszczędności:** newslettery i maile automatyczne odsiewają reguły bez AI. Pozostałe działania idą tak:
  - stała instrukcja i kontekst przez prompt caching,
  - zadania nocne przez Batch API (50% taniej).
- **Koszt:** z trzema skrzynkami szacuję **ok. 40–90 USD miesięcznie** na Opusie. Najwięcej zależy od liczby maili. Od etapu 4 na panelu jest licznik i limit miesięczny, który ustawiasz sam. Po przekroczeniu limitu asystent przechodzi na tańszy model albo prosi o zgodę.
- **Prywatność:** treść wysłana do AI opuszcza komputer. „PRIVATE” znaczy więc: przechowywanie tylko u Ciebie, minimum danych do AI i wykluczenia, które sam ustawiasz.

## 8. Etapy

Każdy etap kończy się PR-em: testy, zrzuty ekranu, opis. Ty oglądasz efekt i dopiero wtedy idziemy dalej.

| Etap | Zakres | Gotowe, gdy |
|---|---|---|
| **0. Fundament** | szkielet backendu i panelu jak na mockupie (dane demo), zegar, pogoda Newark, statusy z `/health`, logowanie (hasło + passkey), PL/EN, `install.ps1` i usługa Windows, dostęp z telefonu (Tailscale + PWA), CI na Windows i Linux | panel na komputerze i telefonie wygląda jak mockup, a asystent sam wstaje po restarcie komputera |
| **1. Grafik** | wszystkie ekrany z §5, alarmy (ntfy z wyprzedzeniem), statystyki, wynagrodzenie, raporty, święta UK, udostępnianie, kopia offline na telefonie, backup, grafik w 5 miejscach panelu | cała lista ze [spec §2.1](spec-shift-planner.md) ma ✅, a Twój grafik jest wpisany przez Ciebie i zgadza się z tym z pracy |
| **2. Konta i kalendarze** | system konektorów, ekran „Konta”, Google Calendar, Outlook Calendar, CalDAV/ICS (Proton Calendar tylko przy planie płatnym); wspólny kalendarz; zapis grafiku do Google (przypomnienia na telefon); karty Agenda i Next Meeting; kolizje | wydarzenie z dowolnego konta pojawia się na panelu w ciągu minuty, a kolizja ze zmianą jest oznaczona |
| **3. Zadania i planer** | zadania i projekty, import z Google Tasks / Microsoft To Do, silnik dostępności, Smart Planning z „Apply” | planer nigdy nie proponuje czasu na zmianie ani w oknie snu, a każda propozycja ma uzasadnienie |
| **4. Asystent AI** | czat, polecenia → podgląd → zatwierdzenie, briefing względem zmiany, pełne powiadomienia, uprawnienia (§6), dziennik, licznik kosztów, grafik czatem i ze zdjęcia | „od listopada 3 na 3” daje poprawny podgląd i grafik po zatwierdzeniu; w oknie snu nie przychodzi nic niekrytycznego |
| **5. Poczta i zobowiązania** | Gmail, Outlook, IMAP (+ Proton: ręczne przekazywanie albo Bridge przy planie płatnym); jedna skrzynka; klasyfikacja; zobowiązania i follow-upy; szkice → zatwierdzenie → wysyłka; testy prompt injection | prośba z maila ląduje w „Czekam na” albo „Moje zobowiązania” z cytatem, a żaden mail nie wychodzi bez zgody |
| **6. Spotkania, kontakty, dokumenty** | karta spotkania z zakładkami, notatki, zadania po spotkaniu, scalone kontakty, załączniki i wyszukiwanie | „co obiecałem Jamesowi?” zwraca zobowiązania z różnych kont ze źródłami |
| **7. Głos, pamięć, okno desktop** | mikrofon PL/EN, pamięć z edycją, Tauri (okno bez ramki, zasobnik, autostart) | rozmowa głosowa obsługuje „drugi termin” w kontekście, a każdy zapamiętany fakt da się zobaczyć i usunąć |
| **8. Utwardzenie i AEGIS** | test przywracania z backupu, przegląd bezpieczeństwa, strumień zdarzeń i dokumentacja integracji | odtworzenie z backupu nie dubluje żadnego działania; masz instrukcję podłączenia AEGIS |

Kolejność jest celowa. Etapy 0–1 nie wymagają żadnych kont ani AI, a dają panel i pełny grafik, który od razu sam prowadzisz.

## 9. Pokrycie researchu

Każdy z 24 silników z researchu (R2) ma miejsce w planie. Niektóre na start w prostszej wersji:

| Silnik z researchu | Gdzie | Etap |
|---|---|---|
| E01 Identity & Profile | System (logowanie, profil) + Konta | 0, 2 |
| E02 Source Registry · E03 Connector Manager · E04 Synchronization | Konta i konektory (§4) | 2, 5 |
| E05 Calendar | Kalendarz | 2 |
| E06 Task · E07 Project | Zadania i projekty | 3 |
| E08 Time Intelligence · E09 Priority | Grafik + Planer | 1, 3 |
| E10 Communication · E11 Commitment | Poczta + Zobowiązania | 5 |
| E12 Meeting · E13 Contacts · E14 Documents | Spotkania, Kontakty, Dokumenty | 6 |
| E15 Memory · E16 Context Graph | Pamięć + powiązania między obiektami (tabele encji i relacji) | 3 (powiązania), 7 |
| E17 Cognitive Planner | Asystent AI | 4 |
| E18 Workflow · E19 Action Execution | kolejka zadań w tle + kolejka zatwierdzeń i wykonawca | 4, 5 |
| E20 Notification · E21 Proactive | Powiadomienia + Briefing i proaktywność | 1, 4 |
| E22 Voice | Głos | 7 |
| E23 Governance & Security | Uprawnienia i dziennik, logowanie | 0, 4 |
| E24 Observability & Recovery | statusy LOCAL/PRIVATE/READY, backup, test przywracania | 0, 1, 8 |
| E25 Shift Planner (nowy) | Grafik | 1 |

## 10. Integracja z AEGIS (dla Ciebie, na później)

- **REST API** z automatyczną dokumentacją OpenAPI (`/docs`) jest dostępne od etapu 0.
- **Osobny token dla AEGIS** z zakresem uprawnień, który sam ustawiasz.
- **Strumień zdarzeń** (etap 8): `shift.changed`, `task.created`, `mail.classified`, `commitment.detected`, `approval.requested` i inne.
- **Działania zlecone przez AEGIS** przechodzą przez tę samą kolejkę zatwierdzeń i uprawnienia (§6), więc AEGIS nie omija Twoich ustawień.
- W etapie 8 powstanie `docs/integracja-aegis.md` z przykładami.

## 11. Ryzyka

| Ryzyko | Jak je ograniczam |
|---|---|
| Restart po aktualizacji Windows | usługa wstaje sama, godziny aktywne Windows Update, alarmy zaplanowane w ntfy z wyprzedzeniem |
| Komputer wyłączony lub uśpiony | 3 zabezpieczenia alarmów, kopia grafiku offline w telefonie, nadrabianie synchronizacji (§2.2) |
| Wygasłe logowanie do konta | status konta na panelu, powiadomienie „zaloguj ponownie”, tryb produkcyjny Google |
| Proton na darmowym planie | asystent nie widzi tej poczty automatycznie; ręczne przekazywanie (A) albo Mail Plus (B), patrz §4.1 |
| Konto firmowe Outlook blokuje aplikacje zewnętrzne | prośba do administratora, a jako alternatywa IMAP albo link `.ics` kalendarza |
| Koszt AI | filtry bez AI, cache, Batch API, licznik i limit, wybór modelu |
| Awaria dysku | nocny backup poza dyskiem systemowym + test przywracania |
| Złośliwy mail (prompt injection) | treść = dane, uprawnienia, zatwierdzenia, testy w etapie 5 |
