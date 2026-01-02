import requests
from geopy.geocoders import Nominatim
from iso3166 import countries

class GeolocationService:
    def __init__(self):
        self.geolocator = Nominatim(user_agent="geo_country_locator")

    def get_country_location(self, country_name):
        """Obtient les coordonnées géographiques d'un pays."""
        try:
            location = self.geolocator.geocode(country_name)
            if location:
                return {"lat": location.latitude, "lon": location.longitude}
            else:
                return None
        except Exception as e:
            print(f"Erreur de géocodage pour '{country_name}': {e}")
            return None

    def get_country_name(self, ip):
        """Obtient le nom du pays à partir d'une adresse IP."""
        url = f"https://ipinfo.io/{ip}/json"
        response = requests.get(url)
        if response.status_code == 200:
            data = response.json()
            country_code = data.get("country")
            if country_code:
                return countries.get(country_code).name
            else:
                return "Pays non trouvé"
        else:
            return f"Erreur : {response.status_code}"