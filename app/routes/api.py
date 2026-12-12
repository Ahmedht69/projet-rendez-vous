from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_login import login_required

from ..services import creneaux_disponibles, statistiques

bp = Blueprint("api", __name__, url_prefix="/api")


@bp.route("/creneaux")
@login_required
def creneaux():
    try:
        jour = datetime.strptime(request.args.get("jour", ""), "%Y-%m-%d").date()
        praticien_id = int(request.args.get("praticien_id", ""))
        prestation_id = int(request.args.get("prestation_id", ""))
    except ValueError:
        return jsonify(erreur="Paramètres jour, praticien_id et prestation_id requis"), 400
    return jsonify(
        jour=jour.isoformat(),
        creneaux=creneaux_disponibles(praticien_id, prestation_id, jour),
    )


@bp.route("/statistiques")
def stats():
    return jsonify(statistiques())
