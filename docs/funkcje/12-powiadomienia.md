# Powiadomienia (POW)

**Cel:** każde powiadomienie dociera na czas i właściwym kanałem, a kiedy śpisz albo jesteś na zmianie, asystent milczy.

Etap: **1** (alarmy zmian), **5** (całość).

| ID | Funkcja | Szczegóły | Etap |
|---|---|---|---|
| POW-01 | Kanały | panel, push na telefon (ntfy), dźwięk/okno na komputerze, e-mail, opcjonalnie Telegram | 1 / 5 |
| POW-02 | Alarmy przed zmianą | osobny czas dla każdego rodzaju zmiany; wysyłane do ntfy z wyprzedzeniem (do 3 dni), więc działają przy wyłączonym komputerze | 1 |
| POW-03 | „Jutro: N 18–06” | codzienne powiadomienie z jutrzejszą zmianą | 1 |
| POW-04 | Priorytety | krytyczne / ważne / informacyjne, każdy z własnym dźwiękiem i zachowaniem | 5 |
| POW-05 | Cisza | na zmianie, w oknie snu po nocce, w godzinach nocnych, ręczne „nie przeszkadzać”; krytyczne zawsze przechodzą | 5 |
| POW-06 | Potwierdzenie i eskalacja | krytyczne powtarzane, aż potwierdzisz; potem inny kanał | 5 |
| POW-07 | Zbiorcze | informacyjne łączone w jedno podsumowanie o wybranej porze | 5 |
| POW-08 | Deduplikacja | to samo nie przychodzi dwa razy, także z różnych modułów | 5 |
| POW-09 | Historia | lista wysłanych powiadomień ze stanem: wysłane / dostarczone / potwierdzone | 5 |
| POW-10 | Nadrabianie | po włączeniu komputera asystent wysyła tylko te zaległe, które wciąż mają sens | 5 |
| POW-11 | Reguły | co, kiedy, jakim kanałem; per moduł i per priorytet | 5 |

## Co ustawiasz sam
Wszystko: kanały, godziny ciszy, długość okna snu, czasy alarmów, co jest krytyczne, łączenie, dźwięki.

## Gotowe, gdy
- Alarm przed zmianą przychodzi przy wyłączonym komputerze (test z zaplanowaniem w ntfy).
- W oknie snu po nocce nie przychodzi nic poza krytycznym.
