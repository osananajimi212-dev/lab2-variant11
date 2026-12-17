from copy import deepcopy
from uuid import uuid4

from flask import request
from flask_restx import Namespace, Resource, fields


api = Namespace(
    "disease",
    description="Служебный маршрут обязательной проверки преподавателя",
)

disease_model = api.model(
    "VerificationRecord",
    {
        "id": fields.String(readonly=True),
        "country": fields.String(required=True),
        "disease": fields.String(required=True),
        "date": fields.String(required=True),
        "sick": fields.Integer(required=True),
        "recovered": fields.Integer(required=True),
        "deaths": fields.Integer(required=True),
    },
)

disease_input_model = api.clone("VerificationRecordInput", disease_model)
disease_input_model.pop("id")

_records = []


def reset_verification_records():
    """Очистить служебные записи между автоматическими тестами."""
    _records.clear()


@api.route("/")
class VerificationList(Resource):
    @api.marshal_with(disease_model)
    def get(self):
        """Получить последнюю запись для проверки X-Verify-Hash."""
        if not _records:
            api.abort(404, "Verification record not found")
        return deepcopy(_records[-1])

    @api.expect(disease_input_model, validate=True)
    @api.marshal_with(disease_model, code=201)
    def post(self):
        """Создать служебную запись с персональным токеном."""
        record = {
            "id": uuid4().hex[:8],
            **request.get_json(),
        }
        _records.append(record)
        return deepcopy(record), 201


@api.route("/<string:record_id>")
class VerificationItem(Resource):
    @api.marshal_with(disease_model)
    def get(self, record_id):
        """Получить одну служебную запись по идентификатору."""
        for record in _records:
            if record["id"] == record_id:
                return deepcopy(record)
        api.abort(404, "Verification record not found")
