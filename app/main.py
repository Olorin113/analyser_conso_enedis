from flask import Flask, render_template, request, jsonify, send_file, redirect
import pandas as pd
import json
from datetime import datetime, time, timedelta
import os
import sys
import threading
from werkzeug.utils import secure_filename
import logging

# Statut global des uploads en cours
upload_status = {
    'in_progress': False,
    'filename': None,
    'status': 'idle',  # idle, processing, done, error
    'message': '',
    'inserted': 0,
    'skipped': 0,
    'total_rows': 0
}

# Statut global du recalcul des tarifs
recalculate_status = {
    'in_progress': False,
    'status': 'idle',  # idle, processing, done, error
    'message': '',
    'progress': 0,
    'total': 0
}

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Ajouter le répertoire app au path pour les imports locaux
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from data_processor import ElectricityDataProcessor
from config import Config
from database import Database
from linky_api import LinkyAPI, LinkyScheduler

app = Flask(__name__)
app.config.from_object(Config)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max
app.config['ALLOWED_EXTENSIONS'] = {'csv'}

# Création du dossier uploads s'il n'existe pas
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialiser la base de données
db = Database()

logger.info("Application démarrée")

# Helper Jinja2 pour parser les dates
@app.template_filter('strptime')
def strptime_filter(date_string, format):
    return datetime.strptime(date_string, format)

processor = ElectricityDataProcessor()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/')
def index():
    """Page d'accueil = Analyse"""
    return render_template('analysis.html')

@app.route('/configuration')
def configuration():
    """Page de configuration"""
    return render_template('configuration.html')

def process_upload_async(filepath, filename):
    """Traitement asynchrone de l'upload"""
    global upload_status
    try:
        upload_status['status'] = 'processing'
        upload_status['message'] = 'Lecture du fichier CSV...'
        
        # Traitement du fichier
        df = processor.load_csv(filepath)
        upload_status['total_rows'] = len(df)
        upload_status['message'] = f'Insertion de {len(df)} lignes en base...'
        
        # Insertion en base
        inserted, skipped = db.insert_measurements(df, filename)
        
        # Logger l'upload
        db.log_upload(filename, inserted)
        
        upload_status['status'] = 'done'
        upload_status['inserted'] = inserted
        upload_status['skipped'] = skipped
        upload_status['message'] = f'Terminé ! {inserted} lignes insérées, {skipped} ignorées'
        
    except Exception as e:
        upload_status['status'] = 'error'
        upload_status['message'] = str(e)
        logger.error(f"Erreur upload async: {e}")
    finally:
        upload_status['in_progress'] = False

@app.route('/upload', methods=['POST'])
def upload_file():
    global upload_status
    try:
        # Vérifier si un upload est déjà en cours
        if upload_status['in_progress']:
            return jsonify({'error': 'Un upload est déjà en cours, veuillez patienter'}), 400
        
        if 'file' not in request.files:
            return jsonify({'error': 'Aucun fichier fourni'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': 'Aucun fichier sélectionné'}), 400
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Initialiser le statut
            upload_status['in_progress'] = True
            upload_status['filename'] = filename
            upload_status['status'] = 'starting'
            upload_status['message'] = 'Démarrage du traitement...'
            upload_status['inserted'] = 0
            upload_status['skipped'] = 0
            upload_status['total_rows'] = 0
            
            # Lancer le traitement en arrière-plan
            thread = threading.Thread(target=process_upload_async, args=(filepath, filename))
            thread.daemon = True
            thread.start()
            
            return jsonify({
                'success': True,
                'async': True,
                'message': 'Traitement lancé en arrière-plan',
                'filename': filename
            })
        
        return jsonify({'error': 'Type de fichier non autorisé'}), 400
    
    except Exception as e:
        upload_status['in_progress'] = False
        return jsonify({'error': str(e)}), 500

@app.route('/api/upload_status', methods=['GET'])
def get_upload_status():
    """Récupérer le statut de l'upload en cours"""
    return jsonify(upload_status)

@app.route('/api/contracts', methods=['GET'])
def get_contracts():
    """Récupérer les contrats sauvegardés"""
    try:
        contracts = db.load_contracts()
        return jsonify({
            'success': True,
            'contracts': contracts
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/configure', methods=['POST'])
def configure():
    try:
        config = request.json
        logger.info(f"Configuration reçue avec {len(config.get('contracts', []))} contrats")
        processor.set_config(config)
        
        # Sauvegarder les contrats en base
        if 'contracts' in config:
            logger.info(f"Sauvegarde de {len(config['contracts'])} contrats en base...")
            changed_periods = db.save_contracts(config['contracts'])
            logger.info(f"Périodes modifiées: {len(changed_periods)}")
            
            # Stocker les périodes modifiées pour le recalcul
            app.config['CHANGED_PERIODS'] = changed_periods
            
            # Déclencher le recalcul des tarifs en arrière-plan
            logger.info("Retour de la réponse avec recalculate=True")
            return jsonify({
                'success': True,
                'message': 'Configuration enregistrée, recalcul des tarifs en cours...',
                'recalculate': True,
                'changed_periods_count': len(changed_periods)
            })
        
        logger.warning("Aucun contrat trouvé dans la configuration")
        return jsonify({
            'success': True,
            'message': 'Configuration enregistrée'
        })
    
    except Exception as e:
        logger.error(f"Erreur lors de la configuration: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500

def process_recalculate_async(changed_periods):
    """Traitement asynchrone du recalcul des tarifs"""
    global recalculate_status
    try:
        recalculate_status['status'] = 'processing'
        recalculate_status['message'] = 'Initialisation du recalcul...'
        
        for progress, total in db.recalculate_all_tarifs(changed_periods):
            recalculate_status['progress'] = progress
            recalculate_status['total'] = total
            recalculate_status['message'] = f'Traitement: {progress}/{total} mesures'
            logger.info(f"Recalcul progression: {progress}/{total}")
        
        recalculate_status['status'] = 'done'
        recalculate_status['message'] = 'Recalcul terminé avec succès'
        logger.info("Recalcul terminé avec succès")
        
    except Exception as e:
        logger.error(f"Erreur lors du recalcul: {str(e)}", exc_info=True)
        recalculate_status['status'] = 'error'
        recalculate_status['message'] = f'Erreur: {str(e)}'
    finally:
        recalculate_status['in_progress'] = False
        # Nettoyer après recalcul
        app.config.pop('CHANGED_PERIODS', None)


@app.route('/api/recalculate_tarifs', methods=['GET', 'POST'])
def recalculate_tarifs():
    """Lancer le recalcul des tarifs en arrière-plan"""
    global recalculate_status
    
    # Si un recalcul est déjà en cours, retourner le statut
    if recalculate_status['in_progress']:
        return jsonify({
            'success': True,
            'async': True,
            'message': 'Recalcul déjà en cours',
            'status': recalculate_status['status']
        })
    
    # Récupérer les périodes modifiées
    changed_periods = app.config.get('CHANGED_PERIODS', None)
    logger.info(f"Début du recalcul des tarifs pour {len(changed_periods) if changed_periods else 'toutes les'} périodes")
    
    # Initialiser le statut
    recalculate_status['in_progress'] = True
    recalculate_status['status'] = 'processing'
    recalculate_status['message'] = 'Démarrage du recalcul...'
    recalculate_status['progress'] = 0
    recalculate_status['total'] = 0
    
    # Lancer le traitement en arrière-plan
    thread = threading.Thread(target=process_recalculate_async, args=(changed_periods,))
    thread.daemon = True
    thread.start()
    
    return jsonify({
        'success': True,
        'async': True,
        'message': 'Recalcul lancé en arrière-plan'
    })


@app.route('/api/recalculate_tarifs/status')
def recalculate_tarifs_status():
    """Retourne le statut du recalcul en cours"""
    return jsonify(recalculate_status)

@app.route('/analyze', methods=['POST'])
def analyze():
    try:
        data = request.json
        filename = data.get('filename')
        
        if not filename:
            return jsonify({'error': 'Aucun fichier spécifié'}), 400
        
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        # Génération des graphiques
        charts = processor.generate_charts(filepath)
        stats = processor.calculate_statistics(filepath)
        
        return jsonify({
            'success': True,
            'charts': charts,
            'stats': stats
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/analysis')
def analysis_page():
    """Page d'analyse avancée avec filtres"""
    contracts = db.load_contracts()
    date_range = db.get_date_range()
    stats = db.get_stats_summary()
    
    return render_template('analysis.html', 
                         date_range=date_range,
                         stats=stats,
                         has_data=date_range is not None)

@app.route('/api/data', methods=['POST'])
def get_filtered_data():
    """API pour obtenir les données filtrées (AVEC GRAPHIQUE) - utilise tables pré-calculées"""
    try:
        filters = request.json
        filter_type = filters.get('filter_type', 'range')  # range, year, month, day
        
        conn = db.get_connection()

        total_consumption = 0
        total_cost = 0
        total_subscription = 0
        data_points = 0
        
        # Choisir la table selon la granularité

        if filter_type == 'day':
            # Comparaison des jours d'un mois entre toutes les années
            month = int(filters.get('month'))
            query_years = '''
                SELECT DISTINCT strftime('%Y', date) as year
                FROM tarif_jour
                ORDER BY year DESC
            '''
            df_years = pd.read_sql_query(query_years, conn)
            if len(df_years) == 0:
                conn.close()
                return jsonify({'error': 'Aucune donnée disponible'}), 404
            all_years_data = {}
            max_days = 31
            for year in df_years['year'].tolist():
                query = '''
                    SELECT 
                        CAST(strftime('%d', date) AS INTEGER) as day,
                        SUM(consumption_kwh) as total_consumption,
                        SUM(cost_euro) as total_cost,
                        SUM(subscription_euro) as total_subscription
                    FROM tarif_jour
                    WHERE strftime('%Y', date) = ? AND strftime('%m', date) = ?
                    GROUP BY day
                    ORDER BY day
                '''
                df_days = pd.read_sql_query(query, conn, params=[year, f"{month:02d}"])
                values_by_day = [None] * max_days
                costs_by_day = [None] * max_days
                subs_by_day = [None] * max_days
                for _, row in df_days.iterrows():
                    day_idx = int(row['day']) - 1
                    values_by_day[day_idx] = row['total_consumption']
                    costs_by_day[day_idx] = row['total_cost']
                    subs_by_day[day_idx] = row['total_subscription']
                all_years_data[year] = {
                    'values': values_by_day,
                    'costs': costs_by_day,
                    'subscriptions': subs_by_day
                }
            chart_data = {
                'type': 'month_comparison',
                'selected_month': str(month),
                'labels': list(range(1, max_days + 1)),  # Jours 1 à 31
                'series': []
            }
            for year in sorted(all_years_data.keys(), reverse=True):
                data = all_years_data[year]
                chart_data['series'].append({
                    'year': year,
                    'values': data['values'],
                    'costs': data['costs'],
                    'subscriptions': data['subscriptions']
                })
            total_consumption = sum([sum([v for v in data['values'] if v is not None]) for data in all_years_data.values()])
            total_cost = sum([sum([c for c in data['costs'] if c is not None]) for data in all_years_data.values()])
            total_subscription = sum([sum([s for s in data['subscriptions'] if s is not None]) for data in all_years_data.values()])
            data_points = sum([len([v for v in data['values'] if v is not None]) for data in all_years_data.values()])

        elif filter_type == 'range':
            # Plage de dates classique (heure par heure)
            query = '''
                SELECT datetime, consumption_kwh, cost_euro, COALESCE(subscription_euro, 0) as subscription_euro
                FROM tarif_heures
                WHERE datetime >= ? AND datetime <= ?
                ORDER BY datetime
            '''
            params = [filters.get('start_date'), filters.get('end_date')]
            df = pd.read_sql_query(query, conn, params=params)
            if len(df) == 0:
                conn.close()
                return jsonify({'error': 'Aucune donnée pour cette période'}), 404
            df['datetime'] = pd.to_datetime(df['datetime'])
            df = df.sort_values('datetime')
            df = df.reset_index(drop=True)
            chart_data = {
                'labels': [dt.strftime('%Y-%m-%d %H:%M') for dt in df['datetime']],
                'values': df['consumption_kwh'].tolist(),
                'costs': df['cost_euro'].tolist(),
                'subscriptions': df['subscription_euro'].tolist()
            }
            total_consumption = float(df['consumption_kwh'].sum())
            total_cost = float(df['cost_euro'].sum())
            total_subscription = float(df['subscription_euro'].sum())
            data_points = int(len(df))
            
        elif filter_type == 'month':
            # Comparer les 12 mois pour toutes les années (une série par année)
            query_years = '''
                SELECT DISTINCT substr(year_month, 1, 4) as year
                FROM tarif_mois
                ORDER BY year DESC
            '''
            df_years = pd.read_sql_query(query_years, conn)
            if len(df_years) == 0:
                conn.close()
                return jsonify({'error': 'Aucune donnée disponible'}), 404
            all_years_data = {}
            current_year = datetime.now().year
            for year in df_years['year'].tolist():
                query = '''
                    SELECT 
                        CAST(substr(year_month, 6, 2) AS INTEGER) as month,
                        SUM(consumption_kwh) as total_consumption,
                        SUM(cost_euro) as total_cost,
                        SUM(subscription_euro) as total_subscription
                    FROM tarif_mois
                    WHERE substr(year_month, 1, 4) = ?
                    GROUP BY month
                    ORDER BY month
                '''
                df_year = pd.read_sql_query(query, conn, params=[year])
                if len(df_year) > 0:
                    values_by_month = [None] * 12
                    costs_by_month = [None] * 12
                    subs_by_month = [None] * 12
                    for _, row in df_year.iterrows():
                        month_idx = int(row['month']) - 1
                        values_by_month[month_idx] = row['total_consumption']
                        costs_by_month[month_idx] = row['total_cost']
                        subs_by_month[month_idx] = row['total_subscription']
                    all_years_data[year] = {
                        'values': values_by_month,
                        'costs': costs_by_month,
                        'subscriptions': subs_by_month
                    }
            chart_data = {
                'type': 'year_months_comparison',
                'selected_year': str(current_year),
                'labels': list(range(1, 13)),  # Mois 1 à 12
                'series': []
            }
            for year in sorted(all_years_data.keys(), reverse=True):
                data = all_years_data[year]
                chart_data['series'].append({
                    'year': year,
                    'values': data['values'],
                    'costs': data['costs'],
                    'subscriptions': data['subscriptions']
                })
            total_consumption = sum([sum([v for v in data['values'] if v is not None]) for data in all_years_data.values()])
            total_cost = sum([sum([c for c in data['costs'] if c is not None]) for data in all_years_data.values()])
            total_subscription = sum([sum([s for s in data['subscriptions'] if s is not None]) for data in all_years_data.values()])
            data_points = sum([len([v for v in data['values'] if v is not None]) for data in all_years_data.values()])
            
        elif filter_type == 'year':
            # Comparaison ANNUELLE : deux modes possibles
            # 1. Si 'view_mode' == 'months' : graphique des 12 mois comparés entre années
            # 2. Sinon : totaux annuels (une barre par année)
            
            view_mode = filters.get('view_mode', 'totals')
            
            if view_mode == 'months':
                # Afficher les 12 mois avec une série par année
                query_years = '''
                    SELECT DISTINCT substr(year_month, 1, 4) as year
                    FROM tarif_mois
                    ORDER BY year DESC
                '''
                df_years = pd.read_sql_query(query_years, conn)
                
                if len(df_years) == 0:
                    conn.close()
                    return jsonify({'error': 'Aucune donnée disponible'}), 404
                
                # Récupérer les données mois par mois pour chaque année
                all_years_data = {}
                current_year = datetime.now().year
                
                for year in df_years['year'].tolist():
                    query = '''
                        SELECT 
                            CAST(substr(year_month, 6, 2) AS INTEGER) as month,
                            COALESCE(SUM(consumption_kwh), 0) as total_consumption,
                            COALESCE(SUM(cost_euro), 0) as total_cost,
                            COALESCE(SUM(subscription_euro), 0) as total_subscription
                        FROM tarif_mois
                        WHERE substr(year_month, 1, 4) = ?
                        GROUP BY month
                        ORDER BY month
                    '''
                    df_year = pd.read_sql_query(query, conn, params=[year])
                    
                    if len(df_year) > 0:
                        # Créer un tableau de 12 mois (avec None pour les mois manquants)
                        values_by_month = [None] * 12
                        costs_by_month = [None] * 12
                        subs_by_month = [None] * 12

                        for _, row in df_year.iterrows():
                            month_idx = int(row['month']) - 1
                            values_by_month[month_idx] = row['total_consumption']
                            costs_by_month[month_idx] = row['total_cost']
                            subs_by_month[month_idx] = row.get('total_subscription', 0)

                        all_years_data[year] = {
                            'values': values_by_month,
                            'costs': costs_by_month,
                            'subscriptions': subs_by_month
                        }
                
                # Préparer les données pour le graphique multi-séries
                chart_data = {
                    'type': 'year_months_comparison',
                    'selected_year': str(current_year),
                    'labels': list(range(1, 13)),  # Mois 1 à 12
                    'series': []
                }
                
                # Créer une série par année
                for year in sorted(all_years_data.keys(), reverse=True):
                    data = all_years_data[year]
                    chart_data['series'].append({
                        'year': year,
                        'values': data['values'],
                        'costs': data['costs'],
                        'subscriptions': data.get('subscriptions', [None] * 12)
                    })

                # Stats globales
                total_consumption = sum([sum([v for v in data['values'] if v is not None]) for data in all_years_data.values()])
                total_cost = sum([sum([c for c in data['costs'] if c is not None]) for data in all_years_data.values()])
                total_subscription = sum([sum([s for s in data.get('subscriptions', []) if s is not None]) for data in all_years_data.values()])
                data_points = sum([len([v for v in data['values'] if v is not None]) for data in all_years_data.values()])
            else:
                # Mode totaux annuels (code existant)
                query = '''
                    SELECT 
                        substr(year_month, 1, 4) as year,
                        SUM(consumption_kwh) as total_consumption,
                        SUM(cost_euro) as total_cost,
                        SUM(subscription_euro) as total_subscription
                    FROM tarif_mois
                    GROUP BY substr(year_month, 1, 4)
                    ORDER BY year
                '''
                df_years = pd.read_sql_query(query, conn)
                
                if len(df_years) == 0:
                    conn.close()
                    return jsonify({'error': 'Aucune donnée disponible'}), 404
                
                # Préparer les données : graphique simple avec une barre par année
                chart_data = {
                    'type': 'year_totals',  # Nouveau type pour graphique annuel simple
                    'labels': df_years['year'].tolist(),
                    'values': df_years['total_consumption'].tolist(),
                    'costs': df_years['total_cost'].tolist(),
                    'subscriptions': df_years['total_subscription'].tolist()
                }
                
                # Stats globales : somme de toutes les années
                total_consumption = df_years['total_consumption'].sum()
                total_cost = df_years['total_cost'].sum()
                total_subscription = df_years['total_subscription'].sum()
                data_points = len(df_years)
        
        conn.close()
        
        # Calculer stats globales
        stats = {
            'total_consumption_kwh': round(total_consumption, 2),
            'total_cost_euro': round(total_cost, 2),
            'total_subscription_euro': round(total_subscription, 2),
            'total_with_subscription_euro': round(total_cost + total_subscription, 2),
            'avg_price_per_kwh': round(total_cost / total_consumption, 4) if total_consumption > 0 else 0,
            'data_points': data_points
        }
        
        return jsonify({
            'success': True,
            'chart_data': chart_data,
            'stats': stats,
            'granularity': filter_type
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/hphc')
def hphc():
    """Page statistiques Heures Creuses / Heures Pleines"""
    return render_template('hphc.html')

@app.route('/api/hphc_stats', methods=['GET'])
def api_hphc_stats():
    """Retourne les statistiques comparaison tarifaire par mois ou par année"""
    granularity = request.args.get('granularity', 'month')
    if granularity not in ('month', 'year'):
        granularity = 'month'
    stats = db.get_comparison_stats(granularity)
    return jsonify({'success': True, 'stats': stats, 'has_data': len(stats) > 0})

@app.route('/api/stats')
def get_stats():
    """Obtenir les statistiques globales"""
    stats = db.get_stats_summary()
    date_range = db.get_date_range()
    
    return jsonify({
        'success': True,
        'stats': stats,
        'date_range': date_range
    })

@app.route('/api/linky/fetch-now', methods=['POST'])
def linky_fetch_now():
    """Lancer la récupération des données en arrière-plan"""
    try:
        # Vérifier si déjà en cours
        progress = LinkyScheduler.get_progress()
        if progress['running']:
            return jsonify({
                'success': False,
                'error': 'Une récupération est déjà en cours'
            }), 400
        
        # Lancer en arrière-plan (thread)
        import threading
        LinkyScheduler._db = db
        thread = threading.Thread(target=LinkyScheduler.fetch_now, daemon=True)
        thread.start()
        
        return jsonify({
            'success': True,
            'message': 'Récupération lancée en arrière-plan'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/linky/progress', methods=['GET'])
def linky_progress():
    """Obtenir la progression de la récupération en cours"""
    progress = LinkyScheduler.get_progress()
    return jsonify({
        'success': True,
        **progress
    })


# ============== ENDPOINTS LINKY API ==============

@app.route('/api/linky/status', methods=['GET'])
def linky_status():
    """Vérifier si des tokens Linky sont configurés"""
    tokens = LinkyAPI.load_tokens()
    has_tokens = LinkyAPI.has_tokens()
    
    return jsonify({
        'success': True,
        'configured': has_tokens,
        'prm': tokens.get('prm') if tokens else None,
        'saved_at': tokens.get('saved_at') if tokens else None
    })

@app.route('/api/linky/save-tokens', methods=['POST'])
def linky_save_tokens():
    """Sauvegarder le token Linky"""
    try:
        data = request.json
        prm = data.get('prm', '').strip()
        token = data.get('token', '').strip()
        
        if not prm or not token:
            return jsonify({
                'success': False,
                'error': 'PRM et Token sont requis'
            }), 400
        
        if len(prm) != 14 or not prm.isdigit():
            return jsonify({
                'success': False,
                'error': 'Le PRM doit contenir exactement 14 chiffres'
            }), 400
        
        # Sauvegarder le token
        LinkyAPI.save_tokens(prm, token)
        
        return jsonify({
            'success': True,
            'message': 'Token sauvegardé avec succès'
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/linky/clear-tokens', methods=['POST'])
def linky_clear_tokens():
    """Supprimer les tokens Linky"""
    try:
        LinkyAPI.clear_tokens()
        return jsonify({
            'success': True,
            'message': 'Tokens supprimés'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/linky/fetch', methods=['POST'])
def linky_fetch():
    """Récupérer les données depuis l'API Enedis via le token Linky"""
    try:
        tokens = LinkyAPI.load_tokens()
        
        if not tokens:
            return jsonify({
                'success': False,
                'error': 'Aucun token configuré. Veuillez d\'abord sauvegarder votre token.'
            }), 400
        
        # Créer le client API
        api = LinkyAPI(
            token=tokens['token'],
            prm=tokens['prm']
        )
        
        # Paramètres de la requête
        data = request.json or {}
        days_back = data.get('days', 365)  # Par défaut 1 an
        
        # Calculer les dates
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days_back)
        
        # Récupérer les données (courbe de charge par demi-heure)
        consumption_data = api.get_consumption_for_period(
            start_date.strftime('%Y-%m-%d'),
            end_date.strftime('%Y-%m-%d'),
            interval='30min'
        )
        
        if not consumption_data:
            return jsonify({
                'success': False,
                'error': 'Aucune donnée retournée par l\'API Enedis'
            }), 400
        
        # Insérer dans la base de données
        inserted = 0
        skipped = 0
        
        for entry in consumption_data:
            try:
                # Parser la date
                dt = datetime.strptime(entry['datetime'], '%Y-%m-%d %H:%M:%S')
                consumption = entry['consumption_kwh']
                
                # Vérifier si la donnée existe déjà
                existing = db.execute_query(
                    "SELECT id FROM consumption WHERE timestamp = ?",
                    (dt,)
                )
                
                if not existing:
                    db.execute_query(
                        "INSERT INTO consumption (timestamp, consumption_kwh) VALUES (?, ?)",
                        (dt, consumption)
                    )
                    inserted += 1
                else:
                    skipped += 1
                    
            except Exception as e:
                print(f"Erreur insertion: {e}")
                continue
        
        return jsonify({
            'success': True,
            'message': f'{inserted} mesures importées, {skipped} déjà présentes',
            'inserted': inserted,
            'skipped': skipped,
            'total_fetched': len(consumption_data)
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


if __name__ == '__main__':
    # Démarrer le scheduler pour récupération automatique à minuit
    LinkyScheduler.start(db)
    app.run(host='0.0.0.0', port=5000, debug=False)
