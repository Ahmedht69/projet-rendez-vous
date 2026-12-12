"""Règles métier des rendez-vous : créneaux, réservation, annulation."""
from datetime import date, datetime, time, timedelta

from flask import current_app
from sqlalchemy import func

from . import metrics
from .models import Praticien, Prestation, RendezVous, db


class ErreurReservation(ValueError):
    """Réservation refusée par une règle métier."""


def _chevauche(praticien_id, debut, fin, ignorer_id=None):
    requete = RendezVous.query.filter(
        RendezVous.praticien_id == praticien_id,
        RendezVous.statut.in_(("en_attente", "confirme")),
        RendezVous.debut < fin,
        RendezVous.fin > debut,
    )
    if ignorer_id:
        requete = requete.filter(RendezVous.id != ignorer_id)
    return db.session.query(requete.exists()).scalar()


def verifier_creneau(praticien_id, prestation, debut, maintenant=None):
    """Lève ErreurReservation si le créneau n'est pas réservable."""
    cfg = current_app.config
    maintenant = maintenant or datetime.now()
    fin = debut + timedelta(minutes=prestation.duree_minutes)

    if debut <= maintenant:
        raise ErreurReservation("Impossible de réserver un créneau passé.")
    if debut.weekday() not in cfg["JOURS_OUVRES"]:
        raise ErreurReservation("Le cabinet est fermé ce jour-là.")
    ouverture = datetime.combine(debut.date(), time(cfg["HEURE_OUVERTURE"]))
    fermeture = datetime.combine(debut.date(), time(cfg["HEURE_FERMETURE"]))
    if debut < ouverture or fin > fermeture:
        raise ErreurReservation(
            f"Les rendez-vous sont possibles de {cfg['HEURE_OUVERTURE']}h "
            f"à {cfg['HEURE_FERMETURE']}h."
        )
    if debut.minute % cfg["PAS_CRENEAU_MINUTES"] != 0:
        raise ErreurReservation("Le créneau doit commencer à l'heure ou à la demi-heure.")
    if _chevauche(praticien_id, debut, fin):
        raise ErreurReservation("Ce créneau est déjà réservé pour ce praticien.")
    return fin


def creneaux_disponibles(praticien_id, prestation_id, jour, maintenant=None):
    """Liste des heures de début libres (format HH:MM) pour un jour donné."""
    cfg = current_app.config
    prestation = db.session.get(Prestation, prestation_id)
    if prestation is None or jour.weekday() not in cfg["JOURS_OUVRES"]:
        return []
    maintenant = maintenant or datetime.now()
    pas = timedelta(minutes=cfg["PAS_CRENEAU_MINUTES"])
    duree = timedelta(minutes=prestation.duree_minutes)
    curseur = datetime.combine(jour, time(cfg["HEURE_OUVERTURE"]))
    fermeture = datetime.combine(jour, time(cfg["HEURE_FERMETURE"]))

    pris = RendezVous.query.filter(
        RendezVous.praticien_id == praticien_id,
        RendezVous.statut.in_(("en_attente", "confirme")),
        RendezVous.debut < fermeture,
        RendezVous.fin > curseur,
    ).all()

    libres = []
    while curseur + duree <= fermeture:
        fin = curseur + duree
        occupe = any(r.debut < fin and r.fin > curseur for r in pris)
        if curseur > maintenant and not occupe:
            libres.append(curseur.strftime("%H:%M"))
        curseur += pas
    return libres


def reserver(client, praticien_id, prestation_id, debut, motif=""):
    praticien = db.session.get(Praticien, praticien_id)
    prestation = db.session.get(Prestation, prestation_id)
    if praticien is None or not praticien.actif:
        raise ErreurReservation("Praticien introuvable.")
    if prestation is None or not prestation.active:
        raise ErreurReservation("Prestation introuvable.")

    fin = verifier_creneau(praticien_id, prestation, debut)
    rdv = RendezVous(
        client=client,
        praticien=praticien,
        prestation=prestation,
        debut=debut,
        fin=fin,
        motif=(motif or "").strip()[:255],
    )
    db.session.add(rdv)
    db.session.commit()
    metrics.RDV_CREES.labels(prestation=prestation.nom).inc()
    current_app.logger.info(
        "Rendez-vous %s créé : client=%s praticien=%s début=%s",
        rdv.id, client.email, praticien.nom, debut.isoformat(),
    )
    return rdv


def annuler(rdv, par_admin=False, maintenant=None):
    if not rdv.est_actif:
        raise ErreurReservation("Ce rendez-vous ne peut plus être annulé.")
    maintenant = maintenant or datetime.now()
    delai = timedelta(hours=current_app.config["DELAI_ANNULATION_HEURES"])
    if not par_admin and rdv.debut - maintenant < delai:
        raise ErreurReservation(
            "Annulation impossible moins de "
            f"{current_app.config['DELAI_ANNULATION_HEURES']} h avant le rendez-vous."
        )
    rdv.statut = "annule"
    db.session.commit()
    metrics.RDV_ANNULES.labels(origine="admin" if par_admin else "client").inc()
    current_app.logger.info("Rendez-vous %s annulé (admin=%s)", rdv.id, par_admin)
    return rdv


def changer_statut(rdv, nouveau_statut):
    if nouveau_statut not in RendezVous.STATUTS:
        raise ErreurReservation("Statut inconnu.")
    if nouveau_statut == "annule":
        return annuler(rdv, par_admin=True)
    if not rdv.est_actif:
        raise ErreurReservation("Ce rendez-vous est déjà clôturé.")
    rdv.statut = nouveau_statut
    db.session.commit()
    if nouveau_statut == "confirme":
        metrics.RDV_CONFIRMES.inc()
    current_app.logger.info("Rendez-vous %s -> %s", rdv.id, nouveau_statut)
    return rdv


def statistiques(aujourdhui=None):
    aujourdhui = aujourdhui or date.today()
    debut_jour = datetime.combine(aujourdhui, time.min)
    fin_jour = debut_jour + timedelta(days=1)
    par_statut = dict(
        db.session.query(RendezVous.statut, func.count(RendezVous.id))
        .group_by(RendezVous.statut)
        .all()
    )
    du_jour = RendezVous.query.filter(
        RendezVous.debut >= debut_jour,
        RendezVous.debut < fin_jour,
        RendezVous.statut.in_(("en_attente", "confirme", "termine")),
    ).count()
    a_venir = RendezVous.query.filter(
        RendezVous.debut >= datetime.now(),
        RendezVous.statut.in_(("en_attente", "confirme")),
    ).count()
    total = sum(par_statut.values())
    annules = par_statut.get("annule", 0)
    return {
        "total": total,
        "du_jour": du_jour,
        "a_venir": a_venir,
        "en_attente": par_statut.get("en_attente", 0),
        "par_statut": par_statut,
        "taux_annulation": round(100 * annules / total, 1) if total else 0.0,
    }
