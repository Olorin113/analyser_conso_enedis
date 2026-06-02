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
        
        # Table tarif_heures (agrégation horaire avec coût)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tarif_heures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                datetime TEXT NOT NULL,
                consumption_kwh REAL NOT NULL,
                cost_euro REAL NOT NULL,
                subscription_euro REAL DEFAULT 0,
                contract_id INTEGER,
                UNIQUE(datetime)
            )
        ''')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tarif_heures_datetime ON tarif_heures(datetime)')
        
        # Migration: ajouter subscription_euro si pas présent
        try:
            cursor.execute('ALTER TABLE tarif_heures ADD COLUMN subscription_euro REAL DEFAULT 0')
        except:
            pass
        
        # Table tarif_jour (agrégation journalière avec coût)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tarif_jour (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                consumption_kwh REAL NOT NULL,
                cost_euro REAL NOT NULL,
                subscription_euro REAL DEFAULT 0,
                UNIQUE(date)
            )
        ''')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tarif_jour_date ON tarif_jour(date)')
        
        try:
            cursor.execute('ALTER TABLE tarif_jour ADD COLUMN subscription_euro REAL DEFAULT 0')
        except:
            pass
        
        # Table tarif_mois (agrégation mensuelle avec coût)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tarif_mois (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                year_month TEXT NOT NULL,
                consumption_kwh REAL NOT NULL,
                cost_euro REAL NOT NULL,
                subscription_euro REAL DEFAULT 0,
                UNIQUE(year_month)
            )
        ''')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tarif_mois_year_month ON tarif_mois(year_month)')
        
        try:
            cursor.execute('ALTER TABLE tarif_mois ADD COLUMN subscription_euro REAL DEFAULT 0')
        except:
            pass

        # Migration: ajouter subscription_ref aux contrats pour comparaison tarifaire
        try:
            cursor.execute('ALTER TABLE contracts ADD COLUMN subscription_ref REAL DEFAULT 0')
        except:
            pass

        conn.commit()
        conn.close()
    
    def insert_measurements(self, df, source_file='unknown'):
        """Insérer des mesures depuis un DataFrame et recalculer les tarifs pour la plage - OPTIMISÉ"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Optimisations SQLite pour insertion en masse
        cursor.execute('PRAGMA synchronous = OFF')
        cursor.execute('PRAGMA journal_mode = MEMORY')
        cursor.execute('PRAGMA cache_size = 10000')
        
        # 1. Récupérer la plage de dates du CSV
        min_date = df['datetime'].min()
        max_date = df['datetime'].max()
        min_date_str = min_date.strftime('%Y-%m-%d')
        max_date_str = max_date.strftime('%Y-%m-%d')
        min_month = min_date.strftime('%Y-%m')
        max_month = max_date.strftime('%Y-%m')
        
        print(f"[INSERT] Plage CSV: {min_date_str} -> {max_date_str}")
        
        # 2. Préparer les données pour insertion en batch (optimisé - évite iterrows)
        # Utiliser strftime au lieu de isoformat() pour avoir le format avec espace (cohérent avec linky_api)
        measurements_data = [
            (dt.strftime('%Y-%m-%d %H:%M:%S'), float(val), source_file)
            for dt, val in zip(df['datetime'], df['consumption_kwh'])
        ]
        
        # 3. Insertion en batch avec INSERT OR IGNORE (évite les doublons)
        cursor.executemany('''
            INSERT OR IGNORE INTO measurements 
            (datetime, consumption_kwh, source_file)
            VALUES (?, ?, ?)
        ''', measurements_data)
        
        inserted = cursor.rowcount if cursor.rowcount > 0 else len(measurements_data)
        
        # 4. SUPPRIMER les tarifs existants dans la plage de dates du CSV
        print(f"[INSERT] Suppression des tarifs existants dans la plage...")
        cursor.execute('''
            DELETE FROM tarif_heures 
            WHERE date(datetime) >= ? AND date(datetime) <= ?
        ''', (min_date_str, max_date_str))
        deleted_heures = cursor.rowcount
        
        cursor.execute('''
            DELETE FROM tarif_jour 
            WHERE date >= ? AND date <= ?
        ''', (min_date_str, max_date_str))
        deleted_jour = cursor.rowcount
        
        cursor.execute('''
            DELETE FROM tarif_mois 
            WHERE year_month >= ? AND year_month <= ?
        ''', (min_month, max_month))
        deleted_mois = cursor.rowcount
        
        print(f"[INSERT] Supprimé: {deleted_heures} heures, {deleted_jour} jours, {deleted_mois} mois")
        
        # 5. Charger les contrats
        contracts = self.load_contracts()
        
        # 6. Récupérer les mesures à minute 00 uniquement (1 par heure)
        cursor.execute('''
            SELECT datetime, consumption_kwh 
            FROM measurements 
            WHERE date(datetime) >= ? AND date(datetime) <= ?
            AND CAST(strftime('%M', datetime) AS INTEGER) = 0
            ORDER BY datetime
        ''', (min_date_str, max_date_str))
        
        all_measurements = cursor.fetchall()
        print(f"[INSERT] Recalcul des tarifs pour {len(all_measurements)} mesures...")
        
        # 7. Calculer et insérer les tarifs heures en batch
        tarif_heures_data = []
        affected_dates = set()
        affected_months = set()
        
        for dt_iso, consumption_wh in all_measurements:
            dt = pd.to_datetime(dt_iso)
            contract = self._get_contract_for_datetime(dt, contracts)
            if contract:
                # Conversion Wh -> kWh pour le calcul du coût
                consumption_kwh = float(consumption_wh) / 1000
                cost = self._calculate_cost(dt, consumption_kwh, contract)
                
                # Abonnement horaire : mensuel / ~730 heures (moyenne par mois)
                subscription_monthly = contract.get('subscription_price', 0) or 0
                subscription_hourly = subscription_monthly / 730.0
                
                tarif_heures_data.append((dt_iso, consumption_kwh, cost, subscription_hourly, contract.get('id', 0)))
                affected_dates.add(dt_iso[:10])
                affected_months.add(dt_iso[:7])
        
        # Insertion batch tarif_heures
        if tarif_heures_data:
            cursor.executemany('''
                INSERT OR REPLACE INTO tarif_heures (datetime, consumption_kwh, cost_euro, subscription_euro, contract_id)
                VALUES (?, ?, ?, ?, ?)
            ''', tarif_heures_data)
        
        # 8. Recalculer les agrégations jour
        for date_str in affected_dates:
            cursor.execute('''
                SELECT COALESCE(SUM(consumption_kwh), 0), COALESCE(SUM(cost_euro), 0), COALESCE(SUM(subscription_euro), 0)
                FROM tarif_heures WHERE date(datetime) = ?
            ''', (date_str,))
            day_sum = cursor.fetchone()
            cursor.execute('''
                INSERT OR REPLACE INTO tarif_jour (date, consumption_kwh, cost_euro, subscription_euro)
                VALUES (?, ?, ?, ?)
            ''', (date_str, day_sum[0], day_sum[1], day_sum[2]))
        
        # 9. Recalculer les agrégations mois
        for year_month in affected_months:
            cursor.execute('''
                SELECT COALESCE(SUM(consumption_kwh), 0), COALESCE(SUM(cost_euro), 0), COALESCE(SUM(subscription_euro), 0)
                FROM tarif_jour WHERE strftime('%Y-%m', date) = ?
            ''', (year_month,))
            month_sum = cursor.fetchone()
            cursor.execute('''
                INSERT OR REPLACE INTO tarif_mois (year_month, consumption_kwh, cost_euro, subscription_euro)
                VALUES (?, ?, ?, ?)
            ''', (year_month, month_sum[0], month_sum[1], month_sum[2]))
        
        conn.commit()
        
        # Remettre les paramètres par défaut
        cursor.execute('PRAGMA synchronous = NORMAL')
        cursor.execute('PRAGMA journal_mode = DELETE')
        
        conn.close()
        
        skipped = len(measurements_data) - inserted
        print(f"[INSERT] Terminé: {inserted} insérées, {skipped} doublons ignorés")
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
        """Obtenir la plage de dates disponible - OPTIMISÉ avec tables tarif"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                MIN(datetime) as min_date,
                MAX(datetime) as max_date,
                COUNT(*) as total_count
            FROM tarif_heures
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
        """Sauvegarder les contrats dans la base et retourner les périodes modifiées"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Récupérer les anciens contrats pour comparaison
        cursor.execute('SELECT * FROM contracts ORDER BY start_date')
        old_contracts_rows = cursor.fetchall()
        
        old_contracts = []
        for row in old_contracts_rows:
            old_contracts.append({
                'id': row[0],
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
        
        # Détecter les périodes modifiées
        changed_periods = self._detect_contract_changes(old_contracts, contracts)
        
        # Supprimer les anciens contrats
        cursor.execute('DELETE FROM contracts')
        
        # Insérer les nouveaux
        for contract in contracts:
            cursor.execute('''
                INSERT INTO contracts
                (provider, start_date, end_date, has_hphc,
                 price_normal, price_hp, price_hc, subscription_price, hc_periods, subscription_ref)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                contract['provider'],
                contract['start_date'],
                contract['end_date'],
                1 if contract['has_hphc'] else 0,
                contract.get('price_normal', 0),
                contract.get('price_hp', 0),
                contract.get('price_hc', 0),
                contract.get('subscription_price', 0),
                json.dumps(contract.get('hc_periods', [])),
                contract.get('subscription_ref', 0),
            ))
        
        conn.commit()
        conn.close()
        
        return changed_periods
    
    def _detect_contract_changes(self, old_contracts, new_contracts):
        """Détecter les périodes de contrats qui ont changé (prix, dates, tarification)"""
        changed_periods = []
        
        # Créer signature SANS le nom du provider (on s'en fout du nom)
        def contract_signature(c):
            return (
                c['start_date'], c['end_date'],
                c['has_hphc'], 
                c.get('price_normal'), 
                c.get('price_hp'),
                c.get('price_hc'), 
                c.get('subscription_price'),
                json.dumps(sorted(c.get('hc_periods', []), key=lambda p: (p.get('start', ''), p.get('end', ''))))  # Trier par start puis end
            )
        
        # Mapper par période (start_date, end_date) pour comparer
        old_by_period = {(c['start_date'], c['end_date']): contract_signature(c) for c in old_contracts}
        new_by_period = {(c['start_date'], c['end_date']): contract_signature(c) for c in new_contracts}
        
        # Vérifier les contrats nouveaux ou modifiés
        for period, sig in new_by_period.items():
            if period not in old_by_period or old_by_period[period] != sig:
                # Nouveau contrat ou contrat modifié
                changed_periods.append(period)
        
        # Vérifier les contrats supprimés
        for period in old_by_period:
            if period not in new_by_period:
                # Contrat supprimé
                changed_periods.append(period)
        
        return changed_periods
    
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
                'hc_periods': json.loads(row[9]) if row[9] else [],
                'subscription_ref': row[11] if len(row) > 11 else 0,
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
        """Obtenir un résumé des statistiques avec coût total - OPTIMISÉ avec tables tarif"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Utiliser tarif_heures qui contient déjà les coûts calculés
        cursor.execute('''
            SELECT 
                COUNT(*) as total_measurements,
                MIN(datetime) as first_date,
                MAX(datetime) as last_date,
                SUM(consumption_kwh) as total_kwh,
                AVG(consumption_kwh) as avg_kwh,
                SUM(cost_euro) as total_cost
            FROM tarif_heures
        ''')
        result = cursor.fetchone()
        conn.close()
        
        if result and result[0]:
            return {
                'total_measurements': result[0],
                'first_date': result[1],
                'last_date': result[2],
                'total_kwh': round(result[3], 2) if result[3] else 0,
                'avg_kwh': round(result[4], 4) if result[4] else 0,
                'total_cost_euro': round(result[5], 2) if result[5] else 0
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


    def _get_contract_for_datetime(self, dt, contracts):
        """Trouver le contrat applicable à une date/heure donnée"""
        dt_str = dt.strftime('%Y-%m-%d') if hasattr(dt, 'strftime') else dt[:10]
        for contract in contracts:
            if contract['start_date'] <= dt_str <= contract['end_date']:
                return contract
        return None
    
    def get_comparison_stats(self, granularity='month'):
        """Stats comparaison tarif effectif vs tarif de référence, tous contrats confondus"""
        contracts = self.load_contracts()
        if not contracts:
            return []

        conn = self.get_connection()
        cursor = conn.cursor()

        period_stats = {}

        for contract in contracts:
            has_hphc = contract.get('has_hphc', False)
            price_normal = contract.get('price_normal') or 0
            price_hp = contract.get('price_hp') or 0
            price_hc = contract.get('price_hc') or 0
            subscription_price = contract.get('subscription_price') or 0
            subscription_ref = contract.get('subscription_ref') or 0

            cursor.execute('''
                SELECT datetime, consumption_kwh
                FROM measurements
                WHERE date(datetime) >= ? AND date(datetime) <= ?
                AND CAST(strftime('%M', datetime) AS INTEGER) = 0
                ORDER BY datetime
            ''', (contract['start_date'], contract['end_date']))

            for dt_str, consumption_wh in cursor.fetchall():
                dt = datetime.fromisoformat(dt_str)
                consumption_kwh = float(consumption_wh) / 1000
                period = dt_str[:4] if granularity == 'year' else dt_str[:7]

                if period not in period_stats:
                    period_stats[period] = {
                        'period': period,
                        'contract_type': 'hphc' if has_hphc else 'base',
                        'consumption_hp_kwh': 0.0,
                        'consumption_hc_kwh': 0.0,
                        'total_kwh': 0.0,
                        'cost_actual_conso': 0.0,
                        'cost_ref_conso': 0.0,
                        'abo_actual_euro': 0.0,
                        'abo_ref_euro': 0.0,
                    }

                period_stats[period]['total_kwh'] += consumption_kwh
                is_hc = self._is_hc(dt, contract)

                if has_hphc:
                    # Tarif effectif = HC/HP
                    if is_hc:
                        period_stats[period]['consumption_hc_kwh'] += consumption_kwh
                        period_stats[period]['cost_actual_conso'] += consumption_kwh * price_hc
                    else:
                        period_stats[period]['consumption_hp_kwh'] += consumption_kwh
                        period_stats[period]['cost_actual_conso'] += consumption_kwh * price_hp
                    # Référence = tarif base
                    period_stats[period]['cost_ref_conso'] += consumption_kwh * price_normal
                else:
                    # Tarif effectif = base
                    period_stats[period]['cost_actual_conso'] += consumption_kwh * price_normal
                    # Référence = HC/HP (hc_periods stockés dans le contrat comme référence)
                    if is_hc:
                        period_stats[period]['consumption_hc_kwh'] += consumption_kwh
                        period_stats[period]['cost_ref_conso'] += consumption_kwh * price_hc
                    else:
                        period_stats[period]['consumption_hp_kwh'] += consumption_kwh
                        period_stats[period]['cost_ref_conso'] += consumption_kwh * price_hp

                period_stats[period]['abo_actual_euro'] += subscription_price / 730.0
                period_stats[period]['abo_ref_euro'] += subscription_ref / 730.0

        conn.close()

        result = sorted(period_stats.values(), key=lambda x: x['period'])
        for row in result:
            total_kwh = row['total_kwh']
            row['total_kwh'] = round(total_kwh, 2)
            row['consumption_hp_kwh'] = round(row['consumption_hp_kwh'], 2)
            row['consumption_hc_kwh'] = round(row['consumption_hc_kwh'], 2)
            row['pct_hc'] = round(row['consumption_hc_kwh'] / total_kwh * 100, 1) if total_kwh > 0 else 0
            row['abo_actual_euro'] = round(row['abo_actual_euro'], 2)
            row['abo_ref_euro'] = round(row['abo_ref_euro'], 2)
            row['cost_actual_euro'] = round(row['cost_actual_conso'] + row['abo_actual_euro'], 2)
            row['cost_ref_euro'] = round(row['cost_ref_conso'] + row['abo_ref_euro'], 2)
            row['economy_euro'] = round(row['cost_ref_euro'] - row['cost_actual_euro'], 2)
            del row['cost_actual_conso']
            del row['cost_ref_conso']

        return result

    def _is_hc(self, dt, contract):
        """Retourne True si l'heure dt est en heure creuse pour ce contrat HC/HP"""
        current_time = dt.time() if hasattr(dt, 'time') else datetime.fromisoformat(dt).time()
        for period in contract.get('hc_periods', []):
            start = datetime.strptime(period['start'], '%H:%M').time()
            end = datetime.strptime(period['end'], '%H:%M').time()
            if start < end:
                if start <= current_time < end:
                    return True
            else:
                # période traversant minuit (ex: 22:00-06:00)
                if current_time >= start or current_time < end:
                    return True
        return False

    def _calculate_cost(self, dt, consumption_kwh, contract):
        """Calculer le coût pour une mesure avec un contrat"""
        if not contract:
            return 0.0

        if contract['has_hphc']:
            price = contract['price_hc'] if self._is_hc(dt, contract) else contract['price_hp']
        else:
            price = contract['price_normal']

        return consumption_kwh * (price or 0.0)

    def get_hphc_stats(self, granularity='month'):
        """Calculer les statistiques HC/HP à la volée depuis measurements + contracts"""
        contracts = self.load_contracts()
        hphc_contracts = [c for c in contracts if c.get('has_hphc')]

        if not hphc_contracts:
            return []

        conn = self.get_connection()
        cursor = conn.cursor()

        period_stats = {}

        for contract in hphc_contracts:
            price_hp = contract.get('price_hp') or 0
            price_hc = contract.get('price_hc') or 0

            cursor.execute('''
                SELECT datetime, consumption_kwh
                FROM measurements
                WHERE date(datetime) >= ? AND date(datetime) <= ?
                AND CAST(strftime('%M', datetime) AS INTEGER) = 0
                ORDER BY datetime
            ''', (contract['start_date'], contract['end_date']))

            for dt_str, consumption_wh in cursor.fetchall():
                dt = datetime.fromisoformat(dt_str)
                consumption_kwh = float(consumption_wh) / 1000

                period = dt_str[:4] if granularity == 'year' else dt_str[:7]

                if period not in period_stats:
                    period_stats[period] = {
                        'period': period,
                        'consumption_hp_kwh': 0.0,
                        'consumption_hc_kwh': 0.0,
                        'cost_hp_euro': 0.0,
                        'cost_hc_euro': 0.0,
                    }

                if self._is_hc(dt, contract):
                    period_stats[period]['consumption_hc_kwh'] += consumption_kwh
                    period_stats[period]['cost_hc_euro'] += consumption_kwh * price_hc
                else:
                    period_stats[period]['consumption_hp_kwh'] += consumption_kwh
                    period_stats[period]['cost_hp_euro'] += consumption_kwh * price_hp

        conn.close()

        result = sorted(period_stats.values(), key=lambda x: x['period'])
        for row in result:
            total_kwh = row['consumption_hp_kwh'] + row['consumption_hc_kwh']
            row['total_kwh'] = round(total_kwh, 2)
            row['total_cost_euro'] = round(row['cost_hp_euro'] + row['cost_hc_euro'], 2)
            row['pct_hc'] = round(row['consumption_hc_kwh'] / total_kwh * 100, 1) if total_kwh > 0 else 0
            row['consumption_hp_kwh'] = round(row['consumption_hp_kwh'], 2)
            row['consumption_hc_kwh'] = round(row['consumption_hc_kwh'], 2)
            row['cost_hp_euro'] = round(row['cost_hp_euro'], 2)
            row['cost_hc_euro'] = round(row['cost_hc_euro'], 2)

        return result
    
    def _update_tarifs_for_measurement(self, cursor, dt, consumption_kwh, contracts):
        """Mettre à jour les tables de tarifs pour une mesure"""
        contract = self._get_contract_for_datetime(dt, contracts)
        if not contract:
            return
        
        cost = self._calculate_cost(dt, consumption_kwh, contract)
        dt_iso = dt.isoformat() if hasattr(dt, 'isoformat') else dt
        date_str = dt_iso[:10]
        year_month = dt_iso[:7]
        
        # Abonnement horaire : mensuel / ~730 heures (moyenne par mois)
        subscription_monthly = contract.get('subscription_price', 0) or 0
        subscription_hourly = subscription_monthly / 730.0
        
        # Tarif heures
        cursor.execute('''
            INSERT OR REPLACE INTO tarif_heures (datetime, consumption_kwh, cost_euro, subscription_euro, contract_id)
            VALUES (?, ?, ?, ?, ?)
        ''', (dt_iso, consumption_kwh, cost, subscription_hourly, contract.get('id', 0)))
        
        # Tarif jour - agrégation
        cursor.execute('''
            SELECT COALESCE(SUM(consumption_kwh), 0), COALESCE(SUM(cost_euro), 0), COALESCE(SUM(subscription_euro), 0)
            FROM tarif_heures
            WHERE date(datetime) = ?
        ''', (date_str,))
        day_sum = cursor.fetchone()
        cursor.execute('''
            INSERT OR REPLACE INTO tarif_jour (date, consumption_kwh, cost_euro, subscription_euro)
            VALUES (?, ?, ?, ?)
        ''', (date_str, day_sum[0], day_sum[1], day_sum[2]))
        
        # Tarif mois - agrégation
        cursor.execute('''
            SELECT COALESCE(SUM(consumption_kwh), 0), COALESCE(SUM(cost_euro), 0), COALESCE(SUM(subscription_euro), 0)
            FROM tarif_jour
            WHERE strftime('%Y-%m', date) = ?
        ''', (year_month,))
        month_sum = cursor.fetchone()
        cursor.execute('''
            INSERT OR REPLACE INTO tarif_mois (year_month, consumption_kwh, cost_euro, subscription_euro)
            VALUES (?, ?, ?, ?)
        ''', (year_month, month_sum[0], month_sum[1], month_sum[2]))
    
    def recalculate_all_tarifs(self, changed_periods=None):
        """Recalculer les tarifs pour les périodes modifiées uniquement"""
        # Charger les contrats AVANT d'ouvrir la connexion pour éviter le lock
        contracts = self.load_contracts()
        if not contracts:
            yield (0, 0)
            return
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Si aucune période spécifiée, tout recalculer
        if not changed_periods:
            cursor.execute('DELETE FROM tarif_heures')
            cursor.execute('DELETE FROM tarif_jour')
            cursor.execute('DELETE FROM tarif_mois')
            
            # Récupérer UNIQUEMENT les mesures à minute 00
            cursor.execute('''
                SELECT datetime, consumption_kwh 
                FROM measurements 
                WHERE CAST(strftime('%M', datetime) AS INTEGER) = 0
                ORDER BY datetime
            ''')
            measurements = cursor.fetchall()
        else:
            # Supprimer uniquement les tarifs des périodes modifiées
            for start_date, end_date in changed_periods:
                cursor.execute('DELETE FROM tarif_heures WHERE date(datetime) BETWEEN ? AND ?', (start_date, end_date))
                cursor.execute('DELETE FROM tarif_jour WHERE date BETWEEN ? AND ?', (start_date, end_date))
                # Pour tarif_mois, extraire année-mois
                start_ym = start_date[:7]
                end_ym = end_date[:7]
                cursor.execute('DELETE FROM tarif_mois WHERE year_month BETWEEN ? AND ?', (start_ym, end_ym))
            
            # Récupérer seulement les mesures des périodes modifiées (minute 00 uniquement)
            measurements = []
            for start_date, end_date in changed_periods:
                cursor.execute('''
                    SELECT datetime, consumption_kwh 
                    FROM measurements 
                    WHERE date(datetime) BETWEEN ? AND ?
                    AND CAST(strftime('%M', datetime) AS INTEGER) = 0
                    ORDER BY datetime
                ''', (start_date, end_date))
                measurements.extend(cursor.fetchall())
        
        total = len(measurements)
        if total == 0:
            conn.close()
            yield (0, 0)
            return
        
        for i, (dt_str, consumption_wh) in enumerate(measurements):
            # Ignorer les valeurs nulles ou vides
            if consumption_wh is None or consumption_wh == '':
                continue
            dt = datetime.fromisoformat(dt_str)
            # Conversion Wh -> kWh
            consumption_kwh = float(consumption_wh) / 1000
            self._update_tarifs_for_measurement(cursor, dt, consumption_kwh, contracts)
            
            # Yield progress every 100 rows
            if (i + 1) % 100 == 0:
                conn.commit()
                yield (i + 1, total)
        
        conn.commit()
        conn.close()
        yield (total, total)


