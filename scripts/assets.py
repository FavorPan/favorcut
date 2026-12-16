"""Verify and materialize local FavorCut component assets."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def validate_release_manifest(release, manifest_bytes):
    if release.get("manifestSha256") != hashlib.sha256(manifest_bytes).hexdigest():
        raise ValueError("Release manifest does not match current dependencies.")


def records():
    return json.loads((ROOT / 'library/media-manifest.json').read_text())['files']


@lru_cache(maxsize=4)
def bundled_fonts(root):
    registry = root / 'skills/favorcut-video/references/typography-registry.json'
    if not registry.is_file():
        return {}
    return {face['sha256']: root / face['path'] for face in json.loads(registry.read_text())['faces']
            if face['path'].startswith('library/fonts/')}


def available(record):
    for path in (
        bundled_fonts(ROOT).get(record['sha256']),
        ROOT / '.artifacts/objects' / record['sha256'],
        ROOT / 'library/previews' / record['sha256'],
    ):
        if (path is not None and not path.is_symlink() and path.is_file() and
                path.resolve().is_relative_to(ROOT.resolve())):
            return path
    return None


def select_records(files, collection=None):
    return {name: record for name, record in files.items()
            if record.get('status') == 'reviewed' and
            (not collection or record.get('collectionId') == collection or collection in name.split('/'))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['status', 'verify', 'materialize'])
    parser.add_argument('--project', help='Materialize one repository-relative project directory')
    parser.add_argument('--collection', help='Limit actions to one collection')
    args = parser.parse_args()

    files = select_records(records(), args.collection)
    unique = {record['sha256']: record for record in files.values()}

    if args.action == 'status':
        print(json.dumps({
            'reviewedObjects': len(unique),
            'totalBytes': sum(record['size'] for record in unique.values()),
            'installedObjects': sum(available(record) is not None for record in unique.values()),
        }, indent=2))
        return

    missing = [sha for sha, record in unique.items() if not available(record) or digest(available(record)) != sha]
    if missing:
        raise SystemExit(f'{len(missing)} objects missing or invalid.')
    if args.action == 'verify':
        print(f'Verified {len(unique)} objects.')
        return

    project = None
    if args.project:
        project = (ROOT / args.project).resolve()
        if not project.is_relative_to(ROOT / 'components/projects'):
            raise SystemExit('Choose a path under components/projects/.')
    count = 0
    for name, record in files.items():
        if not name.startswith('components/'):
            continue
        target = (ROOT / name).resolve()
        if not target.is_relative_to(ROOT / 'components'):
            raise SystemExit('Unsafe asset target.')
        if project and not target.is_relative_to(project):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copyfile(available(record), target)
        count += 1
    print(f'Materialized {count} component asset paths.')


if __name__ == '__main__':
    main()
