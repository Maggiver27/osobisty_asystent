# System (SYS)

**Cel:** asystent sam się uruchamia, aktualizuje i robi kopie. Ty zmieniasz ustawienia bez dotykania plików.

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| SYS-01 | Instalator | `install.ps1`: Python (uv), zależności, usługa Windows, zapora, skrót do panelu | 0 |
| SYS-02 | Usługa Windows | start z systemem przed zalogowaniem, samoczynny restart po awarii i po aktualizacji Windows | 0 |
| SYS-03 | Aktualizacje | `update.ps1`, później przycisk „Aktualizuj” w panelu; kopia przed migracją, powrót do poprzedniej wersji przy błędzie | 0 / 9 |
| SYS-04 | Kopie zapasowe | co noc na drugi dysk lub jako zaszyfrowane archiwum w chmurze (OneDrive/Google Drive); ile kopii trzymać | 1 |
| SYS-05 | Przywracanie | z wybranej kopii, z ochroną przed powtórzeniem działań zewnętrznych | 1 / 9 |
| SYS-06 | Statusy z mockupu | **LOCAL**: serwer działa na Twoim komputerze. **PRIVATE**: AI w trybie lokalnym, nic nie wychodzi poza synchronizację kont (w trybie hybrydy/chmury pokazuje, co wychodzi). **READY**: wszystkie konta zsynchronizowane, zadania w tle działają. Kliknięcie pokazuje szczegóły. | 0 |
| SYS-07 | Zdrowie systemu | synchronizacje, zadania w tle, miejsce na dysku, AI, ostatnia kopia; ostrzeżenia | 0 |
| SYS-08 | Ustawienia z historią | każda zmiana ustawień zapisana, z „Cofnij”; eksport i import ustawień | 0 |
| SYS-09 | Język, motyw, tapeta, strefa | PL/EN, ciemny/jasny, tapeta (także zależna od pory dnia), strefa czasowa | 0 |
| SYS-10 | Telefon offline | PWA trzyma grafik na 60 dni i ostatnie dane; pokazuje „serwer offline od…” | 1 |
| SYS-11 | Eksport wszystkiego | pełny eksport danych (JSON + `.ics` + CSV) i całkowite usunięcie | 1 |
| SYS-12 | API | REST z dokumentacją OpenAPI (`/docs`), tokeny dla integracji (np. AEGIS) z zakresem uprawnień | 0 |
| SYS-13 | Wydajność | panel otwiera się w < 1 s na komputerze, < 2 s na telefonie przez Tailscale | 0 |
| SYS-14 | Testy automatyczne | GitHub Actions na Windows i Linux przy każdej zmianie (już działa) | ✅ |
| SYS-15 | Monitor sprzętu | temperatura i obciążenie karty (`nvidia-smi`), opcjonalnie temperatura procesora (LibreHardwareMonitor), wolne miejsce na dyskach; ostrzeżenia na panelu | 0 |

## Gotowe, gdy
- Po restarcie komputera asystent działa bez logowania do Windows.
- Przywrócenie wczorajszej kopii działa i nie dubluje działań.
- Każda zmiana ustawień da się cofnąć.
