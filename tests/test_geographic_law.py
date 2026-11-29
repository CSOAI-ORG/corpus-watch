import datetime as dt
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from spine import adapters, corpus, estonia as ee, legal_guides as guides

DAY = dt.date(2026, 11, 29)
CURRENT = {'terviktekstID': ee.GROUP, 'lyhend': 'IKS', 'pealkiri': ee.TITLE, 'staatus':'avaldatud',
           'tekst':'terviktekst', 'liik':'seadus', 'mitteJoustunud':False, 'kehtivKehtetus':False,
           'kehtivus': {'algus':'2026-10-01', 'lopp':None}, 'globaalID':130062026052}


def search(hits, total=None):
    return json.dumps({'staatus':'OK','metaandmed':{'kokku':len(hits) if total is None else total},'aktid':hits})


def xml(content, version='130062026052', start='2026-10-01'):
    return f'<oigusakt xmlns="{ee.NS[1:-1]}"><metaandmed><lyhend>IKS</lyhend><globaalID>{version}</globaalID><terviktekstiGrupiID>{ee.GROUP}</terviktekstiGrupiID><kehtivus><kehtivuseAlgus>{start}</kehtivuseAlgus></kehtivus></metaandmed><sisu>{content}</sisu></oigusakt>'


def section(number, text, superscript=''):
    attr = f' ylaIndeks="{superscript}"' if superscript else ''
    key = 'para' + number + ('b' + superscript if superscript else '')
    return f'<paragrahv id="{key}"><paragrahvNr{attr}>{number}</paragrahvNr><kuvatavNr>§ {number}</kuvatavNr><sisuTekst><tavatekst>{text}</tavatekst></sisuTekst></paragrahv>'


def test_current_search_matches_group_status_dates_and_unique_edition():
    assert ee.edition(search([dict(CURRENT, kehtivKehtetus=True), CURRENT]), DAY) == '130062026052'
    for body in (search([CURRENT,CURRENT]), search([CURRENT],33), search([dict(CURRENT, terviktekstID=1)]),
                 search([dict(CURRENT, kehtivus={'algus':'2025-01-01','lopp':'2026-03-09'})])):
        with pytest.raises(ValueError):
            ee.edition(body, DAY)
    for document in (xml('', start='2027-01-01'), xml('', version='000000000000')):
        with pytest.raises(ValueError):
            ee.validate(ET.fromstring(document),'130062026052',DAY)


def test_sections_remain_separate_and_anchor_structural_changes():
    raw = xml(section('2','alpha <sup>1</sup>')+section('2','omega','1'))
    mapped = ee.sections(raw)
    assert list(mapped) == ['para2','para2b1']
    assert '^1' in mapped['para2']
    rows = [{'provision_id':k,'number':k,'text':v,'provision_sha256':corpus.provision_hash(v)} for k,v in mapped.items()]
    result = ee.compare(rows, xml(section('2','beta <sup>1</sup>')))
    assert result['para2']['class'] == 'AMENDED'
    assert result['para2b1']['class'] == 'UNKNOWN'
    with pytest.raises(ValueError):
        ee.sections(xml(section('2','a')+section('2','a')))


def test_frozen_wave_contents_reproduce_all_hashes_and_root():
    base = Path('data/inputs')
    rows = [json.loads(s) for s in (base/'provisions_estonia.jsonl').read_text().splitlines()]
    reg = json.loads((base/'registry_estonia.jsonl').read_text())
    assert len(rows) == reg['provisions_frozen'] == 78
    assert len({r['provision_sha256'] for r in rows}) == 78
    assert all(adapters.route(r).name == 'ee_riigi_teataja' for r in rows)
    assert reg['instrument_root'] == corpus.corpus_root({r['provision_id']:corpus.provision_hash(r['text']) for r in rows})


def test_guide_labels_count_and_no_visits_or_people():
    def listing(n):
        return json.dumps({'errCode':200,'data':{'guides':f'<h2>Showing {n} Guides</h2><span>18022</span><a class="bold" href="https://guides.loc.gov/law-solomon-Islands">Guide to Law Online: Solomon Islands</a>'}})
    rows = guides.entries(listing(1))
    assert guides.locate(rows, {'SB':{'country_or_area':'Solomon Islands'}}) == {'SB':'https://guides.loc.gov/law-solomon-Islands'}
    assert set(rows[0]) == {'identifier','name','directory_url','kind','publisher_last_update'}
    with pytest.raises(ValueError):
        guides.entries(listing(2))
