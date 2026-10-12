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

### Twój sprzęt: RTX 4060 Ti 16 GB + i7-13700K + 48 GB RAM + Ollama, której już używasz

Pełny profil i zalecenia: [sprzęt](../sprzet.md).

Asystent **podłącza się do Twojej istniejącej Ollamy** (`localhost:11434`). Nie instaluje drugiej i korzysta z tych samych modeli co AEGIS.

**Budżet pamięci karty (16 GB)** przy wszystkim naraz:

| Element | Pamięć karty (ok.) |
|---|---|
| główny model językowy klasy 11–14B (4–6 bit) | 8–10 GB |
| rozpoznawanie mowy Whisper (int8) | 1,5–3 GB |
| model do wyszukiwania znaczeniowego (embeddingi, np. bge-m3) | ok. 1–1,5 GB |
| zapas na kontekst rozmowy | ok. 2 GB |

**Kandydaci do testu na Twojej karcie** (etap 5, wybór na podstawie wyników po polsku i szybkości):

| Model | Za | Przeciw |
|---|---|---|
| Bielik 11B v3 | najlepszy polski, własny polski tokenizer (2026) | słabszy w rozumowaniu niż większe modele ogólne |
| Qwen 3 14B | mocne rozumowanie i narzędzia, ok. 9 GB w Q4 | polski dobry, ale nie natywny |
| Gemma 3 12B | wielojęzyczny, **rozumie obrazy** (zdjęcie grafiku) | |
| gpt-oss 20B | najlepsze rozumowanie, jakie mieści 16 GB | zajmuje prawie całą kartę, więc nie razem z Whisperem ani modelem AEGIS |

Prawdopodobny układ:
- **na karcie:** jeden główny model wspólny z AEGIS (bez przeładowywania) + Whisper,
- **na procesorze (i7-13700K, 48 GB RAM):** embeddingi i mały model do pracy w tle (np. nocna klasyfikacja maili), żeby nie zabierać karty AEGIS-owi,
- **opcjonalnie karta + RAM razem:** większy model (klasa ~30B) do wolnych zadań nocnych.

Ostateczną decyzję podejmie test.

**Współdzielenie z AEGIS:**
- jeden wspólny model, kiedy się da, bo przełączanie modeli trwa kilka sekund;
- zadania w tle asystenta (np. klasyfikacja maili) mają niski priorytet i ruszają, gdy karta jest wolna;
- ustawienia Ollamy (`OLLAMA_MAX_LOADED_MODELS`, `OLLAMA_KEEP_ALIVE`) uzgodnimy tak, żeby AEGIS nie tracił szybkości;
- na panelu widać, który model jest załadowany i czy karta jest zajęta.

Modele wymieniasz w ustawieniach jednym kliknięciem, bo cała reszta systemu od nich nie zależy.

## Funkcje

| ID | Funkcja | Szczegóły | Status |
|---|---|---|---|
| AI-01 | Tryby | lokalny / hybryda / chmura, globalnie i per zadanie (np. maile lokalnie, trudne pytania w chmurze) | 🔨 tryby lokalny / hybryda / chmura działają globalnie; w hybrydzie „mocniejszy model” dla pojedynczego pytania; tryb per rodzaj zadania: z pocztą (etap 6) |
| AI-02 | Czat | dymek z mockupu na pulpicie, pełny ekran rozmowy, telefon; opcjonalnie Telegram | 🔨 dymek na pulpicie z briefingiem, pełny ekran rozmowy z historią, telefon (PWA), Ctrl+K „Zapytaj asystenta”; Telegram: etap 11 |
| AI-03 | Polecenia → podgląd → zatwierdzenie | AI zamienia zdanie na konkretne działanie (schemat JSON). Kod sprawdza poprawność, Ty widzisz podgląd, a zapis następuje według [uprawnień](17-bezpieczenstwo-uprawnienia.md). | ✅ propozycja z podglądem, kod sprawdza argumenty, zatwierdzasz dokładnie tę treść (skrót SHA-256), ważność 24 h |
| AI-04 | Narzędzia | grafik, kalendarz, zadania, planer, poczta, zobowiązania, kontakty, notatki, wyszukiwanie; każde z twardym zakresem uprawnień | 🔨 18 narzędzi: grafik, wolne dni, kalendarz, zadania, wolny czas, dzień, wypłata, pogoda, „co teraz”, dodaj/przesuń/odhacz zadanie, dodaj/przesuń/usuń wydarzenie, zmiana w grafiku, przypomnienie, planer; poczta, kontakty, notatki: etapy 6–7 |
| AI-05 | Odpowiedzi ze źródłami | „masz wolne 18–21.10 (grafik)”, „Sarah prosiła o raport (mail z 10.10)” | ✅ źródła przy każdej odpowiedzi (grafik, kalendarz, zadania, planer) |
| AI-06 | Kontekst rozmowy | „przesuń to na jutro”, „drugi termin” odnoszą się do tego, o czym mowa | ✅ ostatnie 12 wiadomości rozmowy w kontekście |
| AI-07 | PL / EN | odpowiada w języku pytania; maile i szkice w języku rozmówcy | ✅ odpowiada w języku pytania |
| AI-08 | Grafik ze zdjęcia | zdjęcie lub PDF grafiku z pracy → tabela → podgląd → zatwierdzenie; lokalnie przez OCR + model, w chmurze lepsza jakość (Twój wybór) | 🔨 zdjęcie lub zrzut → tabela dni → różnice z obecnym grafikiem → zapis zaznaczonych; PDF: później |
| AI-09 | Pytania o wszystko | „kiedy mam następny wolny weekend i czy coś wtedy mam?”, „ile zarobię w listopadzie?” | ✅ pytania o grafik, wolne, kalendarz, zadania, wypłatę i pogodę |
| AI-10 | Licznik i limit | dla chmury: koszt dzienny i miesięczny na panelu, limit; po przekroczeniu przejście na tryb lokalny | ✅ koszt dzienny i miesięczny, limit; po przekroczeniu model lokalny |
| AI-11 | Prywatność | konta, foldery, kalendarze i notatki oznaczone „prywatne” nigdy nie idą do chmury | ✅ prywatne wydarzenia i zadania nie idą do chmury (tylko „Zajęty”); konta i foldery: etap 6 |
| AI-12 | Dziennik | każde działanie AI z wejściem, wynikiem i decyzją widoczne w Aktywności asystenta | ✅ dziennik tylko do dopisywania z łańcuchem skrótów i sprawdzaniem spójności, „Aktywność asystenta” na pulpicie |
| AI-13 | Testy jakości | zestaw ok. 200 poleceń i maili po polsku i angielsku, uruchamiany przy każdej zmianie modelu lub instrukcji | 🔨 `python -m asystent ai-eval` – 26 poleceń PL/EN (narzędzie, argumenty, czas), porównanie kilku modeli; maile: etap 6 |
| AI-14 | Bez internetu | w trybie lokalnym asystent działa także bez internetu (poza synchronizacją kont) | ✅ tryb lokalny nie potrzebuje internetu |
| AI-15 | Wspólna Ollama z AEGIS | korzysta z Twojej istniejącej Ollamy i modeli; zadania w tle o niskim priorytecie; status karty i modelu na panelu | 🔨 korzysta z istniejącej Ollamy, pokazuje zainstalowane i załadowane modele; zadania w tle: etap 6 |
| AI-16 | Wybór modelu per zadanie | np. Bielik do polskich maili, Gemma 3 do zdjęć, większy model do „zaplanuj mi tydzień” | 🔨 osobny model do rozmowy i do zdjęć; więcej rodzajów: etap 6 |

Oznaczenia: ✅ zbudowane (etap 5), 🔨 częściowo, reszta w podanym etapie.

### Uprawnienia (BEZ-03/05)
Dla każdego rodzaju działania wybierasz **Wyłączone**, **Pytaj mnie** albo **Rób sam**: zadania, kalendarz, grafik, planer, przypomnienia, usuwanie. Domyślnie wszystko „Pytaj mnie”, przypomnienia „Rób sam”. Usuwanie nigdy nie może być „Rób sam”.

### Jak sprawdzić model na swoim komputerze
```
python -m asystent ai-eval --model qwen3:14b --model gemma3:12b --output wyniki.json
```
Pokazuje dla każdego modelu odsetek trafionych narzędzi, poprawnych argumentów i średni czas odpowiedzi. Nic nie jest wykonywane.

## Bezpieczeństwo
- AI nie ma bezpośredniego dostępu do kont. Proponuje działania, które sprawdza kod i zatwierdzasz Ty.
- Treść maili, stron i dokumentów to dane, nigdy polecenia (ochrona przed prompt injection).
- AI nie może zmienić własnych uprawnień ani ustawień prywatności.

## Co ustawiasz sam
Tryb (globalnie i per zadanie), model lokalny, limit kosztów chmury, co jest prywatne, styl odpowiedzi (krótko/szczegółowo), język.

## Gotowe, gdy
- W trybie lokalnym zestaw testowy poleceń grafiku i kalendarza ma ≥ 95% poprawnych podglądów, a klasyfikacja maili ≥ 90% (mierzone na Twoim sprzęcie).
- W trybie lokalnym nic nie wychodzi do internetu poza synchronizacją kont, co sprawdza test ruchu sieciowego.
