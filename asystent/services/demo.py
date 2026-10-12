"""Przykładowe dane kart pulpitu (etap 0). Kolejne etapy zastępują je prawdziwymi danymi modułów."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


def dashboard(today: date, tz: str) -> dict:
    zone = ZoneInfo(tz)

    def at(hour: int, minute: int = 0, days: int = 0) -> str:
        return datetime.combine(today + timedelta(days=days), time(hour, minute), zone).isoformat()

    return {
        "demo": True,
        "briefing": {
            "priorities": 3,
            "meetings": 2,
            "follow_ups": 4,
            "new_messages": 12,
            "progress": 0.35,
            "message": "Przygotowałem Twój dzień: 3 priorytety, 2 spotkania i 4 follow-upy wymagają uwagi.",
        },
        "agenda": [
            {"start": at(8, 30), "end": at(9), "title": "Plan tygodnia", "subtitle": "Ty · Biurko", "color": "blue"},
            {"start": at(10), "end": at(11), "title": "Przegląd projektu", "subtitle": "Zespół · Google Meet", "color": "orange", "video": "meet"},
            {"start": at(12, 30), "end": at(13, 30), "title": "Lunch z Jamesem", "subtitle": "The Hudson", "color": "purple"},
            {"start": at(14), "end": at(15), "title": "Rozmowa z klientem", "subtitle": "Nexus · Zoom", "color": "purple", "video": "zoom"},
            {"start": at(16), "end": at(17), "title": "Planowanie Q4", "subtitle": "Finanse · Sala 2A", "color": "orange"},
        ],
        "tasks": [
            {"title": "Przejrzeć propozycję Nexus i dać uwagi", "priority": "high", "due": at(11), "status": "due_today"},
            {"title": "Przygotować prezentację na Q4", "priority": "normal", "due": at(17, days=1), "status": "in_progress"},
            {"title": "Odezwać się do Jamesa w sprawie warunków", "priority": "normal", "due": at(15), "status": "due_today"},
            {"title": "Przejrzeć raport bezpieczeństwa", "priority": "normal", "due": at(9, 12), "status": "done"},
            {"title": "Zaktualizować plan rekrutacji", "priority": "low", "due": at(17, days=2), "status": "not_started"},
        ],
        "inbox": {
            "counts": {"important": 4, "others": 8, "drafts": 2},
            "messages": [
                {"from": "Sarah Chen", "subject": "Re: Propozycja Nexus – ostatnie uwagi", "preview": "Wygląda dobrze. Kilka drobnych komentarzy…", "time": at(6, 48), "unread": True, "attachment": False},
                {"from": "James West", "subject": "Warunki współpracy – follow-up", "preview": "Dzięki za dzisiejszą rozmowę. Oto…", "time": at(16, 20, days=-1), "unread": True, "attachment": True},
                {"from": "Elena Rodriguez", "subject": "Materiały do planowania Q4", "preview": "W załączniku zaktualizowane modele…", "time": at(14, 5, days=-1), "unread": True, "attachment": True},
                {"from": "Asystent", "subject": "Tygodniowe podsumowanie", "preview": "Twój tydzień w liczbach…", "time": at(7, days=-1), "unread": False, "attachment": False},
            ],
        },
        "next_meeting": {
            "title": "Przegląd projektu",
            "start": at(10),
            "end": at(11),
            "platform": "meet",
            "join_url": "https://meet.google.com/demo-demo-demo",
            "location": "Google Meet",
            "participants": ["Chris", "Elena", "Sarah", "James", "Michael", "Ty"],
            "files": 3,
            "description": "Przegląd planu, postępów Q3 i ustalenie priorytetów na Q4.",
            "agenda": [
                {"title": "Postępy Q3 i wskaźniki", "minutes": 15},
                {"title": "Przegląd planu produktu", "minutes": 25},
                {"title": "Możliwości AI", "minutes": 15},
                {"title": "Plan wejścia na rynek", "minutes": 15},
            ],
        },
        "commitments": {
            "mine": [
                {"title": "Wysłać poprawioną propozycję do Nexus", "detail": "obiecane wczoraj · do: Sarah Chen", "due": at(17)},
                {"title": "Udostępnić plan rekrutacji", "detail": "obiecane 29.09 · do: James West", "due": at(17)},
            ],
            "waiting": [
                {"title": "Odpowiedź w sprawie przeglądu bezpieczeństwa", "detail": "czekam na: Elena Rodriguez", "due": at(12, days=2)},
                {"title": "Potwierdzenie terminów spotkania partnerskiego", "detail": "czekam na: Michael Tan", "due": at(12, days=3)},
                {"title": "Faktura za wrzesień", "detail": "czekam na: księgowość", "due": at(12, days=4)},
            ],
            "follow_ups": [
                {"title": "Przypomnieć się Jamesowi", "detail": "brak odpowiedzi od 3 dni", "due": at(10, days=1)},
                {"title": "Podziękować za spotkanie", "detail": "po przeglądzie projektu", "due": at(12)},
            ],
        },
        "smart_planning": {
            "suggestions": [
                "Przesunąć zadanie o niskim priorytecie na jutro",
                "Zarezerwować 2 h na skupioną pracę po południu",
                "Przygotować kluczowe punkty na rozmowę z Nexus",
            ],
            "focus": {"start": at(15), "end": at(17), "reason": "Mało spotkań – dobry czas na pracę wymagającą skupienia nad planem Q4."},
        },
        "activity": [
            {"time": at(7, 5), "title": "Przygotowałem poranny briefing", "detail": "12 nowych wiadomości, 3 priorytety, 2 spotkania", "kind": "briefing"},
            {"time": at(6, 48), "title": "Szkic odpowiedzi do Nexus", "detail": "czeka na Twoje zatwierdzenie", "kind": "draft", "needs_review": True},
            {"time": at(17, days=-1), "title": "Umówiłem spotkanie z Jamesem", "detail": "dziś 12:30–13:30 · The Hudson", "kind": "meeting"},
            {"time": at(15, days=-1), "title": "Zebrałem materiały do Q4", "detail": "3 pliki udostępnione zespołowi", "kind": "files"},
        ],
    }
