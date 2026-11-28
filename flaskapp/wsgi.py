# WSGI-точка входа для размещения приложения на PythonAnywhere.
from main import app


if __name__ == "__main__":
    # Этот блок нужен только для необязательного локального запуска файла.
    app.run()

