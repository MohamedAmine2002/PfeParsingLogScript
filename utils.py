import re
import os

class Utils:
    def get_base_filename(self, file_path):
        """Extrait le nom de base du fichier sans extension."""
        filename = os.path.basename(file_path)
        if filename.endswith('.tar.xz'):
            return filename[:-7]
        elif filename.endswith('.log'):
            return filename[:-4]
        return filename

    def extract_source_from_first_line(self, first_line):
        """
        Extrait la source principale (ex : 'axis-ww11') à partir de la première ligne du fichier log.
        """
        source_pattern = re.compile(
            r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}\+\d{2}:\d{2}\s+([^\s]+)"
        )
        match = source_pattern.match(first_line)
        if match:
            full_source = match.group(1)  # ex: 'axis-ww11-trx01-par1'
            # Extraire seulement la partie "axis-ww11"
            source_parts = full_source.split('-')
            if len(source_parts) >= 2:
                return '-'.join(source_parts[:2])
            return full_source  # fallback si nom inattendu
        return None
