import os
from elasticsearch import Elasticsearch, AuthenticationException

class Config:
    def __init__(self):
        self.mappings_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mappings.json")
        self.es = self._initialize_elasticsearch()

    def _initialize_elasticsearch(self):
        try:
            es = Elasticsearch(
                ["https://localhost:9200"],
                basic_auth=('elastic', 'yuQsl7nfqs4pJzWG+Wnv'),
                ca_certs="/home/medamine/pfe/pfe-script/log-prod/http_ca.crt"
            )
            if es.ping():
                print("Connexion à Elasticsearch Successful Transaction.")
                return es
            else:
                print("Impossible de se connecter à Elasticsearch.")
                exit(1)
        except AuthenticationException as e:
            print(f"Erreur d'authentification : {str(e)}")
            exit(1)
        except Exception as e:
            print(f"Erreur de connexion à Elasticsearch : {str(e)}")
            exit(1)

config = Config()