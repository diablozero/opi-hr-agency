"""Каталог послуг і заявка (аналог кошика): компанія обирає послуги й оформлює замовлення."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

import models
from validators import validate_order

catalog_bp = Blueprint("catalog", __name__)

MAX_QUANTITY = 20      # наприклад, підбір 20 працівників за одним замовленням


def get_cart() -> dict:
    """Заявка в сесії: {id послуги: кількість}. У сесії ключі зберігаються рядками."""
    return {int(sid): qty for sid, qty in session.get("cart", {}).items()}


def save_cart(cart: dict) -> None:
    session["cart"] = {str(sid): qty for sid, qty in cart.items()}


def build_cart_lines():
    """Рядки заявки з актуальними цінами з бази; видалені послуги прибираються із заявки."""
    cart = get_cart()
    lines = [{"service": s, "quantity": cart[s["id"]], "subtotal": round(s["price"] * cart[s["id"]], 2)}
             for s in models.get_services_by_ids(cart.keys())]
    if len(lines) != len(cart):
        save_cart({line["service"]["id"]: line["quantity"] for line in lines})
    return lines


@catalog_bp.route("/services")
def services():
    return render_template("services.html", services=models.get_services())


@catalog_bp.route("/cart/add/<int:service_id>", methods=["POST"])
def add_to_cart(service_id):
    service = models.get_service(service_id)
    if service is None:
        flash("Такої послуги не існує.", "error")
        return redirect(url_for("catalog.services"))
    cart = get_cart()
    cart[service_id] = min(cart.get(service_id, 0) + 1, MAX_QUANTITY)
    save_cart(cart)
    flash(f"«{service['name']}» додано до заявки.", "success")
    return redirect(url_for("catalog.services"))


@catalog_bp.route("/cart")
def cart():
    lines = build_cart_lines()
    total = round(sum(line["subtotal"] for line in lines), 2)
    return render_template("cart.html", lines=lines, total=total, max_quantity=MAX_QUANTITY)


@catalog_bp.route("/cart/update/<int:service_id>", methods=["POST"])
def update_cart(service_id):
    cart = get_cart()
    if service_id in cart:
        try:
            quantity = max(0, min(int(request.form.get("quantity", 1)), MAX_QUANTITY))
        except ValueError:
            quantity = cart[service_id]
        if quantity == 0:
            del cart[service_id]
        else:
            cart[service_id] = quantity
        save_cart(cart)
    return redirect(url_for("catalog.cart"))


@catalog_bp.route("/checkout", methods=["POST"])
def checkout():
    data, errors = validate_order(request.form)
    if errors:
        for error in errors:
            flash(error, "error")
        return redirect(url_for("catalog.cart"))
    try:
        user_id = g.user["id"] if g.user else None
        order_id = models.create_order(cart=get_cart(), user_id=user_id, **data)
    except ValueError:
        flash("Заявка порожня.", "error")
        return redirect(url_for("catalog.cart"))
    save_cart({})
    flash(f"Замовлення №{order_id} прийнято. Менеджер зв'яжеться з вами протягом робочого дня.", "success")
    return redirect(url_for("auth.my_orders") if g.user else url_for("catalog.services"))
