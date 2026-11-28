import json
import os

import requests


# Адрес сервиса можно заменить переменной окружения LAB2_BASE_URL.
BASE_URL = os.environ.get(
    "LAB2_BASE_URL",
    "http://127.0.0.1:5000/api/works",
).rstrip("/")
SESSION = requests.Session()
# Локальные запросы не должны наследовать системный HTTP-прокси.
SESSION.trust_env = False


def show(method, url, **kwargs):
    """Выполнить HTTP-запрос и вывести статус и JSON-ответ."""
    response = SESSION.request(method, url, timeout=10, **kwargs)
    print(f"{method} {url} -> {response.status_code}")
    if response.content:
        print(json.dumps(response.json(), ensure_ascii=False, indent=2))
    return response


def main():
    # Получаем записи с сортировкой рейтинга по убыванию.
    show("GET", f"{BASE_URL}/", params={"sort_by": "rating", "order": "desc"})
    # Добавляем новое литературное произведение запросом POST.
    created = show(
        "POST",
        f"{BASE_URL}/",
        json={
            "title": "Мастер и Маргарита",
            "author": "Михаил Булгаков",
            "genre": "роман",
            "publication_year": 1967,
            "page_count": 480,
            "rating": 9.5,
        },
    ).json()
    # Из ответа получаем id, назначенный веб-сервисом.
    work_id = created["id"]
    # Обновляем рейтинг, получаем статистику и удаляем созданную запись.
    show("PATCH", f"{BASE_URL}/{work_id}", json={"rating": 9.8})
    show("GET", f"{BASE_URL}/statistics", params={"field": "rating"})
    show("DELETE", f"{BASE_URL}/{work_id}")


if __name__ == "__main__":
    main()

