"""Institutional discovery references. Directory inclusion alone establishes no legislative mandate."""
from html.parser import HTMLParser
import json
import re
from urllib.parse import parse_qs, urlsplit

US_AGENCIES = 'us-federal-register-agencies'
GPA_MEMBERS = 'intl-privacy-authority-websites'
SOURCES = {
    US_AGENCIES: ('full', 'https://www.federalregister.gov/api/v1/agencies.json'),
    GPA_MEMBERS: ('full', 'https://globalprivacyassembly.com/participation-in-the-assembly/members-online/'),
}


class MemberSites(HTMLParser):
    """The directory explicitly marks institutional websites with its homepage icon."""
    def __init__(self):
        super().__init__()
        self.records = []
        self.label = None
        self.cell = 0
        self.in_cell = False
        self.href = None
        self.sites = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == 'tr':
            self.label, self.sites, self.cell = [], [], 0
        elif tag == 'td' and self.label is not None:
            self.cell += 1
            self.in_cell = True
        elif tag == 'a' and self.in_cell and self.cell > 1:
            self.href = attr.get('href')
        elif tag == 'img' and self.href and urlsplit(attr.get('src', '')).path.rsplit('/', 1)[-1] == 'homepage_30.png':
            target = urlsplit(self.href)
            if target.scheme not in ('http','https') or not target.hostname or target.username or target.password:
                raise ValueError('Unexpected institutional website locator')
            self.sites.append(self.href)

    def handle_data(self, data):
        if self.label is not None and self.in_cell and self.cell == 1:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag == 'a':
            self.href = None
        elif tag == 'td':
            self.in_cell = False
        elif tag == 'tr' and self.label is not None:
            name = ' '.join(''.join(self.label).split())
            if self.sites:
                if not name or len(self.sites) != 1:
                    raise ValueError('Ambiguous institutional directory row')
                self.records.append((name, self.sites[0]))
            self.label, self.href, self.in_cell = None, None, False


def entries(source, data):
    if source == GPA_MEMBERS:
        directory = MemberSites()
        directory.feed(data.decode('utf-8'))
        directory.close()
        for name, url in directory.records:
            yield {'identifier': name, 'name': name, 'directory_url': url,
                   'kind': 'PUBLISHER_LISTED_INSTITUTIONAL_WEBSITE'}
    elif source == US_AGENCIES:
        for item in json.loads(data):
            ident, name, landing, feed = item['id'], item['name'], item['url'], item['recent_articles_url']
            if (type(ident) is not int or ident <= 0 or not isinstance(name,str) or not name.strip()
                    or not re.fullmatch(r'https://www\.federalregister\.gov/agencies/[\w-]+', landing)
                    or not isinstance(feed,str) or not feed.startswith('https://www.federalregister.gov/api/v1/documents?')
                    or parse_qs(urlsplit(feed).query).get('conditions[agency_ids][]') != [str(ident)]):
                raise ValueError('Unexpected Federal Register agency entry')
            yield {'identifier': str(ident), 'name': name, 'directory_url': landing, 'documents_url': feed,
                   'kind': 'FEDERAL_REGISTER_AGENCY_ID'}
    else:
        raise ValueError('Unknown institutional directory')
