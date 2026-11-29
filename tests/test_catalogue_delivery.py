from pathlib import Path
import json
import pytest
from spine.catalogue_delivery import ROWS, attach, from_previous, qualified
from spine.discovery import SOURCES, digest, encode


def replay():
    historical = json.loads(Path('reports/discovery-2026-11-29.json').read_bytes())['publisher_version_replay']
    rows = historical['candidates']
    # Historical publisher bytes; the wrapping receipt and run identity here are local test fixtures.
    source = {'source': 'ca-justice-xml','scope':'full','url':SOURCES['ca-justice-xml'][1], 'status':'CANDIDATES',
              'response_sha256':historical['head']['response_sha256'],'index_sha256':'a'*64,'candidates':len(rows),
              'checked_at':historical['checked_at']}
    receipt = {'schema':'csoai.official-catalogue-observation/1','sources':[source],'candidates':len(rows),'legal_applicability':'UNASSESSED'}
    return receipt, rows


def encode_rows(rows):
    return b''.join(encode(x)+b'\n' for x in rows)


def test_real_publisher_delta_replay_and_retry(tmp_path):
    receipt, rows = replay()
    packet = qualified(encode(receipt),encode_rows(rows),1,1)
    assert len(packet) == 60
    assert sum(x['event']=='ENTRY_REVISED' for x in packet.values()) == 54
    assert {r['legal_applicability'] for r in packet.values()} == {'UNASSESSED'}
    report = tmp_path / 'report.json'
    report.write_text('{"files_sha256":{},"counts":{}}')
    attach(tmp_path,{},'NONE',[packet,packet]); first = (tmp_path / ROWS).read_bytes()
    prev,state=from_previous(report,tmp_path / ROWS)
    attach(tmp_path,prev,state,[packet]); assert first == (tmp_path / ROWS).read_bytes()
    assert json.loads(report.read_bytes())['files_sha256'][ROWS] == digest(first)
    (tmp_path / ROWS).write_bytes(first+b' ')
    with pytest.raises(ValueError): from_previous(report,tmp_path / ROWS)


def test_source_failures_and_invalid_counts_do_not_deliver():
    receipt, rows = replay(); source=receipt['sources'][0]
    source['status']='UNCHECKABLE'
    with pytest.raises(ValueError): qualified(encode(receipt),encode_rows(rows),1,1)
    source['status']='CANDIDATES';receipt['candidates']-=1
    with pytest.raises(ValueError): qualified(encode(receipt),encode_rows(rows),1,1)


def test_institutional_directory_event_has_only_review_authority():
    receipt, rows = replay(); receipt['sources'][0]['observation_kind']='INSTITUTIONAL_DIRECTORY'
    reqs=qualified(encode(receipt),encode_rows(rows),1,1)
    assert {r['publication_kind'] for r in reqs.values()} == {'INSTITUTIONAL_DIRECTORY'}
    assert {r['route'] for r in reqs.values()} == {'VERIFY_PUBLICATION_STATUS_AND_ASSESS_SCOPE'}


def test_empty_retained_window_has_an_explicit_state(tmp_path):
    (tmp_path/'report.json').write_text('{"files_sha256":{},"counts":{}}')
    state=attach(tmp_path,{},'NONE',[])
    assert state['state']=='NO_RETAINED_CANDIDATES' and (tmp_path/ROWS).read_bytes()==b''


def test_two_real_versions_are_addressed_by_native_commit_and_basis_survives(tmp_path):
    from spine.canada_revision_replay import BASE, recover
    base, head = '1'*40, '2'*40
    uri = BASE+'/git/trees/'
    def tree(code):
        return encode({'truncated':False,'tree':[{'type':'blob','path':'eng/acts/P.xml','sha':code*40}]})
    values={BASE+'/commits/main':encode({'sha':head,'parents':[{'sha':base}]}),
            uri+base+'?recursive=1':tree('b'),uri+head+'?recursive=1':tree('a')}
    recover(tmp_path,values.__getitem__)
    result=qualified((tmp_path/'receipt.json').read_bytes(), (tmp_path/'review-queue.jsonl').read_bytes(),42,1)
    assert len(result)==1 and next(iter(result.values()))['observation_basis']=='PUBLISHER_VERSION_REPLAY'
