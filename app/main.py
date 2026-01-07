from flask import Flask, render_template, request, jsonify, send_file, redirect, session
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import json
from datetime import datetime, time, timedelta
import os
import sys
from werkzeug.utils import secure_filename
from urllib.parse import parse_qs, urlparse

# Ajouter le répertoire app au path pour les imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_processor import ElectricityDataProcessor
from config import Config
from database import Database
from enedis_api import EnedisAPI
from enedis_oauth import EnedisOAuth

app = Flask(__name__)
app.config.from_object(Config)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max
app.config['ALLOWED_EXTENSIONS'] = {'csv'}
app.secret_key = Config.SECRET_KEY  # Pour les sessions OAuth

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

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

if __name__ == '__main__':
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
    """API pour obtenir les données filtrées"""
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
        charts = processor.generate_charts_from_df()
        stats = processor.calculate_statistics_from_df()
        
        return jsonify({
            'success': True,
            'charts': charts,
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

@app.route('/api/enedis/fetch', methods=['POST'])
def fetch_enedis_data():
    """
    Endpoint pour récupérer les données depuis Enedis
    Utilise le token OAuth stocké
    """
    try:
        data = request.json
        prm = data.get('prm')
        
        if not prm:
            return jsonify({'error': 'PRM requis'}), 400
        
        # Vérifier qu'on a un token valide
        access_token = EnedisOAuth.get_valid_token()
        if not access_token:
            return jsonify({
                'error': 'Non authentifié. Veuillez vous connecter d\'abord.'
            }), 401
        
        # Initialiser l'API Enedis
        enedis = EnedisAPI(access_token, prm)
        
        # Calculer la période (3 ans depuis aujourd'hui)
        end_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        start_date = end_date - timedelta(days=3*365)
        
        # Détecter les plages de dates manquantes
        missing_ranges = db.get_missing_date_ranges(start_date, end_date)
        
        if not missing_ranges:
            return jsonify({
                'success': True,
                'message': 'Aucune donnée manquante, la base est complète',
                'inserted': 0
            })
        
        # Variable pour suivre la progression
        progress_info = {'current': 0, 'total': 0}
        
        def progress_callback(percent, current, total):
            progress_info['current'] = current
            progress_info['total'] = total
        
        # Récupérer les données manquantes
        df = enedis.fetch_data_by_weeks(
            start_date, 
            end_date, 
            missing_ranges, 
            progress_callback
        )
        
        if df is None or len(df) == 0:
            return jsonify({
                'success': False,
                'error': 'Aucune donnée récupérée depuis Enedis'
            }), 400
        
        # Insérer les données dans la base
        inserted, skipped = db.insert_measurements(df, 'enedis_api')
        
        # Logger l'import
        db.log_upload('enedis_api', inserted)
        
        return jsonify({
            'success': True,
            'message': f'{inserted} nouvelles mesures récupérées',
            'inserted': inserted,
            'skipped': skipped,
            'total_fetched': len(df),
            'missing_ranges_count': len(missing_ranges)
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
@app.route('/api/enedis/check-missing', methods=['GET'])
def check_missing_data():
    """
    Vérifier quelles données sont manquantes dans la base
    """
    try:
        end_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        start_date = end_date - timedelta(days=3*365)
        
        missing_ranges = db.get_missing_date_ranges(start_date, end_date)
        
        # Calculer le nombre total d'heures manquantes
        total_missing_hours = 0
        for start, end in missing_ranges:
            total_missing_hours += int((end - start).total_seconds() / 3600) + 1
        
        return jsonify({
            'success': True,
            'missing_ranges': [
                {
                    'start': start.isoformat(),
                    'end': end.isoformat()
                }
                for start, end in missing_ranges
            ],
            'total_missing_hours': total_missing_hours,
            'has_missing_data': len(missing_ranges) > 0
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# ============== ENDPOINTS OAUTH ENEDIS ==============

@app.route('/api/enedis/oauth/status', methods=['GET'])
def enedis_oauth_status():
    """Vérifier le statut de connexion OAuth"""
    is_valid = EnedisOAuth.is_token_valid()
    token_data = EnedisOAuth.load_token() if is_valid else None
    
    return jsonify({
        'success': True,
        'connected': is_valid,
        'expires_at': token_data.get('expires_at') if token_data else None
    })

@app.route('/api/enedis/oauth/authorize', methods=['POST'])
def enedis_oauth_authorize():
    """Générer l'URL d'autorisation"""
    try:
        data = request.json
        client_id = data.get('client_id')
        client_secret = data.get('client_secret')
        redirect_uri = data.get('redirect_uri')
        
        if not all([client_id, client_secret, redirect_uri]):
            return jsonify({'error': 'Client ID, Secret et Redirect URI requis'}), 400
        
        # Stocker temporairement dans la session (ne pas persister)
        session['oauth_client_id'] = client_id
        session['oauth_client_secret'] = client_secret
        session['oauth_redirect_uri'] = redirect_uri
        
        # Créer l'instance OAuth
        oauth = EnedisOAuth(client_id, client_secret, redirect_uri)
        auth_url = oauth.get_authorization_url()
        
        return jsonify({
            'success': True,
            'authorization_url': auth_url
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/enedis/callback')
def enedis_callback():
    """Callback OAuth après autorisation"""
    try:
        # Récupérer le code d'autorisation
        code = request.args.get('code')
        error = request.args.get('error')
        
        if error:
            return f"""
            <html>
                <body>
                    <h2>❌ Erreur d'autorisation</h2>
                    <p>{error}</p>
                    <script>
                        setTimeout(() => window.close(), 3000);
                    </script>
                </body>
            </html>
            """
        
        if not code:
            return "Aucun code d'autorisation reçu", 400
        
        # Récupérer les credentials depuis la session
        client_id = session.get('oauth_client_id')
        client_secret = session.get('oauth_client_secret')
        redirect_uri = session.get('oauth_redirect_uri')
        
        if not all([client_id, client_secret, redirect_uri]):
            return "Session expirée, recommencez le processus", 400
        
        # Échanger le code contre un token
        oauth = EnedisOAuth(client_id, client_secret, redirect_uri)
        token_data = oauth.exchange_code_for_token(code)
        
        # Nettoyer la session (ne pas garder les secrets)
        session.pop('oauth_client_id', None)
        session.pop('oauth_client_secret', None)
        session.pop('oauth_redirect_uri', None)
        
        return f"""
        <html>
            <head>
                <style>
                    body {{
                        font-family: Arial, sans-serif;
                        display: flex;
                        justify-content: center;
                        align-items: center;
                        height: 100vh;
                        margin: 0;
                        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    }}
                    .success-box {{
                        background: white;
                        padding: 40px;
                        border-radius: 10px;
                        box-shadow: 0 4px 20px rgba(0,0,0,0.2);
                        text-align: center;
                    }}
                    .success-icon {{
                        font-size: 64px;
                        margin-bottom: 20px;
                    }}
                </style>
            </head>
            <body>
                <div class="success-box">
                    <div class="success-icon">✅</div>
                    <h2>Connexion réussie!</h2>
                    <p>Vous êtes maintenant connecté à Enedis.</p>
                    <p>Cette fenêtre va se fermer automatiquement...</p>
                </div>
                <script>
                    if (window.opener) {{
                        window.opener.postMessage({{type: 'enedis_auth_success'}}, '*');
                    }}
                    setTimeout(() => window.close(), 2000);
                </script>
            </body>
        </html>
        """
    
    except Exception as e:
        return f"""
        <html>
            <body>
                <h2>❌ Erreur</h2>
                <p>{str(e)}</p>
                <script>
                    setTimeout(() => window.close(), 5000);
                </script>
            </body>
        </html>
        """, 500

@app.route('/api/enedis/oauth/disconnect', methods=['POST'])
def enedis_oauth_disconnect():
    """Déconnecter et supprimer le token"""
    try:
        EnedisOAuth.clear_token()
        return jsonify({
            'success': True,
            'message': 'Déconnecté avec succès'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
ror': str(e)
        }), 500
