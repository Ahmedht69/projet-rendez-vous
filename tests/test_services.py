"""Tests unitaires des règles métier (créneaux, réservation, annulation)."""
from datetime import datetime, timedelta

import pytest

from app.services import (
    ErreurReservation,
    annuler,
    changer_statut,
    creneaux_disponibles,
    reserver,
    statistiques,
)
from tests.conftest import a_heure, prochain_jour_ouvre


def test_reserver_un_creneau_libre(donnees):
    jour = prochain_jour_ouvre()
    rdv = reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id,
                   a_heure(jour, 10), "Douleur au dos")
    assert rdv.statut == "en_attente"
    assert rdv.fin == a_heure(jour, 10, 30)
    assert rdv.motif == "Douleur au dos"


def test_refuse_un_creneau_deja_pris(donnees):
    jour = prochain_jour_ouvre()
    reserver(donnees["patient"], donnees["praticien"].id, donnees["longue"].id, a_heure(jour, 10))
    with pytest.raises(ErreurReservation, match="déjà réservé"):
        reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id,
                 a_heure(jour, 10, 30))


def test_un_rdv_annule_libere_le_creneau(donnees):
    jour = prochain_jour_ouvre()
    rdv = reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id, a_heure(jour, 11))
    annuler(rdv)
    autre = reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id, a_heure(jour, 11))
    assert autre.id != rdv.id


@pytest.mark.parametrize("decalage_heures, message", [
    (-24, "passé"),
])
def test_refuse_un_creneau_passe(donnees, decalage_heures, message):
    debut = (datetime.now() + timedelta(hours=decalage_heures)).replace(minute=0, second=0, microsecond=0)
    with pytest.raises(ErreurReservation, match=message):
        reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id, debut)


def test_refuse_le_dimanche(donnees):
    dimanche = prochain_jour_ouvre() - timedelta(days=1)
    with pytest.raises(ErreurReservation, match="fermé"):
        reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id, a_heure(dimanche, 10))


@pytest.mark.parametrize("heure, minute", [(8, 0), (17, 30)])
def test_refuse_hors_des_heures_d_ouverture(donnees, heure, minute):
    # 17h30 + 60 min dépasse 18h
    with pytest.raises(ErreurReservation, match="possibles de"):
        reserver(donnees["patient"], donnees["praticien"].id, donnees["longue"].id,
                 a_heure(prochain_jour_ouvre(), heure, minute))


def test_refuse_un_debut_hors_demi_heure(donnees):
    with pytest.raises(ErreurReservation, match="demi-heure"):
        reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id,
                 a_heure(prochain_jour_ouvre(), 10, 15))


def test_refuse_un_praticien_inactif(donnees):
    donnees["praticien"].actif = False
    with pytest.raises(ErreurReservation, match="Praticien"):
        reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id,
                 a_heure(prochain_jour_ouvre(), 10))


def test_creneaux_disponibles_exclut_les_creneaux_pris(donnees):
    jour = prochain_jour_ouvre()
    libres = creneaux_disponibles(donnees["praticien"].id, donnees["courte"].id, jour)
    assert libres[0] == "09:00" and libres[-1] == "17:30" and len(libres) == 18

    reserver(donnees["patient"], donnees["praticien"].id, donnees["longue"].id, a_heure(jour, 9))
    libres = creneaux_disponibles(donnees["praticien"].id, donnees["courte"].id, jour)
    assert "09:00" not in libres and "09:30" not in libres and "10:00" in libres


def test_creneaux_d_une_prestation_longue_finissent_avant_la_fermeture(donnees):
    libres = creneaux_disponibles(donnees["praticien"].id, donnees["longue"].id, prochain_jour_ouvre())
    assert libres[-1] == "17:00"


def test_aucun_creneau_le_dimanche(donnees):
    dimanche = prochain_jour_ouvre() - timedelta(days=1)
    assert creneaux_disponibles(donnees["praticien"].id, donnees["courte"].id, dimanche) == []


def test_annulation_refusee_moins_de_2h_avant(donnees):
    jour = prochain_jour_ouvre()
    rdv = reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id, a_heure(jour, 10))
    une_heure_avant = a_heure(jour, 9)
    with pytest.raises(ErreurReservation, match="moins de 2 h"):
        annuler(rdv, maintenant=une_heure_avant)
    # Le cabinet, lui, peut toujours annuler
    annuler(rdv, par_admin=True, maintenant=une_heure_avant)
    assert rdv.statut == "annule"


def test_changer_statut_et_cloture(donnees):
    rdv = reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id,
                   a_heure(prochain_jour_ouvre(), 14))
    changer_statut(rdv, "confirme")
    assert rdv.statut == "confirme"
    changer_statut(rdv, "termine")
    with pytest.raises(ErreurReservation, match="clôturé"):
        changer_statut(rdv, "confirme")
    with pytest.raises(ErreurReservation, match="inconnu"):
        changer_statut(rdv, "perdu")


def test_statistiques(donnees):
    jour = prochain_jour_ouvre()
    rdv = reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id, a_heure(jour, 10))
    reserver(donnees["patient"], donnees["praticien"].id, donnees["courte"].id, a_heure(jour, 11))
    annuler(rdv)
    stats = statistiques()
    assert stats["total"] == 2
    assert stats["a_venir"] == 1
    assert stats["taux_annulation"] == 50.0
