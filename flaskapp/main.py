import os
import hashlib
import re

# Подключение библиотек для создания Flask-приложения и JSON-ответов.
from flask import Flask, jsonify, redirect, request
# Flask-RESTX используется для REST API и автоматической документации Swagger.
from flask_restx import Api

# Подключение отдельной части API, оформленной как namespace.
from works.works import api as works_namespace
from works.verification import api as verification_namespace


VERIFY_TOKEN = 'TUSUR-PROKOPENKO-20261215-B00142DA'


def normalize_text(text: str) -> str:
    """Нормализовать текст перед вычислением проверочного хэша."""
    lines = [line.strip() for line in text.split("\n")]
    lines = [line for line in lines if line]
    lines = [re.sub(r"\s+", " ", line) for line in lines]
    return "\n".join(lines)


def create_app(testing=False):
    """Создает и настраивает экземпляр Flask-приложения."""
    # Создаем экземпляр приложения Flask.
    application = Flask(__name__)
    # В тестовом режиме Flask возвращает исключения тестовому клиенту.
    # RESTX_VALIDATE включает проверку тела запроса по Swagger-модели.
    application.config.update(
        TESTING=testing,
        RESTX_MASK_SWAGGER=False,
        RESTX_VALIDATE=True,
    )

    # Описываем веб-сервис. Эти сведения отображаются в Swagger UI.
    api = Api(
        application,
        version="1.0",
        title="Литературные произведения API",
        description=(
            "Лабораторная работа № 2, вариант 11. CRUD, сортировка по всем "
            "полям и статистика по числовым полям."
        ),
        doc="/docs/",
        prefix="/api",
    )
    # Регистрируем namespace литературных произведений по URL /api/works.
    api.add_namespace(works_namespace, path="/works")
    # Маршрут добавлен строго по обязательному заданию на верификацию.
    api.add_namespace(verification_namespace, path="/disease")

    @application.after_request
    def add_verify_hash(response):
        """Добавить SHA-256 тела успешного GET служебного маршрута."""
        if (
            request.method == "GET"
            and re.match(r"^/api/disease(?:/[^/]+)?/?$", request.path)
            and response.status_code == 200
        ):
            normalized = normalize_text(response.get_data(as_text=True))
            response.headers["X-Verify-Hash"] = hashlib.sha256(
                normalized.encode("utf-8")
            ).hexdigest()
        return response

    # При обращении к корню перенаправляем пользователя на документацию API.
    @application.get("/")
    def index():
        return redirect("/docs/")

    # Технический URL для проверки работоспособности веб-сервиса.
    @application.get("/health")
    def health():
        return jsonify(status="ok", service="lab2-variant11")

    return application


app = create_app()


if __name__ == "__main__":
    # Локальный запуск приложения. На PythonAnywhere приложение запускается
    # через WSGI-файл, поэтому этот блок там не выполняется.
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
    )

