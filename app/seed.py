"""Données de démonstration chargées au premier démarrage."""
from datetime import date, datetime, time, timedelta

from .models import Praticien, Prestation, RendezVous, Utilisateur, db

COMPTES_DEMO = [
    # (prenom, nom, email, mot de passe, rôle)
    ("Admin", "Cabinet", "admin@planirdv.local", "Admin123!", "admin"),
    ("Sara", "Benali", "sara@planirdv.local", "Client123!", "client"),
    ("Youssef", "Alami", "youssef@planirdv.local", "Client123!", "client"),
    ("Imane", "Tazi", "imane@planirdv.local", "Client123!", "client"),
]

PRATICIENS_DEMO = [
    ("Dr. Karim Idrissi", "Médecine générale"),
    ("Dr. Leila Berrada", "Dermatologie"),
    ("Dr. Omar Chraibi", "Cardiologie"),
]

PRESTATIONS_DEMO = [
    ("Consultation générale", "Examen et diagnostic courant", 30, 200),
    ("Consultation de suivi", "Contrôle après traitement", 30, 150),
    ("Bilan complet", "Examen approfondi avec compte rendu", 60, 450),
    ("Téléconsultation", "Consultation à distance par vidéo", 30, 180),
]


def _prochain_jour_ouvre(depart, decalage):
    jour = depart + timedelta(days=decalage)
    while jour.weekday() == 6:
        jour += timedelta(days=1)
    return jour


def charger_donnees_demo():
    if Utilisateur.query.first() is not None:
        return

    comptes = []
    for prenom, nom, email, mdp, role in COMPTES_DEMO:
        u = Utilisateur(prenom=prenom, nom=nom, email=email, role=role,
                        telephone="0600000000")
        u.definir_mot_de_passe(mdp)
        comptes.append(u)
    praticiens = [Praticien(nom=n, specialite=s) for n, s in PRATICIENS_DEMO]
    prestations = [
        Prestation(nom=n, description=d, duree_minutes=m, prix=p)
        for n, d, m, p in PRESTATIONS_DEMO
    ]
    db.session.add_all(comptes + praticiens + prestations)
    db.session.flush()

    clients = [c for c in comptes if c.role == "client"]
    aujourdhui = date.today()
    exemples = [
        (-3, 10, 0, 0, 0, "termine"),
        (-2, 14, 1, 1, 1, "termine"),
        (-1, 11, 2, 2, 0, "annule"),
        (1, 9, 0, 0, 0, "confirme"),
        (1, 10, 1, 1, 2, "en_attente"),
        (2, 15, 2, 2, 1, "confirme"),
        (3, 11, 0, 1, 3, "en_attente"),
        (4, 16, 1, 0, 0, "en_attente"),
    ]
    for decalage, heure, i_client, i_prat, i_prest, statut in exemples:
        jour = _prochain_jour_ouvre(aujourdhui, decalage)
        debut = datetime.combine(jour, time(heure))
        prestation = prestations[i_prest]
        db.session.add(RendezVous(
            client=clients[i_client],
            praticien=praticiens[i_prat],
            prestation=prestation,
            debut=debut,
            fin=debut + timedelta(minutes=prestation.duree_minutes),
            statut=statut,
            motif="Rendez-vous de démonstration",
        ))
    db.session.commit()
