# Machine-readable exports

Source of truth: `data/elements.json`, validated against `schema/element.schema.json` and `schema/public_policy.json`. All exports apply the fail-closed public redaction boundary in `scripts/catalog.py` so safety-flagged records stay strictly annotation-only. On migrated records, legacy `references`, `ontology_terms`, and `databases` are derived deterministically from authoritative `sources` and `xrefs`.

| Format | Command | Notes |
|---|---|---|
| CSV | `python3 scripts/export.py --format csv --out /tmp/genesis-elements.csv` | Lossless flat table preserving all 17 prior positional columns (`id` through `dated_citation_present`), followed by 14 scalar classification and verification columns (`record_kind`, `epistemic_status`, `citation_metadata_status`, `citation_metadata_checked`, `claim_assessment`, `claim_assessment_date`, `claim_assessment_scope`, `source_access`, `claim_assessment_note`, `xref_mapping_status`, `xref_mapping_checked`, `expert_review`, `expert_reviewer`, `expert_review_date`) and 3 compact JSON array columns (`sources_json`, `xrefs_json`, `limitations_json`) so no nested verification data is lost |
| JSON | `python3 scripts/export.py --format json --out /tmp/genesis-elements.json` | Versioned published projection (`version`, `date_released`, `count`) matching `schema/public_record.schema.json`, including `record_kind`, `epistemic_status`, `verification`, `sources`, `xrefs`, and derived legacy fields |
| Markdown (per record) | `python3 scripts/export.py --format md --out /tmp/genesis-md/` | One untruncated Markdown table page per element identifier including classification, verification dimensions, limitations, sources, and cross-references |
| SQLite | `python3 scripts/export.py --format sqlite --out /tmp/genesis-elements.sqlite` | Deterministic rebuild preserving the original 16 `elements` columns (appending the 14 scalar classification and verification columns) plus `evidence`, `ontology_terms`, and three normalized tables: `sources`, `xrefs`, and `limitations` |
| Markdown wiki (by taxonomy) | `python3 scripts/generate_wiki.py` | Generates per-domain and per-subclass Markdown pages into git-ignored `docs/wiki/` using the identical public safety projection |

## Structured export details

- **CSV lossless JSON columns:** `sources_json`, `xrefs_json`, and `limitations_json` contain compact RFC 4180 CSV-escaped JSON arrays (`[]` when empty or redacted) so spreadsheet and programmatic consumers retain full source kinds, citation roles, Simple Knowledge Organization System (SKOS) cross-reference relations, registry check dates, and biological limitations without splitting on embedded punctuation.
- **SQLite normalized tables:**
  - `sources(id, source_id, kind, citation, role, metadata_checked, checked_against)`
  - `xrefs(id, db, xref_id, label, relation, verified_date, checked_against)`
  - `limitations(id, limitation)`
- **Safety boundary:** For all 17 safety-flagged records, `sources_json`, `xrefs_json`, and `limitations_json` are `[]`, the SQLite `sources`, `xrefs`, and `limitations` tables contain zero rows, and verification statuses remain at their redacted defaults (`unchecked` / `unassessed` / `none`).

## Minimal valid source record

See [examples/element_minimal.json](../examples/element_minimal.json):

```json
{
  "id": "GENELEM:0001",
  "name": "TATA box example",
  "category": "C",
  "subcategory": "TATA_box",
  "record_kind": "sequence_motif",
  "epistemic_status": "unreviewed",
  "definition": "AT-rich core promoter element bound by TATA-box binding protein (TBP) ~25-30 bp upstream of transcription start site (TSS).",
  "confidence": "L6",
  "natural_vs_synthetic": "natural",
  "needs_verification": true,
  "motif": "TATAWAAR",
  "experimental_evidence": []
}
```
