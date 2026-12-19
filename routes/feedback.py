"""Відгуки відвідувачів: форма надсилається через fetch, відгуки показуються на сторінці."""
from flask import Blueprint, jsonify, render_template, request

import models
from security import FORM_LIMIT, rate_limit_exceeded
from validators import validate_feedback

feedback_bp = Blueprint("feedback", __name__)


@feedback_bp.route("/feedback", methods=["GET", "POST"])
def feedback():
    if request.method == "POST":
        data, errors = validate_feedback(request.form)
        # Перевірка на сервері обов'язкова: атрибут required у HTML легко обійти
        if errors:
            return jsonify({"error": " ".join(errors)}), 400
        if rate_limit_exceeded("feedback", FORM_LIMIT):
            return jsonify({"error": "Забагато відгуків поспіль. Спробуйте пізніше."}), 429
        models.add_feedback(**data)
        return jsonify({"status": "success"}), 200
    return render_template("feedback.html", reviews=models.get_feedback()[:6])
