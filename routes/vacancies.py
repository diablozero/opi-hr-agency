"""Вакансії: пошук і фільтр, відгук кандидата на вакансію (резюме)."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import models
from security import FORM_LIMIT, rate_limit_exceeded
from validators import salary_filter, validate_candidate

vacancies_bp = Blueprint("vacancies", __name__)


PER_PAGE = 5


@vacancies_bp.route("/vacancies")
def vacancies():
    """Список вакансій: фільтри, сортування і сторінки з рядка адреси.

    ?q=...&city=...&min_salary=...&sort=salary_desc&page=2
    """
    query = request.args.get("q", "").strip()[:100]
    city = request.args.get("city", "").strip()[:100]
    min_salary = salary_filter(request.args.get("min_salary"))
    sort = request.args.get("sort", "salary_desc")
    if sort not in models.VACANCY_SORTS:
        sort = "salary_desc"
    found = models.search_vacancies(query, city, min_salary, sort=sort)
    pages = max(1, -(-len(found) // PER_PAGE))
    page = min(max(request.args.get("page", 1, type=int), 1), pages)
    filters = {"q": query, "city": city, "min_salary": min_salary or "", "sort": sort}
    return render_template(
        "vacancies.html",
        vacancies=found[(page - 1) * PER_PAGE:page * PER_PAGE],
        total=len(found), page=page, pages=pages,
        cities=models.get_cities(), sorts=models.VACANCY_SORTS,
        filters=filters,
        # параметри для посилань пагінації: лише непорожні, щоб адреса була короткою
        page_args={k: v for k, v in filters.items() if v and not (k == "sort" and v == "salary_desc")},
    )


@vacancies_bp.route("/vacancies/<int:vacancy_id>")
def vacancy_page(vacancy_id):
    """Сторінка вакансії: опис, умови, схожі вакансії, кнопка відгуку."""
    vacancy = models.get_vacancy(vacancy_id)
    if vacancy is None or not vacancy["is_active"]:
        abort(404)
    return render_template("vacancy.html", vacancy=vacancy, similar=models.similar_vacancies(vacancy))


@vacancies_bp.route("/apply", methods=["GET", "POST"])
@vacancies_bp.route("/vacancies/<int:vacancy_id>/apply", methods=["GET", "POST"])
def apply(vacancy_id=None):
    """Форма резюме: загальна або для конкретної вакансії."""
    vacancy = models.get_vacancy(vacancy_id) if vacancy_id else None
    if vacancy_id and (vacancy is None or not vacancy["is_active"]):
        abort(404)
    if request.method == "POST":
        data, errors = validate_candidate({**request.form, "vacancy_id": vacancy_id or ""})
        if not errors and rate_limit_exceeded("apply", FORM_LIMIT):
            errors = ["Ви надіслали забагато резюме поспіль. Спробуйте трохи пізніше."]
        if not errors:
            models.add_candidate(**data)
            flash("Дякуємо! Резюме отримано, рекрутер зв'яжеться з вами.", "success")
            return redirect(url_for("vacancies.vacancy_page", vacancy_id=vacancy_id) if vacancy_id
                            else url_for("vacancies.vacancies"))
        for error in errors:
            flash(error, "error")
    return render_template("apply.html", vacancy=vacancy, form=request.form)
