# Ocena researchu „Osobisty asystent” (R1 + R2 enterprise)

Data oceny: 12.10.2026. Oceniany dokument: `osobisty_assystent_research.docx`. Składa się z dwóch części: R1 (przegląd, 16 sekcji) i R2 „Enterprise Deep Research” (28 sekcji).

## Werdykt w skrócie

| Kryterium | Ocena | Komentarz |
|---|---|---|
| Poprawność merytoryczna | **dobra** | Zasady architektury, synchronizacji, bezpieczeństwa i obsługi czasu są poprawne. Sprawdzone fakty się zgadzają. |
| Kompletność dla Ciebie | **średnia** | Praca zmianowa pojawia się tylko w paru zdaniach. Nie wiadomo, jakich kont, telefonu ani jakiego modelu AI używasz. |
| Wykonalność (czy da się to zbudować) | **słaba** | 24 silniki, 11 warstw, Temporal, LangGraph, OPA, Neo4j i pgvector to za dużo dla projektu jednej osoby. Brakuje MVP i konkretnych decyzji. |
| Źródła | **słabe** | Odnośniki zginęły przy eksporcie (zostały same „+1” i „+2”). Nie ma ani jednego URL. |

**Wniosek:** research nadaje się jako **architektura referencyjna**, czyli opis tego, *jak powinno być docelowo*. Nie nadaje się jako **plan budowy**. Brakuje wersji minimalnej, konkretnych technologii i grafiku zmianowego, który dla Ciebie jest kręgosłupem kalendarza. Dopisałem to w tym repo:
- [`docs/spec-shift-planner.md`](spec-shift-planner.md): specyfikacja grafiku zmianowego w stylu My Shift Planner,
- [`shift_planner/`](../shift_planner): działający rdzeń rotacji (4 na 4 itd.) z eksportem do Google Calendar.

---

## Co jest dobre i warto zostawić

1. **„AI interpretuje, deterministyczne silniki wykonują”** (R1 §3, R2 §11). Przepływ `LLM Plan → walidacja schematu → weryfikacja źródeł → polityka → ActionBus` to dziś najlepsza praktyka. Model nigdy nie wysyła maila „bo tak wyszło z tekstu”.
2. **Commitment Engine** (R1 §4, R2 §8). Rozróżnia prośbę („czy możesz…?”), propozycję warunkową i własną deklarację. Tego nie robi żaden z wymienionych produktów, a to chroni przed przypisaniem Ci zobowiązań, których nie przyjąłeś.
3. **Synchronizacja** (R2 §4). `syncToken` w Google Calendar, `deltaLink` w Microsoft Graph, `historyId` w Gmailu i zasada „kursor zatwierdzamy dopiero po zapisaniu całej partii” są zgodne z dokumentacją. Poprawny jest też pełny resync przy HTTP 404 dla zbyt starego `historyId`.
4. **Uczciwy opis granicy exactly-once** (R2 §13). `UNCERTAIN_OUTCOME → QUERY_PROVIDER → MATCH_EXISTING_EFFECT` to właściwy sposób, żeby po awarii sieci nie powstało drugie spotkanie.
5. **Czas** (R2 §5). Półotwarte przedziały, strefy IANA, RRULE obsługiwane biblioteką zamiast własnego parsera. Przykład z niejednoznaczną godziną 01:30 25.10.2026 w Londynie jest poprawny: tego dnia zegar cofa się z 02:00 BST na 01:00 GMT.
6. **Autonomia L0–L4 przyznawana osobno na konto i operację** oraz traktowanie treści maili jako niezaufanych danych (ochrona przed prompt injection).
7. **Zweryfikowane fakty:** Clockwise rzeczywiście zakończył działalność 27.03.2026 (zespół przeszedł do Salesforce). Proton Mail Bridge wymaga płatnego planu. Darmowe n8n działa na licencji Sustainable Use License.

## Co jest słabe i co poprawić

### 1. Brak MVP i konkretnych decyzji (najważniejsze)
Prawie każdy temat kończy się statusem `UNDETERMINED`, `DIAGNOSTIC_REQUIRED` albo „do weryfikacji”. Dokument opisuje 24 silniki i 11 warstw, ale nigdzie nie mówi, **co zbudować najpierw, żeby za 2–3 tygodnie mieć działające narzędzie**. Przy jednym użytkowniku taki projekt łatwo utknąć na etapie architektury.

Proponowany stos dla MVP. Każdy element da się później wymienić:

| Warstwa | Research proponuje | Proponuję na start | Dlaczego |
|---|---|---|---|
| Baza | PostgreSQL + Neo4j + pgvector/Qdrant | **SQLite** (tabele `nodes`/`edges` jako graf) | Jeden plik i zero administracji. Research sam przyznaje, że osobna baza grafowa nie jest konieczna. |
| Trwałe procesy | Temporal | **tabela zadań w SQLite + APScheduler** | Temporal ma sens dopiero przy wielu długich procesach. |
| Agent | LangGraph | **zwykłe wywołania LLM ze structured output** | Mniej warstw do debugowania. |
| Polityki | OPA/Rego, Cedar | **reguły w Pythonie + tabela uprawnień** | Przy jednym użytkowniku Rego jest przerostem formy. |
| API/UI | FastAPI + „istniejący framework UI” | **FastAPI + prosty panel web (PWA na telefon)** | W pracy zmianowej to telefon jest pod ręką, a nie komputer. |
| Powiadomienia | brak konkretu | **ntfy albo bot Telegram** | Push na telefon bez pisania aplikacji mobilnej. |

### 2. Praca zmianowa potraktowana marginalnie
Grafik pojawia się tylko jako „praca zmianowa” w §1, jedna linijka `ShiftCalendar` w `TimeModel` (R2 §7) i zdanie o odpoczynku po nocce (R1 §10). Przy systemie 4 na 4 **grafik wyznacza dostępność**: od niego zależy, kiedy można umówić spotkanie, kiedy wysłać briefing, kiedy wyciszyć powiadomienia i na kiedy planować zadania. Brakuje:
- wzorców rotacji (4 na 4, 2 dni + 2 noce + 4 wolne, Pitman, DuPont, własne),
- nocek przechodzących przez północ i zasady, do którego dnia należą,
- zmiany czasu: nocka 24/25.10.2026 trwa **13 h**, a 27/28.03.2027 **11 h**, co wpływa na godziny i wypłatę,
- wyjątków (zamiana, nadgodziny, urlop, L4) i zmiany grafiku od danej daty bez przepisywania historii,
- statystyk godzin i wynagrodzenia, ostrzeżeń o zbyt krótkim odpoczynku, eksportu do Google Calendar.

Całość opisuje **[spec-shift-planner.md](spec-shift-planner.md)** (nowy silnik **E25 Shift Planner**). Rdzeń jest już zaimplementowany.

### 3. Brak decyzji o modelu AI i kosztach
Nie wiadomo, czy LLM ma działać przez API (np. Claude albo inny dostawca), lokalnie czy hybrydowo, ani ile to będzie kosztować miesięcznie. Sekcja „Głos” nie wybiera STT dla polskiego (dobrze sprawdza się np. Whisper). Te decyzje trzeba podjąć przed etapem 3.

### 4. Praktyczne pułapki Google, których brakuje
- **OAuth w trybie „Testing” wydaje refresh tokeny ważne 7 dni.** Asystent co tydzień „traci” dostęp. Dla prywatnego projektu trzeba przełączyć aplikację na „In production” i ponownie się zalogować. Przy wrażliwych zakresach (Gmail) Google pokaże ekran „niezweryfikowana aplikacja”, który dla własnego konta można zaakceptować. Szczegóły warto sprawdzić przy konfiguracji.
- **Google Calendar zwraca HTTP 410 Gone, gdy `syncToken` wygaśnie.** Wtedy trzeba wyczyścić stan i zrobić pełną synchronizację. Research opisuje tylko analogiczny przypadek Gmaila (404).
- Własne ID zdarzeń w Google Calendar (znaki base32hex: `a–v`, `0–9`, długość 5–1024) pozwalają tworzyć zdarzenia idempotentnie. To naturalne uzupełnienie §13 i wykorzystuje je specyfikacja grafiku.

### 5. Błędy i braki w przykładach kodu
- `schedule_tasks` (CP-SAT, R2 §7) **nie zwraca wyniku przy sukcesie**, bo funkcja kończy się bez `return`. Brakuje np. `return {tid: solver.value(s) for tid, s in starts.items()}`.
- `TaskState` (R2 §6) nie ma stanu `SUPERSEDED`, choć tekst go wymienia.
- Brakuje ostrzeżenia o pułapce Pythona: **odejmowanie dwóch `datetime` z tym samym `tzinfo` ignoruje zmianę czasu**. Nocka 19:00–07:00 w noc zmiany czasu wyjdzie wtedy jako 12 h zamiast 13 h. Trzeba liczyć w UTC. Rdzeń grafiku ma na to test.

### 6. Żargon procesowy zamiast treści
Wtręty typu `ANCHORING_ACKNOWLEDGED=YES`, `REPAIR_AUTHORITY=0`, `CONTRACT_SILENT` i „frozen authority” pochodzą z procesu AEGIS. W researchu technicznym tylko zaciemniają tekst. Lepiej oddzielić **research** (co i dlaczego) od **procedury akceptacji** (kto co zatwierdza).

### 7. Brak lokalnych realiów
- **Święta:** w UK są dostępne pod `https://www.gov.uk/bank-holidays.json`, w Polsce liczy się je algorytmem (Wielkanoc). Mają znaczenie dla stawek i dostępności.
- **Odpoczynek:** 11 h dobowo zarówno w UK (Working Time Regulations), jak i w PL (Kodeks pracy, art. 132). Tygodniowo w PL 35 h (art. 133), w UK 24 h na 7 dni. Asystent może ostrzegać o „quick return”.
- Stawki za noce, weekendy i święta, czyli dodatki zależne od umowy.

### 8. Niezweryfikowane założenia o kontach
Research zakłada Google, Microsoft, Proton i CalDAV jednocześnie. Trzeba spisać, **których kont faktycznie używasz** (Gmail? Proton? konto firmowe?), bo to wyznacza kolejność konektorów.

## Proponowana kolejność budowy

| Etap | Zakres | Daje Ci |
|---|---|---|
| **1** | Grafik zmianowy + eksport `.ics` (✅ rdzeń w repo) | Grafik 4 na 4 w Google Calendar od zaraz, bez logowania OAuth |
| 2 | Odczyt Google Calendar (`syncToken`, 410) + konflikty z grafikiem | Widzisz kolizje wydarzeń ze zmianami |
| 3 | Zadania + planowanie na dni wolne (najpierw heurystyka, CP-SAT później) | „Gdzie zmieszczę 2 h na X?” |
| 4 | Briefing dopasowany do zmiany + push na telefon + cisza po nocce | Proaktywność bez spamu |
| 5 | Poczta tylko do odczytu: prośby i zobowiązania | Commitment Engine z researchu |
| 6 | Działania z zatwierdzaniem (szkic → zgoda → wysyłka), głos | Poziomy L2–L3 |

## Źródła sprawdzone przy ocenie
- Zamknięcie Clockwise: <https://www.thestack.technology/clockwises-team-joins-salesforce-sunsetting-platform-as-they-go/>
- 7-dniowe tokeny w trybie Testing: <https://developers.google.com/health/setup>
- My Shift Planner, lista funkcji: <https://apps.apple.com/app/id645662133>
- Google Calendar, synchronizacja i 410: <https://developers.google.com/calendar/api/guides/sync>
- Gmail, synchronizacja: <https://developers.google.com/gmail/api/guides/sync>
- Microsoft Graph, delta query: <https://learn.microsoft.com/graph/delta-query-overview>
- RFC 5545 (iCalendar): <https://www.rfc-editor.org/rfc/rfc5545>
- Święta w UK (JSON): <https://www.gov.uk/bank-holidays.json>
