import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from spine import japan_articles, japan_updates

class JapaneseEditions(unittest.TestCase):
    def test_all_articles_and_future_editions_are_counted_separately(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root/'editions.zip'
            csv_data = io.StringIO()
            writer = csv.writer(csv_data)
            writer.writerow(['法令ID','本文URL','未施行'])
            with ZipFile(archive,'w') as z:
                for day, flag, text in [('20261001','','old'),('20270401','○','new')]:
                    revision = '123AC1_' + day + '_456AC2'
                    writer.writerow(['123AC1','https://laws.e-gov.go.jp/law/123AC1/'+day+'_456AC2',flag])
                    xml = '<Law><LawBody><MainProvision><Article Num="1"><Sentence>'+text+'</Sentence></Article></MainProvision><SupplProvision><Article Num="1">extra</Article></SupplProvision></LawBody></Law>'
                    z.writestr(revision+'/'+revision+'.xml',xml)
                z.writestr('all_law_list.csv',csv_data.getvalue())
            manifest = japan_articles.index(archive,root/'out')
            self.assertEqual(manifest['counts']['future_flag_editions'],1)
            self.assertEqual(manifest['counts']['article_elements'],4)
            self.assertEqual(manifest['comparison_counts'],{'MATCHED':1,'TEXT_DIFFERED':1})
            with ZipFile(archive,'a') as z:
                z.writestr('extra.xml','<Law/>')
            with self.assertRaisesRegex(ValueError,'edition sets differ'):
                japan_articles.index(archive,root/'invalid')

    def test_update_window_only_accepts_dated_publisher_xml_packages(self):
        href = '/bulkdownload?file_section=3&amp;update_date=20261127&amp;only_xml_flag=true'
        html = '<a href="'+href+'"></a><a href="'+href+'"></a><a href="https://outside.test/"></a>'
        rows = list(japan_updates.entries(html.encode()))
        self.assertEqual([r[0] for r in rows],['20261127'])
        self.assertTrue(rows[0][1].startswith('https://laws.e-gov.go.jp/'))
        with self.assertRaises(ValueError):
            list(japan_updates.entries(html.replace('20261127','20261500').encode()))

if __name__ == '__main__':
    unittest.main()
