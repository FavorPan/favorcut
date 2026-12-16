import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceMetadataTests(unittest.TestCase):
    def test_private_reference_marker_is_not_a_served_media_path(self):
        routes = json.loads((ROOT / 'library/routes.json').read_text())
        self.assertNotIn('[PRIVATE_REFERENCE]', routes.values())
        for item in json.loads((ROOT / 'library/catalog.json').read_text())['items']:
            for preview in item.get('previews', []):
                if preview.get('videoUrl'):
                    self.assertIn(preview['videoUrl'], routes)
            for source in item['sources']:
                self.assertTrue((ROOT / routes[source['url']]).is_file(), item['id'])


if __name__ == '__main__':
    unittest.main()
