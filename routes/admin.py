"""Адмін-панель: замовлення, відгуки, послуги, вакансії, кандидати. Доступна лише ролі admin."""
import csv
import io
import re
import sqlite3
from datetime import datetime

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for

import models
from validators import EMPLOYMENT_TYPES, validate_candidate, validate_service, validate_vacancy

from .auth import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def flash_errors(errors) -> None:
    for error in errors:
        flash(error, "error")


# ------------------------------------------------- головна панель

@admin_bp.route("/")
@admin_required
def dashboard():
    return render_template(
        "admin/dashboard.html",
        orders=models.get_orders(),
        feedback=models.get_feedback(),
        order_counts=models.count_by_status("orders", models.ORDER_STATUSES),
        candidate_counts=models.count_by_status("candidates", models.CANDIDATE_STATUSES),
    )


# ------------------------------------------------- замовлення та відгуки

@admin_bp.route("/orders/<int:order_id>")
@admin_required
def order_details(order_id):
    order, items = models.get_order_details(order_id)
    if order is None:
        abort(404)
    return render_template("admin/order_details.html", order=order, items=items, statuses=models.ORDER_STATUSES)


@admin_bp.route("/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def update_order(order_id):
    try:
        models.update_order_status(order_id, request.form.get("status", ""))
        flash(f"Статус замовлення №{order_id} оновлено.", "success")
    except ValueError:
        flash("Невідомий статус замовлення.", "error")
    return redirect(url_for("admin.order_details", order_id=order_id))


@admin_bp.route("/orders/<int:order_id>/delete", methods=["POST"])
@admin_required
def delete_order(order_id):
    models.delete_order(order_id)
    flash(f"Замовлення №{order_id} видалено.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/feedback/<int:feedback_id>/delete", methods=["POST"])
@admin_required
def delete_feedback(feedback_id):
    models.delete_feedback(feedback_id)
    flash("Відгук видалено.", "success")
    return redirect(url_for("admin.dashboard"))


# ------------------------------------------------------------- послуги

@admin_bp.route("/services")
@admin_required
def services():
    return render_template("admin/services.html", services=models.get_services())


@admin_bp.route("/services/new", methods=["GET", "POST"])
@admin_bp.route("/services/<int:service_id>/edit", methods=["GET", "POST"])
@admin_required
def service_form(service_id=None):
    service = models.get_service(service_id) if service_id else None
    if service_id and service is None:
        abort(404)
    if request.method == "POST":
        data, errors = validate_service(request.form)
        if not errors:
            if service_id:
                models.update_service(service_id, **data)
            else:
                models.add_service(**data)
            flash(f"Послугу «{data['name']}» збережено.", "success")
            return redirect(url_for("admin.services"))
        flash_errors(errors)
        service = request.form                  # показуємо форму з тим, що ввів користувач
    return render_template("admin/service_form.html", service=service or {}, is_new=service_id is None)


@admin_bp.route("/services/<int:service_id>/delete", methods=["POST"])
@admin_required
def delete_service(service_id):
    try:
        models.delete_service(service_id)
        flash("Послугу видалено.", "success")
    except sqlite3.IntegrityError:
        # Спрацював зовнішній ключ: послуга є в існуючих замовленнях
        flash("Не можна видалити послугу, яка є в замовленнях.", "error")
    return redirect(url_for("admin.services"))


# ------------------------------------------------------------ вакансії

@admin_bp.route("/vacancies")
@admin_required
def vacancies():
    return render_template("admin/vacancies.html", vacancies=models.search_vacancies(active_only=False))


@admin_bp.route("/vacancies/new", methods=["GET", "POST"])
@admin_bp.route("/vacancies/<int:vacancy_id>/edit", methods=["GET", "POST"])
@admin_required
def vacancy_form(vacancy_id=None):
    vacancy = models.get_vacancy(vacancy_id) if vacancy_id else None
    if vacancy_id and vacancy is None:
        abort(404)
    if request.method == "POST":
        data, errors = validate_vacancy(request.form)
        if not errors:
            if vacancy_id:
                models.update_vacancy(vacancy_id, **data)
            else:
                models.add_vacancy(**data)
            flash(f"Вакансію «{data['title']}» збережено.", "success")
            return redirect(url_for("admin.vacancies"))
        flash_errors(errors)
        vacancy = request.form
    return render_template("admin/vacancy_form.html", vacancy=vacancy or {"is_active": 1},
                           is_new=vacancy_id is None, employment_types=EMPLOYMENT_TYPES)


@admin_bp.route("/vacancies/<int:vacancy_id>/delete", methods=["POST"])
@admin_required
def delete_vacancy(vacancy_id):
    models.delete_vacancy(vacancy_id)
    flash("Вакансію видалено. Кандидатів збережено без прив'язки до вакансії.", "success")
    return redirect(url_for("admin.vacancies"))


# ----------------------------------------------------------- кандидати

@admin_bp.route("/candidates")
@admin_required
def candidates():
    query = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    return render_template("admin/candidates.html", candidates=models.search_candidates(query, status),
                           statuses=models.CANDIDATE_STATUSES, filters={"q": query, "status": status})


@admin_bp.route("/candidates/new", methods=["GET", "POST"])
@admin_required
def new_candidate():
    """Рекрутер додає кандидата сам (наприклад, після дзвінка)."""
    if request.method == "POST":
        data, errors = validate_candidate(request.form)
        if data["vacancy_id"] and models.get_vacancy(data["vacancy_id"]) is None:
            errors.append("Обраної вакансії не існує.")
        if not errors:
            candidate_id = models.add_candidate(**data)
            flash("Кандидата додано.", "success")
            return redirect(url_for("admin.candidate_details", candidate_id=candidate_id))
        flash_errors(errors)
    return render_template("admin/candidate_form.html", form=request.form,
                           vacancies=models.search_vacancies(active_only=False))


@admin_bp.route("/candidates/<int:candidate_id>", methods=["GET", "POST"])
@admin_required
def candidate_details(candidate_id):
    candidate = models.get_candidate(candidate_id)
    if candidate is None:
        abort(404)
    if request.method == "POST":
        try:
            models.update_candidate(candidate_id, request.form.get("status", ""),
                                    request.form.get("notes", "").strip()[:1000])
            flash("Дані кандидата оновлено.", "success")
        except ValueError:
            flash("Невідомий статус кандидата.", "error")
        return redirect(url_for("admin.candidate_details", candidate_id=candidate_id))
    return render_template("admin/candidate_details.html", candidate=candidate, statuses=models.CANDIDATE_STATUSES,
                           history=models.get_candidate_history(candidate_id))


@admin_bp.route("/candidates/<int:candidate_id>/delete", methods=["POST"])
@admin_required
def delete_candidate(candidate_id):
    models.delete_candidate(candidate_id)
    flash("Кандидата видалено.", "success")
    return redirect(url_for("admin.candidates"))


# ------------------------------------------------- статистика (лабораторна 09)

@admin_bp.route("/statistics")
@admin_required
def statistics():
    return render_template("admin/statistics.html", stats=models.get_statistics())


# ------------------------------------------------- експорт CSV (лабораторна 09)

def csv_safe(value):
    """Захист від CSV-ін'єкції: Excel виконує клітинки, що починаються з =, +, -, @, як формули."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        if re.fullmatch(r"\+[\d\s()-]+", value):            # звичайний телефон «+380...» - не формула
            return value
        return "'" + value
    return value


def csv_response(filename: str, header: list, rows) -> Response:
    """CSV у UTF-8 з BOM (Excel тоді правильно показує кирилицю) і розділювачем «;»."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(header)
    writer.writerows([csv_safe(v) for v in row] for row in rows)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    return Response("\ufeff" + buffer.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}-{stamp}.csv"'})


@admin_bp.route("/candidates/export.csv")
@admin_required
def export_candidates():
    """Кандидати з тими самими фільтрами, що й на сторінці списку."""
    rows = models.search_candidates(request.args.get("q", "").strip(), request.args.get("status", ""))
    return csv_response(
        "candidates",
        ["id", "ПІБ", "Email", "Телефон", "Посада", "Стаж", "Бажана зарплата", "Вакансія", "Статус", "Нотатки", "Дата"],
        [(c["id"], c["full_name"], c["email"], c["phone"], c["position"], c["experience"], c["expected_salary"],
          c["vacancy_title"] or "", c["status"], c["notes"], c["created_at"]) for c in rows],
    )


@admin_bp.route("/orders/export.csv")
@admin_required
def export_orders():
    rows = models.get_orders()
    return csv_response(
        "orders",
        ["id", "Компанія", "Email", "Телефон", "Сума, грн", "Статус", "Дата", "Коментар"],
        [(o["id"], o["company"], o["email"], o["phone"], o["total_price"], o["status"], o["date"], o["comment"])
         for o in rows],
    )
