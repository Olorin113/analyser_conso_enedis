#!/usr/bin/env python3
"""
Script de test pour vérifier la configuration multi-contrats
"""

from datetime import datetime
import sys
sys.path.append('app')
from data_processor import ElectricityDataProcessor

# Créer le processor
processor = ElectricityDataProcessor()

# Configuration d'exemple avec vos contrats
test_contracts = [
    {
        'provider': 'EDF Tarif Bleu',
        'start_date': '2021-05-01',
        'end_date': '2023-06-15',
        'has_hphc': False,
        'price_normal': 0.2062,
        'price_hp': 0.2228,
        'price_hc': 0.1615,
        'subscription_price': 12.44,
        'hc_periods': []
    },
    {
        'provider': 'EDF HP/HC',
        'start_date': '2023-06-16',
        'end_date': '2023-12-15',
        'has_hphc': True,
        'price_normal': 0.2062,
        'price_hp': 0.2228,
        'price_hc': 0.1615,
        'subscription_price': 12.44,
        'hc_periods': [
            {'start': '22:00', 'end': '06:00'}
        ]
    },
    {
        'provider': 'GazDeeChiste',
        'start_date': '2023-12-16',
        'end_date': '2024-06-01',
        'has_hphc': True,
        'price_normal': 0.2062,
        'price_hp': 0.2400,
        'price_hc': 0.1700,
        'subscription_price': 13.50,
        'hc_periods': [
            {'start': '14:30', 'end': '16:30'},
            {'start': '22:00', 'end': '04:00'}
        ]
    },
    {
        'provider': 'Tempura',
        'start_date': '2024-06-02',
        'end_date': '2026-12-31',
        'has_hphc': True,
        'price_normal': 0.2062,
        'price_hp': 0.2500,
        'price_hc': 0.1800,
        'subscription_price': 14.00,
        'hc_periods': [
            {'start': '14:32', 'end': '16:35'},
            {'start': '23:35', 'end': '05:30'}
        ]
    }
]

# Configurer le processor
processor.set_config({'contracts': test_contracts})

# Tests
print("=" * 60)
print("TEST DU SYSTÈME MULTI-CONTRATS")
print("=" * 60)

# Test 1 : Vérifier qu'on trouve le bon contrat selon la date
test_dates = [
    datetime(2022, 1, 15, 12, 0),   # EDF Tarif Bleu
    datetime(2023, 7, 1, 14, 0),    # EDF HP/HC
    datetime(2024, 1, 1, 15, 0),    # GazDeeChiste
    datetime(2024, 7, 1, 23, 45),   # Tempura
]

print("\n1️⃣  Test de sélection du contrat selon la date :")
for dt in test_dates:
    contract = processor.get_contract_for_date(dt)
    print(f"   📅 {dt.strftime('%Y-%m-%d %H:%M')} → {contract['provider']}")

# Test 2 : Vérifier la détection HP/HC
print("\n2️⃣  Test de détection Heures Creuses :")

# EDF HP/HC (22h-6h)
dt1 = datetime(2023, 7, 1, 23, 30)  # HC
dt2 = datetime(2023, 7, 1, 14, 30)  # HP
contract1 = processor.get_contract_for_date(dt1)
print(f"   🌙 {dt1.strftime('%Y-%m-%d %H:%M')} ({contract1['provider']}) → HC: {processor.is_heures_creuses(dt1, contract1)}")
print(f"   ☀️  {dt2.strftime('%Y-%m-%d %H:%M')} ({contract1['provider']}) → HC: {processor.is_heures_creuses(dt2, contract1)}")

# GazDeeChiste (14h30-16h30 et 22h-4h)
dt3 = datetime(2024, 1, 1, 15, 0)   # HC (14h30-16h30)
dt4 = datetime(2024, 1, 1, 23, 0)   # HC (22h-4h)
dt5 = datetime(2024, 1, 1, 18, 0)   # HP
contract2 = processor.get_contract_for_date(dt3)
print(f"   🌙 {dt3.strftime('%Y-%m-%d %H:%M')} ({contract2['provider']}) → HC: {processor.is_heures_creuses(dt3, contract2)}")
print(f"   🌙 {dt4.strftime('%Y-%m-%d %H:%M')} ({contract2['provider']}) → HC: {processor.is_heures_creuses(dt4, contract2)}")
print(f"   ☀️  {dt5.strftime('%Y-%m-%d %H:%M')} ({contract2['provider']}) → HC: {processor.is_heures_creuses(dt5, contract2)}")

# Tempura (14h32-16h35 et 23h35-5h30)
dt6 = datetime(2024, 7, 1, 15, 0)   # HC (14h32-16h35)
dt7 = datetime(2024, 7, 2, 0, 30)   # HC (23h35-5h30)
dt8 = datetime(2024, 7, 1, 12, 0)   # HP
contract3 = processor.get_contract_for_date(dt6)
print(f"   🌙 {dt6.strftime('%Y-%m-%d %H:%M')} ({contract3['provider']}) → HC: {processor.is_heures_creuses(dt6, contract3)}")
print(f"   🌙 {dt7.strftime('%Y-%m-%d %H:%M')} ({contract3['provider']}) → HC: {processor.is_heures_creuses(dt7, contract3)}")
print(f"   ☀️  {dt8.strftime('%Y-%m-%d %H:%M')} ({contract3['provider']}) → HC: {processor.is_heures_creuses(dt8, contract3)}")

print("\n" + "=" * 60)
print("✅ Tous les tests sont terminés !")
print("=" * 60)
print("\n💡 Si tous les résultats semblent corrects, l'application est prête !")
