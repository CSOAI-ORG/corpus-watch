"""Recover one actual adjacent publisher revision for the Canadian federal English XML register."""
import argparse
import json
from pathlib import Path
import re

from .discovery import digest, encode, fetch, observe, parse

SOURCE = 'ca-justice-xml'
BASE = 'https://api.github.com/repos/justicecanada/laws-lois-xml'


def recover(out, get=fetch):
    head = json.loads(get(BASE + '/commits/main'))
    commits = [head['parents'][0]['sha'], head['sha']]
    if any(not re.fullmatch('[a-f0-9]{40}', ref) for ref in commits) or commits[0] == commits[1]:
        raise ValueError('invalid publisher revision pair')
    urls = [BASE + '/git/trees/' + ref + '?recursive=1' for ref in commits]
    raws = [get(u) for u in urls]
    before = parse(SOURCE, raws[0]); _, receipt, events = observe(SOURCE, before, lambda _: raws[1])
    if receipt['status'] not in ('CANDIDATES','INDEX_UNCHANGED'):
        raise ValueError('publisher version comparison unavailable')
    receipt['observation_basis'] = 'PUBLISHER_VERSION_REPLAY'
    receipt['publisher_revisions'] = [{'commit': ref, 'source_url': url, 'response_sha256': digest(raw)}
                                      for ref, url, raw in zip(commits, urls, raws)]
    out.mkdir(parents=True, exist_ok=True)
    (out / 'receipt.json').write_bytes(encode({'schema':'csoai.official-catalogue-observation/1',
        'scope':'consecutive publisher revisions', 'sources':[receipt], 'candidates':len(events), 'legal_applicability':'UNASSESSED'}))
    (out / 'review-queue.jsonl').write_bytes(b''.join(encode(r)+b'\n' for r in events))
    print(json.dumps({'base':commits[0], 'head':commits[1], 'candidates':len(events)}))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    recover(parser.parse_args().out)
