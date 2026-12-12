from flask import got_request_exception, render_template

from .. import metrics


def _compter_exception(sender, exception, **extra):
    metrics.EXCEPTIONS.inc()


def enregistrer_erreurs(app):
    got_request_exception.connect(_compter_exception, app)

    @app.errorhandler(403)
    def interdit(_):
        return render_template("erreur.html", code=403,
                               message="Vous n'avez pas accès à cette page."), 403

    @app.errorhandler(404)
    def introuvable(_):
        return render_template("erreur.html", code=404,
                               message="Cette page n'existe pas."), 404

    @app.errorhandler(500)
    def erreur_serveur(_):
        return render_template("erreur.html", code=500,
                               message="Une erreur interne est survenue."), 500
