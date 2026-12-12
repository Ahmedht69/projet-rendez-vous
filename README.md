# PlaniRDV — Gestion des rendez-vous avec monitoring et alertes

Application web de prise de rendez-vous pour un cabinet médical, supervisée par Prometheus et Grafana, avec des alertes envoyées par e-mail via Alertmanager.

Projet DevOps réalisé par **Ahmed Ntambwe, Adam Rami, Abderrahman El Brahmi et Jaafar El Ouafi**.

## Ce que fait l'application

- **Patients** : création de compte, choix d'une consultation, d'un praticien et d'une demi-heure libre, suivi de leurs rendez-vous et annulation en ligne jusqu'à 2 h avant.
- **Cabinet** (administrateur) : agenda de la semaine, registre des rendez-vous (confirmer, terminer, annuler), gestion des praticiens et des prestations, page de supervision.
- **Règles métier** : cabinet ouvert du lundi au samedi de 9 h à 18 h, créneaux de 30 min, aucun chevauchement pour un même praticien, e-mail à la création, à la confirmation et à l'annulation.

## Architecture

```
                 ┌──────────────┐  scrape /metrics (5 s)  ┌──────────────┐
 navigateur ───▶ │  app Flask   │ ◀────────────────────── │  Prometheus  │──▶ Grafana (tableaux de bord)
                 │  (Gunicorn)  │                         │  + 6 règles  │
                 └──────┬───────┘                         └──────┬───────┘
                        │ SQL                                    │ alertes
                 ┌──────▼───────┐                         ┌──────▼───────┐   SMTP   ┌──────────┐
                 │  PostgreSQL  │                         │ Alertmanager │────────▶ │  Mailpit │
                 └──────────────┘                         └──────────────┘          └──────────┘
```

| Service | Adresse | Rôle |
|---|---|---|
| Application | http://localhost:5000 | Flask + Gunicorn |
| Grafana | http://localhost:3000 | tableau de bord « PlaniRDV : supervision » (admin / admin) |
| Prometheus | http://localhost:9090 | métriques et règles d'alerte |
| Alertmanager | http://localhost:9093 | regroupement et envoi des alertes |
| Mailpit | http://localhost:8025 | boîte mail de test (alertes et e-mails patients) |

## Démarrer

Avec Docker (toute la pile) :

```bash
docker compose up -d --build
```

Comptes de démonstration :

| Rôle | E-mail | Mot de passe |
|---|---|---|
| Cabinet | admin@planirdv.local | Admin123! |
| Patient | sara@planirdv.local | Client123! |

Sans Docker (application seule, base SQLite) :

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (source .venv/bin/activate sous Linux)
pip install -r requirements.txt
python run.py
```

## Métriques exposées sur `/metrics`

| Métrique | Type | Description |
|---|---|---|
| `planirdv_http_requetes_total{methode,route,statut}` | compteur | requêtes HTTP traitées |
| `planirdv_http_duree_secondes{route}` | histogramme | temps de réponse |
| `planirdv_exceptions_total` | compteur | exceptions non gérées |
| `planirdv_rdv_crees_total{prestation}` | compteur | rendez-vous créés |
| `planirdv_rdv_annules_total{origine}` | compteur | annulations (patient ou cabinet) |
| `planirdv_rdv_confirmes_total` | compteur | confirmations |
| `planirdv_connexions_total{resultat}` | compteur | connexions réussies ou échouées |
| `planirdv_inscriptions_total` | compteur | comptes créés |
| `planirdv_emails_total{resultat}` | compteur | e-mails envoyés |
| `planirdv_rdv_par_statut{statut}` | jauge | rendez-vous en base par statut |
| `planirdv_rdv_a_venir` | jauge | rendez-vous actifs à venir |
| `planirdv_utilisateurs{role}` | jauge | comptes par rôle |
| `planirdv_base_disponible` | jauge | 1 si PostgreSQL répond |

## Alertes (`monitoring/prometheus/alertes.yml`)

| Alerte | Condition | Gravité |
|---|---|---|
| ApplicationIndisponible | `up == 0` pendant 30 s | critique |
| BaseDeDonneesIndisponible | `planirdv_base_disponible == 0` pendant 30 s | critique |
| TauxErreursEleve | plus de 5 % de réponses 5xx sur 2 min | critique |
| LatenceElevee | 95e centile au-dessus de 1 s | avertissement |
| EchecsConnexionNombreux | plus de 5 connexions échouées en 5 min | avertissement |
| PicAnnulations | plus de 5 annulations en 10 min | avertissement |

Les alertes critiques partent vers `astreinte@planirdv.local`, les autres vers `exploitation@planirdv.local` ; on les lit dans Mailpit.

### Déclencher les alertes pendant une démo

```bash
python scripts/generer_trafic.py --duree 180 --erreurs      # TauxErreursEleve
python scripts/generer_trafic.py --duree 180 --lenteur      # LatenceElevee
python scripts/generer_trafic.py --duree 60 --intrusion     # EchecsConnexionNombreux
docker compose stop db                                       # BaseDeDonneesIndisponible
docker compose stop app                                      # ApplicationIndisponible
```

Les routes `/simulation/erreur`, `/simulation/lenteur` et `/simulation/exception` ne répondent que si `SIMULATION_ACTIVE=true` (le cas dans `docker-compose.yml`, pas dans Kubernetes).

## Tests et qualité

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest --cov          # 34 tests : règles métier, pages, métriques
flake8 app tests scripts
```

## Intégration continue (`.github/workflows/ci.yml`)

1. **Lint** : flake8.
2. **Tests unitaires** sur SQLite, avec rapport de couverture.
3. **Tests d'intégration** sur un service PostgreSQL.
4. **Audit des dépendances** avec pip-audit.
5. **Validation du monitoring** : `promtool check config`, `amtool check-config`, `docker compose config`.
6. **Image Docker** : build, test de fumée (`/health`, `/metrics`) et scan Trivy (HIGH, CRITICAL).
7. **Déploiement simulé** sur `main` : chargement de l'image et validation des manifestes Kubernetes.

## Kubernetes (`k8s/`)

```bash
kubectl apply -f k8s/
```

Namespace, ConfigMap et Secret, PostgreSQL avec volume persistant, application en 2 réplicas avec sondes `readiness` et `liveness` sur `/health`, Service NodePort sur le port 30500.

## Arborescence

```
app/                 application Flask (routes, modèles, règles métier, métriques)
  templates/         pages Jinja
  static/            CSS du design « Carnet », kit de la page d'accueil, photos
tests/               tests pytest
scripts/             générateur de trafic
monitoring/          Prometheus, règles d'alerte, Alertmanager, Grafana
k8s/                 manifestes Kubernetes
Dockerfile, docker-compose.yml, gunicorn.conf.py
```

Les photographies de la page d'accueil viennent de Wikimedia Commons (licences libres, créditées en bas de page).
