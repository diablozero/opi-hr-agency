"""Налаштування документації API (flasgger): загальний опис, схеми даних, ключ доступу."""
from flasgger import Swagger

TEMPLATE = {
    "swagger": "2.0",
    "info": {
        "title": "API кадрового агентства «Крок»",
        "description": (
            "REST API для послуг, вакансій, кандидатів, замовлень і відгуків. "
            "Змінювати послуги, вакансії й статуси можна лише з заголовком **X-API-Key** "
            "(або після входу адміністратора на сайт). Помилки повертаються у форматі "
            '`{"error": "...", "details": [...]}`.'
        ),
        "version": "2.0",
    },
    "securityDefinitions": {"ApiKey": {"type": "apiKey", "in": "header", "name": "X-API-Key"}},
    "definitions": {
        "Error": {"type": "object", "properties": {
            "error": {"type": "string", "example": "Вакансію не знайдено"},
            "details": {"type": "array", "items": {"type": "string"}}}},
        "ServiceInput": {"type": "object", "required": ["name", "price"], "properties": {
            "name": {"type": "string", "example": "Підбір персоналу"},
            "description": {"type": "string", "example": "Пошук кандидатів під вакансію"},
            "price": {"type": "number", "example": 15000},
            "icon": {"type": "string", "example": "🔍"}}},
        "Service": {"allOf": [{"$ref": "#/definitions/ServiceInput"},
                              {"type": "object", "properties": {"id": {"type": "integer", "example": 1}}}]},
        "VacancyInput": {"type": "object", "required": ["title", "company", "city", "salary_min", "salary_max", "employment"],
                         "properties": {
            "title": {"type": "string", "example": "Бухгалтер"},
            "company": {"type": "string", "example": "Виробниче підприємство"},
            "city": {"type": "string", "example": "Луцьк"},
            "salary_min": {"type": "integer", "example": 26000},
            "salary_max": {"type": "integer", "example": 30000},
            "employment": {"type": "string", "enum": ["повна зайнятість", "часткова зайнятість",
                                                      "віддалена робота", "змінний графік"]},
            "is_active": {"type": "boolean", "example": True},
            "description": {"type": "string", "example": "Ведення первинної документації, звітність, 1С."}}},
        "Vacancy": {"allOf": [{"$ref": "#/definitions/VacancyInput"},
                              {"type": "object", "properties": {"id": {"type": "integer", "example": 2}}}]},
        "CandidateInput": {"type": "object", "required": ["full_name", "email", "phone", "position", "experience", "expected_salary"],
                           "properties": {
            "full_name": {"type": "string", "example": "Іваненко Іван"},
            "email": {"type": "string", "example": "ivan@example.com"},
            "phone": {"type": "string", "example": "+380501112233"},
            "position": {"type": "string", "example": "Бухгалтер"},
            "experience": {"type": "integer", "example": 4},
            "expected_salary": {"type": "integer", "example": 27000},
            "vacancy_id": {"type": "integer", "example": 2},
            "notes": {"type": "string", "example": "Досвід роботи з 1С"}}},
        "Candidate": {"allOf": [{"$ref": "#/definitions/CandidateInput"}, {"type": "object", "properties": {
            "id": {"type": "integer"}, "status": {"type": "string", "example": "Новий"},
            "vacancy_title": {"type": "string"}, "created_at": {"type": "string"}}}]},
        "OrderInput": {"type": "object", "required": ["company", "email", "phone", "items"], "properties": {
            "company": {"type": "string", "example": "ТОВ «Тест»"},
            "email": {"type": "string", "example": "hr@test.example"},
            "phone": {"type": "string", "example": "+380501112233"},
            "comment": {"type": "string", "example": "Потрібно 2 бухгалтери"},
            "items": {"type": "array", "items": {"type": "object", "properties": {
                "service_id": {"type": "integer", "example": 1}, "quantity": {"type": "integer", "example": 2}}}}}},
        "Order": {"type": "object", "properties": {
            "id": {"type": "integer"}, "company": {"type": "string"}, "email": {"type": "string"},
            "phone": {"type": "string"}, "total_price": {"type": "number", "example": 30000},
            "status": {"type": "string", "example": "Нове"}, "date": {"type": "string"},
            "items": {"type": "array", "items": {"type": "object", "properties": {
                "name": {"type": "string"}, "quantity": {"type": "integer"}, "unit_price": {"type": "number"}}}}}},
        "Feedback": {"type": "object", "properties": {
            "id": {"type": "integer"}, "name": {"type": "string"}, "message": {"type": "string"},
            "created_at": {"type": "string"}}},
        "VacancyV2": {"type": "object", "properties": {
            "id": {"type": "integer"}, "title": {"type": "string"}, "company": {"type": "string"},
            "city": {"type": "string"}, "employment": {"type": "string"}, "description": {"type": "string"},
            "salary": {"type": "object", "properties": {"min": {"type": "integer"}, "max": {"type": "integer"},
                                                         "currency": {"type": "string", "example": "UAH"}}},
            "links": {"type": "object", "properties": {"self": {"type": "string"}, "page": {"type": "string"},
                                                       "apply": {"type": "string"}}}}},
        "VacancyPageV2": {"type": "object", "properties": {
            "data": {"type": "array", "items": {"$ref": "#/definitions/VacancyV2"}},
            "meta": {"type": "object", "properties": {"page": {"type": "integer"}, "per_page": {"type": "integer"},
                                                      "total": {"type": "integer"}, "pages": {"type": "integer"}}}}},
    },
}

# Беремо стандартні налаштування flasgger і змінюємо лише потрібне:
# без них шаблон сторінки документації отримує порожні значення (None) і ламає JavaScript.
CONFIG = {
    **Swagger.DEFAULT_CONFIG,
    "headers": [],
    "specs": [{"endpoint": "apispec", "route": "/apispec.json",
               "rule_filter": lambda rule: rule.rule.startswith("/api/"), "model_filter": lambda tag: True}],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/apidocs/",
    "auth": "{}",       # шаблон flasgger вставляє це значення в JavaScript як є
}
