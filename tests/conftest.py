"""Fixtures communes : une application sur une base SQLite en mémoire."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

import pytest

from app import create_app
from app.config import TestConfig
from app.models import Praticien, Prestation, Utilisateur, db


@pytest.fixture
def app():
    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()
        db.engine.dispose()  # ferme les connexions ouvertes par le test


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def donnees(app):
    """Un patient, un administrateur, un praticien et deux prestations."""
    patient = Utilisateur(prenom="Sara", nom="Test", email="sara@test.local", role="client")
    patient.definir_mot_de_passe("Client123!")
    admin = Utilisateur(prenom="Admin", nom="Cabinet", email="admin@test.local", role="admin")
    admin.definir_mot_de_passe("Admin123!")
    praticien = Praticien(nom="Dr. Test", specialite="Médecine générale")
    courte = Prestation(nom="Consultation", duree_minutes=30, prix=Decimal("200"))
    longue = Prestation(nom="Bilan", duree_minutes=60, prix=Decimal("450"))
    db.session.add_all([patient, admin, praticien, courte, longue])
    db.session.commit()
    return {"patient": patient, "admin": admin, "praticien": praticien,
            "courte": courte, "longue": longue}


def prochain_jour_ouvre(decalage=7):
    """Un lundi à au moins `decalage` jours d'aujourd'hui : toujours ouvert et futur."""
    jour = date.today() + timedelta(days=decalage)
    while jour.weekday() != 0:
        jour += timedelta(days=1)
    return jour


def a_heure(jour, heure, minute=0):
    return datetime.combine(jour, time(heure, minute))


def se_connecter(client, email, mot_de_passe):
    return client.post("/connexion", data={"email": email, "mot_de_passe": mot_de_passe},
                       follow_redirects=True)
