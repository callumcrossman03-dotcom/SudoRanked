import pytest


def test_register_then_login(client):
    resp = client.post(
        "/api/auth/register", json={"username": "alice", "password": "hunter22"}
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["username"] == "alice"
    assert "id" in body

    resp = client.post(
        "/api/auth/login", data={"username": "alice", "password": "hunter22"}
    )
    assert resp.status_code == 200
    assert resp.json()["token_type"] == "bearer"
    assert resp.json()["access_token"]


def test_register_rejects_duplicate_username(client):
    client.post("/api/auth/register", json={"username": "alice", "password": "hunter22"})
    resp = client.post(
        "/api/auth/register", json={"username": "alice", "password": "different"}
    )
    assert resp.status_code == 400


def test_register_rejects_short_password(client):
    resp = client.post(
        "/api/auth/register", json={"username": "alice", "password": "123"}
    )
    assert resp.status_code == 422


def test_login_rejects_wrong_password(client):
    client.post("/api/auth/register", json={"username": "alice", "password": "hunter22"})
    resp = client.post(
        "/api/auth/login", data={"username": "alice", "password": "wrong"}
    )
    assert resp.status_code == 401


def test_login_rejects_unknown_user(client):
    resp = client.post(
        "/api/auth/login", data={"username": "ghost", "password": "whatever"}
    )
    assert resp.status_code == 401


def test_me_requires_token(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401


def test_me_rejects_garbage_token(client):
    resp = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401


def test_me_returns_current_user(client, register_user):
    headers = register_user("alice")
    resp = client.get("/api/auth/me", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["username"] == "alice"


def _register(client, username):
    return client.post("/api/auth/register", json={"username": username, "password": "hunter22"})


@pytest.mark.parametrize("username", ["     ", "  ab  "])
def test_username_needs_three_real_characters(client, username):
    assert _register(client, username).status_code == 422


@pytest.mark.parametrize("lookalike", ["maya", "MAYA", "  Maya "])
def test_lookalike_usernames_are_refused(client, lookalike):
    assert _register(client, "Maya").status_code == 201
    assert _register(client, lookalike).status_code == 400


def test_surrounding_spaces_are_ignored_at_login(client):
    assert _register(client, "  maya  ").json()["username"] == "maya"
    resp = client.post("/api/auth/login", data={"username": " maya ", "password": "hunter22"})
    assert resp.status_code == 200


def _change(client, headers, current, new):
    body = {"current_password": current, "new_password": new}
    return client.post("/api/auth/password", json=body, headers=headers)


def _login(client, password):
    return client.post("/api/auth/login", data={"username": "alice", "password": password})


def test_changing_password_swaps_which_one_works(client, register_user):
    old_headers = register_user("alice", "hunter22")
    resp = _change(client, old_headers, "hunter22", "correct-horse")
    assert resp.status_code == 200

    assert _login(client, "hunter22").status_code == 401
    assert _login(client, "correct-horse").status_code == 200

    # The session that changed it carries on; every older one is signed out.
    new_headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=new_headers).status_code == 200
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401


@pytest.mark.parametrize(
    "current, new, status",
    [("wrong-password", "correct-horse", 400), ("hunter22", "123", 422), ("hunter22", "x" * 73, 422)],
)
def test_rejected_password_changes_leave_the_old_one(client, register_user, current, new, status):
    headers = register_user("alice", "hunter22")
    assert _change(client, headers, current, new).status_code == status
    assert _login(client, "hunter22").status_code == 200


def test_changing_password_requires_login(client):
    assert _change(client, {}, "a", "correct-horse").status_code == 401
