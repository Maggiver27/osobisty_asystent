# Osobisty asystent

Prywatny asystent działający na Twoim komputerze w domu: grafik zmian (jak My Shift Planner, tylko z większą swobodą), własny kalendarz, zadania i projekty z planerem oraz asystent AI na Twojej Ollamie. W kolejnych etapach dojdą konta (Google, Outlook, Proton), poczta, spotkania i notatki. Panel otwierasz na komputerze i w telefonie.

**Stan:** gotowe są etap 0 (podstawa: serwer, logowanie, panel jak na mockupie, instalator), etap 1 (grafik zmian, powiadomienia na telefon, kopie zapasowe), etap 2 (własny kalendarz, także w natywnej aplikacji telefonu), etap 4 (zadania, projekty, nawyki, cele, planer) i etap 5 (asystent AI na lokalnej Ollamie). Co dokładnie działa, a co jeszcze nie, pokazują kolumny „Status” w [`docs/funkcje/02-kalendarz.md`](docs/funkcje/02-kalendarz.md) , [`docs/funkcje/13-asystent-ai.md`](docs/funkcje/13-asystent-ai.md) i [`docs/funkcje/40-punktow.md`](docs/funkcje/40-punktow.md). Pełny plan opisuje [`docs/plan-budowy.md`](docs/plan-budowy.md).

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

## Kalendarz

**Kalendarz** w menu. Widoki: dzień, N dni (2–14), tydzień, tydzień roboczy, miesiąc, rok i agenda. Na komputerze działa przeciąganie i rozciąganie wydarzeń myszą. Na telefonie dotknięcie w siatce tworzy wydarzenie.

- **Szybkie dodawanie**: pole nad kalendarzem albo **Ctrl+K** z dowolnego miejsca (na telefonie lupa w górnym pasku). Przykłady: „jutro 15 dentysta 30 min”, „co drugi wtorek 18 siłownia #zdrowie”, „od 24 do 31 grudnia urlop”, „tomorrow 3pm call @Teams”. Zanim coś zapiszesz, zobaczysz podgląd.
- **Wydarzenie**: miejsce, link do spotkania (Meet / Zoom / Teams daje przycisk „Dołącz” na pulpicie), opis, kategoria, kolor, kilka przypomnień, uczestnicy, linki, bufor przed i po, odliczanie („Urlop za 10 dni” na pulpicie). Koniec może być w innej strefie czasowej (lot).
- **Powtarzanie**: codziennie, co N tygodni w wybrane dni, „3. wtorek miesiąca”, „ostatni piątek”, co rok albo własna reguła. Dostępny jest też tryb **wg grafiku**, np. „w każdy wolny dzień” albo „pierwszy dzień po nockach”. Takie wydarzenie samo się przesuwa, gdy zmienisz grafik. Zmieniając wydarzenie z serii, wybierasz: tylko to, to i następne, albo wszystkie.
- **Grafik i sen**: zmiany widać w siatce jako zablokowane pasy, a po nocce okno snu (ustawisz je w ustawieniach kalendarza). Wydarzenie, które na nie wchodzi, dostaje ⚠ kolizji.
- **Skróty**: T dziś, ←/→ albo K/J, D/X/W/R/M/Y/A widoki, N nowe wydarzenie, / szukaj, S statystyki.
- **Statystyki** (ikona wykresu): godziny według kategorii, kalendarza i dnia tygodnia z porównaniem do poprzedniego okresu, eksport CSV i „Drukuj / PDF”.
- **Ustawienia kalendarza** (ikona suwaków): kalendarze (kolor, domyślne przypomnienia, widoczność w telefonie), import i eksport `.ics`, link tylko do odczytu („szczegóły” albo „tylko zajętość”), subskrypcje z internetu (szkoła, sport), kategorie, szablony, kosz (30 dni) i historia zmian z „Cofnij”.

Przypomnienia z wydarzeń przychodzą na telefon przez ntfy (niżej), a w kalendarzu telefonu także jako zwykłe alarmy.

## Zadania i projekty

**Zadania** w menu. Działają jak kalendarz: wszystko dodajesz i zmieniasz sam, a telefon widzi je przez CalDAV (listy zadań w aplikacji kalendarza / Zadania).

- **Szybkie dodawanie**: „jutro 9 zadzwoń do Tomka p1 #Dom @telefon 15min”, „co 2 tygodnie podlać kwiaty”, „w każdy wolny dzień siłownia”, „po ukończeniu co 3 dni…”. Podgląd pokazuje, co zostało rozpoznane.
- **Widoki**: Skrzynka, Dziś, Nadchodzące, Mój dzień (z 3 najważniejszymi), Następne działania, Czekam na, Kiedyś / może, Zaległe; układ lista, tablica, tabela, macierz Eisenhowera, miesiąc i Gantt.
- **Filtry**: `dziś | zaległe & p1`, `#Dom & @telefon`, `7 dni & !@czekam`, `energia: niska` – zapisujesz je jako własne widoki.
- **Projekty**: sekcje, statusy, pola własne, limity WIP, zależności (FS/SS/FF z przerwą), Gantt ze ścieżką krytyczną, plan bazowy, raport (postęp, burndown, ryzyka), szablony.
- **Nawyki i cele**: passa i statystyki nawyków, cele z postępem z zadań; **przegląd tygodnia** krok po kroku.
- **Planer**: wolny czas wg grafiku (dojazd, sen po nocce, wydarzenia z buforami), propozycje bloków na kilka dni i „Zastosuj”, szukanie terminu („2 h w tym tygodniu”).
- **Ustawienia zadań**: godziny planera, reguły („gdy ukończone → …”), szablony, import z Todoist (token API albo CSV), eksport JSON / CSV / Markdown / `.ics`, kosz i historia z „Cofnij”.

## Asystent AI (lokalnie, na Twojej Ollamie)

**Asystent** w menu (albo okrągły przycisk w rogu, albo Ctrl+K → „Zapytaj asystenta”).

1. Zainstaluj [Ollamę](https://ollama.com) (jeśli używasz jej już z AEGIS, asystent korzysta z tej samej) i pobierz model, np.:
   ```powershell
   ollama pull qwen3:14b     # rozmowa i narzędzia
   ollama pull gemma3:12b    # odczyt grafiku ze zdjęcia
   ```
2. **Asystent → Ustawienia AI**: widać, czy Ollama działa i jakie modele są zainstalowane. Model możesz wybrać albo zostawić „Automatycznie”. Bielik też działa – z protokołem narzędzi „JSON”.
3. Pytaj zwykłym językiem, po polsku albo angielsku: „kiedy mam najbliższy wolny weekend?”, „ile zarobię w listopadzie?”, „dodaj zadanie kupić mleko na jutro”, „wpisz urlop 20–24 listopada”, „przypomnij mi jutro o 18 o leku”, „zaplanuj mi zadania na 3 dni”.

Asystent **tylko proponuje** zmiany. Pod odpowiedzią widzisz kartę z podglądem i przyciski **Zatwierdź / Odrzuć**. Uprawnienia ustawiasz osobno dla zadań, kalendarza, grafiku, planera, przypomnień i usuwania: **Wyłączone**, **Pytaj mnie** albo **Rób sam** (usuwanie zawsze wymaga zatwierdzenia). Każde działanie trafia do **Dziennika**, którego nie da się po cichu zmienić (przycisk „Sprawdź spójność”).

- **Grafik ze zdjęcia**: zdjęcie albo zrzut grafiku z pracy → model odczytuje dni i kody → widzisz różnice z obecnym grafikiem → zapisujesz zaznaczone dni.
- **Briefing dnia** w dymku na pulpicie: zmiana, zadania, wydarzenia, zaległe; opcjonalnie pisany przez AI.
- **Chmura (opcjonalnie)**: tryb „Hybryda” lub „Chmura” z Twoim kluczem API Anthropic, z miesięcznym limitem kosztów. Prywatne wydarzenia i zadania nie są wysyłane. Bez klucza nic nie wychodzi z komputera.
- **Sprawdzian modeli** na Twojej karcie: `python -m asystent ai-eval --model qwen3:14b --model gemma3:12b` (Windows: `C:\OsobistyAsystent\.venv\Scripts\python -m asystent ai-eval …`). Pokazuje, który model najlepiej rozumie polecenia i jak szybko odpowiada.

Adres Ollamy zmienisz zmienną środowiskową `ASYSTENT_OLLAMA_URL` (domyślnie `http://127.0.0.1:11434`).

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

**Kalendarz w aplikacji telefonu (CalDAV, w obie strony):** Twoje kalendarze z asystenta pojawią się w zwykłym kalendarzu telefonu i w jego widżetach. To, co dodasz w telefonie, trafi do asystenta.

1. Panel → **Kalendarz → Ustawienia kalendarza → Kalendarz w telefonie** → wpisz nazwę telefonu → **Utwórz hasło aplikacji** (pokaże się tylko raz).
2. **Android:** zainstaluj **DAVx⁵** → „Zaloguj się adresem URL i nazwą użytkownika” → adres `https://<nazwa-komputera>.<twoja-sieć>.ts.net/dav/`, użytkownik `asystent`, hasło aplikacji → zaznacz kalendarze.
   **iPhone:** Ustawienia → Kalendarz → Konta → Dodaj konto → Inne → **Dodaj konto CalDAV** → serwer `<nazwa-komputera>.<twoja-sieć>.ts.net`, użytkownik `asystent`, hasło aplikacji.
3. Telefon synchronizuje się, gdy ma połączenie z Tailscale. Bez połączenia pokazuje ostatni stan, a Twoje zmiany wyśle później.

Każdy telefon ma osobne hasło aplikacji, które możesz w każdej chwili odwołać. W ustawieniach kalendarza wybierzesz też, które kalendarze mają być widoczne w telefonie.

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

Inne polecenia serwera: `python -m asystent set-password` (nowe hasło z konsoli), `migrate`, `backup`, `restore PLIK`, `ai-eval [--model M]` (sprawdzian modeli AI).
Rdzeń grafiku (`shift_planner/`) ma też własne polecenie: `python -m shift_planner --list-templates`.

## Dokumenty

- [`docs/plan-budowy.md`](docs/plan-budowy.md): architektura i etapy 0–15.
- [`docs/funkcje/`](docs/funkcje/README.md): opis ok. 450 funkcji w 26 modułach. Twoje 40 punktów rozpisuje [`40-punktow.md`](docs/funkcje/40-punktow.md).
- [`docs/spec-shift-planner.md`](docs/spec-shift-planner.md): grafik zmian i zgodność z My Shift Planner.
- [`docs/ocena-researchu.md`](docs/ocena-researchu.md): ocena researchu R1/R2.
- [`docs/sprzet.md`](docs/sprzet.md): komputer-serwer i zalecenia do pracy 24/7.
- [`docs/design/panel-mockup.webp`](docs/design/panel-mockup.webp): docelowy wygląd panelu.
