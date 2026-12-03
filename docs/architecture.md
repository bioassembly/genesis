# Project architecture

GENESIS maintains a curated genomic element catalog in JSON and generates a static reference website, a static JSON application programming interface (API), and portable exports.

## Data and exports

![Authoritative JSON sources, validation, on-demand Markdown, and portable exports](diagrams/project-data.svg)

*Editable source and preview: [project-data.dot](diagrams/project-data.dot), [project-data.svg](diagrams/project-data.svg)*

The authoritative dataset lives in `data/elements.json` alongside JSON vocabularies (`data/taxonomy.json`, `data/evidence_levels.json`, `data/relationships.json`, and `data/context_packs.json`). `scripts/validate.py` checks every record against `schema/element.schema.json`, `schema/public_record.schema.json`, taxonomy placements, evidence-tier rules, and safety restrictions. [Catalog validator](../scripts/validate.py), [Shared catalog policy](../scripts/catalog.py)

`scripts/export.py` writes portable `csv`, `json`, per-record `md`, and deterministic `sqlite` snapshots with safety-flagged records redacted. `scripts/generate_wiki.py` optionally renders per-domain and per-subclass Markdown pages into git-ignored `docs/wiki/`. [Export command](../scripts/export.py), [Markdown generator](../scripts/generate_wiki.py)

## Static website and JSON API

![Unified Astro static site build and artifact verification](diagrams/project-web.svg)

*Editable source and preview: [project-web.dot](diagrams/project-web.dot), [project-web.svg](diagrams/project-web.svg)*

`web/scripts/sync-data.mjs` reads `data/elements.json`, `data/taxonomy.json`, `data/context_packs.json`, and `CITATION.cff`, applies the public redaction projection, and populates `web/src/data/` and `web/public/data/`. Astro builds all static HTML pages (catalog home, advanced search, 20 domain pages, 467 element pages, sequence tools, downloads, glossary, statistics) into `dist-web/`. [Data synchronization](../web/scripts/sync-data.mjs), [Astro configuration](../web/astro.config.mjs)

The built site serves a static JSON API (`data/api.json`, `data/registry.json`, `data/records/GENELEM_xxxx.json`), a JavaScript Object Notation for Linked Data (JSON-LD) 1.1 semantic context (`data/context.jsonld`) mapping all public fields to Schema.org, Simple Knowledge Organization System (SKOS), and World Wide Web Consortium Provenance Ontology (PROV-O), a plain-text agent discovery index (`llms.txt` built from `web/src/pages/llms.txt.ts`), and shared client-side search (`catalog-search.js`). `scripts/check_ids.py`, `scripts/check_links.py`, `scripts/check_release.py`, `scripts/check_browser.py`, and `tests/web.mjs` verify DOM contracts, every internal link, exact source-to-artifact parity, headless browser rendering, and redaction of all 17 safety-flagged entries. [Artifact checker](../scripts/check_release.py), [Link checker](../scripts/check_links.py)

## Verification, governance, and agent interoperability

`scripts/verify_claims.py` deterministically checks Artificial Intelligence (AI)-assisted and human genomic claim proposals against `schema/claim_proposal.schema.json`, `schema/element.schema.json`, `schema/public_record.schema.json`, fail-closed safety boundaries (`schema/public_policy.json`), rubric rules, and anti-fabrication guards, with catalog self-auditing (`--catalog`) and optional live registry cross-checks (`--live`). [Claim verifier](../scripts/verify_claims.py), [Proposal schema](../schema/claim_proposal.schema.json)

`scripts/audit_governance.py` triages catalog records into a deterministic human-oversight review queue (`P0` safety sign-off, `P1` disputed or conflicting claims and `L1` inflation candidates, `P2` AI-assisted records awaiting expert review, and `P3` legacy backlog) and supports read-only Sequence Ontology (SO) drift checks (`--check-live`) without mutating source files. [Governance auditor](../scripts/audit_governance.py)

`scripts/mcp_server.py` runs a zero-dependency local Standard Input/Output (stdio) Model Context Protocol (MCP) server over JavaScript Object Notation Remote Procedure Call (JSON-RPC) 2.0 exposing five read-only and offline verification tools (`search_elements`, `get_element`, `scan_motifs`, `verify_claim_proposal`, and `get_review_queue`). [MCP server](../scripts/mcp_server.py)

`scripts/eval_benchmark.py` generates and scores a deterministic, pre-expert-review verification and calibration testbed (`--export-tasks`, `--score`) across `epistemic_status`, `skos_relation`, `citation_fidelity`, and benign synthetic `safety_boundary` controls derived strictly from projected GENESIS records. Every MCP tool, `llms.txt`, `data/context.jsonld`, `scripts/eval_benchmark.py`, static JSON endpoint, and export routes through `scripts/catalog.py` (`public_projection`) so all 17 safety-flagged records stay strictly annotation-only. [Verification benchmark](../scripts/eval_benchmark.py)

## Maintenance and publishing

![Pull request review, validation, CI verification, and Pages publishing](diagrams/project-maintenance.svg)

*Editable source and preview: [project-maintenance.dot](diagrams/project-maintenance.dot), [project-maintenance.svg](diagrams/project-maintenance.svg)*

Changes start by bumping the version in `CITATION.cff`, `web/package.json`, and `CHANGELOG.md`, then editing source files under `data/`, `schema/`, `scripts/`, `docs/`, or `web/`. Pull requests run the full Python and Astro validation suite on both `/` and `/genesis` paths in `.github/workflows/validate.yml`. Manual workflow dispatch from `main` checks `npm audit` and deploys the verified `dist-web/` artifact to GitHub Pages. [Maintenance protocol](../AGENTS.md), [CI workflow](../.github/workflows/validate.yml)

Blue boxes are maintained sources, purple boxes are processing steps, green boxes are generated artifacts, and amber boxes are validation gates.

## Regenerate the diagrams

After editing a DOT source, render its SVG with Graphviz:

```bash
cd docs/diagrams
dot -Tsvg project-data.dot -o project-data.svg
dot -Tsvg project-web.dot -o project-web.svg
dot -Tsvg project-maintenance.dot -o project-maintenance.svg
```
