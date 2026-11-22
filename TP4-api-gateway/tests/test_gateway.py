import os

from fastapi.testclient import TestClient

from gateway import main as gateway

TOKEN = os.getenv("GATEWAY_TOKEN", "ci-test-token")

gateway.GATEWAY_TOKEN = TOKEN

client = TestClient(gateway.app)


def test_health_is_public():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_users_requires_authentication():
    response = client.get("/users")

    assert response.status_code == 401


def test_users_with_invalid_token():
    response = client.get(
        "/users",
        headers={"Authorization": "Bearer wrong-token"},
    )

    assert response.status_code == 401


def test_profile_aggregates_user_and_orders(monkeypatch):
    async def fake_fetch_json(url):
        if url.endswith("/users"):
            return [
                {"id": 1, "name": "Alice", "email": "alice@test.com"},
                {"id": 2, "name": "Bob", "email": "bob@test.com"},
            ]

        if url.endswith("/orders"):
            return [
                {"id": 101, "userId": 1, "item": "Laptop"},
                {"id": 102, "userId": 2, "item": "Phone"},
                {"id": 103, "userId": 1, "item": "Keyboard"},
            ]

        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(gateway, "fetch_json", fake_fetch_json)

    response = client.get(
        "/profile/1",
        headers={"Authorization": f"Bearer {TOKEN}"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["user"]["id"] == 1
    assert [order["id"] for order in data["orders"]] == [101, 103]


def test_profile_unknown_user(monkeypatch):
    async def fake_fetch_json(url):
        if url.endswith("/users"):
            return [{"id": 1, "name": "Alice", "email": "alice@test.com"}]

        return [{"id": 101, "userId": 1, "item": "Laptop"}]

    monkeypatch.setattr(gateway, "fetch_json", fake_fetch_json)

    response = client.get(
        "/profile/999",
        headers={"Authorization": f"Bearer {TOKEN}"},
    )

    assert response.status_code == 404


def test_backend_down_returns_generic_502(monkeypatch):
    # Microservice injoignable : la Gateway ne doit révéler ni l'URL interne
    # ni le message technique d'erreur.
    monkeypatch.setattr(gateway, "USERS_SERVICE", "http://127.0.0.1:9")

    response = client.get(
        "/users",
        headers={"Authorization": f"Bearer {TOKEN}"},
    )

    assert response.status_code == 502
    assert response.json() == {"detail": "A backend service is unavailable"}
    assert "127.0.0.1" not in response.text


def test_missing_token_configuration_refuses_access(monkeypatch):
    # Sans GATEWAY_TOKEN configuré, aucune requête métier ne doit passer,
    # même avec un en-tête Bearer vide.
    monkeypatch.setattr(gateway, "GATEWAY_TOKEN", "")

    response = client.get("/users", headers={"Authorization": "Bearer "})

    assert response.status_code == 500
    assert response.json() == {"detail": "Gateway authentication is not configured"}


def test_token_without_bearer_prefix_is_rejected():
    response = client.get("/users", headers={"Authorization": TOKEN})

    assert response.status_code == 401
