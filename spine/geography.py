"""Match the national/area inventory to the English UN Statistics Division M49 table."""
import argparse
from collections import Counter, defaultdict
import datetime as dt
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from .discovery import digest, encode, fetch
from .inputs import load
from . import legal_guides

SOURCE = 'https://unstats.un.org/unsd/methodology/m49/overview/'
HEADERS = ('Region Name', 'Country or Area', 'M49 Code', 'ISO-alpha2 Code')


class ReferenceTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.table = False
        self.closed = False
        self.row = self.cell = None
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == 'table' and dict(attrs).get('id') == 'downloadTableEN':
            if self.table or self.closed:
                raise ValueError('duplicate M49 English reference table')
            self.table = True
        if self.table and tag == 'tr':
            self.row = []
        if self.table and tag in ('td', 'th') and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if not self.table:
            return
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(''.join(self.cell).strip())
            self.cell = None
        if tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None
        if tag == 'table':
            self.closed = True
            self.table = False


def reference(data):
    parser = ReferenceTable()
    parser.feed(data.decode('utf-8-sig'))
    parser.close()
    if not parser.closed or len(parser.rows) < 2:
        raise ValueError('missing or incomplete M49 English table')
    header = parser.rows[0]
    cols = [header.index(name) for name in HEADERS]
    areas = {}
    ids = set()
    for row in parser.rows[1:]:
        if len(row) != len(header):
            raise ValueError('incomplete M49 row')
        region, area, m49, code = [row[i] for i in cols]
        if not area or not re.fullmatch('[A-Z]{2}', code) or not re.fullmatch('[0-9]{3}', m49) or code in areas or m49 in ids:
            raise ValueError('invalid or duplicate M49 identifier')
        areas[code] = {'country_or_area': area, 'region': region or None, 'm49': m49}
        ids.add(m49)
    return areas


def coverage(areas, registry):
    by_code = defaultdict(Counter)
    for row in registry.values():
        if row['freeze_mode'] not in ('FULL_TEXT', 'IDS_ONLY', 'NOT_FROZEN'):
            raise ValueError('unrecognized freeze mode')
        by_code[row['jurisdiction']][row['freeze_mode']] += 1
    region_counts = defaultdict(Counter)
    gaps = []
    for code, area in sorted(areas.items()):
        counts = by_code.get(code, {})
        region = region_counts[area['region'] or 'NO_REGION_ASSIGNED']
        region['reference_areas'] += 1
        region['with_registry_entry'] += int(bool(counts))
        region['with_full_text_instrument'] += int(bool(counts.get('FULL_TEXT')))
        if not counts or not counts.get('FULL_TEXT'):
            gaps.append({'code': code, **area, 'registered_instruments': sum(counts.values()),
                         'next_evidence': 'LOCATE_OFFICIAL_INSTRUMENT' if not counts else 'ACQUIRE_VERIFIABLE_PROVISION_TEXT'})
    totals = Counter()
    for region in region_counts.values():
        totals.update(region)
    extras = [{ 'registry_code': key, 'instruments_by_freeze_mode': by_code[key]}
              for key in sorted(by_code.keys() - areas.keys())]
    return {'counts': totals, 'by_region': region_counts, 'registry_codes_outside_reference': extras, 'geographic_gaps': gaps}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--inputs', type=Path, default=Path('data/inputs'))
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--catalogue-receipt', type=Path)
    args = ap.parse_args()
    data = fetch(SOURCE)
    observed = dt.datetime.now(dt.timezone.utc).isoformat()
    area = reference(data)
    inputs = load(str(args.inputs))
    rows = inputs['registry']
    input_hashes = {name: digest((args.inputs / name).read_bytes()) for name in inputs['files']}
    result = {'schema': 'csoai.geographic-registry-gaps/1', 'source_url': SOURCE,
              'retrieved_at': observed, 'response_sha256': digest(data), 'parsed_reference_sha256': digest(encode(area)),
              'input_files_sha256': input_hashes, 'instrument_count': len(rows), 'registry_conflicts': inputs['registry_conflicts'],
              'interpretation': 'Country and area codes where the registry directly lists an instrument. Regional instruments, territorial extension, case applicability and live regulatory coverage require separate evidence.',
              **coverage(area, rows)}
    if args.catalogue_receipt:
        receipt = json.loads(args.catalogue_receipt.read_bytes())
        loc = next((r for r in receipt["sources"] if r["source"] == legal_guides.ID), {})
        matched = legal_guides.locate(loc.get("directory_entries", []), area)
        missing = [r for r in result["geographic_gaps"] if not r["registered_instruments"]]
        for row in missing:
            if row["code"] in matched:
                row["legal_research_guide_url"] = matched[row["code"]]
        result["legal_guide_discovery"] = {"source_url": legal_guides.HOME, "status": loc.get("status", "NOT_OBSERVED"),
            "response_sha256": loc.get("response_sha256"), "checked_at": loc.get("checked_at"),
            "published_guides": loc.get("entries"), "matched_m49_areas": len(matched),
            "missing_registry_areas_with_guide": sum(r["code"] in matched for r in missing),
            "interpretation": "Research locators. National publisher, promulgation, applicability and legal text require separate evidence."}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result['counts']))


if __name__ == '__main__':
    main()
