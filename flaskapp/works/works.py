from flask import request
# Namespace разделяет API на части, Resource описывает HTTP-методы,
# fields задает модели данных для Swagger и маршалинга JSON.
from flask_restx import Namespace, Resource, fields, inputs

from .store import (
    NUMERIC_FIELDS,
    SORTABLE_FIELDS,
    NotFoundError,
    StoreError,
    ValidationError,
    store,
)


# Создаем отдельную часть API литературных произведений.
api = Namespace(
    "works",
    description="Операции с литературными произведениями",
)

# Описание возвращаемых полей. Модель автоматически показывается в Swagger.
work_model = api.model(
    "LiteraryWork",
    {
        "id": fields.Integer(readonly=True, description="Уникальный идентификатор", example=5),
        "title": fields.String(required=True, description="Название", example="Мастер и Маргарита"),
        "author": fields.String(required=True, description="Автор", example="Михаил Булгаков"),
        "genre": fields.String(required=True, description="Жанр", example="роман"),
        "publication_year": fields.Integer(required=True, description="Год публикации", example=1967),
        "page_count": fields.Integer(required=True, description="Количество страниц", example=480),
        "rating": fields.Float(required=True, description="Рейтинг от 0 до 10", example=9.5),
        "is_deleted": fields.Boolean(
            readonly=True,
            description="Признак мягкого удаления",
        ),
        "deleted_at": fields.String(
            readonly=True,
            description="Дата и время мягкого удаления",
        ),
    },
)

# В теле POST и PUT поле id не передается: его назначает веб-сервис.
work_input_model = api.clone("LiteraryWorkInput", work_model)
work_input_model.pop("id")
work_input_model.pop("is_deleted")
work_input_model.pop("deleted_at")

# Для PATCH все поля необязательны, поскольку изменяется часть записи.
work_patch_model = api.model(
    "LiteraryWorkPatch",
    {
        "title": fields.String(description="Название"),
        "author": fields.String(description="Автор"),
        "genre": fields.String(description="Жанр"),
        "publication_year": fields.Integer(description="Год публикации"),
        "page_count": fields.Integer(description="Количество страниц"),
        "rating": fields.Float(description="Рейтинг от 0 до 10"),
    },
)

# Модель результата статистики для одного числового поля.
stat_value_model = api.model(
    "StatisticValue",
    {
        "minimum": fields.Float,
        "maximum": fields.Float,
        "average": fields.Float,
    },
)

# Общая модель статистики содержит все числовые поля предметной области.
statistics_model = api.model(
    "Statistics",
    {name: fields.Nested(stat_value_model, skip_none=True) for name in NUMERIC_FIELDS},
)

# Параметры GET-запроса для сортировки по всем полям записей.
list_parser = api.parser()
list_parser.add_argument(
    "sort_by",
    location="args",
    default="id",
    choices=SORTABLE_FIELDS,
    help="Поле сортировки",
)
list_parser.add_argument(
    "order",
    location="args",
    default="asc",
    choices=("asc", "desc"),
    help="Направление сортировки",
)
list_parser.add_argument(
    "include_deleted",
    location="args",
    type=inputs.boolean,
    default=False,
    help="Показывать мягко удаленные записи",
)

# DELETE выполняется только после явного подтверждения в query-параметре.
delete_parser = api.parser()
delete_parser.add_argument(
    "confirm",
    location="args",
    type=inputs.boolean,
    default=False,
    help="Подтверждение мягкого удаления",
)

# Необязательный параметр выбора одного числового поля для статистики.
statistics_parser = api.parser()
statistics_parser.add_argument(
    "field",
    location="args",
    choices=NUMERIC_FIELDS,
    help="Числовое поле; если не задано, возвращается статистика по всем полям",
)


def abort_from_error(error):
    """Преобразовать ошибку хранилища в документированный HTTP-ответ."""
    if isinstance(error, NotFoundError):
        api.abort(404, str(error))
    api.abort(400, str(error))


@api.route("/")
class WorkList(Resource):
    """Работа со списком литературных произведений."""

    # GET /api/works/?sort_by=rating&order=desc
    @api.doc("list_works")
    @api.expect(list_parser)
    @api.marshal_list_with(work_model)
    def get(self):
        """Получить список с сортировкой по любому полю."""
        args = list_parser.parse_args()
        try:
            return store.list(
                args["sort_by"],
                args["order"],
                args["include_deleted"],
            )
        except ValidationError as error:
            abort_from_error(error)

    # POST /api/works/ — данные берутся из JSON-тела запроса.
    @api.doc("create_work")
    @api.expect(work_input_model)
    @api.marshal_with(work_model, code=201)
    @api.response(400, "Некорректные данные")
    def post(self):
        """Добавить литературное произведение."""
        try:
            return store.create(request.get_json(silent=True)), 201
        except ValidationError as error:
            abort_from_error(error)


@api.route("/statistics")
class WorkStatistics(Resource):
    """Статистика по числовым полям записей."""

    # GET /api/works/statistics?field=page_count
    @api.doc("work_statistics")
    @api.expect(statistics_parser)
    @api.response(200, "Статистика рассчитана", statistics_model)
    def get(self):
        """Получить min, max и среднее по числовым полям."""
        args = statistics_parser.parse_args()
        try:
            return store.statistics(args.get("field"))
        except ValidationError as error:
            abort_from_error(error)


@api.route("/<int:work_id>")
@api.param("work_id", "Идентификатор литературного произведения")
@api.response(404, "Произведение не найдено")
class WorkItem(Resource):
    """Операции с одной записью, выбранной по целому идентификатору."""

    # Получение записи по id.
    @api.doc("get_work")
    @api.marshal_with(work_model)
    def get(self, work_id):
        """Получить произведение по идентификатору."""
        try:
            return store.get(work_id)
        except NotFoundError as error:
            abort_from_error(error)

    # PUT полностью заменяет все изменяемые поля записи.
    @api.doc("replace_work")
    @api.expect(work_input_model)
    @api.marshal_with(work_model)
    def put(self, work_id):
        """Полностью заменить данные произведения."""
        try:
            return store.update(
                work_id,
                request.get_json(silent=True),
                partial=False,
            )
        except StoreError as error:
            abort_from_error(error)

    # PATCH изменяет только переданные поля записи.
    @api.doc("update_work")
    @api.expect(work_patch_model)
    @api.marshal_with(work_model)
    def patch(self, work_id):
        """Частично изменить данные произведения."""
        try:
            return store.update(
                work_id,
                request.get_json(silent=True),
                partial=True,
            )
        except StoreError as error:
            abort_from_error(error)

    # DELETE не уничтожает данные: после confirm=true запись помечается удаленной.
    @api.doc("delete_work")
    @api.expect(delete_parser)
    @api.marshal_with(work_model)
    @api.response(200, "Произведение мягко удалено")
    @api.response(400, "Удаление не подтверждено")
    def delete(self, work_id):
        """Мягко удалить произведение после подтверждения."""
        args = delete_parser.parse_args()
        try:
            return store.soft_delete(work_id, confirmed=args["confirm"])
        except StoreError as error:
            abort_from_error(error)

