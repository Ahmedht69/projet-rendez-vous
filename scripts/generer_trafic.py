"""Génère du trafic sur PlaniRDV pour alimenter Grafana et déclencher les alertes.

Exemples :
    python scripts/generer_trafic.py                    # trafic normal pendant 2 minutes
    python scripts/generer_trafic.py --erreurs          # + erreurs 500  -> TauxErreursEleve
    python scripts/generer_trafic.py --lenteur          # + réponses lentes -> LatenceElevee
    python scripts/generer_trafic.py --intrusion        # + mauvais mots de passe -> EchecsConnexionNombreux
    python scripts/generer_trafic.py --duree 300 --erreurs --intrusion

N'utilise que la bibliothèque standard de Python.
"""
import argparse
import http.cookiejar
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

JETON = re.compile(r'name="csrf_token" value="([^"]+)"')


class Navigateur:
    """Un visiteur avec ses cookies, comme un vrai navigateur."""

    def __init__(self, base):
        self.base = base.rstrip("/")
        self.ouvreur = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.compteurs = {}

    def requete(self, chemin, donnees=None, delai=15):
        corps = urllib.parse.urlencode(donnees).encode() if donnees is not None else None
        try:
            with self.ouvreur.open(self.base + chemin, data=corps, timeout=delai) as rep:
                code, texte = rep.status, rep.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as erreur:
            code, texte = erreur.code, ""
        except urllib.error.URLError as erreur:
            code, texte = "injoignable", str(erreur.reason)
        self.compteurs[code] = self.compteurs.get(code, 0) + 1
        return code, texte

    def connexion(self, email, mot_de_passe):
        _, page = self.requete("/connexion")
        jeton = JETON.search(page)
        donnees = {"email": email, "mot_de_passe": mot_de_passe}
        if jeton:
            donnees["csrf_token"] = jeton.group(1)
        return self.requete("/connexion", donnees)


def visite_normale(nav):
    nav.requete("/")
    nav.requete("/health")
    nav.connexion("sara@planirdv.local", "Client123!")
    nav.requete("/rendez-vous/")
    nav.requete("/rendez-vous/nouveau")
    jour = date.today() + timedelta(days=random.randint(1, 14))
    nav.requete("/api/creneaux?" + urllib.parse.urlencode(
        {"jour": jour.isoformat(), "praticien_id": random.randint(1, 3),
         "prestation_id": random.randint(1, 4)}))
    if random.random() < 0.1:
        nav.requete("/page-qui-n-existe-pas")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://localhost:5000", help="adresse de l'application")
    parser.add_argument("--duree", type=int, default=120, help="durée en secondes (défaut : 120)")
    parser.add_argument("--erreurs", action="store_true", help="ajouter des erreurs 500")
    parser.add_argument("--lenteur", action="store_true", help="ajouter des réponses de 2 s")
    parser.add_argument("--intrusion", action="store_true", help="ajouter des connexions échouées")
    args = parser.parse_args()

    nav = Navigateur(args.url)
    code, _ = nav.requete("/health")
    if code != 200:
        sys.exit(f"L'application ne répond pas sur {args.url} (code : {code}).")

    fin = time.time() + args.duree
    tours = 0
    print(f"Trafic vers {args.url} pendant {args.duree} s… (Ctrl+C pour arrêter)")
    try:
        while time.time() < fin:
            visite_normale(Navigateur(args.url) if tours % 5 == 0 else nav)
            if args.erreurs:
                for _ in range(3):
                    nav.requete("/simulation/erreur")
            if args.lenteur:
                nav.requete("/simulation/lenteur?secondes=2")
            if args.intrusion:
                Navigateur(args.url).connexion("admin@planirdv.local", f"essai-{random.randint(0, 9999)}")
            tours += 1
            if tours % 10 == 0:
                print(f"  {tours} tours, réponses : {nav.compteurs}")
            time.sleep(0.3)
    except KeyboardInterrupt:
        print("Arrêt demandé.")
    print(f"Terminé : {tours} tours. Réponses du dernier visiteur : {nav.compteurs}")


if __name__ == "__main__":
    main()
