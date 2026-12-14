import pytest


PASSWORD = "StrongPassword123!"


def register_user(client, username="alice", email=None):
    if email is None:
        email = f"{username}@example.com"

    return client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": PASSWORD
        }
    )


def create_authenticated_user(client, username):
    registration = register_user(client, username)

    assert registration.status_code == 201

    login = client.post(
        "/api/auth/login",
        json={
            "identifier": username,
            "password": PASSWORD
        }
    )

    assert login.status_code == 200

    token = login.json()["access_token"]

    return registration.json(), {
        "Authorization": f"Bearer {token}"
    }


#REGISTRATION
def test_register_user(api_client):
    response = register_user(api_client)

    assert response.status_code == 201
    assert response.json()["username"] == "alice"
    assert response.json()["email"] == "alice@example.com"
    assert "password_hash" not in response.json()


def test_duplicate_username_rejected(api_client):
    register_user(api_client)

    response = register_user(
        api_client,
        username="alice",
        email="another@example.com"
    )

    assert response.status_code == 409


def test_duplicate_email_rejected(api_client):
    register_user(api_client)

    response = register_user(
        api_client,
        username="another",
        email="alice@example.com"
    )

    assert response.status_code == 409


@pytest.mark.parametrize("payload", [
    {
        "username": "ab",
        "email": "valid@example.com",
        "password": PASSWORD
    },
    {
        "username": "validuser",
        "email": "invalid-email",
        "password": PASSWORD
    },
    {
        "username": "validuser",
        "email": "valid@example.com",
        "password": "short"
    }
])
def test_registration_validates_input(api_client, payload):
    response = api_client.post(
        "/api/auth/register",
        json=payload
    )

    assert response.status_code == 422


#LOGIN AND AUTHENTICATION
@pytest.mark.parametrize(
    "identifier",
    ["alice", "alice@example.com"]
)
def test_login_accepts_username_or_email(api_client, identifier):
    register_user(api_client)

    response = api_client.post(
        "/api/auth/login",
        json={
            "identifier": identifier,
            "password": PASSWORD
        }
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_login_rejects_wrong_password(api_client):
    register_user(api_client)

    response = api_client.post(
        "/api/auth/login",
        json={
            "identifier": "alice",
            "password": "WrongPassword123!"
        }
    )

    assert response.status_code == 401


def test_profile_requires_authentication(api_client):
    response = api_client.get("/api/users/me")

    assert response.status_code == 401


def test_profile_returns_authenticated_user(api_client):
    user, headers = create_authenticated_user(
        api_client, "alice"
    )

    response = api_client.get(
        "/api/users/me",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["id"] == user["id"]
    assert response.json()["username"] == "alice"



#REACTION ATTEMPTS
def test_create_reaction(api_client):
    _, headers = create_authenticated_user(
        api_client, "alice"
    )

    response = api_client.post(
        "/api/reactions",
        json={"reaction_time_ms": 245},
        headers=headers
    )

    assert response.status_code == 201
    assert response.json()["reaction_time_ms"] == 245


def test_reaction_requires_authentication(api_client):
    response = api_client.post(
        "/api/reactions",
        json={"reaction_time_ms": 245}
    )

    assert response.status_code == 401


@pytest.mark.parametrize("reaction_time", [0, -1, 60001])
def test_reaction_validates_time(api_client, reaction_time):
    _, headers = create_authenticated_user(
        api_client, "alice"
    )

    response = api_client.post(
        "/api/reactions",
        json={"reaction_time_ms": reaction_time},
        headers=headers
    )

    assert response.status_code == 422


def test_reaction_history_only_shows_own_attempts(api_client):
    _, alice_headers = create_authenticated_user(
        api_client, "alice"
    )

    _, bob_headers = create_authenticated_user(
        api_client, "bob"
    )

    api_client.post(
        "/api/reactions",
        json={"reaction_time_ms": 245},
        headers=alice_headers
    )

    bob_response = api_client.get(
        "/api/reactions/me",
        headers=bob_headers
    )

    assert bob_response.status_code == 200
    assert bob_response.json() == []


def test_reaction_history_supports_pagination(api_client):
    _, headers = create_authenticated_user(
        api_client, "alice"
    )

    for reaction_time in [200, 250, 300]:
        api_client.post(
            "/api/reactions",
            json={"reaction_time_ms": reaction_time},
            headers=headers
        )

    response = api_client.get(
        "/api/reactions/me?skip=0&limit=2",
        headers=headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


#PERSONAL BEST
def test_personal_best_returns_fastest_attempt(api_client):
    _, headers = create_authenticated_user(
        api_client, "alice"
    )

    for reaction_time in [350, 240, 280]:
        api_client.post(
            "/api/reactions",
            json={"reaction_time_ms": reaction_time},
            headers=headers
        )

    response = api_client.get(
        "/api/reactions/best",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["best_reaction_time_ms"] == 240


def test_personal_best_is_null_without_attempts(api_client):
    _, headers = create_authenticated_user(
        api_client, "alice"
    )

    response = api_client.get(
        "/api/reactions/best",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["best_reaction_time_ms"] is None


#DELETION AND USER ISOLATION
def test_user_cannot_delete_another_users_attempt(api_client):
    _, alice_headers = create_authenticated_user(
        api_client, "alice"
    )

    _, bob_headers = create_authenticated_user(
        api_client, "bob"
    )

    created = api_client.post(
        "/api/reactions",
        json={"reaction_time_ms": 245},
        headers=alice_headers
    )

    attempt_id = created.json()["id"]

    response = api_client.delete(
        f"/api/reactions/{attempt_id}",
        headers=bob_headers
    )

    assert response.status_code == 404


def test_user_can_delete_own_attempt(api_client):
    _, headers = create_authenticated_user(
        api_client, "alice"
    )

    created = api_client.post(
        "/api/reactions",
        json={"reaction_time_ms": 245},
        headers=headers
    )

    attempt_id = created.json()["id"]

    response = api_client.delete(
        f"/api/reactions/{attempt_id}",
        headers=headers
    )

    assert response.status_code == 200

    history = api_client.get(
        "/api/reactions/me",
        headers=headers
    )

    assert history.json() == []



#DASHBOARD
def test_dashboard_returns_correct_statistics(api_client):
    _, headers = create_authenticated_user(
        api_client, "alice"
    )

    for reaction_time in [250, 200, 300]:
        api_client.post(
            "/api/reactions",
            json={"reaction_time_ms": reaction_time},
            headers=headers
        )

    response = api_client.get(
        "/api/dashboard",
        headers=headers
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_attempts"] == 3
    assert data["best_reaction_time_ms"] == 200
    assert data["average_reaction_time_ms"] == pytest.approx(250)
    assert len(data["recent_attempts"]) == 3


# GLOBAL LEADERBOARD
def test_leaderboard_orders_players_by_personal_best(api_client):
    _, alice_headers = create_authenticated_user(
        api_client, "alice"
    )

    _, bob_headers = create_authenticated_user(
        api_client, "bob"
    )

    api_client.post(
        "/api/reactions",
        json={"reaction_time_ms": 250},
        headers=alice_headers
    )

    api_client.post(
        "/api/reactions",
        json={"reaction_time_ms": 180},
        headers=bob_headers
    )

    response = api_client.get("/api/leaderboard")

    assert response.status_code == 200

    results = response.json()

    assert results[0]["username"] == "bob"
    assert results[0]["best_reaction_time_ms"] == 180
    assert results[0]["rank"] == 1

    assert results[1]["username"] == "alice"
    assert results[1]["rank"] == 2


# ITEM CRUD
def test_item_full_crud(api_client):
    # CREATE
    created = api_client.post(
        "/items/",
        json={
            "name": "Test Item",
            "description": "Original description"
        }
    )

    assert created.status_code == 200
    item_id = created.json()["id"]

    #READ ALL
    all_items = api_client.get("/items/")

    assert all_items.status_code == 200
    assert len(all_items.json()) == 1

    #READ ONE
    single = api_client.get(f"/items/{item_id}")

    assert single.status_code == 200
    assert single.json()["name"] == "Test Item"

    #UPDATE
    updated = api_client.put(
        f"/items/{item_id}",
        json={
            "name": "Updated Item",
            "description": "Updated description"
        }
    )

    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Item"
    assert updated.json()["description"] == "Updated description"

    #DELETE
    deleted = api_client.delete(f"/items/{item_id}")

    assert deleted.status_code == 200

    #VERIFY DELETE
    missing = api_client.get(f"/items/{item_id}")

    assert missing.status_code == 404