import json

import pytest
from fastapi.testclient import TestClient

from app import Store, create_app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("APP_CONFIG", raising=False)
    return TestClient(create_app())


def reserve(client, id, sku="A", quantity=1):
    return client.post(
        "/reservations", json={"id": id, "sku": sku, "quantity": quantity}
    )


def state(client):
    response = client.get("/state")
    assert response.status_code == 200
    return response.json()


def assert_error(response, status, code):
    assert response.status_code == status
    assert response.json() == {"detail": code}


def test_initial_state(client):
    assert state(client) == {"available": {"A": 5}, "active_ids": []}


def test_custom_config(monkeypatch, tmp_path):
    config = tmp_path / "custom.json"
    config.write_text(json.dumps({"stock": {"B": 4, "C": 7}}))
    monkeypatch.setenv("APP_CONFIG", str(config))
    client = TestClient(create_app())
    assert state(client) == {"available": {"B": 4, "C": 7}, "active_ids": []}
    assert reserve(client, "r1", "B", 2).status_code == 201
    assert state(client) == {
        "available": {"B": 2, "C": 7},
        "active_ids": ["r1"],
    }


def test_create_and_cancel(client):
    response = reserve(client, "r1", quantity=3)
    assert response.status_code == 201
    assert response.json() == {"id": "r1"}
    assert state(client) == {"available": {"A": 2}, "active_ids": ["r1"]}

    response = client.delete("/reservations/r1")
    assert response.status_code == 204
    assert response.content == b""
    assert state(client) == {"available": {"A": 5}, "active_ids": []}


def test_control_scenario(client):
    assert reserve(client, "r1", quantity=5).status_code == 201
    full = {"available": {"A": 0}, "active_ids": ["r1"]}
    assert state(client) == full
    assert_error(reserve(client, "r2"), 409, "insufficient_stock")
    assert state(client) == full

    assert client.delete("/reservations/r1").status_code == 204
    assert state(client) == {"available": {"A": 5}, "active_ids": []}
    response = reserve(client, "r2")
    assert response.status_code == 201
    assert response.json() == {"id": "r2"}
    assert state(client) == {"available": {"A": 4}, "active_ids": ["r2"]}

    before = state(client)
    assert_error(reserve(client, "r1"), 409, "duplicate_id")
    assert state(client) == before


@pytest.mark.parametrize(
    "sku,quantity,status,code",
    [
        ("B", 0, 404, "unknown_sku"),
        ("A", 0, 422, "invalid_quantity"),
        ("A", -1, 422, "invalid_quantity"),
        ("A", 6, 409, "insufficient_stock"),
    ],
)
def test_reserve_errors(client, sku, quantity, status, code):
    before = state(client)
    assert_error(reserve(client, "r1", sku, quantity), status, code)
    assert state(client) == before
    assert reserve(client, "r1").status_code == 201


def test_duplicate_is_checked_first(client):
    assert reserve(client, "r1").status_code == 201
    before = state(client)
    assert_error(reserve(client, "r1", "B", 0), 409, "duplicate_id")
    assert state(client) == before


def test_cancel_missing(client):
    before = state(client)
    assert_error(client.delete("/reservations/missing"), 404, "not_active")
    assert state(client) == before


def test_cancel_twice(client):
    assert reserve(client, "r1").status_code == 201
    assert client.delete("/reservations/r1").status_code == 204
    before = state(client)
    assert_error(client.delete("/reservations/r1"), 404, "not_active")
    assert state(client) == before


@pytest.mark.parametrize(
    "payload",
    [
        {"id": "r1", "quantity": 1},
        {"id": "", "sku": "A", "quantity": 1},
        {"id": "r 1", "sku": "A", "quantity": 1},
        {"id": "r1", "sku": "A", "quantity": 1.5},
        {"id": "r1", "sku": "A", "quantity": "1"},
    ],
)
def test_validation(client, payload):
    before = state(client)
    response = client.post("/reservations", json=payload)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert state(client) == before


def test_invalid_json(client):
    before = state(client)
    response = client.post(
        "/reservations",
        content='{"id":',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert state(client) == before


def test_sorted_ids(client):
    assert reserve(client, "r2").status_code == 201
    assert reserve(client, "r1").status_code == 201
    assert state(client)["active_ids"] == ["r1", "r2"]


def test_store_without_server():
    stock = {"A": 5}
    shop = Store(stock)
    assert shop.reserve("r1", "A", 3) is True
    assert stock == {"A": 5}
    assert shop.state() == {"available": {"A": 2}, "active_ids": ["r1"]}
    assert shop.cancel("r1") is True
    assert shop.reserve("r1", "A", 1) == "duplicate_id"
    assert shop.state() == {"available": {"A": 5}, "active_ids": []}


def test_invalid_cancel_id(client):
    before = state(client)
    response = client.delete("/reservations/r%201")
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert state(client) == before

def test_ci_demo():
    shop = Store({"A": 5})
    assert shop.stock["A"] == 5
