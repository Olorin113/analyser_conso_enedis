"""
Client Linky utilisant le package npm 'linky' de @bokub
Appelle la CLI linky via subprocess
"""
import subprocess
import json
import os
import time
import threading
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd


class LinkyAPI:
    """
    Client pour l'API Linky via le package npm 'linky'
    Utilise la CLI installée globalement dans Docker
    """
    
    TOKENS_FILE = "/tmp/linky_tokens.json"
    
    # Rate limiting: 5 appels max par seconde (fenêtre glissante)
    _rate_limit_lock = threading.Lock()
    _call_timestamps = []  # Liste des timestamps des derniers appels
    MAX_CALLS_PER_SECOND = 5
    
    def __init__(self, token=None, prm=None):
        """
        Initialiser le client
        
        Args:
            token: Token d'authentification (depuis conso.boris.sh)
            prm: Numéro PRM optionnel
        """
        self.token = token
        self.prm = prm
    
    @classmethod
    def _wait_for_rate_limit(cls):
        """
        Attendre si nécessaire pour respecter le rate limit (5 appels/seconde max)
        Utilise un système de fenêtre glissante pour permettre la parallélisation
        """
        with cls._rate_limit_lock:
            now = time.time()
            
            # Nettoyer les appels de plus d'1 seconde
            cls._call_timestamps = [ts for ts in cls._call_timestamps if now - ts < 1.0]
            
            # Si on a déjà 5 appels dans la dernière seconde, attendre
            if len(cls._call_timestamps) >= cls.MAX_CALLS_PER_SECOND:
                # Calculer combien de temps attendre
                oldest_in_window = cls._call_timestamps[0]
                wait_time = 1.0 - (now - oldest_in_window)
                
                if wait_time > 0:
                    print(f"[Rate limit] {cls.MAX_CALLS_PER_SECOND} appels/s atteints, attente {wait_time:.2f}s...")
                    time.sleep(wait_time)
                    now = time.time()
                    # Re-nettoyer après le sleep
                    cls._call_timestamps = [ts for ts in cls._call_timestamps if now - ts < 1.0]
            
            # Enregistrer cet appel
            cls._call_timestamps.append(now)
    
    @classmethod
    def save_tokens(cls, prm, token):
        """Sauvegarder le token dans un fichier"""
        try:
            data = {
                'prm': prm,
                'token': token,
                'saved_at': datetime.now().isoformat()
            }
            with open(cls.TOKENS_FILE, 'w') as f:
                json.dump(data, f)
            
            # Aussi configurer linky CLI avec le token
            cls._run_linky_command(['auth', '--token', token], use_rate_limit=False)
            
            print(f"[Linky] Token sauvegardé pour PRM {prm}")
            return True
        except Exception as e:
            print(f"[Linky] Erreur sauvegarde token: {e}")
            return False
    
    @classmethod
    def load_tokens(cls):
        """Charger le token depuis le fichier"""
        try:
            if os.path.exists(cls.TOKENS_FILE):
                with open(cls.TOKENS_FILE, 'r') as f:
                    return json.load(f)
        except Exception as e:
            print(f"[Linky] Erreur chargement token: {e}")
        return None
    
    @classmethod
    def clear_tokens(cls):
        """Supprimer le token"""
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
        """Vérifier si un token est configuré"""
        tokens = cls.load_tokens()
        return tokens is not None and 'token' in tokens
    
    @classmethod
    def _run_linky_command(cls, args, use_rate_limit=True):
        """
        Exécuter une commande linky CLI
        
        Args:
            args: Liste des arguments pour la commande linky
            use_rate_limit: Appliquer le rate limit (True par défaut)
            
        Returns:
            dict avec le résultat JSON
        """
        if use_rate_limit:
            cls._wait_for_rate_limit()
        
        cmd = ['linky'] + args + ['--format', 'json', '--quiet']
        
        print(f"[Linky CLI] {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120
            )
            
            if result.returncode != 0:
                error_msg = result.stderr.strip() or result.stdout.strip()
                raise Exception(f"Erreur linky CLI: {error_msg}")
            
            # Parser le JSON de sortie
            output = result.stdout.strip()
            if output:
                return json.loads(output)
            return None
            
        except subprocess.TimeoutExpired:
            raise Exception("Timeout: la commande linky met trop de temps")
        except json.JSONDecodeError as e:
            print(f"[Linky] Sortie non-JSON: {result.stdout}")
            raise Exception(f"Réponse invalide de linky: {e}")
        except FileNotFoundError:
            raise Exception("La commande 'linky' n'est pas installée. Vérifiez le Dockerfile.")
    
    def _build_args(self, command, start=None, end=None):
        """Construire les arguments pour une commande"""
        args = [command]
        
        if start:
            args.extend(['--start', start])
        if end:
            args.extend(['--end', end])
        if self.prm:
            args.extend(['--prm', self.prm])
        if self.token:
            args.extend(['--token', self.token])
        
        return args
    
    # ============== Méthodes principales ==============
    
    def get_daily_consumption(self, start, end):
        """
        Récupérer la consommation quotidienne (Wh)
        
        Args:
            start: Date de début (YYYY-MM-DD)
            end: Date de fin (YYYY-MM-DD)
        """
        args = self._build_args('daily', start, end)
        return self._run_linky_command(args)
    
    def get_load_curve(self, start, end):
        """
        Récupérer la courbe de charge (puissance par 30min, en W)
        
        Args:
            start: Date de début (YYYY-MM-DD)
            end: Date de fin (YYYY-MM-DD)
        """
        args = self._build_args('loadcurve', start, end)
        return self._run_linky_command(args)
    
    def get_max_power(self, start, end):
        """
        Récupérer la puissance maximale quotidienne (VA)
        
        Args:
            start: Date de début (YYYY-MM-DD)
            end: Date de fin (YYYY-MM-DD)
        """
        args = self._build_args('maxpower', start, end)
        return self._run_linky_command(args)
    
    def get_daily_production(self, start, end):
        """Récupérer la production quotidienne (Wh) - pour les producteurs"""
        args = self._build_args('dailyprod', start, end)
        return self._run_linky_command(args)
    
    def get_production_load_curve(self, start, end):
        """Récupérer la courbe de production (W) - pour les producteurs"""
        args = self._build_args('loadcurveprod', start, end)
        return self._run_linky_command(args)
    
    # ============== Méthodes utilitaires ==============
    
    def get_consumption_for_period(self, start_date, end_date, interval='30min', callback=None):
        """
        Récupérer la consommation pour une période donnée
        Découpe automatiquement en chunks pour éviter les timeouts
        
        Args:
            start_date: Date de début (YYYY-MM-DD)
            end_date: Date de fin (YYYY-MM-DD)
            interval: '30min' pour courbe de charge, 'daily' pour quotidien
            callback: Fonction optionnelle appelée avec (current_chunk, total_chunks)
            
        Returns:
            Liste de dict {datetime, consumption_kwh}
        """
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
        
        all_data = []
        # Chunks de 7 jours pour la courbe de charge, 31 pour le quotidien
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
                
                # Parser la réponse du package linky
                if raw_data and 'interval_reading' in raw_data:
                    readings = raw_data['interval_reading']
                    for d in readings:
                        value = int(d['value'])
                        # Stocker la valeur brute (Wh) - conversion en kWh au moment du calcul
                        all_data.append({
                            'datetime': d['date'],
                            'consumption_kwh': value  # Wh brut
                        })
                        
            except Exception as e:
                print(f"[Linky] Erreur chunk {current} -> {chunk_end}: {e}")
                # Continuer avec le prochain chunk
            
            current = chunk_end
        
        return all_data


class LinkyScheduler:
    """
    Planificateur pour récupération automatique des données
    - Scan 3 ans en arrière, semaine par semaine
    - Vérifie les données manquantes dans chaque semaine
    - Récupère uniquement ce qui manque
    - Rate limit 5s entre chaque appel API
    """
    
    _scheduler_thread = None
    _stop_event = threading.Event()
    _db = None
    _last_api_call = 0
    
    # État de progression (partagé pour le frontend)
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
        """Retourner l'état de progression actuel"""
        return cls._progress.copy()
    
    @classmethod
    def start(cls, db_instance):
        """Démarrer le scheduler pour récupération à minuit"""
        if cls._scheduler_thread is not None and cls._scheduler_thread.is_alive():
            return  # Déjà démarré
        
        cls._db = db_instance
        cls._stop_event.clear()
        cls._scheduler_thread = threading.Thread(target=cls._run_scheduler, daemon=True)
        cls._scheduler_thread.start()
        print("[Linky Scheduler] Démarré - Récupération automatique à 00:05 chaque nuit")
    
    @classmethod
    def stop(cls):
        """Arrêter le scheduler"""
        cls._stop_event.set()
        if cls._scheduler_thread:
            cls._scheduler_thread.join(timeout=5)
    
    @classmethod
    def _run_scheduler(cls):
        """Boucle du scheduler"""
        while not cls._stop_event.is_set():
            now = datetime.now()
            
            # Calculer le prochain 00:05 (5 min après minuit pour laisser Enedis publier)
            next_run = now.replace(hour=0, minute=5, second=0, microsecond=0)
            if now >= next_run:
                next_run += timedelta(days=1)
            
            wait_seconds = (next_run - now).total_seconds()
            print(f"[Linky Scheduler] Prochaine exécution dans {wait_seconds/3600:.1f}h ({next_run})")
            
            # Attendre (vérifier toutes les 60 secondes si on doit s'arrêter)
            while datetime.now() < next_run and not cls._stop_event.is_set():
                time.sleep(60)
            
            if cls._stop_event.is_set():
                break
            
            # Exécuter la récupération complète
            cls._fetch_missing_data_3years()
    
    @classmethod
    def _fetch_week_data(cls, api, week_start, week_end, week_num, year):
        """Récupérer les données d'une semaine (fonction pour parallélisation)"""
        try:
            raw_data = api.get_load_curve(
                week_start.strftime('%Y-%m-%d'),
                week_end.strftime('%Y-%m-%d')
            )
            
            if raw_data and 'interval_reading' in raw_data:
                data_list = []
                for reading in raw_data['interval_reading']:
                    value = int(reading['value'])
                    # Stocker la valeur brute en Wh (conversion en kWh au moment du calcul des tarifs)
                    data_list.append({
                        'datetime': reading['date'],
                        'consumption_kwh': value  # Wh brut
                    })
                return {'success': True, 'data': data_list, 'week': f"S{week_num}/{year}"}
            
            # Vérifier si c'est une erreur Cloudflare ou HTTP
            if raw_data and isinstance(raw_data, str):
                if 'Cloudflare' in raw_data or 'blocked' in raw_data.lower():
                    return {'success': False, 'error': 'Bloqué par Cloudflare (IP serveur blacklistée)', 'week': f"S{week_num}/{year}", 'critical': True}
                if '403' in raw_data or '401' in raw_data or '429' in raw_data:
                    return {'success': False, 'error': f'Erreur HTTP dans la réponse', 'week': f"S{week_num}/{year}", 'critical': True}
            
            return {'success': False, 'error': 'Pas de données', 'week': f"S{week_num}/{year}"}
        except Exception as e:
            error_str = str(e)
            # Détecter les erreurs critiques qui nécessitent d'arrêter
            is_critical = any(x in error_str.lower() for x in ['403', '401', '429', 'cloudflare', 'blocked', 'forbidden', 'unauthorized'])
            return {'success': False, 'error': error_str, 'week': f"S{week_num}/{year}", 'critical': is_critical}
    
    @classmethod
    def _check_week_data(cls, start_date, end_date):
        """
        Vérifier si toutes les données d'une semaine sont présentes
        Retourne True si des données manquent
        """
        conn = cls._db.get_connection()
        cursor = conn.cursor()
        
        missing = False
        current = start_date
        
        while current < end_date:
            # Pour chaque jour, vérifier si on a au moins une mesure
            day_start = current.strftime('%Y-%m-%d')
            day_end = (current + timedelta(days=1)).strftime('%Y-%m-%d')
            
            cursor.execute('''
                SELECT COUNT(*) FROM measurements 
                WHERE datetime >= ? AND datetime < ?
            ''', (day_start, day_end))
            
            count = cursor.fetchone()[0]
            
            # On s'attend à ~48 mesures par jour (toutes les 30 min)
            # Si moins de 40, on considère qu'il manque des données
            if count < 40:
                missing = True
                break
            
            current += timedelta(days=1)
        
        conn.close()
        return missing
    
    @classmethod
    def _insert_data_fast(cls, data_list):
        """Insérer les données rapidement SANS recalculer les tarifs (pour batch)"""
        if not data_list:
            return 0, 0
        
        conn = cls._db.get_connection()
        cursor = conn.cursor()
        
        # Optimisations SQLite pour insertion en masse
        cursor.execute('PRAGMA synchronous = OFF')
        cursor.execute('PRAGMA journal_mode = MEMORY')
        cursor.execute('PRAGMA cache_size = 10000')
        
        # Préparer les données en batch
        batch_data = [(entry['datetime'], entry['consumption_kwh'], 'linky_api') for entry in data_list]
        
        # Compter les existants avant
        cursor.execute('SELECT COUNT(*) FROM measurements')
        count_before = cursor.fetchone()[0]
        
        # Insertion en masse
        cursor.executemany('''
            INSERT OR IGNORE INTO measurements 
            (datetime, consumption_kwh, source_file)
            VALUES (?, ?, ?)
        ''', batch_data)
        
        # Compter après pour savoir combien ont été insérés
        cursor.execute('SELECT COUNT(*) FROM measurements')
        count_after = cursor.fetchone()[0]
        
        inserted = count_after - count_before
        skipped = len(data_list) - inserted
        
        conn.commit()
        
        # Remettre les paramètres par défaut
        cursor.execute('PRAGMA synchronous = NORMAL')
        cursor.execute('PRAGMA journal_mode = DELETE')
        
        conn.close()
        
        return inserted, skipped
    
    @classmethod
    def _insert_data(cls, data_list):
        """Insérer les données et recalculer les tarifs (pour insertion unique)"""
        inserted, skipped = cls._insert_data_fast(data_list)
        
        # Recalculer les tarifs pour la plage de dates insérées (seulement si des données ont été insérées)
        if inserted > 0:
            cls._recalculate_tarifs_for_data(data_list)
        
        return inserted, skipped
    
    @classmethod
    def _recalculate_tarifs_for_data(cls, data_list):
        """Recalculer les tarifs pour la plage de données insérées"""
        if not data_list:
            return
        
        # Trouver les dates min et max
        dates = [entry['datetime'] for entry in data_list]
        min_date_str = min(dates)[:10]  # YYYY-MM-DD
        max_date_str = max(dates)[:10]
        min_month = min(dates)[:7]  # YYYY-MM
        max_month = max(dates)[:7]
        
        print(f"[Linky] Recalcul tarifs: {min_date_str} -> {max_date_str}")
        
        conn = cls._db.get_connection()
        cursor = conn.cursor()
        
        # Charger les contrats
        contracts = cls._db.load_contracts()
        
        # Supprimer les tarifs existants dans la plage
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
        
        # Récupérer les mesures dans la plage (minute 00 uniquement)
        cursor.execute('''
            SELECT datetime, consumption_kwh 
            FROM measurements 
            WHERE date(datetime) >= ? AND date(datetime) <= ?
            AND CAST(strftime('%M', datetime) AS INTEGER) = 0
            ORDER BY datetime
        ''', (min_date_str, max_date_str))
        
        all_measurements = cursor.fetchall()
        
        # Calculer et insérer les tarifs heures en batch
        tarif_heures_data = []
        affected_dates = set()
        affected_months = set()
        
        for dt_iso, consumption_wh in all_measurements:
            dt = pd.to_datetime(dt_iso)
            contract = cls._db._get_contract_for_datetime(dt, contracts)
            if contract:
                # Conversion Wh -> kWh pour le calcul du coût
                consumption_kwh = float(consumption_wh) / 1000
                cost = cls._db._calculate_cost(dt, consumption_kwh, contract)
                tarif_heures_data.append((dt_iso, consumption_kwh, cost, contract.get('id', 0)))
                affected_dates.add(dt_iso[:10])
                affected_months.add(dt_iso[:7])
        
        # Insertion batch tarif_heures
        if tarif_heures_data:
            cursor.executemany('''
                INSERT OR REPLACE INTO tarif_heures (datetime, consumption_kwh, cost_euro)
                VALUES (?, ?, ?)
            ''', [(d[0], d[1], d[2]) for d in tarif_heures_data])
        
        # Recalculer les agrégations jour
        for date_str in affected_dates:
            cursor.execute('''
                SELECT COALESCE(SUM(consumption_kwh), 0), COALESCE(SUM(cost_euro), 0)
                FROM tarif_heures WHERE date(datetime) = ?
            ''', (date_str,))
            day_sum = cursor.fetchone()
            cursor.execute('''
                INSERT OR REPLACE INTO tarif_jour (date, consumption_kwh, cost_euro)
                VALUES (?, ?, ?)
            ''', (date_str, day_sum[0], day_sum[1]))
        
        # Recalculer les agrégations mois
        for year_month in affected_months:
            cursor.execute('''
                SELECT COALESCE(SUM(consumption_kwh), 0), COALESCE(SUM(cost_euro), 0)
                FROM tarif_jour WHERE strftime('%Y-%m', date) = ?
            ''', (year_month,))
            month_sum = cursor.fetchone()
            cursor.execute('''
                INSERT OR REPLACE INTO tarif_mois (year_month, consumption_kwh, cost_euro)
                VALUES (?, ?, ?)
            ''', (year_month, month_sum[0], month_sum[1]))
        
        conn.commit()
        conn.close()
        
        print(f"[Linky] Tarifs recalculés: {len(tarif_heures_data)} heures, {len(affected_dates)} jours, {len(affected_months)} mois")
    
    @classmethod
    def _fetch_missing_data_3years(cls):
        """
        Récupérer les données manquantes sur 3 ans
        Parcourt semaine par semaine, vérifie et récupère si nécessaire
        """
        print(f"[Linky Scheduler] {datetime.now()} - Début scan 3 ans")
        
        # Reset progression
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
        
        # Date de début : 2 ans en arrière (limite Enedis)
        end_date = datetime.now() - timedelta(days=2)  # J-2 car Enedis a du retard
        start_date = end_date - timedelta(days=2*365)
        
        # Calculer le nombre total de semaines
        total_weeks = ((end_date - start_date).days // 7) + 1
        cls._progress['total_weeks'] = total_weeks
        
        # Collecter toutes les semaines à traiter
        weeks_to_fetch = []
        current_week_start = start_date
        
        while current_week_start < end_date:
            week_end = min(current_week_start + timedelta(days=7), end_date)
            week_num = current_week_start.isocalendar()[1]
            year = current_week_start.year
            
            # Vérifier si des données manquent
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
        all_inserted_data = []  # Accumuler toutes les données pour recalcul final
        
        cls._progress['status'] = 'running'
        cls._progress['weeks_with_missing'] = len(weeks_to_fetch)
        
        # Parallélisation: traiter 5 semaines en même temps (rate limit Enedis = 5 req/s)
        with ThreadPoolExecutor(max_workers=5) as executor:
            # Soumettre les tâches par batch de 5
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
                
                # Attendre que toutes les requêtes du batch soient terminées
                for future in as_completed(futures):
                    week_info = futures[future]
                    weeks_processed += 1
                    
                    cls._progress['current_week'] = weeks_processed
                    cls._progress['message'] = f"Semaine {weeks_processed}/{len(weeks_to_fetch)} - S{week_info['week_num']}/{week_info['year']}"
                    
                    try:
                        result = future.result()
                        if result['success']:
                            # Insertion rapide SANS calcul tarifs
                            ins, skip = cls._insert_data_fast(result['data'])
                            total_inserted += ins
                            total_skipped += skip
                            # Accumuler les données pour le recalcul final
                            all_inserted_data.extend(result['data'])
                            cls._progress['total_inserted'] = total_inserted
                            cls._progress['total_skipped'] = total_skipped
                            print(f"[Scheduler] {result['week']}: {ins} insérées, {skip} déjà présentes")
                        else:
                            error_msg = result.get('error', 'Erreur inconnue')
                            print(f"[Scheduler] {result['week']}: Erreur - {error_msg}")
                            
                            # Si erreur critique (403, Cloudflare, etc.), arrêter tout
                            if result.get('critical', False):
                                cls._progress['running'] = False
                                cls._progress['status'] = 'error'
                                cls._progress['message'] = f"❌ {error_msg}"
                                cls._progress['error'] = error_msg
                                print(f"[Scheduler] ERREUR CRITIQUE: {error_msg} - Arrêt de la récupération")
                                return  # Sortir de la fonction
                    except Exception as e:
                        error_str = str(e)
                        print(f"[Scheduler] Erreur S{week_info['week_num']}/{week_info['year']}: {error_str}")
                        
                        # Vérifier si c'est une erreur critique
                        if any(x in error_str.lower() for x in ['403', '401', '429', 'cloudflare', 'blocked']):
                            cls._progress['running'] = False
                            cls._progress['status'] = 'error'
                            cls._progress['message'] = f"❌ {error_str}"
                            cls._progress['error'] = error_str
                            print(f"[Scheduler] ERREUR CRITIQUE: {error_str} - Arrêt de la récupération")
                            return  # Sortir de la fonction
                
                # Attendre 1 seconde entre chaque batch de 5
                if i + 5 < len(weeks_to_fetch):
                    time.sleep(1)
        
        # Recalculer les tarifs UNE SEULE FOIS à la fin
        if total_inserted > 0 and all_inserted_data:
            cls._progress['status'] = 'calculating'
            cls._progress['message'] = f"Calcul des tarifs pour {total_inserted} mesures..."
            print(f"[Scheduler] Recalcul des tarifs pour {total_inserted} mesures...")
            cls._recalculate_tarifs_for_data(all_inserted_data)
        
        # Terminé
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
        """Forcer une récupération immédiate (pour test ou bouton manuel)"""
        if db_instance:
            cls._db = db_instance
        if cls._db is None:
            print("[Linky Scheduler] Erreur: pas de connexion à la base de données")
            return
        cls._fetch_missing_data_3years()
