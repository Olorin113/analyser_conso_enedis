FROM python:3.11-slim

WORKDIR /app

# Installation des dépendances système + Node.js
RUN apt-get update && apt-get install -y \
    gcc \
    curl \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# Installation du package npm linky globalement
RUN npm install -g linky

# Copie des fichiers de requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copie de l'application
COPY app/ ./app/

# Création des dossiers nécessaires
RUN mkdir -p /app/app/uploads

# Exposition du port
EXPOSE 5000

# Variable d'environnement
ENV PYTHONUNBUFFERED=1

# Commande de démarrage
CMD ["python", "-m", "flask", "--app", "app.main", "run", "--host=0.0.0.0", "--port=5000"]