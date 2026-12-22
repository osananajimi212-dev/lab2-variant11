import hashlib
import sys
from pathlib import Path

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parent / "flaskapp"))

# Подключаем фабрику Flask-приложения и учебное хранилище.
from main import create_app, normalize_text
from works.store import SORTABLE_FIELDS, store


# Корректный набор данных используется в POST- и PUT-запросах тестов.
NEW_WORK = {
    "title": "Мастер и Маргарита",
    "author": "Михаил Булгаков",
    "genre": "роман",
    "publication_year": 1967,
    "page_count": 480,
    "rating": 9.5,
}


@pytest.fixture()
def client():
    """Создать изолированный тестовый HTTP-клиент Flask."""
    # Перед каждым тестом возвращаем исходные данные.
    store.reset()
    app = create_app(testing=True)
    with app.test_client() as test_client:
        yield test_client
    store.reset()


def test_root_redirects_to_swagger(client):
    # Проверяем доступность Swagger UI и автоматически созданной OpenAPI-схемы.
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/docs/")
    assert client.get("/docs/").status_code == 200
    assert client.get("/api/swagger.json").status_code == 200


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_list_and_get(client):
    items = client.get("/api/works/").get_json()
    assert len(items) == 4
    assert client.get("/api/works/1").get_json()["title"] == "Евгений Онегин"


@pytest.mark.parametrize("field", SORTABLE_FIELDS)
@pytest.mark.parametrize("order", ("asc", "desc"))
def test_sorting_by_every_field(client, field, order):
    # Параметризация проверяет оба направления сортировки для каждого поля.
    created = client.post("/api/works/", json=NEW_WORK)
    work_id = created.get_json()["id"]
    assert client.delete(f"/api/works/{work_id}?confirm=true").status_code == 200
    response = client.get(
        f"/api/works/?sort_by={field}&order={order}&include_deleted=true"
    )
    assert response.status_code == 200
    values = [item[field] for item in response.get_json()]
    expected = sorted(
        values,
        key=lambda value: (
            value is None,
            value.casefold() if isinstance(value, str) else value,
        ),
        reverse=order == "desc",
    )
    assert values == expected


def test_invalid_sorting(client):
    assert client.get("/api/works/?sort_by=unknown").status_code == 400
    assert client.get("/api/works/?order=sideways").status_code == 400


def test_create_update_patch_delete(client):
    # Последовательно проверяем полный набор CRUD-операций.
    created = client.post("/api/works/", json=NEW_WORK)
    assert created.status_code == 201
    work_id = created.get_json()["id"]

    replacement = {**NEW_WORK, "title": "Собачье сердце", "rating": 9.1}
    replaced = client.put(f"/api/works/{work_id}", json=replacement)
    assert replaced.status_code == 200
    assert replaced.get_json()["title"] == "Собачье сердце"

    patched = client.patch(f"/api/works/{work_id}", json={"page_count": 160})
    assert patched.status_code == 200
    assert patched.get_json()["page_count"] == 160

    # Без подтверждения удаление отклоняется.
    assert client.delete(f"/api/works/{work_id}").status_code == 400

    deleted = client.delete(f"/api/works/{work_id}?confirm=true")
    assert deleted.status_code == 200
    assert deleted.get_json()["is_deleted"] is True
    assert deleted.get_json()["deleted_at"]
    assert client.get(f"/api/works/{work_id}").status_code == 404

    # Запись не уничтожена: ее можно увидеть в служебной выдаче.
    visible = client.get("/api/works/?include_deleted=true").get_json()
    assert any(item["id"] == work_id for item in visible)


def test_statistics_for_all_numeric_fields(client):
    # Сервис обязан вернуть min, max и average для всех числовых полей.
    response = client.get("/api/works/statistics")
    assert response.status_code == 200
    data = response.get_json()
    assert set(data) == {"publication_year", "page_count", "rating"}
    assert data["page_count"] == {
        "minimum": 224.0,
        "maximum": 1225.0,
        "average": 602.25,
    }


def test_statistics_for_one_field(client):
    response = client.get("/api/works/statistics?field=rating")
    assert response.status_code == 200
    data = response.get_json()
    assert set(data) == {"rating"}
    assert data["rating"]["minimum"] == 8.4
    assert data["rating"]["maximum"] == 9.2


@pytest.mark.parametrize(
    "change",
    (
        {"title": ""},
        {"publication_year": 3000},
        {"page_count": 0},
        {"rating": 11},
    ),
)
def test_invalid_values(client, change):
    response = client.post("/api/works/", json={**NEW_WORK, **change})
    assert response.status_code == 400


def test_incomplete_put_and_empty_patch(client):
    assert client.put("/api/works/1", json={"title": "Только название"}).status_code == 400
    assert client.patch("/api/works/1", json={}).status_code == 400


@pytest.mark.parametrize(
    "request_kwargs",
    (
        {},
        {"data": "not-json", "content_type": "text/plain"},
        {"json": ["not", "an", "object"]},
    ),
)
def test_non_object_request_body_uses_domain_error(client, request_kwargs):
    response = client.post("/api/works/", **request_kwargs)
    assert response.status_code == 400
    assert response.get_json()["message"] == "Тело запроса должно быть объектом JSON"


def test_unknown_id(client):
    assert client.get("/api/works/999").status_code == 404
    assert client.put("/api/works/999", json=NEW_WORK).status_code == 404
    assert client.patch("/api/works/999", json={"rating": 7.5}).status_code == 404
    assert client.delete("/api/works/999?confirm=true").status_code == 404


def test_verification_token_and_hash_header(client):
    payload = {
        "title": "TUSUR-PROKOPENKO-20261221-BE325975",
        "author": "Проверка",
        "genre": "тестовая запись",
        "publication_year": 2026,
        "page_count": 1,
        "rating": 10,
    }
    created = client.post("/api/works/", json=payload)
    assert created.status_code == 201
    assert created.get_json()["title"] == payload["title"]

    work_id = created.get_json()["id"]
    fetched = client.get(f"/api/works/{work_id}")
    assert fetched.status_code == 200
    expected_hash = hashlib.sha256(
        normalize_text(fetched.get_data(as_text=True)).encode("utf-8")
    ).hexdigest()
    assert fetched.headers["X-Verify-Hash"] == expected_hash
    assert fetched.get_json()["title"] == payload["title"]

