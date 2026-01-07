# 📊 Analyseur de Consommation Électrique

Application web Docker pour analyser votre consommation électrique à partir de fichiers CSV et visualiser vos coûts **avec support de multiples contrats successifs**.

## ⚡ Fonctionnalités

- 📁 **Import de fichiers CSV** : Chargez vos données de consommation (date/heure + kWh)
- 📅 **Gestion multi-contrats** : Configurez **plusieurs périodes tarifaires successives**
  - Changement de fournisseur
  - Passage Base → HP/HC ou vice-versa
  - Plages horaires HC personnalisables et multiples
  - Tarifs différents selon les périodes
- 💰 **Configuration tarifaire flexible** : 
  - Tarif simple (Base)
  - Tarif HP/HC avec **plusieurs plages horaires** par contrat
  - Personnalisation des prix (€/kWh)
  - Abonnement mensuel par contrat
- 📈 **Graphiques interactifs** :
  - Consommation en kW dans le temps
  - Coûts en € dans le temps (avec marqueurs de changement de contrat)
  - Consommation par heure de la journée
  - Statistiques journalières (kWh et €)
  - Répartition HP/HC globale
- 📊 **Statistiques détaillées** :
  - Consommation totale et coût total
  - Moyennes journalières
  - Coût mensuel estimé (pondéré par période)
  - Puissance maximale
  - **Détail par contrat** (consommation, coût, durée)

## 🚀 Démarrage rapide

### Prérequis
- Docker
- Docker Compose

### Installation et lancement

```bash
# Cloner ou naviguer dans le répertoire
cd ConsommationElectrique

# Construire et lancer le conteneur
docker-compose up --build

# Ou en mode détaché
docker-compose up -d --build
```

L'application sera accessible sur : **http://localhost:5000**

### Arrêter l'application

```bash
docker-compose down
```

## 📝 Format du fichier CSV

Votre fichier CSV doit contenir au minimum :
- Une colonne avec **date/heure** (formats acceptés : ISO, français, etc.)
- Une colonne avec la **consommation** en kWh ou Wh

Exemples de formats acceptés :

```csv
date,consommation_kwh
2024-01-01 00:00:00,0.5
2024-01-01 00:30:00,0.6
```

```csv
Date;Consommation (kWh)
01/01/2024 00:00;0,5
01/01/2024 00:30;0,6
```

L'application détecte automatiquement :
- Le séparateur (`,` ou `;`)
- L'encodage (UTF-8 ou Latin-1)
- Les colonnes date et consommation
- La conversion Wh → kWh si nécessaire

## 🎯 Utilisation

1. **Uploader votre CSV** : Glissez-déposez ou cliquez sur la zone d'upload

2. **Configurer vos contrats** (plusieurs si vous avez changé de fournisseur) :
   - Cliquez sur "➕ Ajouter une période de contrat"
   - Pour chaque contrat :
     - Nom du fournisseur
     - Dates de début et fin
     - Cochez "HP/HC" si vous aviez ce contrat
     - Saisissez vos prix (€/kWh)
     - Si HP/HC : ajoutez vos plages horaires HC (peut en avoir plusieurs !)
       - Exemple : 14h30→16h30 ET 22h00→06h00
     - Abonnement mensuel

3. **Enregistrer la configuration** : Important avant d'analyser !

4. **Lancer l'analyse** : Visualisez vos graphiques et statistiques !

### 💡 Exemple d'historique multi-contrats

Vous avez eu plusieurs contrats ? Pas de problème !

**Contrat 1** : EDF Tarif Base (01/05/2021 → 15/06/2023)
- Base : 0.2062 €/kWh

**Contrat 2** : EDF HP/HC (16/06/2023 → 15/12/2023)
- HP : 0.2228 €/kWh | HC : 0.1615 €/kWh
- HC : 22h→06h

**Contrat 3** : GazDeeChiste (16/12/2023 → 01/06/2024)
- HP/HC avec 2 plages HC :
  - 14h30→16h30
  - 22h00→04h00

**Contrat 4** : Tempura (02/06/2024 → aujourd'hui)
- HP/HC avec 2 plages HC :
  - 14h32→16h35
  - 23h35→05h30

L'application calculera automatiquement le bon tarif pour chaque mesure selon sa date ! 🎯

## 💡 Tarifs par défaut (EDF - Tarif Bleu 2024)

- **Base** : 0.2062 €/kWh
- **HP** : 0.2228 €/kWh
- **HC** : 0.1615 €/kWh
- **Abonnement 6 kVA** : 12.44 €/mois

## 🛠️ Structure du projet

```
ConsommationElectrique/
├── app/
│   ├── config.py              # Configuration
│   ├── main.py                # Application Flask
│   ├── data_processor.py      # Traitement des données
│   ├── static/
│   │   ├── css/
│   │   │   └── style.css      # Styles
│   │   └── js/
│   │       └── charts.js      # Logique frontend
│   ├── templates/
│   │   ├── index.html         # Page principale
│   │   └── dashboard.html     # Tableau de bord
│   └── uploads/               # Fichiers uploadés
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## 📦 Dépendances

- Flask 3.0.0
- Pandas 2.1.4
- Plotly 5.18.0
- Python 3.11

## 🐛 Dépannage

### Le conteneur ne démarre pas
```bash
docker-compose logs
```

### Réinitialiser complètement
```bash
docker-compose down -v
docker-compose up --build
```

### Vider les fichiers uploadés
```bash
rm -rf app/uploads/*
```

## 📄 Licence

Projet personnel - Libre d'utilisation

## 🤝 Support

Pour toute question ou problème, consultez les logs :
```bash
docker-compose logs -f
```

---

Made with ⚡ and 🐍
