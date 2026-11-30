import json
import unittest
from urllib.parse import parse_qs, urlsplit

from spine import discovery, oecd_ai


def publisher(repeated=False, incomplete=False):
    def read(url):
        page = int(parse_qs(urlsplit(url).query)["page"][0])
        ids = range(1, 101) if page == 1 else [100 if repeated else 101]
        return json.dumps({"currentPage": page, "lastPage": 2, "perPage": 100, "total": 101 if not incomplete or page == 1 else 100,
                           "data": [{"id": i, "slug": None if i == 101 else str(i), "updatedByEmail":"excluded@example.com"} for i in ids]}).encode()
    return read


class TestPolicyNavigator(unittest.TestCase):
    def test_all_ids_and_privacy(self):
        content = oecd_ai.fetch_collection(publisher())
        self.assertNotIn(b"excluded@example.com", content)
        summary = oecd_ai.describe(content)
        self.assertEqual((summary["identified_entries"], summary["records_without_detail_permalink"]), (101, 1))
        previous = discovery.parse(oecd_ai.SOURCE, content)
        previous["1"][1] = "0"*64
        current, receipt, events = discovery.observe(oecd_ai.SOURCE, previous, publisher())
        self.assertEqual(receipt["status"], "CANDIDATES")
        self.assertEqual([e["identifier"] for e in events], ["1"])
        self.assertEqual(receipt["article_text_and_legal_applicability"], "UNASSESSED")

    def test_partial_or_overlapping_pages_preserve_baseline(self):
        previous = {"1":[oecd_ai.HOME,"a"*64]}
        for invalid in [publisher(repeated=True), publisher(incomplete=True)]:
            observed, receipt, events = discovery.observe(oecd_ai.SOURCE, previous, invalid)
            self.assertEqual(observed, previous)
            self.assertEqual(receipt["status"], "UNCHECKABLE")
            self.assertEqual(events, [])

    def test_export_links_all_manifest_hashes_and_reports_source_changes(self):
        import gzip
        import hashlib
        import tempfile
        from pathlib import Path
        current = oecd_ai.frozen_index()
        ident = next(iter(current))
        current[ident] = [current[ident][0], "a"*64]
        del current[next(key for key in current if key != ident)]
        current["new"] = [oecd_ai.HOME, "b"*64]
        raw = oecd_ai.encode(current)
        receipt = {"index_sha256":hashlib.sha256(raw).hexdigest(), "identified_entries":len(current), "checked_at":"2026-11-30T00:00:00+00:00",
                   "country_codes":[], "organisation_codes":[], "binding_labels_as_published":{}, "pages":1, "page_observations_sha256":"c"*64}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            oecd_ai.export_receipt(path, current, receipt)
            manifest = json.loads((path/"manifest.json").read_bytes())
            self.assertEqual({k:v for k,v in manifest["comparison_counts"].items() if k != "UNCHANGED"},
                             {"REVISED":1, "ABSENT":1, "ADDED":1})
            for name, metadata in manifest["files"].items():
                transported = (path/name).read_bytes()
                self.assertEqual(hashlib.sha256(transported).hexdigest(), metadata["sha256"])
                self.assertEqual(hashlib.sha256(gzip.decompress(transported)).hexdigest(), metadata["decompressed_sha256"])
