"""REST API версії 1: послуги, вакансії, кандидати, замовлення, відгуки.

Усі адреси починаються з /api/v1. API не використовує сесію для даних (stateless):
кожен запит містить усе потрібне. Документація: /apidocs (flasgger).
Змінювати послуги, вакансії й статуси може лише адміністратор або запит із ключем X-API-Key.
"""
import sqlite3

from flask import Blueprint, jsonify, request, url_for

import models
from validators import (
    MAX_SALARY, parse_number, validate_candidate, validate_feedback, validate_order, validate_service, validate_vacancy,
)

from .api_common import api_key_required, error, read_json, row_to_dict
from .catalog import MAX_QUANTITY

api_v1_bp = Blueprint("api_v1", __name__, url_prefix="/api/v1")

NOT_JSON = "Тіло запиту має бути JSON-об'єктом."


def vacancy_or_404(vacancy_id):
    vacancy = models.get_vacancy(vacancy_id)
    return vacancy, (None if vacancy else error("Вакансію не знайдено", 404))


# ------------------------------------------------------------------- послуги

@api_v1_bp.route("/services", methods=["GET"])
def list_services():
    """Список послуг агентства
    ---
    tags: [Послуги]
    responses:
      200:
        description: Масив послуг
        schema:
          type: array
          items: {$ref: '#/definitions/Service'}
    """
    return jsonify([row_to_dict(s) for s in models.get_services()]), 200


@api_v1_bp.route("/services/<int:service_id>", methods=["GET"])
def get_service(service_id):
    """Одна послуга
    ---
    tags: [Послуги]
    parameters:
      - {name: service_id, in: path, type: integer, required: true}
    responses:
      200: {description: Послуга, schema: {$ref: '#/definitions/Service'}}
      404: {description: Послугу не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    service = models.get_service(service_id)
    if service is None:
        return error("Послугу не знайдено", 404)
    return jsonify(row_to_dict(service)), 200


@api_v1_bp.route("/services", methods=["POST"])
@api_key_required
def create_service():
    """Створити послугу
    ---
    tags: [Послуги]
    security: [{ApiKey: []}]
    parameters:
      - in: body
        name: body
        required: true
        schema: {$ref: '#/definitions/ServiceInput'}
    responses:
      201: {description: Послугу створено, schema: {$ref: '#/definitions/Service'}}
      400: {description: Некоректні дані, schema: {$ref: '#/definitions/Error'}}
      401: {description: Немає ключа доступу, schema: {$ref: '#/definitions/Error'}}
    """
    data = read_json()
    if data is None:
        return error(NOT_JSON, 400)
    clean, errors = validate_service(data)
    if errors:
        return error("Некоректні дані послуги", 400, errors)
    service_id = models.add_service(**clean)
    return jsonify({"id": service_id, **clean}), 201, {"Location": url_for("api_v1.get_service", service_id=service_id)}


@api_v1_bp.route("/services/<int:service_id>", methods=["PUT"])
@api_key_required
def update_service(service_id):
    """Повністю оновити послугу
    ---
    tags: [Послуги]
    security: [{ApiKey: []}]
    parameters:
      - {name: service_id, in: path, type: integer, required: true}
      - in: body
        name: body
        required: true
        schema: {$ref: '#/definitions/ServiceInput'}
    responses:
      200: {description: Оновлену послугу, schema: {$ref: '#/definitions/Service'}}
      400: {description: Некоректні дані, schema: {$ref: '#/definitions/Error'}}
      404: {description: Послугу не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    if models.get_service(service_id) is None:
        return error("Послугу не знайдено", 404)
    data = read_json()
    if data is None:
        return error(NOT_JSON, 400)
    clean, errors = validate_service(data)
    if errors:
        return error("Некоректні дані послуги", 400, errors)
    models.update_service(service_id, **clean)
    return jsonify({"id": service_id, **clean}), 200


@api_v1_bp.route("/services/<int:service_id>", methods=["DELETE"])
@api_key_required
def delete_service(service_id):
    """Видалити послугу
    ---
    tags: [Послуги]
    security: [{ApiKey: []}]
    parameters:
      - {name: service_id, in: path, type: integer, required: true}
    responses:
      204: {description: Видалено}
      404: {description: Послугу не знайдено, schema: {$ref: '#/definitions/Error'}}
      409: {description: Послуга є в замовленнях, schema: {$ref: '#/definitions/Error'}}
    """
    if models.get_service(service_id) is None:
        return error("Послугу не знайдено", 404)
    try:
        models.delete_service(service_id)
    except sqlite3.IntegrityError:
        return error("Не можна видалити послугу, яка є в замовленнях", 409)
    return "", 204


# ------------------------------------------------------------------ вакансії

@api_v1_bp.route("/vacancies", methods=["GET"])
def list_vacancies():
    """Активні вакансії з фільтрами
    ---
    tags: [Вакансії]
    parameters:
      - {name: q, in: query, type: string, description: Текст у назві або компанії}
      - {name: city, in: query, type: string}
      - {name: min_salary, in: query, type: integer, description: Верхня межа зарплати не менша за це значення}
    responses:
      200:
        description: Масив вакансій
        schema: {type: array, items: {$ref: '#/definitions/Vacancy'}}
      400: {description: min_salary не є числом, schema: {$ref: '#/definitions/Error'}}
    """
    min_salary = parse_number(request.args.get("min_salary", 0), integer=True)
    if min_salary is None or min_salary < 0:
        return error("min_salary має бути цілим невід'ємним числом", 400)
    min_salary = min(min_salary, MAX_SALARY)          # більше значення все одно нічого не знайде
    rows = models.search_vacancies(request.args.get("q", "").strip(), request.args.get("city", "").strip(), min_salary)
    return jsonify([row_to_dict(v) for v in rows]), 200


@api_v1_bp.route("/vacancies/<int:vacancy_id>", methods=["GET"])
def get_vacancy(vacancy_id):
    """Одна вакансія
    ---
    tags: [Вакансії]
    parameters:
      - {name: vacancy_id, in: path, type: integer, required: true}
    responses:
      200: {description: Вакансія, schema: {$ref: '#/definitions/Vacancy'}}
      404: {description: Вакансію не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    vacancy, not_found = vacancy_or_404(vacancy_id)
    return not_found or (jsonify(row_to_dict(vacancy)), 200)


@api_v1_bp.route("/vacancies", methods=["POST"])
@api_key_required
def create_vacancy():
    """Створити вакансію
    ---
    tags: [Вакансії]
    security: [{ApiKey: []}]
    parameters:
      - in: body
        name: body
        required: true
        schema: {$ref: '#/definitions/VacancyInput'}
    responses:
      201: {description: Вакансію створено, schema: {$ref: '#/definitions/Vacancy'}}
      400: {description: Некоректні дані, schema: {$ref: '#/definitions/Error'}}
      401: {description: Немає ключа доступу, schema: {$ref: '#/definitions/Error'}}
    """
    data = read_json()
    if data is None:
        return error(NOT_JSON, 400)
    clean, errors = validate_vacancy({"is_active": True, **data})
    if errors:
        return error("Некоректні дані вакансії", 400, errors)
    vacancy_id = models.add_vacancy(**clean)
    return jsonify(row_to_dict(models.get_vacancy(vacancy_id))), 201, {
        "Location": url_for("api_v1.get_vacancy", vacancy_id=vacancy_id)}


@api_v1_bp.route("/vacancies/<int:vacancy_id>", methods=["PATCH"])
@api_key_required
def patch_vacancy(vacancy_id):
    """Частково оновити вакансію (передаються лише змінені поля)
    ---
    tags: [Вакансії]
    security: [{ApiKey: []}]
    parameters:
      - {name: vacancy_id, in: path, type: integer, required: true}
      - in: body
        name: body
        required: true
        schema: {$ref: '#/definitions/VacancyInput'}
    responses:
      200: {description: Оновлену вакансію, schema: {$ref: '#/definitions/Vacancy'}}
      400: {description: Некоректні дані, schema: {$ref: '#/definitions/Error'}}
      404: {description: Вакансію не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    vacancy, not_found = vacancy_or_404(vacancy_id)
    if not_found:
        return not_found
    data = read_json()
    if data is None:
        return error(NOT_JSON, 400)
    clean, errors = validate_vacancy({**row_to_dict(vacancy), **data})   # нові поля поверх наявних
    if errors:
        return error("Некоректні дані вакансії", 400, errors)
    models.update_vacancy(vacancy_id, **clean)
    return jsonify(row_to_dict(models.get_vacancy(vacancy_id))), 200


@api_v1_bp.route("/vacancies/<int:vacancy_id>", methods=["DELETE"])
@api_key_required
def delete_vacancy(vacancy_id):
    """Видалити вакансію (кандидати залишаються без прив'язки)
    ---
    tags: [Вакансії]
    security: [{ApiKey: []}]
    parameters:
      - {name: vacancy_id, in: path, type: integer, required: true}
    responses:
      204: {description: Видалено}
      404: {description: Вакансію не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    _, not_found = vacancy_or_404(vacancy_id)
    if not_found:
        return not_found
    models.delete_vacancy(vacancy_id)
    return "", 204


# ----------------------------------------------------------------- кандидати

@api_v1_bp.route("/candidates", methods=["POST"])
def create_candidate():
    """Надіслати резюме (публічний ендпоінт)
    ---
    tags: [Кандидати]
    parameters:
      - in: body
        name: body
        required: true
        schema: {$ref: '#/definitions/CandidateInput'}
    responses:
      201: {description: Резюме прийнято, schema: {$ref: '#/definitions/Candidate'}}
      400: {description: Некоректні дані або неіснуюча вакансія, schema: {$ref: '#/definitions/Error'}}
    """
    data = read_json()
    if data is None:
        return error(NOT_JSON, 400)
    clean, errors = validate_candidate(data)
    if clean["vacancy_id"] is not None and not models.get_vacancy(clean["vacancy_id"]):
        errors.append(f"Вакансії з id {clean['vacancy_id']} не існує.")
    if errors:
        return error("Некоректні дані кандидата", 400, errors)
    candidate_id = models.add_candidate(**clean)
    return jsonify(row_to_dict(models.get_candidate(candidate_id))), 201


@api_v1_bp.route("/candidates", methods=["GET"])
@api_key_required
def list_candidates():
    """Кандидати з пошуком (лише для рекрутерів)
    ---
    tags: [Кандидати]
    security: [{ApiKey: []}]
    parameters:
      - {name: q, in: query, type: string, description: ПІБ або посада}
      - {name: status, in: query, type: string}
    responses:
      200:
        description: Масив кандидатів
        schema: {type: array, items: {$ref: '#/definitions/Candidate'}}
      401: {description: Немає ключа доступу, schema: {$ref: '#/definitions/Error'}}
    """
    rows = models.search_candidates(request.args.get("q", "").strip(), request.args.get("status", ""))
    return jsonify([row_to_dict(c) for c in rows]), 200


@api_v1_bp.route("/candidates/<int:candidate_id>", methods=["PATCH"])
@api_key_required
def patch_candidate(candidate_id):
    """Змінити статус або нотатки кандидата
    ---
    tags: [Кандидати]
    security: [{ApiKey: []}]
    parameters:
      - {name: candidate_id, in: path, type: integer, required: true}
      - in: body
        name: body
        required: true
        schema:
          type: object
          properties:
            status: {type: string, example: Співбесіда}
            notes: {type: string}
    responses:
      200: {description: Оновленого кандидата, schema: {$ref: '#/definitions/Candidate'}}
      400: {description: Невідомий статус, schema: {$ref: '#/definitions/Error'}}
      404: {description: Кандидата не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    candidate = models.get_candidate(candidate_id)
    if candidate is None:
        return error("Кандидата не знайдено", 404)
    data = read_json()
    if data is None:
        return error(NOT_JSON, 400)
    status = data.get("status", candidate["status"])
    notes = data.get("notes", candidate["notes"])
    if status not in models.CANDIDATE_STATUSES or not isinstance(notes, str):
        return error("status має бути одним із: " + ", ".join(models.CANDIDATE_STATUSES), 400)
    models.update_candidate(candidate_id, status, notes.strip())
    return jsonify(row_to_dict(models.get_candidate(candidate_id))), 200


# --------------------------------------------------------------- замовлення

def read_items(items):
    """Позиції замовлення [{"service_id": 1, "quantity": 2}] -> заявка {id: кількість}; повертає (заявка, помилка)."""
    if not isinstance(items, list) or not items:
        return None, "Поле items має бути непорожнім списком."
    cart = {}
    for item in items:
        if not isinstance(item, dict):
            return None, "Кожен елемент items має бути об'єктом."
        service_id, quantity = item.get("service_id"), item.get("quantity", 1)
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in (service_id, quantity)):
            return None, "service_id і quantity мають бути цілими числами."
        if not 1 <= quantity <= MAX_QUANTITY:
            return None, f"quantity має бути від 1 до {MAX_QUANTITY}."
        cart[service_id] = min(cart.get(service_id, 0) + quantity, MAX_QUANTITY)
    return cart, None


def order_to_dict(order_id: int) -> dict:
    order, items = models.get_order_details(order_id)
    return {**row_to_dict(order), "items": [row_to_dict(i) for i in items]}


@api_v1_bp.route("/orders", methods=["POST"])
def create_order():
    """Оформити замовлення послуг (публічний ендпоінт)
    ---
    tags: [Замовлення]
    parameters:
      - in: body
        name: body
        required: true
        schema: {$ref: '#/definitions/OrderInput'}
    responses:
      201: {description: Замовлення створено, schema: {$ref: '#/definitions/Order'}}
      400: {description: Некоректні дані або неіснуюча послуга, schema: {$ref: '#/definitions/Error'}}
    """
    data = read_json()
    if data is None:
        return error(NOT_JSON, 400)
    clean, errors = validate_order(data)
    cart, items_error = read_items(data.get("items"))
    if items_error:
        errors.append(items_error)
    else:
        missing = sorted(set(cart) - {s["id"] for s in models.get_services_by_ids(cart)})
        if missing:
            errors.append(f"Послуги з id {missing[0]} не існує.")
    if errors:
        return error("Некоректні дані замовлення", 400, errors)
    order_id = models.create_order(cart=cart, **clean)
    return jsonify(order_to_dict(order_id)), 201, {"Location": url_for("api_v1.get_order", order_id=order_id)}


@api_v1_bp.route("/orders", methods=["GET"])
@api_key_required
def list_orders():
    """Усі замовлення (лише для адміністратора)
    ---
    tags: [Замовлення]
    security: [{ApiKey: []}]
    responses:
      200:
        description: Масив замовлень без позицій
        schema: {type: array, items: {$ref: '#/definitions/Order'}}
      401: {description: Немає ключа доступу, schema: {$ref: '#/definitions/Error'}}
    """
    return jsonify([row_to_dict(o) for o in models.get_orders()]), 200


@api_v1_bp.route("/orders/<int:order_id>", methods=["GET"])
@api_key_required
def get_order(order_id):
    """Замовлення з позиціями
    ---
    tags: [Замовлення]
    security: [{ApiKey: []}]
    parameters:
      - {name: order_id, in: path, type: integer, required: true}
    responses:
      200: {description: Замовлення, schema: {$ref: '#/definitions/Order'}}
      404: {description: Замовлення не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    if models.get_order_details(order_id)[0] is None:
        return error("Замовлення не знайдено", 404)
    return jsonify(order_to_dict(order_id)), 200


@api_v1_bp.route("/orders/<int:order_id>", methods=["PATCH"])
@api_key_required
def patch_order(order_id):
    """Змінити статус замовлення
    ---
    tags: [Замовлення]
    security: [{ApiKey: []}]
    parameters:
      - {name: order_id, in: path, type: integer, required: true}
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [status]
          properties:
            status: {type: string, example: В роботі}
    responses:
      200: {description: Оновлене замовлення, schema: {$ref: '#/definitions/Order'}}
      400: {description: Невідомий статус, schema: {$ref: '#/definitions/Error'}}
      404: {description: Замовлення не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    if models.get_order_details(order_id)[0] is None:
        return error("Замовлення не знайдено", 404)
    data = read_json()
    status = data.get("status") if data else None
    if status not in models.ORDER_STATUSES:
        return error("status має бути одним із: " + ", ".join(models.ORDER_STATUSES), 400)
    models.update_order_status(order_id, status)
    return jsonify(order_to_dict(order_id)), 200


# ------------------------------------------------------------------- відгуки

@api_v1_bp.route("/feedback", methods=["GET"])
def list_feedback():
    """Відгуки (email не показується)
    ---
    tags: [Відгуки]
    responses:
      200:
        description: Масив відгуків
        schema: {type: array, items: {$ref: '#/definitions/Feedback'}}
    """
    return jsonify([row_to_dict(f, hidden=("email",)) for f in models.get_feedback()]), 200


@api_v1_bp.route("/feedback", methods=["POST"])
def create_feedback():
    """Залишити відгук
    ---
    tags: [Відгуки]
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [name, email, message]
          properties:
            name: {type: string, example: Ольга}
            email: {type: string, example: olga@example.com}
            message: {type: string, example: Дякуємо за швидкий підбір!}
    responses:
      201: {description: Відгук збережено}
      400: {description: Некоректні дані, schema: {$ref: '#/definitions/Error'}}
    """
    data = read_json()
    if data is None:
        return error(NOT_JSON, 400)
    clean, errors = validate_feedback(data)
    if errors:
        return error("Некоректні дані відгуку", 400, errors)
    models.add_feedback(**clean)
    return jsonify({"status": "created", "name": clean["name"], "message": clean["message"]}), 201
