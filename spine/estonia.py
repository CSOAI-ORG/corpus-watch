"""Resolve the Estonian State Gazette's current Estonian-language Personal Data Protection Act."""
import datetime as dt
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlencode

from . import corpus as C

ORIGIN = 'https://www.riigiteataja.ee'
GROUP = 1045568
TITLE = 'Isikuandmete kaitse seadus'
SEARCH = ORIGIN + '/api/oigusakt_otsing/1/otsi'
URI = ORIGIN + '/et/akt/IKS'
IID = 'EE-iks-2018'
NS = '{tyviseadus_1_10.02.2010}'


def query(day):
    return SEARCH + '?' + urlencode({'leht': 1, 'kehtiv': day.isoformat(), 'pealkiri': TITLE})


def edition(data, day):
    result = json.loads(data)
    hits = result['aktid']
    if result['staatus'] != 'OK' or result['metaandmed']['kokku'] != len(hits):
        raise ValueError('unavailable or incomplete current-edition result')
    matches = [r for r in hits if r['terviktekstID'] == GROUP and r['lyhend'] == 'IKS' and r['pealkiri'] == TITLE
               and r['staatus'] == 'avaldatud' and r['tekst'] == 'terviktekst' and r['liik'] == 'seadus'
               and r['mitteJoustunud'] is False and r['kehtivKehtetus'] is False
               and dt.date.fromisoformat(r['kehtivus']['algus']) <= day
               and (r['kehtivus']['lopp'] is None or day <= dt.date.fromisoformat(r['kehtivus']['lopp']))]
    if len(matches) != 1 or not re.fullmatch(r'[0-9]{12}', str(matches[0]['globaalID'])):
        raise ValueError('no unique current edition for IKS group 1045568')
    return str(matches[0]['globaalID'])


def xml_url(version):
    return ORIGIN + '/public-api/api/v1/akt/' + version + '/xml'


def day_field(node, tag):
    raw = node.findtext(NS + tag)
    return dt.date.fromisoformat(raw[:10]) if raw else None


def validate(root, version, day):
    meta = root.find(NS + 'metaandmed')
    if (root.tag != NS + 'oigusakt' or meta is None or meta.findtext(NS+'lyhend') != 'IKS'
            or meta.findtext(NS+'globaalID') != version or meta.findtext(NS+'terviktekstiGrupiID') != str(GROUP)):
        raise ValueError('edition XML does not identify the resolved IKS act')
    effective = meta.find(NS+'kehtivus')
    start, end = day_field(effective, 'kehtivuseAlgus'), day_field(effective, 'kehtivuseLopp')
    if start is None or start > day or (end and day > end):
        raise ValueError('edition XML outside its effective period')


def inline(node):
    parts = [node.text or '']
    for child in node:
        tag = child.tag.removeprefix(NS)
        if tag == 'sup':
            parts.append('^' + inline(child))
        elif tag == 'reavahetus':
            parts.append(' ')
        else:
            raise ValueError('unrecognized section inline element: ' + tag)
        parts.append(child.tail or '')
    return ''.join(parts)


def sections(raw):
    root = ET.fromstring(raw)
    body = root.find(NS+'sisu')
    records = {}
    for section in body.iter(NS+'paragrahv'):
        key = section.attrib['id']
        num = section.find(NS+'paragrahvNr')
        expected = 'para' + (num.text or '') + ('b'+num.attrib['ylaIndeks'] if 'ylaIndeks' in num.attrib else '')
        if key != expected or not re.fullmatch(r'para[0-9]+(?:b[0-9]+)?', key) or key in records:
            raise ValueError('unexpected or duplicate provision identifier')
        pieces = []
        for node in section.iter():
            tag = node.tag.removeprefix(NS)
            if tag in ('kuvatavNr','paragrahvPealkiri','tavatekst'):
                pieces.append(inline(node).replace('<sup>', '^').replace('</sup>', ''))
            if tag == 'sisuTekst' and any(e.tag not in (NS+'tavatekst',NS+'reavahetus',NS+'muutmismarge') for e in node):
                raise ValueError('unsupported section content')
        text = ' '.join(' '.join(pieces).split())
        if not text:
            raise ValueError('missing section text')
        records[key] = text
    if not records:
        raise ValueError('no State Gazette sections')
    return records


def compare(rows, raw):
    records = sections(raw)
    result = {}
    for row in rows:
        now = records.get(row['number'])
        if now is None:
            item = {'class': 'UNKNOWN', 'method': 'EE-section-ID-absent', 'span_sha256': None}
        else:
            h = C.provision_hash(now)
            cls, edits = C.change_class(row['text'], now)
            item = {'class': cls, 'edits': edits, 'method': 'EE-section-ID', 'current_sha256': h,
                    'span_sha256': h, 'reproduced': h == row['provision_sha256'],
                    'current_text': now if cls in ('NOISE','AMENDED') else None}
        result[row['provision_id']] = item
    return result
