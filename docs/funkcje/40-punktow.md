# 40 funkcji osobistego asystenta: gdzie są w planie

Lista 40 punktów od Ciebie (12.10.2026) zestawiona ze specyfikacją i [planem budowy](../plan-budowy.md). **Każdy punkt ma swoje miejsce.**

Oznaczenia:
- ✅ zbudowane,
- 📋 zaplanowane,
- ⚠️ zaplanowane z ograniczeniem po stronie zewnętrznej usługi (opisanym przy punkcie).

| # | Funkcja | Gdzie w specyfikacji | Etap | Status |
|---|---|---|---|---|
| 1 | Kalendarz | [Kalendarz](02-kalendarz.md) KAL | 2–3 | 🔨 własny kalendarz: widoki, serie, kolizje ze zmianą, urlopem i snem, dojazd przed wydarzeniem, zadania z terminem na siatce, grupy kalendarzy, import CSV, deszcz przy wydarzeniu na zewnątrz, drzemka przypomnienia; synchronizacja z Google i Outlook oraz oś kilku kalendarzy obok siebie: na końcu |
| 2 | Zadania | [Zadania i projekty](04-zadania-projekty.md) ZAD | 4 | ✅ własny system zadań (etap 4): projekty i obszary, sekcje, podzadania, serie (także wg grafiku i „po ukończeniu”), szybkie dodawanie, filtry z własnym językiem, widoki (lista, tablica, tabela, macierz, miesiąc, Gantt), zależności, timery, kosz i historia, reguły, szablony, zadania w telefonie (CalDAV), import z Todoist (API i CSV); synchronizacja z kontami Todoist / To Do / Google Tasks: etap 3 |
| 3 | Przypomnienia (terminy, spotkania, płatności) | [Powiadomienia](12-powiadomienia.md), KAL-28, ZAD-24, FIN-04 | 1, 5, 12 | 🔨 alarmy przed zmianą, „Jutro: …”, przypomnienia z notatek dnia, wydarzeń i zadań (z ciszą na zmianie i po nocce), przypomnienia przez asystenta; płatności: etap 12 |
| 4 | E-mail | [Poczta](06-poczta.md) POC | 6 | 📋 |
| 5 | Wiadomości i SMS | [Wiadomości](19-wiadomosci.md) WIA | 11 | ⚠️ WhatsApp/Messenger bez oficjalnego API dla kont prywatnych (tylko powiadomienia na Androidzie); iPhone nie udostępnia SMS |
| 6 | Kontakty | [Kontakty](09-kontakty.md) KON | 7 | 🔨 lokalna książka (imię, firma, e-mail, telefon, urodziny, VIP, notatka); asystent zapisuje po zatwierdzeniu. Scalanie z Google/Outlook i CardDAV: przy kontach, na końcu |
| 7 | Spotkania (nagrywanie za zgodą, transkrypcja, notatki) | [Spotkania i wideo](08-spotkania.md) SPO | 3, 7 | 🔨 karta „Następne spotkanie”, agenda, notatki, wklejona transkrypcja, ustalenia i zadania do zatwierdzenia; tworzenie Meet / Zoom / Teams i nagranie z mikrofonu: przy kontach, na końcu |
| 8 | Planowanie dnia | [Planer](05-planer.md) PLN-04, PLN-09 | 4 | ✅ planer: dostępność wg grafiku (dojazd, sen po nocce, wydarzenia z buforami), auto-planowanie bloków w kalendarzu, Mój dzień, 3 najważniejsze, „co teraz”, szukanie terminu |
| 9 | Planowanie tygodnia i miesiąca | PLN-09, ZAD-58 (przegląd tygodnia), ZAD-39 (cele), RAP-02/03 | 4–5 | ✅ przegląd tygodnia oraz raport tygodnia i miesiąca (grafik, godziny, wypłata, urlop, zadania, cele, nawyki, spotkania, priorytety, porównanie z poprzednim okresem, PDF). Wydatki, sen i zobowiązania dojdą z tymi modułami |
| 10 | Projekty | ZAD-40…47 (kamienie milowe, Gantt, zależności, ścieżka krytyczna) | 4 | ✅ Gantt ze ścieżką krytyczną, zależności FS/SS/FF z przerwą, kamienie milowe, plan bazowy, raport projektu (postęp, burndown, ryzyka), szablony projektów |
| 11 | Dokumenty | [Notatki i dokumenty](10-notatki-dokumenty.md) DOK-04…13 | 7 | 🔨 dokumenty jako tekst w bibliotece, wyszukiwane razem z notatkami. Załączniki z poczty, OCR i foldery na dysku: później |
| 12 | Notatki | DOK-01…03 | 7 | 🔨 notatki z folderem i tagami; asystent dopisuje je narzędziem zapisz_wpis |
| 13 | Pamięć osobista | [Pamięć](15-pamiec.md) PAM | 8 | 🔨 fakty widoczne na liście, edytowalne i usuwalne; asystent dostaje je w rozmowie (nie w chmurze) |
| 14 | Wyszukiwanie informacji | AGT-01/02, DOK-06 | 7, 10 | 🔨 szukaj po bibliotece, zadaniach i kalendarzu. Wyszukiwanie znaczeniowe: później |
| 15 | Research | [Agenci i research](25-agenci-research-automatyzacje.md) AGT-03/04 | 10 | 🔨 lokalna notatka researchu (pytanie, treść, źródła). Szukanie w internecie: później |
| 16 | Automatyzacja | AGT-20…25, ZAD-70 | 4, 10 | 🔨 reguły zadań („gdy utworzone / ukończone / codziennie → priorytet, etykieta, projekt, termin…”); automatyzacje i agenci: etap 10 |
| 17 | Agenci AI | AGT-10…14 | 10 | 🔨 karty agentów (nazwa i zadanie). Wykonuje je ten sam asystent, w granicach uprawnień. Osobna kolejka agentów: później |
| 18 | Głos (rozmowa, dyktowanie, polecenia) | [Głos](14-glos.md) GLO | 8 | 📋 |
| 19 | Telefon | PWA + ntfy + kalendarz i zadania w telefonie (KAL-60, ZAD-90) + aplikacja towarzysząca Android (WIA, ZDR-03) | 0–2, 11 | 🔨 PWA (także offline) z asystentem, powiadomienia ntfy, kalendarz i zadania w natywnych aplikacjach telefonu (CalDAV); aplikacja towarzysząca: etap 11 |
| 20 | Zarządzanie czasem | RAP-04, KAL-54, ZAD-27, planer | 4–5 | 🔨 raport tygodnia i miesiąca składa godziny grafiku, spotkania i czas zadań; timery i statystyki kalendarza już były. Sen i dojazdy jako osobna analiza: później |
| 21 | Priorytetyzacja | ZAD-05/06/33, POC-22, PLN-04 | 4, 6 | 🔨 P1–P4, macierz Eisenhowera, 3 najważniejsze, „co teraz” oraz priorytety tygodnia/miesiąca z przypięciem na dziś. Priorytety maili: razem z pocztą, na końcu |
| 22 | Proaktywność | [Briefing i proaktywność](11-briefing-proaktywnosc.md) BRF-20…28 | 5 | 🔨 briefing dnia względem zmiany (szablon albo pisany przez AI), ostrzeżenia o przeciążeniu, „co teraz”; reszta: etapy 6–10 |
| 23 | Analiza kontekstu | RAP-05, bieżąca zmiana i blok wolnych (etap 1), PLN-02 | 1, 5 | 🔨 asystent zna bieżącą zmianę, blok wolnych, sen po nocce, kalendarz i zadania (narzędzia AI) |
| 24 | Podejmowanie decyzji | AGT-30…32 (opcje, konsekwencje, „co jeśli”) | 10 | 🔨 pytanie, opcje i wybrany wariant w bibliotece. Symulacja „co jeśli”: później |
| 25 | Monitorowanie zobowiązań | [Zobowiązania](07-zobowiazania.md) ZOB | 6 | 📋 |
| 26 | Finanse osobiste | [Finanse](20-finanse.md) FIN | 12 | ⚠️ bezpośrednie połączenie z bankiem w UK dla osób prywatnych jest ograniczone; podstawą jest import wyciągów i rachunków z maili |
| 27 | Podróże | [Podróże](22-podroze.md) POD | 14 | 🔨 plan podróży (miejsce i daty) wpisywany ręcznie albo przez asystenta. Rezerwacje z maili: razem z pocztą |
| 28 | Zakupy | [Zakupy](23-zakupy.md) ZAK | 15 | 🔨 listy zakupów z odhaczaniem. Zamówienia i zwroty z maili: później |
| 29 | Zdrowie i aktywność | [Zdrowie](21-zdrowie.md) ZDR | 13 | 🔨 wizyty i leki jako wpisy. Sen z telefonu: aplikacja towarzysząca, później |
| 30 | Rodzina i dom | [Dom i rodzina](24-dom-rodzina.md) DOM | 15 | 🔨 obowiązki domowe (kto i kiedy). Osobne konta domowników: później |
| 31 | Cele osobiste | ZAD-38/39 (nawyki, cele), RAP-03 | 4–5 | ✅ cele z postępem z zadań i projektów, nawyki z passą i statystykami |
| 32 | Raporty | [Raporty](26-raporty-kontekst-uczenie.md) RAP-01…03 | 5 | ✅ raport dnia (briefing), tygodnia i miesiąca w przeglądzie zadań i jako PDF: godziny, wypłata, urlop, cele, spotkania, zadania. Budżet: z finansami |
| 33 | Integracje | [Konta i integracje](16-konta-integracje.md) INT | 0–15 | 🔨 pogoda, święta, ntfy, subskrypcje i linki `.ics`, CalDAV dla telefonu (kalendarz i zadania), import z Todoist, lokalna Ollama, opcjonalnie Claude (Anthropic) |
| 34 | Synchronizacja urządzeń | PWA (offline), CalDAV, ntfy, Telegram, jeden serwer w domu | 0–2, 11 | 🔨 PWA, kalendarz w telefonie przez CalDAV (w obie strony), kopia zapasowa co dobę, eksport/import grafiku i kalendarza |
| 35 | Bezpieczeństwo i prywatność | [Bezpieczeństwo](17-bezpieczenstwo-uprawnienia.md) BEZ | 0–9 | 🔨 logowanie, sesje, blokada prób, CSRF, dane dostępne tylko dla systemu i administratorów, ostrzeżenie o wyłączonym BitLockerze, sekrety maskowane, AI lokalnie domyślnie, prywatne wpisy ukryte przed chmurą, dziennik AI tylko do dopisywania |
| 36 | Personalizacja | RAP-06, PUL-07, ustawienia z historią | 0, 5 | 🔨 ustawienia z historią, styl odpowiedzi asystenta, uprawnienia, karty pulpitu |
| 37 | Uczenie się | RAP-07…09, PAM-01 | 8 | 🔨 tematy i notatki z nauki. Propozycje „zapamiętać?” z zachowania: później |
| 38 | Wykrywanie konfliktów | KAL-53, PLN-10, ZAD-45, ostrzeżenia o odpoczynku w grafiku | 1–4 | 🔨 ostrzeżenia grafiku i kolizje w kalendarzu (wydarzenie z wydarzeniem, ze zmianą i ze snem po nocce) zbudowane |
| 39 | Przewidywanie problemów | BRF-20/25, PLN-10, ZAD-43/45, FIN-07 | 4–5, 12 | 🔨 ostrzeżenia o przeciążeniu dnia i ciężkim tygodniu, opóźnienie projektu względem terminu i planu bazowego, krótki odpoczynek między zmianami, kolizje |
| 40 | Autonomiczne działanie | BEZ-03/05 (Wyłączone / Pytaj / Rób sam), AGT-13 | 5, 10 | 🔨 asystent: Wyłączone / Pytaj mnie / Rób sam dla każdego rodzaju działania, zatwierdzanie dokładnej treści, dziennik; agenci: etap 10 |

🔨 = częściowo zbudowane.

## „Nie tylko odpowiada, ale…”
- **Organizować:** planer, zadania, projekty, automatyzacje.
- **Pamiętać:** pamięć, notatki, zobowiązania.
- **Analizować:** raporty, analiza czasu, research.
- **Przewidywać:** wykrywacze ryzyk.
- **Przypominać:** powiadomienia z ciszą na zmianie.
- **Koordynować:** spotkania, rodzina, agenci.
- **Wykonywać:** działania z uprawnieniami i zatwierdzaniem.
