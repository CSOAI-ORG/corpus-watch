"""Enumerate OECD.AI's public policy navigator at the publisher's declared page size."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import gzip
from pathlib import Path
import json
from urllib.parse import quote

SOURCE = "oecd-ai-policy-navigator"
URL = "https://api.oecd.ai/policy-initiatives/public"
HOME = "https://oecd.ai/en/dashboards/policy-initiatives"
SIZE = 100


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def fetch_collection(get):
    page_url = lambda i: f"{URL}?page={i}&perPage={SIZE}&orderBy=id&order=asc"
    def fetch_page(i):
        raw = get(page_url(i))
        return json.loads(raw), sha256(raw).hexdigest()
    first, first_hash = fetch_page(1)
    total = first["total"]
    pages = first["lastPage"]
    if type(total) is not int or not 0 < total <= 100000 or pages != (total + SIZE - 1) // SIZE:
        raise ValueError("Invalid OECD policy pagination")
    entries, evidence = {}, []
    def add_page(i, result):
        page, pin = result
        expected_rows = min(SIZE, total - SIZE * (i-1))
        if (page["currentPage"], page["perPage"], page["total"], page["lastPage"], len(page["data"])) != (i, SIZE, total, pages, expected_rows):
            raise ValueError("OECD pagination changed during observation")
        evidence.append([i,pin])
        for row in page["data"]:
            ident, slug = row["id"], row["slug"]
            if type(ident) is not int or ident <= 0 or str(ident) in entries or (slug is not None and not isinstance(slug, str)):
                raise ValueError("Invalid or repeated OECD policy identifier")
            country = row.get("gaiinCountry") or {}
            organisation = row.get("intergovernmentalOrganisation") or {}
            category = row.get("initiativeType") or {}
            fields = {k: row.get(k) for k in ("englishName","originalName","description","overview","website","startYear","endYear","status","extentBinding","updatedAt","relevantUrls")}
            fields.update(country=country.get("code"), organisation=organisation.get("code"), initiative_type=category.get("id"),
                          principles=sorted(x["id"] for x in row.get("principles",[])), tags=sorted(x["id"] for x in row.get("tags",[])))
            permalink = HOME + "/" + quote(slug, safe="-") if slug and "/" not in slug else HOME
            entries[str(ident)] = [permalink, sha256(encode(fields)).hexdigest(),
                                   fields["country"], fields["organisation"], fields["updatedAt"], fields["extentBinding"]]
    add_page(1,(first,first_hash))
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i,result in enumerate(pool.map(fetch_page,range(2,pages+1)),2):
            add_page(i,result)
    last_check, _ = fetch_page(1)
    if (last_check["total"] != total or [r["id"] for r in last_check["data"]] != [r["id"] for r in first["data"]] or len(entries) != total):
        raise ValueError("OECD index changed while paging")
    return encode({"pages": evidence, "entries": entries})


def describe(data):
    rows = json.loads(data)
    entries = rows["entries"]
    return {"observation_kind":"AI_POLICY_INITIATIVE_METADATA", "article_text_and_legal_applicability":"UNASSESSED",
            "publisher_attribution":"OECD.AI Policy Navigator", "catalogue_url": HOME,
            "country_codes": sorted({r[2] for r in entries.values() if r[2]}),
            "organisation_codes":sorted({r[3] for r in entries.values() if r[3]}),
            "binding_labels_as_published": dict(Counter(r[5] or "UNSPECIFIED" for r in entries.values())),
            "records_without_detail_permalink":sum(r[0] == HOME for r in entries.values()),
            "pages":len(rows["pages"]), "page_observations_sha256":sha256(encode(rows["pages"])).hexdigest(),
            "latest_record_updated_at":max((r[4] for r in entries.values() if r[4]), default=None),
            "identified_entries":len(entries)}


def frozen_index():
    """Use the shipped baseline when the workflow has no retained observation."""
    folder = Path(__file__).resolve().parents[1] / "reports"
    receipt = json.loads((folder / "oecd-ai-policy-2026-11-30.json").read_bytes())
    meta = receipt["retained_index"]
    raw = (folder / "oecd-ai-policy-2026-11-30.json.gz").read_bytes()
    data = gzip.decompress(raw)
    if (sha256(raw).hexdigest() != meta["sha256"] or sha256(data).hexdigest() != meta["decompressed_sha256"]
            or meta["decompressed_sha256"] != receipt["sources"][0]["index_sha256"]):
        raise ValueError("Frozen OECD catalogue index hash mismatch")
    rows = json.loads(data)
    if len(rows) != meta["rows"]:
        raise ValueError("Incomplete frozen OECD index")
    return rows


def export_receipt(directory, current, observation):
    """Publish a dated comparison to the retained 30 November baseline."""
    baseline = frozen_index()
    current_bytes = encode(current)
    if (sha256(current_bytes).hexdigest() != observation["index_sha256"]
            or len(current) != observation["identified_entries"]):
        raise ValueError("OECD observation and exported identifiers disagree")
    states = Counter()
    changes = []
    for ident in sorted(set(baseline) | set(current)):
        before = baseline.get(ident)
        after = current.get(ident)
        state = ("ADDED" if before is None else "ABSENT" if after is None else
                 "UNCHANGED" if before == after else "REVISED")
        states[state] += 1
        if state != "UNCHANGED":
            changes.append([ident, state, before, after])
    directory.mkdir(parents=True, exist_ok=True)
    artifacts = {}
    for name, raw in [("index.json.gz", current_bytes), ("differences.json.gz", encode(changes))]:
        packed = gzip.compress(raw, mtime=0)
        (directory / name).write_bytes(packed)
        artifacts[name] = {"sha256":sha256(packed).hexdigest(), "bytes":len(packed),
                           "decompressed_sha256":sha256(raw).hexdigest()}
    manifest = {"schema":"csoai.oecd-policy-comparison/1", "source":URL,
                "observed_at":observation["checked_at"], "entries":len(current),
                "country_codes":observation["country_codes"], "organisation_codes":observation["organisation_codes"],
                "binding_labels_as_published":observation["binding_labels_as_published"],
                "baseline_sha256":sha256(encode(baseline)).hexdigest(), "current_sha256":observation["index_sha256"],
                "full_page_count":observation["pages"], "page_observations_sha256":observation["page_observations_sha256"],
                "comparison_counts":dict(states), "files":artifacts, "legal_applicability":"UNASSESSED"}
    (directory / "manifest.json").write_bytes(encode(manifest) + b"\n")
