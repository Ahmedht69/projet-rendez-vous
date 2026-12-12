"""Fabrique de l'application PlaniRDV."""
import logging
import os
import time

from flask import Flask
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.exc import OperationalError

from .config import Config
from .models import db, Utilisateur

login_manager = LoginManager()
login_manager.login_view = "auth.connexion"
login_manager.login_message = "Connectez-vous pour accéder à cette page."
login_manager.login_message_category = "info"
csrf = CSRFProtect()


@login_manager.user_loader
def charger_utilisateur(user_id):
    return db.session.get(Utilisateur, int(user_id))


def configurer_logs(app):
    niveau = getattr(logging, app.config["LOG_LEVEL"], logging.INFO)
    logging.basicConfig(
        level=niveau,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    app.logger.setLevel(niveau)


def initialiser_base(app, tentatives=20, attente=2):
    """Crée les tables et les données de démo, en attendant la base si besoin."""
    from .seed import charger_donnees_demo

    for essai in range(1, tentatives + 1):
        try:
            with app.app_context():
                db.create_all()
                if app.config["DONNEES_DEMO"]:
                    charger_donnees_demo()
            return
        except OperationalError:
            app.logger.warning("Base indisponible (essai %s/%s)", essai, tentatives)
            time.sleep(attente)
    raise RuntimeError("Impossible de joindre la base de données")


def create_app(config_object=None):
    app = Flask(__name__)
    app.config.from_object(config_object or Config)
    configurer_logs(app)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from . import metrics
    metrics.init_app(app)

    from .routes.auth import bp as auth_bp
    from .routes.main import bp as main_bp
    from .routes.rdv import bp as rdv_bp
    from .routes.admin import bp as admin_bp
    from .routes.api import bp as api_bp
    from .routes.simulation import bp as simulation_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(rdv_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(simulation_bp)
    csrf.exempt(api_bp)

    from .routes.errors import enregistrer_erreurs
    enregistrer_erreurs(app)

    @app.context_processor
    def variables_globales():
        return {
            "NOM_APP": app.config["NOM_APP"],
            "LIENS_MONITORING": app.config["LIENS_MONITORING"],
        }

    if not app.config.get("TESTING"):
        initialiser_base(app)

    app.logger.info("PlaniRDV démarrée (environnement=%s)", os.getenv("APP_ENV", "local"))
    return app
