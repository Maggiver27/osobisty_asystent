# Agenci, research, automatyzacje i decyzje (AGT)

**Cel:** asystent nie tylko odpowiada, ale **wykonuje** zadania. Deleguje je do wyspecjalizowanych agentów, sam szuka informacji, uruchamia automatyzacje i pomaga podjąć decyzję. Wszystko w granicach [uprawnień](17-bezpieczenstwo-uprawnienia.md) i z dziennikiem.

Etap: **10** (po asystencie AI z etapu 5).

## Wyszukiwanie i research

| ID | Funkcja | Szczegóły |
|---|---|---|
| AGT-01 | Wyszukiwanie po Twoich danych | maile, wiadomości, dokumenty, notatki, kalendarz, zadania: jedno pytanie, odpowiedź ze źródłami |
| AGT-02 | Wyszukiwanie w internecie | lokalna wyszukiwarka SearXNG (bez śledzenia, bez opłat) albo, jeśli zechcesz, płatne API wyszukiwania; strony czytane i streszczane lokalnie |
| AGT-03 | Research | agent sam planuje kroki, zbiera z wielu źródeł, porównuje, sprawdza sprzeczności i oddaje raport z cytatami (np. „porównaj ubezpieczenia samochodu”) |
| AGT-04 | Research w tle | długie zadania działają w tle; postęp i wynik w panelu, powiadomienie po zakończeniu |

## Agenci

| ID | Funkcja | Szczegóły |
|---|---|---|
| AGT-10 | Wyspecjalizowani agenci | poczta, planowanie, research, finanse, podróże, zakupy: każdy z własnymi narzędziami i **własnymi uprawnieniami** |
| AGT-11 | Delegowanie | „ogarnij mi urlop w Polsce w lipcu”: główny asystent dzieli zadanie na części i zleca je agentom |
| AGT-12 | Kolejka zadań agentów | lista: w toku / czeka na Ciebie / gotowe; możesz przerwać każde zadanie |
| AGT-13 | Punkty kontrolne | działania zewnętrzne (wysyłka, rezerwacja, płatność) zawsze czekają na zatwierdzenie, chyba że świadomie pozwolisz inaczej |
| AGT-14 | Model per agent | lekkie zadania lokalnie (Twoja Ollama), trudne opcjonalnie w chmurze z limitem kosztów |

## Automatyzacje

| ID | Funkcja | Szczegóły |
|---|---|---|
| AGT-20 | Reguły „gdy… to…” | wyzwalacz (czas, zmiana w grafiku, mail, wiadomość, zadanie, lokalizacja) → warunki → działania (zadanie, przypomnienie, wiadomość, wydarzenie, notatka) |
| AGT-21 | Procesy wieloetapowe | np. „po każdej nocce: wycisz powiadomienia do 14:00, przypomnij o leku po przebudzeniu, zaplanuj zakupy na następny wolny dzień” |
| AGT-22 | Szablony automatyzacji | gotowe do włączenia jednym kliknięciem, do edycji |
| AGT-23 | Tworzenie czatem | „za każdym razem, gdy przyjdzie faktura od X, dodaj ją do rachunków”: asystent pokazuje regułę do zatwierdzenia |
| AGT-24 | Dziennik i test | każde uruchomienie z wynikiem; tryb „próbny” przed włączeniem |
| AGT-25 | Integracja z n8n (opcja) | dla bardzo złożonych przepływów; uprawnienia i tak sprawdza asystent |

## Decyzje

| ID | Funkcja | Szczegóły |
|---|---|---|
| AGT-30 | Pomoc w decyzji | opcje, konsekwencje (grafik, czas, pieniądze, zobowiązania), ryzyka i rekomendacja z uzasadnieniem |
| AGT-31 | Symulacja „co jeśli” | „co jeśli wezmę tę nadgodzinę w sobotę?”: wpływ na odpoczynek, wypłatę i plan tygodnia |
| AGT-32 | Decyzja zostaje Twoja | asystent rekomenduje, ale nie decyduje za Ciebie w sprawach, których nie delegowałeś |

## Gotowe, gdy
- Zadanie „porównaj 3 oferty ubezpieczenia” kończy się raportem z cytatami źródeł.
- Automatyzacja „po nocce” działa w trybie próbnym i po włączeniu.
- Żaden agent nie wykona działania zewnętrznego bez uprawnienia.
