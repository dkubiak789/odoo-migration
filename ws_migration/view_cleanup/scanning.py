import os
import re

class XmlIdScanner:
    """Scans addons paths for XML files and extracts record XML IDs."""

    def __init__(self, fs_reader):
        """
        :param fs_reader: callable(path) -> text, extracted to ease testing/mocking
        """
        self._fs_reader = fs_reader

    def _normalize_addons_paths(self, addons_paths):
        """Return a list of filesystem paths from config['addons_path']."""
        if isinstance(addons_paths, str):
            return [p.strip() for p in addons_paths.split(',') if p.strip()]
        return list(addons_paths or [])

    def scan_xml_ids(self, addons_paths) -> set[str]:
        """Return set of XML IDs found in XML data files on disk."""
        xml_ids = set()
        paths = self._normalize_addons_paths(addons_paths)

        for path in paths:
            for root, dirs, files in os.walk(path):
                for fname in files:
                    if fname.endswith('.xml'):
                        fullpath = os.path.join(root, fname)
                        # Safe UTF-8 reading: avoid crashes on bad bytes.
                        with open(fullpath, 'r', encoding='utf-8', errors='replace') as f:
                            text = f.read()
                            xml_ids.update(
                                re.findall(r'<record[^>]*id="([^"]+)"', text)
                            )
        return xml_ids
