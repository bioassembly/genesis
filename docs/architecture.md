# Project architecture

GENESIS maintains a curated genomic element catalog in JSON and generates a static reference website, a static JSON application programming interface (API), and portable exports.

## Data and exports

![Authoritative JSON sources, validation, on-demand Markdown, and portable exports](diagrams/project-data.svg)

*Editable source and preview: [project-data.dot](diagrams/project-data.dot) · [project-data.svg](diagrams/project-data.svg)*

The authoritative dataset lives in `data/elements.json` alongside JSON vocabularies (`data/taxonomy.json`, `data/evidence_levels.json`, `data/relationships.json`, and `data/context_packs.json`). `scripts/validate.py` checks every record against `schema/element.schema.json`, `schema/public_record.schema.json`, taxonomy placements, evidence-tier rules, and safety restrictions. [Catalog validator](../scripts/validate.py), [Shared catalog policy](../scripts/catalog.py)

`scripts/export.py` writes portable `csv`, `json`, per-record `md`, and deterministic `sqlite` snapshots with safety-flagged records redacted. `scripts/generate_wiki.py` optionally renders per-domain and per-subclass Markdown pages into git-ignored `docs/wiki/`. [Export command](../scripts/export.py), [Markdown generator](../scripts/generate_wiki.py)

## Static website and JSON API

![Unified Astro static site build and artifact verification](diagrams/project-web.svg)

*Editable source and preview: [project-web.dot](diagrams/project-web.dot) · [project-web.svg](diagrams/project-web.svg)*

`web/scripts/sync-data.mjs` reads `data/elements.json`, `data/taxonomy.json`, `data/context_packs.json`, and `CITATION.cff`, applies the public redaction projection, and populates `web/src/data/` and `web/public/data/`. Astro builds all static HTML pages (catalog home, advanced search, 20 domain pages, 467 element pages, sequence tools, downloads, glossary, statistics) into `dist-web/`. [Data synchronization](../web/scripts/sync-data.mjs), [Astro configuration](../web/astro.config.mjs)

The built site serves a static JSON API (`data/api.json`, `data/registry.json`, `data/records/GENELEM_xxxx.json`) and shared client-side search (`catalog-search.js`). `scripts/check_ids.py`, `scripts/check_links.py`, `scripts/check_release.py`, and `tests/web.mjs` verify DOM contracts, every internal link, exact source-to-artifact parity, and redaction of all 17 safety-flagged entries. [Artifact checker](../scripts/check_release.py), [Link checker](../scripts/check_links.py)

## Maintenance and publishing

![Pull request review, validation, CI verification, and Pages publishing](diagrams/project-maintenance.svg)

*Editable source and preview: [project-maintenance.dot](diagrams/project-maintenance.dot) · [project-maintenance.svg](diagrams/project-maintenance.svg)*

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
