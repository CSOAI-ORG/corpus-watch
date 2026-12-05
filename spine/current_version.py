"""spine.current_version: close the pinned-route blind spot.

A pinned route serves one fixed version (an effective-date version, a dated compilation, an
annual code edition, a published executive order). Comparing the frozen text with that same
version says nothing about current law, so those provisions used to read PINNED_NOT_CHECKED.
This module gives each pinned route class an official way to reach current law, or leaves it
PINNED_NOT_CHECKED when there is none.

Two kinds of resolution:

1. Current-version resolvers (the route is re-pointed at the version in force today, and the
   ordinary per-provision comparison then IS the comparison with current law):
   * au_legislation_gov_au: Federal Register of Legislation API Versions/Find
     (asAtSpecification='Latest') -> latest registered compilation, highest rectification.
   * it_normattiva_akn: Normattiva Akoma Ntoso export with dataVigenza = today (Europe/Rome).
   * us_govinfo (USCODE-<year> packages): newest annual U.S. Code edition published on govinfo
     (an edition lags current law by up to a release cycle; recorded as such).

2. Amended-by lookups (no consolidated current text exists; the official register records the
   later instruments that act on this one):
   * us_federal_register executive orders: the Office of the Federal Register's executive-order
     disposition notes (FR API field `executive_order_notes`: "Amended by:", "Revoked by:", ...).
     When every amending order can be read, the sections it names narrow the class to those
     provisions; otherwise the class applies to the whole instrument.
   * au_legislation_gov_au: a version that has commenced (start <= today) but has no registered
     compilation yet is an amendment the served compilation does not show.

Classes emitted (current_law_class), all documented in README:
   AMENDED_BY_REFERENCE  the official register records an amendment of this provision (or of
                         this instrument, when scope is 'instrument') that the served text does
                         not carry. Not a text diff.
   REVOKED_BY_REFERENCE  the official register records that the instrument was revoked or
                         superseded in full.
They are not AMENDED: the frozen scorer counts only AMENDED/INSERTED as a detection.

Every lookup fails closed: an unreachable register gives UNKNOWN, never UNCHANGED.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import urllib.parse

AU_API = "https://api.prod.legislation.gov.au/v1"
FR_API = "https://www.federalregister.gov/api/v1"


def today(tz: str = "UTC") -> dt.date:
    """Injectable clock (tests monkeypatch this)."""
    from zoneinfo import ZoneInfo
    return dt.datetime.now(ZoneInfo(tz)).date()


# ── US executive orders: OFR disposition notes ─────────────────────────────────
# Relation vocabulary of the executive-order disposition tables.
FULL_REVOCATION = ("Revoked by", "Superseded by")
PARTIAL = ("Amended by", "Revoked in part by", "Superseded in part by")
_REL = re.compile(r"^\s*([A-Z][A-Za-z ]+?)\s*:\s*(.+?)\s*$")
_EO_REF = re.compile(r"\bEO\s+(\d{4,5})\b(?:,\s*([A-Z][a-z]+ \d{1,2}, \d{4}))?")


def parse_eo_notes(notes: str | None) -> list[dict]:
    """'Amended by: EO 14306, June 6, 2025' -> [{'relation': 'Amended by', 'eo': '14306', 'date': 'June 6, 2025', 'ref': ...}].
    Non-EO references (proclamations, memoranda, notices) are kept with eo=None."""
    out = []
    for line in re.split(r"[\r\n]+", notes or ""):
        m = _REL.match(line)
        if not m:
            continue
        rel, rest = m.group(1).strip(), m.group(2)
        for part in re.split(r";\s*", rest):
            e = _EO_REF.search(part)
            out.append({"relation": rel, "eo": e.group(1) if e else None,
                        "date": (e.group(2) if e else None), "ref": part.strip()})
    return out


def _plain(raw: str) -> str:
    t = re.sub(r"<[^>]+>", " ", raw)
    t = t.replace("\u0000", " ")
    t = re.sub(r"\[\[Page \d+\]\]", " ", t)
    return re.sub(r"\s+", " ", t)


_SEC_HEAD = re.compile(r"\bSec\. \d+\.")
_NUMS = (re.compile(r"\b(?:sub)?sections?\s+(\d+)\b", re.I), re.compile(r"\b(\d+)\((?:[a-z]{1,3}|[ivx]+)\)"))


def _numbers(s: str) -> set[int]:
    found = set()
    for rx in _NUMS:
        found |= {int(x) for x in rx.findall(s)}
        # 'sections 4 and 5' / 'subsections 2(c), 2(d), and 2(e)' -> following bare numbers in a list
    for m in re.finditer(r"\b(?:sub)?sections\s+((?:\d+(?:\([a-z0-9]+\))*(?:\s*(?:,|and|through|-)\s*)?)+)", s, re.I):
        found |= {int(x) for x in re.findall(r"(?<![(\w])(\d+)", m.group(1))}
    return found


def amended_sections(amending_raw: str, subject_eo: str) -> dict:
    """Sections of `subject_eo` that an amending/revoking order acts on, read from its text.

    Returns {'sections': set[int] | None, 'whole_revoked': bool, 'insertions_only': bool}.
    sections None = a clause acts on the order without naming a section (scope: instrument).
    Quoted replacement text (``...'') is removed first, so inserted wording is not read as a target.
    """
    t = _plain(amending_raw)
    t = re.sub(r"``.*?''", " ", t)
    subj = rf"Executive Order {subject_eo}\b"
    verb = re.compile(r"\b(?:is|are) (?:hereby )?(?:further )?(amended|revoked|superseded)\b")
    sections: set[int] = set()
    instrument_scope = False
    whole = False
    hits = 0
    insert_only_clauses = 0
    # sentence-ish segments; 'Sec. 3.' headings and 'U.S.C.' do not end a segment
    segs = re.split(r"(?<=[a-z0-9)\]'])\.\s+(?=[A-Z(])", t)
    for i, s in enumerate(segs):
        if not re.search(subj, s):
            continue
        v = verb.search(s)
        if not v:
            continue
        head = s[:v.start()]
        eos = re.findall(r"Executive Order (\d{4,5})\b", head)
        if not eos:
            continue
        # subject = the order the clause acts on: the one named in 'section N of Executive Order X',
        # else the first order named in the clause (later ones are 'as amended by ...' history)
        m_sec = re.search(r"\b((?:sub)?sections?\s+[^.]*?)\bof Executive Order (\d{4,5})\b", head, re.I)
        subject = m_sec.group(2) if m_sec else eos[0]
        if subject != subject_eo:
            continue
        hits += 1
        named = _numbers(m_sec.group(1)) if m_sec else set()
        if named:
            sections |= named
            continue
        if v.group(1) in ("revoked", "superseded") and not m_sec:
            whole = True
            continue
        # 'Executive Order X ... is hereby amended by: (a) ...' -> the list up to the next 'Sec. N.' heading
        tail = s[v.end():] + " " + " ".join(segs[i + 1:i + 40])
        h = _SEC_HEAD.search(tail)
        block = tail[:h.start()] if h else tail[:4000]
        nums = _numbers(block)
        if nums:
            sections |= nums
        elif re.search(r"\b(adding|inserting)\b", block[:400]):
            insert_only_clauses += 1        # e.g. 'amended by adding an Annex': no existing provision changes
        else:
            instrument_scope = True
    if whole:
        return {"sections": None, "whole_revoked": True, "insertions_only": False, "clauses": hits}
    if hits == 0 or instrument_scope:
        return {"sections": None, "whole_revoked": False, "insertions_only": False, "clauses": hits}
    return {"sections": sections, "whole_revoked": False,
            "insertions_only": not sections and insert_only_clauses > 0, "clauses": hits}


def fr_document_number(url: str) -> str | None:
    m = re.search(r"/(?:documents|full_text/\w+)/\d{4}/\d{2}/\d{2}/(\d{4}-\d{4,6})", url)
    return m.group(1) if m else None


def eo_reference(url: str, get) -> dict | None:
    """OFR disposition lookup for one FR document. `get(url, accept) -> (bytes, final_url)`.
    None = the document is not an executive order (no disposition table: stays pinned)."""
    num = fr_document_number(url)
    if not num:
        return None
    q = (f"{FR_API}/documents/{num}.json?fields[]=executive_order_notes&fields[]=executive_order_number"
         "&fields[]=document_number")
    meta = json.loads(get(q, "application/json")[0])
    eo = meta.get("executive_order_number")
    if not eo:
        return None
    rels = parse_eo_notes(meta.get("executive_order_notes"))
    acting = [r for r in rels if r["relation"] in FULL_REVOCATION + PARTIAL]
    out = {"method": "ofr-eo-disposition", "source": q, "executive_order": str(eo),
           "relations": [{k: r[k] for k in ("relation", "eo", "date")} for r in acting],
           "revoked": any(r["relation"] in FULL_REVOCATION for r in acting),
           "amended": any(r["relation"] in PARTIAL for r in acting), "sections": None, "scope": None}
    if out["revoked"]:
        out["scope"] = "instrument"
        return out
    if not out["amended"]:
        out["scope"] = None
        return out
    # narrow to sections when every acting order is an EO whose text names them
    secs: set[int] = set()
    for r in acting:
        if not r["eo"]:
            out["scope"] = "instrument"
            out["narrowing"] = f"non-EO amending reference: {r['ref']}"
            return out
        sq = (f"{FR_API}/documents.json?conditions[type][]=PRESDOCU&conditions[presidential_document_type][]=executive_order"
              f"&conditions[executive_order_numbers][]={r['eo']}&fields[]=raw_text_url&fields[]=executive_order_number")
        res = [x for x in json.loads(get(sq, "application/json")[0]).get("results", [])
               if str(x.get("executive_order_number")) == r["eo"]]
        if len(res) != 1 or not res[0].get("raw_text_url"):
            out["scope"] = "instrument"
            out["narrowing"] = f"EO {r['eo']} text not found in the FR API"
            return out
        raw = get(res[0]["raw_text_url"], "text/plain")[0].decode("utf-8", "replace")
        a = amended_sections(raw, str(eo))
        if a["whole_revoked"]:
            out.update(revoked=True, scope="instrument")
            return out
        if a["sections"] is None:
            out["scope"] = "instrument"
            out["narrowing"] = f"EO {r['eo']}: no section named for EO {eo}"
            return out
        secs |= a["sections"]
    out["sections"] = sorted(secs)
    out["scope"] = "sections"
    return out


_SECNUM = re.compile(r"^(?:sec(?:tion)?\.?\s*)?(\d+)$", re.I)


def reference_class(ref: dict, number, measured: str) -> tuple[str, str]:
    """Per-provision current-law class from an amended-by reference. Returns (class, method)."""
    if ref.get("status") == "UNREACHABLE":
        return "UNKNOWN", "reference-unreachable"
    if measured in ("AMENDED", "INSERTED"):
        return measured, "text-diff"                          # a text change outranks a reference
    if measured == "UNKNOWN":
        return "UNKNOWN", "text-unknown"
    if ref.get("revoked"):
        return "REVOKED_BY_REFERENCE", f"{ref['method']}: instrument"
    if ref.get("amended"):
        if ref.get("scope") == "sections":
            m = _SECNUM.match(str(number or ""))
            if m and int(m.group(1)) in set(ref["sections"]):
                return "AMENDED_BY_REFERENCE", f"{ref['method']}: section named"
            return measured, f"{ref['method']}: section not named by any amending order"
        return "AMENDED_BY_REFERENCE", f"{ref['method']}: instrument"
    return measured, f"{ref['method']}: none recorded"


# ── Australia: Federal Register of Legislation ─────────────────────────────────
_AU_DOC = re.compile(r"documents\(titleid='([A-Z0-9]+)',start=([0-9T:\-]+),retrospectivestart=([0-9T:\-]+),"
                     r"rectificationversionnumber=(\d+),type='(\w+)',uniqueTypeNumber=(\d+),volumeNumber=(\d+),format='(\w+)'\)", re.I)


def au_parse(url: str) -> dict | None:
    m = _AU_DOC.search(url)
    if not m:
        return None
    k = ("title", "start", "rstart", "rect", "type", "unique", "volume", "format")
    return dict(zip(k, m.groups()))


def au_latest(url: str, get, on: dt.date | None = None) -> dict:
    """-> {'url': latest compilation document URL, 'version_pinned', 'version_current', 'reference'}."""
    p = au_parse(url)
    if not p:
        return {"url": url, "current_route": False}
    t = p["title"]
    find = json.loads(get(f"{AU_API}/versions/find(titleId='{t}',asAtSpecification='Latest')", "application/json")[0])
    start, rstart = find["start"][:19], (find.get("retrospectiveStart") or find["start"])[:19]
    flt = urllib.parse.quote(f"titleId eq '{t}' and start eq {start} and format eq '{p['format']}' and type eq '{p['type']}'")
    docs = json.loads(get(f"{AU_API}/documents?$filter={flt}", "application/json")[0]).get("value", [])
    docs = [d for d in docs if (d.get("retrospectiveStart") or "")[:19] == rstart
            and str(d.get("volumeNumber")) == p["volume"] and str(d.get("uniqueTypeNumber")) == p["unique"]]
    if not docs:
        from .adapters import Unreachable
        raise Unreachable(f"AU register lists no {p['format']} document for the latest version of {t} ({start})")
    rect = max(int(d.get("rectificationVersionNumber") or 0) for d in docs)
    new = (f"{AU_API}/documents(titleid='{t}',start={start},retrospectivestart={rstart},rectificationversionnumber={rect},"
           f"type='{p['type']}',uniqueTypeNumber={p['unique']},volumeNumber={p['volume']},format='{p['format']}')")
    # commenced amendments with no compilation yet: the served compilation is not current law
    on = on or today("Australia/Sydney")
    vers = json.loads(get(f"{AU_API}/versions?$filter=" + urllib.parse.quote(f"titleId eq '{t}'")
                          + "&$orderby=start%20desc&$top=10", "application/json")[0]).get("value", [])
    pending = [v for v in vers if not v.get("registerId") and v.get("start", "9999")[:10] <= on.isoformat()
               and v.get("start", "")[:19] > start]
    ref = None
    if pending:
        ref = {"method": "frl-commenced-uncompiled", "source": f"{AU_API}/versions (titleId {t})", "revoked": False,
               "amended": True, "scope": "instrument", "sections": None,
               "relations": [{"relation": "Amended by (commenced, not yet compiled)",
                              "title": (r.get("affectedByTitle") or {}).get("titleId"), "date": v["start"][:10]}
                             for v in pending for r in (v.get("reasons") or [{}])]}
    return {"url": new, "current_route": True, "version_pinned": f"{p['start']}#r{p['rect']}",
            "version_current": f"{start}#r{rect} (compilation {find.get('compilationNumber')}, {find.get('registerId')})",
            "reference": ref}


# ── Italy: Normattiva ──────────────────────────────────────────────────────────
def normattiva_current(url: str, on: dt.date | None = None) -> dict:
    m = re.search(r"([?&]dataVigenza=)(\d{8})", url)
    if not m:
        return {"url": url, "current_route": False}
    d = (on or today("Europe/Rome")).strftime("%Y%m%d")
    return {"url": url[:m.start(2)] + d + url[m.end(2):], "current_route": True,
            "version_pinned": m.group(2), "version_current": d}


# ── US Code on govinfo: newest annual edition ──────────────────────────────────
_USC = re.compile(r"/USCODE-(\d{4})-title(\d+[A-Za-z]?)/html/USCODE-\1-title\2-")
_GOVINFO_YEAR: dict = {}


def govinfo_candidates(url: str, on: dt.date | None = None) -> list[tuple[int, str]]:
    """Editions to try, newest first, down to the pinned one."""
    m = _USC.search(url)
    if not m:
        return []
    pinned, title = int(m.group(1)), m.group(2)
    top = (on or today("America/New_York")).year
    return [(y, url.replace(f"USCODE-{pinned}-title{title}", f"USCODE-{y}-title{title}")) for y in range(top, pinned - 1, -1)]
