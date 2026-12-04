"""Verify the two Justice Canada federal consolidations and compare publisher Section elements."""
import argparse
from collections import Counter
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import tarfile
import urllib.request
import xml.etree.ElementTree as ET

REPO = 'justicecanada/laws-lois-xml'
LIMS = '{http://justice.gc.ca/lims}'
DOCUMENT = re.compile(r'(eng/(acts|regulations)|fra/(lois|reglements))/[^/]+\.xml$')
SHA = re.compile('[a-f0-9]{40}')
MAX_FILE = 96 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def line(obj):
    return (json.dumps(obj, separators=(',', ':'), ensure_ascii=False, sort_keys=True) + '\n').encode()


def remote(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'CouncilOfAI-Federal-Provision-Check/1'}), timeout=75)


def metadata(commit):
    prefix = f'https://api.github.com/repos/{REPO}'
    with remote(f'{prefix}/commits/{commit}') as response:
        info = json.load(response)
    sha = info['sha']
    if not SHA.fullmatch(sha) or (commit != 'main' and sha != commit):
        raise ValueError('Publisher commit mismatch')
    tree_id = info['commit']['tree']['sha']
    with remote(f'{prefix}/git/trees/{tree_id}?recursive=1') as response:
        tree = json.load(response)
    if tree['truncated'] is not False or tree['sha'] != tree_id:
        raise ValueError('Incomplete publisher tree')
    files = {item['path']: item['sha'] for item in tree['tree']
             if item['type'] == 'blob' and DOCUMENT.fullmatch(item['path'])}
    if {key.split('/')[0] for key in files} != {'eng', 'fra'} or not all(SHA.fullmatch(v) for v in files.values()):
        raise ValueError('Incomplete bilingual consolidation')
    return sha, info['parents'][0]['sha'], files


def download(sha, filename):
    limit = 512 * 1024 * 1024
    with remote(f'https://codeload.github.com/{REPO}/tar.gz/{sha}') as response, filename.open('wb') as out:
        while chunk := response.read(1024 * 1024):
            if out.tell() + len(chunk) > limit:
                raise ValueError('Archive size limit')
            out.write(chunk)


def sections(raw):
    root = ET.fromstring(raw)
    seen = Counter()
    result = {}
    for ordinal, section in enumerate(root.iter('Section'), 1):
        fid = section.get(LIMS + 'fid')
        key = f'fid:{fid}' if fid else f'ordinal:{ordinal}'
        seen[key] += 1
        section_id = key if seen[key] == 1 else f'{key}:occurrence:{seen[key]}'
        # Insert a boundary between text nodes. Both digests are measurement fingerprints.
        text = ' '.join(' '.join(section.itertext()).split())
        result[section_id] = [section.findtext('Label'), digest(text.encode()),
                              digest(ET.tostring(section, encoding='utf-8'))]
    return root.get(LIMS + 'current-date'), result


def scan(archive, sha, expected):
    seen = set()
    with tarfile.open(archive, 'r|gz') as tar:
        for member in tar:
            prefix, _, path = member.name.partition('/')
            if path not in expected:
                continue
            if prefix != 'laws-lois-xml-' + sha or path in seen or not member.isfile() or member.size > MAX_FILE:
                raise ValueError('Unexpected archive member: ' + path)
            raw = tar.extractfile(member).read()
            header = f'blob {len(raw)}\0'.encode()
            if hashlib.sha1(header + raw).hexdigest() != expected[path]:
                raise ValueError('Publisher blob mismatch: ' + path)
            seen.add(path)
            yield path, raw
    if seen != set(expected):
        raise ValueError('Archive missing expected XML files')


@contextmanager
def compressed(path):
    with path.open('wb') as f, gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as stream:
        yield stream


def measure(old, current, old_files, files, old_archive, archive, out):
    out.mkdir(parents=True, exist_ok=True)
    changed_prior = {p: h for p, h in old_files.items() if files.get(p) != h}
    previous = {p: sections(raw)[1] for p, raw in scan(old_archive, old, changed_prior)} if changed_prior else {}
    classes, docs, langs = Counter(), Counter(), Counter()
    with ExitStack() as stack:
        outs = {name: stack.enter_context(compressed(out / (name + '.jsonl.gz')))
                for name in ('eng', 'fra', 'documents', 'differences')}
        def difference(path, key, kind, before, after):
            outs['differences'].write(line([path, key, kind, before, after]))
        for path, raw in scan(archive, current, files):
            lang = path.split('/')[0]
            as_of, new_sections = sections(raw)
            same = old_files.get(path) == files[path]
            parents = previous.pop(path, {})
            docs['files'] += 1
            docs['without_section_elements'] += not bool(new_sections)
            outs['documents'].write(line([path, files[path], digest(raw), as_of, len(new_sections)]))
            for key, value in new_sections.items():
                before = parents.pop(key, None)
                if same or value == before:
                    kind = 'UNCHANGED'
                elif before is None:
                    kind = 'NEW_IN_PUBLISHER_SNAPSHOT'
                elif before[1] == value[1]:
                    kind = 'XML_OR_LABEL_CHANGED'
                else:
                    kind = 'TEXT_CHANGED'
                classes[kind] += 1
                langs[lang] += 1
                outs[lang].write(line([path, key, *value, kind]))
                if kind != 'UNCHANGED':
                    difference(path, key, kind, before, value)
            for key, before in parents.items():
                difference(path, key, 'ABSENT_FROM_PUBLISHER_SNAPSHOT', before, None)
                classes['ABSENT_FROM_PUBLISHER_SNAPSHOT'] += 1
        for path, rows in previous.items():
            for key, before in rows.items():
                difference(path, key, 'ABSENT_FROM_PUBLISHER_SNAPSHOT', before, None)
                classes['ABSENT_FROM_PUBLISHER_SNAPSHOT'] += 1
    artifacts = {f.name: {'sha256': digest(f.read_bytes()), 'bytes': f.stat().st_size} for f in sorted(out.glob('*.jsonl.gz'))}
    report = {'schema': 'csoai.ca-federal-sections/1', 'repository': REPO, 'method_sha256': digest(Path(__file__).read_bytes()), 'frozen_publisher_commit': old,
              'observed_publisher_commit': current, 'collected_at': datetime.now(timezone.utc).isoformat(),
              'source': 'https://laws-lois.justice.gc.ca/eng/FAQ/', 'document_counts': dict(docs),
              'section_rows_by_language': dict(langs), 'comparison_counts': dict(classes), 'files': artifacts,
              'section_columns': ['publisher_path','section_key','label','text_sha256','xml_sha256','comparison'],
              'document_columns':['publisher_path','git_blob_sha1','source_xml_sha256','publisher_current_date','section_count'],
              'difference_columns':['publisher_path','section_key','comparison','previous_section','observed_section'],
              'scope':'English and French consolidation XML in the federal publisher archive. Counts include language versions separately. Section elements include descendants. Other structures remain pinned at file level. Changes describe publisher snapshots. Legal effect and case applicability are unassessed.'}
    (out / 'manifest.json').write_bytes(line(report))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--revision', default='main')
    args = parser.parse_args()
    if args.revision != 'main' and not SHA.fullmatch(args.revision):
        parser.error('Expected main or a publisher commit')
    args.work.mkdir(parents=True, exist_ok=True)
    current, old, files = metadata(args.revision)
    _, _, old_files = metadata(old)
    for sha in (old, current):
        target = args.work / (sha + '.tar.gz')
        if not target.is_file():
            temp = target.with_suffix('.partial')
            download(sha, temp)
            temp.replace(target)
    report = measure(old, current, old_files, files, args.work/(old+'.tar.gz'), args.work/(current+'.tar.gz'), args.out)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
