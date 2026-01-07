# Exemple de configuration avec vos 4 périodes de contrats

Voici comment configurer votre historique de contrats dans l'application :

## Contrat 1 : Tarif Bleu Base (EDF)
- **Période** : 01/05/2021 → 15/06/2023
- **Type** : Base (pas HP/HC)
- **Prix kWh** : 0.2062 € (à ajuster selon votre contrat)
- **Abonnement** : 12.44 €/mois

## Contrat 2 : Tarif HP/HC (EDF)
- **Période** : 16/06/2023 → 15/12/2023
- **Type** : HP/HC
- **Prix HP** : 0.2228 €/kWh
- **Prix HC** : 0.1615 €/kWh
- **Heures Creuses** : 22h00 → 06h00
- **Abonnement** : 12.44 €/mois

## Contrat 3 : GazDeeChiste
- **Période** : 16/12/2023 → 01/06/2024
- **Type** : HP/HC
- **Prix HP** : 0.XXX €/kWh (à définir)
- **Prix HC** : 0.XXX €/kWh (à définir)
- **Heures Creuses** :
  - 14h30 → 16h30
  - 22h00 → 04h00
- **Abonnement** : XX.XX €/mois

## Contrat 4 : Tempura (actuel)
- **Période** : 02/06/2024 → 31/12/2026
- **Type** : HP/HC
- **Prix HP** : 0.XXX €/kWh (à définir)
- **Prix HC** : 0.XXX €/kWh (à définir)
- **Heures Creuses** :
  - 14h32 → 16h35
  - 23h35 → 05h30
- **Abonnement** : XX.XX €/mois

## Comment configurer dans l'interface

1. **Cliquez sur "Ajouter une période de contrat"** 4 fois
2. Pour chaque contrat, remplissez :
   - Fournisseur
   - Dates de début et fin
   - Cochez "HP/HC" si applicable
   - Renseignez les prix
   - Si HP/HC : cliquez sur "Ajouter une période HC" pour chaque plage horaire
3. **Enregistrez la configuration**
4. **Uploadez votre CSV** et **Analysez** !

L'application calculera automatiquement le bon tarif selon la date de chaque mesure.
