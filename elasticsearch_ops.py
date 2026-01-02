from config import config

class ElasticsearchClient:
    def __init__(self, es):
        self.es = es

    def send_to_elasticsearch(self, transactions, log_analysis, filename):
        """Envoie les données dans les 3 index Elasticsearch."""
        source = log_analysis.get("source", "unknown")

        # Index 101 : transactions_details
        if transactions:
            for transaction in transactions:
                transaction["source"] = source
                transaction["filename"] = filename
                self.es.index(index="101", document=transaction)
            print(f"✅ {len(transactions)} transactions envoyées à l'index 'transactions_details'.")
        else:
            print("⚠ Aucune transaction à envoyer.")

        # Index 201 : log_entries
        if "log_entries_201" in log_analysis:
            for entry in log_analysis["log_entries_201"]:
                entry["filename"] = filename
                self.es.index(index="201", document=entry)
            print(f"✅ {len(log_analysis['log_entries_201'])} entrées de log envoyées à l'index 'log_entries'.")
        else:
            print("⚠ Aucune entrée de log à envoyer.")

        # Index 401 : error_messages
        if "error_messages" in log_analysis:
            for error in log_analysis["error_messages"]:
                error["source"] = source
                error["filename"] = filename
                self.es.index(index="401", document=error)
            print(f"✅ {len(log_analysis['error_messages'])} messages d'erreur envoyés à l'index 'error_messages'.")
        else:
            print("⚠ Aucun message d'erreur à envoyer.")

    def delete_documents_by_filename(self, filename):
        """Supprime tous les documents avec le champ filename donné dans tous les index."""
        indexes = ["101", "201", "401"]
        for index in indexes:
            try:
                query = {
                    "query": {
                        "term": {
                            "filename.keyword": filename
                        }
                    }
                }
                self.es.delete_by_query(index=index, body=query)
                print(f"✅ Documents avec filename={filename} supprimés de l'index {index}")
            except Exception as e:
                print(f"⚠ Erreur lors de la suppression des documents dans l'index {index}: {str(e)}")