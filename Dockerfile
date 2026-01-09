FROM python:3.11-slim

WORKDIR /app

# Installation des dépendances système + Node.js + sqlite3
RUN apt-get update && apt-get install -y \
    gcc \
    curl \
    sqlite3 \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# Installation du package npm linky globalement
RUN npm install -g linky

# Copie des fichiers de requirements
RUN pip install pip-tools

COPY requirements.in .
RUN pip install --no-cache-dir -r requirements.in gunicorn

# Copie de l'application
COPY app/ ./app/

# Création des dossiers nécessaires
RUN mkdir -p /app/app/uploads

# Exposition du port
EXPOSE 5000

# Variable d'environnement
ENV PYTHONUNBUFFERED=1

# Commande de démarrage
#CMD ["python", "-m", "flask", "--app", "app.main", "run", "--host=0.0.0.0", "--port=5000"]
CMD ["gunicorn", "-w", "1", "-b", "0.0.0.0:5000", "--timeout", "1800", "--graceful-timeout", "120", "--keep-alive", "5", "app.main:app"]
