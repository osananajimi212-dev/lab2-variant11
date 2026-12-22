from copy import deepcopy
from datetime import date, datetime, timezone
from threading import RLock


# Все поля модели данных литературного произведения.
ALL_FIELDS = (
    "id",
    "title",
    "author",
    "genre",
    "publication_year",
    "page_count",
    "rating",
)
SERVER_FIELDS = ("is_deleted", "deleted_at")
SORTABLE_FIELDS = ALL_FIELDS + SERVER_FIELDS
MUTABLE_FIELDS = ALL_FIELDS[1:]
# По условию методички два-три поля имеют строковый тип, остальные — числовой.
STRING_FIELDS = ("title", "author", "genre")
NUMERIC_FIELDS = ("publication_year", "page_count", "rating")


# Начальные данные хранятся в оперативной памяти, как в примере методички.
SEED_WORKS = [
    {
        "id": 1,
        "title": "Евгений Онегин",
        "author": "Александр Пушкин",
        "genre": "роман в стихах",
        "publication_year": 1833,
        "page_count": 224,
        "rating": 8.7,
        "is_deleted": False,
        "deleted_at": None,
    },
    {
        "id": 2,
        "title": "Преступление и наказание",
        "author": "Фёдор Достоевский",
        "genre": "роман",
        "publication_year": 1866,
        "page_count": 672,
        "rating": 9.2,
        "is_deleted": False,
        "deleted_at": None,
    },
    {
        "id": 3,
        "title": "Война и мир",
        "author": "Лев Толстой",
        "genre": "роман-эпопея",
        "publication_year": 1869,
        "page_count": 1225,
        "rating": 9.0,
        "is_deleted": False,
        "deleted_at": None,
    },
    {
        "id": 4,
        "title": "Отцы и дети",
        "author": "Иван Тургенев",
        "genre": "роман",
        "publication_year": 1862,
        "page_count": 288,
        "rating": 8.4,
        "is_deleted": False,
        "deleted_at": None,
    },
]


class StoreError(Exception):
    """Базовая ошибка хранилища."""


class ValidationError(StoreError):
    """Ошибка проверки входных данных."""


class NotFoundError(StoreError):
    """Запись не найдена."""


class LiteraryWorkStore:
    """Хранилище записей и операции над литературными произведениями."""

    def __init__(self):
        # Блокировка защищает общий список при одновременных HTTP-запросах.
        self._lock = RLock()
        self.reset()

    def reset(self):
        """Восстановить исходный набор записей."""
        with self._lock:
            self._items = deepcopy(SEED_WORKS)
            self._next_id = max(item["id"] for item in self._items) + 1

    @staticmethod
    def _validate(payload, partial=False):
        """Проверить входной JSON и вернуть очищенные значения полей."""
        # Тело POST, PUT или PATCH запроса должно быть JSON-объектом.
        if not isinstance(payload, dict):
            raise ValidationError("Тело запроса должно быть объектом JSON")

        # Запрещаем неизвестные поля и ручное изменение идентификатора.
        unknown = set(payload) - set(MUTABLE_FIELDS)
        if unknown:
            raise ValidationError(
                "Неизвестные поля: " + ", ".join(sorted(unknown))
            )

        # Для POST и PUT обязательны все поля, а для PATCH — хотя бы одно.
        if not partial:
            missing = set(MUTABLE_FIELDS) - set(payload)
            if missing:
                raise ValidationError(
                    "Не заполнены обязательные поля: "
                    + ", ".join(sorted(missing))
                )
        elif not payload:
            raise ValidationError("Для изменения нужно передать хотя бы одно поле")

        # Проверяем три строковых поля модели.
        cleaned = {}
        for field in STRING_FIELDS:
            if field in payload:
                value = payload[field]
                if not isinstance(value, str) or not value.strip():
                    raise ValidationError(f"Поле {field} должно быть непустой строкой")
                cleaned[field] = value.strip()

        # Год публикации должен быть целым и не превышать текущий год.
        if "publication_year" in payload:
            value = payload["publication_year"]
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValidationError("publication_year должен быть целым числом")
            if not 1 <= value <= date.today().year:
                raise ValidationError(
                    f"publication_year должен быть от 1 до {date.today().year}"
                )
            cleaned["publication_year"] = value

        # Количество страниц должно быть положительным целым числом.
        if "page_count" in payload:
            value = payload["page_count"]
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValidationError("page_count должен быть положительным целым числом")
            cleaned["page_count"] = value

        # Рейтинг задается числом от 0 до 10.
        if "rating" in payload:
            value = payload["rating"]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValidationError("rating должен быть числом")
            if not 0 <= value <= 10:
                raise ValidationError("rating должен быть от 0 до 10")
            cleaned["rating"] = float(value)

        return cleaned

    def list(self, sort_by="id", order="asc", include_deleted=False):
        """Вернуть записи с сортировкой по любому полю модели."""
        # Проверяем имя поля и направление сортировки из GET-параметров.
        if sort_by not in SORTABLE_FIELDS:
            raise ValidationError(
                "sort_by должен быть одним из: " + ", ".join(SORTABLE_FIELDS)
            )
        if order not in ("asc", "desc"):
            raise ValidationError("order должен иметь значение asc или desc")

        with self._lock:
            items = deepcopy(self._items)

        # По умолчанию мягко удаленные записи не попадают в выдачу.
        if not include_deleted:
            items = [item for item in items if not item["is_deleted"]]

        # Строки сравниваются без учета регистра, числа — по значению.
        def sort_key(item):
            value = item[sort_by]
            normalized = value.casefold() if isinstance(value, str) else value
            # Составной ключ позволяет сортировать deleted_at, где часть
            # значений равна None, не сравнивая None со строкой.
            return value is None, normalized

        return sorted(items, key=sort_key, reverse=order == "desc")

    def get(self, work_id):
        """Получить одну запись по идентификатору."""
        with self._lock:
            for item in self._items:
                if item["id"] == work_id:
                    if not item["is_deleted"]:
                        return deepcopy(item)
        raise NotFoundError(f"Произведение с id={work_id} не найдено")

    def create(self, payload):
        """Проверить данные и добавить новую запись."""
        cleaned = self._validate(payload)
        with self._lock:
            # Идентификатор формируется веб-сервисом автоматически.
            item = {
                "id": self._next_id,
                **cleaned,
                "is_deleted": False,
                "deleted_at": None,
            }
            self._next_id += 1
            self._items.append(item)
            return deepcopy(item)

    def update(self, work_id, payload, partial=False):
        """Полностью или частично обновить запись по идентификатору."""
        cleaned = self._validate(payload, partial=partial)
        with self._lock:
            for index, item in enumerate(self._items):
                if item["id"] == work_id:
                    if item["is_deleted"]:
                        raise NotFoundError(
                            f"Произведение с id={work_id} не найдено"
                        )
                    if partial:
                        item.update(cleaned)
                    else:
                        self._items[index] = {
                            "id": work_id,
                            **cleaned,
                            "is_deleted": False,
                            "deleted_at": None,
                        }
                    return deepcopy(self._items[index])
        raise NotFoundError(f"Произведение с id={work_id} не найдено")

    def soft_delete(self, work_id, confirmed=False):
        """Пометить запись удаленной после явного подтверждения."""
        if not confirmed:
            raise ValidationError(
                "Для мягкого удаления укажите параметр confirm=true"
            )

        with self._lock:
            for item in self._items:
                if item["id"] == work_id:
                    if item["is_deleted"]:
                        raise ValidationError(
                            f"Произведение с id={work_id} уже удалено"
                        )
                    # Запись остается в хранилище, меняется только ее состояние.
                    item["is_deleted"] = True
                    item["deleted_at"] = datetime.now(timezone.utc).isoformat()
                    return deepcopy(item)
        raise NotFoundError(f"Произведение с id={work_id} не найдено")

    def statistics(self, field=None):
        """Рассчитать минимум, максимум и среднее числовых полей."""
        # Параметр field позволяет запросить одно числовое поле или все сразу.
        if field is not None and field not in NUMERIC_FIELDS:
            raise ValidationError(
                "field должен быть одним из: " + ", ".join(NUMERIC_FIELDS)
            )

        with self._lock:
            items = [
                deepcopy(item)
                for item in self._items
                if not item["is_deleted"]
            ]
        if not items:
            raise ValidationError("Невозможно вычислить статистику: список пуст")

        # Формируем отдельный блок статистики для каждого выбранного поля.
        selected_fields = (field,) if field else NUMERIC_FIELDS
        result = {}
        for name in selected_fields:
            values = [item[name] for item in items]
            result[name] = {
                "minimum": min(values),
                "maximum": max(values),
                "average": round(sum(values) / len(values), 2),
            }
        return result


# Один экземпляр хранилища используется всеми ресурсами namespace.
store = LiteraryWorkStore()

