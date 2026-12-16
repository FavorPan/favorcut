import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class PortableTests(unittest.TestCase):
    def test_active_catalog_keeps_local_sources_and_no_member_wall(self):
        d = json.loads((ROOT / 'library/catalog.json').read_text())
        routes = json.loads((ROOT / 'library/routes.json').read_text())
        items = d['items']
        self.assertEqual(len(items), 101)
        for i in items:
            self.assertFalse(i.get('archivedFromSkill'))
            self.assertNotIn('earlyAccess', i)
            self.assertEqual(i.get('access'), 'public')
            self.assertTrue(i['sources'], i['id'])
            for source in i['sources']:
                self.assertIn(source['url'], routes)
                self.assertTrue((ROOT / routes[source['url']]).is_file(), i['label'])

    def test_collection_lookup_and_archive_filter(self):
        data = json.loads(subprocess.check_output([sys.executable, str(ROOT / 'scripts/catalog.py'), '--collection', 'screen-camera-selected-20261007', '--limit', '10']))
        self.assertEqual(data['count'], 5)
        archived = json.loads(subprocess.check_output([sys.executable, str(ROOT / 'scripts/catalog.py'), '--status', 'archived', '--limit', '1']))
        self.assertEqual(archived['count'], 0)
        alias = json.loads(subprocess.check_output([sys.executable, str(ROOT / 'scripts/catalog.py'), '--id', 'SP021', '--full']))
        self.assertEqual(alias['entries'][0]['label'], '109-05-v2')

    def test_declared_routes_stay_inside_repository(self):
        for name in json.loads((ROOT / 'library/routes.json').read_text()).values():
            self.assertFalse(Path(name).is_absolute())
            self.assertTrue((ROOT / name).resolve().is_relative_to(ROOT))

    def test_catalog_query_and_skill_entry_match(self):
        args = ['--id', 'CAM01', '--status', 'all', '--full']
        a = subprocess.check_output([sys.executable, str(ROOT / 'scripts/catalog.py'), *args])
        b = subprocess.check_output([sys.executable, str(ROOT / 'skills/favorcut-video/scripts/references.py'), *args])
        self.assertEqual(json.loads(a), json.loads(b))
        self.assertEqual(json.loads(a)['count'], 1)

    def test_quarantined_media_is_never_served(self):
        m = module('library_server')
        self.assertIsNone(m.media_file({'status': 'quarantined', 'sha256': '0' * 64, 'size': 1}))


if __name__ == '__main__':
    unittest.main()
