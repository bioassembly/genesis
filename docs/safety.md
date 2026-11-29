# Safety and annotation policy

Safety-flagged records stay strictly annotation-only across the entire public repository. GENESIS enforces one identical boundary in `data/elements.json`, generated Markdown pages (`scripts/generate_wiki.py`), the static website, search indexes, JSON API records, portable exports (`scripts/export.py`), and any future Python, API, or Model Context Protocol (MCP) integrations.

## Publication scope

GENESIS enforces a single fail-closed public field allowlist defined in `schema/public_policy.json` and consumed by both `scripts/catalog.py` (Python) and `web/scripts/sync-data.mjs` (Node.js). Every field added to `schema/element.schema.json` or `schema/public_record.schema.json` must be explicitly classified in `schema/public_policy.json`, or validation fails.

Standard (non-flagged) records publish curated definitions, consensus motifs, mechanisms, interacting molecules, organism examples, verified ontology terms, external database mappings, structured verification metadata, and citations on the static site and JSON API, and participate in the browser-side consensus motif scanner (`/tools`).

Safety-flagged records retain only allowlisted non-sensitive fields: classification, origin, evidence tier, controlled evidence tags, safety flags, verification status, and the standard annotation-only placeholder definition. All other fields, including motifs, length ranges, functional mechanisms, biological roles, interacting molecules, organism examples, synonyms, abbreviations, ontology terms, external database payloads, structured sources, cross-references, limitations, free-text notes, and citations, are withheld in both `data/elements.json` and every derived output, and flagged records are excluded from sequence scanning.

Field allowlisting is paired with content review: `scripts/validate.py` also checks allowed text fields on flagged records against restricted-content patterns (such as nucleotide runs and wetlab/synthesis keywords), and human curator review must verify that allowed fields remain safe in content as well as schema structure.

Keep restricted categories at a conceptual level only. Never include wetlab protocols, synthesis instructions, or troubleshooting for refuse categories (harmful pathogens, toxins, immune evasion, bioweapons, gain-of-function).

## Curator review

The supported record flags are `clinical_only`, `CRISPR_use_only`, and `annotation_only`. Flagged records are capped below `L1`, require `needs_verification: true` pending an independent second-curator safety review, and are enforced automatically by `scripts/validate.py` and `scripts/check_release.py`. Log safety decisions in `CHANGELOG.md` and non-sensitive audit notes in per-record `revisions`.
