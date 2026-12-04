from pathlib import Path
import json
import pytest
from spine.geography import HEADERS, coverage, reference


def doc(cells, end='</table>'):
    return ('<table id="downloadTableEN"><tr>' + ''.join('<th>'+s+'</th>' for s in HEADERS) + '</tr>'
            + ''.join('<tr>' + ''.join('<td>'+s+'</td>' for s in row) + '</tr>' for row in cells) + end).encode()


def test_geographic_presence_and_full_text_are_separate():
    areas = reference(doc([['Americas', 'Canada', '124', 'CA'], ['Oceania', 'Australia', '036', 'AU'], ['Asia', 'Japan', '392', 'JP']]))
    registry = {'a': {'jurisdiction': 'CA', 'freeze_mode': 'IDS_ONLY'}, 'b': {'jurisdiction': 'JP', 'freeze_mode':'FULL_TEXT'},
                'c': {'jurisdiction': 'EU', 'freeze_mode':'FULL_TEXT'}}
    r = coverage(areas, registry)
    assert r['counts'] == {'reference_areas':3, 'with_registry_entry':2, 'with_full_text_instrument':1}
    assert [(x['code'], x['next_evidence']) for x in r['geographic_gaps']] == [('AU','LOCATE_OFFICIAL_INSTRUMENT'),('CA','ACQUIRE_VERIFIABLE_PROVISION_TEXT')]
    assert [x['registry_code'] for x in r['registry_codes_outside_reference']] == ['EU']


def test_incomplete_or_duplicate_reference_rejected():
    row = ['Americas', 'Canada', '124', 'CA']
    for bad in [doc([row], end=''), doc([row, row]), doc([row[:-1]])]:
        with pytest.raises(ValueError):
            reference(bad)


def test_published_gap_rows_reconcile():
    p = Path('reports/geographic-coverage-2026-11-29.json')
    r = json.loads(p.read_bytes()); c = r['counts']; gaps = r['geographic_gaps']
    assert sum(g['registered_instruments'] == 0 for g in gaps) == c['reference_areas'] - c['with_registry_entry']
    assert len(gaps) == c['reference_areas'] - c['with_full_text_instrument']
    assert len({g['code'] for g in gaps}) == len(gaps)
    assert len(r['response_sha256']) == 64 and r['input_files_sha256']
