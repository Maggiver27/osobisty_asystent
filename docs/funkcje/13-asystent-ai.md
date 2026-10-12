# Asystent AI (AI)

**Cel:** prywatne AI, które działa **na Twoim komputerze**. Rozumie polecenia po polsku i angielsku, czyta pocztę, pisze szkice i odpowiada na pytania o Twój dzień. Chmura jest opcją, którą włączasz sam, a nie warunkiem działania.

Etap: **5** (asystent), **6** (poczta).

## Najpierw: większość asystenta w ogóle nie potrzebuje AI

| Działa bez AI (zwykły kod, 0 zł) | Potrzebuje AI (model językowy) |
|---|---|
| grafik, kalendarz, cykliczność, przypomnienia, alarmy | rozumienie swobodnych poleceń („od listopada 3 na 3, dni od 7”) |
| zadania, szybkie dodawanie („jutro 9 dentysta p1”), filtry | klasyfikacja maili i wykrywanie próśb i obietnic |
| planer, dostępność, kolizje, statystyki, wypłata | streszczenia wątków, szkice odpowiedzi |
| filtr newsletterów i automatów w poczcie | tekst briefingu (liczby i tak liczy kod) |
| wyszukiwanie pełnotekstowe, synchronizacja kont | pytania do dokumentów, odczyt grafiku ze zdjęcia |

## Tryby AI (wybierasz w ustawieniach, także osobno dla każdego zadania)

| Tryb | Jak działa | Koszt | Prywatność |
|---|---|---|---|
| **Lokalny** (domyślny) | model działa na Twoim komputerze (Ollama, Windows) | **0 zł** za użycie, tylko prąd | nic nie opuszcza komputera |
| **Hybryda** | lokalnie na co dzień; chmura tylko dla zadań, które wskażesz, albo po kliknięciu „zapytaj mocniejszy model” | kilka USD/mies., z limitem, który ustawiasz | do chmury idzie tylko to, co sam wyślesz |
| **Chmura** | wszystko przez Claude (Opus 5.5) | patrz niżej | treść trafia do dostawcy AI |

### Skąd brało się „40–90 USD miesięcznie”
To był koszt trybu **Chmura** przy założeniu, że model w chmurze czyta **każdy** mail z trzech skrzynek. Modele w chmurze są płatne za każde przeczytane i napisane słowo (tokeny):
- ok. 100 maili dziennie × ok. 3000 tokenów ≈ 9 mln tokenów miesięcznie, czyli ok. 36 USD za czytanie,
- do tego analiza i odpowiedzi ok. 18 USD oraz rozmowy i briefingi 10–30 USD.

Abonament Claude w aplikacji nie obejmuje użycia przez API przez własne programy, więc to byłby osobny koszt. W trybie **Lokalnym** ten koszt znika.

### Jaki sprzęt na lokalne AI
Lokalne modele najlepiej działają na karcie graficznej (liczy się jej pamięć, VRAM):

| Twój komputer | Co działa lokalnie |
|---|---|
| bez karty graficznej, 16–32 GB RAM | małe modele: klasyfikacja maili w tle i proste polecenia; rozmowa wolna (kilka–kilkanaście sekund na odpowiedź) |
| karta z 8–12 GB VRAM | **Bielik 11B** (polski model, wersja v3 z 2026, w kwantyzacji 4-bit) albo podobne: polecenia, klasyfikacja, szkice, briefing, płynna rozmowa |
| karta z 16–24 GB VRAM | do tego większe modele ogólne (klasa 20–30B): lepsze rozumowanie, długie dokumenty, lokalny odczyt zdjęć grafiku |

Konkretny model dobiorę **testem na Twoim sprzęcie** (jakość po polsku, szybkość) na początku etapu 5. Modele wymieniasz w ustawieniach jednym kliknięciem, bo cała reszta systemu od nich nie zależy.

## Funkcje

| ID | Funkcja | Szczegóły |
|---|---|---|
| AI-01 | Tryby | lokalny / hybryda / chmura, globalnie i per zadanie (np. maile lokalnie, trudne pytania w chmurze) |
| AI-02 | Czat | dymek z mockupu na pulpicie, pełny ekran rozmowy, telefon; opcjonalnie Telegram |
| AI-03 | Polecenia → podgląd → zatwierdzenie | AI zamienia zdanie na konkretne działanie (schemat JSON). Kod sprawdza poprawność, Ty widzisz podgląd, a zapis następuje według [uprawnień](17-bezpieczenstwo-uprawnienia.md). |
| AI-04 | Narzędzia | grafik, kalendarz, zadania, planer, poczta, zobowiązania, kontakty, notatki, wyszukiwanie; każde z twardym zakresem uprawnień |
| AI-05 | Odpowiedzi ze źródłami | „masz wolne 18–21.10 (grafik)”, „Sarah prosiła o raport (mail z 10.10)” |
| AI-06 | Kontekst rozmowy | „przesuń to na jutro”, „drugi termin” odnoszą się do tego, o czym mowa |
| AI-07 | PL / EN | odpowiada w języku pytania; maile i szkice w języku rozmówcy |
| AI-08 | Grafik ze zdjęcia | zdjęcie lub PDF grafiku z pracy → tabela → podgląd → zatwierdzenie; lokalnie przez OCR + model, w chmurze lepsza jakość (Twój wybór) |
| AI-09 | Pytania o wszystko | „kiedy mam następny wolny weekend i czy coś wtedy mam?”, „ile zarobię w listopadzie?” |
| AI-10 | Licznik i limit | dla chmury: koszt dzienny i miesięczny na panelu, limit; po przekroczeniu przejście na tryb lokalny |
| AI-11 | Prywatność | konta, foldery, kalendarze i notatki oznaczone „prywatne” nigdy nie idą do chmury |
| AI-12 | Dziennik | każde działanie AI z wejściem, wynikiem i decyzją widoczne w Aktywności asystenta |
| AI-13 | Testy jakości | zestaw ok. 200 poleceń i maili po polsku i angielsku, uruchamiany przy każdej zmianie modelu lub instrukcji |
| AI-14 | Bez internetu | w trybie lokalnym asystent działa także bez internetu (poza synchronizacją kont) |

## Bezpieczeństwo
- AI nie ma bezpośredniego dostępu do kont. Proponuje działania, które sprawdza kod i zatwierdzasz Ty.
- Treść maili, stron i dokumentów to dane, nigdy polecenia (ochrona przed prompt injection).
- AI nie może zmienić własnych uprawnień ani ustawień prywatności.

## Co ustawiasz sam
Tryb (globalnie i per zadanie), model lokalny, limit kosztów chmury, co jest prywatne, styl odpowiedzi (krótko/szczegółowo), język.

## Gotowe, gdy
- W trybie lokalnym zestaw testowy poleceń grafiku i kalendarza ma ≥ 95% poprawnych podglądów, a klasyfikacja maili ≥ 90% (mierzone na Twoim sprzęcie).
- W trybie lokalnym nic nie wychodzi do internetu poza synchronizacją kont, co sprawdza test ruchu sieciowego.
