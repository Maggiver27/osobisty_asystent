# Wiadomości i komunikatory (WIA)

**Cel:** wiadomości z komunikatorów i SMS-y w jednym miejscu, z tymi samymi mechanizmami co poczta: ważne / inne, przypomnienia o odpowiedzi, wykrywanie próśb i obietnic, szkice odpowiedzi. Wysyłka zawsze według [uprawnień](17-bezpieczenstwo-uprawnienia.md).

Etap: **11** (plan budowy).

## Co da się podłączyć oficjalnie, a co nie

| Kanał | Jak | Ograniczenia |
|---|---|---|
| **Telegram** | oficjalne API: bot (rozmowa z asystentem) i konto użytkownika (TDLib) | pełny dostęp, zgodnie z regulaminem |
| **SMS (Android)** | aplikacja towarzysząca na telefonie: czytanie i wysyłanie SMS | iPhone nie udostępnia SMS ani iMessage innym aplikacjom |
| **WhatsApp, Messenger, Signal (Android)** | aplikacja towarzysząca czyta **powiadomienia** o nowych wiadomościach; szybka odpowiedź tam, gdzie Android ją udostępnia w powiadomieniu | WhatsApp i Messenger nie mają oficjalnego API dla kont prywatnych; nieoficjalne narzędzia grożą blokadą konta, więc ich nie używamy |
| **E-mail** | [moduł poczty](06-poczta.md) | – |

## Funkcje

| ID | Funkcja | Szczegóły |
|---|---|---|
| WIA-01 | Jedna skrzynka wiadomości | Telegram, SMS i powiadomienia z komunikatorów razem, z oznaczeniem źródła |
| WIA-02 | Ważne / inne | VIP-y i reguły jak w poczcie; reszta zbiorczo |
| WIA-03 | „Nie odpowiedziałeś” | przypomnienie o wiadomości od ważnej osoby bez odpowiedzi po X godzinach |
| WIA-04 | Prośby i obietnice | „weźmiesz za mnie sobotę?” trafia do [zobowiązań](07-zobowiazania.md) i do rejestru zamian w grafiku |
| WIA-05 | Szkice odpowiedzi | lokalne AI, w Twoim stylu i języku rozmówcy; wysyłka po zatwierdzeniu |
| WIA-06 | Streszczenie rozmowy | „co ustaliliśmy z Tomkiem w tym tygodniu?” |
| WIA-07 | Rozmowa z asystentem przez Telegram | polecenia i odpowiedzi, gdy nie chcesz otwierać panelu |
| WIA-08 | Cisza na zmianie i we śnie | wiadomości czekają; przechodzą tylko od osób oznaczonych jako pilne |
| WIA-09 | Prywatność | wybrane rozmowy i kanały można całkowicie wykluczyć z AI i zapisu |

## Gotowe, gdy
Wiadomość „weźmiesz za mnie sobotę?” z Telegrama albo SMS-a pojawia się jako prośba z cytatem, a odpowiedź wychodzi dopiero po Twoim zatwierdzeniu.
