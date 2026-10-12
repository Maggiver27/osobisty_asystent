# osobisty_asystent

Osobisty asystent: kalendarz, grafik zmianowy, zadania, poczta, spotkania.

## Dokumenty
- [`docs/plan-budowy.md`](docs/plan-budowy.md): plan budowy całego asystenta (architektura, etapy 0–9).
- [`docs/funkcje/`](docs/funkcje/README.md): opis wszystkich funkcji, ok. 360 w 18 modułach.
- [`docs/ocena-researchu.md`](docs/ocena-researchu.md): ocena researchu R1/R2, czyli co zostawić, co poprawić i od czego zacząć.
- [`docs/spec-shift-planner.md`](docs/spec-shift-planner.md): specyfikacja grafiku zmianowego (4 na 4 itd.), pełna lista funkcji My Shift Planner.
- [`docs/sprzet.md`](docs/sprzet.md): komputer-serwer (i7-13700K, RTX 4060 Ti 16 GB, 48 GB) i zalecenia do pracy 24/7.
- [`docs/design/panel-mockup.webp`](docs/design/panel-mockup.webp): docelowy wygląd panelu.

## Grafik zmianowy (`shift_planner/`)

Wymaga Pythona 3.11+. Na Windows potrzebna jest baza stref czasowych (`tzdata`), którą instaluje pierwsza komenda poniżej.

**Windows 11 (PowerShell):**

```powershell
py -m pip install -e .
py -m shift_planner --pattern 4na4-dn --anchor 2026-10-14 --shift D=06:00-18:00/30 --shift N=18:00-06:00/30 --to 2027-01-31 --ics grafik.ics
```

**Linux / macOS:**

```bash
# gotowe wzorce
python -m shift_planner --list-templates

# 4 na 4 (2 dni, 2 noce, 4 wolne) od 14.10.2026 do końca stycznia, zapis do Google Calendar
python -m shift_planner --pattern 4na4-dn --anchor 2026-10-14 \
    --shift D=06:00-18:00/30 --shift N=18:00-06:00/30 \
    --to 2027-01-31 --swap 2026-12-24=U --extra 2026-10-25=D \
    --ics grafik.ics
```

- `--pattern`: klucz wzorca (`4na4`, `4na4-dn`, `4na4-rot`, `3na3`, `2na2`, `pitman`, `dupont`, `5na2`) albo własny cykl, np. `"3D 1O 3N 5O"`.
- `--anchor`: dzień, w którym zaczyna się cykl (pierwszy dzień bloku pracy).
- `--shift KOD=GG:MM-GG:MM/przerwa`: godziny zmiany. Jeśli koniec jest przed początkiem, zmiana kończy się następnego dnia.
- `--swap DATA=KOD`: zamiana dnia (`O` wolne, `U` urlop, `C` L4 albo inna zmiana).
- `--extra DATA=KOD`: dodatkowa zmiana (nadgodziny).
- `--tz`: strefa czasowa, domyślnie `Europe/London`.

Plik `.ics` zaimportujesz w Google Calendar: *Ustawienia → Importuj i eksportuj → Importuj*. Najlepiej do osobnego kalendarza „Grafik”.

## Testy

```bash
python -m unittest discover -s tests
```
