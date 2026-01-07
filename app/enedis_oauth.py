"""
Gestion de l'authentification OAuth2 avec Enedis
"""
import requests
import json
import os
from datetime import datetime, timedelta
from urllib.parse import urlencode, parse_qs, urlparse

class EnedisOAuth:
    """Gestionnaire OAuth2 pour l'API Enedis"""
    
    AUTH_URL = "https://gw.hml.api.enedis.fr/v1/oauth2/authorize"
    TOKEN_URL = "https://gw.hml.api.enedis.fr/v1/oauth2/token"
    TOKEN_FILE = "/tmp/enedis_token.json"
    
    def __init__(self, client_id=None, client_secret=None, redirect_uri=None):
        """
        Initialiser le gestionnaire OAuth
        
        Args:
            client_id: ID client de l'application Enedis
            client_secret: Secret client de l'application
            redirect_uri: URI de redirection configurée
        """
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
    
    def get_authorization_url(self):
        """
        Générer l'URL d'autorisation Enedis
        
        Returns:
            URL complète pour l'autorisation
        """
        params = {
            'response_type': 'code',
            'client_id': self.client_id,
            'redirect_uri': self.redirect_uri,
            'scope': 'openid'
        }
        return f"{self.AUTH_URL}?{urlencode(params)}"
    
    def exchange_code_for_token(self, authorization_code):
        """
        Échanger le code d'autorisation contre un access token
        
        Args:
            authorization_code: Code reçu après autorisation
            
        Returns:
            dict avec access_token, refresh_token, expires_in, etc.
        """
        data = {
            'grant_type': 'authorization_code',
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'code': authorization_code,
            'redirect_uri': self.redirect_uri
        }
        
        try:
            response = requests.post(
                self.TOKEN_URL,
                data=data,
                headers={'Content-Type': 'application/x-www-form-urlencoded'},
                timeout=30
            )
            
            if response.status_code == 200:
                token_data = response.json()
                # Ajouter l'expiration calculée
                token_data['expires_at'] = (
                    datetime.now() + timedelta(seconds=token_data.get('expires_in', 3600))
                ).isoformat()
                
                # Sauvegarder le token
                self.save_token(token_data)
                return token_data
            else:
                raise Exception(f"Erreur lors de l'échange du code: {response.status_code} - {response.text}")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Erreur de connexion: {e}")
    
    def refresh_access_token(self, refresh_token):
        """
        Rafraîchir l'access token avec le refresh token
        
        Args:
            refresh_token: Token de rafraîchissement
            
        Returns:
            dict avec le nouveau access_token
        """
        data = {
            'grant_type': 'refresh_token',
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'refresh_token': refresh_token
        }
        
        try:
            response = requests.post(
                self.TOKEN_URL,
                data=data,
                headers={'Content-Type': 'application/x-www-form-urlencoded'},
                timeout=30
            )
            
            if response.status_code == 200:
                token_data = response.json()
                token_data['expires_at'] = (
                    datetime.now() + timedelta(seconds=token_data.get('expires_in', 3600))
                ).isoformat()
                
                # Sauvegarder le nouveau token
                self.save_token(token_data)
                return token_data
            else:
                raise Exception(f"Erreur lors du refresh: {response.status_code} - {response.text}")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Erreur de connexion: {e}")
    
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
        Obtenir un token valide (recharge si nécessaire)
        
        Returns:
            str: Access token valide ou None
        """
        token_data = EnedisOAuth.load_token()
        
        if not token_data:
            return None
        
        # Si le token est encore valide
        if EnedisOAuth.is_token_valid():
            return token_data.get('access_token')
        
        # Si on a un refresh token, essayer de rafraîchir
        if 'refresh_token' in token_data:
            try:
                # Note: on ne peut pas rafraîchir sans client_id/secret
                # L'utilisateur devra se ré-authentifier
                pass
            except:
                pass
        
        return None
    
    @staticmethod
    def clear_token():
        """Supprimer le token sauvegardé"""
        try:
            if os.path.exists(EnedisOAuth.TOKEN_FILE):
                os.remove(EnedisOAuth.TOKEN_FILE)
        except Exception as e:
            print(f"Erreur lors de la suppression du token: {e}")
