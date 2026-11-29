import json

from spine.discovery import observe, parse


def canada(*rows, truncated=False):
    return json.dumps({'truncated': truncated, 'tree': [
        {'type': 'blob', 'path': 'eng/acts/' + name + '.xml', 'sha': version * 40}
        for name, version in rows]}).encode()


def test_added_changed_absent_are_only_catalogue_events():
    before, receipt, events = observe('ca-justice-xml', None, lambda _: canada(('A', 'a'), ('B', 'b')))
    assert (receipt['status'], events) == ('BASELINE', [])
    after, _, events = observe('ca-justice-xml', before, lambda _: canada(('B', 'a'), ('C', 'd')))
    assert {e['event'] for e in events} == {'ENTRY_REVISED', 'ENTRY_ADDED_TO_INDEX', 'ABSENT_FROM_PUBLISHER_INDEX'}
    same, _, events = observe('ca-justice-xml', after, lambda _: canada(('C', 'd'), ('B', 'a')))
    assert same == after and not events


def test_failed_or_partial_read_keeps_prior_state():
    prior = parse('ca-justice-xml', canada(('A', 'a')))
    for data in [b'bot challenge', canada(truncated=True), canada(), canada(('A', 'a'), ('A', 'b'))]:
        state, receipt, events = observe('ca-justice-xml', prior, lambda _: data)
        assert state == prior and receipt['status'] == 'UNCHECKABLE' and events == []


def test_rotating_feed_never_implies_removal():
    def feed(number):
        return json.dumps({'results': [{'html_url': 'https://www.federalregister.gov/documents/' + number,
                           'document_number': number, 'publication_date': '2026-11-29', 'title': 'Example', 'type': 'Notice'}]}).encode()
    before = parse('us-federal-register', feed('A'))
    _, _, events = observe('us-federal-register', before, lambda _: feed('B'))
    assert [e['event'] for e in events] == ['ENTERED_OBSERVED_WINDOW']


def test_each_publisher_parser_has_a_recognizable_identifier():
    fixtures = {
        'de-federal-xml': b'<items><item><link>http://www.gesetze-im-internet.de/test/xml.zip</link></item></items>',
        'jp-egov-lawlist': b'<DataRoot><Result><Code>0</Code></Result><ApplData><Category>1</Category><LawNameListInfo><LawId>ABC</LawId></LawNameListInfo></ApplData></DataRoot>',
        'de-promulgations': b'<rss><channel><item><guid>https://www.recht.bund.de/eli/test</guid></item></channel></rss>',
        'intl-rfc-index': b'<rfc-index><rfc-entry><doc-id>RFC123</doc-id></rfc-entry></rfc-index>',
        'gb-legislation': b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://www.legislation.gov.uk/id/test</id></entry></feed>',
        'au-registrations': b'{"value":[{"id":"C2026A00001","name":"Example","asMadeRegisteredAt":"2026-11-29"}]}',
        'za-acts': b'<a href="/documents/acts/test">Test</a><a href="/about">About</a>',
        'uy-gazette-index': b'var fecha = "27/11/2026"; <option value="indice.pdf">',
    }
    for source, data in fixtures.items():
        assert len(parse(source, data)) == 1


def test_multiple_notices_share_a_german_gazette_reference():
    head = '<item><guid>https://www.recht.bund.de/eli/test</guid><description>'
    items = [head + a + '</description></item>' for a in ['Alpha', 'Beta']]
    def read(values):
        return ('<rss><channel>' + ''.join(values) + '</channel></rss>').encode()
    before = parse('de-promulgations', read(items))
    after, receipt, events = observe('de-promulgations', before, lambda _: read(items[::-1]))
    assert before == after and receipt['status'] == 'INDEX_UNCHANGED' and not events


def test_single_source_notification_fresh_read_preserves_other_sources(tmp_path, monkeypatch):
    import sys
    from spine import discovery
    kept = {'gb-legislation': {'old': ['https://example.org', 'frozen']}}
    state = tmp_path / 'index.json'
    state.write_text(json.dumps(kept))
    calls = []
    def run_one(source, previous):
        calls.append(source)
        return {'new': ['https://example.org', 'observed']}, {'status': 'BASELINE', 'source': source}, []
    monkeypatch.setattr(discovery, 'observe', run_one)
    monkeypatch.setattr(sys, 'argv', ['test', '--profile', 'window', '--source', 'au-registrations', '--output', str(tmp_path / 'receipt'), '--state', str(state)])
    assert discovery.main() == 0
    assert calls == ['au-registrations'] and json.loads(state.read_text())['gb-legislation'] == kept['gb-legislation']
