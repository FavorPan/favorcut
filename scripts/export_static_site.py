#!/usr/bin/env python3
"""Export FavorCut apps/library/dist/ as a self-contained static showcase for Cloudflare Pages."""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'apps/library/dist'


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    subprocess.run(['npm', 'run', 'build'], cwd=ROOT / 'apps/library', check=True)

    cat = json.loads((ROOT / 'library/catalog.json').read_text())
    routes = json.loads((ROOT / 'library/routes.json').read_text())
    media = json.loads((ROOT / 'library/media-manifest.json').read_text())['files']

    data_dir = DIST / 'data'
    previews_dir = DIST / 'previews'
    sources_dir = DIST / 'sources'
    fonts_dir = DIST / 'fonts'
    for d in (data_dir, previews_dir, sources_dir, fonts_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Copy bundled fonts
    for f in (ROOT / 'library/fonts').iterdir():
        if f.is_file() and f.suffix.lower() in {'.otf', '.ttf', '.woff', '.woff2'}:
            shutil.copy2(f, fonts_dir / f.name)
    for face in cat.get('typography', {}).get('faces', []):
        url = face.get('url', '')
        rel = routes.get(url)
        if rel and (ROOT / rel).is_file():
            face['url'] = f"./fonts/{Path(rel).name}"
            face['available'] = True

    copied_previews = 0
    copied_sources = 0

    for item in cat['items']:
        for src in item.get('sources', []):
            rel = src.get('installPath') or routes.get(src.get('url'))
            if rel and (ROOT / rel).is_file():
                out_name = f"{sha256_file(ROOT / rel)[:16]}-{Path(rel).name}.txt"
                dst = sources_dir / out_name
                if not dst.exists():
                    shutil.copy2(ROOT / rel, dst)
                    copied_sources += 1
                src['url'] = f"./sources/{out_name}"
                src['available'] = True
                src['status'] = 'ready'
            else:
                src['available'] = False
                src['status'] = 'missing'

        for pr in item.get('previews', []):
            v_ok = False
            for key, ext in (('videoUrl', '.mp4'), ('posterUrl', '.jpg')):
                u = pr.get(key)
                if not u:
                    continue
                rel = routes.get(u)
                src_file = None
                if rel and (ROOT / rel).is_file():
                    src_file = ROOT / rel
                elif rel and rel in media:
                    sha = media[rel].get('sha256')
                    if sha:
                        for cand in (ROOT / 'library/previews' / sha, ROOT / '.artifacts/objects' / sha):
                            if cand.is_file():
                                src_file = cand
                                break
                if src_file and src_file.is_file():
                    out_name = f"{sha256_file(src_file)[:16]}{src_file.suffix or ext}"
                    dst = previews_dir / out_name
                    if not dst.exists():
                        shutil.copy2(src_file, dst)
                        copied_previews += 1
                    pr[key] = f"./previews/{out_name}"
                    if key == 'videoUrl':
                        v_ok = True
            pr['available'] = v_ok
            pr['status'] = 'ready' if v_ok else 'optional-download'

    (data_dir / 'design-system.json').write_text(json.dumps(cat, ensure_ascii=False) + '\n')
    print(f"Exported static showcase to {DIST}: {len(cat['items'])} items, {copied_previews} preview files, {copied_sources} source files.")


if __name__ == '__main__':
    main()
