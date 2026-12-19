"""Статичні сторінки: головна, про нас, контакти."""
from flask import Blueprint, render_template

import models

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
def home():
    """Головна: три перші послуги з бази."""
    return render_template("home.html", services=models.get_services()[:3])


@pages_bp.route("/about")
def about():
    return render_template("about.html")


@pages_bp.route("/contacts")
def contacts():
    return render_template("contacts.html")
