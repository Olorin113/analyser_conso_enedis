from flask import Flask, render_template, request, jsonify, send_file, redirect
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import json
from datetime import datetime, time, timedelta
import os
import sys
from werkzeug.utils import secure_filename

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

# Helper Jinja2 pour parser les dates
@app.template_filter('strptime')
def strptime_filter(date_string, format):
    return datetime.strptime(date_string, format)

processor = ElectricityDataProcessor()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/')
def index():
    """Page d'accueil = Dashboard"""
    # Charger les stats depuis la DB
    stats = db.get_stats_summary()
    date_range = db.get_date_range()
    
    # Calculer le nombre de jours de la période
    if stats and date_range:
        try:
            first_dt = datetime.fromisoformat(stats['first_date'].replace('T', ' '))
            last_dt = datetime.fromisoformat(stats['last_date'].replace('T', ' '))
            stats['period_days'] = (last_dt - first_dt).days + 1
        except:
            stats['period_days'] = 0
    
    return render_template('dashboard_home.html',
                         stats=stats,
                         date_range=date_range,
                         has_data=date_range is not None)

@app.route('/configuration')
def configuration():
    """Page de configuration"""
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'Aucun fichier fourni'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': 'Aucun fichier sélectionné'}), 400
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Traitement du fichier et insertion en base
            df = processor.load_csv(filepath)
            inserted, skipped = db.insert_measurements(df, filename)
            
            # Logger l'upload
            db.log_upload(filename, inserted)
            
            return jsonify({
                'success': True,
                'message': 'Fichier uploadé et données insérées en base',
                'filename': filename,
                'rows': len(df),
                'inserted': inserted,
                'skipped': skipped
            })
        
        return jsonify({'error': 'Type de fichier non autorisé'}), 400
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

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
        processor.set_config(config)
        
        # Sauvegarder les contrats en base
        if 'contracts' in config:
            db.save_contracts(config['contracts'])
        
        return jsonify({
            'success': True,
            'message': 'Configuration enregistrée'
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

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

if __name__ == '__main__':
    # Démarrer le scheduler pour récupération automatique à minuit
    LinkyScheduler.start(db)
    app.run(host='0.0.0.0', port=5000, debug=False)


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
    """API pour obtenir les données filtrées (AVEC GRAPHIQUE)"""
    try:
        filters = request.json
        
        contracts = db.load_contracts()
        if contracts:
            processor.set_config({'contracts': contracts})
        
        if 'year' in filters or 'month' in filters or 'day' in filters:
            df = db.get_measurements_by_period(
                year=filters.get('year'),
                month=filters.get('month'),
                day=filters.get('day')
            )
        else:
            df = db.get_measurements(
                start_date=filters.get('start_date'),
                end_date=filters.get('end_date')
            )
        
        if len(df) == 0:
            return jsonify({'error': 'Aucune donnée pour cette période'}), 404
        
        processor.df = df
        
        # Stats rapides
        stats = processor.calculate_statistics_from_df()
        
        # Données pour graphique par jour (somme par jour)
        df['date'] = df['datetime'].dt.date
        daily_data = df.groupby('date')['consumption_kwh'].sum().reset_index()
        
        chart_data = {
            'labels': [str(d) for d in daily_data['date']],
            'values': daily_data['consumption_kwh'].tolist()
        }
        
        return jsonify({
            'success': True,
            'chart_data': chart_data,
            'stats': stats,
            'data_points': len(df)
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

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
