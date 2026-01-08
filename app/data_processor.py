import pandas as pd
from datetime import datetime, time
import json

class ElectricityDataProcessor:
    def __init__(self):
        # Configuration avec support de périodes multiples
        self.contracts = []
        self.df = None
    
    def set_config(self, config):
        """Met à jour la configuration avec les contrats"""
        if 'contracts' in config:
            self.contracts = config['contracts']
            # Tri des contrats par date de début (avec gestion des erreurs)
            try:
                self.contracts.sort(key=lambda x: datetime.strptime(x.get('start_date', '1970-01-01'), '%Y-%m-%d'))
            except (ValueError, TypeError) as e:
                print(f"Erreur lors du tri des contrats: {e}")
                # En cas d'erreur, on garde l'ordre d'origine
    
    def get_contract_for_date(self, dt):
        """Trouve le contrat applicable pour une date donnée"""
        date_only = dt.date() if hasattr(dt, 'date') else dt
        
        for contract in self.contracts:
            start = datetime.strptime(contract['start_date'], '%Y-%m-%d').date()
            end = datetime.strptime(contract['end_date'], '%Y-%m-%d').date()
            
            if start <= date_only <= end:
                return contract
        
        # Si aucun contrat trouvé, retourner un contrat par défaut
        return {
            'provider': 'Inconnu',
            'has_hphc': False,
            'price_normal': 0.2062,
            'price_hp': 0.2228,
            'price_hc': 0.1615,
            'subscription_price': 12.44,
            'hc_periods': []
        }
    
    def load_csv(self, filepath):
        """Charge et traite le fichier CSV"""
        # Essayer différents formats de CSV
        try:
            df = pd.read_csv(filepath, sep=',', encoding='utf-8')
        except:
            try:
                df = pd.read_csv(filepath, sep=';', encoding='utf-8')
            except:
                df = pd.read_csv(filepath, sep=';', encoding='latin-1')
        
        # Détection automatique des colonnes
        df.columns = df.columns.str.strip().str.lower()
        
        # Recherche de la colonne date/heure
        date_cols = [col for col in df.columns if 'date' in col or 'time' in col or 'heure' in col]
        if date_cols:
            df['datetime'] = pd.to_datetime(df[date_cols[0]])
        else:
            # Si pas de colonne date, utiliser l'index
            df['datetime'] = pd.date_range(start='2024-01-01', periods=len(df), freq='30min')
        
        # Recherche de la colonne consommation
        conso_cols = [col for col in df.columns if 'conso' in col or 'kwh' in col or 'wh' in col]
        if conso_cols:
            df['consumption_kwh'] = pd.to_numeric(df[conso_cols[0]], errors='coerce')
        else:
            # Prendre la première colonne numérique
            numeric_cols = df.select_dtypes(include=['float64', 'int64']).columns
            if len(numeric_cols) > 0:
                df['consumption_kwh'] = df[numeric_cols[0]]
        
        # Conversion en kW (si nécessaire)
        if df['consumption_kwh'].max() > 1000:
            df['consumption_kwh'] = df['consumption_kwh'] / 1000
        
        df = df.sort_values('datetime')
        df = df.dropna(subset=['consumption_kwh'])
        
        # NOTE : On garde TOUTES les mesures Enedis (00, 15, 30, 45) dans la table measurements
        # Le filtre pour ne compter que les demi-heures (00, 30) est appliqué lors des calculs de tarifs
        # dans database.py (ligne 139 et ligne 589-591)
        
        self.df = df
        return df
    
    def is_heures_creuses(self, dt, contract):
        """Détermine si l'heure est en heures creuses selon le contrat"""
        if not contract.get('has_hphc', False):
            return False
        
        current_time = dt.time()
        hc_periods = contract.get('hc_periods', [])
        
        for period in hc_periods:
            start = datetime.strptime(period['start'], '%H:%M').time()
            end = datetime.strptime(period['end'], '%H:%M').time()
            
            if start < end:
                # Période normale (ex: 14h30-16h30)
                if start <= current_time < end:
                    return True
            else:
                # Période qui traverse minuit (ex: 22h00-06h00)
                if current_time >= start or current_time < end:
                    return True
        
        return False
    
    def calculate_price(self, row):
        """Calcule le prix pour une ligne selon le contrat applicable"""
        kwh = row['consumption_kwh']
        dt = row['datetime']
        
        contract = self.get_contract_for_date(dt)
        
        if contract.get('has_hphc', False):
            if self.is_heures_creuses(dt, contract):
                return kwh * contract['price_hc']
            else:
                return kwh * contract['price_hp']
        else:
            return kwh * contract['price_normal']
    

    
    def calculate_statistics(self, filepath):
        """Calcule les statistiques globales avec support multi-contrats"""
        if self.df is None:
            self.load_csv(filepath)
        
        df = self.df.copy()
        df['price_euro'] = df.apply(self.calculate_price, axis=1)
        df['contract'] = df['datetime'].apply(lambda x: self.get_contract_for_date(x)['provider'])
        
        total_consumption = df['consumption_kwh'].sum()
        total_cost = df['price_euro'].sum()
        avg_daily = df.groupby(df['datetime'].dt.date)['consumption_kwh'].sum().mean()
        
        # Calcul du nombre de jours
        days = (df['datetime'].max() - df['datetime'].min()).days + 1
        
        # Coût mensuel estimé (avec abonnement moyen pondéré)
        # Note: subscription_price dans la BDD est stocké comme mensuel (converti depuis annuel dans le frontend)
        monthly_subscription = 0
        for contract in self.contracts:
            start = datetime.strptime(contract['start_date'], '%Y-%m-%d')
            end = datetime.strptime(contract['end_date'], '%Y-%m-%d')
            contract_days = (end - start).days + 1
            monthly_subscription += (contract_days / days) * contract.get('subscription_price', 12.44)
        
        monthly_cost = (total_cost / days) * 30 + monthly_subscription
        
        stats = {
            'total_consumption_kwh': round(total_consumption, 2),
            'total_cost_euro': round(total_cost, 2),
            'avg_daily_kwh': round(avg_daily, 2),
            'avg_daily_cost': round(total_cost / days, 2),
            'estimated_monthly_cost': round(monthly_cost, 2),
            'period_days': days,
            'max_power_kw': round(df['consumption_kwh'].max(), 2),
            'avg_power_kw': round(df['consumption_kwh'].mean(), 2),
            'nb_contracts': len(self.contracts)
        }
        
        # Statistiques par contrat
        contract_stats = []
        for contract_name in df['contract'].unique():
            df_contract = df[df['contract'] == contract_name]
            contract_stats.append({
                'provider': contract_name,
                'consumption_kwh': round(df_contract['consumption_kwh'].sum(), 2),
                'cost_euro': round(df_contract['price_euro'].sum(), 2),
                'days': (df_contract['datetime'].max() - df_contract['datetime'].min()).days + 1
            })
        
        stats['contracts'] = contract_stats
        
        # Statistiques HP/HC globales
        df['is_hc'] = df.apply(lambda row: self.is_heures_creuses(row['datetime'], self.get_contract_for_date(row['datetime'])), axis=1)
        
        if len(df[df['is_hc']]) > 0:
            hp_consumption = df[~df['is_hc']]['consumption_kwh'].sum()
            hc_consumption = df[df['is_hc']]['consumption_kwh'].sum()
            
            stats['hp_consumption_kwh'] = round(hp_consumption, 2)
            stats['hc_consumption_kwh'] = round(hc_consumption, 2)
            stats['hp_percentage'] = round((hp_consumption / total_consumption) * 100, 1)
            stats['hc_percentage'] = round((hc_consumption / total_consumption) * 100, 1)
        
        return stats    

    
    def calculate_statistics_from_df(self):
        """Calcule les statistiques depuis le DataFrame en mémoire (ULTRA RAPIDE)"""
        if self.df is None or len(self.df) == 0:
            return {}
        
        df = self.df.copy()
        
        # Statistiques de base (vectorisé = ultra rapide)
        total_consumption = df['consumption_kwh'].sum()
        days = (df['datetime'].max() - df['datetime'].min()).days + 1
        avg_daily = df.groupby(df['datetime'].dt.date)['consumption_kwh'].sum().mean()
        
        # CALCUL SIMPLIFIÉ DU COÛT : utiliser le prix moyen du premier contrat
        avg_price_per_kwh = 0.20  # Prix par défaut
        monthly_subscription = 12.44  # Abonnement par défaut
        
        if self.contracts and len(self.contracts) > 0:
            first_contract = self.contracts[0]
            if first_contract.get('has_hphc'):
                # Moyenne HP/HC (approximation 60% HP, 40% HC)
                avg_price_per_kwh = (first_contract.get('price_hp', 0.22) * 0.6 + 
                                    first_contract.get('price_hc', 0.16) * 0.4)
            else:
                avg_price_per_kwh = first_contract.get('price_normal', 0.20)
            
            monthly_subscription = first_contract.get('subscription_price', 12.44)
        
        # Calcul du coût (simple multiplication)
        total_cost = total_consumption * avg_price_per_kwh
        monthly_cost = (total_cost / max(days, 1)) * 30 + monthly_subscription
        
        stats = {
            'total_consumption_kwh': round(total_consumption, 2),
            'total_cost_euro': round(total_cost, 2),
            'avg_daily_kwh': round(avg_daily, 2),
            'avg_daily_cost': round(total_cost / max(days, 1), 2),
            'estimated_monthly_cost': round(monthly_cost, 2),
            'period_days': days,
            'max_power_kw': round(df['consumption_kwh'].max(), 2),
            'avg_power_kw': round(df['consumption_kwh'].mean(), 2)
        }
        
        return stats
