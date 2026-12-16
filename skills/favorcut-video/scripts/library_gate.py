"""Portable delivery gate. Evidence checks never replace actual visual inspection."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_references
from component_selection import shortlist_coverage_errors, validate_component_plan
from component_distribution import validate_distribution
from production_contract import STYLE_KEYS

ROOT = Path(__file__).resolve().parents[3]
STAGES = ('suggestion', 'keyframes')

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def acceptance_signature(manifest, page, stage):
    value = {'stage':stage,'page':{k:v for k,v in page.items() if k!='componentAcceptance'},
        'context':{k:manifest.get(k) for k in ['audio','subtitles','timelineFps','brandCorner','designContract','referenceCatalogRevision']}}
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def load_catalog():
    path = ROOT/'library/catalog.json'
    data = json.loads(path.read_text())
    routes = json.loads((ROOT/'library/routes.json').read_text())
    media = json.loads((ROOT/'library/media-manifest.json').read_text())['files']
    items = {}
    for item in data['items']:
        hashes = []
        for preview in item['previews']:
            for url in [preview.get('videoUrl'),preview.get('posterUrl'),*[f.get('url') for f in preview.get('keyframes',[])]]:
                record = media.get(routes.get(url),{})
                if record.get('status') in ['reviewed','remote-preview']: hashes.append(record['sha256'])
        source_hashes = []
        for source in item['sources']:
            relative = source.get('installPath') or routes.get(source.get('url'))
            if relative and (ROOT/relative).is_file() and not (ROOT/relative).is_symlink():
                actual=digest(ROOT/relative)
                if not source.get('sha256') or actual==source['sha256']:source_hashes.append(actual)
        record = {'mediaHashes':hashes,'sourceHashes':source_hashes}
        for name in [item['id'],item['label'],item.get('referenceId')]:
            if name: items[name] = record
    return {'revision':digest(path),'items':items}

def text(value):
    return isinstance(value,str) and bool(value.strip())

def _normalize_catalog(catalog, root):
    if 'items' in catalog and 'revision' in catalog:
        if catalog.get('portableNormalized'):
            normalized = catalog['portableNormalized']
        elif catalog.get('revision') == load_catalog()['revision']:
            _, normalized = load_references(root)
        else:
            normalized = {'catalogRevision': catalog.get('revision'), 'components': [dict(id=rid,title=rid,status='keep',sourceCode=[],recordType='component') for rid in catalog.get('items',{})], 'clips': []}
        return catalog, normalized
    # Lightweight dict format used in tests: {'components': [...], 'clips': [...]}
    items = {}
    for kind, key in [('component', 'components'), ('clip', 'clips')]:
        for entry in catalog.get(key, []):
            if entry.get('status', 'keep') != 'keep':
                continue
            media_hashes = []
            media = entry.get('media')
            if isinstance(media, dict) and media.get('sha256'):
                media_hashes.append(media['sha256'])
            for src in entry.get('sources', []):
                if isinstance(src, dict) and src.get('sha256'):
                    media_hashes.append(src['sha256'])
            for frame in entry.get('coreFrames', []):
                if isinstance(frame, dict) and frame.get('sha256'):
                    media_hashes.append(frame['sha256'])
            source_hashes = [src['sha256'] for src in entry.get('sourceCode', []) if isinstance(src, dict) and src.get('sha256')]
            record = {'mediaHashes': media_hashes, 'sourceHashes': source_hashes}
            for name in [entry.get('id'), entry.get('displayLabel'), entry.get('label')]:
                if name:
                    items[name] = record
    wrapped = {'revision': catalog.get('catalogRevision'), 'items': items}
    return wrapped, catalog

def _original_disposition_errors(sid, page):
    errors = []
    if page.get('referenceChoices'):
        errors.append(sid + ': original mode must not attach fake referenceChoices; use referenceDisposition.anchors')
    disposition = page.get('referenceDisposition')
    if not isinstance(disposition, dict) or disposition.get('mode') != 'original' or not text(disposition.get('reason')):
        return errors + [sid + ': original mode requires referenceDisposition.mode="original" and non-empty gap reason']
    anchors = disposition.get('anchors')
    if not isinstance(anchors, list) or not any(text(a) for a in anchors):
        errors.append(sid + ': original design requires at least one style/motion anchor (e.g. "templates/component-kit")')
    style = disposition.get('styleContract')
    if not isinstance(style, dict) or any(not text(style.get(k)) for k in STYLE_KEYS):
        errors.append(sid + ': original design requires styleContract: ' + ', '.join(sorted(STYLE_KEYS)))
    if not isinstance(disposition.get('newElements'), list) or not disposition.get('newElements'):
        errors.append(sid + ': original design must list newElements')
    if not isinstance(disposition.get('risks'), list) or not disposition.get('risks'):
        errors.append(sid + ': original design must list scene-specific risks')
    if disposition.get('reviewRequired') is not True:
        errors.append(sid + ': original design must set reviewRequired=true')
    return errors

def distribution_summary(manifest, catalog=None):
    pages = manifest.get('pages', [])
    used = []
    original_count = 0
    animated_count = 0
    for page in pages:
        mode = page.get('implementationMode')
        if mode in ('reference', 'adapted'):
            animated_count += 1
            for ref in page.get('referenceChoices', []):
                if ref.get('id'):
                    used.append(ref['id'])
        elif mode == 'original':
            animated_count += 1
            original_count += 1
    distinct = len(set(used))
    notes = []
    if animated_count and original_count * 2 > animated_count:
        notes.append(f'本期原创场景占比较高（{original_count}/{animated_count}），建议复核是否有可拆解复用的库组件，并将优质原创组件沉淀入库。')
    return {'distinctComponents': distinct, 'originalScenes': original_count, 'animatedScenes': animated_count, 'advisoryNotes': notes}

def validate_library_gate(manifest, stage, base, catalog=None, root=None):
    if stage not in STAGES: return ['Unknown gate stage']
    raw_catalog = load_catalog() if catalog is None else catalog
    base = Path(base)
    root = Path(root) if root else ROOT
    catalog, normalized = _normalize_catalog(raw_catalog, root)
    errors = []
    library_pages = []
    pages = manifest.get('pages',[])
    if not pages: return ['Nonempty scene scope required']
    calls = []
    def file(record,label):
        if not isinstance(record,dict) or not text(record.get('path')):
            errors.append(label+': evidence file required'); return None
        path = Path(record['path']); path = path if path.is_absolute() else base/path
        if not path.is_file() or digest(path)!=record.get('sha256'):
            errors.append(label+': missing or changed evidence'); return None
        return path
    for page in pages:
        sid = page.get('stableId','<missing>'); mode = page.get('implementationMode')
        route = page.get('productionRoute',{}); suggested = route.get('suggested')
        if isinstance(suggested,dict): suggested = suggested.get('route')
        animated = route.get('selected') in ['remotion','mixed'] or suggested in ['remotion','mixed']
        refs = page.get('referenceChoices',[])
        placeholder = page.get('recordingPlaceholder')
        if placeholder:
            if mode!='talk-only' or animated or refs or not text(placeholder.get('requiredShot')):
                errors.append(sid+': placeholder cannot disguise animation')
            continue
        if mode=='preserved-media' and not animated:
            records = page.get('mediaContract',[])
            if not records: errors.append(sid+': actual mediaContract required')
            for record in records: file(record,sid+'/media')
            continue
        original = (mode == 'original')
        if mode not in ['reference','adapted','original']:
            errors.append(sid+': implementationMode must be reference, adapted, original, preserved-media, or talk-only with recordingPlaceholder'); continue
        if stage == 'suggestion':
            errors.extend(shortlist_coverage_errors(root, normalized, page))
        if original:
            errors.extend(_original_disposition_errors(sid, page))
        else:
            library_pages.append(page)
            if catalog.get('revision') and manifest.get('referenceCatalogRevision')!=catalog['revision']: errors.append(sid+': catalog revision changed or missing')
            if not refs: errors.append(sid+': selected component required')
            for ref in refs:
                rid = ref.get('id'); selected = catalog['items'].get(rid)
                if not selected: errors.append(sid+': reference is not active: '+str(rid)); continue
                if any(not text(ref.get(k)) for k in ['reason','preserve','change','useScope']): errors.append(sid+': explain adaptation boundary')
                evidence = [r for r in page.get('componentPlan',{}).get('inspectedReferences',[]) if r.get('id')==rid]
                if not evidence: errors.append(sid+': inspect selected preview first')
                for r in evidence:
                    file(r,sid+'/preview')
                    if r.get('sha256') not in selected['mediaHashes'] or not text(r.get('observations')):
                        errors.append(sid+': inspection must bind reviewed preview and observed action')
                if stage=='keyframes':
                    if ref.get('source',{}).get('sha256') not in selected['sourceHashes']: errors.append(sid+': source does not belong to selected component')
                    for name in ['source','implementation','callSite']:
                        record = ref.get(name,{}); path = file(record,sid+'/'+name)
                        if not text(record.get('symbol')): errors.append(sid+'/'+name+': symbol required')
                        elif name=='source' and path and record['symbol'] not in path.read_text(): errors.append(sid+': source symbol not found')
                        if name!='source' and path:
                            symbol = record.get('symbol') if name=='implementation' else record.get('callee')
                            if not text(symbol): errors.append(sid+': explicit callee required')
                            else: calls.append((sid,name,record.get('symbol'),{'path':str(path),'symbol':symbol}))
                    if ref.get('callSite',{}).get('callee','').split('.')[-1]!=ref.get('implementation',{}).get('symbol'):
                        errors.append(sid+': call must bind implementation')
        acceptance = page.get('componentAcceptance',{})
        if (acceptance.get('status')!='passed' or acceptance.get('reviewer')!='assistant' or acceptance.get('stage')!=stage
            or acceptance.get('contextSha256')!=acceptance_signature(manifest,page,stage)):
            errors.append(sid+': missing or stale visual acceptance')
        if any(not text(acceptance.get('checks',{}).get(k)) for k in ['semanticFit','corePreserved','visualQuality']): errors.append(sid+': concrete visual checks required')
        evidence = acceptance.get('evidence',[])
        if not evidence: errors.append(sid+': acceptance evidence required')
        for record in evidence: file(record,sid+'/acceptance')
        if stage=='keyframes':
            review = page.get('keyframeReview',{}); frames = review.get('frames',[]); sources = review.get('sourceFiles',[])
            if not frames or not sources: errors.append(sid+': rendered frames and source files required')
            for record in [*frames,*sources]: file(record,sid+'/output')
            if not any(r.get('sha256') in {f.get('sha256') for f in frames} for r in evidence): errors.append(sid+': inspect current output')
    if calls:
        try:
            result = subprocess.run(['node',str(Path(__file__).with_name('check_component_calls.mjs'))],
                input=json.dumps({'root':str(ROOT),'requests':[r[3] for r in calls]}),capture_output=True,text=True,check=True,timeout=30)
            rows = json.loads(result.stdout)
            if len(rows)!=len(calls): raise ValueError('Incomplete parser response')
            for (sid,role,owner,_),row in zip(calls,rows):
                if row['parseErrors'] or (role=='implementation' and not row['definitions']) or (role=='callSite' and not any(u['owner']==owner for u in row['uses'])):
                    errors.append(sid+': source declaration/call parsing failed')
        except (OSError,ValueError,subprocess.SubprocessError): errors.append('Source parser unavailable; install apps/library dependencies')
    errors.extend(validate_component_plan(library_pages, normalized))
    if stage == 'suggestion' or 'componentDistributionReview' in manifest:
        errors.extend(validate_distribution(manifest, base, normalized))
    return errors

def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--stage',choices=STAGES,required=True); p.add_argument('--signature',action='store_true'); p.add_argument('--output',type=Path)
    args = p.parse_args(); manifest = json.loads(args.manifest.read_text())
    if args.signature:
        print(json.dumps({'catalogRevision':load_catalog()['revision'],'scenes':{s['stableId']:acceptance_signature(manifest,s,args.stage) for s in manifest['pages']}},indent=2));return
    errors = validate_library_gate(manifest,args.stage,args.manifest.parent)
    result = {'status':'FAIL' if errors else 'PASS','stage':args.stage,'errors':errors,'manifestSha256':digest(args.manifest)}
    if args.output: args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2));p.exit(bool(errors))
if __name__=='__main__': main()
