import json
import pytest
from spine import discovery, issuer_directories as directory


def test_relay_only_the_directory_marked_institutional_website():
    html = b'<table><tr><td>Example Privacy Authority</td><td><a href="https://gov.example/"><img src="/homepage_30.png"></a><a href="https://social.example/user"><img src="/social_30.png"></a></td></tr></table>'
    current, receipt, events = discovery.observe(directory.GPA_MEMBERS, None, getter=lambda _: html)
    assert len(current) == 1 and events == []
    assert receipt['mandate_and_current_law'] == 'UNASSESSED'
    assert receipt['directory_entries'][0]['directory_url'] == 'https://gov.example/'
    _, receipt, events = discovery.observe(directory.GPA_MEMBERS, current, getter=lambda _: html.replace(b'gov.example', b'new.gov.example'))
    assert events[0]['event'] == 'ENTRY_REVISED'
    assert 'social.example' not in json.dumps(receipt)


def test_agency_ids_link_to_the_publisher_document_collection():
    entry = dict(id=2, name='Example Office',url='https://www.federalregister.gov/agencies/example-office',recent_articles_url='https://www.federalregister.gov/api/v1/documents?conditions%5Bagency_ids%5D%5B%5D=2&order=newest')
    result = list(directory.entries(directory.US_AGENCIES, json.dumps([entry]).encode()))
    assert result[0]['identifier'] == '2' and result[0]['documents_url'] == entry['recent_articles_url']
    with pytest.raises(ValueError):
        list(directory.entries(directory.US_AGENCIES, json.dumps([{**entry, 'url': 'https://unverified.example'}]).encode()))
