"""
Gestion de la base de données SQLite pour la persistance des données
"""
import sqlite3
import pandas as pd
from datetime import datetime
import json
import os

class Database:
    def __init__(self, db_path='data/electricity.db'):
        self.db_path = db_path
        # Créer le dossier si nécessaire
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.init_database()
    
    def get_connection(self):
        """Obtenir une connexion à la base de données"""
        return sqlite3.connect(self.db_path)
    
    def init_database(self):
        """Initialiser les tables de la base de données"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Table des mesures de consommation
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                datetime TEXT NOT NULL,
                consumption_kwh REAL NOT NULL,
                source_file TEXT,
                imported_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(datetime)
            )
        ''')
        
        # Index sur la date pour les requêtes rapides
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_datetime 
            ON measurements(datetime)
        ''')
        
        # Table des contrats
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS contracts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                has_hphc INTEGER NOT NULL,
                price_normal REAL,
                price_hp REAL,
                price_hc REAL,
                subscription_price REAL,
                hc_periods TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Table des uploads (historique)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS uploads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                rows_imported INTEGER,
                upload_date TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def insert_measurements(self, df, source_file='unknown'):
        """Insérer des mesures depuis un DataFrame"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        inserted = 0
        skipped = 0
        
        for _, row in df.iterrows():
            try:
                cursor.execute('''
                    INSERT OR IGNORE INTO measurements 
                    (datetime, consumption_kwh, source_file)
                    VALUES (?, ?, ?)
                ''', (
                    row['datetime'].isoformat(),
                    float(row['consumption_kwh']),
                    source_file
                ))
                if cursor.rowcount > 0:
                    inserted += 1
                else:
                    skipped += 1
            except Exception as e:
                print(f"Erreur insertion: {e}")
                skipped += 1
        
        conn.commit()
        conn.close()
        
        return inserted, skipped
    
    def get_measurements(self, start_date=None, end_date=None):
        """Récupérer les mesures avec filtres optionnels"""
        conn = self.get_connection()
        
        query = "SELECT datetime, consumption_kwh FROM measurements WHERE 1=1"
        params = []
        
        if start_date:
            query += " AND datetime >= ?"
            params.append(start_date.isoformat() if hasattr(start_date, 'isoformat') else start_date)
        
        if end_date:
            query += " AND datetime <= ?"
            params.append(end_date.isoformat() if hasattr(end_date, 'isoformat') else end_date)
        
        query += " ORDER BY datetime"
        
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        
        if len(df) > 0:
            df['datetime'] = pd.to_datetime(df['datetime'])
        
        return df
    
    def get_measurements_by_period(self, year=None, month=None, day=None):
        """Récupérer les mesures pour une période spécifique"""
        conn = self.get_connection()
        
        query = "SELECT datetime, consumption_kwh FROM measurements WHERE 1=1"
        params = []
        
        if year:
            query += " AND strftime('%Y', datetime) = ?"
            params.append(str(year))
        
        if month:
            query += " AND strftime('%m', datetime) = ?"
            params.append(f"{month:02d}")
        
        if day:
            query += " AND strftime('%d', datetime) = ?"
            params.append(f"{day:02d}")
        
        query += " ORDER BY datetime"
        
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        
        if len(df) > 0:
            df['datetime'] = pd.to_datetime(df['datetime'])
        
        return df
    
    def get_date_range(self):
        """Obtenir la plage de dates disponible"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                MIN(datetime) as min_date,
                MAX(datetime) as max_date,
                COUNT(*) as total_count
            FROM measurements
        ''')
        
        result = cursor.fetchone()
        conn.close()
        
        if result and result[0]:
            return {
                'min_date': result[0],
                'max_date': result[1],
                'total_count': result[2]
            }
        return None
    
    def save_contracts(self, contracts):
        """Sauvegarder les contrats dans la base"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Supprimer les anciens contrats
        cursor.execute('DELETE FROM contracts')
        
        # Insérer les nouveaux
        for contract in contracts:
            cursor.execute('''
                INSERT INTO contracts 
                (provider, start_date, end_date, has_hphc, 
                 price_normal, price_hp, price_hc, subscription_price, hc_periods)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                contract['provider'],
                contract['start_date'],
                contract['end_date'],
                1 if contract['has_hphc'] else 0,
                contract.get('price_normal', 0),
                contract.get('price_hp', 0),
                contract.get('price_hc', 0),
                contract.get('subscription_price', 0),
                json.dumps(contract.get('hc_periods', []))
            ))
        
        conn.commit()
        conn.close()
    
    def load_contracts(self):
        """Charger les contrats depuis la base"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM contracts ORDER BY start_date')
        rows = cursor.fetchall()
        conn.close()
        
        contracts = []
        for row in rows:
            contracts.append({
                'provider': row[1],
                'start_date': row[2],
                'end_date': row[3],
                'has_hphc': bool(row[4]),
                'price_normal': row[5],
                'price_hp': row[6],
                'price_hc': row[7],
                'subscription_price': row[8],
                'hc_periods': json.loads(row[9]) if row[9] else []
            })
        
        return contracts
    
    def log_upload(self, filename, rows_imported):
        """Enregistrer un upload"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO uploads (filename, rows_imported)
            VALUES (?, ?)
        ''', (filename, rows_imported))
        
        conn.commit()
        conn.close()
    
    def get_stats_summary(self):
        """Obtenir un résumé des statistiques avec coût total"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                COUNT(*) as total_measurements,
                MIN(datetime) as first_date,
                MAX(datetime) as last_date,
                SUM(consumption_kwh) as total_kwh,
                AVG(consumption_kwh) as avg_kwh
            FROM measurements
        ''')
        result = cursor.fetchone()
        
        # Calcul du coût total
        cursor.execute('SELECT * FROM contracts ORDER BY start_date')
        contracts = cursor.fetchall()
        
        # Récupérer toutes les mesures pour calculer le coût
        df = pd.read_sql_query('SELECT datetime, consumption_kwh FROM measurements', conn)
        conn.close()
        total_cost = 0.0
        if len(df) > 0 and contracts:
            df['datetime'] = pd.to_datetime(df['datetime'])
            # Préparer les contrats
            contract_list = []
            for row in contracts:
                contract_list.append({
                    'provider': row[1],
                    'start_date': row[2],
                    'end_date': row[3],
                    'has_hphc': bool(row[4]),
                    'price_normal': row[5],
                    'price_hp': row[6],
                    'price_hc': row[7],
                    'subscription_price': row[8],
                    'hc_periods': json.loads(row[9]) if row[9] else []
                })
            # Fonction pour trouver le contrat applicable à une date
            def get_contract_for_date(dt):
                for c in contract_list:
                    if c['start_date'] <= dt.strftime('%Y-%m-%d') <= c['end_date']:
                        return c
                return contract_list[-1] if contract_list else None
            # Fonction de calcul du prix pour une ligne
            def calculate_price(row):
                contract = get_contract_for_date(row['datetime'])
                if not contract:
                    return 0.0
                if contract['has_hphc']:
                    # HP/HC non géré ici, on prend HP par défaut
                    return row['consumption_kwh'] * (contract['price_hp'] or 0)
                else:
                    return row['consumption_kwh'] * (contract['price_normal'] or 0)
            df['price_euro'] = df.apply(calculate_price, axis=1)
            total_cost = df['price_euro'].sum()
        if result and result[0]:
            return {
                'total_measurements': result[0],
                'first_date': result[1],
                'last_date': result[2],
                'total_kwh': round(result[3], 2) if result[3] else 0,
                'avg_kwh': round(result[4], 4) if result[4] else 0,
                'total_cost_euro': round(total_cost, 2)
            }
        return None
    
    def get_missing_date_ranges(self, start_date, end_date):
        """
        Identifier les plages de dates manquantes dans la base
        Retourne une liste de tuples (start, end) représentant les périodes sans données
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Récupérer toutes les heures présentes dans la période
        cursor.execute('''
            SELECT datetime 
            FROM measurements 
            WHERE datetime >= ? AND datetime <= ?
            ORDER BY datetime
        ''', (start_date.isoformat(), end_date.isoformat()))
        
        existing_dates = [datetime.fromisoformat(row[0]) for row in cursor.fetchall()]
        conn.close()
        
        if not existing_dates:
            # Aucune donnée, toute la période est manquante
            return [(start_date, end_date)]
        
        missing_ranges = []
        current_date = start_date
        
        # Générer toutes les heures attendues (Enedis fournit des données horaires)
        from datetime import timedelta
        expected_dates = []
        temp_date = start_date
        while temp_date <= end_date:
            expected_dates.append(temp_date)
            temp_date += timedelta(hours=1)
        
        # Trouver les trous
        existing_set = set(existing_dates)
        missing_dates = [d for d in expected_dates if d not in existing_set]
        
        if not missing_dates:
            return []
        
        # Grouper les dates manquantes en plages continues
        range_start = missing_dates[0]
        range_end = missing_dates[0]
        
        for i in range(1, len(missing_dates)):
            if missing_dates[i] - missing_dates[i-1] == timedelta(hours=1):
                range_end = missing_dates[i]
            else:
                missing_ranges.append((range_start, range_end))
                range_start = missing_dates[i]
                range_end = missing_dates[i]
        
        # Ajouter la dernière plage
        missing_ranges.append((range_start, range_end))
        
        return missing_ranges

