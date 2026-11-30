from contextlib import contextmanager
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from spine import canada_sections as cs

class FederalSections(unittest.TestCase):
    def archive(self, path, revision, files):
        hashes = {}
        with tarfile.open(path, 'w:gz') as t:
            for name, xml in files.items():
                raw = xml.encode()
                info = tarfile.TarInfo(f'laws-lois-xml-{revision}/{name}')
                info.size = len(raw)
                t.addfile(info, io.BytesIO(raw))
                hashes[name] = hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
        return hashes

    def test_change_and_missing_sections_keep_unaffected_language_and_file_pins(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            a, b = 'a'*40, 'b'*40
            eng, fra = 'eng/acts/R-1.xml', 'fra/lois/R-1.xml'
            old = {eng:'<Statute><Section><Label>1</Label><Text>A</Text></Section></Statute>',
                   fra:'<Statute><Section><Text>F</Text></Section></Statute>', 'eng/regulations/X.xml':'<Regulation><Table/></Regulation>'}
            new = dict(old, **{eng:old[eng].replace('>A<','>B<'), 'eng/acts/B.xml':'<Statute><Section><Text>B</Text></Section></Statute>'})
            del new[fra]
            before=self.archive(p/'a',a,old); after=self.archive(p/'b',b,new)
            r=cs.measure(a,b,before,after,p/'a',p/'b',p/'out')
            self.assertEqual(r['document_counts'],{'files':3,'without_section_elements':1})
            self.assertEqual(r['comparison_counts'],{'TEXT_CHANGED':1,'ABSENT_FROM_PUBLISHER_SNAPSHOT':1,'NEW_IN_PUBLISHER_SNAPSHOT':1})
            for name, d in r['files'].items():
                self.assertEqual(d['sha256'],cs.digest((p/'out'/name).read_bytes()))
            rows=[json.loads(x) for x in gzip.open(p/'out/eng.jsonl.gz')]
            self.assertEqual(len(rows),2)
            with self.assertRaisesRegex(ValueError,'blob mismatch'):
                list(cs.scan(p/'b',b,{eng:'0'*40}))
            with self.assertRaisesRegex(ValueError,'missing'):
                list(cs.scan(p/'b',b,{'eng/acts/missing.xml':'0'*40}))

    def test_repeated_publisher_fid_is_disambiguated(self):
        _, rows=cs.sections(b'<Act xmlns:l="http://justice.gc.ca/lims"><Section l:fid="9"/><Section l:fid="9"/><Section/></Act>')
        self.assertEqual(set(rows),{'fid:9','fid:9:occurrence:2','ordinal:3'})
