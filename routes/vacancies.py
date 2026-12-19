"""Вакансії: пошук і фільтр, відгук кандидата на вакансію (резюме)."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import models
from validators import parse_number, validate_candidate

vacancies_bp = Blueprint("vacancies", __name__)


@vacancies_bp.route("/vacancies")
def vacancies():
    """Список вакансій з фільтрами з рядка адреси: ?q=...&city=...&min_salary=..."""
    query = request.args.get("q", "").strip()
    city = request.args.get("city", "").strip()
    min_salary = parse_number(request.args.get("min_salary", "") or 0, integer=True) or 0
    return render_template(
        "vacancies.html",
        vacancies=models.search_vacancies(query, city, max(min_salary, 0)),
        cities=models.get_cities(),
        filters={"q": query, "city": city, "min_salary": min_salary or ""},
    )


@vacancies_bp.route("/apply", methods=["GET", "POST"])
@vacancies_bp.route("/vacancies/<int:vacancy_id>/apply", methods=["GET", "POST"])
def apply(vacancy_id=None):
    """Форма резюме: загальна або для конкретної вакансії."""
    vacancy = models.get_vacancy(vacancy_id) if vacancy_id else None
    if vacancy_id and (vacancy is None or not vacancy["is_active"]):
        abort(404)
    if request.method == "POST":
        data, errors = validate_candidate({**request.form, "vacancy_id": vacancy_id or ""})
        if not errors:
            models.add_candidate(**data)
            flash("Дякуємо! Резюме отримано, рекрутер зв'яжеться з вами.", "success")
            return redirect(url_for("vacancies.vacancies"))
        for error in errors:
            flash(error, "error")
    return render_template("apply.html", vacancy=vacancy, form=request.form)
