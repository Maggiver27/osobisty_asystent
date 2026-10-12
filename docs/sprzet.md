# Sprzęt: komputer-serwer asystenta

Stan z 12.10.2026, na podstawie Twojej specyfikacji (diagnostyka z października 2026). Ten sam komputer służy do rozwijania AEGIS.

## Podzespoły

| Komponent | Model | Status |
|---|---|---|
| Procesor | Intel Core i7-13700K, 16 rdzeni (8P + 8E), 24 wątki | potwierdzony |
| Płyta główna | MSI MAG Z790 TOMAHAWK WIFI (MS-7D91) | potwierdzona |
| Karta graficzna | NVIDIA GeForce RTX 4060 Ti **16 GB** | potwierdzona |
| RAM | 48 GB (2 × 24 GB) Corsair Vengeance DDR5 CUDIMM `CMKC48GX5M2X8000C38`, pracuje z 5600 MT/s | potwierdzony |
| System | Windows 11 Pro | potwierdzony |
| AI | Ollama 0.35.0, GPU działa | potwierdzone |
| Dyski | – | **do sprawdzenia** (potrzebne do kopii zapasowych) |
| Zasilacz, chłodzenie, obudowa | – | nieustalone; niekrytyczne |

Masz też zapasowe zestawy RAM: 2 × 16 GB 5600 CL36 i 2 × 16 GB 6400.

## Jak asystent wykorzysta ten sprzęt

| Zasób | Co na nim działa | Uwagi |
|---|---|---|
| **Karta (16 GB)** | główny model językowy wspólny z AEGIS (8–10 GB) + rozpoznawanie mowy Whisper (1,5–3 GB) | szybka rozmowa, polecenia, szkice |
| **Procesor + 48 GB RAM** | embeddingi do wyszukiwania, OCR, mały model do pracy w tle (np. nocna klasyfikacja maili), synchronizacje, baza danych | **nie zabiera karty AEGIS-owi**; Ollama potrafi uruchomić model na samym procesorze (`num_gpu: 0`) |
| **Karta + RAM razem** | opcjonalnie większy model (klasa ~30B) częściowo w RAM: wolno, tylko do zadań nocnych (np. przegląd tygodnia) | do sprawdzenia w teście etapu 5 |

Zasada: rzeczy interaktywne idą na kartę, gdy jest wolna. Praca w tle idzie na procesor, kiedy karta jest zajęta przez AEGIS. Konkretne modele i szybkości zmierzy test w etapie 5.

Zasoby nie są wąskim gardłem dla samego asystenta: backend, baza i panel to ułamek tego komputera.

## Zalecenia dla pracy 24/7

### 1. Procesor: aktualizacja BIOS (ważne)
Procesory Intel 13. i 14. generacji, w tym i7-13700K, mają znany problem **Vmin Shift**: przy wysokim napięciu i temperaturze mogą się z czasem degradować i przestać działać stabilnie. Intel wydał poprawki mikrokodu (0x125 → 0x129 → 0x12B → **0x12F**). 0x12F dotyczy właśnie długiej pracy przy małym obciążeniu, a tak będzie pracował serwer asystenta.
- Zainstaluj **najnowszy BIOS dla MSI MAG Z790 TOMAHAWK WIFI**, który zawiera mikrokod co najmniej 0x12F. Wersję mikrokodu sprawdzisz w BIOS albo w programie HWiNFO.
- W BIOS ustaw profil zasilania **Intel Default Settings** zamiast podkręcania przez płytę.
- Jeśli komputer już się zawiesza albo wyrzuca losowe błędy, mikrokod nie naprawi uszkodzonego procesora. Wtedy pomaga wymiana na gwarancji Intela, która dla tych procesorów jest przedłużona.

### 2. RAM: zostań przy 5600 MT/s
- Pamięci CUDIMM na płycie Z790 z procesorem 13. generacji działają tylko w **trybie zgodności (bypass)** i zachowują się jak zwykłe DDR5. Profil XMP 8000 MT/s jest przeznaczony dla nowszych platform (Z890) i tu jest nierealny.
- Specyfikacja Intela dla 13. generacji przy dwóch modułach to **5600 MT/s**, czyli dokładnie to, na czym pracujesz. Dla serwera 24/7 to najlepszy wybór. Możesz spróbować 6000–6400 MT/s, ale tylko po teście stabilności (np. MemTest86, kilka godzin), a zysk dla asystenta będzie niezauważalny.
- **Nie dokładaj zapasowych zestawów** (4 moduły). Cztery kości DDR5 na tej płycie zwykle wymuszają niższą prędkość i są mniej stabilne, a mieszanie różnych zestawów to dodatkowe ryzyko. 48 GB w zupełności wystarcza. Gdybyś kiedyś potrzebował więcej, lepszy jest jeden zestaw 2 × 48 GB.

### 3. Dyski
Do kopii zapasowych potrzebny jest **drugi dysk** albo folder w chmurze (OneDrive/Google Drive) na zaszyfrowane kopie. Sprawdzisz, jakie masz dyski, w PowerShell:

```powershell
Get-PhysicalDisk | Select-Object FriendlyName, MediaType, @{n='GB';e={[int]($_.Size/1GB)}}
```

Baza asystenta powinna leżeć na dysku SSD (NVMe), a kopia na innym fizycznym dysku.

### 4. Zasilanie i temperatura
- Plan zasilania bez usypiania. Godziny aktywne Windows Update ustaw tak, żeby restart nie wypadał przed zmianą.
- **Zasilacz awaryjny (UPS)** jest opcjonalny, ale przydatny: chroni bazę przy zaniku prądu. Baza SQLite i tak jest odporna na nagłe wyłączenie, ale UPS daje czas na czyste zamknięcie.
- Panel asystenta będzie pokazywał temperaturę karty i obciążenie (`nvidia-smi`). Temperaturę procesora pokaże opcjonalnie przez LibreHardwareMonitor. Przy Raptor Lake chłodny procesor to mniejsze ryzyko degradacji.
- **Koszt prądu:** komputer w spoczynku pobiera zwykle ok. 60–90 W, czyli przy pracy całą dobę ok. 45–65 kWh miesięcznie. Ile to kosztuje, zależy od Twojej taryfy. Jeśli komputer i tak chodzi dla AEGIS, dodatkowy koszt asystenta jest niewielki. To jedyny realny koszt „prywatnego AI”.

## Do sprawdzenia przed etapem 5 (AI)
- wynik `ollama list` (modele, które już masz z AEGIS),
- dyski (polecenie powyżej),
- wersja mikrokodu procesora po aktualizacji BIOS.
