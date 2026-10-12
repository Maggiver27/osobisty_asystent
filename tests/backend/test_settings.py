def test_defaults(logged_in):
    values = logged_in.get("/api/settings").json()
    assert values["ui.language"] == "pl"
    assert values["location.timezone"] == "Europe/London"
    assert values["ai.mode"] == "local"
    assert [card["id"] for card in values["dashboard.cards"]][:3] == ["briefing", "agenda", "tasks"]


def test_update_and_validation(logged_in):
    response = logged_in.put("/api/settings", json={"profile.name": " Marek ", "ui.language": "en"})
    assert response.status_code == 200
    assert response.json()["settings"]["profile.name"] == "Marek"
    assert len(response.json()["changes"]) == 2
    assert logged_in.put("/api/settings", json={"ui.language": "de"}).status_code == 422
    assert logged_in.put("/api/settings", json={"nie.istnieje": 1}).status_code == 422
    assert logged_in.put("/api/settings", json={"location.timezone": "Europe/Atlantis"}).status_code == 422
    # Nieudana walidacja nie zapisuje niczego, także poprawnych kluczy z tej samej paczki.
    assert logged_in.put("/api/settings", json={"profile.name": "X", "ui.theme": "rainbow"}).status_code == 422
    assert logged_in.get("/api/settings").json()["profile.name"] == "Marek"


def test_history_and_undo(logged_in):
    logged_in.put("/api/settings", json={"ui.language": "en"})
    logged_in.put("/api/settings", json={"ui.language": "pl"})
    history = logged_in.get("/api/settings/history").json()
    assert [h["new_value"] for h in history[:2]] == ["pl", "en"]
    undo = logged_in.post(f"/api/settings/history/{history[0]['id']}/undo")
    assert undo.status_code == 200
    assert undo.json()["settings"]["ui.language"] == "en"
    assert undo.json()["change"]["source"] == "undo"
    assert logged_in.post("/api/settings/history/9999/undo").status_code == 404


def test_unchanged_value_is_not_recorded(logged_in):
    response = logged_in.put("/api/settings", json={"ui.language": "pl"})
    assert response.json()["changes"] == []


def test_dashboard_cards_are_completed(logged_in):
    response = logged_in.put("/api/settings", json={"dashboard.cards": [{"id": "tasks", "visible": False}]})
    cards = response.json()["settings"]["dashboard.cards"]
    assert cards[0] == {"id": "tasks", "visible": False}
    assert {c["id"] for c in cards} >= {"briefing", "agenda", "shifts"}
    duplicate = [{"id": "tasks"}, {"id": "tasks"}]
    assert logged_in.put("/api/settings", json={"dashboard.cards": duplicate}).status_code == 422
