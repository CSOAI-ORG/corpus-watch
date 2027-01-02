# Provision spine: daily fluid pass 2027-01-02T12:06:00+00:00

Every number below is derived from files written in this pass. Obligation rows are DRAFT machine cuts (counsel_confirmed=false). Measurement, not certification.

- Frozen 417 still reproduce (root matches): **True**
- Provisions in the engine: **8439** by jurisdiction {'EU': 1690, 'AU': 374, 'CA': 81, 'CL': 102, 'CN': 404, 'EE': 78, 'ES': 102, 'CoE': 36, 'GB': 1143, 'ID': 76, 'IN': 21, 'INTL': 374, 'OECD': 26, 'UN': 215, 'IT': 104, 'JP': 215, 'KR': 212, 'US': 1969, 'PE': 43, 'HK': 130, 'DE': 106, 'DK': 13, 'FI': 29, 'IE': 150, 'LV': 12, 'HU': 22, 'MT': 11, 'CH': 77, 'AR': 49, 'BR': 80, 'MU': 60, 'NG': 62, 'PY': 62, 'RW': 70, 'SA': 43, 'TW': 86, 'UY': 112}
- Ladder: {'HASH_ONLY': 2089, 'SOURCE_RECOVERED': 2550, 'OBLIGATIONS_DRAFTED': 3749, 'CROSSWALK_ONLY': 38, 'RELATED_MEASURE': 12, 'PREDICATE': 1, 'CAPSULE_BOUND': 0}
- Change since OJ original (EU six): {'AMENDED': 110, 'UNCHANGED': 2314, 'NOISE': 27, 'UNKNOWN': 1988, 'INSERTED': 18, 'PINNED_NOT_CHECKED': 3972, 'AMENDED_BY_REFERENCE': 10}
- Agent-register rows now on amended text (re-draft needed): **434** of 2620
- Two-method OBSERVED shortlist (next predicates): 32016R0679:13, 32016R0679:14, 32016R0679:37, 32022L2464:29, 32022L2464:40, 32024R1689:26, 32024R1689:50, 32024R1689:71, 32024R2847:13, 32024R2847:19
- Change class vs frozen (all waves): {'UNCHANGED': 6322, 'NOT_IN_CORPUS_V2': 3, 'INSERTED': 18, 'AMENDED': 5, 'UNKNOWN': 2089, 'NOISE': 2}
- Current-law class (EU consolidations): {'AMENDED': 110, 'UNCHANGED': 2314, 'NOISE': 27, 'UNKNOWN': 1988, 'INSERTED': 18, 'PINNED_NOT_CHECKED': 3972, 'AMENDED_BY_REFERENCE': 10}
- Engine documents: 386 gates {'STABLE': 315, 'BLOCKED': 18, 'NO_FETCH': 40, 'UNREACHABLE': 13}; missing shards: none

## Authority adapters

| adapter | status | documents | provisions | gates | current-version route |
|---|---|---|---|---|---|
| au_legislation_gov_au | REACHABLE | 2 | 374 | {'STABLE': 2} | resolved per document: Versions/Find(asAtSpecification='Latest') -> latest registered compilation; commenced-but-uncompiled versions reported by reference |
| ca_justice_laws | BLOCKED | 2 | 81 | {'BLOCKED': 2} | inherent |
| cl_bcn_leychile | BLOCKED | 1 | 102 | {'BLOCKED': 1} | inherent |
| cn_flk_npc | REACHABLE | 4 | 274 | {'STABLE': 4} | pinned (bbbs = one published version of the law) |
| cn_gov_cn | REACHABLE | 4 | 98 | {'STABLE': 4} | pinned (policy-library page) |
| ee_riigi_teataja | REACHABLE | 1 | 78 | {'STABLE': 1} | resolved by official current-date search, exact IKS consolidation group and XML validity period |
| es_boe_api | REACHABLE | 2 | 102 | {'STABLE': 2} | inherent |
| eu_cellar | REACHABLE | 33 | 1694 | {'STABLE': 33} | pinned-OJ (current law via spine.fluid consolidated diff) |
| gb_ico_guidance | BLOCKED | 14 | 14 | {'BLOCKED': 14} | inherent |
| identifier_only | NOT_FETCHED | 40 | 162 | {'NO_FETCH': 40} | inherent |
| it_normattiva_akn | REACHABLE | 3 | 104 | {'STABLE': 3} | resolved per document: dataVigenza set to today's date (Europe/Rome) |
| jp_egov | REACHABLE | 2 | 215 | {'STABLE': 2} | inherent |
| kr_law_go_kr | UNREACHABLE | 3 | 212 | {'UNREACHABLE': 3} | pinned (efYd effective-date version in URL) |
| legislation_gov_uk | UNREACHABLE | 6 | 1095 | {'UNREACHABLE': 6} | inherent |
| pinned_document | PARTIAL | 102 | 2522 | {'STABLE': 97, 'UNREACHABLE': 4, 'BLOCKED': 1} | pinned (recorded URL) |
| tw_law_moj | REACHABLE | 2 | 86 | {'STABLE': 2} | inherent |
| us_ca_leginfo_bulk | REACHABLE | 63 | 366 | {'STABLE': 63} | pinned (session archive member = one bill version) |
| us_ecfr | REACHABLE | 21 | 143 | {'STABLE': 21} | inherent |
| us_federal_register | REACHABLE | 14 | 115 | {'STABLE': 14} | pinned text (a published FR document does not change); executive orders: current law by reference to the OFR disposition notes (Amended by / Revoked by) |
| us_govinfo | REACHABLE | 8 | 86 | {'STABLE': 8} | resolved per document: USCODE packages -> newest annual U.S. Code edition on govinfo (lags current law by up to one edition); PLAW enrolled laws stay pinned |
| us_state_pinned | REACHABLE | 27 | 266 | {'STABLE': 27} | pinned (enrolled bill / approved regulation text) |
| us_state_utah | REACHABLE | 27 | 117 | {'STABLE': 27} | resolved: page shell's versionDefault = 'Current Version' (xcode); enrolled-bill PDFs stay pinned |
| uy_impo | REACHABLE | 5 | 112 | {'STABLE': 5} | inherent |

## By jurisdiction (change class vs frozen)

| jurisdiction | total | classes |
|---|---|---|
| AR | 49 | {'UNCHANGED': 49} |
| AU | 374 | {'UNCHANGED': 371, 'AMENDED': 3} |
| BR | 80 | {'UNCHANGED': 80} |
| CA | 81 | {'UNKNOWN': 81} |
| CH | 77 | {'UNCHANGED': 77} |
| CL | 102 | {'UNKNOWN': 102} |
| CN | 404 | {'UNCHANGED': 404} |
| CoE | 36 | {'UNCHANGED': 36} |
| DE | 106 | {'UNKNOWN': 106} |
| DK | 13 | {'UNCHANGED': 12, 'NOISE': 1} |
| EE | 78 | {'UNCHANGED': 78} |
| ES | 102 | {'UNCHANGED': 102} |
| EU | 1690 | {'UNCHANGED': 1668, 'NOT_IN_CORPUS_V2': 3, 'INSERTED': 18, 'UNKNOWN': 1} |
| FI | 29 | {'UNCHANGED': 29} |
| GB | 1143 | {'UNKNOWN': 1142, 'AMENDED': 1} |
| HK | 130 | {'UNCHANGED': 82, 'UNKNOWN': 48} |
| HU | 22 | {'UNCHANGED': 19, 'UNKNOWN': 2, 'NOISE': 1} |
| ID | 76 | {'UNKNOWN': 76} |
| IE | 150 | {'UNCHANGED': 150} |
| IN | 21 | {'UNKNOWN': 21} |
| INTL | 374 | {'UNKNOWN': 61, 'UNCHANGED': 313} |
| IT | 104 | {'UNCHANGED': 104} |
| JP | 215 | {'UNCHANGED': 215} |
| KR | 212 | {'UNKNOWN': 212} |
| LV | 12 | {'UNCHANGED': 11, 'UNKNOWN': 1} |
| MT | 11 | {'UNCHANGED': 11} |
| MU | 60 | {'UNCHANGED': 60} |
| NG | 62 | {'UNKNOWN': 62} |
| OECD | 26 | {'UNKNOWN': 2, 'UNCHANGED': 24} |
| PE | 43 | {'UNCHANGED': 43} |
| PY | 62 | {'UNKNOWN': 62} |
| RW | 70 | {'UNCHANGED': 70} |
| SA | 43 | {'UNKNOWN': 43} |
| TW | 86 | {'UNCHANGED': 86} |
| UN | 215 | {'UNKNOWN': 1, 'UNCHANGED': 214} |
| US | 1969 | {'UNCHANGED': 1902, 'AMENDED': 1, 'UNKNOWN': 66} |
| UY | 112 | {'UNCHANGED': 112} |

## EU-six sources and determinism gate

| CELEX | latest consolidated | gate | classes |
|---|---|---|---|
| 32024R1689 | 02024R1689-20260727 | STABLE | {'AMENDED': 39, 'INSERTED': 7, 'UNCHANGED': 80, 'NOISE': 7} |
| 32016R0679 | 02016R0679-20160504 | STABLE | {'UNCHANGED': 90, 'AMENDED': 9} |
| 32024R2847 | 02024R2847-20241120 | STABLE | {'UNCHANGED': 74, 'NOISE': 2, 'AMENDED': 3} |
| 32022R2554 | 02022R2554-20221227 | NO_XHTML | {'UNKNOWN': 64} |
| 32022L2555 | 02022L2555-20221227 | STABLE | {'UNCHANGED': 48, 'AMENDED': 1} |
| 32022L2464 | 02022L2464-20260318 | STABLE | {'AMENDED': 5, 'UNCHANGED': 3} |

## Drift since last pass

- amended: 6 ['AU-privacy-act-1988:s13K', 'AU-privacy-act-1988:s33C', 'AU-privacy-act-1988:sch1-cl7', 'DK-ai-supplementary-act-2025:10', 'GB-dsit-ai-regulatory-principles-guidance-2024:annex-1-existing-guidance-updates-and-ot', 'US-45CFR170-315b11-2024:170.315(b)(11)']
- added: 11 ['EU-gpsr-2023:8a', 'EU-gpsr-2023:8b', 'EU-gpsr-2023:8c', 'EU-ivdr-2017:10a', 'EU-machinery-2023:25a', 'EU-machinery-2023:25b', 'EU-machinery-2023:25c', 'EU-machinery-2023:25d', 'EU-machinery-2023:25e', 'EU-mdr-2017:10a', 'EU-mica-2023:110a']
- removed: 0 []
- unknown: 2089 ['CA-PIPEDA-2000:s1', 'CA-PIPEDA-2000:s10', 'CA-PIPEDA-2000:s10.1', 'CA-PIPEDA-2000:s10.2', 'CA-PIPEDA-2000:s10.3', 'CA-PIPEDA-2000:s11', 'CA-PIPEDA-2000:s12', 'CA-PIPEDA-2000:s12.1', 'CA-PIPEDA-2000:s12.2', 'CA-PIPEDA-2000:s13', 'CA-PIPEDA-2000:s14', 'CA-PIPEDA-2000:s15', 'CA-PIPEDA-2000:s16', 'CA-PIPEDA-2000:s17', 'CA-PIPEDA-2000:s17.1', 'CA-PIPEDA-2000:s17.2', 'CA-PIPEDA-2000:s18', 'CA-PIPEDA-2000:s19', 'CA-PIPEDA-2000:s2', 'CA-PIPEDA-2000:s20', 'CA-PIPEDA-2000:s21', 'CA-PIPEDA-2000:s22', 'CA-PIPEDA-2000:s23', 'CA-PIPEDA-2000:s23.1', 'CA-PIPEDA-2000:s24']
- unchanged: 6333

Inserted by amendment: 32024R1689:-14, 32024R1689:4a, 32024R1689:60a, 32024R1689:75a, 32024R1689:75b, 32024R1689:75c, 32024R1689:75d, EU-gpsr-2023:8a, EU-gpsr-2023:8b, EU-gpsr-2023:8c, EU-ivdr-2017:10a, EU-machinery-2023:25a, EU-machinery-2023:25b, EU-machinery-2023:25c, EU-machinery-2023:25d, EU-machinery-2023:25e, EU-mdr-2017:10a, EU-mica-2023:110a

Amended since OJ (110): 32016R0679:37, 32016R0679:41, 32016R0679:42, 32016R0679:43, 32016R0679:57, 32016R0679:64, 32016R0679:65, 32016R0679:69, 32016R0679:70, 32022L2464:1, 32022L2464:2, 32022L2464:3, 32022L2464:5, 32022L2464:6, 32022L2555:19, 32024R1689:-1, 32024R1689:-8, 32024R1689:1, 32024R1689:10, 32024R1689:108, 32024R1689:11, 32024R1689:111, 32024R1689:113, 32024R1689:17, 32024R1689:2, 32024R1689:25, 32024R1689:27, 32024R1689:28, 32024R1689:29, 32024R1689:3, 32024R1689:30, 32024R1689:4, 32024R1689:40, 32024R1689:42, 32024R1689:43, 32024R1689:5, 32024R1689:50, 32024R1689:56, 32024R1689:57, 32024R1689:58, 32024R1689:6, 32024R1689:60, 32024R1689:63, 32024R1689:64, 32024R1689:69, 32024R1689:70, 32024R1689:72, 32024R1689:75, 32024R1689:76, 32024R1689:77, 32024R1689:95, 32024R1689:96, 32024R1689:97, 32024R1689:99, AU-privacy-act-1988:s13K, AU-privacy-act-1988:s33C, AU-privacy-act-1988:sch1-cl7, EU-ccd2-2023:10, EU-ccd2-2023:16, EU-ccd2-2023:2, EU-ccd2-2023:3, EU-ccd2-2023:annex-I, EU-ccd2-2023:annex-II, EU-gpsr-2023:2, EU-gpsr-2023:3, EU-gpsr-2023:48, EU-ivdr-2017:110, EU-ivdr-2017:112, EU-ivdr-2017:113, EU-ivdr-2017:40, EU-ivdr-2017:48, EU-ivdr-2017:70, EU-ivdr-2017:74, EU-ivdr-2017:annex-I, EU-ivdr-2017:annex-III, EU-ivdr-2017:annex-IX, EU-ivdr-2017:annex-VII, EU-ivdr-2017:annex-VIII, EU-led-2016:51, EU-machinery-2023:20, EU-machinery-2023:3, EU-machinery-2023:47, EU-machinery-2023:8, EU-machinery-2023:annex-III, EU-machinery-2023:annex-V, EU-mdr-2017:106, EU-mdr-2017:120, EU-mdr-2017:122, EU-mdr-2017:123, EU-mdr-2017:2, EU-mdr-2017:34, EU-mdr-2017:44, EU-mdr-2017:52, EU-mdr-2017:59, EU-mdr-2017:61, EU-mdr-2017:7, EU-mdr-2017:74, EU-mdr-2017:78, EU-mdr-2017:annex-I, EU-mdr-2017:annex-II, EU-mdr-2017:annex-III, EU-mdr-2017:annex-IX, EU-mdr-2017:annex-VI, EU-mdr-2017:annex-VII, EU-mdr-2017:annex-VIII, EU-mdr-2017:annex-XV, EU-mica-2023:81, EU-mica-2023:92, EU-platform-work-2024:2, US-45CFR170-315b11-2024:170.315(b)(11)

