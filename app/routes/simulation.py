"""Routes de démonstration pour déclencher les alertes du monitoring.

Elles ne sont actives que si SIMULATION_ACTIVE=true.
"""
import time

from flask import Blueprint, abort, current_app, jsonify, request

bp = Blueprint("simulation", __name__, url_prefix="/simulation")


@bp.before_request
def _verifier_activation():
    if not current_app.config["SIMULATION_ACTIVE"]:
        abort(404)


@bp.route("/erreur")
def erreur():
    current_app.logger.error("Erreur simulée pour tester les alertes")
    return jsonify(erreur="Erreur simulée"), 500


@bp.route("/lenteur")
def lenteur():
    secondes = min(request.args.get("secondes", 2, type=float), 10)
    time.sleep(secondes)
    current_app.logger.warning("Réponse lente simulée (%.1f s)", secondes)
    return jsonify(attente=secondes)


@bp.route("/exception")
def exception():
    raise RuntimeError("Exception simulée")
