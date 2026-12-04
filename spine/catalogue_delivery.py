"""Deliver publisher index events to the provision spine as unassessed review work."""
import argparse
from collections import Counter
import datetime as dt
import io
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit
import zipfile

from .discovery import SOURCES, digest, encode
from .issuer_directories import GPA_MEMBERS

REPO = 'CSOAI-ORG/corpus-watch'
PACKET = 'official-catalogue-candidates-v1'
ROWS = 'discovery_candidates.jsonl'
ROUTE = 'VERIFY_PUBLICATION_STATUS_AND_ASSESS_SCOPE'
RULES = {'ENTRY_REVISED': (True, True), 'ENTRY_ADDED_TO_INDEX': (False, True),
         'ENTERED_OBSERVED_WINDOW': (False, True), 'ABSENT_FROM_PUBLISHER_INDEX': (True, False)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def qualified(receipt_bytes, event_bytes, run_id, attempt):
    receipt = json.loads(receipt_bytes)
    require(receipt['schema'] == 'csoai.official-catalogue-observation/1' and receipt['legal_applicability'] == 'UNASSESSED', 'source receipt schema')
    sources = {r['source']: r for r in receipt['sources']}
    require(len(sources) == len(receipt['sources']), 'duplicate source')
    require(type(run_id) is int and type(attempt) is int and min(run_id, attempt) > 0, 'invalid run identity')
    result = {}
    counters = Counter()
    for line in event_bytes.splitlines():
        event = json.loads(line)
        name, key, tag = event['source'], event['identifier'], event['event']
        source = sources[name]
        require(name in SOURCES and source['url'] == SOURCES[name][1] and source['scope'] == SOURCES[name][0], 'unrecognized publisher')
        require(tag in RULES and source['status'] == 'CANDIDATES', 'unqualified publisher event')
        require(sha(source['response_sha256']) and sha(source['index_sha256']), 'source digests')
        require(isinstance(key, str) and 0 < len(key) <= 4096 and all(ord(c) >= 32 for c in key), 'invalid publisher identifier')
        publisher_url = event['url']
        url = urlsplit(publisher_url)
        require(url.hostname and not url.username and not url.password, 'invalid publisher URL')
        if url.scheme == 'http' and name == GPA_MEMBERS and source.get('observation_kind') == 'INSTITUTIONAL_DIRECTORY':
            # A member's historical locator is metadata. The HTTPS directory supplies the review evidence.
            review_url = source['url']
        else:
            require(url.scheme == 'https', 'invalid publisher URL scheme')
            review_url = publisher_url
        require(dt.datetime.fromisoformat(source['checked_at']).tzinfo is not None, 'missing observation time zone')
        before, after = event['previous_digest'], event['digest']
        require(all(sha(v) if present else v is None for v, present in zip((before, after), RULES[tag])), 'invalid event digests')
        if tag in ('ENTRY_ADDED_TO_INDEX', 'ABSENT_FROM_PUBLISHER_INDEX'):
            require(source['scope'] == 'full', 'index event from a bounded window')
        if tag == 'ENTERED_OBSERVED_WINDOW':
            require(source['scope'] == 'window', 'window event from a full collection')
        ident = digest(encode([name, key, tag, before, after, review_url]))
        require(ident not in result, 'duplicate event in source packet')
        result[ident] = {'request_id': ident, 'source': name, 'identifier': key, 'url': review_url, 'event': tag,
                         'previous_digest': before, 'digest': after, 'observed_at': source['checked_at'],
                         'source_response_sha256': source['response_sha256'], 'source_index_sha256': source['index_sha256'],
                         'run_id': run_id, 'run_attempt': attempt, 'receipt_sha256': digest(receipt_bytes),
                         'observation_basis': source.get('observation_basis','PUBLISHER_INDEX_OBSERVATION'),
                         'publication_kind': source.get('observation_kind', 'PUBLISHER_INDEX_METADATA'),
                         'route': ROUTE, 'legal_applicability': 'UNASSESSED'}
        if review_url != publisher_url:
            result[ident]['publisher_listed_url'] = publisher_url
        counters[name] += 1
    require(len(result) == receipt['candidates'] and all(counters[n] == r.get('candidates', 0) for n, r in sources.items()), 'event totals disagree')
    return result


def api(route):
    return subprocess.check_output(['gh', 'api', f'repos/{REPO}/' + route])


def artifact_pages():
    for page in range(1, 101):
        result = json.loads(api(f'actions/artifacts?name={PACKET}&per_page=100&page={page}'))
        for artifact in result['artifacts']:
            if artifact['name'] == PACKET and not artifact['expired']:
                yield artifact
        if len(result['artifacts']) < 100:
            return
    raise ValueError('artifact pagination limit exceeded')


def read_packet(artifact):
    run_id = artifact['workflow_run']['id']
    require(type(run_id) is int and run_id > 0, 'invalid artifact workflow run')
    run = json.loads(api(f'actions/runs/{run_id}'))
    require(run['path'] == '.github/workflows/catalogue-discovery.yml' and run['head_branch'] == 'main'
            and run['head_repository']['full_name'] == REPO and run['event'] in ('schedule','workflow_dispatch','repository_dispatch'), 'untrusted producer run')
    require(0 < artifact['size_in_bytes'] <= 8_000_000, 'candidate archive size')
    raw = api(f"actions/artifacts/{int(artifact['id'])}/zip")
    require('sha256:' + digest(raw) == artifact['digest'], 'candidate archive digest mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(sorted(z.namelist()) == ['delivery.json','receipt.json','review-queue.jsonl'] and sum(x.file_size for x in z.infolist()) <= 32_000_000, 'invalid candidate archive members')
        identity = json.loads(z.read('delivery.json'))
        require(identity['run_id'] == run_id and identity['sha'] == run['head_sha']
                and 1 <= identity['attempt'] <= run['run_attempt'], 'candidate packet identity')
        return qualified(z.read('receipt.json'), z.read('review-queue.jsonl'), run_id, identity['attempt'])


def from_previous(report_file, rows_file):
    if report_file is None:
        return {}, 'NO_PREDECESSOR'
    prev = json.loads(report_file.read_bytes())
    pin = prev['files_sha256'].get(ROWS)
    if pin is None:
        return {}, 'PREDECESSOR_HAS_NO_DISCOVERY_RECEIPT'
    data = rows_file.read_bytes()
    require(sha(pin) and digest(data) == pin, 'predecessor candidate ledger digest')
    entries = [json.loads(line) for line in data.splitlines()]
    rows = {r['request_id']:r for r in entries}
    require(len(rows) == len(entries) == prev['counts']['discovery_candidates'], 'predecessor candidate count')
    for key, r in rows.items():
        require(key == digest(encode([r[k] for k in ('source','identifier','event','previous_digest','digest','url')])) and r['route'] == ROUTE and r['legal_applicability'] == 'UNASSESSED', 'invalid predecessor work item')
    return rows, 'HASH_VERIFIED'


def attach(root, previous, previous_state, packets):
    rows = dict(previous)
    seen = 0
    for packet in packets:
        seen += 1
        for key, row in packet.items():
            rows.setdefault(key, row)
    raw = b''.join(encode(rows[k]) + b'\n' for k in sorted(rows))
    report = json.loads((root / 'report.json').read_bytes())
    report['files_sha256'][ROWS] = digest(raw)
    report['counts']['discovery_candidates'] = len(rows)
    report['catalogue_delivery'] = {'state': 'REVIEW_QUEUE_AVAILABLE' if rows else 'NO_RETAINED_CANDIDATES',
                                    'predecessor': previous_state, 'packets_verified': seen,
                                    'scope': 'retained official publisher candidate artifacts plus the hash-verified predecessor ledger',
                                    'authority': 'review_intake_only'}
    (root / ROWS).write_bytes(raw)
    (root / 'report.json').write_text(json.dumps(report,indent=1)+'\n')
    return report['catalogue_delivery']


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--previous-report', type=Path)
    ap.add_argument('--previous-rows', type=Path)
    args = ap.parse_args()
    prior, state = from_previous(args.previous_report, args.previous_rows)
    archives = sorted(artifact_pages(), key=lambda a: a['id'])
    print(json.dumps(attach(args.out, prior, state, (read_packet(a) for a in archives))))


if __name__ == '__main__':
    main()
