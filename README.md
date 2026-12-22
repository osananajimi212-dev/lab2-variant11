# Лабораторная работа № 2. Вариант 11

REST API для предметной области «Литературные произведения». Сервис позволяет
добавлять, получать, изменять и мягко удалять записи, сортировать их по любому полю и
вычислять минимальное, максимальное и среднее значения числовых полей.

Интерактивная документация Swagger формируется автоматически библиотекой
Flask-RESTX — поддерживаемым продолжением библиотеки `flask_restplus` из
методических указаний.

## Модель данных

| Поле | Тип | Описание |
|---|---|---|
| `id` | integer | Уникальный идентификатор |
| `title` | string | Название произведения |
| `author` | string | Автор |
| `genre` | string | Жанр |
| `publication_year` | integer | Год публикации |
| `page_count` | integer | Количество страниц |
| `rating` | number | Рейтинг от 0 до 10 |
| `is_deleted` | boolean | Признак мягкого удаления; только чтение |
| `deleted_at` | string/null | Время мягкого удаления; только чтение |

Данные хранятся в памяти процесса, как в учебном примере методички. После
перезапуска сервиса восстанавливается исходный демонстрационный набор.

## Локальный запуск

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python .\flaskapp\main.py
```

После запуска доступны:

- Swagger UI: <http://127.0.0.1:5000/docs/>;
- OpenAPI JSON: <http://127.0.0.1:5000/api/swagger.json>;
- API: <http://127.0.0.1:5000/api/works/>;
- проверка работоспособности: <http://127.0.0.1:5000/health>.

## Основные запросы

```text
GET    /api/works/                         список произведений
GET    /api/works/?sort_by=rating&order=desc
GET    /api/works/statistics              статистика по всем числовым полям
GET    /api/works/statistics?field=page_count
GET    /api/works/1                       произведение по идентификатору
POST   /api/works/                        добавление
PUT    /api/works/1                       полная замена данных
PATCH  /api/works/1                       частичное изменение
DELETE /api/works/1?confirm=true          мягкое удаление с подтверждением
GET    /api/works/?include_deleted=true   список вместе с удаленными записями
```

Сортировка поддерживает все поля ответа, включая `is_deleted` и `deleted_at`.

Если успешный GET-запрос к `/api/works/` возвращает созданную проверочную
запись с `VERIFY_TOKEN`, сервис добавляет к ответу заголовок `X-Verify-Hash`.

Пример тела POST-запроса:

```json
{
  "title": "Мастер и Маргарита",
  "author": "Михаил Булгаков",
  "genre": "роман",
  "publication_year": 1967,
  "page_count": 480,
  "rating": 9.5
}
```

## Проверка

Автоматические тесты:

```powershell
python -m pytest -q
```

Демонстрационный HTTP-клиент запускается после старта сервера:

```powershell
python .\flaskapp\client.py
```

## Развёртывание на PythonAnywhere

1. Загрузить проект в домашний каталог PythonAnywhere, например командой
   `git clone`, и создать виртуальное окружение:

```bash
git clone <адрес репозитория> ~/lab2-variant11
python3.12 -m venv ~/.virtualenvs/lab2
source ~/.virtualenvs/lab2/bin/activate
pip install -r ~/lab2-variant11/requirements.txt
```

2. На вкладке **Web** создать веб-приложение с ручной настройкой и указать
   виртуальное окружение `~/.virtualenvs/lab2`.

3. В WSGI-файле PythonAnywhere оставить следующий код, заменив `USERNAME` на
   имя своей учётной записи:

```python
import sys

project_home = "/home/USERNAME/lab2-variant11/flaskapp"
if project_home not in sys.path:
    sys.path.insert(0, project_home)

from main import app as application
```

4. Нажать **Reload** на вкладке Web. Swagger будет доступен по адресу
   `https://USERNAME.pythonanywhere.com/docs/`.

