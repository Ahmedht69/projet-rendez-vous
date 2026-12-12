"""Métriques Prometheus exposées sur /metrics."""
import time

from flask import Response, g, request
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    Info,
    generate_latest,
)
from sqlalchemy import func, text

REQUETES = Counter(
    "planirdv_http_requetes_total",
    "Nombre de requêtes HTTP traitées",
    ["methode", "route", "statut"],
)
DUREE = Histogram(
    "planirdv_http_duree_secondes",
    "Durée de traitement des requêtes HTTP",
    ["route"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)
EXCEPTIONS = Counter(
    "planirdv_exceptions_total",
    "Exceptions non gérées levées par l'application",
)
RDV_CREES = Counter(
    "planirdv_rdv_crees_total", "Rendez-vous créés", ["prestation"]
)
RDV_ANNULES = Counter(
    "planirdv_rdv_annules_total", "Rendez-vous annulés", ["origine"]
)
RDV_CONFIRMES = Counter("planirdv_rdv_confirmes_total", "Rendez-vous confirmés")
CONNEXIONS = Counter(
    "planirdv_connexions_total", "Tentatives de connexion", ["resultat"]
)
INSCRIPTIONS = Counter("planirdv_inscriptions_total", "Comptes clients créés")
EMAILS = Counter("planirdv_emails_total", "E-mails envoyés", ["resultat"])

RDV_PAR_STATUT = Gauge(
    "planirdv_rdv_par_statut", "Rendez-vous en base par statut", ["statut"]
)
RDV_A_VENIR = Gauge("planirdv_rdv_a_venir", "Rendez-vous actifs à venir")
UTILISATEURS = Gauge("planirdv_utilisateurs", "Comptes enregistrés", ["role"])
BASE_DISPONIBLE = Gauge(
    "planirdv_base_disponible", "1 si la base de données répond, sinon 0"
)
INFO = Info("planirdv_application", "Informations sur l'application")

ROUTES_IGNOREES = ("/metrics", "/static")


def _route_courante():
    if request.url_rule is not None:
        return request.url_rule.rule
    return "inconnue"


def mettre_a_jour_jauges():
    """Recalcule les jauges métier à chaque collecte par Prometheus."""
    from datetime import datetime

    from .models import RendezVous, Utilisateur, db

    try:
        db.session.execute(text("SELECT 1"))
        BASE_DISPONIBLE.set(1)
    except Exception:  # noqa: BLE001 - toute erreur signifie base indisponible
        db.session.rollback()
        BASE_DISPONIBLE.set(0)
        return

    comptes = dict(
        db.session.query(RendezVous.statut, func.count(RendezVous.id))
        .group_by(RendezVous.statut)
        .all()
    )
    for statut in RendezVous.STATUTS:
        RDV_PAR_STATUT.labels(statut=statut).set(comptes.get(statut, 0))
    RDV_A_VENIR.set(
        RendezVous.query.filter(
            RendezVous.debut >= datetime.now(),
            RendezVous.statut.in_(("en_attente", "confirme")),
        ).count()
    )
    roles = dict(
        db.session.query(Utilisateur.role, func.count(Utilisateur.id))
        .group_by(Utilisateur.role)
        .all()
    )
    for role in ("client", "admin"):
        UTILISATEURS.labels(role=role).set(roles.get(role, 0))


def init_app(app):
    INFO.info({"version": "1.0.0", "nom": app.config["NOM_APP"]})

    @app.before_request
    def _debut_requete():
        g._debut_requete = time.perf_counter()

    @app.after_request
    def _fin_requete(reponse):
        if request.path.startswith(ROUTES_IGNOREES):
            return reponse
        route = _route_courante()
        duree = time.perf_counter() - getattr(g, "_debut_requete", time.perf_counter())
        REQUETES.labels(request.method, route, str(reponse.status_code)).inc()
        DUREE.labels(route).observe(duree)
        return reponse

    @app.route("/metrics")
    def metriques():
        mettre_a_jour_jauges()
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
