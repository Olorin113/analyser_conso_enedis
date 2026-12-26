"""
Client Linky - appels directs à l'API Enedis (pas de Node.js requis)
"""
import requests
import json
import os
import time
import threading
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd


class LinkyAPI:

    TOKENS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'linky_tokens.json')
    BASE_URL = 'https://conso.boris.sh'

    # Rate limiting: 5 appels max par seconde (fenêtre glissante)
    _rate_limit_lock = threading.Lock()
    _call_timestamps = []
    MAX_CALLS_PER_SECOND = 5

    def __init__(self, token=None, prm=None):
        self.token = token
        self.prm = prm

    @classmethod
    def _wait_for_rate_limit(cls):
        with cls._rate_limit_lock:
            now = time.time()
            cls._call_timestamps = [ts for ts in cls._call_timestamps if now - ts < 1.0]

            if len(cls._call_timestamps) >= cls.MAX_CALLS_PER_SECOND:
                oldest_in_window = cls._call_timestamps[0]
                wait_time = 1.0 - (now - oldest_in_window)
                if wait_time > 0:
                    print(f"[Rate limit] {cls.MAX_CALLS_PER_SECOND} appels/s atteints, attente {wait_time:.2f}s...")
                    time.sleep(wait_time)
                    now = time.time()
                    cls._call_timestamps = [ts for ts in cls._call_timestamps if now - ts < 1.0]

            cls._call_timestamps.append(now)

    @classmethod
    def save_tokens(cls, prm, token):
        try:
            data = {
                'prm': prm,
                'token': token,
                'saved_at': datetime.now().isoformat()
            }
            os.makedirs(os.path.dirname(os.path.abspath(cls.TOKENS_FILE)), exist_ok=True)
            with open(cls.TOKENS_FILE, 'w') as f:
                json.dump(data, f)
            print(f"[Linky] Token sauvegardé pour PRM {prm}")
            return True
        except Exception as e:
            print(f"[Linky] Erreur sauvegarde token: {e}")
            return False

    @classmethod
    def load_tokens(cls):
        try:
            if os.path.exists(cls.TOKENS_FILE):
                with open(cls.TOKENS_FILE, 'r') as f:
                    return json.load(f)
        except Exception as e:
            print(f"[Linky] Erreur chargement token: {e}")
        return None

    @classmethod
    def clear_tokens(cls):
        try:
            if os.path.exists(cls.TOKENS_FILE):
                os.remove(cls.TOKENS_FILE)
            print("[Linky] Token supprimé")
            return True
        except Exception as e:
            print(f"[Linky] Erreur suppression token: {e}")
            return False

    @classmethod
    def has_tokens(cls):
        tokens = cls.load_tokens()
        return tokens is not None and 'token' in tokens

    def _call_api(self, endpoint, start, end, use_rate_limit=True):
        """Appel au proxy conso.boris.sh avec le token Bearer (API Mesure synchrone V2 depuis la migration du 26/11/2026)"""
        if use_rate_limit:
            self._wait_for_rate_limit()

        url = f"{self.BASE_URL}{endpoint}"
        params = {
            'pointId': self.prm,
            'dateDebut': start,
            'dateFin': end,
        }
        headers = {
            'Authorization': f'Bearer {self.token}',
            'Accept': 'application/json'
        }

        print(f"[Linky API] GET {endpoint} {start} -> {end}")

        try:
            response = requests.get(url, params=params, headers=headers, timeout=30)
        except requests.exceptions.Timeout:
            raise Exception("Timeout: conso.boris.sh met trop de temps à répondre")
        except requests.exceptions.ConnectionError:
            raise Exception("Impossible de joindre conso.boris.sh")

        if response.status_code == 401:
            raise Exception("Token invalide ou expiré (401)")
        if response.status_code == 403:
            raise Exception("Accès refusé (403) - vérifiez le PRM et les droits du token")
        if response.status_code == 404:
            raise Exception(f"Erreur API: HTTP 404 - {response.text[:200]}")
        if response.status_code == 429:
            raise Exception("Trop de requêtes (429) - rate limit atteint")
        if response.status_code != 200:
            raise Exception(f"Erreur API: HTTP {response.status_code} - {response.text[:200]}")

        data = response.json()

        # API Mesure synchrone V2: {"grandeur": [{"points": [{"v": ..., "d": ...}, ...]}]}
        grandeurs = data.get('grandeur')
        if grandeurs:
            points = grandeurs[0].get('points', [])
            interval_reading = [{'date': p['d'], 'value': p['v']} for p in points]
            return {'interval_reading': interval_reading}

        # Ancien format conso.boris.sh (avant migration), conservé par sécurité
        if 'meter_reading' in data and 'interval_reading' in data['meter_reading']:
            return {'interval_reading': data['meter_reading']['interval_reading']}
        if 'interval_reading' in data:
            return data

        return None

    # ============== Méthodes principales ==============
    # Endpoints migrés vers l'API Mesure synchrone V2 d'Enedis (migration du 26/11/2026)
    # https://conso.boris.sh/migration-2026

    def get_daily_consumption(self, start, end):
        return self._call_api('/api/consommation_quotidienne', start, end)

    def get_load_curve(self, start, end):
        return self._call_api('/api/courbe_de_charge_consommation', start, end)

    def get_max_power(self, start, end):
        return self._call_api('/api/puissance_conso_max_quotidienne', start, end)

    def get_daily_production(self, start, end):
        return self._call_api('/api/production_quotidienne', start, end)

    def get_production_load_curve(self, start, end):
        return self._call_api('/api/courbe_de_charge_production', start, end)

    # ============== Méthodes utilitaires ==============

    def get_consumption_for_period(self, start_date, end_date, interval='30min', callback=None):
        """
        Récupérer la consommation pour une période donnée.
        Découpe automatiquement en chunks pour éviter les timeouts.

        Returns:
            Liste de dict {datetime, consumption_kwh}
        """
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')

        all_data = []
        chunk_days = 7 if interval == '30min' else 31
        chunk_size = timedelta(days=chunk_days)

        current = start
        chunk_num = 0
        total_chunks = ((end - start).days // chunk_days) + 1

        while current < end:
            chunk_end = min(current + chunk_size, end)
            chunk_num += 1

            if callback:
                callback(chunk_num, total_chunks)

            try:
                if interval == 'daily':
                    raw_data = self.get_daily_consumption(
                        current.strftime('%Y-%m-%d'),
                        chunk_end.strftime('%Y-%m-%d')
                    )
                else:
                    raw_data = self.get_load_curve(
                        current.strftime('%Y-%m-%d'),
                        chunk_end.strftime('%Y-%m-%d')
                    )

                if raw_data and 'interval_reading' in raw_data:
                    for d in raw_data['interval_reading']:
                        value = int(d['value'])
                        all_data.append({
                            'datetime': d['date'],
                            'consumption_kwh': value  # Wh brut
                        })

            except Exception as e:
                print(f"[Linky] Erreur chunk {current} -> {chunk_end}: {e}")

            current = chunk_end

        return all_data


class LinkyScheduler:
    """
    Planificateur pour récupération automatique des données
    - Scan 2 ans en arrière, semaine par semaine
    - Vérifie les données manquantes dans chaque semaine
    - Récupère uniquement ce qui manque
    """

    _scheduler_thread = None
    _stop_event = threading.Event()
    _db = None
    _last_api_call = 0

    _progress = {
        'running': False,
        'current_week': 0,
        'total_weeks': 0,
        'current_week_date': '',
        'weeks_with_missing': 0,
        'total_inserted': 0,
        'total_skipped': 0,
        'status': 'idle',
        'message': ''
    }

    @classmethod
    def get_progress(cls):
        return cls._progress.copy()

    @classmethod
    def start(cls, db_instance):
        if cls._scheduler_thread is not None and cls._scheduler_thread.is_alive():
            return
        cls._db = db_instance
        cls._stop_event.clear()
        cls._scheduler_thread = threading.Thread(target=cls._run_scheduler, daemon=True)
        cls._scheduler_thread.start()
        print("[Linky Scheduler] Démarré - Récupération automatique à 00:05 chaque nuit")

    @classmethod
    def stop(cls):
        cls._stop_event.set()
        if cls._scheduler_thread:
            cls._scheduler_thread.join(timeout=5)

    @classmethod
    def _run_scheduler(cls):
        while not cls._stop_event.is_set():
            now = datetime.now()
            next_run = now.replace(hour=0, minute=5, second=0, microsecond=0)
            if now >= next_run:
                next_run += timedelta(days=1)

            wait_seconds = (next_run - now).total_seconds()
            print(f"[Linky Scheduler] Prochaine exécution dans {wait_seconds/3600:.1f}h ({next_run})")

            while datetime.now() < next_run and not cls._stop_event.is_set():
                time.sleep(60)

            if cls._stop_event.is_set():
                break

            cls._fetch_missing_data_3years()

    @classmethod
    def _fetch_week_data(cls, api, week_start, week_end, week_num, year):
        try:
            raw_data = api.get_load_curve(
                week_start.strftime('%Y-%m-%d'),
                week_end.strftime('%Y-%m-%d')
            )

            if raw_data and 'interval_reading' in raw_data:
                data_list = []
                for reading in raw_data['interval_reading']:
                    value = int(reading['value'])
                    data_list.append({
                        'datetime': reading['date'],
                        'consumption_kwh': value  # Wh brut
                    })
                return {'success': True, 'data': data_list, 'week': f"S{week_num}/{year}"}

            return {'success': False, 'error': 'Pas de données', 'week': f"S{week_num}/{year}"}

        except Exception as e:
            error_str = str(e)
            is_critical = any(x in error_str.lower() for x in ['403', '401', '429', 'cloudflare', 'blocked', 'forbidden', 'unauthorized'])
            return {'success': False, 'error': error_str, 'week': f"S{week_num}/{year}", 'critical': is_critical}

    @classmethod
    def _check_week_data(cls, start_date, end_date):
        conn = cls._db.get_connection()
        cursor = conn.cursor()

        missing = False
        current = start_date

        while current < end_date:
            day_start = current.strftime('%Y-%m-%d')
            day_end = (current + timedelta(days=1)).strftime('%Y-%m-%d')

            cursor.execute('''
                SELECT COUNT(*) FROM measurements
                WHERE datetime >= ? AND datetime < ?
            ''', (day_start, day_end))

            count = cursor.fetchone()[0]
            if count < 40:
                missing = True
                break

            current += timedelta(days=1)

        conn.close()
        return missing

    @classmethod
    def _insert_data_fast(cls, data_list):
        if not data_list:
            return 0, 0

        conn = cls._db.get_connection()
        cursor = conn.cursor()

        cursor.execute('PRAGMA synchronous = OFF')
        cursor.execute('PRAGMA journal_mode = MEMORY')
        cursor.execute('PRAGMA cache_size = 10000')

        batch_data = [(entry['datetime'], entry['consumption_kwh'], 'linky_api') for entry in data_list]

        cursor.execute('SELECT COUNT(*) FROM measurements')
        count_before = cursor.fetchone()[0]

        cursor.executemany('''
            INSERT OR IGNORE INTO measurements
            (datetime, consumption_kwh, source_file)
            VALUES (?, ?, ?)
        ''', batch_data)

        cursor.execute('SELECT COUNT(*) FROM measurements')
        count_after = cursor.fetchone()[0]

        inserted = count_after - count_before
        skipped = len(data_list) - inserted

        conn.commit()

        cursor.execute('PRAGMA synchronous = NORMAL')
        cursor.execute('PRAGMA journal_mode = DELETE')

        conn.close()
        return inserted, skipped

    @classmethod
    def _insert_data(cls, data_list):
        inserted, skipped = cls._insert_data_fast(data_list)
        if inserted > 0:
            cls._recalculate_tarifs_for_data(data_list)
        return inserted, skipped

    @classmethod
    def _recalculate_tarifs_for_data(cls, data_list):
        if not data_list:
            return

        dates = [entry['datetime'] for entry in data_list]
        min_date_str = min(dates)[:10]
        max_date_str = max(dates)[:10]
        min_month = min(dates)[:7]
        max_month = max(dates)[:7]

        print(f"[Linky] Recalcul tarifs: {min_date_str} -> {max_date_str}")

        conn = cls._db.get_connection()
        cursor = conn.cursor()

        contracts = cls._db.load_contracts()

        cursor.execute('''
            DELETE FROM tarif_heures
            WHERE date(datetime) >= ? AND date(datetime) <= ?
        ''', (min_date_str, max_date_str))

        cursor.execute('''
            DELETE FROM tarif_jour
            WHERE date >= ? AND date <= ?
        ''', (min_date_str, max_date_str))

        cursor.execute('''
            DELETE FROM tarif_mois
            WHERE year_month >= ? AND year_month <= ?
        ''', (min_month, max_month))

        cursor.execute('''
            SELECT datetime, consumption_kwh
            FROM measurements
            WHERE date(datetime) >= ? AND date(datetime) <= ?
            AND CAST(strftime('%M', datetime) AS INTEGER) = 0
            ORDER BY datetime
        ''', (min_date_str, max_date_str))

        all_measurements = cursor.fetchall()

        tarif_heures_data = []
        affected_dates = set()
        affected_months = set()

        for dt_iso, consumption_wh in all_measurements:
            dt = pd.to_datetime(dt_iso)
            contract = cls._db._get_contract_for_datetime(dt, contracts)
            if contract:
                consumption_kwh = float(consumption_wh) / 1000
                cost = cls._db._calculate_cost(dt, consumption_kwh, contract)
                subscription_monthly = contract.get('subscription_price', 0) or 0
                subscription_hourly = subscription_monthly / 730.0
                tarif_heures_data.append((dt_iso, consumption_kwh, cost, subscription_hourly, contract.get('id', 0)))
                affected_dates.add(dt_iso[:10])
                affected_months.add(dt_iso[:7])

        if tarif_heures_data:
            cursor.executemany('''
                INSERT OR REPLACE INTO tarif_heures (datetime, consumption_kwh, cost_euro, subscription_euro, contract_id)
                VALUES (?, ?, ?, ?, ?)
            ''', tarif_heures_data)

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
        conn.close()

        print(f"[Linky] Tarifs recalculés: {len(tarif_heures_data)} heures, {len(affected_dates)} jours, {len(affected_months)} mois")

    @classmethod
    def _fetch_missing_data_3years(cls):
        print(f"[Linky Scheduler] {datetime.now()} - Début scan 2 ans")

        cls._progress['running'] = True
        cls._progress['status'] = 'starting'
        cls._progress['message'] = 'Initialisation...'
        cls._progress['current_week'] = 0
        cls._progress['total_inserted'] = 0
        cls._progress['total_skipped'] = 0
        cls._progress['weeks_with_missing'] = 0

        tokens = LinkyAPI.load_tokens()
        if not tokens:
            print("[Linky Scheduler] Pas de token configuré, récupération annulée")
            cls._progress['running'] = False
            cls._progress['status'] = 'error'
            cls._progress['message'] = 'Pas de token configuré'
            return

        api = LinkyAPI(token=tokens['token'], prm=tokens.get('prm'))

        end_date = datetime.now() - timedelta(days=2)
        start_date = end_date - timedelta(days=2*365)

        total_weeks = ((end_date - start_date).days // 7) + 1
        cls._progress['total_weeks'] = total_weeks

        weeks_to_fetch = []
        current_week_start = start_date

        while current_week_start < end_date:
            week_end = min(current_week_start + timedelta(days=7), end_date)
            week_num = current_week_start.isocalendar()[1]
            year = current_week_start.year

            if cls._check_week_data(current_week_start, week_end):
                weeks_to_fetch.append({
                    'start': current_week_start,
                    'end': week_end,
                    'week_num': week_num,
                    'year': year
                })

            current_week_start = week_end

        print(f"[Scheduler] {len(weeks_to_fetch)} semaines avec données manquantes sur {total_weeks} semaines totales")

        total_inserted = 0
        total_skipped = 0
        weeks_processed = 0
        all_inserted_data = []

        cls._progress['status'] = 'running'
        cls._progress['weeks_with_missing'] = len(weeks_to_fetch)

        with ThreadPoolExecutor(max_workers=5) as executor:
            for i in range(0, len(weeks_to_fetch), 5):
                batch = weeks_to_fetch[i:i+5]
                futures = {}

                for week_info in batch:
                    future = executor.submit(
                        cls._fetch_week_data,
                        api,
                        week_info['start'],
                        week_info['end'],
                        week_info['week_num'],
                        week_info['year']
                    )
                    futures[future] = week_info

                for future in as_completed(futures):
                    week_info = futures[future]
                    weeks_processed += 1

                    cls._progress['current_week'] = weeks_processed
                    cls._progress['message'] = f"Semaine {weeks_processed}/{len(weeks_to_fetch)} - S{week_info['week_num']}/{week_info['year']}"

                    try:
                        result = future.result()
                        if result['success']:
                            ins, skip = cls._insert_data_fast(result['data'])
                            total_inserted += ins
                            total_skipped += skip
                            all_inserted_data.extend(result['data'])
                            cls._progress['total_inserted'] = total_inserted
                            cls._progress['total_skipped'] = total_skipped
                            print(f"[Scheduler] {result['week']}: {ins} insérées, {skip} déjà présentes")
                        else:
                            error_msg = result.get('error', 'Erreur inconnue')
                            print(f"[Scheduler] {result['week']}: Erreur - {error_msg}")

                            if result.get('critical', False):
                                cls._progress['running'] = False
                                cls._progress['status'] = 'error'
                                cls._progress['message'] = f"Erreur critique: {error_msg}"
                                cls._progress['error'] = error_msg
                                print(f"[Scheduler] ERREUR CRITIQUE: {error_msg} - Arrêt")
                                return
                    except Exception as e:
                        error_str = str(e)
                        print(f"[Scheduler] Erreur S{week_info['week_num']}/{week_info['year']}: {error_str}")

                        if any(x in error_str.lower() for x in ['403', '401', '429', 'cloudflare', 'blocked']):
                            cls._progress['running'] = False
                            cls._progress['status'] = 'error'
                            cls._progress['message'] = f"Erreur critique: {error_str}"
                            cls._progress['error'] = error_str
                            print(f"[Scheduler] ERREUR CRITIQUE: {error_str} - Arrêt")
                            return

                if i + 5 < len(weeks_to_fetch):
                    time.sleep(1)

        if total_inserted > 0 and all_inserted_data:
            cls._progress['status'] = 'calculating'
            cls._progress['message'] = f"Calcul des tarifs pour {total_inserted} mesures..."
            print(f"[Scheduler] Recalcul des tarifs pour {total_inserted} mesures...")
            cls._recalculate_tarifs_for_data(all_inserted_data)

        cls._progress['running'] = False
        cls._progress['status'] = 'completed'
        cls._progress['message'] = f"Terminé! {total_inserted} mesures insérées, {total_skipped} déjà présentes"

        print(f"[Linky Scheduler] Terminé!")
        print(f"  - Semaines analysées: {total_weeks}")
        print(f"  - Semaines avec données manquantes: {len(weeks_to_fetch)}")
        print(f"  - Mesures insérées: {total_inserted}")
        print(f"  - Mesures déjà présentes: {total_skipped}")

    @classmethod
    def fetch_now(cls, db_instance=None):
        if db_instance:
            cls._db = db_instance
        if cls._db is None:
            print("[Linky Scheduler] Erreur: pas de connexion à la base de données")
            return
        cls._fetch_missing_data_3years()
