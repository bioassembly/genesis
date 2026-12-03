# GENESIS

**GENESIS** (maintained under Bioassembly) is an open, versioned reference library of **467 genomic element classes** across **20 biological and synthetic-biology domains** (`A` to `S` and `U`).

Browse definitions, sequence motifs, citation metadata checks, and Sequence Ontology (SO) mappings, scan DNA against curated International Union of Pure and Applied Chemistry (IUPAC) motifs, and download records by stable identifier (`GENELEM:0001` through `GENELEM:0470`).

- **Repository:** https://github.com/bioassembly/genesis
- **Static site (GitHub Pages):** https://bioassembly.github.io/genesis/
- **License:** MIT

## What GENESIS is and is not

| GENESIS is | GENESIS is not |
|---|---|
| A structured, versioned reference library and taxonomy of genomic element classes in JSON (under active curation) | A genome browser, BLAST database, or complete catalog of genomic loci |
| Metadata-checked and transparent: 321 standard records carry dated primary literature citation checks, 132 carry OLS4-checked SO terms, 43 carry verified external database mappings (Rfam, JASPAR, Dfam, and iGEM), 37 standard records carry structured verification metadata (`ai_assisted`, no independent expert review, including all 7 `L5` disputed records), 72 records carry curated structural `record_kind` labels (395 remain `unclassified`), and 313 records remain explicitly flagged (`needs_verification`) | Independently peer-reviewed, complete, or uniform in experimental certainty |
| Biosecurity-aware: 17 safety-flagged records stay strictly annotation-only across `data/elements.json`, the website, exports, and sequence tools | A wetlab protocol manual or DNA synthesis order tool |

## Use the data in Python

GENESIS catalog tools use Python 3.10+ and the standard library only:

```python
import json
from pathlib import Path

catalog = json.loads(Path("data/elements.json").read_text())
promoters = [e for e in catalog["elements"] if e["category"] == "C"]
print(f"{len(promoters)} core transcription elements loaded (v{catalog['_meta']['version']})")
```

## Quickstart and validation

Validate the dataset, on-demand Markdown generator, and unit tests:

```bash
python3 scripts/validate.py
python3 scripts/generate_wiki.py
python3 scripts/check_wiki.py
python3 -m unittest discover -s tests
```

Export portable snapshots (`csv`, `json`, `md`, or `sqlite`):

```bash
python3 scripts/export.py --format csv --out /tmp/genesis-elements.csv
python3 scripts/export.py --format sqlite --out /tmp/genesis-elements.sqlite
```

## Website

The static reference site uses Astro 7 on Node.js 22+ with locked dependencies in `web/package-lock.json`.

Local development:

```bash
npm ci --prefix web
npm run sync --prefix web
npm run dev --prefix web
```

Verify a GitHub Pages project-path build (`/genesis`):

```bash
export GENESIS_BASE_PATH=/genesis
npm run sync --prefix web
npm run build --prefix web
python3 scripts/check_ids.py
python3 scripts/check_links.py --base /genesis
python3 scripts/check_release.py
node --test tests/web.mjs
npm run preview --prefix web
```

The built site provides instant faceted search, domain and element pages, per-page Europe PMC / JASPAR / Ontology Lookup Service (OLS) links, browser-side IUPAC motif scanning (`/tools`), statistics, agent discovery (`llms.txt`), a JavaScript Object Notation for Linked Data (JSON-LD) context (`data/context.jsonld`), and static JSON downloads (`data/api.json`, `data/registry.json`, and `data/records/GENELEM_xxxx.json`).

## Repository layout

| Path | Contents |
|---|---|
| `data/elements.json` | Authoritative catalog: 467 genomic element records |
| `data/taxonomy.json` | Master taxonomy across 20 active domains (`A` to `S` and `U`) |
| `data/evidence_levels.json` | Evidence tiers `L1` to `L6` and 30 controlled evidence tags |
| `data/relationships.json` | Reserved 39-predicate relationship vocabulary (`reserved_unpopulated`) |
| `data/context_packs.json` | Per-domain tracked curation fields |
| `schema/` | `element.schema.json`, `public_record.schema.json`, `claim_proposal.schema.json`, and fail-closed `public_policy.json` |
| `scripts/` | Standard-library-only validator, claim verifier (`verify_claims.py`), review queue auditor (`audit_governance.py`), local Model Context Protocol (MCP) server (`mcp_server.py`), verification benchmark (`eval_benchmark.py`), exporters, Markdown generator, and site and browser release checks |
| `web/` | Astro source for the static catalog website, JSON Application Programming Interface (API), `llms.txt` discovery index, and `data/context.jsonld` JSON-LD semantic context |
| `docs/` | [Architecture](docs/architecture.md), [curation rubric](docs/curation_rubric.md), [roadmap](docs/plan.md), [safety policy](docs/safety.md), [citation policy](docs/sources.md), [exports](docs/exports.md), [launch runbook](docs/specs/public-launch.md) |
| `examples/` | Minimal valid element record |
| `tests/` | Catalog, claim verification, review queue, MCP server, benchmark, and browser script regression tests |

Generated directories (`docs/wiki/`, `dist-web/`, `web/public/data/`, `web/src/data/`) are git-ignored and rebuilt deterministically from `data/`.

## Contributing and corrections

See [CONTRIBUTING.md](CONTRIBUTING.md). All changes go through pull requests and continuous integration checks. Safety-flagged records remain annotation-only.

- **Scientific corrections and feedback:** Open a public issue using the [scientific correction template](https://github.com/bioassembly/genesis/issues/new/choose) with the `GENELEM:xxxx` identifier and primary literature or ontology source.
- **Private safety and security reports:** Use [GitHub Private Vulnerability Reporting](https://github.com/bioassembly/genesis/security/advisories/new) per [SECURITY.md](SECURITY.md). Do not post sensitive biological details in public issues.

## Citation

If you use GENESIS in research, teaching, or software, please cite the release version and (when referencing a single entry) its stable record identifier (`GENELEM:xxxx`). Machine-readable metadata in Citation File Format (CFF) 1.2.0 is in [CITATION.cff](CITATION.cff).

**Plain text (American Psychological Association (APA) 7th edition):**

```text
Bioassembly, & GENESIS contributors. (2026). GENESIS: Genomic element reference catalog (Version 0.85.1) [Data set]. GitHub. https://github.com/bioassembly/genesis
```

**BibTeX:**

```bibtex
@misc{bioassembly_genesis_2026,
  author       = {{Bioassembly} and {GENESIS contributors}},
  title        = {{GENESIS}: Genomic element reference catalog},
  year         = {2026},
  version      = {0.85.1},
  howpublished = {GitHub},
  url          = {https://github.com/bioassembly/genesis},
  note         = {Version 0.85.1 [Data set]}
}
```

## Versioning

Releases follow Semantic Versioning in [CHANGELOG.md](CHANGELOG.md). Record identifiers remain stable for external citations and downstream datasets.

## License

MIT License. See [LICENSE](LICENSE) and individual record citations for external literature sources.
