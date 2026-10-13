"""Lokalna biblioteka i narzędzia asystenta, które do niej piszą."""

from asystent.services import ai_tools


def test_library_notes_contacts_and_search(logged_in):
    note = logged_in.post("/api/library", json={"kind": "note", "title": "Umowa najmu", "body": "Kończy się w marcu.", "extra": {"folder": "Dom", "tags": "umowa"}}).json()
    assert note["extra"]["folder"] == "Dom"
    contact = logged_in.post("/api/library", json={"kind": "contact", "title": "Anna", "body": "sąsiadka", "extra": {"email": "anna@example.com", "vip": True}}).json()
    assert contact["extra"]["vip"] is True
    memory = logged_in.post("/api/library", json={"kind": "memory", "title": "Dojazd", "body": "do pracy 25 min"}).json()
    assert logged_in.get("/api/library", params={"kind": "memory"}).json()[0]["id"] == memory["id"]

    hits = logged_in.get("/api/library/search", params={"q": "anna@example"}).json()["hits"]
    assert any(hit["kind"] == "contact" and hit["id"] == contact["id"] for hit in hits)
    assert logged_in.get("/api/library/search", params={"q": "a"}).status_code == 422

    assert logged_in.patch(f"/api/library/{note['id']}", json={"body": "Kończy się 31 marca."}).status_code == 200
    assert logged_in.delete(f"/api/library/{contact['id']}").status_code == 200
    gone = logged_in.get("/api/library/search", params={"q": "anna@example"}).json()["hits"]
    assert gone == []


def test_assistant_saves_and_forgets_a_library_item(logged_in, client):
    ctx = ai_tools.Ctx(db=client.app.state.db.session(), holidays=client.app.state.holidays)
    try:
        preview, data = ai_tools.TOOLS["zapisz_wpis"].run(ctx, {"rodzaj": "shopping", "tytul": "mleko", "lista": "Tydzień"})
        assert "mleko" in preview
        saved = ai_tools.TOOLS["zapisz_wpis"].execute(ctx, data)
        assert saved["extra"]["list"] == "Tydzień"
        found = ai_tools.TOOLS["szukaj"].run(ctx, {"tekst": "mleko"})
        assert found["wyniki"][0]["id"] == saved["id"]
        _, remove = ai_tools.TOOLS["usun_wpis"].run(ctx, {"id": saved["id"]})
        assert ai_tools.TOOLS["usun_wpis"].execute(ctx, remove) == {"deleted": saved["id"]}
        assert ai_tools.TOOLS["szukaj"].run(ctx, {"tekst": "mleko"})["wyniki"] == []
    finally:
        ctx.db.close()
