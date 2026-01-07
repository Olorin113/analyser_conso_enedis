import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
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
            # Tri des contrats par date de début
            self.contracts.sort(key=lambda x: datetime.strptime(x['start_date'], '%Y-%m-%d'))
    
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
    
    def generate_charts(self, filepath):
        """Génère tous les graphiques"""
        if self.df is None:
            self.load_csv(filepath)
        
        df = self.df.copy()
        
        # Ajout des colonnes calculées
        df['hour'] = df['datetime'].dt.hour
        df['date'] = df['datetime'].dt.date
        df['contract'] = df['datetime'].apply(lambda x: self.get_contract_for_date(x)['provider'])
        df['is_hc'] = df.apply(lambda row: self.is_heures_creuses(row['datetime'], self.get_contract_for_date(row['datetime'])), axis=1)
        df['price_euro'] = df.apply(self.calculate_price, axis=1)
        
        charts = {}
        
        # 1. Graphique de consommation en kW dans le temps
        fig_consumption = go.Figure()
        fig_consumption.add_trace(go.Scatter(
            x=df['datetime'],
            y=df['consumption_kwh'],
            mode='lines',
            name='Consommation (kW)',
            line=dict(color='#3498db', width=2),
            fill='tozeroy',
            fillcolor='rgba(52, 152, 219, 0.2)'
        ))
        
        fig_consumption.update_layout(
            title='Consommation Électrique dans le Temps',
            xaxis_title='Date et Heure',
            yaxis_title='Consommation (kW)',
            hovermode='x unified',
            template='plotly_white',
            height=400
        )
        
        charts['consumption_time'] = json.loads(fig_consumption.to_json())
        
        # 2. Graphique de prix dans le temps
        fig_price = go.Figure()
        
        # Colorier différemment selon HC/HP
        df_hc = df[df['is_hc']]
        df_hp = df[~df['is_hc']]
        
        if len(df_hc) > 0:
            fig_price.add_trace(go.Scatter(
                x=df_hc['datetime'],
                y=df_hc['price_euro'],
                mode='lines',
                name='Heures Creuses',
                line=dict(color='#2ecc71', width=2)
            ))
        
        if len(df_hp) > 0:
            fig_price.add_trace(go.Scatter(
                x=df_hp['datetime'],
                y=df_hp['price_euro'],
                mode='lines',
                name='Heures Pleines',
                line=dict(color='#e74c3c', width=2)
            ))
        
        # Ajouter des lignes verticales pour les changements de contrat
        contract_changes = df.groupby('contract')['datetime'].agg(['min', 'max']).reset_index()
        for idx, row in contract_changes.iterrows():
            if idx > 0:  # Ne pas ajouter de ligne au début
                fig_price.add_vline(
                    x=row['min'],
                    line_dash="dash",
                    line_color="gray",
                    annotation_text=f"Changement: {row['contract']}",
                    annotation_position="top"
                )
        
        fig_price.update_layout(
            title='Coût de la Consommation dans le Temps',
            xaxis_title='Date et Heure',
            yaxis_title='Prix (€)',
            hovermode='x unified',
            template='plotly_white',
            height=400
        )
        
        charts['price_time'] = json.loads(fig_price.to_json())
        
        # 3. Consommation par heure de la journée
        hourly_avg = df.groupby('hour')['consumption_kwh'].mean().reset_index()
        
        fig_hourly = go.Figure()
        fig_hourly.add_trace(go.Bar(
            x=hourly_avg['hour'],
            y=hourly_avg['consumption_kwh'],
            marker_color='#9b59b6',
            name='Consommation moyenne'
        ))
        
        fig_hourly.update_layout(
            title='Consommation Moyenne par Heure de la Journée',
            xaxis_title='Heure',
            yaxis_title='Consommation Moyenne (kW)',
            template='plotly_white',
            height=400
        )
        
        charts['hourly_consumption'] = json.loads(fig_hourly.to_json())
        
        # 4. Consommation journalière
        daily_consumption = df.groupby('date').agg({
            'consumption_kwh': 'sum',
            'price_euro': 'sum'
        }).reset_index()
        
        fig_daily = make_subplots(
            rows=2, cols=1,
            subplot_titles=('Consommation Journalière (kWh)', 'Coût Journalier (€)'),
            vertical_spacing=0.15
        )
        
        fig_daily.add_trace(
            go.Bar(x=daily_consumption['date'], y=daily_consumption['consumption_kwh'],
                   marker_color='#3498db', name='kWh'),
            row=1, col=1
        )
        
        fig_daily.add_trace(
            go.Bar(x=daily_consumption['date'], y=daily_consumption['price_euro'],
                   marker_color='#e74c3c', name='€'),
            row=2, col=1
        )
        
        fig_daily.update_xaxes(title_text="Date", row=2, col=1)
        fig_daily.update_yaxes(title_text="kWh", row=1, col=1)
        fig_daily.update_yaxes(title_text="€", row=2, col=1)
        
        fig_daily.update_layout(
            height=600,
            showlegend=False,
            template='plotly_white'
        )
        
        charts['daily_stats'] = json.loads(fig_daily.to_json())
        
        # 5. Répartition HP/HC globale
        if len(df[df['is_hc']]) > 0:
            hp_hc_stats = df.groupby('is_hc').agg({
                'consumption_kwh': 'sum',
                'price_euro': 'sum'
            }).reset_index()
            
            hp_hc_stats['type'] = hp_hc_stats['is_hc'].map({True: 'Heures Creuses', False: 'Heures Pleines'})
            
            fig_hphc = make_subplots(
                rows=1, cols=2,
                specs=[[{'type':'pie'}, {'type':'pie'}]],
                subplot_titles=('Consommation HP/HC', 'Coût HP/HC')
            )
            
            fig_hphc.add_trace(
                go.Pie(labels=hp_hc_stats['type'], values=hp_hc_stats['consumption_kwh'],
                       marker_colors=['#e74c3c', '#2ecc71']),
                row=1, col=1
            )
            
            fig_hphc.add_trace(
                go.Pie(labels=hp_hc_stats['type'], values=hp_hc_stats['price_euro'],
                       marker_colors=['#e74c3c', '#2ecc71']),
                row=1, col=2
            )
            
            fig_hphc.update_layout(height=400, template='plotly_white')
            
            charts['hp_hc_distribution'] = json.loads(fig_hphc.to_json())
        
        return charts
    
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
    def generate_charts_from_df(self):
        """Génère les graphiques depuis le DataFrame en mémoire (optimisé)"""
        if self.df is None or len(self.df) == 0:
            return {}
        
        df = self.df.copy()
        
        # Optimisation: limiter la résolution pour les grandes périodes
        # Si plus de 10000 points, sous-échantillonner
        if len(df) > 10000:
            # Garder 1 point sur N pour avoir ~5000 points max
            step = len(df) // 5000
            df = df.iloc[::step].copy()
        
        df['hour'] = df['datetime'].dt.hour
        df['date'] = df['datetime'].dt.date
        
        # Optimisation: calculs vectorisés au lieu de apply()
        # Pré-calculer le contrat pour chaque ligne une seule fois
        df['contract'] = df['datetime'].apply(lambda x: self.get_contract_for_date(x)['provider'])
        df['is_hc'] = df.apply(lambda row: self.is_heures_creuses(row['datetime'], self.get_contract_for_date(row['datetime'])), axis=1)
        df['price_euro'] = df.apply(self.calculate_price, axis=1)
        
        charts = {}
        
        # 1. Graphique de consommation (simplifié)
        fig_consumption = go.Figure()
        fig_consumption.add_trace(go.Scatter(
            x=df['datetime'],
            y=df['consumption_kwh'],
            mode='lines',
            name='Consommation (kW)',
            line=dict(color='#3498db', width=1.5),
            fill='tozeroy',
            fillcolor='rgba(52, 152, 219, 0.2)'
        ))
        
        fig_consumption.update_layout(
            title='Consommation Électrique',
            xaxis_title='Date et Heure',
            yaxis_title='Consommation (kW)',
            hovermode='x unified',
            template='plotly_white',
            height=400
        )
        
        charts['consumption_time'] = json.loads(fig_consumption.to_json())
        
        # 2. Graphique de prix (simplifié - optionnel, commenté pour gagner du temps)
        # On génère seulement si moins de 5000 points
        if len(df) < 5000:
            fig_price = go.Figure()
            
            df_hc = df[df['is_hc']]
            df_hp = df[~df['is_hc']]
            
            if len(df_hc) > 0:
                fig_price.add_trace(go.Scatter(
                    x=df_hc['datetime'],
                    y=df_hc['price_euro'],
                    mode='lines',
                    name='Heures Creuses',
                    line=dict(color='#2ecc71', width=1.5)
                ))
            
            if len(df_hp) > 0:
                fig_price.add_trace(go.Scatter(
                    x=df_hp['datetime'],
                    y=df_hp['price_euro'],
                    mode='lines',
                    name='Heures Pleines',
                    line=dict(color='#e74c3c', width=1.5)
                ))
            
            fig_price.update_layout(
                title='Coût de la Consommation',
                xaxis_title='Date et Heure',
                yaxis_title='Prix (€)',
                hovermode='x unified',
                template='plotly_white',
                height=400
            )
            
            charts['price_time'] = json.loads(fig_price.to_json())
        
        return charts
    
    def calculate_statistics_from_df(self):
        """Calcule les statistiques depuis le DataFrame en mémoire"""
        if self.df is None or len(self.df) == 0:
            return {}
        
        df = self.df.copy()
        df['price_euro'] = df.apply(self.calculate_price, axis=1)
        df['contract'] = df['datetime'].apply(lambda x: self.get_contract_for_date(x)['provider'])
        
        total_consumption = df['consumption_kwh'].sum()
        total_cost = df['price_euro'].sum()
        
        days = (df['datetime'].max() - df['datetime'].min()).days + 1
        avg_daily = df.groupby(df['datetime'].dt.date)['consumption_kwh'].sum().mean()
        
        monthly_subscription = 0
        for contract in self.contracts:
            start = datetime.strptime(contract['start_date'], '%Y-%m-%d')
            end = datetime.strptime(contract['end_date'], '%Y-%m-%d')
            contract_days = (end - start).days + 1
            monthly_subscription += (contract_days / max(days, 1)) * contract.get('subscription_price', 12.44)
        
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
