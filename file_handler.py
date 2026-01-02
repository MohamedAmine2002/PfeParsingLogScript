import os
import tarfile
import glob
from utils import Utils
from log_processor import LogProcessor
from elasticsearch_ops import ElasticsearchClient
from config import config

class FileProcessor:
    def __init__(self, log_processor, es_client, utils):
        self.log_processor = log_processor
        self.es_client = es_client
        self.utils = utils

    def process_log_file(self, file_path, last_position=0):
        """Traite un fichier log et retourne la dernière position lue."""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
                file.seek(last_position)
                log_data = file.read()
                current_position = file.tell()

                if log_data:
                    filename = self.utils.get_base_filename(file_path)
                    transaction_details, log_analysis = self.log_processor.analyze_and_split_logs(log_data, filename)
                    if transaction_details or log_analysis["log_entries_201"]:
                        self.es_client.send_to_elasticsearch(transaction_details, log_analysis, filename)

                return current_position
        except Exception as e:
            print(f"Erreur lors de la lecture du fichier {file_path}: {str(e)}")
            return last_position

    def extract_and_process_tarfile(self, tar_file_path):
        """Extrait et traite un fichier tar.xz."""
        try:
            temp_dir = os.path.join(os.path.dirname(tar_file_path), "temp_extract")
            os.makedirs(temp_dir, exist_ok=True)

            with tarfile.open(tar_file_path, "r:xz") as tar:
                tar.extractall(path=temp_dir)

            base_filename = self.utils.get_base_filename(tar_file_path)
            for log_file in glob.glob(os.path.join(temp_dir, "*.log")):
                print(f"Traitement du fichier extrait: {log_file}")
                self.process_log_file(log_file)

            for file in os.listdir(temp_dir):
                os.remove(os.path.join(temp_dir, file))
            os.rmdir(temp_dir)

            print(f"Traitement de l'archive {tar_file_path} terminé")
        except Exception as e:
            print(f"Erreur lors du traitement de l'archive {tar_file_path}: {str(e)}")

    def process_all_existing_files(self, log_dirs, handler):
        """Traite tous les fichiers existants lors du démarrage."""
        for log_dir in log_dirs:
            print(f"Traitement des fichiers existants dans {log_dir}")

            for tar_file in glob.glob(os.path.join(log_dir, "*.tar.xz")):
                handler.processed_tars.add(tar_file)
                self.extract_and_process_tarfile(tar_file)

            for log_file in glob.glob(os.path.join(log_dir, "*.log")):
                print(f"Traitement du fichier existant: {log_file}")
                new_pos = self.process_log_file(log_file, 0)
                handler.file_positions[log_file] = new_pos
                handler.transaction_buffers[log_file] = []
                handler.transaction_in_progress[log_file] = False

                with open(log_file, 'r', encoding='utf-8', errors='ignore') as file:
                    first_line = file.readline().strip()
                    source = self.utils.extract_source_from_first_line(first_line)
                    if source:
                        handler.file_sources[log_file] = source
                handler.file_basenames[log_file] = self.utils.get_base_filename(log_file)

        return handler