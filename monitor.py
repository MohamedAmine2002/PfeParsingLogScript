import time
import os
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from utils import Utils
from log_processor import LogProcessor
from elasticsearch_ops import ElasticsearchClient
from file_handler import FileProcessor
from config import config

class LogFileHandler(FileSystemEventHandler):
    def __init__(self, log_processor, es_client, file_processor, utils):
        self.log_processor = log_processor
        self.es_client = es_client
        self.file_processor = file_processor
        self.utils = utils
        self.file_positions = {}
        self.processed_tars = set()
        self.transaction_buffers = {}
        self.transaction_in_progress = {}
        self.file_sources = {}
        self.file_basenames = {}

    def get_file_source(self, file_path):
        if file_path in self.file_sources:
            return self.file_sources[file_path]
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
                first_line = file.readline().strip()
                source = self.utils.extract_source_from_first_line(first_line)
                if source:
                    self.file_sources[file_path] = source
                    return source
        except Exception as e:
            print(f"Erreur lors de la détermination de la source pour {file_path}: {str(e)}")
        return "unknown"

    def get_file_basename(self, file_path):
        if file_path in self.file_basenames:
            return self.file_basenames[file_path]
        basename = self.utils.get_base_filename(file_path)
        self.file_basenames[file_path] = basename
        return basename

    def process_buffer(self, file_path):
        if file_path in self.transaction_buffers and self.transaction_buffers[file_path]:
            buffer_lines = self.transaction_buffers[file_path]
            if buffer_lines:
                print(f"Traitement d'une transaction complète de {len(buffer_lines)} lignes pour {file_path}")
                buffer_text = "\n".join(buffer_lines)
                source = self.get_file_source(file_path)
                filename = self.get_file_basename(file_path)
                transaction_details, log_analysis = self.log_processor.analyze_and_split_logs(buffer_text, filename)
                log_analysis["source"] = source
                self.es_client.send_to_elasticsearch(transaction_details, log_analysis, filename)
                self.transaction_buffers[file_path] = []
                self.transaction_in_progress[file_path] = False

    def on_modified(self, event):
        if not event.is_directory and event.src_path.endswith('.log'):
            file_path = event.src_path
            last_pos = self.file_positions.get(file_path, 0)
            if file_path not in self.transaction_buffers:
                self.transaction_buffers[file_path] = []
            if file_path not in self.transaction_in_progress:
                self.transaction_in_progress[file_path] = False
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
                    file.seek(last_pos)
                    line = file.readline()
                    while line:
                        line = line.rstrip('\n')
                        if self.log_processor.is_transaction_line(line):
                            if self.log_processor.is_transaction_start(line):
                                if self.transaction_in_progress[file_path]:
                                    self.process_buffer(file_path)
                                self.transaction_buffers[file_path] = [line]
                                self.transaction_in_progress[file_path] = True
                            elif self.transaction_in_progress[file_path]:
                                self.transaction_buffers[file_path].append(line)
                                if self.log_processor.is_transaction_end(line):
                                    self.process_buffer(file_path)
                            else:
                                source = self.get_file_source(file_path)
                                filename = self.get_file_basename(file_path)
                                log_entry, error_message = self.log_processor.process_single_line(line, source, filename)
                                self.es_client.es.index(index="201", document=log_entry)
                                if error_message:
                                    self.es_client.es.index(index="401", document=error_message)
                        else:
                            source = self.get_file_source(file_path)
                            filename = self.get_file_basename(file_path)
                            log_entry, error_message = self.log_processor.process_single_line(line, source, filename)
                            self.es_client.es.index(index="201", document=log_entry)
                            if error_message:
                                self.es_client.es.index(index="401", document=error_message)
                        line = file.readline()
                    current_position = file.tell()
                    self.file_positions[file_path] = current_position
                print(f"Mise à jour détectée et traitée pour {file_path}")
            except Exception as e:
                print(f"Erreur lors de la lecture du fichier {file_path}: {str(e)}")

    def on_created(self, event):
        if not event.is_directory:
            file_path = event.src_path
            if file_path.endswith('.log'):
                self.file_positions[file_path] = 0
                self.transaction_buffers[file_path] = []
                self.transaction_in_progress[file_path] = False
                self.on_modified(event)
                print(f"Nouveau fichier log détecté et traité: {file_path}")
            elif file_path.endswith('.tar.xz') and file_path not in self.processed_tars:
                self.processed_tars.add(file_path)
                self.file_processor.extract_and_process_tarfile(file_path)
                print(f"Nouvelle archive détectée et traitée: {file_path}")

    def on_deleted(self, event):
        if not event.is_directory:
            file_path = event.src_path
            if file_path.endswith('.log') or file_path.endswith('.tar.xz'):
                filename = self.utils.get_base_filename(file_path)
                print(f"Fichier supprimé détecté: {file_path}")
                print(f"Suppression des documents avec filename={filename} dans Elasticsearch")
                self.es_client.delete_documents_by_filename(filename)

class LogMonitor:
    def __init__(self, log_processor, es_client, file_processor, utils):
        self.log_processor = log_processor
        self.es_client = es_client
        self.file_processor = file_processor
        self.utils = utils

    def start_monitoring(self, log_dirs):
        """Démarre la surveillance des répertoires de logs."""
        handler = LogFileHandler(self.log_processor, self.es_client, self.file_processor, self.utils)
        handler = self.file_processor.process_all_existing_files(log_dirs, handler)
        observers = []
        for log_dir in log_dirs:
            observer = Observer()
            observer.schedule(handler, path=log_dir, recursive=False)
            observer.start()
            observers.append(observer)
            print(f"Surveillance démarrée pour le répertoire: {log_dir}")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            for observer in observers:
                observer.stop()
        for observer in observers:
            observer.join()