"""Tests des métriques Prometheus et des routes de simulation de pannes."""
from tests.conftest import se_connecter


def valeur(texte, nom_complet):
    """Valeur d'une ligne de métrique exacte dans la sortie de /metrics (0 si absente)."""
    for ligne in texte.splitlines():
        if ligne.startswith(nom_complet + " "):
            return float(ligne.split()[-1])
    return 0.0


def metriques(client):
    reponse = client.get("/metrics")
    assert reponse.status_code == 200
    return reponse.get_data(as_text=True)


def test_metrics_expose_les_metriques_metier(client, donnees):
    texte = metriques(client)
    for nom in ("planirdv_http_requetes_total", "planirdv_http_duree_secondes",
                "planirdv_rdv_par_statut", "planirdv_base_disponible",
                "planirdv_utilisateurs", "planirdv_application_info"):
        assert nom in texte, nom
    assert valeur(texte, "planirdv_base_disponible") == 1.0
    assert valeur(texte, 'planirdv_utilisateurs{role="client"}') == 1.0


def test_les_requetes_sont_comptees_par_route_et_statut(client, donnees):
    cle = 'planirdv_http_requetes_total{methode="GET",route="/health",statut="200"}'
    avant = valeur(metriques(client), cle)
    client.get("/health")
    client.get("/health")
    assert valeur(metriques(client), cle) == avant + 2


def test_les_echecs_de_connexion_sont_comptes(client, donnees):
    cle = 'planirdv_connexions_total{resultat="echec"}'
    avant = valeur(metriques(client), cle)
    se_connecter(client, "sara@test.local", "faux")
    assert valeur(metriques(client), cle) == avant + 1


def test_simulation_erreur_500_est_comptee(client, donnees):
    cle = 'planirdv_http_requetes_total{methode="GET",route="/simulation/erreur",statut="500"}'
    avant = valeur(metriques(client), cle)
    assert client.get("/simulation/erreur").status_code == 500
    assert valeur(metriques(client), cle) == avant + 1


def test_simulation_lenteur(client, donnees):
    reponse = client.get("/simulation/lenteur?secondes=0.1")
    assert reponse.status_code == 200 and reponse.get_json()["attente"] == 0.1


def test_simulation_exception_renvoie_500_et_est_comptee(app, client, donnees):
    app.config["PROPAGATE_EXCEPTIONS"] = False  # se comporter comme en production
    avant = valeur(metriques(client), "planirdv_exceptions_total")
    assert client.get("/simulation/exception").status_code == 500
    assert valeur(metriques(client), "planirdv_exceptions_total") == avant + 1


def test_simulation_desactivee_par_defaut(app, client, donnees):
    app.config["SIMULATION_ACTIVE"] = False
    assert client.get("/simulation/erreur").status_code == 404
