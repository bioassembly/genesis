# Project roadmap

GENESIS is an open, versioned genomic element reference catalog in active pre-1.0 curation. Full release history lives in [CHANGELOG.md](../CHANGELOG.md).

## Completed foundations (v0.1.0 to v0.82.0)

- [x] **Core catalog & taxonomy:** 467 genomic element records across 20 active domains (`A` to `S` and `U`), stored in JSON (`data/elements.json`, `data/taxonomy.json`, `data/evidence_levels.json`, `data/relationships.json`, `data/context_packs.json`).
- [x] **Evidence & citation rigor:** 310 standard records anchored to primary PubMed IDs (`PMID`) with dated verification checks (314 with dated citation checks overall), programmatic evidence-tier and citation consistency gates (`scripts/validate.py`), and explicit `needs_verification` (`294` records) / `L6` (`198` records) flags for unreviewed claims.
- [x] **Sequence Ontology & external mapping hygiene (v0.82.0):** Audited all 208 prior Sequence Ontology (`SO:`) record assignments and domain anchors against EBI OLS4 (`124` records now carry `96` verified non-obsolete SO terms; `84` wrong/over-broad assignments removed), fixed broken Dfam accession on `GENELEM:0064`, and cleared `437` uncurated database placeholder strings.
- [x] **Consistent public safety boundary:** 17 safety-flagged records stay strictly annotation-only across `data/elements.json`, generated Markdown, static website pages, search indexes, exports, and sequence tools.
- [x] **Static web catalog & JSON API:** Unified Astro 7 build with weighted client-side search, IUPAC motif scanner (`/tools`), per-page verifiable citation links, lossless CSV/JSON/SQLite exports, and versioned downloads.
- [x] **Repository cleanup & reclassification (v0.80.0 to v0.81.0):** Removed the discontinued browser simulator, dead seed/scaffold scripts, empty stub exports, 32 permanently empty schema fields, and 1,700+ committed generated Markdown mirrors; reclassified all 240 legacy placements into their proper biological domains.

## Active curation queue (toward v1.0.0)

- [ ] **External database cross-references:** Curate verified JASPAR, Rfam, Dfam, GENCODE, and RegulonDB identifiers for records whose `databases` object is currently empty (`437` standard records remaining; `13` curated).
- [ ] **Primary literature completion:** Verify primary PubMed citations for the remaining `136` standard records lacking a dated citation check (`140` lacking a primary PMID), and curate mechanisms for records whose mechanism field is currently empty.
- [ ] **Evidence tier review:** Re-review the `198` `L6` evidence-pending records and the `69` `L1`/`L2` records newly flagged for missing dated citation checks against cited primary studies.
- [x] **Historical Git remediation and Private Vulnerability Reporting:** Completed Option 1 clean single-commit public baseline (`b8d2cc4`, tag `v0.82.0`) and verified live GitHub Private Vulnerability Reporting link on `https://github.com/bioassembly/genesis/security`.
- [ ] **Second-curator safety review:** Complete independent second-curator sign-off on the 17 safety-flagged records before promoting any flagged record above `L2`.
- [ ] **GitHub Pages latest-release deployment:** Dispatch **Validate and publish** (`publish: true`) from `main` to update `https://bioassembly.github.io/genesis/` from `v0.81.0` to the latest approved release.
