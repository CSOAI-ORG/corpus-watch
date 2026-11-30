"""Detect register metadata changes outside the frozen inputs. An entry is a review candidate."""
import argparse
import datetime as dt
from email.utils import parsedate_to_datetime
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


from . import eu_amending_acts, issuer_directories, japan_updates, legal_guides, oecd_ai


# full = enumerated publisher collection, window = bounded publisher feed/page.
SOURCES = {
    **issuer_directories.SOURCES,
    japan_updates.SOURCE: ("window", japan_updates.URL),
    oecd_ai.SOURCE: ("full", oecd_ai.URL),
    eu_amending_acts.SOURCE: ('window', eu_amending_acts.URL),
    legal_guides.ID: ("full", legal_guides.URL),
    'ca-justice-xml': ('full', 'https://api.github.com/repos/justicecanada/laws-lois-xml/git/trees/main?recursive=1'),
    'de-federal-xml': ('full', 'https://www.gesetze-im-internet.de/gii-toc.xml'),
    'jp-egov-lawlist': ('full', 'https://laws.e-gov.go.jp/api/1/lawlists/1'),
    'intl-rfc-index': ('full', 'https://www.rfc-editor.org/rfc-index.xml'),
    'de-promulgations': ('window', 'https://www.gesetze-im-internet.de/aktuDienst-rss-feed.xml'),
    'gb-legislation': ('window', 'https://www.legislation.gov.uk/all/data.feed'),
    'us-federal-register': ('window', 'https://www.federalregister.gov/api/v1/documents.json?per_page=30&order=newest'),
    'au-registrations': ('window', 'https://api.prod.legislation.gov.au/v1/titles?$top=25&$orderby=asMadeRegisteredAt%20desc&$select=id,name,asMadeRegisteredAt'),
    'za-acts': ('window', 'https://www.gov.za/documents/acts'),
    'uy-gazette-index': ('window', 'https://www.impo.com.uy/diariooficial'),
}
LIMIT = 24 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8')


class ActLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = set()

    def handle_starttag(self, tag, attrs):
        path = dict(attrs).get('href', '')
        if tag == 'a' and re.fullmatch(r'/documents/acts/[\w-]+', path):
            self.paths.add(path)


def rows(source, data):
    if source == oecd_ai.SOURCE:
        for key, row in json.loads(data)["entries"].items():
            yield key, row[0], row[1:]
    elif source == japan_updates.SOURCE:
        yield from japan_updates.entries(data)
    elif source == legal_guides.ID:
        for guide in legal_guides.entries(data):
            yield guide["identifier"], guide["directory_url"], guide
    elif source in issuer_directories.SOURCES:
        for entry in issuer_directories.entries(source, data):
            yield entry['identifier'], entry['directory_url'], entry
    elif source == eu_amending_acts.SOURCE:
        yield from eu_amending_acts.entries(data)
    elif source == 'ca-justice-xml':
        body = json.loads(data)
        if body.get('truncated') is not False:
            raise ValueError('incomplete publisher tree')
        for item in body['tree']:
            key = item['path']
            if item['type'] == 'blob' and re.fullmatch(r'eng/(acts|regulations)/.+\.xml', key):
                version = item['sha']
                if not re.fullmatch('[0-9a-f]{40}', version):
                    raise ValueError('invalid publisher blob')
                yield key, 'https://api.github.com/repos/justicecanada/laws-lois-xml/git/blobs/' + version, [version]
    elif source == 'de-federal-xml':
        for entry in ET.fromstring(data).findall('item'):
            url = urlsplit(entry.findtext('link', ''))
            if url.hostname != 'www.gesetze-im-internet.de' or not url.path.endswith('/xml.zip'):
                raise ValueError('invalid XML package identifier')
            yield url.path, 'https://www.gesetze-im-internet.de' + url.path, [entry.findtext('title')]
    elif source == 'jp-egov-lawlist':
        root = ET.fromstring(data)
        if root.findtext('Result/Code') != '0' or root.findtext('ApplData/Category') != '1':
            raise ValueError('publisher rejected law list')
        for entry in root.findall('ApplData/LawNameListInfo'):
            key = entry.findtext('LawId', '')
            if not re.fullmatch('[A-Z0-9]+', key):
                raise ValueError('invalid e-Gov law ID')
            yield key, 'https://laws.e-gov.go.jp/law/' + key, [entry.findtext(x) for x in ('LawName', 'LawNo', 'PromulgationDate')]
    elif source == 'intl-rfc-index':
        for entry in ET.fromstring(data).findall('{*}rfc-entry'):
            key = entry.findtext('{*}doc-id', '')
            if not re.fullmatch(r'RFC\d+', key):
                raise ValueError('invalid RFC identifier')
            fields = [entry.findtext('{*}' + f) for f in ('title', 'current-status', 'publication-status', 'stream')]
            for relation in ('obsoletes', 'obsoleted-by', 'updates', 'updated-by'):
                fields.append(sorted(x.text for x in entry.findall('{*}' + relation + '/{*}doc-id')))
            yield key, 'https://www.rfc-editor.org/info/' + key.lower(), fields
    elif source == 'de-promulgations':
        notices = {}
        for entry in ET.fromstring(data).findall('channel/item'):
            key = entry.findtext('guid', '')
            if urlsplit(key).hostname != 'www.recht.bund.de':
                raise ValueError('invalid gazette identifier')
            notices.setdefault(key, set()).add((entry.findtext('title', ''), entry.findtext('description', '')))
        for key, references in notices.items():
            yield key, key, sorted(references)
    elif source == 'gb-legislation':
        for entry in ET.fromstring(data).findall('{http://www.w3.org/2005/Atom}entry'):
            key = urlsplit(entry.findtext('{*}id', ''))
            if key.hostname != 'www.legislation.gov.uk' or not key.path.startswith('/id/'):
                raise ValueError('invalid legislation identifier')
            yield key.path, 'https://www.legislation.gov.uk' + key.path, [entry.findtext('{*}updated'), entry.findtext('{*}title')]
    elif source == 'us-federal-register':
        for item in json.loads(data)['results']:
            if urlsplit(item['html_url']).hostname != 'www.federalregister.gov':
                raise ValueError('invalid Federal Register record')
            yield item['document_number'], item['html_url'], [item['publication_date'], item['title'], item['type']]
    elif source == 'au-registrations':
        for item in json.loads(data)['value']:
            key = item['id']
            if not re.fullmatch('[A-Z0-9]+', key):
                raise ValueError('invalid Federal Register of Legislation title')
            yield key, 'https://www.legislation.gov.au/' + key, [item['name'], item['asMadeRegisteredAt']]
    elif source == 'za-acts':
        links = ActLinks()
        links.feed(data.decode('utf-8'))
        for path in sorted(links.paths):
            yield path, 'https://www.gov.za' + path, [path]
    elif source == 'uy-gazette-index':
        dates = re.findall(rb'\bvar fecha = "(\d{2}/\d{2}/\d{4})";', data)
        if len(dates) != 1 or b'value="indice.pdf"' not in data:
            raise ValueError('dated gazette index unavailable')
        day = dt.datetime.strptime(dates[0].decode(), '%d/%m/%Y').date()
        yield day.isoformat(), 'https://www.impo.com.uy/diariooficial/' + day.strftime('%Y/%m/%d') + '/indice.pdf', [day.isoformat()]
    else:
        raise ValueError('unrecognized source')


def parse(source, data):
    result = {}
    for key, url, fields in rows(source, data):
        if not key or key in result:
            raise ValueError('missing or duplicate publisher identifier')
        result[key] = [url, digest(encode(fields))]
    if not result:
        raise ValueError('no recognizable catalogue records')
    return result


def fetch(url):
    req = Request(url, headers={'User-Agent': 'CSOAI-corpus-watch/1.0 (+https://councilof.ai)'})
    with urlopen(req, timeout=25) as response:
        if response.status != 200 or urlsplit(response.geturl()).hostname != urlsplit(url).hostname:
            raise ValueError('unexpected origin or status')
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError('response exceeds collection limit')
        return data


def publisher_clock(source, data):
    """A timestamp present in the publisher response, with the meaning retained."""
    if source == 'de-promulgations':
        stamps = [parsedate_to_datetime(e.text).isoformat() for e in ET.fromstring(data).findall('channel/item/pubDate') if e.text]
        return {'kind': 'rss_pubDate', 'value': max(stamps, default=None)}
    if source == 'gb-legislation':
        return {'kind': 'atom_feed_updated', 'value': ET.fromstring(data).findtext('{*}updated')}
    if source == 'us-federal-register':
        return {'kind': 'publication_date', 'value': max(r['publication_date'] for r in json.loads(data)['results'])}
    if source == 'au-registrations':
        return {'kind': 'as_made_registered_at_as_published', 'value': max(r['asMadeRegisteredAt'] for r in json.loads(data)['value'])}
    if source == 'uy-gazette-index':
        return {'kind': 'gazette_issue_date', 'value': next(rows(source, data))[0]}
    return None


def observe(source, previous, getter=fetch):
    scope, url = SOURCES[source]
    receipt = {'source': source, 'scope': scope, 'url': url, 'started_at': dt.datetime.now(dt.timezone.utc).isoformat()}
    try:
        data = oecd_ai.fetch_collection(getter) if source == oecd_ai.SOURCE else getter(url)
        if source == oecd_ai.SOURCE:
            receipt.update(oecd_ai.describe(data))
        current = parse(source, data)
        if source in issuer_directories.SOURCES:
            receipt['observation_kind'] = 'INSTITUTIONAL_DIRECTORY'
            receipt['mandate_and_current_law'] = 'UNASSESSED'
            receipt['directory_entries'] = list(issuer_directories.entries(source, data))
        if source == legal_guides.ID:
            receipt.update(observation_kind="LEGAL_RESEARCH_GUIDE", directory_entries=legal_guides.entries(data),
                           guide_collection_url=legal_guides.HOME, legal_authority_and_current_law="UNASSESSED")
        receipt['publisher_clock'] = publisher_clock(source, data)
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as exc:
        receipt.update(checked_at=dt.datetime.now(dt.timezone.utc).isoformat(), status='UNCHECKABLE', error=f'{type(exc).__name__}: {exc}'[:240])
        return previous, receipt, []
    receipt.update(checked_at=dt.datetime.now(dt.timezone.utc).isoformat(), response_sha256=digest(data), entries=len(current), index_sha256=digest(encode(current)))
    if previous is None:
        receipt['status'] = 'BASELINE'
        return current, receipt, []
    events = []
    for key, (url, version) in sorted(current.items()):
        before = previous.get(key)
        if before != [url, version]:
            events.append({'source': source, 'identifier': key, 'url': url, 'previous_digest': before[1] if before else None,
                           'digest': version, 'event': 'ENTRY_REVISED' if before else 'ENTRY_ADDED_TO_INDEX' if scope == 'full' else 'ENTERED_OBSERVED_WINDOW'})
    if scope == 'full':
        for key in sorted(previous.keys() - current.keys()):
            events.append({'source': source, 'identifier': key, 'url': previous[key][0], 'previous_digest': previous[key][1],
                           'digest': None, 'event': 'ABSENT_FROM_PUBLISHER_INDEX'})
    receipt.update(status='OBSERVED', candidates=len(events))
    receipt['status'] = 'CANDIDATES' if events else 'INDEX_UNCHANGED'
    return current, receipt, events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--profile', choices=('full', 'window'), required=True)
    parser.add_argument('--source', choices=sorted(SOURCES), help='poll one configured publisher in this profile')
    args = parser.parse_args()
    if args.source and SOURCES[args.source][0] != args.profile:
        parser.error('source belongs to another profile')
    state = json.loads(args.state.read_bytes()) if args.state.is_file() else {}
    receipts, events = [], []
    for source, (scope, _) in SOURCES.items():
        if scope != args.profile or (args.source and source != args.source):
            continue
        previous = state.get(source)
        if source == oecd_ai.SOURCE and previous is None:
            previous = oecd_ai.frozen_index()
        current, receipt, candidates = observe(source, previous)
        if current is not None:
            state[source] = current
        if source == oecd_ai.SOURCE and receipt["status"] != "UNCHECKABLE":
            oecd_ai.export_receipt(args.output / "oecd-ai-policies", current, receipt)
        receipts.append(receipt)
        events.extend(candidates)
    args.output.mkdir(parents=True, exist_ok=True)
    args.state.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.state.with_suffix('.tmp')
    tmp.write_bytes(encode(state))
    tmp.replace(args.state)
    (args.output / 'receipt.json').write_bytes(encode({'schema': 'csoai.official-catalogue-observation/1',
        'scope': 'publisher index metadata', 'sources': receipts, 'candidates': len(events), 'legal_applicability': 'UNASSESSED'}))
    (args.output / 'review-queue.jsonl').write_bytes(b''.join(encode(event) + b'\n' for event in events))
    print(json.dumps([(r['source'], r['status'], r.get('entries')) for r in receipts]))
    return int(any(r['status'] == 'UNCHECKABLE' for r in receipts))


if __name__ == '__main__':
    raise SystemExit(main())
