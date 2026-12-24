import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CorePipelineTests(unittest.TestCase):
    def test_build_timing_word_level_alignment_maps_exact_timestamps(self):
        bt = load_script('build_timing')
        lines = ['一套脚本横竖双出', '经典科技蓝聚焦重点']
        words = [
            {'word': '一套', 'start': 0.1, 'end': 0.5},
            {'word': '脚本', 'start': 0.5, 'end': 0.9},
            {'word': '横竖双出', 'start': 0.9, 'end': 1.7},
            {'word': '经典', 'start': 2.2, 'end': 2.6},
            {'word': '科技蓝', 'start': 2.6, 'end': 3.2},
            {'word': '聚焦重点', 'start': 3.2, 'end': 4.1},
        ]
        cues = bt.align_lines_to_words(lines, words, 4.4)
        self.assertIsNotNone(cues)
        self.assertEqual(len(cues), 2)
        self.assertAlmostEqual(cues[0]['start'], 0.1, places=2)
        self.assertAlmostEqual(cues[0]['end'], 1.7, places=2)
        self.assertAlmostEqual(cues[1]['start'], 2.2, places=2)
        self.assertAlmostEqual(cues[1]['end'], 4.1, places=2)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg unavailable')
    def test_build_timing_with_words_json_and_silence_fallback(self):
        bt = load_script('build_timing')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audio_dir = root / 'audio'
            audio_dir.mkdir()
            for sid in ('S01', 'S02'):
                subprocess.run(
                    [
                        'ffmpeg', '-nostdin', '-v', 'error', '-y',
                        '-f', 'lavfi', '-i', 'sine=frequency=330:sample_rate=44100:duration=2.0,volume=-18dB',
                        '-ac', '1', '-ar', '44100', '-c:a', 'pcm_s16le', str(audio_dir / f'{sid}.wav'),
                    ],
                    check=True,
                )
            (audio_dir / 'S01.words.json').write_text(
                json.dumps([
                    {'word': '第一句', 'start': 0.1, 'end': 0.9},
                    {'word': '第二句', 'start': 1.0, 'end': 1.8},
                ]),
                encoding='utf-8',
            )
            script_path = root / 'script.json'
            script_path.write_text(
                json.dumps({
                    'episode': 'test-ep',
                    'fps': 30,
                    'segments': [
                        {'id': 'S01', 'title': 'A', 'display_lines': ['第一句', '第二句']},
                        {'id': 'S02', 'title': 'B', 'display_lines': ['静音回退第一行', '静音回退第二行']},
                    ],
                }, ensure_ascii=False),
                encoding='utf-8',
            )
            out_timing = root / 'timing.json'
            out_srt = root / 'subtitles.srt'
            payload = bt.build_timing(script_path, audio_dir, out_timing, out_srt=out_srt, align_mode='auto')
            self.assertEqual(payload['scenes'][0]['alignMode'], 'words-json')
            self.assertEqual(payload['scenes'][1]['alignMode'], 'silence')
            self.assertEqual(len(payload['subtitles']), 4)
            self.assertTrue(out_srt.is_file())

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg unavailable')
    def test_master_voiceover_runs_without_requiring_numpy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'in.wav'
            dst = root / 'out.wav'
            subprocess.run(
                [
                    'ffmpeg', '-nostdin', '-v', 'error', '-y',
                    '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=44100:duration=1.5,volume=-12dB',
                    '-ac', '1', '-ar', '44100', '-c:a', 'pcm_s16le', str(src),
                ],
                check=True,
            )
            subprocess.run(
                [sys.executable, str(ROOT / 'scripts/master_voiceover.py'), str(src), str(dst), '--lufs', '-15.0'],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertTrue(dst.is_file())
            self.assertGreater(dst.stat().st_size, 40000)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg unavailable')
    def test_qa_episode_validates_vertical_and_generates_contact_sheet(self):
        qa = load_script('qa_episode')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mp4 = root / 'sample_9x16.mp4'
            subprocess.run(
                [
                    'ffmpeg', '-nostdin', '-v', 'error', '-y',
                    '-f', 'lavfi', '-i', 'color=c=0xFFFFFF:s=1080x1920:r=30:d=2.0',
                    '-f', 'lavfi', '-i', 'sine=frequency=330:sample_rate=44100:duration=2.0,volume=-18dB',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(mp4),
                ],
                check=True,
            )
            report = qa.run_qa(mp4, anchor_bar=True, show_pip=True)
            self.assertTrue(report['passed'], report)
            self.assertEqual(report['meta']['aspect'], '9:16')
            self.assertFalse(report['frame0']['isBlack'])
            self.assertTrue(Path(report['contactSheet']).is_file())

    def test_ep_init_scaffolds_complete_local_episode(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep_dir = Path(tmp) / 'demo-ep'
            subprocess.run(
                [sys.executable, str(ROOT / 'scripts/ep.py'), 'init', str(ep_dir), '--aspect', '9:16', '--title', 'Test Ep'],
                check=True,
                capture_output=True,
                text=True,
            )
            for rel in [
                'script.json',
                'subtitles.srt',
                'remotion/package.json',
                'remotion/src/Root.tsx',
                'remotion/src/Episode.tsx',
                'remotion/src/timing.json',
                'remotion/src/kit/theme.ts',
                'remotion/src/kit/ui.tsx',
                'remotion/src/kit/AdaptiveSubtitle.tsx',
                'remotion/src/kit/PipVideoLayer.tsx',
                'remotion/src/kit/layouts.tsx',
            ]:
                self.assertTrue((ep_dir / rel).is_file(), f'Missing scaffolded file: {rel}')

    def test_catalog_aspect_and_pip_safe_filters(self):
        out_pip = json.loads(
            subprocess.check_output(
                [sys.executable, str(ROOT / 'scripts/catalog.py'), '--aspect', '16:9', '--pip-safe', '--limit', '10'],
                text=True,
            )
        )
        self.assertGreater(out_pip['count'], 0)
        self.assertTrue(all(e.get('pipSafe') is True and e.get('aspectSupport') == '16:9' for e in out_pip['entries']))

        out_vert = json.loads(
            subprocess.check_output(
                [sys.executable, str(ROOT / 'scripts/catalog.py'), '--aspect', '9:16', '--query', '对比', '--limit', '5'],
                text=True,
            )
        )
        self.assertIn('dualAspectKit', out_vert)
        symbols = [k['symbol'] for k in out_vert['dualAspectKit']]
        self.assertIn('CompareCards', symbols)

    def test_recipe_deflicker_and_web_capture_loader(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw_mp4 = Path(tmp) / 'raw.mp4'
            clean_mp4 = Path(tmp) / 'clean.mp4'
            subprocess.run(
                [
                    'ffmpeg', '-y', '-v', 'error',
                    '-f', 'lavfi', '-i', 'color=c=0x19191C:s=320x240:r=30:d=1.0',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(raw_mp4),
                ],
                check=True,
            )
            subprocess.run(
                [sys.executable, str(ROOT / 'recipes/digital-human/deflicker.py'), '--in', str(raw_mp4), '--out', str(clean_mp4)],
                check=True,
            )
            self.assertTrue(clean_mp4.is_file() and clean_mp4.stat().st_size > 500)

        spec = importlib.util.spec_from_file_location('web_capture', ROOT / 'recipes/web-capture/capture.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        ns = type('Args', (), {'config': ROOT / 'recipes/web-capture/targets.example.json', 'url': ''})()
        targets = mod.load_targets(ns)
        self.assertEqual(len(targets), 2)
        self.assertEqual(targets[0]['name'], 'favorcut_repo')


if __name__ == '__main__':
    unittest.main()
