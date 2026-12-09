# Recorded official responses for `spine.current_version` tests

Recorded 2 December 2026 (UTC) from the official APIs, unmodified unless noted. Tests replay them
offline; nothing here is fetched in CI.

| file | request |
|---|---|
| `fr_doc_2015-07788_eo13694.json` | `GET https://www.federalregister.gov/api/v1/documents/2015-07788.json?fields[]=executive_order_notes&fields[]=executive_order_number&fields[]=document_number` |
| `fr_doc_2025-01395_eo14141.json` | same, document 2025-01395 |
| `fr_doc_2025-02345_eo14192.json` | same, document 2025-02345 (negative control: only "See:" relations) |
| `fr_search_eo{13757,14144,14306,14318}.json` | `GET https://www.federalregister.gov/api/v1/documents.json?conditions[type][]=PRESDOCU&conditions[presidential_document_type][]=executive_order&conditions[executive_order_numbers][]=<n>&fields[]=document_number&fields[]=raw_text_url&fields[]=executive_order_number` |
| `fr_raw_eo{13757,14306,14318}.txt` | the `raw_text_url` of each search result (FR full_text/text) |
| `fr_raw_eo14144_excerpt.txt` | **excerpt** of the EO 14144 raw text (73 KB): the first 500 characters plus Sec. 9, which holds its amendment of EO 13694. Lines in between were omitted to keep the fixture small; the parser gives the same result on the full text |
| `au_find_latest_C2004A03712.json` | `GET https://api.prod.legislation.gov.au/v1/versions/find(titleId='C2004A03712',asAtSpecification='Latest')` |
| `au_documents_C2004A03712_20260604.json` | `GET https://api.prod.legislation.gov.au/v1/documents?$filter=titleId eq 'C2004A03712' and start eq 2026-06-04T00:00:00 and format eq 'Word' and type eq 'Primary'` |
| `au_versions_C2004A03712.json` | `GET https://api.prod.legislation.gov.au/v1/versions?$filter=titleId eq 'C2004A03712'&$orderby=start desc&$top=3` (shows two registered future versions with no compilation yet: 2026-12-10 and 2027-01-01) |

The executive orders were chosen from outside the frozen corpus (EO 13694, 14141, 14192 are not
corpus instruments) so that the tests exercise the route class, not a provision under evaluation.

The Australian responses are for the Privacy Act 1988 (a corpus instrument): there are only two AU
routes. The tests pair them with synthetic provision text, not frozen corpus rows.
