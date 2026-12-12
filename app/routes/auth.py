import re

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from .. import metrics
from ..models import Utilisateur, db

bp = Blueprint("auth", __name__)

EMAIL_VALIDE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _url_sure(cible):
    return bool(cible) and cible.startswith("/") and not cible.startswith("//")


@bp.route("/inscription", methods=["GET", "POST"])
def inscription():
    if current_user.is_authenticated:
        return redirect(url_for("main.accueil"))
    valeurs = {}
    if request.method == "POST":
        valeurs = {k: request.form.get(k, "").strip() for k in
                   ("prenom", "nom", "email", "telephone")}
        valeurs["email"] = valeurs["email"].lower()
        mdp = request.form.get("mot_de_passe", "")
        confirmation = request.form.get("confirmation", "")

        erreurs = []
        if not valeurs["prenom"] or not valeurs["nom"]:
            erreurs.append("Le prénom et le nom sont obligatoires.")
        if not EMAIL_VALIDE.match(valeurs["email"]):
            erreurs.append("Adresse e-mail invalide.")
        if len(mdp) < 8:
            erreurs.append("Le mot de passe doit contenir au moins 8 caractères.")
        if mdp != confirmation:
            erreurs.append("Les deux mots de passe ne correspondent pas.")
        if Utilisateur.query.filter_by(email=valeurs["email"]).first():
            erreurs.append("Un compte existe déjà avec cette adresse e-mail.")

        if erreurs:
            for e in erreurs:
                flash(e, "erreur")
        else:
            utilisateur = Utilisateur(role="client", **valeurs)
            utilisateur.definir_mot_de_passe(mdp)
            db.session.add(utilisateur)
            db.session.commit()
            metrics.INSCRIPTIONS.inc()
            current_app.logger.info("Nouveau compte client : %s", utilisateur.email)
            login_user(utilisateur)
            flash("Bienvenue ! Votre compte a été créé.", "succes")
            return redirect(url_for("rdv.mes_rendez_vous"))
    return render_template("auth/inscription.html", valeurs=valeurs)


@bp.route("/connexion", methods=["GET", "POST"])
def connexion():
    if current_user.is_authenticated:
        return redirect(url_for("main.accueil"))
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        mdp = request.form.get("mot_de_passe", "")
        utilisateur = Utilisateur.query.filter_by(email=email).first()
        if utilisateur and utilisateur.verifier_mot_de_passe(mdp):
            login_user(utilisateur, remember=bool(request.form.get("se_souvenir")))
            metrics.CONNEXIONS.labels(resultat="succes").inc()
            current_app.logger.info("Connexion réussie : %s", email)
            suivant = request.args.get("next")
            if _url_sure(suivant):
                return redirect(suivant)
            return redirect(url_for("main.accueil"))
        metrics.CONNEXIONS.labels(resultat="echec").inc()
        current_app.logger.warning(
            "Échec de connexion pour %s depuis %s", email, request.remote_addr
        )
        flash("E-mail ou mot de passe incorrect.", "erreur")
    return render_template("auth/connexion.html", email=email)


@bp.route("/deconnexion", methods=["POST"])
@login_required
def deconnexion():
    logout_user()
    flash("Vous êtes déconnecté.", "info")
    return redirect(url_for("main.accueil"))
