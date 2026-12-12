"""Modèles de données : utilisateurs, praticiens, prestations et rendez-vous."""
from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class Utilisateur(UserMixin, db.Model):
    __tablename__ = "utilisateurs"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(80), nullable=False)
    prenom = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    telephone = db.Column(db.String(20))
    mot_de_passe_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="client")
    cree_le = db.Column(db.DateTime, default=datetime.now)

    rendez_vous = db.relationship("RendezVous", back_populates="client", lazy="dynamic")

    def definir_mot_de_passe(self, mot_de_passe):
        self.mot_de_passe_hash = generate_password_hash(mot_de_passe)

    def verifier_mot_de_passe(self, mot_de_passe):
        return check_password_hash(self.mot_de_passe_hash, mot_de_passe)

    @property
    def est_admin(self):
        return self.role == "admin"

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}"


class Praticien(db.Model):
    __tablename__ = "praticiens"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(120), nullable=False)
    specialite = db.Column(db.String(120), nullable=False)
    actif = db.Column(db.Boolean, default=True, nullable=False)

    rendez_vous = db.relationship("RendezVous", back_populates="praticien", lazy="dynamic")


class Prestation(db.Model):
    __tablename__ = "prestations"

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255), default="")
    duree_minutes = db.Column(db.Integer, nullable=False, default=30)
    prix = db.Column(db.Numeric(8, 2), nullable=False, default=0)
    active = db.Column(db.Boolean, default=True, nullable=False)


class RendezVous(db.Model):
    __tablename__ = "rendez_vous"

    STATUTS = ("en_attente", "confirme", "annule", "termine")
    LIBELLES = {
        "en_attente": "En attente",
        "confirme": "Confirmé",
        "annule": "Annulé",
        "termine": "Terminé",
    }

    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey("utilisateurs.id"), nullable=False)
    praticien_id = db.Column(db.Integer, db.ForeignKey("praticiens.id"), nullable=False)
    prestation_id = db.Column(db.Integer, db.ForeignKey("prestations.id"), nullable=False)
    debut = db.Column(db.DateTime, nullable=False, index=True)
    fin = db.Column(db.DateTime, nullable=False)
    statut = db.Column(db.String(20), nullable=False, default="en_attente")
    motif = db.Column(db.String(255), default="")
    cree_le = db.Column(db.DateTime, default=datetime.now)

    client = db.relationship("Utilisateur", back_populates="rendez_vous")
    praticien = db.relationship("Praticien", back_populates="rendez_vous")
    prestation = db.relationship("Prestation")

    @property
    def libelle_statut(self):
        return self.LIBELLES.get(self.statut, self.statut)

    @property
    def est_actif(self):
        return self.statut in ("en_attente", "confirme")
