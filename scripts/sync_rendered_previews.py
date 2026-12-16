#!/usr/bin/env python3
"""Sync freshly rendered Remotion previews (.local/render-report.json) into catalog.json, routes.json & media-manifest.json."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    report_files = sorted((ROOT / '.local').glob('render-report*.json'))
    if not report_files:
        raise SystemExit('No .local/render-report*.json found. Run node scripts/render_previews.mjs first.')
    rendered = {}
    for rp in report_files:
        data = json.loads(rp.read_text())
        rendered.update(data.get('rendered', {}))

    cat = json.loads((ROOT / 'library/catalog.json').read_text())
    routes = json.loads((ROOT / 'library/routes.json').read_text())
    manifest = json.loads((ROOT / 'library/media-manifest.json').read_text())
    media = manifest['files']

    updated = 0
    for item in cat['items']:
        info = rendered.get(item['id'])
        if not info:
            continue
        mp4 = ROOT / info['mp4']
        jpg = ROOT / info['jpg']
        if not (mp4.is_file() and jpg.is_file()):
            continue
        mp4_sha = sha256_file(mp4)
        jpg_sha = sha256_file(jpg)
        mp4_url = f"/api/design-assets/fc-{mp4_sha[:16]}.mp4"
        jpg_url = f"/api/design-assets/fc-{jpg_sha[:16]}.jpg"

        routes[mp4_url] = info['mp4']
        routes[jpg_url] = info['jpg']
        media[info['mp4']] = {
            'sha256': mp4_sha,
            'size': mp4.stat().st_size,
            'kind': 'mp4',
            'status': 'reviewed',
            'access': 'public',
            'installPaths': [info['mp4']],
        }
        media[info['jpg']] = {
            'sha256': jpg_sha,
            'size': jpg.stat().st_size,
            'kind': 'jpg',
            'status': 'reviewed',
            'access': 'public',
            'installPaths': [info['jpg']],
        }
        item['previews'] = [{
            'label': item.get('title') or item.get('label') or '预览',
            'videoUrl': mp4_url,
            'posterUrl': jpg_url,
            'start': 0,
            'end': info.get('durationSeconds', 5.0),
            'fps': info.get('fps', 30),
            'width': info.get('width', 1280),
            'height': info.get('height', 720),
            'sha256': mp4_sha,
            'available': True,
            'status': 'ready',
            'audioPolicy': 'no-audio-track',
            'keyframes': [],
        }]
        updated += 1

    (ROOT / 'library/catalog.json').write_text(json.dumps(cat, ensure_ascii=False, indent=2) + '\n')
    (ROOT / 'library/routes.json').write_text(json.dumps(routes, ensure_ascii=False, indent=2) + '\n')
    (ROOT / 'library/media-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    print(f"Synced {updated} rendered blue-white Remotion previews into catalog/routes/media-manifest.")


if __name__ == '__main__':
    main()
