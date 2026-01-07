"""
Module pour interagir avec l'API Enedis et récupérer les données de consommation
"""
import requests
from datetime import datetime, timedelta
import pandas as pd
import time
from typing import List, Tuple, Dict, Optional

class EnedisAPI:
    """Classe pour gérer les appels à l'API Enedis"""
    
    BASE_URL = "https://ext.prod-lh.enedis.fr/api_prd_ext/v1"
    
    def __init__(self, access_token: str, prm: str):
        """
        Initialiser la connexion à l'API Enedis
        
        Args:
            access_token: Token d'accès à l'API Enedis
            prm: Numéro PRM (Point de Référence et Mesure) - 14 chiffres
        """
        self.access_token = access_token
        self.prm = prm
        self.headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
    
    def get_consumption_load_curve(self, start_date: datetime, end_date: datetime) -> Optional[pd.DataFrame]:
        """
        Récupérer la courbe de charge (consommation horaire)
        
        Args:
            start_date: Date de début
            end_date: Date de fin (max 7 jours après start_date)
            
        Returns:
            DataFrame avec les colonnes datetime et consumption_kwh
        """
        # Formater les dates au format attendu par l'API
        start_str = start_date.strftime('%Y-%m-%d')
        end_str = end_date.strftime('%Y-%m-%d')
        
        url = f"{self.BASE_URL}/metering_data_clc/consumption_load_curve"
        
        params = {
            'usage_point_id': self.prm,
            'start': start_str,
            'end': end_str
        }
        
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                
                # Extraire les données de consommation
                if 'meter_reading' in data and 'interval_reading' in data['meter_reading']:
                    readings = data['meter_reading']['interval_reading']
                    
                    # Convertir en DataFrame
                    df_data = []
                    for reading in readings:
                        # L'API Enedis retourne les dates au format ISO 8601
                        dt = datetime.fromisoformat(reading['date'].replace('Z', '+00:00'))
                        # Convertir en heure locale (enlever le timezone)
                        dt = dt.replace(tzinfo=None)
                        
                        # La valeur est en Wh, convertir en kWh
                        consumption = float(reading['value']) / 1000.0
                        
                        df_data.append({
                            'datetime': dt,
                            'consumption_kwh': consumption
                        })
                    
                    return pd.DataFrame(df_data)
                else:
                    print(f"Aucune donnée disponible pour la période {start_str} à {end_str}")
                    return None
            
            elif response.status_code == 429:
                # Rate limiting
                print("Trop de requêtes, pause de 60 secondes...")
                time.sleep(60)
                return None
            
            elif response.status_code == 401:
                raise Exception("Token d'accès invalide ou expiré")
            
            elif response.status_code == 404:
                print(f"PRM {self.prm} non trouvé")
                return None
            
            else:
                print(f"Erreur API Enedis: {response.status_code} - {response.text}")
                return None
                
        except requests.exceptions.Timeout:
            print("Timeout lors de la requête à l'API Enedis")
            return None
        except requests.exceptions.RequestException as e:
            print(f"Erreur de connexion: {e}")
            return None
    
    def fetch_data_by_weeks(self, start_date: datetime, end_date: datetime, 
                           missing_ranges: List[Tuple[datetime, datetime]] = None,
                           progress_callback=None) -> pd.DataFrame:
        """
        Récupérer les données par périodes d'une semaine
        
        Args:
            start_date: Date de début
            end_date: Date de fin (aujourd'hui)
            missing_ranges: Liste optionnelle des plages manquantes à récupérer
            progress_callback: Fonction de callback pour le suivi de progression
            
        Returns:
            DataFrame avec toutes les données récupérées
        """
        all_data = []
        
        if missing_ranges:
            # Si on a des plages manquantes spécifiques, les traiter
            ranges_to_fetch = missing_ranges
        else:
            # Sinon, découper toute la période en semaines
            ranges_to_fetch = []
            current_start = start_date
            while current_start < end_date:
                current_end = min(current_start + timedelta(days=7), end_date)
                ranges_to_fetch.append((current_start, current_end))
                current_start = current_end + timedelta(hours=1)
        
        total_ranges = len(ranges_to_fetch)
        
        for idx, (range_start, range_end) in enumerate(ranges_to_fetch):
            # Limiter à 7 jours maximum par requête
            if (range_end - range_start).days > 7:
                # Découper en périodes de 7 jours
                temp_start = range_start
                while temp_start < range_end:
                    temp_end = min(temp_start + timedelta(days=7), range_end)
                    
                    df = self.get_consumption_load_curve(temp_start, temp_end)
                    if df is not None and len(df) > 0:
                        all_data.append(df)
                    
                    # Pause entre les requêtes pour éviter le rate limiting
                    time.sleep(2)
                    
                    temp_start = temp_end + timedelta(hours=1)
            else:
                df = self.get_consumption_load_curve(range_start, range_end)
                if df is not None and len(df) > 0:
                    all_data.append(df)
                
                # Pause entre les requêtes
                time.sleep(2)
            
            # Callback de progression
            if progress_callback:
                progress_percent = ((idx + 1) / total_ranges) * 100
                progress_callback(progress_percent, idx + 1, total_ranges)
        
        # Combiner tous les DataFrames
        if all_data:
            final_df = pd.concat(all_data, ignore_index=True)
            # Trier par date et supprimer les doublons
            final_df = final_df.sort_values('datetime').drop_duplicates(subset=['datetime'])
            return final_df
        else:
            return pd.DataFrame(columns=['datetime', 'consumption_kwh'])
    
    def fetch_last_3_years(self, missing_ranges: List[Tuple[datetime, datetime]] = None,
                          progress_callback=None) -> pd.DataFrame:
        """
        Récupérer les données des 3 dernières années
        
        Args:
            missing_ranges: Liste optionnelle des plages manquantes
            progress_callback: Fonction de callback pour le suivi
            
        Returns:
            DataFrame avec les données récupérées
        """
        end_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        start_date = end_date - timedelta(days=3*365)  # 3 ans
        
        return self.fetch_data_by_weeks(start_date, end_date, missing_ranges, progress_callback)
