from datetime import date, datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import Praticien, Prestation, RendezVous, db
from ..notifications import notifier_rdv
from ..services import ErreurReservation, annuler, reserver

bp = Blueprint("rdv", __name__, url_prefix="/rendez-vous")


@bp.route("/")
@login_required
def mes_rendez_vous():
    maintenant = datetime.now()
    tous = current_user.rendez_vous.order_by(RendezVous.debut).all()
    a_venir = [r for r in tous if r.debut >= maintenant and r.est_actif]
    historique = [r for r in reversed(tous) if r not in a_venir]
    return render_template(
        "rdv/liste.html",
        a_venir=_par_jour(a_venir),
        nb_a_venir=len(a_venir),
        historique=_par_jour(historique),
    )


def _par_jour(rendez_vous):
    """Regroupe les rendez-vous par date, dans l'ordre reçu : [(date, [rdv, ...]), ...]."""
    jours = []
    for r in rendez_vous:
        if jours and jours[-1][0] == r.debut.date():
            jours[-1][1].append(r)
        else:
            jours.append((r.debut.date(), [r]))
    return jours


@bp.route("/nouveau", methods=["GET", "POST"])
@login_required
def nouveau():
    praticiens = Praticien.query.filter_by(actif=True).order_by(Praticien.nom).all()
    prestations = Prestation.query.filter_by(active=True).order_by(Prestation.nom).all()
    valeurs = {
        "praticien_id": request.values.get("praticien_id", ""),
        "prestation_id": request.values.get("prestation_id", ""),
        "jour": request.values.get("jour", ""),
        "heure": request.values.get("heure", ""),
        "motif": request.values.get("motif", ""),
    }
    if request.method == "POST":
        try:
            debut = datetime.strptime(f"{valeurs['jour']} {valeurs['heure']}",
                                      "%Y-%m-%d %H:%M")
            rdv = reserver(
                current_user,
                int(valeurs["praticien_id"]),
                int(valeurs["prestation_id"]),
                debut,
                valeurs["motif"],
            )
        except ValueError as erreur:
            message = str(erreur) if isinstance(erreur, ErreurReservation) else \
                "Merci de choisir un praticien, une prestation, une date et une heure."
            flash(message, "erreur")
        else:
            notifier_rdv(rdv, "cree")
            flash("Votre demande de rendez-vous est enregistrée. "
                  "Le cabinet va la confirmer.", "succes")
            return redirect(url_for("rdv.mes_rendez_vous"))
    return render_template(
        "rdv/nouveau.html",
        praticiens=praticiens,
        prestations=prestations,
        valeurs=valeurs,
        aujourdhui=date.today().isoformat(),
    )


@bp.route("/<int:rdv_id>/annuler", methods=["POST"])
@login_required
def annuler_rdv(rdv_id):
    rdv = db.session.get(RendezVous, rdv_id) or abort(404)
    if rdv.client_id != current_user.id:
        abort(403)
    try:
        annuler(rdv)
    except ErreurReservation as erreur:
        flash(str(erreur), "erreur")
    else:
        notifier_rdv(rdv, "annule")
        flash("Le rendez-vous a été annulé.", "info")
    return redirect(url_for("rdv.mes_rendez_vous"))
