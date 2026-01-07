"""
Gestion de l'authentification OAuth2 avec Enedis
Mode Client Credentials pour authentification automatique (machine-to-machine)
"""
import requests
import json
import os
from datetime import datetime, timedelta
from urllib.parse import urlencode, parse_qs, urlparse

class EnedisOAuth:
    """Gestionnaire OAuth2 pour l'API Enedis - Mode Client Credentials"""
    
    # URLs API Enedis
    # Production: https://gw.prd.api.enedis.fr
    # Homologation (sandbox): https://gw.hml.api.enedis.fr
    ENVIRONMENTS = {
        'production': 'https://gw.prd.api.enedis.fr',
        'sandbox': 'https://gw.hml.api.enedis.fr'
    }
    
    TOKEN_FILE = "/tmp/enedis_token.json"
    CREDENTIALS_FILE = "/tmp/enedis_credentials.json"
    CONFIG_FILE = "/tmp/enedis_config.json"
    
    def __init__(self, client_id=None, client_secret=None, environment='production'):
        """
        Initialiser le gestionnaire OAuth
        
        Args:
            client_id: ID client de l'application Enedis
            client_secret: Secret client de l'application
            environment: 'production' ou 'sandbox'
        """
        self.client_id = client_id
        self.client_secret = client_secret
        self.environment = environment
        self.base_url = self.ENVIRONMENTS.get(environment, self.ENVIRONMENTS['production'])
        self.token_url = f"{self.base_url}/v1/oauth2/token"
    
    def authenticate(self):
        """
        Authentification automatique via Client Credentials Grant
        Pas d'interaction utilisateur requise
        
        Returns:
            dict avec access_token, expires_in, etc.
        """
        if not self.client_id or not self.client_secret:
            raise Exception("Client ID et Client Secret requis")
        
        data = {
            'grant_type': 'client_credentials',
            'client_id': self.client_id,
            'client_secret': self.client_secret
        }
        
        try:
            response = requests.post(
                self.token_url,
                data=data,
                headers={'Content-Type': 'application/x-www-form-urlencoded'},
                timeout=30
            )
            
            if response.status_code == 200:
                token_data = response.json()
                # Ajouter l'expiration calculée et l'environnement
                token_data['expires_at'] = (
                    datetime.now() + timedelta(seconds=token_data.get('expires_in', 3600))
                ).isoformat()
                token_data['environment'] = self.environment
                token_data['base_url'] = self.base_url
                
                # Sauvegarder le token
                self.save_token(token_data)
                return token_data
            else:
                raise Exception(f"Erreur d'authentification: {response.status_code} - {response.text}")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Erreur de connexion à l'API Enedis: {e}")
    
    @classmethod
    def save_credentials(cls, client_id, client_secret, environment='production'):
        """
        Sauvegarder les credentials pour réutilisation
        
        Args:
            client_id: ID client
            client_secret: Secret client
            environment: 'production' ou 'sandbox'
        """
        try:
            with open(cls.CREDENTIALS_FILE, 'w') as f:
                json.dump({
                    'client_id': client_id,
                    'client_secret': client_secret,
                    'environment': environment
                }, f)
        except Exception as e:
            print(f"Erreur lors de la sauvegarde des credentials: {e}")
    
    @classmethod
    def load_credentials(cls):
        """
        Charger les credentials sauvegardés
        
        Returns:
            tuple (client_id, client_secret, environment) ou (None, None, 'production')
        """
        try:
            if os.path.exists(cls.CREDENTIALS_FILE):
                with open(cls.CREDENTIALS_FILE, 'r') as f:
                    creds = json.load(f)
                    return (
                        creds.get('client_id'), 
                        creds.get('client_secret'),
                        creds.get('environment', 'production')
                    )
        except Exception as e:
            print(f"Erreur lors du chargement des credentials: {e}")
        return None, None, 'production'
    
    @classmethod
    def clear_credentials(cls):
        """Supprimer les credentials sauvegardés"""
        try:
            if os.path.exists(cls.CREDENTIALS_FILE):
                os.remove(cls.CREDENTIALS_FILE)
        except Exception as e:
            print(f"Erreur lors de la suppression des credentials: {e}")
    
    def save_token(self, token_data):
        """
        Sauvegarder le token dans un fichier temporaire
        
        Args:
            token_data: Données du token à sauvegarder
        """
        try:
            with open(self.TOKEN_FILE, 'w') as f:
                json.dump(token_data, f)
        except Exception as e:
            print(f"Erreur lors de la sauvegarde du token: {e}")
    
    @staticmethod
    def load_token():
        """
        Charger le token depuis le fichier temporaire
        
        Returns:
            dict avec les données du token ou None
        """
        try:
            if os.path.exists(EnedisOAuth.TOKEN_FILE):
                with open(EnedisOAuth.TOKEN_FILE, 'r') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Erreur lors du chargement du token: {e}")
        return None
    
    @staticmethod
    def is_token_valid():
        """
        Vérifier si le token actuel est valide
        
        Returns:
            bool: True si le token est valide et non expiré
        """
        token_data = EnedisOAuth.load_token()
        if not token_data:
            return False
        
        # Vérifier l'expiration
        if 'expires_at' in token_data:
            expires_at = datetime.fromisoformat(token_data['expires_at'])
            # Considérer le token invalide 5 minutes avant l'expiration
            return datetime.now() < (expires_at - timedelta(minutes=5))
        
        return False
    
    @staticmethod
    def get_valid_token():
        """
        Obtenir un token valide (rafraîchit automatiquement si expiré)
        
        Returns:
            str: Access token valide ou None
        """
        token_data = EnedisOAuth.load_token()
        
        if not token_data:
            return None
        
        # Si le token est encore valide, le retourner
        if EnedisOAuth.is_token_valid():
            return token_data.get('access_token')
        
        # Token expiré - essayer de rafraîchir automatiquement
        client_id, client_secret, environment = EnedisOAuth.load_credentials()
        
        if client_id and client_secret:
            try:
                oauth = EnedisOAuth(client_id, client_secret, environment)
                new_token = oauth.authenticate()
                return new_token.get('access_token')
            except Exception as e:
                print(f"Erreur lors du rafraîchissement automatique: {e}")
        
        return None
    
    @staticmethod
    def get_base_url():
        """Obtenir l'URL de base de l'API depuis le token sauvegardé"""
        token_data = EnedisOAuth.load_token()
        if token_data and 'base_url' in token_data:
            return token_data['base_url']
        return EnedisOAuth.ENVIRONMENTS['production']
    
    @staticmethod
    def clear_token():
        """Supprimer le token sauvegardé"""
        try:
            if os.path.exists(EnedisOAuth.TOKEN_FILE):
                os.remove(EnedisOAuth.TOKEN_FILE)
        except Exception as e:
            print(f"Erreur lors de la suppression du token: {e}")
