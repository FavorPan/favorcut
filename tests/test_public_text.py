import importlib.util
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('public_text', ROOT / 'scripts/check_public_text.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PublicTextTests(unittest.TestCase):
    def test_ignores_encoded_data_and_dependency_checksums(self):
        text = 'data:image/png;base64,TGVnYWN5TmFtZQ== "integrity": "sha512-LegacyName"'
        self.assertNotIn('LegacyName', module.searchable(text))

    def test_keeps_real_source_and_license_text_searchable(self):
        text = '// Copyright LegacyName\nconst label = "LegacyName";'
        self.assertEqual(module.searchable(text), text)

    def test_active_templates_and_examples_stay_clean_of_private_leftovers(self):
        targets = [
            ROOT / 'skills/favorcut-video/templates/episode-skeleton/README.md',
            ROOT / 'skills/favorcut-video/templates/episode-skeleton/episode.example.json',
            ROOT / 'skills/favorcut-video/templates/episode-skeleton/render/bgm-plan.json',
            ROOT / 'skills/favorcut-video/templates/episode-skeleton/render/final.py',
            ROOT / 'skills/favorcut-video/templates/episode-skeleton/render/local.sh',
            ROOT / 'skills/favorcut-video/templates/episode-skeleton/render/loudness.py',
            ROOT / 'skills/favorcut-video/templates/episode-skeleton/tools/push_keyframes.py',
            ROOT / 'skills/favorcut-video/templates/episode-skeleton/tools/stills.mjs',
            ROOT / 'skills/favorcut-video/templates/episode-skeleton/src/lib/SmileySubtitle.tsx',
            ROOT / 'skills/favorcut-video/templates/component-kit/BRIEF.md',
            ROOT / 'skills/favorcut-video/templates/component-kit/review/server.py',
            ROOT / 'skills/favorcut-video/templates/review-app/server.mjs',
        ]
        examples_dir = ROOT / 'examples'
        if examples_dir.exists():
            for p in examples_dir.rglob('*'):
                if p.is_file() and p.suffix in {'.md', '.json', '.ts', '.tsx', '.py', '.js', '.mjs'} and 'node_modules' not in p.parts:
                    targets.append(p)

        forbidden = [
            r'FredSmileySans',
            r'fred-outro-4k60',
            r'outro-local-only',
            r'insert109',
            r'Fred\s*专属知识库',
            r'/absolute/favorcut',
            r'library-remakes-20260916',
        ]
        for path in targets:
            text = path.read_text(encoding='utf-8')
            for pat in forbidden:
                self.assertIsNone(
                    re.search(pat, text),
                    f'Obsolete private leftover {pat!r} found in {path.relative_to(ROOT)}',
                )
