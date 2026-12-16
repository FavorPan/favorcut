"""Resolve local FavorCut component catalog and previews."""
import json
from pathlib import Path
from common import digest, is_relative_to


def load_portable(root):
    root = Path(root)
    path = root / 'library/catalog.json'
    data = json.loads(path.read_text())
    routes = json.loads((root / 'library/routes.json').read_text())
    media = json.loads((root / 'library/media-manifest.json').read_text())['files']
    revision = digest(path)
    entries = []

    def routed(record):
        relative = record.get('installPath') or routes.get(record.get('url'))
        if not relative:
            return None
        source = root / relative
        if Path(relative).is_absolute() or not is_relative_to(source.resolve(), root.resolve()):
            raise ValueError('Reference route escapes the repository.')
        asset = media.get(relative, {})
        expected = record.get('sha256') or asset.get('sha256')
        actual = digest(source) if source.is_file() and not source.is_symlink() else None
        # Also resolve from .artifacts/objects or library/previews if asset is a preview/media hash
        if actual is None and expected:
            for candidate in (root / '.artifacts/objects' / expected, root / 'library/previews' / expected):
                if candidate.is_file() and not candidate.is_symlink():
                    actual = digest(candidate)
                    break
        ok = actual is not None and (not expected or actual == expected)
        return {
            'path': relative,
            'sha256': expected or actual,
            'url': record['url'],
            'available': ok,
            'status': 'ready' if ok else ('invalid' if actual else 'missing'),
            **({'symbol': record['symbol']} if record.get('symbol') else {}),
        }

    for item in data['items']:
        row = dict(
            item,
            id=item.get('referenceId') or item['id'],
            displayLabel=item['label'],
            recordType='clip' if item.get('kind') == 'clips' else 'component',
            useWhen=item.get('description', ''),
            summaryTitle=item.get('title'),
            status=item.get('selectionStatus', item.get('status', 'keep')),
        )
        row['aliases'] = list(dict.fromkeys([item['id'], item['label'], *item.get('aliases', [])]))
        if item.get('archivedFromSkill') or item.get('defaultReuse') is False:
            row['libraryDisposition'] = 'archived'
        if item.get('mergedInto'):
            row['libraryDisposition'] = 'merged'
        row['sourceCode'] = [record for source in item.get('sources', []) if (record := routed(source))]
        row['sourceFiles'] = row['sourceCode']
        source_ready = bool(row['sourceCode']) and all(record['available'] for record in row['sourceCode'])
        if row['sourceCode']:
            invalid = any(record['status'] == 'invalid' for record in row['sourceCode'])
            status = 'ready' if source_ready else ('invalid' if invalid else 'missing')
            row['sourceAvailability'] = {
                'available': source_ready,
                'status': status,
                'authRequired': False,
                'installationRequired': False,
                'reason': 'Verified local source is ready.' if source_ready else 'Source file is missing or changed.',
            }
        row['media'] = {}
        row['coreFrames'] = []
        for preview in item.get('previews', []):
            if preview.get('videoUrl') and (record := routed({'url': preview['videoUrl'], 'sha256': preview.get('sha256')})):
                row['media'] = record
            for url in [preview.get('posterUrl'), *[frame.get('url') for frame in preview.get('keyframes', [])]]:
                if url and (record := routed({'url': url})):
                    row['coreFrames'].append(record)
        implementation = item.get('implementation', {})
        row['nativeTiming'] = {key: implementation[key] for key in ['fps', 'durationInFrames', 'width', 'height'] if key in implementation}
        row['editableParameters'] = item.get('reusability', {}).get('parameters', [])
        row['knownLimitations'] = item.get('reusability', {}).get('limitations', [])
        entries.append(row)

    history = json.loads((root / 'library/history.json').read_text()) if (root / 'library/history.json').exists() else []
    labels = {entry['displayLabel']: entry for entry in entries}
    for old in history:
        canonical = labels.get(old.get('canonicalLabel'))
        if canonical:
            canonical['aliases'] = list(dict.fromkeys([*canonical['aliases'], *[value for value in [old.get('id'), old.get('label')] if value]]))

    catalog = {
        'catalogRevision': revision,
        'selectionRevision': revision,
        'components': [entry for entry in entries if entry['recordType'] == 'component'],
        'clips': [entry for entry in entries if entry['recordType'] == 'clip'],
    }
    registry = {
        'distribution': 'favorcut',
        'selectionRevision': revision,
        'selectionMeaning': 'FavorCut local open-source visual component catalog.',
        'clipBindings': [],
        'episodeBundles': [],
        'currentVisualBindings': [],
    }
    return registry, catalog
