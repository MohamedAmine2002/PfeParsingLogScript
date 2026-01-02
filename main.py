from mappings import MappingsManager
from geolocation import GeolocationService
from log_processor import LogProcessor
from elasticsearch_ops import ElasticsearchClient
from file_handler import FileProcessor
from monitor import LogMonitor
from utils import Utils
from config import config

if __name__ == "__main__":
    utils = Utils()
    mappings_manager = MappingsManager(config.mappings_file_path)
    geolocation_service = GeolocationService()
    log_processor = LogProcessor(mappings_manager, geolocation_service, utils)
    es_client = ElasticsearchClient(config.es)
    file_processor = FileProcessor(log_processor, es_client, utils)
    log_monitor = LogMonitor(log_processor, es_client, file_processor, utils)

    log_directories = [
        "/home/medamine/version final/ww11",
    ]
    log_monitor.start_monitoring(log_directories)