FROM python:3.12-slim

# Pas de fichiers .pyc, logs non bufferisés
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Correctifs de sécurité Debian pas encore intégrés à l'image de base
# (ex. zlib1g, CVE-2026-85091 relevée par Trivy), sans conserver le cache apt
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Utilisateur non privilégié
RUN useradd --create-home --uid 10001 appuser

# Dépendances installées sans conserver le cache pip
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

USER appuser

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
