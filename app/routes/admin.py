from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from . import admin_requis
from ..models import Praticien, Prestation, RendezVous, Utilisateur, db
from ..notifications import notifier_rdv
from ..services import ErreurReservation, changer_statut, statistiques

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@admin_requis
def tableau_de_bord():
    aujourdhui = date.today()
    debut = datetime.combine(aujourdhui, time.min)
    prochains = (
        RendezVous.query.filter(
            RendezVous.debut >= datetime.now(),
            RendezVous.statut.in_(("en_attente", "confirme")),
        )
        .order_by(RendezVous.debut)
        .limit(8)
        .all()
    )
    # Les 7 prochains jours, avec leurs rendez-vous actifs, pour l'agenda de la semaine
    semaine = []
    for i in range(7):
        jour = debut + timedelta(days=i)
        rdvs = (
            RendezVous.query.filter(
                RendezVous.debut >= jour,
                RendezVous.debut < jour + timedelta(days=1),
                RendezVous.statut.in_(("en_attente", "confirme")),
            )
            .order_by(RendezVous.debut)
            .all()
        )
        semaine.append((jour, rdvs))
    return render_template(
        "admin/tableau.html",
        stats=statistiques(aujourdhui),
        prochains=prochains,
        semaine=semaine,
        jours_ouvres=current_app.config["JOURS_OUVRES"],
        nb_clients=Utilisateur.query.filter_by(role="client").count(),
    )


@bp.route("/rendez-vous")
@admin_requis
def liste_rendez_vous():
    statut = request.args.get("statut", "")
    praticien_id = request.args.get("praticien_id", type=int)
    requete = RendezVous.query
    if statut in RendezVous.STATUTS:
        requete = requete.filter_by(statut=statut)
    if praticien_id:
        requete = requete.filter_by(praticien_id=praticien_id)
    return render_template(
        "admin/rendez_vous.html",
        rendez_vous=requete.order_by(RendezVous.debut.desc()).all(),
        praticiens=Praticien.query.order_by(Praticien.nom).all(),
        statut=statut,
        praticien_id=praticien_id,
        statuts=RendezVous.LIBELLES,
    )


@bp.route("/rendez-vous/<int:rdv_id>/statut", methods=["POST"])
@admin_requis
def modifier_statut(rdv_id):
    rdv = db.session.get(RendezVous, rdv_id) or abort(404)
    nouveau = request.form.get("statut", "")
    try:
        changer_statut(rdv, nouveau)
    except ErreurReservation as erreur:
        flash(str(erreur), "erreur")
    else:
        if nouveau in ("confirme", "annule"):
            notifier_rdv(rdv, nouveau)
        flash(f"Rendez-vous n°{rdv.id} : {rdv.libelle_statut}.", "succes")
    return redirect(request.referrer or url_for("admin.liste_rendez_vous"))


@bp.route("/praticiens", methods=["GET", "POST"])
@admin_requis
def praticiens():
    if request.method == "POST":
        nom = request.form.get("nom", "").strip()
        specialite = request.form.get("specialite", "").strip()
        if nom and specialite:
            db.session.add(Praticien(nom=nom, specialite=specialite))
            db.session.commit()
            flash(f"{nom} a été ajouté.", "succes")
        else:
            flash("Le nom et la spécialité sont obligatoires.", "erreur")
        return redirect(url_for("admin.praticiens"))
    return render_template(
        "admin/praticiens.html",
        praticiens=Praticien.query.order_by(Praticien.nom).all(),
    )


@bp.route("/praticiens/<int:praticien_id>/basculer", methods=["POST"])
@admin_requis
def basculer_praticien(praticien_id):
    praticien = db.session.get(Praticien, praticien_id) or abort(404)
    praticien.actif = not praticien.actif
    db.session.commit()
    return redirect(url_for("admin.praticiens"))


@bp.route("/prestations", methods=["GET", "POST"])
@admin_requis
def prestations():
    if request.method == "POST":
        nom = request.form.get("nom", "").strip()
        try:
            duree = int(request.form.get("duree_minutes", "0"))
            prix = Decimal(request.form.get("prix", "0").replace(",", "."))
        except (ValueError, InvalidOperation):
            duree, prix = 0, Decimal(-1)
        if not nom or duree not in (30, 60, 90, 120) or prix < 0:
            flash("Nom obligatoire, durée de 30 à 120 min et prix positif.", "erreur")
        else:
            db.session.add(Prestation(
                nom=nom,
                description=request.form.get("description", "").strip(),
                duree_minutes=duree,
                prix=prix,
            ))
            db.session.commit()
            flash(f"La prestation « {nom} » a été ajoutée.", "succes")
        return redirect(url_for("admin.prestations"))
    return render_template(
        "admin/prestations.html",
        prestations=Prestation.query.order_by(Prestation.nom).all(),
    )


@bp.route("/prestations/<int:prestation_id>/basculer", methods=["POST"])
@admin_requis
def basculer_prestation(prestation_id):
    prestation = db.session.get(Prestation, prestation_id) or abort(404)
    prestation.active = not prestation.active
    db.session.commit()
    return redirect(url_for("admin.prestations"))


@bp.route("/monitoring")
@admin_requis
def monitoring():
    return render_template("admin/monitoring.html")
