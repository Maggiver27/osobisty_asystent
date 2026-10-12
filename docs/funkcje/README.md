# Opis funkcji asystenta

Pełna specyfikacja funkcjonalna: ok. 450 funkcji w 26 modułach. Mapa Twoich 40 punktów: **[40-punktow.md](40-punktow.md)**. Każda funkcja ma identyfikator (np. `KAL-24`), opis i etap z [planu budowy](../plan-budowy.md). Po zbudowaniu dostaje status ✅. Identyfikatory zostają na stałe, więc można się do nich odwoływać w zgłoszeniach, testach i PR-ach.

| # | Moduł | Plik | Funkcji | Etapy |
|---|---|---|---|---|
| 1 | Pulpit | [01-pulpit.md](01-pulpit.md) | 14 | 0–8 |
| 2 | Kalendarz (własny, poziom enterprise) | [02-kalendarz.md](02-kalendarz.md) | 48 | 2–4, 6–7, 9 |
| 3 | Grafik zmian (My Shift Planner +) | [spec-shift-planner.md](../spec-shift-planner.md) | 29 | 1, 3, 5 |
| 4 | Zadania i projekty (własne, poziom enterprise) | [04-zadania-projekty.md](04-zadania-projekty.md) | 70 | 4–7 |
| 5 | Planer i dostępność (Motion/Reclaim +) | [05-planer.md](05-planer.md) | 13 | 4–5 |
| 6 | Poczta | [06-poczta.md](06-poczta.md) | 24 | 6 |
| 7 | Zobowiązania i follow-upy | [07-zobowiazania.md](07-zobowiazania.md) | 11 | 6–7 |
| 8 | Spotkania i wideo (Zoom, Meet, Teams) | [08-spotkania.md](08-spotkania.md) | 22 | 3–7 |
| 9 | Kontakty | [09-kontakty.md](09-kontakty.md) | 8 | 7 |
| 10 | Notatki i dokumenty | [10-notatki-dokumenty.md](10-notatki-dokumenty.md) | 13 | 7 |
| 11 | Briefing i proaktywność | [11-briefing-proaktywnosc.md](11-briefing-proaktywnosc.md) | 15 | 1, 5 |
| 12 | Powiadomienia | [12-powiadomienia.md](12-powiadomienia.md) | 11 | 1, 5 |
| 13 | Asystent AI (lokalny, Twoja Ollama) | [13-asystent-ai.md](13-asystent-ai.md) | 16 | 5–6 |
| 14 | Głos | [14-glos.md](14-glos.md) | 10 | 8 |
| 15 | Pamięć | [15-pamiec.md](15-pamiec.md) | 8 | 8 |
| 16 | Konta i integracje | [16-konta-integracje.md](16-konta-integracje.md) | 6 + 23 integracje | 0–9 |
| 17 | Bezpieczeństwo, uprawnienia, dziennik | [17-bezpieczenstwo-uprawnienia.md](17-bezpieczenstwo-uprawnienia.md) | 14 | 0–9 |
| 18 | System | [18-system.md](18-system.md) | 14 | 0–9 |
| 19 | Wiadomości i komunikatory | [19-wiadomosci.md](19-wiadomosci.md) | 9 | 11 |
| 20 | Finanse osobiste | [20-finanse.md](20-finanse.md) | 12 | 12 |
| 21 | Zdrowie, aktywność i sen | [21-zdrowie.md](21-zdrowie.md) | 8 | 13 |
| 22 | Podróże | [22-podroze.md](22-podroze.md) | 9 | 14 |
| 23 | Zakupy | [23-zakupy.md](23-zakupy.md) | 8 | 15 |
| 24 | Dom i rodzina | [24-dom-rodzina.md](24-dom-rodzina.md) | 8 | 15 |
| 25 | Agenci, research, automatyzacje, decyzje | [25-agenci-research-automatyzacje.md](25-agenci-research-automatyzacje.md) | 18 | 10 |
| 26 | Raporty, kontekst, personalizacja, uczenie się | [26-raporty-kontekst-uczenie.md](26-raporty-kontekst-uczenie.md) | 9 | 5, 8 |

Każdy plik ma ten sam układ: **cel**, **tabela funkcji**, **co ustawiasz sam**, **gotowe, gdy** (kryteria sprawdzenia).

## Zasady wspólne dla wszystkich modułów
- **Nic na sztywno.** Wszystko dodajesz, zmieniasz i usuwasz sam: w panelu albo czatem. Zmiany mają historię i „Cofnij”.
- **Twoje działania wykonują się od razu.** Działania proponowane przez asystenta idą według [uprawnień](17-bezpieczenstwo-uprawnienia.md).
- **AI domyślnie lokalne**, na Twojej Ollamie i RTX 4060 Ti 16 GB. Chmura to opcja ([AI](13-asystent-ai.md)).
- **Dane u Ciebie**, na Twoim komputerze z Windows 11 Pro.
