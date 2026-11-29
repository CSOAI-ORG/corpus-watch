"""Discover publisher-indexed incoming legal relationships for the six frozen EU works."""
import json
import re
from urllib.parse import quote, unquote, urlencode

SOURCE = 'eu-cellar-incoming-acts'
CELEX = 'http://publications.europa.eu/resource/celex/'
CDM = 'http://publications.europa.eu/ontology/cdm#'
TARGETS = ('32016R0679', '32022L2464', '32022L2555', '32022R2554', '32024R1689', '32024R2847')
RELATIONS = ('resource_legal_amends_resource_legal', 'resource_legal_corrects_resource_legal',
             'resource_legal_repeals_resource_legal')
LIMIT = 1000
QUERY = f"""PREFIX cdm: <{CDM}>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
SELECT DISTINCT ?base ?relation ?source WHERE {{
VALUES ?base {{ {' '.join('<' + CELEX + key + '>' for key in TARGETS)} }}
VALUES ?relation {{ {' '.join('cdm:' + rel for rel in RELATIONS)} }}
?target owl:sameAs ?base .
?act ?relation ?target ; owl:sameAs ?source .
FILTER(STRSTARTS(STR(?source),"{CELEX}"))
}} ORDER BY ?base ?relation ?source LIMIT {LIMIT + 1}"""
URL = 'https://publications.europa.eu/webapi/rdf/sparql?' + urlencode({
    'query': QUERY, 'format': 'application/sparql-results+json'})


def entries(raw):
    document = json.loads(raw)
    if set(document['head']['vars']) != {'base', 'relation', 'source'}:
        raise ValueError('Unexpected CELLAR fields')
    bindings = document['results']['bindings']
    if not isinstance(bindings, list) or len(bindings) > LIMIT:
        raise ValueError('Incomplete or unrecognised CELLAR result')
    for row in bindings:
        if any(row[name]['type'] != 'uri' for name in ('base', 'relation', 'source')):
            raise ValueError('Expected three official resource identifiers')
        base_uri, rel_uri, act_uri = (row[name]['value'] for name in ('base', 'relation', 'source'))
        if not base_uri.startswith(CELEX) or not act_uri.startswith(CELEX) or not rel_uri.startswith(CDM):
            raise ValueError('Unexpected CELLAR namespace')
        base, relation, act = base_uri[len(CELEX):], rel_uri[len(CDM):], unquote(act_uri[len(CELEX):])
        if base not in TARGETS or relation not in RELATIONS or not re.fullmatch(r'[0-9A-Z][0-9A-Z().-]{4,64}', act):
            raise ValueError('Unexpected CELLAR relationship')
        key = '|'.join((base, relation, act))
        url = 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:' + quote(act, safe='')
        yield key, url, {'target_celex': base, 'source_celex': act, 'relationship': relation}
