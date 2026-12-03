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

## Versioning and compatibility

- **Release version authority:** Release versions are declared in `CITATION.cff` and mirrored across `data/elements.json`, `web/package.json`, `CHANGELOG.md`, `dist-web/data/api.json`, `dist-web/data/meta.json`, `dist-web/data/context.jsonld`, and tagged GitHub Release asset filenames (`genesis-v<version>-elements.{csv,json,sqlite}`).
- **Pre-1.0 compatibility (`0.x.y`):** While GENESIS is pre-1.0, additive fields, curation upgrades, and verification migrations may land across minor releases. Breaking field removals or incompatible schema changes are documented in `CHANGELOG.md`.
- **Stable identifiers and legacy projections:** Record identifiers (`GENELEM:xxxx`) are permanent and map deterministically to `data/records/GENELEM_xxxx.json`. Public JSON records conform to `schema/public_record.schema.json` (32 required fields, `additionalProperties: false`). On migrated records, legacy `references`, `ontology_terms`, `databases`, and `research_gaps` stay populated alongside structured `sources`, `xrefs`, and `verification` so existing downstream parsers do not break.
- **Additive tabular exports:** CSV and SQLite exports preserve prior positional columns and append new scalar and lossless JSON columns after them.
- **Biosecurity redaction parity:** Static JSON, CSV, SQLite, Markdown, JSON-LD consumers, and local MCP server tools all route through `schema/public_policy.json` (`catalog.public_projection`) so safety-flagged records stay strictly annotation-only.

## Release snapshots and checksum verification

Tagged GitHub Releases (`https://github.com/bioassembly/genesis/releases`) publish versioned CSV, JSON, and SQLite exports (`genesis-v<version>-elements.csv`, `genesis-v<version>-elements.json`, and `genesis-v<version>-elements.sqlite`) alongside a Secure Hash Algorithm 256-bit (SHA-256) checksum manifest (`SHA256SUMS.txt`) generated and verified by `.github/workflows/release.yml`. Pin a release tag and verify checksums before loading snapshots into reproducible workflows:

```bash
# Linux - verify all downloaded release assets listed in SHA256SUMS.txt
sha256sum -c SHA256SUMS.txt

# Linux - verify only the snapshot files present in the current directory
sha256sum -c --ignore-missing SHA256SUMS.txt

# macOS
shasum -a 256 -c SHA256SUMS.txt
```

Cross-platform verification with Python 3.10+ (standard library only):

```python
import hashlib
from pathlib import Path

for line in Path("SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    expected, filename = line.split(None, 1)
    target = Path(filename.strip())
    if target.is_file():
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        assert actual == expected, f"Checksum mismatch for {target}: {actual} != {expected}"
        print(f"OK {target}")
```

## Developer and agent quickstart

### Fetching static endpoints with curl

```bash
# Inspect the versioned static Application Programming Interface (API) manifest
curl -sSL https://bioassembly.github.io/genesis/data/api.json

# Fetch one public record (GENELEM:0001)
curl -sSL https://bioassembly.github.io/genesis/data/records/GENELEM_0001.json
```

### Querying records in Python

```python
import json
from urllib.request import urlopen

url = "https://bioassembly.github.io/genesis/data/registry.json"
with urlopen(url, timeout=30) as resp:
    records = json.load(resp)

curated = [r for r in records if r["verification"]["claim_assessment"] != "unassessed"]
tata = next(r for r in records if r["id"] == "GENELEM:0001")
print(f"Total: {len(records)}, structured verification: {len(curated)}")
print(tata["id"], tata["name"], tata["confidence"], tata["xrefs"][:1])
```

### Linked-data assembly

Combine any public record with `data/context.jsonld` to emit a JSON-LD 1.1 document grounded in Schema.org (`BioChemEntity`), SKOS cross-reference relations, and PROV-O source metadata:

```python
import json
from urllib.request import urlopen

base = "https://bioassembly.github.io/genesis/data"
with urlopen(f"{base}/records/GENELEM_0001.json", timeout=30) as resp:
    record = json.load(resp)

doc = {
    "@context": f"{base}/context.jsonld",
    "@id": record["id"],
    "@type": ["GenomicElement", "Concept", "ProvenanceEntity"],
    **record,
}
print(json.dumps(doc, indent=2))
```

### Local agent server usage

Run the zero-dependency stdio MCP server from a local GENESIS checkout and issue newline-delimited JSON-RPC 2.0 calls (negotiates protocol version `2025-11-25`, with backward compatibility for `2025-06-18`, `2025-03-26`, and `2024-11-05`):

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","clientInfo":{"name":"cli","version":"1.0"}}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"get_element","arguments":{"id":"GENELEM:0001","include_jsonld_context":true}}}' \
  | python3 scripts/mcp_server.py
```

Minimal MCP client configuration for a local repository checkout:

```json
{
  "mcpServers": {
    "genesis": {
      "command": "python3",
      "args": ["scripts/mcp_server.py"]
    }
  }
}
```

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
