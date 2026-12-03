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

## Semantic context and agent interoperability

GENESIS publishes static semantic discovery artifacts alongside a zero-dependency local tool server so Artificial Intelligence (AI) research agents and linked-data consumers can query and verify records under the exact same fail-closed safety projection (`catalog.public_projection`):

| Interface | Artifact or command | Purpose |
|---|---|---|
| Agent discovery (`llms.txt`) | `dist-web/llms.txt` (built from `web/src/pages/llms.txt.ts`) | Plain-text Markdown index of live catalog counts, epistemic caveats, biosecurity boundaries, static endpoint paths, and local verification commands |
| Semantic context (`context.jsonld`) | `dist-web/data/context.jsonld` (emitted by `web/scripts/sync-data.mjs`, listed in `data/api.json`) | JavaScript Object Notation for Linked Data (JSON-LD) 1.1 `@context` mapping all 32 `schema/public_record.schema.json` fields, plus scoped contexts for `sources`, `xrefs`, `verification`, and `revisions`, to Schema.org (Bioschemas `BioChemEntity`), SKOS (`exactMatch`, `broadMatch`, `narrowMatch`, `relatedMatch`), and World Wide Web Consortium Provenance Ontology (PROV-O) |
| Local Model Context Protocol (MCP) server | `python3 scripts/mcp_server.py` | Python 3.10+ standard-library-only JavaScript Object Notation Remote Procedure Call (JSON-RPC) 2.0 Standard Input/Output (stdio) server (`initialize`, `ping`, `tools/list`, `tools/call`) |

### Local MCP server tools

All five MCP tools are read-only, offline (no outbound network calls), and routed strictly through `catalog.public_projection`:

- `search_elements`: field-weighted search and facet filtering (`category`, `confidence`, `record_kind`, `epistemic_status`, `natural_vs_synthetic`, `needs_verification`, `include_safety_flagged`, pagination) over projected public records only.
- `get_element`: returns the full fail-closed public record for one `GENELEM:xxxx` identifier, with optional top-level `@context` link to `data/context.jsonld`.
- `scan_motifs`: consensus-level International Union of Pure and Applied Chemistry (IUPAC) DNA/RNA motif scan (up to 20,000 bp, optional reverse strand and 0 to 3 mismatches) over curated non-flagged motifs only; all 17 safety-flagged records are excluded.
- `verify_claim_proposal`: offline deterministic validation of a `schema/claim_proposal.schema.json` payload against element schemas, fail-closed safety policy, rubric rules, verification consistency, and anti-fabrication guards via `scripts/verify_claims.py`.
- `get_review_queue`: returns the risk-stratified human-oversight queue (`P0` safety sign-off, `P1` disputed/conflicting claims and `L1` inflation candidates, `P2` AI-assisted records pending expert sign-off, `P3` legacy backlog) via `scripts/audit_governance.py`.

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
