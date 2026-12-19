"""REST API версії 2 (лише читання): вакансії й послуги в «конверті» з пагінацією.

Відмінності від v1:
- відповідь-список має вигляд {"data": [...], "meta": {...}} - клієнт бачить загальну кількість і сторінки;
- зарплата - вкладений об'єкт {"min", "max", "currency"} замість двох полів;
- кожен запис має посилання "links" на себе (і на форму відгуку для вакансій).
Версія 1 працює далі без змін, тому старі клієнти не ламаються.
"""
from flask import Blueprint, jsonify, request, url_for

import models
from validators import MAX_SALARY, parse_number

from .api_common import error, get_page_args

api_v2_bp = Blueprint("api_v2", __name__, url_prefix="/api/v2")


def vacancy_v2(v) -> dict:
    return {
        "id": v["id"],
        "title": v["title"],
        "company": v["company"],
        "city": v["city"],
        "employment": v["employment"],
        "description": v["description"],
        "salary": {"min": v["salary_min"], "max": v["salary_max"], "currency": "UAH"},
        "links": {
            "self": url_for("api_v2.get_vacancy", vacancy_id=v["id"]),
            "page": url_for("vacancies.vacancy_page", vacancy_id=v["id"]),
            "apply": url_for("vacancies.apply", vacancy_id=v["id"]),
        },
    }


def service_v2(s) -> dict:
    return {
        "id": s["id"],
        "name": s["name"],
        "description": s["description"],
        "icon": s["icon"],
        "price": {"from": s["price"], "currency": "UAH"},
        "links": {"self": url_for("api_v2.list_services") + f"#{s['id']}"},
    }


def paginate(items: list, page: int, per_page: int) -> dict:
    """Ділить список на сторінки; повертає конверт з даними й метаданими."""
    total = len(items)
    pages = max(1, -(-total // per_page))          # ділення з округленням угору
    start = (page - 1) * per_page
    return {"data": items[start:start + per_page],
            "meta": {"page": page, "per_page": per_page, "total": total, "pages": pages}}


@api_v2_bp.route("/vacancies", methods=["GET"])
def list_vacancies():
    """Вакансії з пагінацією (версія 2)
    ---
    tags: [v2]
    parameters:
      - {name: q, in: query, type: string}
      - {name: city, in: query, type: string}
      - {name: min_salary, in: query, type: integer}
      - {name: sort, in: query, type: string, enum: [salary_desc, salary_asc, newest, title], default: salary_desc}
      - {name: page, in: query, type: integer, default: 1}
      - {name: per_page, in: query, type: integer, default: 10, description: від 1 до 50}
    responses:
      200:
        description: "Конверт: data і meta"
        schema: {$ref: '#/definitions/VacancyPageV2'}
      400: {description: Некоректні параметри, schema: {$ref: '#/definitions/Error'}}
    """
    page, per_page, message = get_page_args()
    min_salary = parse_number(request.args.get("min_salary", 0), integer=True)
    if message or min_salary is None or min_salary < 0:
        return error(message or "min_salary має бути цілим невід'ємним числом", 400)
    sort = request.args.get("sort", "salary_desc")
    if sort not in models.VACANCY_SORTS:
        return error(f"sort - одне з: {', '.join(models.VACANCY_SORTS)}", 400)
    rows = models.search_vacancies(request.args.get("q", "").strip(), request.args.get("city", "").strip(),
                                   min(min_salary, MAX_SALARY), sort=sort)
    return jsonify(paginate([vacancy_v2(v) for v in rows], page, per_page)), 200


@api_v2_bp.route("/vacancies/<int:vacancy_id>", methods=["GET"])
def get_vacancy(vacancy_id):
    """Одна вакансія (версія 2)
    ---
    tags: [v2]
    parameters:
      - {name: vacancy_id, in: path, type: integer, required: true}
    responses:
      200: {description: Вакансія у форматі v2, schema: {$ref: '#/definitions/VacancyV2'}}
      404: {description: Вакансію не знайдено, schema: {$ref: '#/definitions/Error'}}
    """
    vacancy = models.get_vacancy(vacancy_id)
    if vacancy is None or not vacancy["is_active"]:
        return error("Вакансію не знайдено", 404)
    return jsonify({"data": vacancy_v2(vacancy)}), 200


@api_v2_bp.route("/services", methods=["GET"])
def list_services():
    """Послуги з пагінацією (версія 2)
    ---
    tags: [v2]
    parameters:
      - {name: page, in: query, type: integer, default: 1}
      - {name: per_page, in: query, type: integer, default: 10}
    responses:
      200: {description: "Конверт: data і meta"}
      400: {description: Некоректні параметри, schema: {$ref: '#/definitions/Error'}}
    """
    page, per_page, message = get_page_args()
    if message:
        return error(message, 400)
    return jsonify(paginate([service_v2(s) for s in models.get_services()], page, per_page)), 200
