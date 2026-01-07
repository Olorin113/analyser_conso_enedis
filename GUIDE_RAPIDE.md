# 🚀 Guide de Démarrage Rapide

## Lancement de l'application

```bash
docker-compose up --build
```

Ouvrez votre navigateur : **http://localhost:5000**

## Configuration de vos 4 contrats

### 📋 Étape par étape

1. **Uploadez votre fichier CSV** (exemple fourni : `exemple_data.csv`)

2. **Cliquez 4 fois sur "➕ Ajouter une période de contrat"**

3. **Remplissez chaque contrat :**

#### ⚡ Contrat 1 : EDF Tarif Bleu (Base)
- Fournisseur : `EDF Tarif Bleu`
- Dates : `2021-05-01` → `2023-06-15`
- Abonnement : `12.44` €/mois
- **NE PAS cocher** "HP/HC"
- Prix kWh : `0.2062` €

#### ⚡ Contrat 2 : EDF HP/HC
- Fournisseur : `EDF HP/HC`
- Dates : `2023-06-16` → `2023-12-15`
- Abonnement : `12.44` €/mois
- **COCHER** "HP/HC"
- Prix HP : `0.2228` € | Prix HC : `0.1615` €
- **Ajouter 1 période HC :**
  - 22:00 → 06:00

#### ⚡ Contrat 3 : GazDeeChiste
- Fournisseur : `GazDeeChiste`
- Dates : `2023-12-16` → `2024-06-01`
- Abonnement : `13.50` €/mois (à ajuster)
- **COCHER** "HP/HC"
- Prix HP : `0.2400` € | Prix HC : `0.1700` € *(à ajuster selon facture)*
- **Ajouter 2 périodes HC :**
  - Période 1 : 14:30 → 16:30
  - Période 2 : 22:00 → 04:00

#### ⚡ Contrat 4 : Tempura (actuel)
- Fournisseur : `Tempura`
- Dates : `2024-06-02` → `2026-12-31`
- Abonnement : `14.00` €/mois (à ajuster)
- **COCHER** "HP/HC"
- Prix HP : `0.2500` € | Prix HC : `0.1800` € *(à ajuster selon facture)*
- **Ajouter 2 périodes HC :**
  - Période 1 : 14:32 → 16:35
  - Période 2 : 23:35 → 05:30

4. **Cliquez sur "💾 Enregistrer la configuration"**

5. **Cliquez sur "🚀 Lancer l'analyse"**

## 📊 Résultats

Vous verrez :
- ✅ Graphique de consommation en **kW**
- ✅ Graphique de coût en **€** (avec marqueurs de changement de contrat)
- ✅ Statistiques globales
- ✅ **Détail par contrat** (consommation et coût pour chaque période)
- ✅ Répartition HP/HC

## ⚠️ Important

Les **prix marqués d'un astérisque (*)** sont des estimations. 

**Ajustez-les selon vos factures réelles !**

Vous pouvez trouver ces informations sur :
- Vos factures papier/PDF
- Votre espace client en ligne
- Le contrat signé avec le fournisseur

## 💡 Astuce

Pour **modifier** la configuration :
1. Rechargez la page
2. Recréez vos contrats (ils ne sont pas sauvegardés entre les sessions)
3. Ou gardez une copie de `exemple_contrats.js` avec vos vraies valeurs

Enjoy ! ⚡
