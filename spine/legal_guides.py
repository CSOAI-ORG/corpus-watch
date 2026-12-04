"""US Library of Congress geographic legal-research guide references."""
from html.parser import HTMLParser
from datetime import datetime
import json
import re
import unicodedata
from urllib.parse import urlsplit

ID = 'intl-loc-law-guides'
URL = 'https://guides.loc.gov/sb_process.php?action=540&subject_id=159913'
HOME = 'https://guides.loc.gov/nations-world'


class Guides(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.label, self.declared = [], None, None
        self.in_updated, self.updated = False, None

    def handle_starttag(self, tag, attrs):
        att = dict(attrs)
        if tag == 'span' and att.get('title') == 'Last update':
            self.in_updated, self.updated = True, None
        if tag == 'a' and 'bold' in att.get('class', '').split():
            self.href, self.label = att.get('href'), []

    def handle_data(self, data):
        if self.in_updated and data.strip():
            self.updated = datetime.strptime(data.strip(), "%b %d, %Y").date().isoformat()
        if self.label is not None:
            self.label.append(data)
        count = re.fullmatch(r'Showing ([0-9]+) Guides?', data.strip())
        if count:
            self.declared = int(count[1])

    def handle_endtag(self, tag):
        if tag == 'span':
            self.in_updated = False
        if tag == 'a' and self.label is not None:
            title = ' '.join(''.join(self.label).split())
            if (not title.startswith('Guide to Law Online: ') or
                    not re.fullmatch(r'https://guides\.loc\.gov/[a-zA-Z0-9-]+', self.href or '')):
                raise ValueError('unexpected legal guide link')
            self.rows.append({'identifier': urlsplit(self.href).path[1:], 'directory_url': self.href,
                              'name': title.removeprefix('Guide to Law Online: '), 'publisher_last_update': self.updated, 'kind': 'GEOGRAPHIC_LEGAL_RESEARCH_GUIDE'})
            self.label, self.updated = None, None


def entries(data):
    body = json.loads(data)
    if body['errCode'] != 200:
        raise ValueError('guide publisher returned an error')
    parsed = Guides()
    parsed.feed(body['data']['guides'])
    parsed.close()
    if not parsed.rows or len(parsed.rows) != parsed.declared or len({r['identifier'] for r in parsed.rows}) != len(parsed.rows):
        raise ValueError('incomplete or duplicate geographic guides')
    return parsed.rows


def key(label):
    text = ''.join(c for c in unicodedata.normalize('NFKD', label.casefold()) if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[a-z0-9]+', text))


# Publisher labels which differ from UNSD M49 names. Four UK constituent guides and
# Kosovo/Taiwan remain independent catalogue records without assigning an M49 area.
ALIASES = {
    'bolivia':'BO', 'brunei':'BN', 'burma':'MM', 'falkland islands islas malvinas':'FK',
    'faroe islands part of the kingdom of denmark':'FO', 'greenland part of the kingdom of denmark':'GL',
    'guernsey british crown dependency':'GG', 'holy see vatican city':'VA', 'hong kong':'HK',
    'iran':'IR', 'isle of man british crown dependency':'IM', 'jersey british crown dependency':'JE',
    'laos':'LA', 'macau special administrative region of china':'MO', 'micronesia federated states of':'FM',
    'moldova':'MD', 'nauru':'NR', 'netherlands':'NL', 'north korea':'KP', 'republic of the congo':'CG', 'russia':'RU',
    'saint helena ascension and tristan da cunha':'SH', 'south korea':'KR', 'syria':'SY', 'tanzania':'TZ',
    'turkey':'TR', 'u s federal':'US', 'united kingdom':'GB', 'venezuela':'VE', 'vietnam':'VN',
}


def locate(records, areas):
    by_name = {key(a['country_or_area']): k for k, a in areas.items()}
    mapped = {}
    for row in records:
        name = key(row['name'])
        code = by_name.get(name) or ALIASES.get(name)
        if code in areas:
            if code in mapped:
                raise ValueError('ambiguous guide match')
            mapped[code] = row['directory_url']
    return mapped
