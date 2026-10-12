# 40 funkcji osobistego asystenta: gdzie są w planie

Lista 40 punktów od Ciebie (12.10.2026) zestawiona ze specyfikacją i [planem budowy](../plan-budowy.md). **Każdy punkt ma swoje miejsce.**

Oznaczenia:
- ✅ zbudowane,
- 📋 zaplanowane,
- ⚠️ zaplanowane z ograniczeniem po stronie zewnętrznej usługi (opisanym przy punkcie).

| # | Funkcja | Gdzie w specyfikacji | Etap | Status |
|---|---|---|---|---|
| 1 | Kalendarz | [Kalendarz](02-kalendarz.md) KAL | 2–3 | 🔨 własny kalendarz zbudowany (etap 2): widoki od dnia do roku, serie z wyjątkami, wydarzenia wg grafiku, kolizje ze zmianami i snem, szybkie dodawanie, kalendarz w telefonie (CalDAV), subskrypcje i linki `.ics`, statystyki; synchronizacja z Google i Outlook: etap 3 |
| 2 | Zadania | [Zadania i projekty](04-zadania-projekty.md) ZAD | 4 | 📋 |
| 3 | Przypomnienia (terminy, spotkania, płatności) | [Powiadomienia](12-powiadomienia.md), KAL-28, ZAD-24, FIN-04 | 1, 5, 12 | 🔨 alarmy przed zmianą, „Jutro: …”, przypomnienia z notatek dnia i z wydarzeń kalendarza działają (ntfy i kalendarz telefonu) |
| 4 | E-mail | [Poczta](06-poczta.md) POC | 6 | 📋 |
| 5 | Wiadomości i SMS | [Wiadomości](19-wiadomosci.md) WIA | 11 | ⚠️ WhatsApp/Messenger bez oficjalnego API dla kont prywatnych (tylko powiadomienia na Androidzie); iPhone nie udostępnia SMS |
| 6 | Kontakty | [Kontakty](09-kontakty.md) KON | 7 | 📋 |
| 7 | Spotkania (nagrywanie za zgodą, transkrypcja, notatki) | [Spotkania i wideo](08-spotkania.md) SPO | 3, 7 | 🔨 „Następne spotkanie” z kalendarza z przyciskiem „Dołącz” (Meet / Zoom / Teams) i agendą; nagrywanie, transkrypcja i notatki: etap 7 |
| 8 | Planowanie dnia | [Planer](05-planer.md) PLN-04, PLN-09 | 4 | 📋 |
| 9 | Planowanie tygodnia i miesiąca | PLN-09, ZAD-58 (przegląd tygodnia), ZAD-39 (cele), RAP-02/03 | 4–5 | 📋 |
| 10 | Projekty | ZAD-40…47 (kamienie milowe, Gantt, zależności, ścieżka krytyczna) | 4 | 📋 |
| 11 | Dokumenty | [Notatki i dokumenty](10-notatki-dokumenty.md) DOK-04…13 | 7 | 📋 |
| 12 | Notatki | DOK-01…03 | 7 | 📋 |
| 13 | Pamięć osobista | [Pamięć](15-pamiec.md) PAM | 8 | 📋 |
| 14 | Wyszukiwanie informacji | AGT-01/02, DOK-06 | 7, 10 | 📋 |
| 15 | Research | [Agenci i research](25-agenci-research-automatyzacje.md) AGT-03/04 | 10 | 📋 |
| 16 | Automatyzacja | AGT-20…25, ZAD-70 | 4, 10 | 📋 |
| 17 | Agenci AI | AGT-10…14 | 10 | 📋 |
| 18 | Głos (rozmowa, dyktowanie, polecenia) | [Głos](14-glos.md) GLO | 8 | 📋 |
| 19 | Telefon | PWA + ntfy + kalendarz i zadania w telefonie (KAL-60, ZAD-90) + aplikacja towarzysząca Android (WIA, ZDR-03) | 0–2, 11 | 🔨 PWA (także offline), powiadomienia ntfy i kalendarz w natywnej aplikacji telefonu z widżetami (CalDAV) działają; reszta 📋 |
| 20 | Zarządzanie czasem | RAP-04, KAL-54, ZAD-27, planer | 4–5 | 🔨 statystyki czasu w kalendarzu (kategorie, kalendarze, dni tygodnia, porównanie z poprzednim okresem) i raport godzin z grafiku |
| 21 | Priorytetyzacja | ZAD-05/06/33, POC-22, PLN-04 | 4, 6 | 📋 |
| 22 | Proaktywność | [Briefing i proaktywność](11-briefing-proaktywnosc.md) BRF-20…28 | 5 | 📋 |
| 23 | Analiza kontekstu | RAP-05, bieżąca zmiana i blok wolnych (etap 1), PLN-02 | 1, 5 | 🔨 kontekst grafiku zbudowany |
| 24 | Podejmowanie decyzji | AGT-30…32 (opcje, konsekwencje, „co jeśli”) | 10 | 📋 |
| 25 | Monitorowanie zobowiązań | [Zobowiązania](07-zobowiazania.md) ZOB | 6 | 📋 |
| 26 | Finanse osobiste | [Finanse](20-finanse.md) FIN | 12 | ⚠️ bezpośrednie połączenie z bankiem w UK dla osób prywatnych jest ograniczone; podstawą jest import wyciągów i rachunków z maili |
| 27 | Podróże | [Podróże](22-podroze.md) POD | 14 | 📋 |
| 28 | Zakupy | [Zakupy](23-zakupy.md) ZAK | 15 | 📋 |
| 29 | Zdrowie i aktywność | [Zdrowie](21-zdrowie.md) ZDR | 13 | 📋 (dane z telefonu przez aplikację towarzyszącą na Androidzie) |
| 30 | Rodzina i dom | [Dom i rodzina](24-dom-rodzina.md) DOM | 15 | 📋 |
| 31 | Cele osobiste | ZAD-38/39 (nawyki, cele), RAP-03 | 4–5 | 📋 |
| 32 | Raporty | [Raporty](26-raporty-kontekst-uczenie.md) RAP-01…03 | 5 | 📋 |
| 33 | Integracje | [Konta i integracje](16-konta-integracje.md) INT | 0–15 | 🔨 pogoda, święta, ntfy, subskrypcje kalendarzy `.ics`, linki `.ics` i CalDAV dla telefonu działają |
| 34 | Synchronizacja urządzeń | PWA (offline), CalDAV, ntfy, Telegram, jeden serwer w domu | 0–2, 11 | 🔨 PWA, kalendarz w telefonie przez CalDAV (w obie strony), kopia zapasowa co dobę, eksport/import grafiku i kalendarza |
| 35 | Bezpieczeństwo i prywatność | [Bezpieczeństwo](17-bezpieczenstwo-uprawnienia.md) BEZ | 0–9 | 🔨 logowanie, sesje, blokada prób, CSRF, dane dostępne tylko dla systemu i administratorów, ostrzeżenie instalatora, gdy BitLocker jest wyłączony, sekrety maskowane w panelu |
| 36 | Personalizacja | RAP-06, PUL-07, ustawienia z historią | 0, 5 | 🔨 ustawienia działają |
| 37 | Uczenie się | RAP-07…09, PAM-01 | 8 | 📋 |
| 38 | Wykrywanie konfliktów | KAL-53, PLN-10, ZAD-45, ostrzeżenia o odpoczynku w grafiku | 1–4 | 🔨 ostrzeżenia grafiku i kolizje w kalendarzu (wydarzenie z wydarzeniem, ze zmianą i ze snem po nocce) zbudowane |
| 39 | Przewidywanie problemów | BRF-20/25, PLN-10, ZAD-43/45, FIN-07 | 4–5, 12 | 📋 |
| 40 | Autonomiczne działanie | BEZ-03/05 (Wyłączone / Pytaj / Rób sam), AGT-13 | 5, 10 | 📋 |

🔨 = częściowo zbudowane.

## „Nie tylko odpowiada, ale…”
- **Organizować:** planer, zadania, projekty, automatyzacje.
- **Pamiętać:** pamięć, notatki, zobowiązania.
- **Analizować:** raporty, analiza czasu, research.
- **Przewidywać:** wykrywacze ryzyk.
- **Przypominać:** powiadomienia z ciszą na zmianie.
- **Koordynować:** spotkania, rodzina, agenci.
- **Wykonywać:** działania z uprawnieniami i zatwierdzaniem.
