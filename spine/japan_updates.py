"""Publisher's dated XML distribution window. A new archive is an acquisition event."""
from datetime import date
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

SOURCE = 'jp-egov-xml-updates'
URL = 'https://laws.e-gov.go.jp/bulkdownload/'

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dates = set()

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get('href') or ''
        if tag != 'a' or not href.startswith('/bulkdownload?'):
            return
        parsed = urlsplit(href)
        q = parse_qs(parsed.query)
        if parsed.path != '/bulkdownload' or q.get('only_xml_flag') != ['true'] or q.get('file_section') != ['3']:
            return
        values = q.get('update_date', [])
        if len(values) != 1 or len(values[0]) != 8 or not values[0].isascii() or not values[0].isdigit():
            raise ValueError('Invalid publisher update date')
        day = values[0]
        date(int(day[:4]),int(day[4:6]),int(day[6:]))
        self.dates.add(day)

def entries(data):
    parser = Links()
    parser.feed(data.decode('utf-8'))
    parser.close()
    if not parser.dates:
        raise ValueError('No dated XML update packages')
    for day in sorted(parser.dates):
        yield day, 'https://laws.e-gov.go.jp/bulkdownload?file_section=3&update_date='+day+'&only_xml_flag=true', ['egov-dated-xml-package',day]
