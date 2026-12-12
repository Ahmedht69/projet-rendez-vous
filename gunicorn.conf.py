"""Configuration Gunicorn.

Un seul processus avec plusieurs threads : les compteurs Prometheus vivent en
mémoire dans ce processus, /metrics renvoie donc des valeurs cohérentes.
"""
import os

bind = f"0.0.0.0:{os.getenv('PORT', '5000')}"
workers = 1
threads = int(os.getenv("GUNICORN_THREADS", "8"))
timeout = 30
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info").lower()
