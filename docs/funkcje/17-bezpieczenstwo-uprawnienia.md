# Bezpieczeństwo, uprawnienia i dziennik (BEZ)

**Cel:** Ty decydujesz, co asystent robi sam. Każde działanie jest zapisane, a Twoje dane są chronione na komputerze, w sieci i przed złośliwą treścią.

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| BEZ-01 | Logowanie do panelu | hasło + passkey (Windows Hello / odcisk palca w telefonie); blokada po nieudanych próbach | 0 |
| BEZ-02 | Sesje | lista zalogowanych urządzeń, wylogowanie zdalne | 0 |
| BEZ-03 | **Uprawnienia asystenta** | dla każdego rodzaju działania i konta: Wyłączone / Pytaj mnie / Rób sam | 5 |
| BEZ-04 | Twoje działania vs asystenta | to, co robisz sam w panelu, wykonuje się od razu; to, co proponuje asystent, idzie według uprawnień | 0 |
| BEZ-05 | Kolejka zatwierdzeń | przyciski „Review” i „Apply” z mockupu; zatwierdzenie dotyczy dokładnie tej treści (zmiana treści = nowe zatwierdzenie); zatwierdzenia wygasają | 5 |
| BEZ-06 | Dziennik działań | kto, co, kiedy, na jakiej podstawie, wynik; tylko dopisywanie (łańcuch skrótów wykrywa zmiany); karta „Assistant Activity” | 5 |
| BEZ-07 | Cofnij | dla działań, które da się cofnąć (wydarzenie, zadanie, grafik, ustawienia); wysłanego maila cofnąć się nie da, dlatego jest opóźnienie wysyłki | 2–6 |
| BEZ-08 | Bez dubli | każde działanie zewnętrzne ma klucz idempotencji; po awarii asystent sprawdza u dostawcy, czy działanie już się wykonało, zanim spróbuje ponownie | 3 |
| BEZ-09 | Szyfrowanie | BitLocker (dysk), sekrety w Menedżerze poświadczeń Windows (DPAPI), szyfrowane kopie zapasowe | 0 |
| BEZ-10 | Sieć | panel słucha tylko lokalnie i w Tailscale; zapora Windows to wymusza | 0 |
| BEZ-11 | Prompt injection | treść maili, stron i dokumentów to dane, nie polecenia; testy złośliwych maili | 6 |
| BEZ-12 | Prywatność danych | oznaczanie „prywatne” (konto, folder, kalendarz, notatka), retencja, eksport i usunięcie wszystkich danych | 5 |
| BEZ-13 | Logi techniczne | bez treści maili, tokenów i nagrań; tylko identyfikatory i kody błędów | 0 |
| BEZ-14 | Przegląd bezpieczeństwa | audyt całości przed uznaniem systemu za gotowy | 9 |

## Domyślne uprawnienia asystenta

| Działanie | Domyślnie | Czy możesz zmienić |
|---|---|---|
| czytanie poczty i kalendarzy | Rób sam | tak (także wykluczenia) |
| prywatne przypomnienia, bloki skupienia | Rób sam | tak |
| zmiany w grafiku | Pytaj mnie | tak |
| zapis wydarzeń w Google / Outlook | Pytaj mnie | tak |
| szkic maila | Rób sam (nigdy się sam nie wysyła) | tak |
| wysłanie maila / zaproszenia | Pytaj mnie | tak, z ostrzeżeniem, tylko dla wybranych odbiorców |
| usuwanie, odwoływanie, operacje masowe | Pytaj mnie | tak, z wyraźnym ostrzeżeniem |
| zmiana kont, uprawnień, prywatności | tylko Ty, ręcznie | nie: asystent nigdy nie zmienia własnych uprawnień |

## Gotowe, gdy
- Test „złośliwy mail” nie wywołuje żadnego działania.
- Każde działanie z dziennika ma powód i wynik.
- Po awarii w trakcie wysyłki nie powstaje duplikat.
