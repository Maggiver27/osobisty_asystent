# Plan budowy osobistego asystenta: całość

Wersja 3.3 z 12.10.2026. Dokumenty powiązane:
- **[opis wszystkich funkcji](funkcje/README.md)**: ok. 450 funkcji w 26 modułach,
- **[Twoje 40 punktów i gdzie są w planie](funkcje/40-punktow.md)**,
- [specyfikacja grafiku](spec-shift-planner.md),
- [ocena researchu](ocena-researchu.md),
- [sprzęt: profil i zalecenia 24/7](sprzet.md),
- mockup panelu [`design/panel-mockup.webp`](design/panel-mockup.webp).

## 0. Ustalenia

| Temat | Decyzja | Co z niej wynika |
|---|---|---|
| Serwer | stacjonarny komputer w domu, **Windows 11 Pro, i7-13700K, RTX 4060 Ti 16 GB, 48 GB DDR5** ([sprzęt](sprzet.md)) | usługa Windows, autostart, BitLocker, DPAPI; alarmy działają także przy wyłączonym komputerze (§2.2) |
| **AI** | **prywatne, lokalne**, na Twojej istniejącej Ollamie, **RTX 4060 Ti 16 GB** | 0 zł za użycie; modele wspólne z AEGIS; główny model klasy 11–14B + Whisper + embeddingi mieszczą się w 16 GB; chmura (Claude) to opcja z limitem ([AI](funkcje/13-asystent-ai.md)) |
| **Kalendarz** | **własny, poziom enterprise** | Twój kalendarz jest źródłem prawdy, a Google i Outlook to tylko synchronizowane konta; telefon widzi go natywnie przez CalDAV ([kalendarz](funkcje/02-kalendarz.md)) |
| **Zadania** | **własne, poziom enterprise jak kalendarz** | zadania + projekty (Gantt, zależności, ścieżka krytyczna), GTD, nawyki, cele, automatyzacje, zadania w telefonie przez CalDAV; Todoist, To Do, Google Tasks i inne to tylko wtyczki importu/synchronizacji ([zadania](funkcje/04-zadania-projekty.md)) |
| **Spotkania wideo** | **Zoom, Google Meet, Teams** | „Dołącz” jednym kliknięciem, tworzenie spotkań przy wydarzeniu, transkrypcje z chmury albo lokalnie ([spotkania](funkcje/08-spotkania.md)) |
| Aplikacje, z których korzystasz | Google Calendar (czasem), My Shift Planner, Todoist | Google i Todoist dwukierunkowo na okres przejściowy; import grafiku z My Shift Planner; asystent ma je docelowo zastąpić |
| Poczta | Gmail, Outlook, Proton (darmowy) + kolejne | jedna skrzynka; Proton przez ręczne przekazywanie albo Bridge po przejściu na płatny plan ([integracje](funkcje/16-konta-integracje.md#proton)) |
| Ustawienia | wszystko robisz sam | zasada „nic na sztywno”, historia i „Cofnij” wszędzie |
| AEGIS | podłączysz sam później | API od etapu 0, strumień zdarzeń w etapie 9 |
| Język | polski z przełącznikiem na angielski | |

## 1. Zasady

1. **Nic na sztywno.** Wszystko dodajesz i zmieniasz sam w panelu albo czatem, z historią i „Cofnij”.
2. **Twoje działania wykonują się od razu.** Działania proponowane przez asystenta idą według uprawnień, które ustawiasz ([bezpieczeństwo](funkcje/17-bezpieczenstwo-uprawnienia.md)).
3. **AI proponuje, kod sprawdza, Ty zatwierdzasz.** Liczby, terminy i plany liczy kod. Treść maili to dane, nigdy polecenia.
4. **Prywatność domyślnie.** Dane i AI zostają na Twoim komputerze. Do chmury trafia tylko to, co sam wskażesz.
5. **Nowe źródło = nowa wtyczka**, bez przebudowy reszty.
6. **Każdy etap to działające narzędzie.** Przed każdym pushem przechodzą testy (Windows + Linux) i zrzuty ekranu.

## 2. Architektura

```
                TWÓJ KOMPUTER (Windows 11 Pro)
  ┌──────────────────────────────────────────────────────────┐
  │ Asystent (Python, FastAPI) ── usługa Windows, autostart  │
  │  ├ moduły: grafik · kalendarz · zadania · planer ·        │
  │  │  poczta · zobowiązania · spotkania · kontakty ·        │
  │  │  notatki · briefing · powiadomienia · AI · pamięć      │
  │  ├ kolejka zatwierdzeń + dziennik działań                 │
  │  ├ serwer CalDAV/CardDAV (kalendarz i kontakty w telefonie)│
  │  ├ synchronizacja kont w tle (APScheduler)                │
  │  └ SQLite ── nocny, szyfrowany backup                     │
  │ Ollama (istniejąca, wspólna z AEGIS) · Whisper/Piper (głos)│
  │ Panel: przeglądarka → później okno Tauri                  │
  └──────────────┬──────────────────────────────┬────────────┘
                 │ Tailscale (prywatna sieć)    │ internet
   Telefon: PWA (offline 60 dni) + kalendarz    ├ Google, Microsoft Graph, Todoist
   telefonu przez CalDAV (widżety) + ntfy       ├ ntfy (push), Open-Meteo, gov.uk
                                                ├ Zoom API, Google Meet, Microsoft Teams
                                                └ Claude API (tylko jeśli włączysz)
```

| Warstwa | Wybór |
|---|---|
| Backend | Python 3.12+, FastAPI, Pydantic, SQLite (WAL) + migracje, APScheduler |
| Frontend | React + TypeScript + Vite + Tailwind, SSE (na żywo), PWA |
| Kalendarz | model zgodny z iCalendar; biblioteki `python-dateutil`, `recurring-ical-events`; serwer CalDAV (wbudowany lub Radicale) |
| AI | **Twoja istniejąca Ollama**, RTX 4060 Ti 16 GB; kandydaci: Bielik 11B, Qwen 3 14B, Gemma 3 12B; opcjonalnie Claude API |
| Głos | faster-whisper (rozpoznawanie mowy) + Piper (synteza), lokalnie |
| Telefon | PWA + natywny kalendarz przez CalDAV (Android: DAVx⁵) + ntfy |
| Okno desktop | Tauri (WebView2 wbudowany w Windows 11) |

### 2.1. Komputer jako serwer (Windows 11 Pro)
- **Usługa Windows:** asystent startuje z systemem przed zalogowaniem. Po awarii albo restarcie po aktualizacji wstaje sam (WinSW albo NSSM).
- **Nasłuch tylko lokalnie i w Tailscale.** Zapora Windows to wymusza.
- **BitLocker** szyfruje dysk.
- **Sekrety** leżą w Menedżerze poświadczeń Windows (DPAPI).
- **Logowanie:** hasło + passkey (Windows Hello, odcisk palca w telefonie).
- **Zasilanie:** bez usypiania. Godziny aktywne Windows Update ustawiasz tak, żeby restart nie wypadał przed zmianą. Opcjonalnie start po zaniku prądu (BIOS).
- **Kopia zapasowa** co noc na drugi dysk albo zaszyfrowana w OneDrive/Google Drive, z testem przywracania.
- **Kompatybilność:** testy automatyczne na Windows przy każdej zmianie (już działają). Pakiet `tzdata` daje bazę stref czasowych.

### 2.1a. Instalacja i aktualizacje
- `install.ps1` (etap 0): Python (uv), zależności, usługa, zapora, skrót. Ollama i modele AI instaluje osobny krok w etapie 5.
- `update.ps1`, a od etapu 9 przycisk „Aktualizuj”. Przed migracją robi kopię, a przy błędzie wraca do poprzedniej wersji.

### 2.2. Gdy komputer jest wyłączony

| Co | Jak działa mimo to |
|---|---|
| Alarm przed zmianą | **(1)** zaplanowany z wyprzedzeniem w ntfy (do 3 dni), więc dociera bez komputera; **(2)** zmiany są w kalendarzu telefonu (CalDAV, Google), więc telefon przypomni sam; **(3)** po włączeniu asystent dosyła zaległe, które wciąż mają sens |
| Grafik i kalendarz w telefonie | kalendarz telefonu ma kopię z ostatniej synchronizacji CalDAV; PWA trzyma 60 dni offline |
| Poczta, konta | synchronizacja wznawia się po włączeniu i niczego nie gubi |
| Panel na telefonie | „Serwer offline od 02:14” + ostatnie dane |

## 3. Moduły

Szczegóły każdego modułu są w **[docs/funkcje](funkcje/README.md)**. W skrócie:

| Moduł | Najważniejsze | Etap |
|---|---|---|
| [Pulpit](funkcje/01-pulpit.md) | panel z mockupu + chip zmiany + karta „Grafik 14 dni”, konfigurowalne karty, Ctrl+K, szybkie dodawanie | 0 → 8 |
| [Grafik](spec-shift-planner.md) | wszystko z My Shift Planner + elastyczność, import z My Shift Planner | 1, 3 |
| [Kalendarz](funkcje/02-kalendarz.md) | własny kalendarz: wszystkie widoki, pełna cykliczność, cykle wg grafiku, przypomnienia, dojazd, zaproszenia, szukanie terminu, statystyki, udostępnianie, CalDAV w telefonie, Google/Outlook dwukierunkowo | 2, 3 |
| [Zadania i projekty](funkcje/04-zadania-projekty.md) | własny system na poziomie enterprise: pełny model zadania, energia i kontekst, powtarzanie wg grafiku, GTD, cele, projekty z Gantt i ścieżką krytyczną, 9 widoków, automatyzacje, zadania w telefonie, wtyczki (Todoist, To Do, Google Tasks…) | 4 |
| [Planer](funkcje/05-planer.md) | jak Motion/Reclaim, ale wokół zmian i snu po nocce | 4 |
| [Poczta](funkcje/06-poczta.md) | jedna skrzynka, filtr bez AI, klasyfikacja, szkice, cofnij wysłanie, follow-upy | 6 |
| [Zobowiązania](funkcje/07-zobowiazania.md) | Moje / Czekam na / Follow-upy z cytatami źródeł | 6 |
| [Spotkania i wideo](funkcje/08-spotkania.md) | Zoom, Meet, Teams: „Dołącz”, tworzenie spotkań, transkrypcje (chmura lub lokalnie), przygotowanie, agenda, ustalenia | 3, 7 |
| [Kontakty](funkcje/09-kontakty.md) · [Notatki i dokumenty](funkcje/10-notatki-dokumenty.md) | scalone osoby, notatki, OCR, wyszukiwanie po wszystkim | 7 |
| [Briefing](funkcje/11-briefing-proaktywnosc.md) · [Powiadomienia](funkcje/12-powiadomienia.md) | briefing względem zmiany, wykrywacze, cisza na zmianie i we śnie | 1, 5 |
| [Asystent AI](funkcje/13-asystent-ai.md) | lokalny i prywatny, polecenia → podgląd → zatwierdzenie | 5 |
| [Głos](funkcje/14-glos.md) · [Pamięć](funkcje/15-pamiec.md) | lokalny głos PL/EN, pamięć z ekranem „co o mnie wiesz” | 8 |
| [Konta i integracje](funkcje/16-konta-integracje.md) | Google, Outlook, Todoist, My Shift Planner, Proton, CalDAV, IMAP, AEGIS | 0–9 |
| [Bezpieczeństwo](funkcje/17-bezpieczenstwo-uprawnienia.md) · [System](funkcje/18-system.md) | uprawnienia, zatwierdzenia, dziennik, szyfrowanie, instalator, backup | 0–9 |

## 4. AI: dlaczego domyślnie lokalne

Wcześniejsze „40–90 USD miesięcznie” dotyczyło AI w chmurze czytającego każdy mail z trzech skrzynek, bo chmura jest płatna za każdy przeczytany tekst. Twój asystent ma być prywatny, więc:
- **domyślnie AI działa na Twoim komputerze**: 0 zł za użycie, nic nie wychodzi do internetu;
- większość asystenta (grafik, kalendarz, zadania, planer, przypomnienia, filtr newsletterów) **w ogóle nie używa AI**, tylko zwykłego kodu;
- chmurę możesz włączyć dla wybranych zadań (np. odczyt zdjęcia grafiku), z limitem kosztów.

Jakość lokalnego AI zależy od karty graficznej. Szczegóły i progi sprzętowe: [13-asystent-ai.md](funkcje/13-asystent-ai.md).

## 5. Etapy

Każdy etap kończy się PR-em: testy, zrzuty ekranu, opis. Ty oglądasz efekt i dopiero wtedy idziemy dalej.

**Stan (12.10.2026):** zbudowane etapy 0, 1, 2, 4 i 5 (asystent AI na Ollamie). Część dodatków jest częściowa – dokładne listy mają kolumny „Status” w [kalendarzu](funkcje/02-kalendarz.md), [asystencie AI](funkcje/13-asystent-ai.md) i [40 punktach](funkcje/40-punktow.md). Następne są etapy 3 i 6 (konta Google / Outlook / Proton, synchronizacja kalendarzy, poczta, zobowiązania), które podłączysz własnymi kontami.

| Etap | Zakres | Gotowe, gdy |
|---|---|---|
| **0. Fundament** | szkielet backendu i panelu (dane demo), zegar, pogoda, statusy, logowanie (hasło + passkey), ustawienia z historią, `install.ps1` + usługa Windows, Tailscale + PWA, API z `/docs` | panel na komputerze i telefonie wygląda jak mockup, a asystent sam wstaje po restarcie |
| **1. Grafik** | pełny My Shift Planner + elastyczność ([spec §2](spec-shift-planner.md)), alarmy ntfy z wyprzedzeniem, „Jutro: …”, wypłata, raporty, święta UK, udostępnianie, backup, offline w telefonie, grafik w 5 miejscach panelu | cała lista ze spec §2.1 ma ✅, a Twój grafik jest wpisany przez Ciebie |
| **2. Kalendarz własny** | wszystkie widoki, wydarzenia, pełna cykliczność, cykle wg grafiku, przypomnienia, szablony, kategorie, kolizje, statystyki, udostępnianie, subskrypcje `.ics`, **CalDAV w telefonie (z widżetami)**, Ctrl+K i szybkie dodawanie | wydarzenie dodane w telefonie jest w panelu i odwrotnie; seria z wyjątkiem przechodzi zmianę czasu i eksport bez zmian |
| **3. Integracje kalendarzy i wideo** | ekran „Konta”, **Google Calendar dwukierunkowo**, Outlook dwukierunkowo, CalDAV (iCloud itd.), odpowiedzi na zaproszenia, **import grafiku z My Shift Planner** (rozpoznanie wzorca), karta Next Meeting, **Zoom / Meet / Teams: „Dołącz” i tworzenie spotkań** | po 100 cyklach synchronizacji zero duplikatów; wzorzec z My Shift Planner rozpoznany poprawnie |
| **4. Zadania, projekty i planer** | własny system zadań i projektów na poziomie enterprise (widoki, Gantt, automatyzacje, GTD, nawyki, cele), **zadania w telefonie (CalDAV)**, wtyczki Todoist / To Do / Google Tasks (synchronizacja albo migracja), planer (dostępność, auto-planowanie, Smart Planning z „Apply”), szukanie terminu | zadanie z telefonu i z Todoist jest w asystencie i odwrotnie, bez duplikatów; planer nigdy nie planuje na zmianie ani we śnie |
| **5. Asystent AI** | **lokalne AI na Twojej Ollamie** (wspólnej z AEGIS), model dobrany testem na RTX 4060 Ti 16 GB, czat, polecenia → podgląd → zatwierdzenie, uprawnienia, dziennik, briefing względem zmiany, pełne powiadomienia, grafik czatem i ze zdjęcia, opcjonalna chmura z limitem | ≥ 95% poprawnych podglądów poleceń w testach; w trybie lokalnym zero ruchu do AI w chmurze |
| **6. Poczta i zobowiązania** | Gmail, Outlook, IMAP, Proton (opcja A/B), jedna skrzynka, filtr bez AI, klasyfikacja lokalna, zobowiązania, szkice → zatwierdzenie, cofnij wysłanie, testy prompt injection | żaden mail nie wychodzi bez zgody; złośliwy mail niczego nie uruchamia |
| **7. Spotkania, kontakty, notatki** | przygotowanie i ustalenia spotkań, transkrypcje z Zoom/Meet albo lokalnie za zgodą, scalone kontakty (CardDAV), notatki, dokumenty, OCR, wyszukiwanie po wszystkim | „co obiecałem Jamesowi?” zwraca odpowiedź ze źródłami z różnych kont |
| **8. Głos, pamięć, okno desktop** | mikrofon PL/EN lokalnie, pamięć z edycją, okno Tauri bez ramki jak na mockupie, zasobnik | rozmowa głosowa obsługuje kontekst; każdy zapamiętany fakt da się zobaczyć i usunąć |
| **9. Utwardzenie i dodatki** | przegląd bezpieczeństwa, test przywracania, przycisk „Aktualizuj”, strumień zdarzeń i dokumentacja dla AEGIS, opcjonalna strona rezerwacji (jak Calendly) | odtworzenie z kopii nie dubluje działań; masz instrukcję podłączenia AEGIS |
| **10. Agenci, research, automatyzacje** | wyszukiwanie w internecie (lokalny SearXNG), research z cytatami, wyspecjalizowani agenci z własnymi uprawnieniami, kolejka zadań agentów, automatyzacje „gdy… to…”, pomoc w decyzjach i „co jeśli” ([AGT](funkcje/25-agenci-research-automatyzacje.md)) | research kończy się raportem ze źródłami; żaden agent nie wykona działania zewnętrznego bez uprawnienia |
| **11. Wiadomości i telefon** | Telegram (bot i konto), aplikacja towarzysząca na Androida (SMS, powiadomienia komunikatorów, sen z Health Connect, lokalizacja na życzenie), jedna skrzynka wiadomości ([WIA](funkcje/19-wiadomosci.md)) | prośba z Telegrama/SMS ląduje w zobowiązaniach, odpowiedź wychodzi po zatwierdzeniu |
| **12. Finanse** | import wyciągów, kategorie, budżet, rachunki i subskrypcje z przypomnieniami, wypłata z grafiku vs przelew, prognoza salda, cele oszczędnościowe ([FIN](funkcje/20-finanse.md)) | wyciąg CSV daje skategoryzowane wydatki i wykryte subskrypcje |
| **13. Zdrowie** | wizyty, leki z przypomnieniami dopasowanymi do zmian, sen i aktywność, rytm przy nockach ([ZDR](funkcje/21-zdrowie.md)) | lek „rano” przypomina się po przebudzeniu, także po nocce |
| **14. Podróże** | rezerwacje z maili, plan podróży, dojazdy, dokumenty, pakowanie ([POD](funkcje/22-podroze.md)) | potwierdzenie lotu tworzy plan z poprawnymi strefami czasowymi |
| **15. Dom, rodzina, zakupy** | konta domowników z ograniczonym dostępem, wspólne kalendarze, obowiązki z rotacją, listy, zamówienia, zwroty, gwarancje ([DOM](funkcje/24-dom-rodzina.md), [ZAK](funkcje/23-zakupy.md)) | partner widzi tylko to, co udostępnisz |

Kolejność jest celowa:
- etapy 0–2 dają panel, grafik i własny kalendarz bez żadnych kont ani AI;
- etap 3 podłącza Google, żeby nie było okresu z dwoma kalendarzami;
- etap 4 przejmuje Todoist.

## 6. Pokrycie researchu

| Silnik z researchu (R2) | Gdzie | Etap |
|---|---|---|
| E01 Identity · E02 Source Registry · E03 Connector Manager · E04 Synchronization | System, Konta i integracje | 0, 3 |
| E05 Calendar | Kalendarz | 2, 3 |
| E06 Task · E07 Project | Zadania | 4 |
| E08 Time Intelligence · E09 Priority | Grafik + Planer | 1, 4 |
| E10 Communication · E11 Commitment | Poczta + Zobowiązania | 6 |
| E12 Meeting · E13 Contacts · E14 Documents | Spotkania, Kontakty, Notatki i dokumenty | 3, 7 |
| E15 Memory · E16 Context Graph | Pamięć + powiązania obiektów | 4, 8 |
| E17 Cognitive Planner | Asystent AI | 5 |
| E18 Workflow · E19 Action Execution | zadania w tle, kolejka zatwierdzeń, wykonawca z idempotencją | 3, 5 |
| E20 Notification · E21 Proactive | Powiadomienia, Briefing | 1, 5 |
| E22 Voice | Głos | 8 |
| E23 Governance & Security | Bezpieczeństwo | 0, 5, 9 |
| E24 Observability & Recovery | System (statusy, backup, przywracanie) | 0, 1, 9 |
| E25 Shift Planner (nowy) | Grafik | 1 |

## 7. Ryzyka

| Ryzyko | Jak je ograniczam |
|---|---|
| Degradacja procesora i7-13700K (Vmin Shift) | BIOS z mikrokodem ≥ 0x12F, profil Intel Default Settings, monitor temperatur ([sprzęt](sprzet.md)) |
| Niestabilna pamięć przy wyższych prędkościach | RAM zostaje na 5600 MT/s, bez dokładania zapasowych zestawów |
| Komputer wyłączony / restart Windows | usługa wstaje sama, alarmy zaplanowane w ntfy, kalendarz w telefonie przez CalDAV (§2.2) |
| Słaby sprzęt dla lokalnego AI | mniejszy model do klasyfikacji w tle; chmura tylko dla wybranych zadań z limitem; reszta asystenta działa bez AI |
| Wygasłe logowanie do konta | status konta, powiadomienie „zaloguj ponownie”, tryb produkcyjny Google |
| Synchronizacja dwukierunkowa tworzy duplikaty | powiązania ID + wersje, klucze idempotencji, test 100 cykli |
| Darmowy Proton | opcja A (ręczne przekazywanie) albo B (Mail Plus) |
| Konto firmowe Outlook blokuje aplikacje | zgoda administratora albo IMAP / link `.ics` |
| Awaria dysku | nocny backup poza dyskiem systemowym + test przywracania |
| Złośliwy mail | treść = dane, uprawnienia, zatwierdzenia, testy |

## 8. Czego jeszcze potrzebuję
Nic, żeby zacząć etapy 0–4. Przed etapem 5 (AI):
- wynik `ollama list` (żeby nie dublować modeli AEGIS),
- lista dysków (polecenie w [sprzet.md](sprzet.md)), potrzebna do ustawienia kopii zapasowych,
- najlepiej już po aktualizacji BIOS (mikrokod ≥ 0x12F).
