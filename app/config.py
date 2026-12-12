"""Configuration lue depuis les variables d'environnement."""
import os


def _bool(nom, defaut="false"):
    return os.getenv(nom, defaut).strip().lower() in ("1", "true", "oui", "yes")


class Config:
    NOM_APP = "PlaniRDV"
    SECRET_KEY = os.getenv("SECRET_KEY", "cle-de-developpement-a-changer")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///planirdv.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
    DONNEES_DEMO = _bool("DONNEES_DEMO", "true")

    # Horaires d'ouverture du cabinet
    HEURE_OUVERTURE = int(os.getenv("HEURE_OUVERTURE", "9"))
    HEURE_FERMETURE = int(os.getenv("HEURE_FERMETURE", "18"))
    PAS_CRENEAU_MINUTES = 30
    JOURS_OUVRES = (0, 1, 2, 3, 4, 5)  # lundi -> samedi
    TEMPLATES_AUTO_RELOAD = _bool("TEMPLATES_AUTO_RELOAD")
    DELAI_ANNULATION_HEURES = int(os.getenv("DELAI_ANNULATION_HEURES", "2"))

    # Envoi des e-mails de confirmation (Mailpit en local)
    SMTP_HOTE = os.getenv("SMTP_HOTE", "")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "1025"))
    EMAIL_EXPEDITEUR = os.getenv("EMAIL_EXPEDITEUR", "no-reply@planirdv.local")

    # Routes de simulation de pannes (démonstration du monitoring)
    SIMULATION_ACTIVE = _bool("SIMULATION_ACTIVE", "false")

    LIENS_MONITORING = {
        "Grafana": os.getenv("URL_GRAFANA", "http://localhost:3000"),
        "Prometheus": os.getenv("URL_PROMETHEUS", "http://localhost:9090"),
        "Alertmanager": os.getenv("URL_ALERTMANAGER", "http://localhost:9093"),
        "Mailpit": os.getenv("URL_MAILPIT", "http://localhost:8025"),
    }


class TestConfig(Config):
    TESTING = True
    # En CI, les tests d'intégration tournent sur un vrai PostgreSQL (TEST_DATABASE_URL)
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")
    WTF_CSRF_ENABLED = False
    DONNEES_DEMO = False
    SIMULATION_ACTIVE = True
    SMTP_HOTE = ""
