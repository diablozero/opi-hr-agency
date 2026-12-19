"""Маршрути застосунку, згруповані за розділами (Flask Blueprint)."""
from .admin import admin_bp
from .api_v1 import api_v1_bp
from .api_v2 import api_v2_bp
from .auth import auth_bp
from .catalog import catalog_bp
from .feedback import feedback_bp
from .pages import pages_bp
from .vacancies import vacancies_bp

__all__ = ["admin_bp", "api_v1_bp", "api_v2_bp", "auth_bp", "catalog_bp", "feedback_bp", "pages_bp", "vacancies_bp"]
