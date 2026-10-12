# E25 Shift Planner: grafik zmianowy w kalendarzu asystenta

Status: **specyfikacja + rdzeń zaimplementowany** (`shift_planner/`). Uzupełnia research R2: rozwija jednolinijkowy `ShiftCalendar` z §7 w pełny silnik.

## 1. Cel

Kalendarz asystenta ma umieć to, co **My Shift Planner**, czyli ustawić grafik typu „4 na 4” w kilka sekund, nanieść go na kalendarz i obsłużyć zamiany, urlopy i nadgodziny. Do tego dochodzi to, czego taka aplikacja nie zrobi: grafik staje się **źródłem dostępności** dla całego asystenta. Na jego podstawie asystent planuje spotkania i zadania, ustawia porę briefingu i ciszę po nocce.

## 2. Funkcje

| Funkcja | My Shift Planner | Asystent | Etap |
|---|---|---|---|
| Własne rodzaje zmian (kod, nazwa, godziny, przerwa, kolor) | ✅ | ✅ `ShiftType` | 1 ✅ |
| Wzorce rotacji: 4 na 4, DuPont, własne | ✅ | ✅ 8 gotowych + dowolny zapis `"2D 2N 4O"` | 1 ✅ |
| Nocki przez północ | ✅ | ✅ należą do dnia rozpoczęcia | 1 ✅ |
| Poprawne godziny przy zmianie czasu (13 h / 11 h) | ? | ✅ liczone w UTC | 1 ✅ |
| Zamiana dnia, urlop, L4 | ✅ | ✅ `Override(REPLACE)` | 1 ✅ |
| Nadgodziny (druga zmiana w dniu) | ✅ | ✅ `Override(ADD)` | 1 ✅ |
| Zmiana grafiku od daty bez psucia historii | częściowo | ✅ wersje `Roster` (`valid_from`/`valid_to`) | 1 ✅ |
| Podsumowanie godzin | ✅ | ✅ `summarize()` | 1 ✅ |
| Ostrzeżenie o zbyt krótkim odpoczynku (<11 h) | ❌ | ✅ `rest_violations()` | 1 ✅ |
| Eksport do Google/Apple/Outlook | ✅ (Pro: synchronizacja) | ✅ plik `.ics` ze stałymi UID | 1 ✅ |
| Wynagrodzenie (stawka, dodatek nocny/weekendowy/świąteczny) | ✅ | 📋 §9 | 2 |
| Bezpośredni zapis do Google Calendar przez API | — | 📋 §8 | 2 |
| Alarm przed zmianą | ✅ | 📋 przez Notification Engine | 4 |
| Notatki do dnia | ✅ | 📋 pole `note` jest, brak UI | 2 |
| Kilka grafików (np. partnera) i porównanie | ✅ | 📋 kilka `Roster` z różnym `roster_id` | 3 |
| Pytania głosowe/tekstowe o grafik | ❌ | 📋 §7 | 3 |
| Planowanie spotkań i zadań wokół zmian | ❌ | 📋 §6 | 3 |

✅ zrobione · 📋 zaplanowane

## 3. Model danych

```
ShiftType       code (A–Z), name, start, end, break_minutes   # start/end puste = dzień bez pracy (O, U, C)
RotationPattern name, cycle[]                                 # np. D D N N O O O O
Roster          roster_id, pattern, shift_types[], anchor, tz, valid_from, valid_to
Override        day, code, mode (REPLACE | ADD), note
ShiftInstance   roster_id, day, shift, start, end, source (pattern | override), note   # wyliczane, nie zapisywane
```

Zasady:
- **`anchor`** to dzień, w którym przypada pierwszy element cyklu. Kod na dzień `d` to `cycle[(d − anchor) mod len(cycle)]`. Działa też dla dni przed kotwicą.
- **Dzień grafiku** to dzień *rozpoczęcia* zmiany. Nocka 18:00–06:00 z 22.10 należy do 22.10, choć kończy się 23.10.
- **Zmiana grafiku od daty X** oznacza nowy `Roster` z `valid_from = X`, a poprzedni dostaje `valid_to = X − 1`. Wersje nie mogą się nakładać. Przeszłe zmiany zostają nietknięte.
- **Wyjątki** mają pierwszeństwo przed wzorcem. Na dzień przypada najwyżej jedno `REPLACE`, a `ADD` dodaje tylko zmiany robocze.
- **Instancje są wyliczane** z wzorca i wyjątków, więc w bazie trzymamy tylko `Roster` i `Override`. Dzięki temu zmiana wzorca nie wymaga przepisywania setek wierszy.

Docelowy schemat SQLite:

```sql
CREATE TABLE shift_types (
  roster_id TEXT NOT NULL, code TEXT NOT NULL CHECK (length(code) = 1),
  name TEXT NOT NULL, start_local TEXT, end_local TEXT,
  break_minutes INTEGER NOT NULL DEFAULT 0, color TEXT,
  PRIMARY KEY (roster_id, code)
);
CREATE TABLE rosters (
  roster_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, cycle TEXT NOT NULL,
  anchor DATE NOT NULL, tz TEXT NOT NULL,
  valid_from DATE NOT NULL, valid_to DATE,
  created_at TIMESTAMP NOT NULL
);
CREATE TABLE shift_overrides (
  override_id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, day DATE NOT NULL,
  code TEXT NOT NULL, mode TEXT NOT NULL CHECK (mode IN ('replace', 'add')),
  note TEXT, source_ref TEXT,          -- np. wiadomość, z której wynikła zamiana
  created_at TIMESTAMP NOT NULL
);
CREATE UNIQUE INDEX one_replace_per_day ON shift_overrides(owner_id, day) WHERE mode = 'replace';
```

## 4. Czas: przypadki, które muszą działać

| Przypadek | Zachowanie | Test |
|---|---|---|
| Nocka przez północ (`end <= start`) | koniec następnego dnia | `test_night_shift_belongs_to_start_day_and_ends_next_day` |
| Nocka 24→25.10.2026 (Londyn, zegar −1 h) | trwa **13 h** | `test_night_shift_over_autumn_clock_change_lasts_13_hours` |
| Nocka 27→28.03.2027 (zegar +1 h) | trwa **11 h** | `test_night_shift_over_spring_clock_change_lasts_11_hours` |
| Start w nieistniejącej godzinie (01:30 w dniu przejścia na czas letni) | przesunięty za lukę, na 02:30 | `test_nonexistent_start_time_moves_past_the_gap` |
| Godzina niejednoznaczna (01:30 przy cofnięciu zegara) | pierwsze wystąpienie (`fold=0`) | — |
| Liczenie długości | zawsze w UTC, bo odejmowanie `datetime` z tym samym `tzinfo` ignoruje DST | j.w. |

Strefa jest polem grafiku (`tz`), a nie systemu. Wyjazd do Polski nie przesuwa londyńskich zmian.

## 5. Gotowe wzorce

| Klucz | Cykl | Opis |
|---|---|---|
| `4na4` | `4D 4O` | 4 dni pracy, 4 wolne |
| `4na4-dn` | `2D 2N 4O` | 2 dni, 2 noce, 4 wolne (częsty „4 on 4 off” w UK) |
| `4na4-rot` | `4D 4O 4N 4O` | rotacja bloków dziennych i nocnych (16 dni) |
| `3na3` | `3D 3O` | 3 na 3 |
| `2na2` | `2D 2O` | 2 na 2 |
| `pitman` | `2D 2O 3D 2O 2D 3O` | Pitman 2-2-3 (14 dni) |
| `dupont` | `4N 3O 3D 1O 3N 3O 4D 7O` | DuPont (28 dni) |
| `5na2` | `5D 2O` | zwykły tydzień (kotwica w poniedziałek) |

Każdy inny układ zapisujesz wprost, np. `"3D 1O 3N 5O"`, `"DDNNOOOO"` albo z własnymi kodami: `"2E 2L 2N 4O"` (E = ranna, L = popołudniowa).

## 6. Integracja z resztą asystenta

| Silnik (research R2) | Co bierze z grafiku |
|---|---|
| **E05 Calendar** | Zmiany to wydarzenia **HARD**: agent nigdy ich nie przesuwa. Trzymane w osobnym kalendarzu „Grafik”, `source_of_truth = local`. |
| **E08 Time Intelligence** | `Availability = doba − zmiany − dojazd − okno snu`. Po nocce domyślne okno snu to 08:00–15:00 (konfigurowalne). Dzień „O” po nocce nie jest pełnym wolnym dniem. |
| **E09 Priority / planner** | Zadania wymagające skupienia trafiają na dni wolne, nie na dzień po nocce. Krótkie zadania mogą trafić przed zmianę. |
| **E12 Meetings** | Propozycje terminów pomijają zmiany, okna snu i dzień po ostatniej nocce. |
| **E20 Notifications** | Cisza podczas zmiany i w oknie snu (krytyczne alerty idą osobną ścieżką eskalacji). Alarm X minut przed zmianą. |
| **Briefing** | Godzina briefingu liczona względem zmiany (np. 60 min przed startem), a nie stała 7:00. |
| **E11 Commitments / E10 Mail** | Wiadomość „weźmiesz za mnie sobotnią nockę?” to *prośba*, a nie zamiana. `Override` powstaje dopiero po Twoim potwierdzeniu, z `source_ref` do wiadomości. |

## 7. Polecenia (głos / tekst)

| Polecenie | Intencja → wynik |
|---|---|
| „Ustaw mi grafik 4 na 4 od środy, dni 6–18, noce 18–6” | `ROSTER_CREATE` → podgląd 2 tygodni → potwierdzenie → zapis |
| „Od listopada przechodzę na 3 na 3” | `ROSTER_VERSION` → nowy `Roster` od 1.11, stary kończy się 31.10 |
| „W sobotę biorę nockę za Tomka” | `OVERRIDE(ADD/REPLACE, N)` + notatka |
| „Wpisz urlop 24–31 grudnia” | 8 × `OVERRIDE(REPLACE, U)` |
| „Kiedy mam następny wolny weekend?” | zapytanie o dni sob+nd z kodem nieroboczym |
| „Ile godzin zrobiłem w październiku?” | `summarize()` za miesiąc |
| „Czy mogę umówić dentystę na 22-go o 10?” | sprawdzenie zmian + okna snu → tak/nie z powodem |

Przykład wyniku z LLM (structured output, walidowany przed zapisem):

```json
{
  "intent": "ROSTER_CREATE",
  "pattern": "2D 2N 4O",
  "anchor": "2026-10-14",
  "shift_types": [
    {"code": "D", "start": "06:00", "end": "18:00", "break_minutes": 30},
    {"code": "N", "start": "18:00", "end": "06:00", "break_minutes": 30}
  ],
  "tz": "Europe/London",
  "execution_authority": "PREVIEW_ONLY"
}
```

## 8. Synchronizacja z Google Calendar

- **Etap 1 (gotowe):** plik `.ics` do jednorazowego importu do osobnego kalendarza „Grafik”. Czasy są w UTC, a UID jest stały (`{roster}-{RRRRMMDD}-{źródło}-{kod}`).
- **Etap 2:** zapis przez Calendar API do kalendarza „Grafik” utworzonego przez asystenta:
  - deterministyczne ID zdarzenia (base32hex, `a–v0–9`), np. hash z `roster_id + dzień + źródło + kod`. Ponowne wysłanie nie tworzy duplikatu, tylko aktualizuje zdarzenie,
  - okno publikacji: od dziś do +90 dni, odświeżane codziennie i po każdej zmianie `Roster`/`Override`,
  - porównanie zbiorów ID (lokalnie vs Google): brakujące wstawić, zmienione zaktualizować, nadmiarowe usunąć, **wyłącznie w kalendarzu „Grafik”**,
  - zmiany ręczne w Google w tym kalendarzu są nadpisywane, bo źródłem prawdy jest grafik lokalny. Asystent informuje o tym przy konfiguracji.
- Alternatywa bez OAuth: subskrypcja URL do pliku `.ics` serwowanego przez asystenta. Google odświeża ją jednak rzadko (nawet co kilkanaście godzin).

## 9. Statystyki i wynagrodzenie (etap 2)

Konfiguracja: stawka bazowa, dodatek nocny (godziny np. 22:00–06:00), weekendowy, świąteczny i za nadgodziny. Święta w UK pobieramy z `https://www.gov.uk/bank-holidays.json`, w PL liczymy algorytmem. Godziny nocne liczymy z dokładnością do minuty i w UTC, więc nocka z 13 h daje 13 h do wypłaty. Raport: godziny, liczba nocek i weekendów, nadgodziny, urlop wykorzystany i pozostały, szacunek wypłaty brutto.

## 10. Ostrzeżenia (nie porada prawna)

| Reguła | Domyślnie | Źródło |
|---|---|---|
| Minimalny odpoczynek między zmianami | 11 h ✅ | UK Working Time Regulations; PL Kodeks pracy art. 132 |
| Odpoczynek tygodniowy | PL 35 h, UK 24 h / 7 dni | PL art. 133; UK WTR |
| Średnio ≤ 48 h tygodniowo | ostrzeżenie (UK, możliwy opt-out) | UK WTR |
| Kolejne nocki z rzędu | konfigurowalny próg | preferencja |

## 11. Testy akceptacyjne

| Scenariusz | Kryterium | Status |
|---|---|---|
| 4 na 4 przez 16 dni | `DDDDOOOO` × 2 | ✅ |
| Dni przed kotwicą | zgodne z cyklem | ✅ |
| Nocka przez północ, DST jesień/wiosna | 12 h / 13 h / 11 h | ✅ |
| Zamiana, urlop, nadgodziny | wyjątek wygrywa, `ADD` dokłada | ✅ |
| Dwie zamiany jednego dnia, nieznany kod | błąd walidacji | ✅ |
| Zmiana grafiku od daty | stare dni ze starej wersji, nowe z nowej | ✅ |
| Nakładające się wersje grafiku | błąd walidacji | ✅ |
| „Quick return” (nocka → dzień) | wykryte naruszenie 11 h | ✅ |
| `.ics`: CRLF, zawijanie 75 bajtów, escaping, stałe UID | zgodne z RFC 5545, czyta je biblioteka `icalendar` | ✅ |
| Ponowna publikacja do Google (etap 2) | zero duplikatów | 📋 |
| Spotkanie proponowane w dzień po nocce (etap 3) | odrzucone z podaniem powodu | 📋 |
| Powiadomienie w oknie snu (etap 4) | wstrzymane, krytyczne eskalowane | 📋 |
