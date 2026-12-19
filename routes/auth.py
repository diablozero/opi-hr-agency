"""Вхід, реєстрація, вихід і перевірка ролей користувачів."""
import sqlite3
from functools import wraps

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

import models
from security import LOGIN_LIMIT, client_key, limiter, rate_limit_exceeded
from validators import validate_registration

auth_bp = Blueprint("auth", __name__)


@auth_bp.before_app_request
def load_user():
    """Перед кожним запитом кладе поточного користувача в g.user (або None)."""
    user_id = session.get("user_id")
    g.user = models.get_user(user_id) if user_id else None


def login_required(view):
    """Дозволяє маршрут лише користувачам, які увійшли."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Увійдіть, щоб продовжити.", "error")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    """Дозволяє маршрут лише адміністраторам."""
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if g.user["role"] != "admin":
            flash("Цей розділ доступний лише адміністратору.", "error")
            return redirect(url_for("pages.home"))
        return view(*args, **kwargs)
    return wrapped


def safe_next(target: str) -> str:
    """Повертає адресу для переходу після входу лише в межах сайту (захист від переадресації на чужі сайти)."""
    # «/\\evil.com» браузер розуміє як «//evil.com», тому зворотна коса риска теж заборонена
    is_local = target.startswith("/") and not target.startswith("//") and "\\" not in target
    return target if is_local else url_for("pages.home")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        # Невдалі спроби рахуються для адреси клієнта; після ліміту форма тимчасово блокується
        wait = rate_limit_exceeded("login", LOGIN_LIMIT)
        if wait:
            flash(f"Забагато невдалих спроб входу. Спробуйте через {wait // 60 + 1} хв.", "error")
            return render_template("login.html"), 429
        user = models.check_login(request.form.get("email", "").strip(), request.form.get("password", ""))
        if user:
            limiter.reset(client_key("login"))        # успішний вхід обнуляє лічильник
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Вітаємо, {user['name']}!", "success")
            default = url_for("admin.dashboard") if user["role"] == "admin" else url_for("auth.my_orders")
            return redirect(safe_next(request.args.get("next", default)))
        flash("Неправильний email або пароль.", "error")
    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Реєстрація клієнта (компанії). Адміністраторів створює seed_data.py."""
    if request.method == "POST":
        data, errors = validate_registration(request.form)
        if not errors:
            try:
                user_id = models.create_user(data["email"], data["name"], data["password"], "client")
            except sqlite3.IntegrityError:
                errors.append("Користувач з таким email уже існує.")
            else:
                session.clear()
                session["user_id"] = user_id
                flash("Обліковий запис створено.", "success")
                return redirect(url_for("auth.my_orders"))
        for error in errors:
            flash(error, "error")
    return render_template("register.html", form=request.form)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Ви вийшли з облікового запису.", "success")
    return redirect(url_for("pages.home"))


@auth_bp.route("/my/orders")
@login_required
def my_orders():
    """Кабінет клієнта: історія власних замовлень з позиціями."""
    orders = [(o, models.get_order_details(o["id"])[1]) for o in models.get_orders(user_id=g.user["id"])]
    return render_template("my_orders.html", orders=orders)
