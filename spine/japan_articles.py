"""Index every Article element in the e-Gov XML-only distribution and compare co-published editions."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import tempfile
import unicodedata
from urllib.request import Request, urlopen
from zipfile import ZipFile
import xml.etree.ElementTree as ET

URL = 'https://laws.e-gov.go.jp/bulkdownload?file_section=1&only_xml_flag=true'
PIN = re.compile(r'([A-Za-z0-9]+)_([0-9]{8})_([A-Za-z0-9]+)')
COLUMNS = {
    'documents': ['revision', 'law', 'nominal_date', 'publisher_future_flag', 'file_sha256', 'articles'],
    'articles': ['revision', 'scope', 'number', 'occurrence', 'normalized_text_sha256'],
    'differences': ['from_revision', 'to_revision', 'scope', 'number', 'occurrence', 'old_sha256', 'new_sha256'],
}

def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n').encode()

def hashfile(path):
    with path.open('rb') as stream:
        digest = sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def download(dest):
    with urlopen(Request(URL, headers={'User-Agent': 'CSOAI-corpus-watch/1.0 (+https://councilof.ai)'}), timeout=90) as response, dest.open('wb') as out:
        if response.status != 200 or response.url != URL:
            raise ValueError('Unexpected publisher response')
        for chunk in iter(lambda: response.read(1024 * 1024), b''):
            if out.tell() + len(chunk) > 450_000_000:
                raise ValueError('Publisher download exceeds limit')
            out.write(chunk)

def sections(raw):
    root = ET.fromstring(raw)
    body = root.find('LawBody')
    if root.tag != 'Law' or body is None:
        raise ValueError('Unrecognized e-Gov document')
    article_keys = Counter()
    scope_keys = Counter()
    result = {}
    for part in body:
        scope_name = part.tag + ('/' + part.get('AmendLawNum') if part.get('AmendLawNum') else '')
        scope_keys[scope_name] += 1
        scope = scope_name + '#' + str(scope_keys[scope_name])
        for article in part.iter('Article'):
            number = article.get('Num', '')
            article_keys[scope, number] += 1
            key = (scope, number, article_keys[scope, number])
            rendered = ' '.join(unicodedata.normalize('NFC', ' '.join(article.itertext())).split())
            result[key] = sha256(rendered.encode()).hexdigest()
    if len(result) != sum(1 for _ in root.iter('Article')):
        raise ValueError('Article denominator mismatch')
    return result

def index(archive, output):
    output.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive) as source:
        rows = csv.DictReader(io.TextIOWrapper(source.open('all_law_list.csv'), encoding='utf-8-sig', newline=''))
        by_law = defaultdict(list)
        listed = set()
        for row in rows:
            ident = row['法令ID']
            prefix = 'https://laws.e-gov.go.jp/law/' + ident + '/'
            uri = row['本文URL']
            if not uri.startswith(prefix) or row['未施行'] not in ('','○'):
                raise ValueError('Unknown edition URL or publication flag')
            edition = ident + '_' + uri[len(prefix):]
            match = PIN.fullmatch(edition)
            if not match or match[1] != ident or edition in listed:
                raise ValueError('Ambiguous edition')
            listed.add(edition)
            by_law[ident].append((edition, match[2], row['未施行'] == '○'))
        paths = [item.filename for item in source.infolist() if item.filename.endswith('.xml')]
        expected = {edition + '/' + edition + '.xml' for edition in listed}
        if not expected or set(paths) != expected or len(expected) != len(paths):
            raise ValueError('CSV and XML edition sets differ')
        states = Counter()
        docs = Counter()
        files = {name: gzip.GzipFile(filename=str(output/(name+'.jsonl.gz')), mode='wb', compresslevel=4, mtime=0) for name in COLUMNS}
        try:
            for ident in sorted(by_law):
                previous = None
                editions = sorted(by_law[ident])
                for edition, stamp, future in editions:
                    path = edition + '/' + edition + '.xml'
                    if source.getinfo(path).file_size > 96_000_000:
                        raise ValueError('Edition exceeds per-document limit')
                    raw = source.read(path)
                    table = sections(raw)
                    files['documents'].write(encode([edition,ident,stamp,future,sha256(raw).hexdigest(),len(table)]))
                    docs['editions'] += 1
                    docs['future_flag_editions'] += int(future)
                    docs['without_article_elements'] += int(not table)
                    docs['article_elements'] += len(table)
                    for key,pin in sorted(table.items()):
                        files['articles'].write(encode([edition,*key,pin]))
                    if previous is not None:
                        earlier, earlier_stamp, old = previous
                        # Equal-date editions can have different amending instruments and no published precedence.
                        if earlier_stamp < stamp and sum(s == earlier_stamp for _,s,_ in editions) == 1 and sum(s == stamp for _,s,_ in editions) == 1:
                            docs['compared_edition_pairs'] += 1
                            for k in sorted(old.keys() | table.keys()):
                                a,b = old.get(k),table.get(k)
                                status = 'ADDED_LOCATOR' if a is None else 'ABSENT_LOCATOR' if b is None else 'MATCHED' if a == b else 'TEXT_DIFFERED'
                                states[status] += 1
                                if a != b:
                                    files['differences'].write(encode([earlier,edition,*k,a,b]))
                        else:
                            docs['ambiguous_adjacent_pairs_skipped'] += 1
                    previous = (edition,stamp,table)
        finally:
            for f in files.values():
                f.close()
    return {
        'schema':'csoai.egov-jp-article-index/1','source_url':URL,'observed_at':datetime.now(timezone.utc).isoformat(),
        'archive_sha256':hashfile(archive),'archive_bytes':archive.stat().st_size,
        'method_sha256':hashfile(Path(__file__)),'laws_in_distribution':len(by_law),'counts':dict(docs),
        'comparison_counts':dict(states),'columns':COLUMNS,
        'scope':'XML-only bulk distribution, including publisher-marked prospective editions. Co-published adjacent dated editions are compared within the same law. The official bulk CSV and every XML edition are reconciled.',
        'locator_method':'Law revision, top-level LawBody division and occurrence, Article Num and occurrence. Moving a provision can change its locator. Comparison uses NFC rendered Article text with collapsed whitespace.',
        'legal_effect':'UNASSESSED','images_forms':'OUTSIDE_XML_ONLY_DISTRIBUTION',
        'files':{n+'.jsonl.gz':{'sha256':hashfile(output/(n+'.jsonl.gz')),'bytes':(output/(n+'.jsonl.gz')).stat().st_size} for n in COLUMNS},
    }

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archive', type=Path)
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        archive = args.archive or Path(tmp)/'distribution.zip'
        if not args.archive:
            download(archive)
        result = index(archive,args.out)
    (args.out/'manifest.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'laws':result['laws_in_distribution'],**result['counts'],'comparisons':result['comparison_counts']}))
if __name__ == '__main__':
    main()
