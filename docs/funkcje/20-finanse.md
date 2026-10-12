# Finanse osobiste (FIN)

**Cel:** budżet, rachunki, subskrypcje, wydatki i przypomnienia o płatnościach, połączone z wypłatą wyliczaną z grafiku. Dane zostają u Ciebie.

Etap: **12**.

## Skąd dane

| Źródło | Jak | Uwagi |
|---|---|---|
| Wyciąg z banku | import CSV / OFX / QIF (eksport z bankowości internetowej) | działa z każdym bankiem, bez dostępu do konta |
| Rachunki i faktury z maili | lokalne AI odczytuje kwotę, termin i odbiorcę | propozycje do zatwierdzenia |
| Ręcznie | szybkie dodawanie: „12,50 Tesco jedzenie” | także głosem |
| Open Banking (opcja) | bezpośrednie połączenie z kontem w UK | dla osób prywatnych prawie niedostępne; jedyna obecnie rozsądna droga to ograniczony darmowy dostęp Enable Banking do własnych kont, a warunki sprawdzimy w etapie 12 |
| Wypłata | szacunek z [grafiku](../spec-shift-planner.md) (stawki, noce, święta) | porównanie z faktycznym przelewem |

## Funkcje

| ID | Funkcja | Szczegóły |
|---|---|---|
| FIN-01 | Konta i saldo | konta, gotówka, karty; saldo z importów i ręcznych wpisów |
| FIN-02 | Wydatki i kategorie | automatyczne kategorie (reguły + AI), własne kategorie, podział transakcji |
| FIN-03 | Budżet | limity miesięczne per kategoria, postęp, ostrzeżenie przy przekroczeniu |
| FIN-04 | Rachunki i terminy płatności | czynsz, media, council tax, kredyty; przypomnienia przed terminem, „zapłacone” |
| FIN-05 | Subskrypcje | wykrywanie powtarzalnych płatności, koszt roczny, przypomnienie przed odnowieniem, wykrywanie podwyżek |
| FIN-06 | Wypłata z grafiku | szacunek z godzin, nocek i świąt; porównanie z przelewem; ostrzeżenie o różnicy |
| FIN-07 | Prognoza salda | do najbliższej wypłaty, z uwzględnieniem rachunków |
| FIN-08 | Cele oszczędnościowe | np. „urlop w Polsce 600 £ do lipca”, postęp |
| FIN-09 | Waluty | GBP i PLN, kursy do przeliczeń (np. przelewy do Polski) |
| FIN-10 | Paragony i gwarancje | zdjęcie paragonu → OCR → wydatek + dokument (powiązane z [zakupami](23-zakupy.md)) |
| FIN-11 | Raport miesięczny | wydatki, przychody, budżet, subskrypcje, trend |
| FIN-12 | Prywatność | dane finansowe nigdy nie idą do AI w chmurze, nawet w trybie hybrydowym |

## Gotowe, gdy
Import wyciągu CSV daje skategoryzowane wydatki, subskrypcje są wykryte, a przypomnienie o rachunku przychodzi przed terminem (nie w czasie snu po nocce).
