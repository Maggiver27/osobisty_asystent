from fastapi.testclient import TestClient

from .conftest import PASSWORD


def test_first_run_requires_setup(client):
    assert client.get("/api/auth/status").json() == {"configured": False, "authenticated": False}
    assert client.get("/api/settings").status_code == 401


def test_setup_logs_in_and_cannot_be_repeated(client):
    response = client.post("/api/auth/setup", json={"password": PASSWORD})
    assert response.status_code == 200
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "samesite=strict" in response.headers["set-cookie"].lower()
    assert client.get("/api/auth/status").json() == {"configured": True, "authenticated": True}
    assert client.post("/api/auth/setup", json={"password": "inne-haslo-123"}).status_code == 409


def test_short_password_is_rejected(client):
    assert client.post("/api/auth/setup", json={"password": "krotkie"}).status_code == 422


def test_login_logout(logged_in):
    assert logged_in.post("/api/auth/logout").status_code == 200
    assert logged_in.get("/api/settings").status_code == 401
    assert logged_in.post("/api/auth/login", json={"password": "zle-haslo"}).status_code == 401
    assert logged_in.post("/api/auth/login", json={"password": PASSWORD}).status_code == 200
    assert logged_in.get("/api/settings").status_code == 200


def test_lockout_after_five_failures(logged_in):
    logged_in.post("/api/auth/logout")
    for _ in range(5):
        assert logged_in.post("/api/auth/login", json={"password": "zle-haslo"}).status_code == 401
    locked = logged_in.post("/api/auth/login", json={"password": PASSWORD})
    assert locked.status_code == 429
    assert int(locked.headers["retry-after"]) > 0


def test_changes_require_csrf_header(logged_in):
    response = logged_in.put("/api/settings", json={"profile.name": "Ala"}, headers={"X-Asystent": ""})
    assert response.status_code == 403
    response = logged_in.post("/api/auth/login", json={"password": PASSWORD}, headers={"X-Asystent": ""})
    assert response.status_code == 403


def test_sessions_list_and_remote_logout(logged_in):
    other = TestClient(logged_in.app, headers={"X-Asystent": "1", "User-Agent": "telefon"})
    assert other.post("/api/auth/login", json={"password": PASSWORD}).status_code == 200
    sessions = logged_in.get("/api/auth/sessions").json()
    assert len(sessions) == 2
    phone = next(s for s in sessions if not s["current"])
    assert logged_in.delete(f"/api/auth/sessions/{phone['id']}").status_code == 200
    assert other.get("/api/settings").status_code == 401
    assert logged_in.get("/api/settings").status_code == 200


def test_password_change_logs_out_other_devices(logged_in):
    other = TestClient(logged_in.app, headers={"X-Asystent": "1"})
    other.post("/api/auth/login", json={"password": PASSWORD})
    wrong = logged_in.post("/api/auth/password", json={"current_password": "zle", "new_password": "nowe-haslo-123"})
    assert wrong.status_code == 401
    ok = logged_in.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": "nowe-haslo-123"})
    assert ok.status_code == 200
    assert logged_in.get("/api/settings").status_code == 200
    assert other.get("/api/settings").status_code == 401
