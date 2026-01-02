import os
import json
from config import config

class MappingsManager:
    def __init__(self, json_file_path):
        self.json_file_path = json_file_path
        self.last_modified_time = 0
        self.mappings = {}
        self.load_mappings()

    def load_mappings(self):
        """Charge les mappings depuis un fichier JSON."""
        try:
            if not os.path.exists(self.json_file_path):
                default_mappings = {
                    "card_type_dict": {
                        "a0 00 00 00 03": "Visa",
                        "a0 00 00 00 04": "MasterCard",
                        "a0 00 00 00 25": "American Express",
                        "a0 00 00 00 65": "JCB (Japan Credit Bureau)",
                        "a0 00 00 00 99": "Carte Bancaire (CB)",
                        "a0 00 00 01 21 10": "UnionPay",
                        "a0 00 00 00 03 10 10": "Visa Electron",
                        "a0 00 00 00 04 30 60": "Maestro",
                        "a0 00 00 00 04 60 00": "MasterCard Debit",
                        "a0 00 00 00 03 20 10": "Visa Interlink"
                    },
                    "transaction_type_dict": {
                        "40 00 20 17 00 06 30 30 30 30 30 30": ["Successful Transaction", "sale"],
                        "40 00 20 17 00 06 32 30 30 30 30 30": ["Successful Transaction", "refund"],
                        "40 00 20 17 00 06 35 36 30 30 30 30": ["Successful Transaction", "cancel sale"],
                        "40 00 20 17 00 06 35 36 32 30 30 30": ["Successful Transaction", "cancel refund"],
                        "40 00 20 17 00 06 35 37 30 30 30 30": ["Failed Transaction", "sale"],
                        "40 00 20 17 00 06 35 37 32 30 30 30": ["Failed Transaction", "refund"]
                    }
                }
                with open(self.json_file_path, 'w') as f:
                    json.dump(default_mappings, f, indent=4)
                print(f"Fichier de mappings créé à {self.json_file_path}")

            current_mod_time = os.path.getmtime(self.json_file_path)
            if current_mod_time > self.last_modified_time:
                with open(self.json_file_path, 'r') as f:
                    self.mappings = json.load(f)
                if "transaction_type_dict" in self.mappings:
                    for key, value in self.mappings["transaction_type_dict"].items():
                        if isinstance(value, list) and len(value) == 2:
                            self.mappings["transaction_type_dict"][key] = tuple(value)
                self.last_modified_time = current_mod_time
                print(f"Mappings chargés depuis {self.json_file_path}")
                return True
            return False
        except Exception as e:
            print(f"Erreur lors du chargement des mappings : {str(e)}")
            return False

    def get_card_type_dict(self):
        """Retourne le dictionnaire des types de carte."""
        changed = self.load_mappings()
        if changed:
            print("Dictionnaire de types de carte mis à jour")
        dict_result = self.mappings.get("card_type_dict", {})
        print(f"Nombre d'entrées dans card_type_dict: {len(dict_result)}")
        return dict_result

    def get_transaction_type_dict(self):
        """Retourne le dictionnaire des types de transaction."""
        changed = self.load_mappings()
        if changed:
            print("Dictionnaire de types de transaction mis à jour")
        dict_result = self.mappings.get("transaction_type_dict", {})
        print(f"Nombre d'entrées dans transaction_type_dict: {len(dict_result)}")
        return dict_result

    def get_bank_name(self):
        """Retourne le dictionnaire des noms de banque."""
        changed = self.load_mappings()
        if changed:
            print("Dictionnaire des noms de banque mis à jour")
        dict_result = self.mappings.get("bank_name", {})
        print(f"Nombre d'entrées dans bank_name: {len(dict_result)}")
        return dict_result