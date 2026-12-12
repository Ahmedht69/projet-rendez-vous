from datetime import date, timedelta

from flask import Blueprint, jsonify, redirect, render_template, url_for
from flask_login import current_user
from sqlalchemy import text

from ..models import Praticien, Prestation, db
from ..services import creneaux_disponibles

bp = Blueprint("main", __name__)


@bp.route("/")
def accueil():
    if current_user.is_authenticated:
        cible = "admin.tableau_de_bord" if current_user.est_admin else "rdv.mes_rendez_vous"
        return redirect(url_for(cible))
    prestations = Prestation.query.filter_by(active=True).order_by(Prestation.prix).all()
    praticiens = Praticien.query.filter_by(actif=True).order_by(Praticien.nom).all()
    return render_template(
        "accueil.html",
        prestations=prestations,
        praticiens=praticiens,
        prochain=_prochain_creneau(prestations, praticiens),
    )


def _prochain_creneau(prestations, praticiens, jours=14):
    """Premier créneau libre (jour, heure, praticien) des 14 prochains jours, ou None."""
    if not prestations or not praticiens:
        return None
    for i in range(jours):
        jour = date.today() + timedelta(days=i)
        for praticien in praticiens:
            libres = creneaux_disponibles(praticien.id, prestations[0].id, jour)
            if libres:
                return {"jour": jour, "heure": libres[0], "praticien": praticien}
    return None


@bp.route("/health")
def sante():
    """Sonde de santé utilisée par Docker, Kubernetes et la CI."""
    try:
        db.session.execute(text("SELECT 1"))
        base = "ok"
    except Exception:  # noqa: BLE001
        db.session.rollback()
        return jsonify(statut="degrade", base="indisponible"), 503
    return jsonify(statut="ok", base=base)
