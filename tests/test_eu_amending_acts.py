import json
from unittest import TestCase

from spine import discovery
from spine import eu_amending_acts as eu


class IncomingActs(TestCase):
    def payload(self, act='32026R1744', relation=None, copies=1):
        triple = {'base': eu.CELEX + '32024R1689', 'source': eu.CELEX + act,
                  'relation': relation or eu.CDM + eu.RELATIONS[0]}
        record = {key: {'type': 'uri', 'value': value} for key, value in triple.items()}
        return json.dumps({'head': {'vars': list(triple)}, 'results': {'bindings': [record] * copies}}).encode()

    def test_reverse_amendment_target_identity_and_official_locator(self):
        parsed = discovery.parse(eu.SOURCE, self.payload())
        self.assertIn('32024R1689|resource_legal_amends_resource_legal|32026R1744', parsed)
        self.assertTrue(next(iter(parsed.values()))[0].endswith('CELEX:32026R1744'))
        corrected = list(eu.entries(self.payload('32024R1689R%2804%29', eu.CDM + eu.RELATIONS[1])))
        self.assertEqual(corrected[0][2]['source_celex'], '32024R1689R(04)')

    def test_reject_untrusted_content_and_incomplete_or_duplicate_index(self):
        for raw in [self.payload('../x'), self.payload(relation='https://other.example/'), self.payload(copies=2),
                    self.payload(copies=eu.LIMIT+1), self.payload(copies=0)]:
            with self.subTest(raw_size=len(raw)), self.assertRaises(ValueError):
                discovery.parse(eu.SOURCE, raw)
