# 🎉 NOUVELLE FONCTIONNALITÉ : Analyse Avancée

## ✨ Ce qui a été ajouté

### 1. **Base de données SQLite persistante**
- ✅ Stockage permanent des données CSV
- ✅ Les données restent même après redémarrage de Docker
- ✅ Localisation : `./data/electricity.db` (sur votre disque dur)

### 2. **Page d'analyse avancée** (`/analysis`)
- 📅 Filtres multiples :
  - Par **plage de dates** (du X au Y)
  - Par **année** (2021, 2022, 2023...)
  - Par **mois** (Janvier 2024, Février 2024...)
  - Par **jour** (15 Janvier 2024)
- 📊 Graphiques dynamiques selon la période choisie
- 📈 Statistiques détaillées pour chaque période

### 3. **Persistance des données**
- Les CSV uploadés sont stockés en base de données
- Les contrats sont sauvegardés automatiquement
- Pas besoin de recharger les fichiers à chaque fois

## 🚀 Comment utiliser

### Première utilisation

1. **Page de configuration** (`http://localhost:5000/`)
   - Uploadez votre CSV (les données vont en base)
   - Configurez vos contrats
   - Sauvegardez

2. **Analyse avancée** (cliquez sur "📊 Analyse Avancée")
   - Choisissez votre type de filtre
   - Sélectionnez la période
   - Cliquez sur "🔍 Analyser cette période"
   - Visualisez les résultats !

### Utilisations suivantes

Après un redémarrage Docker, **vos données sont toujours là** ! 
- Allez directement sur `/analysis`
- Vos mesures et contrats sont chargés depuis la base

## 📁 Structure de la base de données

### Table `measurements`
- datetime
- consumption_kwh
- source_file

### Table `contracts`
- provider
- start_date / end_date
- tarifs (HP/HC/Normal)
- périodes HC

### Table `uploads`
- Historique des fichiers importés

## 🎯 Exemples d'analyses

### Comparer des mois
1. Filtrer par "Mois"
2. Sélectionner "Janvier 2024"
3. Analyser
4. Noter les stats
5. Refaire avec "Février 2024"
6. Comparer !

### Voir une année complète
1. Filtrer par "Année"
2. Sélectionner "2024"
3. Analyser
4. Voir toute l'année d'un coup !

### Analyser un pic de consommation
1. Filtrer par "Jour"
2. Sélectionner le jour précis
3. Voir le détail heure par heure

## 💾 Persistence

Le volume Docker `./data` est mappé sur votre disque :
```yaml
volumes:
  - ./data:/app/data  # Base de données SQLite
  - ./app/uploads:/app/app/uploads  # Fichiers CSV
```

**Important** : Ne supprimez pas le dossier `data/` si vous voulez garder vos données !

## 🔄 Workflow complet

```
1. Upload CSV → Stockage en DB ✅
2. Config contrats → Sauvegarde en DB ✅
3. Redémarrage Docker → Données conservées ✅
4. Analyse par période → Lecture depuis DB ✅
5. Nouveaux CSV → Ajout en DB (pas de doublon) ✅
```

## 🎨 Pages disponibles

| Page | URL | Description |
|------|-----|-------------|
| Configuration | `/` | Upload CSV + Config contrats |
| Dashboard Simple | `/dashboard` | Vue rapide après upload |
| **Analyse Avancée** | `/analysis` | **Filtres + Périodes + DB** |

## 🚀 Relancer l'application

```bash
docker-compose up -d --build
```

Vos données sont **toujours là** ! 🎉
