"""Blueprints de l'application."""
from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def admin_requis(vue):
    @wraps(vue)
    @login_required
    def enveloppe(*args, **kwargs):
        if not current_user.est_admin:
            abort(403)
        return vue(*args, **kwargs)
    return enveloppe
