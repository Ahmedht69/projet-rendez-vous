"""Tests d'intégration des pages : authentification, réservation, espace cabinet."""
from app.models import RendezVous, Utilisateur
from tests.conftest import a_heure, prochain_jour_ouvre, se_connecter


def test_page_d_accueil_publique(client, donnees):
    reponse = client.get("/")
    assert reponse.status_code == 200
    assert "Rendez-vous en ligne au cabinet médical" in reponse.get_data(as_text=True)


def test_sante(client, donnees):
    reponse = client.get("/health")
    assert reponse.status_code == 200
    assert reponse.get_json() == {"statut": "ok", "base": "ok"}


def test_inscription_cree_un_compte_patient(client, app):
    reponse = client.post("/inscription", data={
        "prenom": "Adam", "nom": "Rami", "email": "Adam@Test.local", "telephone": "",
        "mot_de_passe": "MotDePasse1", "confirmation": "MotDePasse1",
    }, follow_redirects=True)
    assert reponse.status_code == 200
    compte = Utilisateur.query.filter_by(email="adam@test.local").one()
    assert compte.role == "client"
    assert compte.verifier_mot_de_passe("MotDePasse1")


def test_inscription_refuse_un_mot_de_passe_court(client, app):
    reponse = client.post("/inscription", data={
        "prenom": "A", "nom": "B", "email": "a@b.local",
        "mot_de_passe": "court", "confirmation": "court",
    })
    assert "au moins 8 caractères" in reponse.get_data(as_text=True)
    assert Utilisateur.query.count() == 0


def test_connexion_echouee(client, donnees):
    reponse = se_connecter(client, "sara@test.local", "mauvais")
    assert "incorrect" in reponse.get_data(as_text=True).lower()


def test_pages_protegees_redirigent_vers_la_connexion(client, donnees):
    for url in ("/rendez-vous/", "/rendez-vous/nouveau", "/admin/"):
        reponse = client.get(url)
        assert reponse.status_code == 302
        assert "/connexion" in reponse.headers["Location"]


def test_un_patient_n_entre_pas_dans_l_espace_cabinet(client, donnees):
    se_connecter(client, "sara@test.local", "Client123!")
    assert client.get("/admin/").status_code == 403


def test_parcours_de_reservation(client, donnees):
    se_connecter(client, "sara@test.local", "Client123!")
    jour = prochain_jour_ouvre()

    api = client.get("/api/creneaux", query_string={
        "jour": jour.isoformat(), "praticien_id": donnees["praticien"].id,
        "prestation_id": donnees["courte"].id,
    })
    assert api.status_code == 200 and "10:00" in api.get_json()["creneaux"]

    reponse = client.post("/rendez-vous/nouveau", data={
        "prestation_id": donnees["courte"].id, "praticien_id": donnees["praticien"].id,
        "jour": jour.isoformat(), "heure": "10:00", "motif": "Contrôle",
    }, follow_redirects=True)
    assert "Votre demande de rendez-vous est enregistrée" in reponse.get_data(as_text=True)
    rdv = RendezVous.query.one()
    assert rdv.debut == a_heure(jour, 10) and rdv.statut == "en_attente"

    # Le même créneau n'est plus proposé
    api = client.get("/api/creneaux", query_string={
        "jour": jour.isoformat(), "praticien_id": donnees["praticien"].id,
        "prestation_id": donnees["courte"].id,
    })
    assert "10:00" not in api.get_json()["creneaux"]


def test_api_creneaux_parametres_invalides(client, donnees):
    se_connecter(client, "sara@test.local", "Client123!")
    assert client.get("/api/creneaux?jour=demain").status_code == 400


def test_le_cabinet_confirme_une_demande(client, donnees):
    se_connecter(client, "sara@test.local", "Client123!")
    client.post("/rendez-vous/nouveau", data={
        "prestation_id": donnees["courte"].id, "praticien_id": donnees["praticien"].id,
        "jour": prochain_jour_ouvre().isoformat(), "heure": "15:00",
    })
    client.post("/deconnexion")
    se_connecter(client, "admin@test.local", "Admin123!")
    rdv = RendezVous.query.one()

    assert client.get("/admin/").status_code == 200
    client.post(f"/admin/rendez-vous/{rdv.id}/statut", data={"statut": "confirme"})
    assert RendezVous.query.one().statut == "confirme"


def test_pages_du_cabinet(client, donnees):
    se_connecter(client, "admin@test.local", "Admin123!")
    for url in ("/admin/", "/admin/rendez-vous", "/admin/praticiens",
                "/admin/prestations", "/admin/monitoring"):
        assert client.get(url).status_code == 200, url


def test_page_introuvable(client, donnees):
    assert client.get("/nexiste-pas").status_code == 404
