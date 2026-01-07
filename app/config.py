"""
Configuration de l'application d'analyse de consommation électrique
"""
import os

class Config:
    # Configuration Flask
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    UPLOAD_FOLDER = 'uploads'
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB max
    ALLOWED_EXTENSIONS = {'csv'}
    
    # Configuration par défaut des tarifs (€/kWh)
    # Tarifs EDF - Tarif Bleu - Mars 2024
    DEFAULT_PRICE_NORMAL = 0.2062  # Tarif de base
    DEFAULT_PRICE_HP = 0.2228      # Heures Pleines
    DEFAULT_PRICE_HC = 0.1615      # Heures Creuses
    
    # Abonnement mensuel par défaut (€/mois) selon puissance
    SUBSCRIPTION_PRICES = {
        3: 9.47,
        6: 12.44,
        9: 15.63,
        12: 18.89,
        15: 22.20,
        18: 25.58,
        24: 32.56,
        36: 48.15
    }
    
    # Plages horaires HP/HC par défaut
    DEFAULT_HP_START = '06:00'
    DEFAULT_HP_END = '22:00'
    
    # Fournisseurs
    PROVIDERS = [
        'EDF',
        'Engie',
        'TotalEnergies',
        'Eni',
        'Ekwateur',
        'Mint Energie',
        'Autre'
    ]
