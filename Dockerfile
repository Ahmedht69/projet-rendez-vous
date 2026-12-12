# Image de l'application PlaniRDV (Flask servi par Gunicorn)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=5000 \
    TZ=Africa/Casablanca

WORKDIR /app

# Correctifs de sécurité du système (relevés par le scan Trivy de la CI)
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

# Les dépendances d'abord, pour profiter du cache Docker
COPY requirements.txt .
# pip n'est plus utile une fois les dépendances installées : on le retire de l'image
RUN pip install --upgrade pip "setuptools>=78.1.1" \
 && pip install -r requirements.txt \
 && pip uninstall -y pip

COPY app ./app
COPY run.py gunicorn.conf.py ./

# L'application ne tourne pas en root
RUN useradd --create-home --uid 1000 planirdv && chown -R planirdv /app
USER planirdv

EXPOSE 5000

HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=2).status == 200 else 1)"

CMD ["gunicorn", "-c", "gunicorn.conf.py", "run:app"]
