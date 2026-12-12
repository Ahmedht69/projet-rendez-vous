"""Génère le tableau de bord Grafana de PlaniRDV (couleurs par défaut de Grafana).

Usage : python scripts/generer_dashboard.py monitoring/grafana/dashboards/planirdv.json
"""
import json
import sys

ENCRE, TERRE, VERT, OCRE, GRIS = "green", "red", "green", "orange", "text"
DS = {"type": "prometheus", "uid": "prometheus"}
panneaux = []
pid = 0


def ajouter(p, x, y, w, h):
    global pid
    pid += 1
    p.update(id=pid, gridPos={"x": x, "y": y, "w": w, "h": h})
    p.setdefault("datasource", DS)
    panneaux.append(p)


def cible(expr, legende="", ref="A", instant=False):
    c = {"datasource": DS, "expr": expr, "legendFormat": legende, "refId": ref}
    if instant:
        c["instant"] = True
    return c


def stat(titre, expr, unite="none", seuils=None, mappings=None, decimales=None, description=""):
    d = {"unit": unite, "color": {"mode": "thresholds"},
         "thresholds": {"mode": "absolute", "steps": seuils or [{"color": ENCRE, "value": None}]}}
    if mappings:
        d["mappings"] = mappings
    if decimales is not None:
        d["decimals"] = decimales
    return {"type": "stat", "title": titre, "description": description, "targets": [cible(expr)],
            "fieldConfig": {"defaults": d, "overrides": []},
            "options": {"colorMode": "value", "graphMode": "area", "textMode": "value",
                        "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}}}


def courbe(titre, cibles, unite="short", couleurs=None, empile=False, description=""):
    overrides = []  # palette par défaut de Grafana
    return {"type": "timeseries", "title": titre, "description": description, "targets": cibles,
            "fieldConfig": {"defaults": {"unit": unite, "color": {"mode": "palette-classic"},
                                         "custom": {"lineWidth": 2, "fillOpacity": 12, "showPoints": "never",
                                                    "stacking": {"mode": "normal" if empile else "none"}}},
                            "overrides": overrides},
            "options": {"legend": {"displayMode": "list", "placement": "bottom"},
                        "tooltip": {"mode": "multi"}}}


etat = [{"type": "value", "options": {"0": {"text": "EN PANNE", "color": TERRE},
                                       "1": {"text": "EN LIGNE", "color": VERT}}}]
rouge_si_zero = [{"color": TERRE, "value": None}, {"color": VERT, "value": 1}]

# Ligne 1 : l'état du service
ajouter(stat("Application", 'up{job="planirdv"}', seuils=rouge_si_zero, mappings=etat,
             description="Prometheus arrive-t-il à collecter /metrics ?"), 0, 0, 4, 5)
ajouter(stat("Base de données", "planirdv_base_disponible", seuils=rouge_si_zero, mappings=etat), 4, 0, 4, 5)
ajouter(stat("Requêtes par seconde", "sum(rate(planirdv_http_requetes_total[1m]))", "reqps", decimales=2), 8, 0, 4, 5)
ajouter(stat("Erreurs 5xx", 'sum(rate(planirdv_http_requetes_total{statut=~"5.."}[2m])) / clamp_min(sum(rate(planirdv_http_requetes_total[2m])), 0.0001)',
             "percentunit", [{"color": VERT, "value": None}, {"color": OCRE, "value": 0.02}, {"color": TERRE, "value": 0.05}], decimales=1,
             description="Seuil d'alerte : 5 %"), 12, 0, 4, 5)
ajouter(stat("Latence p95", "histogram_quantile(0.95, sum by (le) (rate(planirdv_http_duree_secondes_bucket[5m])))",
             "s", [{"color": VERT, "value": None}, {"color": OCRE, "value": 0.5}, {"color": TERRE, "value": 1}], decimales=2,
             description="Seuil d'alerte : 1 s"), 16, 0, 4, 5)
ajouter(stat("Rendez-vous à venir", "planirdv_rdv_a_venir"), 20, 0, 4, 5)

# Ligne 2 : le trafic
ajouter(courbe("Requêtes par seconde, par code de réponse",
               [cible('sum by (statut) (rate(planirdv_http_requetes_total[1m]))', "{{statut}}")], "reqps",
               {"200": VERT, "302": ENCRE, "404": OCRE, "500": TERRE}), 0, 5, 12, 8)
ajouter(courbe("Temps de réponse",
               [cible("histogram_quantile(0.50, sum by (le) (rate(planirdv_http_duree_secondes_bucket[5m])))", "médiane", "A"),
                cible("histogram_quantile(0.95, sum by (le) (rate(planirdv_http_duree_secondes_bucket[5m])))", "95e centile", "B")],
               "s", {"médiane": ENCRE, "95e centile": TERRE}), 12, 5, 12, 8)

# Ligne 3 : le métier
ajouter(courbe("Rendez-vous créés et annulés (par 5 min)",
               [cible("sum(increase(planirdv_rdv_crees_total[5m]))", "créés", "A"),
                cible("sum(increase(planirdv_rdv_annules_total[5m]))", "annulés", "B"),
                cible("sum(increase(planirdv_rdv_confirmes_total[5m]))", "confirmés", "C")],
               "short", {"créés": ENCRE, "annulés": TERRE, "confirmés": VERT}), 0, 13, 8, 8)
ajouter({"type": "bargauge", "title": "Rendez-vous en base par statut",
         "targets": [cible("planirdv_rdv_par_statut", "{{statut}}", instant=True)],
         "fieldConfig": {"defaults": {"unit": "none", "color": {"mode": "palette-classic"}}, "overrides": []},
         "options": {"orientation": "horizontal", "displayMode": "gradient", "showUnfilled": True,
                     "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}}}, 8, 13, 8, 8)
ajouter(courbe("Connexions (par 5 min)",
               [cible("sum by (resultat) (increase(planirdv_connexions_total[5m]))", "{{resultat}}")],
               "short", {"succes": VERT, "echec": TERRE},
               description="Alerte au-delà de 5 échecs en 5 minutes"), 16, 13, 8, 8)

# Ligne 4 : les alertes
ajouter({"type": "state-timeline", "title": "Alertes (en attente puis déclenchées)",
         "description": "Chaque ligne est une règle d'alerte de alertes.yml",
         "targets": [cible('max by (alertname) (ALERTS{alertstate="firing"} * 2 or ALERTS{alertstate="pending"})',
                           "{{alertname}}")],
         "fieldConfig": {"defaults": {"color": {"mode": "thresholds"},
                                      "thresholds": {"mode": "absolute", "steps": [
                                          {"color": "transparent", "value": None},
                                          {"color": OCRE, "value": 1}, {"color": TERRE, "value": 2}]},
                                      "mappings": [{"type": "value", "options": {
                                          "1": {"text": "en attente", "color": OCRE},
                                          "2": {"text": "déclenchée", "color": TERRE}}}],
                                      "custom": {"fillOpacity": 85, "lineWidth": 0}},
                         "overrides": []},
         "options": {"showValue": "never", "mergeValues": True, "rowHeight": 0.8,
                     "legend": {"showLegend": False}, "tooltip": {"mode": "single"}}},
        0, 21, 12, 8)
ajouter(courbe("Exceptions et e-mails",
               [cible("sum(increase(planirdv_exceptions_total[5m]))", "exceptions", "A"),
                cible("sum by (resultat) (increase(planirdv_emails_total[5m]))", "e-mails {{resultat}}", "B")],
               "short", {"exceptions": TERRE, "e-mails succes": VERT, "e-mails echec": OCRE}), 12, 21, 12, 8)

tableau = {
    "uid": "planirdv", "title": "PlaniRDV : supervision", "tags": ["planirdv", "rendez-vous"],
    "timezone": "browser", "schemaVersion": 39, "version": 1, "editable": False,
    "refresh": "5s", "time": {"from": "now-30m", "to": "now"},
    "panels": panneaux, "templating": {"list": []}, "annotations": {"list": []},
}
with open(sys.argv[1], "w", encoding="utf-8") as f:
    json.dump(tableau, f, ensure_ascii=False, indent=2)
print(len(panneaux), "panneaux")
