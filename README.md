# Osobisty asystent

Prywatny asystent działający na Twoim komputerze w domu: grafik zmian (jak My Shift Planner, tylko z większą swobodą), a w kolejnych etapach własny kalendarz, zadania i projekty, poczta, spotkania, notatki i lokalne AI na Twojej Ollamie. Panel otwierasz na komputerze i w telefonie.

**Stan:** etap 0 (podstawa: serwer, logowanie, panel jak na mockupie, instalator) i etap 1 (grafik zmian, powiadomienia na telefon, kopie zapasowe) są gotowe. Pełny plan opisuje [`docs/plan-budowy.md`](docs/plan-budowy.md).

## Instalacja (Windows 11)

1. Zainstaluj Git i pobierz asystenta (PowerShell **jako administrator**):
   ```powershell
   winget install --id Git.Git -e
   git clone https://github.com/Maggiver27/osobisty_asystent.git C:\OsobistyAsystent
   cd C:\OsobistyAsystent
   powershell -ExecutionPolicy Bypass -File scripts\windows\install.ps1
   ```
   Instalator sam doinstaluje Pythona (przez `uv`) i Node (tylko do zbudowania panelu), zbuduje panel, przygotuje bazę w `C:\ProgramData\OsobistyAsystent` (dostęp tylko dla systemu i administratorów) i zarejestruje usługę Windows, która startuje razem z systemem. Na pulpicie pojawi się skrót **Osobisty asystent**.
   Opcje: `-Port 8765`, `-DataDir D:\Asystent`, `-Tailscale` (dostęp z telefonu, niżej), `-NoService`, `-NoShortcut`.
2. Otwórz skrót (albo http://127.0.0.1:8765) i ustaw hasło do panelu.

## Grafik zmian

**Grafik** → kreator: nazwa, rodzaje zmian (np. D 06:00–18:00, N 18:00–06:00, U urlop, C L4) i wzorzec. Możesz wybrać gotowy (4 na 4, 2-2-4, Pitman, DuPont…) albo wpisać własny, np. `2D 2N 4O`. Podgląd pokazuje dokładnie to, co trafi do grafiku.

- **Miesiąc / Rok / Lista**: kolory zmian, święta, notatki, ostrzeżenie o odpoczynku krótszym niż 11 h. „Drukuj / PDF” w widoku listy daje grafik na kartce.
- **Malowanie**: wybierasz zmianę i klikasz albo przeciągasz po dniach, także palcem na telefonie.
- **Klik w dzień**: zmiana zamiast wzorca albo dodatkowa (nadgodziny), zakres dat (urlop 24–31.12), inne godziny na jeden dzień (też pół dnia urlopu), zamiana z osobą, notatka z przypomnieniem.
- **Ustawienia grafiku**: rodzaje zmian (godziny, przerwy, alarmy, kolory, ikony, stawki, inne godziny w wybrane dni tygodnia), nowy wzorzec od wybranego dnia bez zmiany przeszłości, stawki z datą obowiązywania, pula urlopu, link subskrypcji `.ics`, eksport i import JSON.
- **Podsumowanie**: godziny, noce, weekendy, święta, nadgodziny, szacunek wypłaty brutto, CSV do Excela, urlop (ile zostało), zamiany („kto komu wisi”) i wspólne wolne dni z grafikiem partnera.
- **Historia**: każda zmiana w grafiku z przyciskiem „Cofnij”.

Na pulpicie grafik widać w pasku górnym („Na zmianie: Dzień do 18:00”), w briefingu, w „Dzisiejszym planie” i w karcie „Grafik, 14 dni”.

## Powiadomienia na telefon (ntfy)

1. Zainstaluj darmową aplikację **ntfy** (Google Play, F-Droid albo App Store).
2. W panelu: **Ustawienia → Powiadomienia na telefon** → przycisk losowania tematu → **Zapisz**.
3. W aplikacji ntfy dodaj subskrypcję tego tematu (serwer `ntfy.sh`), a potem w panelu kliknij **Wyślij test**.

Alarm przed zmianą ustawiasz osobno dla każdego rodzaju zmiany (Grafik → Ustawienia grafiku). Codziennie o wybranej godzinie dostaniesz powiadomienie „Jutro: Dzień 06:00–18:00”. Powiadomienia są wysyłane do ntfy z wyprzedzeniem do 3 dni, więc dojdą, nawet gdy komputer jest wyłączony. Każda zmiana w grafiku od razu poprawia albo odwołuje zaplanowane wiadomości.

Temat działa jak hasło, dlatego używaj wylosowanego. Treść powiadomień (godziny zmian) przechodzi przez serwer ntfy.sh. Jeśli chcesz to ograniczyć, możesz postawić własny serwer ntfy i wpisać jego adres oraz token w ustawieniach.

## Dostęp z telefonu (Tailscale)

1. Zainstaluj [Tailscale](https://tailscale.com/download) na komputerze i w telefonie i zaloguj się na to samo konto. W panelu administracyjnym Tailscale włącz **MagicDNS** i **HTTPS Certificates**.
2. Na komputerze (PowerShell jako administrator): `tailscale serve --bg 8765`. Możesz też uruchomić instalator z opcją `-Tailscale`.
3. W telefonie otwórz `https://<nazwa-komputera>.<twoja-sieć>.ts.net` i wybierz „Dodaj do ekranu głównego”. Panel działa wtedy jak aplikacja i pokazuje ostatnie dane także bez połączenia.

Panel jest widoczny tylko dla Twoich urządzeń w sieci Tailscale, nie w całym internecie.

**Grafik w kalendarzu telefonu:** link subskrypcji `.ics` (Grafik → Ustawienia grafiku → Udostępnianie) działa w aplikacjach, które pobierają kalendarz z samego telefonu: w Kalendarzu iPhone'a (Dodaj subskrypcję) albo na Androidzie przez ICSx⁵. Do Google Calendar wgrasz na razie plik `.ics` („Pobierz plik .ics”). Serwery Google nie widzą Twojego komputera, więc subskrypcja z Google nie zadziała. Pełna synchronizacja z Google przyjdzie w etapie 3.

## Kopie zapasowe

- Kopia całej bazy powstaje automatycznie raz na dobę, gdy komputer działa. Trzymanych jest 14 ostatnich (zmienisz w Ustawieniach → Kopie zapasowe), w `C:\ProgramData\OsobistyAsystent\backups`.
- Ustaw też **drugie miejsce**, np. `D:\Kopie\Asystent` albo folder OneDrive: każda kopia trafi również tam.
- W Ustawieniach możesz zrobić kopię ręcznie i pobrać dowolną kopię.
- **Przywracanie** (PowerShell jako administrator): `scripts\windows\restore.ps1` pokaże listę kopii, a `scripts\windows\restore.ps1 -Backup NAZWA_PLIKU` przywróci wybraną. Bieżąca baza zostanie najpierw zapisana jako kopia.
- Same grafiki zapiszesz też do pliku JSON (Grafik → Ustawienia grafiku → Kopia grafików).

## Aktualizacja i odinstalowanie

```powershell
cd C:\OsobistyAsystent
powershell -ExecutionPolicy Bypass -File scripts\windows\update.ps1     # kopia bazy, nowa wersja, migracje, restart
powershell -ExecutionPolicy Bypass -File scripts\windows\uninstall.ps1  # usługa i skróty; dane zostają (-RemoveData usuwa)
```

Jeśli po aktualizacji asystent nie wstanie, `update.ps1` sam wróci do poprzedniej wersji kodu i bazy.

## Dla programisty

```bash
python -m pip install -e ".[dev]"
python -m pytest                      # backend i rdzeń grafiku
python -m asystent serve              # serwer na http://127.0.0.1:8765

cd frontend
npm ci
npm run dev                           # panel z przekierowaniem /api do serwera
npm run typecheck && npm test && npm run build
npx playwright test                   # testy w przeglądarce: komputer i telefon
```

Inne polecenia serwera: `python -m asystent set-password` (nowe hasło z konsoli), `migrate`, `backup`, `restore PLIK`.
Rdzeń grafiku (`shift_planner/`) ma też własne polecenie: `python -m shift_planner --list-templates`.

## Dokumenty

- [`docs/plan-budowy.md`](docs/plan-budowy.md): architektura i etapy 0–15.
- [`docs/funkcje/`](docs/funkcje/README.md): opis ok. 450 funkcji w 26 modułach. Twoje 40 punktów rozpisuje [`40-punktow.md`](docs/funkcje/40-punktow.md).
- [`docs/spec-shift-planner.md`](docs/spec-shift-planner.md): grafik zmian i zgodność z My Shift Planner.
- [`docs/ocena-researchu.md`](docs/ocena-researchu.md): ocena researchu R1/R2.
- [`docs/sprzet.md`](docs/sprzet.md): komputer-serwer i zalecenia do pracy 24/7.
- [`docs/design/panel-mockup.webp`](docs/design/panel-mockup.webp): docelowy wygląd panelu.
