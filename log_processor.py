import re
from datetime import datetime
from mappings import MappingsManager
from utils import Utils
from geolocation import GeolocationService
from config import config

class LogProcessor:
    def __init__(self, mappings_manager, geolocation_service, utils):
        self.mappings_manager = mappings_manager
        self.geolocation_service = geolocation_service
        self.utils = utils
        self.timestamp_pattern = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}\+\d{2}:\d{2}")

    def parse_timestamp(self, timestamp_str):
        """Convertit un timestamp en objet datetime."""
        return datetime.strptime(timestamp_str, "%Y-%m-%dT%H:%M:%S.%f%z")

    def analyze_and_split_logs(self, log_data, filename):
        """Analyse et sépare les logs en transactions et métriques."""
        lines = log_data.splitlines()
        if not lines:
            print("Fichier log vide ou format non reconnu.")
            return [], {"source": "unknown", "error_messages": [], "log_entries_201": []}

        first_line = lines[0]
        source = self.utils.extract_source_from_first_line(first_line)

        info_count = 0
        warn_count = 0
        error_count = 0
        error_messages = []
        pos_numbers = set()
        filtered_lines = []
        transactions = []
        current_transaction = []
        skip_line = False
        ack_count = 0
        nack_count = 0
        log_entries_201 = []

        card_type_dict = self.mappings_manager.get_card_type_dict()
        transaction_type_dict = self.mappings_manager.get_transaction_type_dict()
        bank_name_dict = self.mappings_manager.get_bank_name()

        i = 0
        while i < len(lines):
            line = lines[i]
            timestamp_match = self.timestamp_pattern.search(line)
            timestamp = timestamp_match.group() if timestamp_match else None

            log_type = None
            if "INFO" in line:
                info_count += 1
                log_type = "info"
            elif "WARN" in line:
                warn_count += 1
                log_type = "warn"
            elif "ERROR" in line:
                error_count += 1
                log_type = "error"
                error_parts = line.split("ERROR")
                if len(error_parts) > 1:
                    error_timestamp = self.parse_timestamp(timestamp) if timestamp else None
                    error_messages.append({
                        "message": error_parts[1].strip(),
                        "timestamp": error_timestamp.isoformat() if error_timestamp else None,
                        "source": source,
                        "filename": filename
                    })

            function = None
            if "Ack" in line:
                function = "ack"
                ack_count += 1
            elif "Nack" in line:
                function = "nack"
                nack_count += 1
            elif "POS" in line and ("initialized" in line or "Initialisation" in line):
                pos_match = re.search(r'POS (\d{8}) initialized', line)
                if pos_match:
                    function = "initialisation of pos"

            log_entries_201.append({
                "timestamp": timestamp,
                "type": log_type,
                "function": function,
                "source": source,
                "filename": filename
            })

            pos_match = re.search(r'POS (\d{8}) initialized', line)
            if pos_match:
                pos_numbers.add(pos_match.group(1))

            if not any([
                re.search(r'POS \d+', line),
                re.search(r'POS:\d+', line),
                "Initialisation response" in line,
                "Initialisation request" in line,
                "Table version request" in line,
                "ASCII" in line,
                "warn" in line,
            ]):
                if "PinOnline request" in line:
                    skip_line = True
                    i += 1
                    continue
                if skip_line and "PinOnline response" in line:
                    skip_line = False
                    i += 1
                    continue
                if skip_line:
                    i += 1
                    continue

                if "Risk management request" in line:
                    if current_transaction:
                        transactions.append(current_transaction)
                    current_transaction = [line]
                    filtered_lines.append(line)
                else:
                    if current_transaction:
                        current_transaction.append(line)
                        filtered_lines.append(line)
                        if any(x in line.lower() for x in ['ack', 'nack']):
                            transactions.append(current_transaction)
                            current_transaction = []
                    else:
                        filtered_lines.append(line)
            i += 1

        if current_transaction:
            transactions.append(current_transaction)

        transaction_details = []
        for idx, transaction in enumerate(transactions, 1):
            transaction_text = ''.join(transaction)
            transaction_id = "Non trouvé"
            id_match = re.search(r'Transaction identified as id=(\d+)', transaction_text)
            if id_match:
                transaction_id = id_match.group(1)

            protocol = "Card removed"
            protocol_match = re.search(r"Indication request using '([^']+)' protocol", transaction_text)
            if protocol_match:
                protocol = protocol_match.group(1)

            card_type = "Card removed"
            status = "Failed Transaction"
            trans_type = "Card removed"
            bank_ip = "no contact to bank"
            bank_name_value = "no contact to bank"
            CountryOfBank = None
            location = None
            if protocol == "Ahub":
                bank_ip = "Ahub"
                bank_name_value = "non contact to bank"
            else:
                ip_match = re.search(r"Try to connect to ([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+):[0-9]+", transaction_text)
                if ip_match:
                    for line in transaction:
                        if "AXIS >>> HOST" in line:
                            bank_ip = ip_match.group(1)
                            CountryOfBank = self.geolocation_service.get_country_name(bank_ip)
                            location = self.geolocation_service.get_country_location(CountryOfBank) if CountryOfBank else None
                            bank_name_value = bank_name_dict.get(bank_ip, "no contact to bank")
                            break

            first_timestamp = None
            last_timestamp = None
            first_line = transaction[0]
            first_timestamp_match = self.timestamp_pattern.search(first_line)
            if first_timestamp_match:
                first_timestamp = self.parse_timestamp(first_timestamp_match.group())

            last_line = transaction[-1]
            last_timestamp_match = self.timestamp_pattern.search(last_line)
            if last_timestamp_match:
                last_timestamp = self.parse_timestamp(last_timestamp_match.group())

            completion_time = None
            if first_timestamp and last_timestamp:
                completion_time = (last_timestamp - first_timestamp).total_seconds()

            host_to_axis_time = None
            axis_to_host_time = None
            if bank_ip != "no contact to bank":
                for line in transaction:
                    if "HOST >>> AXIS" in line:
                        timestamp_match = self.timestamp_pattern.search(line)
                        if timestamp_match:
                            host_to_axis_time = self.parse_timestamp(timestamp_match.group())
                    elif "AXIS >>> HOST" in line:
                        timestamp_match = self.timestamp_pattern.search(line)
                        if timestamp_match:
                            axis_to_host_time = self.parse_timestamp(timestamp_match.group())

            response_time = 0
            if host_to_axis_time and axis_to_host_time:
                response_time = (host_to_axis_time - axis_to_host_time).total_seconds()

            for line in transaction:
                if ("AXIS Recording request, Length" or "AXIS Risk management request") in line:
                    card_type = "Others"
                    found_card_type = False
                    for aid in card_type_dict.keys():
                        if aid in line:
                            card_type = card_type_dict[aid]
                            found_card_type = True
                            print(f"Carte identifiée: {aid} -> {card_type}")
                            break
                    if not found_card_type:
                        print("Aucune correspondance de carte trouvée dans la ligne:", line[:100])
                    found_trans_type = False
                    for type_code, (trans_status, trans_category) in transaction_type_dict.items():
                        if type_code in line:
                            status = trans_status
                            trans_type = trans_category
                            found_trans_type = True
                            print(f"Transaction identifiée: {type_code} -> {trans_status}, {trans_category}")
                            break
                    if not found_trans_type:
                        print("Aucune correspondance de type de transaction trouvée dans la ligne:", line[:100])
                    break

            transaction_details.append({
                "timestamp": last_timestamp.isoformat() if last_timestamp else None,
                "transaction_id": transaction_id,
                "protocol": protocol,
                "card_type": card_type,
                "status": status,
                "transaction_type": trans_type,
                "completion_time": float(round(completion_time, 2)) if completion_time is not None else None,
                "bank_ip": bank_ip,
                "bank_name": bank_name_value,
                "CountryOfBank": CountryOfBank,
                "location": location,
                "response_time": float(response_time) if response_time is not None else None,
                "source": source,
                "filename": filename
            })

        log_analysis = {
            "source": source,
            "request_counts": {
                "INFO": info_count,
                "WARN": warn_count,
                "ERROR": error_count
            },
            "error_messages": error_messages,
            "initialized_POS": {
                "list": sorted(list(pos_numbers)),
                "total_unique": len(pos_numbers)
            },
            "transactions_summary": {
                "total_transactions": len(transactions),
                "recordings": {
                    "successful": ack_count,
                    "Failed Transaction": nack_count,
                    "success_rate": float(ack_count / (ack_count + nack_count) * 500) if (ack_count + nack_count) > 0 else 0.0
                }
            },
            "log_entries_201": log_entries_201
        }

        return transaction_details, log_analysis

    def is_transaction_line(self, line):
        """Détermine si une ligne fait partie d'une transaction."""
        non_transaction_markers = [
            r'POS \d+',
            r'POS:\d+',
            "Initialisation response",
            "Initialisation request",
            "Table version request",
            "ASCII",
            "warn"
        ]
        for marker in non_transaction_markers:
            if re.search(marker, line):
                return False
        if "PinOnline request" in line or "PinOnline response" in line:
            return False
        return True

    def is_transaction_start(self, line):
        """Vérifie si la ligne est le début d'une transaction."""
        return "Risk management request" in line and self.is_transaction_line(line)

    def is_transaction_end(self, line):
        """Vérifie si la ligne est la fin d'une transaction."""
        return any(x in line.lower() for x in ['ack', 'nack']) and self.is_transaction_line(line)

    def process_single_line(self, line, source, filename):
        """Traite une seule ligne de log qui n'appartient pas à une transaction."""
        timestamp_match = self.timestamp_pattern.search(line)
        timestamp = timestamp_match.group() if timestamp_match else None

        log_type = None
        function = None
        error_message = None

        if "INFO" in line:
            log_type = "info"
        elif "WARN" in line:
            log_type = "warn"
        elif "ERROR" in line:
            log_type = "error"
            error_parts = line.split("ERROR")
            if len(error_parts) > 1:
                error_timestamp = self.parse_timestamp(timestamp) if timestamp else None
                error_message = {
                    "message": error_parts[1].strip(),
                    "timestamp": error_timestamp.isoformat() if error_timestamp else None,
                    "source": source,
                    "filename": filename
                }

        if "Ack" in line:
            function = "ack"
        elif "Nack" in line:
            function = "nack"
        elif "POS" in line and ("initialized" in line or "Initialisation" in line):
            function = "initialisation of pos"

        log_entry = {
            "timestamp": timestamp,
            "type": log_type,
            "function": function,
            "source": source,
            "filename": filename
        }

        return log_entry, error_message