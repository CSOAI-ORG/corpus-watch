"""Offline tests for spine.current_version (the pinned-route blind spot).

Each resolver is replayed against small recorded official responses (tests/fixtures/current_version,
provenance in its README). Guards:
  - a pinned route whose register records nothing stays UNCHANGED (negative control), never flagged
  - a register lookup that fails is UNKNOWN, never UNCHANGED
  - an amended-by reference is its own class, never AMENDED (the frozen scorer counts AMENDED only
    for text diffs)
  - a route with no resolver stays PINNED_NOT_CHECKED
"""
import datetime as dt
import hashlib
import json
import os

import pytest

from spine import adapters as A
from spine import corpus as C
from spine import current_version as CV
from spine import engine as E

FX = os.path.join(os.path.dirname(__file__), "fixtures", "current_version")


def fx(name: str) -> bytes:
    with open(os.path.join(FX, name), "rb") as f:
        return f.read()


def _row(pid, text, number, url):
    return {"provision_id": pid, "instrument_id": pid.split(":")[0], "number": number, "label": number, "text": text,
            "provision_sha256": C.provision_hash(text), "normaliser_version": "1.0.0",
            "source": {"url": url, "method": "http"}}


def _write(tmp_path, rows, jur="US"):
    regs = {r["instrument_id"]: {"instrument_id": r["instrument_id"], "jurisdiction": jur, "freeze_mode": "FULL_TEXT",
                                 "text_licence": "US government work", "official_id": r["instrument_id"]} for r in rows}
    (tmp_path / "registry_t.jsonl").write_text("".join(json.dumps(v) + "\n" for v in regs.values()))
    (tmp_path / "provisions_t.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def _html(*paras):
    b = ("<html><body>" + "".join(f"<p>{p}</p>" for p in paras) + "</body></html>").encode()
    return b


def _inject(body_by_url):
    def f(ad, url, ctx):
        b = body_by_url[url]
        return {"bytes": b, "sha256": hashlib.sha256(b).hexdigest(), "format": "markup", "resolved_url": url, "final_url": url}
    return f


FR_DOCS = {"2015-07788": "fr_doc_2015-07788_eo13694.json", "2025-01395": "fr_doc_2025-01395_eo14141.json",
           "2025-02345": "fr_doc_2025-02345_eo14192.json"}


def fr_get(url, accept="*/*"):
    """Replays the recorded Federal Register API responses."""
    for num, name in FR_DOCS.items():
        if f"/api/v1/documents/{num}.json" in url:
            return fx(name), url
    if "/api/v1/documents.json" in url:
        n = url.split("executive_order_numbers][]=")[1].split("&")[0]
        return fx(f"fr_search_eo{n}.json"), url
    for n in ("13757", "14306", "14318"):
        if url.endswith(json.loads(fx(f"fr_search_eo{n}.json"))["results"][0]["raw_text_url"].rsplit("/", 1)[1]):
            return fx(f"fr_raw_eo{n}.txt"), url
    if url.endswith("2025-01470.txt"):
        return fx("fr_raw_eo14144_excerpt.txt"), url
    raise AssertionError(f"unrecorded request {url}")


# ── executive orders: OFR disposition notes ──────────────────────────────────
def test_disposition_notes_relations():
    rel = CV.parse_eo_notes(json.loads(fx(FR_DOCS["2015-07788"]))["executive_order_notes"])
    assert [(r["relation"], r["eo"]) for r in rel if r["relation"] != "See"] == [
        ("Amended by", "13757"), ("Amended by", "14144"), ("Amended by", "14306")]
    neg = CV.parse_eo_notes(json.loads(fx(FR_DOCS["2025-02345"]))["executive_order_notes"])
    assert {r["relation"] for r in neg} == {"See"}            # 'See:' is not an amendment


def test_sections_named_by_amending_orders():
    assert CV.amended_sections(fx("fr_raw_eo13757.txt").decode(), "13694")["sections"] == {1, 10, 11}
    assert CV.amended_sections(fx("fr_raw_eo14144_excerpt.txt").decode(), "13694")["sections"] == {1}
    assert CV.amended_sections(fx("fr_raw_eo14306.txt").decode(), "13694")["sections"] == {1}
    rv = CV.amended_sections(fx("fr_raw_eo14318.txt").decode(), "14141")
    assert rv["whole_revoked"] and rv["sections"] is None
    # an order that does not act on the subject yields no clause (not a false section)
    assert CV.amended_sections(fx("fr_raw_eo14318.txt").decode(), "13694")["clauses"] == 0


def test_quoted_replacement_text_is_not_a_target():
    raw = ("Sec. 1. Amendment. Executive Order 99999 is hereby amended by striking section 3 and inserting "
           "``Sec. 3. Agencies shall comply with section 7 of this order.'' Sec. 2. General Provisions.")
    assert CV.amended_sections(raw, "99999")["sections"] == {3}


def test_unnamed_clause_falls_back_to_instrument_scope():
    raw = "Sec. 1. Executive Order 99999 is hereby amended as follows: the policy shall be applied broadly. Sec. 2. Other."
    assert CV.amended_sections(raw, "99999")["sections"] is None


def _eo_rows():
    u = {"13694": "https://www.federalregister.gov/documents/2015/04/02/2015-07788/blocking-the-property",
         "14141": "https://www.federalregister.gov/documents/2025/01/17/2025-01395/advancing-infrastructure",
         "14192": "https://www.federalregister.gov/documents/2025/02/06/2025-02345/unleashing-prosperity"}
    t = {"preamble": "By the authority vested in me as President it is hereby ordered.",
         "sec1": "Section 1. The Secretary of the Treasury shall block property and interests in property.",
         "sec2": "Sec. 2. The suspension of entry of aliens is in the interests of the United States.",
         "sec10": "Sec. 10. The Secretary of State is authorized to take actions to carry out this order."}
    rows = [_row(f"US-EO13694-T:{k}", v, k, u["13694"]) for k, v in t.items()]
    rows += [_row("US-EO14141-T:sec1", t["sec1"], "sec1", u["14141"]), _row("US-EO14192-T:sec1", t["sec1"], "sec1", u["14192"])]
    bodies = {u["13694"]: _html(*t.values()), u["14141"]: _html(t["sec1"]), u["14192"]: _html(t["sec1"])}
    return rows, bodies


def test_engine_eo_reference_classes_and_negative_control(tmp_path):
    rows, bodies = _eo_rows()
    _write(tmp_path, rows)
    res = E.run(str(tmp_path), fetch=_inject(bodies), consolidated=False, log=None, ref_get=fr_get)
    got = {r["provision_id"]: r for r in res["records"]}
    assert all(r["adapter"] == "us_federal_register" for r in got.values())
    # text vs frozen: unchanged everywhere (the FR document itself never changes)
    assert {r["change_vs_frozen"] for r in got.values()} == {"UNCHANGED"}
    cls = {k: v["current_law_class"] for k, v in got.items()}
    assert cls["US-EO13694-T:sec1"] == cls["US-EO13694-T:sec10"] == "AMENDED_BY_REFERENCE"
    assert cls["US-EO13694-T:sec2"] == cls["US-EO13694-T:preamble"] == "UNCHANGED"     # not named by any amender
    assert cls["US-EO14141-T:sec1"] == "REVOKED_BY_REFERENCE"
    assert cls["US-EO14192-T:sec1"] == "UNCHANGED"                                     # negative control
    assert got["US-EO14192-T:sec1"]["current_law_method"].endswith("none recorded")
    assert got["US-EO13694-T:sec1"]["current_law_reference"]["sections"] == [1, 10, 11]
    assert "PINNED_NOT_CHECKED" not in cls.values()


def test_register_unreachable_is_unknown_never_unchanged(tmp_path):
    rows, bodies = _eo_rows()
    _write(tmp_path, rows)

    def down(url, accept="*/*"):
        raise A.Unreachable("URLError: timed out")
    res = E.run(str(tmp_path), fetch=_inject(bodies), consolidated=False, log=None, ref_get=down)
    assert {r["current_law_class"] for r in res["records"]} == {"UNKNOWN"}
    assert {r["current_law_method"] for r in res["records"]} == {"reference-unreachable"}


def test_reference_never_overrides_a_text_diff():
    ref = {"method": "ofr-eo-disposition", "amended": True, "revoked": False, "scope": "instrument"}
    assert CV.reference_class(ref, "sec1", "AMENDED")[0] == "AMENDED"
    assert CV.reference_class(ref, "sec1", "UNKNOWN")[0] == "UNKNOWN"


# ── Australia: latest compilation ─────────────────────────────────────────────
AU_PINNED = ("https://api.prod.legislation.gov.au/v1/documents(titleid='C2004A03712',start=2026-06-04T00:00:00,"
             "retrospectivestart=2026-06-04T00:00:00,rectificationversionnumber=0,type='Primary',uniqueTypeNumber=0,"
             "volumeNumber=0,format='Word')")
AU_OLDER = AU_PINNED.replace("2026-06-04", "2025-12-10")
AU_TEXT = "Section 6 Interpretation. In this Act, unless the contrary intention appears, agency means a Minister."


def _au_http(doc_body):
    def get(url, accept="*/*", **kw):
        if "/versions/find(" in url:
            return fx("au_find_latest_C2004A03712.json"), url
        if "/documents?$filter=" in url:
            return fx("au_documents_C2004A03712_20260604.json"), url
        if "/versions?$filter=" in url:
            return fx("au_versions_C2004A03712.json"), url
        if url == AU_PINNED:
            return doc_body, url
        raise AssertionError(f"unrecorded request {url}")
    return get


def test_au_resolver_points_at_latest_compilation():
    r = CV.au_latest(AU_OLDER, _au_http(b""), on=dt.date(2026, 12, 2))
    assert r["url"] == AU_PINNED and r["current_route"]
    assert r["version_pinned"].startswith("2025-12-10") and "C2026C00227" in r["version_current"]
    assert r["reference"] is None      # the 2026-12-10 version has not commenced on 2 Dec 2026


def _au_run(tmp_path, monkeypatch, pinned_url, served, on):
    row = _row("AU-T-1988:s6", AU_TEXT, "s6", pinned_url)
    row["source"]["document_sha256"] = hashlib.sha256(_html(AU_TEXT)).hexdigest()
    _write(tmp_path, [row], jur="AU")
    monkeypatch.setattr(A, "http_get", _au_http(served))
    monkeypatch.setattr(CV, "today", lambda tz="UTC": on)
    return E.run(str(tmp_path), consolidated=False, log=None)


def test_au_unchanged_latest_compilation_stays_unchanged(tmp_path, monkeypatch):
    res = _au_run(tmp_path, monkeypatch, AU_PINNED, _html(AU_TEXT), dt.date(2026, 12, 2))     # negative control
    r = res["records"][0]
    assert r["adapter"] == "au_legislation_gov_au" and r["change_vs_frozen"] == "UNCHANGED"
    assert r["current_law_class"] == "UNCHANGED" and r["current_law_method"] == "resolved-current-version"


def test_au_amended_text_in_latest_compilation(tmp_path, monkeypatch):
    res = _au_run(tmp_path, monkeypatch, AU_OLDER, _html(AU_TEXT.replace("intention appears", "intention is stated")),
                  dt.date(2026, 12, 2))
    r = res["records"][0]
    assert r["resolved_url"] == AU_PINNED
    assert r["change_vs_frozen"] == "AMENDED" and r["current_law_class"] == "AMENDED"


def test_au_commenced_uncompiled_amendment_is_a_reference(tmp_path, monkeypatch):
    res = _au_run(tmp_path, monkeypatch, AU_PINNED, _html(AU_TEXT), dt.date(2026, 12, 15))
    r = res["records"][0]
    assert r["change_vs_frozen"] == "UNCHANGED"
    assert r["current_law_class"] == "AMENDED_BY_REFERENCE"
    assert r["current_law_reference"]["scope"] == "instrument"


# ── Italy: Normattiva vigenza ─────────────────────────────────────────────────
def test_normattiva_vigenza_is_today():
    u = "https://www.normattiva.it/do/atto/caricaAKN?dataGU=20250925&codiceRedaz=25G00143&dataVigenza=20261121"
    r = CV.normattiva_current(u, on=dt.date(2026, 12, 2))
    assert r["url"].endswith("dataVigenza=20261202") and r["current_route"] and r["version_pinned"] == "20261121"
    assert not CV.normattiva_current("https://www.normattiva.it/do/atto/caricaAKN?dataGU=1&codiceRedaz=2")["current_route"]


# ── US Code on govinfo: newest edition ────────────────────────────────────────
USC = "https://www.govinfo.gov/content/pkg/USCODE-2023-title15/html/USCODE-2023-title15-chap2-subchapI-sec45.htm"
PLAW = "https://www.govinfo.gov/content/pkg/PLAW-119publ12/html/PLAW-119publ12.htm"
USC_TEXT = "Unfair methods of competition in or affecting commerce are hereby declared unlawful."


def _govinfo_http(published):
    """govinfo answers an unpublished edition with a 302 to /error (observed 2 Dec 2026)."""
    def get(url, accept="*/*", **kw):
        for y in (2026, 2025, 2024, 2023):
            if f"USCODE-{y}-" in url:
                return (_html(USC_TEXT), url) if y in published else (b"<html>error</html>", "https://www.govinfo.gov/error")
        if "PLAW-" in url:
            return _html(USC_TEXT), url
        raise AssertionError(url)
    return get


def test_govinfo_resolves_newest_edition_and_plaw_stays_pinned(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "http_get", _govinfo_http({2023, 2024}))
    monkeypatch.setattr(CV, "today", lambda tz="UTC": dt.date(2026, 12, 2))
    CV._GOVINFO_YEAR.clear()
    f = A.BY_NAME["us_govinfo"].fetch(USC, {})
    assert f["version_current"] == "USCODE-2024" and f["current_route"] and "USCODE-2024-title15" in f["resolved_url"]
    _write(tmp_path, [_row("US-T-USC45:s45", USC_TEXT, "s45", USC), _row("US-T-PL:s1", USC_TEXT, "s1", PLAW)])
    CV._GOVINFO_YEAR.clear()
    got = {r["provision_id"]: r for r in E.run(str(tmp_path), consolidated=False, log=None)["records"]}
    # unchanged against a lagging annual edition is not a statement about current law
    assert got["US-T-USC45:s45"]["current_law_class"] == "PINNED_NOT_CHECKED"
    assert got["US-T-USC45:s45"]["current_law_method"] == "latest-annual-edition"
    assert got["US-T-USC45:s45"]["change_vs_frozen"] == "UNCHANGED"
    assert got["US-T-PL:s1"]["current_law_class"] == "PINNED_NOT_CHECKED"


def test_govinfo_network_failure_is_not_a_fallback_to_older_edition(monkeypatch):
    def get(url, accept="*/*", **kw):
        raise A.Unreachable("URLError: timed out")
    monkeypatch.setattr(A, "http_get", get)
    CV._GOVINFO_YEAR.clear()
    with pytest.raises(A.Unreachable):
        A.BY_NAME["us_govinfo"].fetch(USC, {})


# ── routes that stay pinned ───────────────────────────────────────────────────
def test_utah_enrolled_bill_pdf_is_pinned_not_current(tmp_path, monkeypatch):
    u = "https://le.utah.gov/Session/2026/bills/enrolled/HB0001.pdf"
    t = "Section 1. Section 13-72-101 is enacted to read: a supplier shall disclose the use of generative AI."
    monkeypatch.setattr(A, "http_get", lambda url, accept="*/*", **kw: (_html(t), url))
    _write(tmp_path, [_row("US-UT-T:s1", t, "s1", u)])
    r = E.run(str(tmp_path), consolidated=False, log=None)["records"][0]
    assert r["adapter"] == "us_state_utah" and r["current_law_class"] == "PINNED_NOT_CHECKED"


def test_route_without_resolver_stays_pinned_not_checked(tmp_path):
    u = "https://capitol.texas.gov/tlodocs/89R/billtext/html/HB09999F.htm"
    t = "SECTION 1. Subtitle C, Title 11, Business and Commerce Code, is amended by adding Chapter 999."
    _write(tmp_path, [_row("US-TX-T:s1", t, "s1", u)])
    r = E.run(str(tmp_path), fetch=_inject({u: _html(t)}), consolidated=False, log=None)["records"][0]
    assert r["adapter"] == "us_state_pinned" and r["current_law_class"] == "PINNED_NOT_CHECKED"
    assert r["current_law_method"] == "pinned"


def test_govinfo_edition_class_rule():
    """Newest annual edition lags current law: a measured change is reported; UNCHANGED is not current law."""
    ad = A.BY_NAME["us_govinfo"]
    doc = {"current_route": True, "version_current": "USCODE-2024", "resolved_url": "u"}
    for measured, want in (("AMENDED", "AMENDED"), ("INSERTED", "INSERTED"), ("UNKNOWN", "UNKNOWN"),
                           ("UNCHANGED", "PINNED_NOT_CHECKED")):
        cls, meth, src = E.current_law_of({"number": "s45"}, {"class": measured}, {}, None, doc, None, ad)
        assert (cls, meth, src) == (want, "latest-annual-edition", "u")
    # resolvers that do serve current law are unaffected
    au = A.BY_NAME["au_legislation_gov_au"]
    assert E.current_law_of({"number": "s1"}, {"class": "UNCHANGED"}, {}, None, doc, None, au)[:2] == ("UNCHANGED", "resolved-current-version")
