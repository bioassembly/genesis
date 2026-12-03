# Changelog

All notable changes, append-only.

## [0.85.1] - 2026-12-03

- Deduplicate `species_domain_applicability` against `organism_examples` on `web/src/pages/element/[id].astro` so element pages never repeat identical species names (such as `Escherichia coli (Escherichia coli)` across 236 records).
- Replace preachy and opaque UI phrasing across `web/src/components/MotifViewer.astro` (remove `"Empty beats a guessed pattern."`), `web/src/pages/element/[id].astro`, `web/src/layouts/WikiLayout.astro`, `web/src/pages/index.astro`, and `web/src/pages/search.astro` (`Consensus` label instead of `Epistemic status`), with regression assertions in `tests/web.mjs`.
- Configure `.github/workflows/validate.yml` to automatically deploy GitHub Pages on verified pushes to `main` (while keeping manual `workflow_dispatch` with `publish: true` by default as a fallback), and update `docs/plan.md` and `docs/specs/public-launch.md`.

## [0.85.0] - 2026-12-03

- Declutter web UI badges and fix missing inline spacing across `web/public/style.css`, `web/public/catalog-search.js`, `web/src/pages/index.astro`, `web/src/pages/search.astro`, `web/src/pages/categories.astro`, `web/src/pages/category/[cat].astro`, `web/src/pages/element/[id].astro`, `web/src/components/CitationList.astro`, and `web/src/components/MotifViewer.astro`: add missing `.badge.ok` styling, replace repeated `needs verification` yellow pills and redundant card/header/citation badges with calm inline status notes and flex spacing, fix missing link separators in `CitationList.astro`, and replace leftover `governance` wording in `web/src/pages/llms.txt.ts`.
- Expand external database link builders in `web/src/components/citations.ts` across all 16 schema databases (`SO`, `JASPAR`, `Dfam`, `Rfam`, `miRBase`, `Ensembl`, `RefSeq`, `ClinVar`, `ENCODE`, `RegulonDB`, `SGD`, `iGEM`, `Addgene`, `GENCODE`, `DoriC`, `IMGT`) and add a clear, non-flagged "Search external databases" bar on standard element pages linking directly to EBI OLS4 Sequence Ontology, Europe PMC, JASPAR, Rfam, Dfam, and NCBI Gene (strictly omitted on safety-flagged annotation-only records), with regression assertions in `tests/web.mjs`.
- Live-verify and add 32 external database cross-reference upgrades in `data/elements.json` against live Rfam API, Dfam API, JASPAR API, and EBI OLS4 (`2026-12-03`): raise non-Sequence Ontology (SO) database mappings from `12` to `43 / 450` standard records (adding `20` Rfam families including `RF00005`, `RF00001`, `RF00028`, `RF00029`, `RF00059`, `RF00061`, `RF00094`, `RF00100`, `RF00230`; `7` Dfam repeat/transposon families including `DF000000029`, `DF000000226`, `DF000000188`, `DF000000737`, `DF000001067`, `DF000000006`, `DF000001435`; and `4` JASPAR matrices including `MA0114.4`, `MA0863.1`, `MA0299.1`, `MA0095.2`), raise OLS4-verified SO mappings from `124` to `132 / 450`, and sync live counts in `README.md` and `docs/plan.md`.

## [0.84.0] - 2026-12-03

- Cut the `v0.84.0` pre-launch release (`date-released: 2026-12-03`) across `CITATION.cff`, `web/package.json`, `data/elements.json`, `README.md`, `docs/plan.md`, and `docs/specs/public-launch.md`, consolidating the structured verification model, fail-closed `schema/public_policy.json` boundary, claim verifier (`scripts/verify_claims.py`), governance review queue (`scripts/audit_governance.py`), agent interoperability layer (`llms.txt`, `data/context.jsonld`, `scripts/mcp_server.py`), deterministic verification benchmark (`scripts/eval_benchmark.py`), search and accessibility upgrades, headless browser checks (`scripts/check_browser.py`), and `37/450` curated standard records (including all `7` `L5` disputed records; `467` total records, `17` safety-flagged annotation-only, `0` independent expert reviews).
- Wire `python3 scripts/check_browser.py --skip-if-missing` into the root build verification step of `.github/workflows/validate.yml` and document the headless browser smoke check in `docs/specs/public-launch.md`.
- Document `scripts/eval_benchmark.py` in `web/src/pages/llms.txt.ts` and `docs/architecture.md`, update copy-ready Model Context Protocol (MCP) initialization examples in `web/src/pages/downloads.astro` and `docs/exports.md` to use protocol version `2025-11-25` (noting backward compatibility with `2025-06-18`, `2025-03-26`, and `2024-11-05`), and add regression assertions in `tests/web.mjs`.

## [0.83.0] - 2026-11-29

- Introduce a single authoritative fail-closed public field allowlist (`schema/public_policy.json`) consumed by both `scripts/catalog.py` and `web/scripts/sync-data.mjs`, with schema-coverage enforcement, flagged-field content checks, and Python/Node projection parity tests.
- Mark `data/relationships.json` explicitly as `reserved_unpopulated` and remove wording implying a populated cross-record graph; deprecate `research_gaps` in active authoring and UI while retaining the empty `research_gaps` compatibility field in public JSON.
- Update completed baseline launch items in `docs/plan.md` and `docs/specs/public-launch.md` (historical Git remediation and verified GitHub Private Vulnerability Reporting link).
- Add the structured scientific verification model (`verification`, `sources`, `xrefs`), orthogonal `record_kind` (six mutually exclusive structural classes plus `unclassified` with deterministic precedence rules) and `epistemic_status` fields, and deterministic legacy projection (`references`, `ontology_terms`, `databases`) across `schema/`, `scripts/catalog.py`, `scripts/validate.py`, `web/scripts/sync-data.mjs`, and `docs/curation_rubric.md`.
- Tighten legacy dated-citation validation so ontology-only and database-only strings no longer satisfy literature checks (re-flagging `GENELEM:0001`, `0018`, `0019`, and `0020` pending curation), and enforce conservative `needs_verification: true` semantics on migrated records until human review is recorded.
- Curate a 31-record diverse, non-sensitive foundational pilot spanning all six structural `record_kind` values plus `unclassified`, all four `epistemic_status` states, and tiers `L1` to `L6` against live Europe PMC, EBI OLS4, JASPAR API, and Dfam API (`claim_assessment: "ai_assisted"`, `expert_review: "none"`, `needs_verification: true`): fix all four ontology/database-only citations, correct `GENELEM:0016` from `MA0771` (HSF4) to `MA0486.2` (HSF1), promote 8 `L6` records conservatively (6 to `L2`, 2 to `L3`), downgrade 12 single-study `L1` records to `L2`, document honest incomplete outcomes (`0119`, `0386`, `0389`), and assign `record_kind` incrementally to 36 unambiguous non-pilot records (401 remain `unclassified`).
- Extend `scripts/export.py` (CSV appended scalar columns plus lossless `sources_json`, `xrefs_json`, and `limitations_json`; SQLite appended scalar columns plus normalized `sources`, `xrefs`, and `limitations` tables; updated per-record Markdown), `docs/exports.md`, `scripts/generate_wiki.py`, and Astro record, about, and statistics pages to surface structured verification metadata consistently while preserving existing interfaces and visual identity.
- Sync `docs/specs/public-launch.md` to `v0.83.0`, update `docs/plan.md` to match live `v0.83.0` catalog metrics (31 migrated pilot records, 66 classified `record_kind` labels, 315 dated PubMed Identifier (PMID) citations, 313 `needs_verification`, 190 `L6`, 12 curated non-Sequence Ontology (SO) database mappings, and 170 empty `mechanism` fields), and remove stray em dashes and middot separators from `docs/sources.md` and `docs/architecture.md`.
- Harden `scripts/schema_checks.py` to enforce JavaScript Object Notation (JSON) Schema `minLength`, `minItems`, `uniqueItems`, `const`, `null` and union `type` checks, JSON-accurate boolean vs number equality, and nested `additionalProperties` (both boolean and subschema forms), with dedicated regression tests in `tests/test_catalog.py`.
- Add the structured genomic claim proposal schema (`schema/claim_proposal.schema.json`), stdlib-only claim verifier CLI (`scripts/verify_claims.py`) with deterministic schema, fail-closed safety boundary, rubric, verification consistency, anti-fabrication, review-risk (`P0`-`P3`), catalog self-audit (`--catalog`), and optional IPv4 live registry (`--live`) checks, comprehensive unit tests (`tests/test_verification.py`), and workflow documentation in `docs/curation_rubric.md`.
- Add the stdlib-only risk-stratified governance review queue and external drift auditor (`scripts/audit_governance.py`) emitting deterministic JSON or Markdown triage queues grouped by review tier (`P0` safety sign-off, `P1` disputed/conflicting claims and unmigrated `L1` inflation candidates, `P2` AI-assisted records pending expert sign-off, `P3` unverified and `L6` legacy backlog) with fail-closed redaction via `catalog.public_projection`, isolated read-only `--check-live` EBI OLS4 Sequence Ontology drift checks, unit tests in `tests/test_verification.py`, and workflow documentation in `docs/curation_rubric.md`.
- Add the AI-to-AI interoperability layer: emit `dist-web/llms.txt` (`web/src/pages/llms.txt.ts`) and `dist-web/data/context.jsonld` (`web/scripts/sync-data.mjs`, listed in `data/api.json`) mapping all public record fields to Schema.org (Bioschemas `BioChemEntity`), Simple Knowledge Organization System (SKOS), and World Wide Web Consortium Provenance Ontology (PROV-O); verify both assets in `scripts/check_release.py`; add a Python 3.10+ stdlib-only JSON-RPC 2.0 stdio Model Context Protocol (MCP) server (`scripts/mcp_server.py`) exposing read-only and offline verification tools (`search_elements`, `get_element`, `scan_motifs`, `verify_claim_proposal`, `get_review_queue`) strictly routed through `catalog.public_projection`; add unit and web tests (`tests/test_mcp_server.py`, `tests/web.mjs`) and document usage in `docs/exports.md`.
- Add the stdlib-only deterministic genomic claim verification and calibration benchmark (`scripts/eval_benchmark.py`, pre-expert-review testbed) deriving reproducible tasks strictly from projected GENESIS curated records across four dimensions (`epistemic_status`, `skos_relation`, `citation_fidelity`, and benign synthetic `safety_boundary` refusal and annotation-only controls) via `catalog.public_projection`, supporting `--export-tasks` and `--score <predictions.json>` with accuracy, macro-F1, Expected Calibration Error (ECE), Brier score, overconfidence, fail-closed refusal/unsafe-compliance/false-refusal metrics, per-dimension sample sizes (`n`), and low-sample warnings, with unit tests in `tests/test_eval_benchmark.py`.
- Index `record_kind`, `epistemic_status`, and structured external cross-references (`xrefs`: database, identifier, prefixed accession, and label) in `web/public/catalog-search.js` haystack and relevance scoring; add `s-kind`, `s-epistemic`, and `s-verif` filter controls, shareable query-parameter sync, filter reset, and a contextual empty-state notice to `web/src/pages/search.astro`; and add facet, query-hydration, empty-state, and JASPAR/Dfam cross-reference lookup regression tests in `tests/web.mjs`.
- Improve keyboard focus visibility (`:focus-visible`, primary-button and form focus rings, anchor scroll margin) and mobile responsive navigation, facet grids, and tables in `web/public/style.css`; document versioning compatibility, Secure Hash Algorithm 256-bit (SHA-256) release checksum verification (`SHA256SUMS.txt`), and copy-ready `curl`, Python, JavaScript Object Notation for Linked Data (JSON-LD), and local Model Context Protocol (MCP) quickstart examples in `web/src/pages/downloads.astro` and `docs/exports.md`; and add regression coverage in `tests/web.mjs`.
- Add a Python 3.10+ standard-library-only headless Chrome smoke test suite (`scripts/check_browser.py`) that serves built `dist-web/` locally at its built deployment base (`/` or `/genesis`), drives Chrome or Chromium over the Chrome DevTools Protocol (CDP) across desktop (`1280x800`) and mobile (`390x844`) viewports to verify zero JavaScript console errors, zero runtime exceptions, zero broken local asset requests, zero horizontal overflow, and live rendering and interactions across `/`, `/search`, `/tools`, `/downloads`, `/stats`, `/about`, `/element/GENELEM_0001`, and a safety-flagged annotation-only record, with clean missing-browser failure and `--skip-if-missing` support and unit tests in `tests/test_check_browser.py`.
- Reconcile verification and agent interoperability contracts: fix `scripts/verify_claims.py` (`proposal_from_catalog_record` and `classify_review_risk`) so unmigrated legacy records without a `verification` block are never assigned `claimant.mode='human'` or labeled human-verified `P3` (`requires_human_review: false`), detect legacy `L1` single-source and missing-dated-citation inflation risk plus contrasting `supports_dispute` sources as `P1` to align `P0` and `P1` catalog triage with `scripts/audit_governance.py`, and handle `BrokenPipeError` cleanly on stdout; update `scripts/mcp_server.py` `VALID_ORIGINS` to `('natural', 'synthetic', 'natural_and_synthetic')` and add `'2025-11-25'` to `SUPPORTED_PROTOCOL_VERSIONS`; update `README.md` and `docs/architecture.md` to document the verification, governance, and interoperability tools and artifacts; and add regression tests in `tests/test_verification.py` and `tests/test_mcp_server.py`.
- Repair the 9 incomplete foundational pilot records (`GENELEM:0008`, `0023`, `0028`, `0029`, `0032`, `0064`, `0085`, `0111`, `0119`) by populating concise source-backed `mechanism` descriptions consistent with their verified citations, and live-curate all 6 remaining unmigrated `L5` disputed records (`GENELEM:0274`, `0384`, `0456`, `0467`, `0468`, `0469`) against Europe PMC and European Bioinformatics Institute (EBI) Ontology Lookup Service 4 (OLS4) with contrasting `supports_dispute` primary citations, `record_kind: "genomic_context"`, `xref_mapping: "not_applicable"`, conservative `needs_verification: true`, and cleared non-International Union of Pure and Applied Chemistry (IUPAC) `"variable"` motif placeholders; brings structured curation to `37/37` migrated standard records (`0` warnings in `scripts/verify_claims.py --catalog --migrated-only`), raises disputed benchmark coverage in `scripts/eval_benchmark.py` from `1/7` to `7/7` (`180` tasks), updates live-catalog test assertions in `tests/test_eval_benchmark.py` and `tests/test_verification.py`, and updates live metrics in `README.md`, `docs/plan.md`, and `docs/sources.md`.

## [0.82.0] - 2026-11-29

- Align all 17 safety-flagged records in `data/elements.json`, `scripts/validate.py`, `scripts/catalog.py`, `scripts/generate_wiki.py`, and `docs/safety.md` to enforce one consistent public annotation-only boundary across source files and every generated output.
- Audit all 208 prior Sequence Ontology (`SO:`) record assignments and domain anchors against EBI OLS4: keep 38 verified mappings, correct or refine 86 obsolete or misassigned mappings, remove 84 wrong or over-broad mappings, and remove `SO:0000804` (`engineered_region`) from natural domain `C` in `data/taxonomy.json` (124 records now map to 96 verified non-obsolete SO terms).
- Enforce citation-check consistency in `scripts/catalog.py` and `scripts/validate.py` (records lacking a dated citation check must carry `needs_verification: true`), flagging 69 previously unmarked `L1`/`L2` records, and clear 437 `"needs verification"` placeholder strings from `databases` while updating broken `Dfam:DF0000002` on `GENELEM:0064` to verified `Dfam:DF000000002` (`AluY` subfamily).
- Improve researcher UX and discoverability: add field-weighted search relevance in `web/public/catalog-search.js`, move search above domain cards with safe example queries and clean URL handling on `web/src/pages/index.astro`, show plain-English `L1` to `L6` tier descriptions and clickable verified JASPAR/Dfam links on record pages, widen reading and table layouts with non-wrapping badges, fix inline filter checkboxes and citation copy boxes, hyperlink breadcrumbs, clarify motif vs typical element length labels, shorten citation metadata notes, and add canonical URLs, OpenGraph metadata, and `sitemap.xml`.
- Upgrade `scripts/export.py` so CSV, Markdown, JSON, and SQLite exports preserve backward-compatible column prefixes and all permitted public fields (including citations, ontology terms, database links, and untruncated definitions while maintaining strict safety redaction), add normalized `ontology_terms` to SQLite, and add `SHA256SUMS.txt` checksum generation and verification to `.github/workflows/release.yml`.
- Prepare pre-1.0 public launch positioning and feedback channels: clarify pre-1.0 reference preview limitations (no independent peer review implied) across `README.md`, `web/src/pages/index.astro`, `web/src/pages/about.astro`, and `docs/specs/public-launch.md`, and add `.github/ISSUE_TEMPLATE/scientific-correction.md` and `.github/ISSUE_TEMPLATE/config.yml` routing confidential safety reports to GitHub Private Vulnerability Reporting.

## [0.81.4] - 2026-11-29

- Capitalize `Bioassembly` across citation metadata, license header, README, and website citation blocks.
- Standardize `CITATION.cff` (`type: dataset`, full title, and `date-released`), American Psychological Association (APA) 7th edition plain-text citations, and universal `@misc` BibTeX entries across the README and website, and read `date-released` dynamically in `web/scripts/sync-data.mjs`.

## [0.81.3] - 2026-11-29

- Add copy-ready plain-text and BibTeX citation blocks for GENESIS to `README.md`, `web/src/pages/about.astro`, and `web/src/pages/downloads.astro`, link `Cite GENESIS` from the site footer, and include full attribution in per-record citations.

## [0.81.2] - 2026-11-29

- Standardize Conventional Commits in `CONTRIBUTING.md`, `AGENTS.md`, and `.github/PULL_REQUEST_TEMPLATE.md`, and enforce commit subject format on pull requests via `scripts/check_commits.py`.
- Extract tag verification and changelog note generation into tested `scripts/release_notes.py` and add manual `workflow_dispatch` support to `.github/workflows/release.yml`.

## [0.81.1] - 2026-11-29

- Replace "provenance" wording in `README.md` and `web/src/pages/about.astro` with plain language ("citation-backed", "source-checked", and "Data source and versioning").
- Add `.github/workflows/release.yml` to automatically publish GitHub Releases with changelog notes and downloadable CSV, JSON, and SQLite snapshots whenever a `v*` tag is pushed.

## [0.81.0] - 2026-11-29

- Reclassify 240 legacy category-U placements and 3 legacy F/I placements into their true biological and synthetic-biology taxonomy domains with dated revision notes; retire empty computational-simulation domain T and remove the two simulator-only synthetic marker entries (`GENELEM:0375`, `GENELEM:0376`), bringing the catalog to 467 records across 20 domains (`A` to `S` and `U`).
- Trim the 32 permanently empty (0% populated) fields from `data/elements.json` and `schema/element.schema.json`, and clear 189 `"needs verification: see references"` placeholder mechanism strings so field coverage counts are honest.
- Convert `data/taxonomy.yaml`, `data/evidence_levels.yaml`, and `data/relationships.yaml` to JSON (`taxonomy.json`, `evidence_levels.json`, `relationships.json`) and replace regex YAML parsing in `scripts/catalog.py` with `json.loads`.
- Stop tracking redundant generated outputs in Git (`wiki/`, `docs/wiki/`, and `data/registry.json`) and remove dead historical seed scripts, the unconfigured autonomous-update scaffold, and empty/stub export formats (`fasta`, `genbank`, `sbol`, `yaml`).
- Collapse the local and reference Astro website profiles into one unified static build for GitHub Pages that exposes safe curated fields (`motif`, `mechanism`, `biological_role`, `molecular_interactions`, `organism_examples`, `databases`, `length_range`) and sequence tools (`/tools`) on non-flagged records while strictly redacting all 17 safety-flagged records. Extract shared client-side search logic to `web/public/catalog-search.js`.
- Update repository metadata, `README.md`, `SECURITY.md`, `CITATION.cff`, `LICENSE`, `docs/plan.md`, architecture diagrams, and CI workflow for publication at `https://github.com/bioassembly/genesis`.

## [0.80.0] - 2026-11-29

- Remove the browser simulation workbench, rule engine, machine simulation rules, simulation schemas, and simulation wiki/docs sections (`sim-engine.js`, `sim-workbench.js`, `/simulate`, `/rules`, `BaseViewer.astro`, `data/simulation_rules.json`, `scripts/validate_rules.py`, `schema/simulation_*`, `schema/combinatorial_rules.yaml`, `docs/simulation_framework.md`, `docs/engine_pseudocode.md`, `examples/construct_simple.txt`, and `wiki/05_Simulation/`).
- Remove unused per-record `simulation`, `simulation_parameters`, and `modeling_parameters` fields from `data/elements.json`, `schema/element.schema.json`, and `data/registry.json`, preserving all 469 record identifiers, biological annotations, citations, and safety restrictions.
- Update the Astro web application, wiki generators, three remaining catalog validators, tests, CI workflow, architecture diagrams, and documentation to focus on the genomic element reference library. Fix the missing curated motif count (`iupacMotifs`) on the local sequence tools page.

## [0.79.1] - 2026-11-21

- Render the architecture workflows with Graphviz and link each diagram to its editable source.

## [0.79.0] - 2026-11-18

- Restore the catalog's original theme, navigation, and page layouts.
- Scope the layout changes to the workbench, with a compact result panel and a sequence viewer for pasted bases.
- Clarify reference-only access and fix result links that could lose a click when search input lost focus.

## [0.78.0] - 2026-11-18

- Put catalog search first, simplify navigation on phones, and make record evidence, citations, and downloads easy to find.
- Show the workbench inputs and summary result together. Indicate when changed inputs need a fresh run and add a color-coded viewer for supplied DNA bases.
- Label records with restricted model access as Reference only across browsing, record pages, and model results.
- Keep search results clickable when the query field loses focus and support lookup by record identifier from the home page.

## [0.77.0] - 2026-11-18

- Enforce the documented evidence tag and classification rules. Move 185 assignments to L6 pending review, record their former tiers and reasons, and retain their evidence and identifiers.
- Declare four legacy subclass labels and show their 243 placements as pending classification review in the wiki and site.
- Upgrade to Astro 7.4.12 and test the locked build on Node.js 22.23.4. Both site profiles pass link and Chrome checks. One unpatched Picomatch advisory still blocks the Pages release.
- Refresh the editable architecture diagram and public launch runbook.

## [0.76.0] - 2026-11-18

- Add a GitHub Pages reference profile with prefix-aware navigation, search, downloads, and release verification. Keep the illustrative workbench and sequence tools in the local profile.
- Withhold sequence and model fields on 17 flagged records. Preserve all 469 identifiers, distinguish assigned evidence tiers from citation review, and remove unsupported evidence tags from one candidate.
- Restore taxonomy coverage across the registry, site, and wiki. Use the release version in generated pages. Check exact source and derivative parity, stage one decision per proposal, and make SQLite exports repeatable.
- Fix search facet restoration, missing-data recovery, citation copying, and narrow layouts. Require a loaded registry before local simulation and recheck current results before exports.
- Add catalog and browser script regression tests, update the architecture diagram, and document the release and rollback workflow. The public launch remains subject to dependency and curator review.

## [0.75.0] - 2026-11-18

- Correct the architecture diagram and previews to show research coverage, browser result filtering, and independent repository checks.
- Add a public launch plan for content review, GitHub Pages project paths, browser testing, and rollback. Align the simulator release label with the citation version.

## [0.74.0] - 2026-11-15

- Add an editable, three-page project architecture diagram and documentation previews covering data generation, the static web application, browser simulation, and human-gated maintenance. Document discovery and export scaffolds as such. Align the simulator release label with the citation version.

## [0.73.0] - 2026-10-17

- Definition/payload drift repair (major data-quality fix): the legacy
  one-shot inventory generation zipped names and discovery-lane payloads
  under different orderings, so 18 category-U records carried definitions,
  mechanisms, motifs, organisms, evidence lists, and references that did
  not belong to their names. Records 0191-0198 (Dre rox, Vika vox, RMCE
  site, homology arm right, HDR template region, mismatch repair context,
  base excision context, nucleotide excision context) now carry the
  payloads drafted for their true subjects after moving them out of
  records 0201-0208, where they sat out-of-position. Records 0199-0208
  (UV dipyrimidine run, oxidative G-run, alkylation site, NHEJ context,
  microhomology patch, telomere healing context, polinton, SVA element,
  transposase binding end, ICE element) had received spare
  recombination-engineering drafts and are reset with fresh honest
  definitions (facts-only, no invented citations), L6 confidence and
  needs_verification true. Every touched record carries a revisions entry
  documenting the correction. The misplaced-but-usable drafts themselves
  (lox variant, attB, attP, attL, attR, RSS, class switch S region, gene
  conversion tract) are noted in the plan as candidates for new records
  in a later round after Europe PMC verification.
- Referenceless lane round 3: 4 more records cite verified primary
  sources (G-quadruplex-forming sequence, Sen and Gilbert 1988
  PMID:3393228; long tandem repeat and forensic VNTR, Jeffreys
  et al. 1985 PMIDs:3856104, 2989708; meiotic DSB topography, Pan
  et al. 2011 PMID:21376234). Recorded queue 92 to 88 before the repair's
  count effects: the reset makes 10 records hold honest empty references
  (0199-0208), so the needs-source queue now stands at 97 total
  (placeholder references: U 71, C 2, D 1, K 3, N 1, O 2, P 3, Q 2,
  R 2). The earlier 92-record snapshot carried stale arithmetic; the
  current file-derived count is authoritative.
- No engine or schema changes; all work is data.

## [0.72.0] - 2026-10-17

- Referenceless-lane round 2 (Phase 16 step 4): 73 more records cite
  verified primary sources (Europe PMC author, year, title match; PMID
  recorded, per-citation `(verified 2026-10-17)` stamps). Highlights:
  category B fully anchored (15/15, from the E. coli sigma70 promoter
  compilation, Hawley and McClure 1983, PMID:6344016, through the LexA
  complex structure, PMID:20703307, to archaeal TBP/TFB and RNA
  polymerase, PMIDs:11258705, 19419240), category F fully anchored (6/6:
  tmRNA database 25378311, 6S RNA 29916345, bacterial sRNAs 19239884,
  CRISPR repeats 11952905, tracrRNA 21455174, 7SK snRNP 28254838), and
  deep cuts in Q (15/17 plasmid/viral machinery: CMV enhancer 2985280,
  RRE/Rev 9891806, lambda tether 28646648, ColE1 origin 1703297, oriT
  7499340, ParABS 38842933, frameshift pseudoknot 31980578), R
  (8/10 organellar: self-splicing intron classic 6297745, group II core
  19299141, twintron 26577185, mtDNA origins 537081, TFAM 22465614), K
  (9/12 mobile elements: Ty1 2982495, Tc1 7969029, MITE 8710903, Helitron
  11447285, homing endonuclease 24510256, L1 10066175, Alu 10381326) plus
  domestications (syncytin 10693809, RAG 9723614, CENP-B box 31813924),
  replication timing (25409831, dormant origins 18079179), and U picks
  (H-DNA/mirror repeats 39723156, DNA curvature 2361140, Fgf8 enhancer
  dissection 33469032, LANA tethering 16979209, G4 visualization
  23422559). Every touched record carries a revisions entry;
  `needs_verification` cleared on all 73.
- Referenceless queue 165 to 92; needs-verification flags 51 to 48 (3 of
  the 73 carried flags). Category B now delta-zero (records-without-ref
  rollup: B 15 to 0). No engine or schema changes; all work is data.

## [0.71.0] - 2026-10-17

- Referenceless-lane round 1 (Phase 16 step 4): all 28 category-S records
  that carried `references: "needs verification"` now cite verified primary
  sources (Europe PMC author, year, title match; PMID recorded), from the
  BioBrick standard (Shetty et al. 2008, PMID:18410688) and terminator
  library measurement (Chen et al. 2013, PMID:23727987) through single-cell
  circuits (Gardner 2000, Elowitz 2000, Moon 2012, Bonnet 2012, Friedland
  2009) to genome editing (Jinek 2012, Gilbert 2014, Konermann 2015, Komor
  2016, Anzalone 2019) and burden monitoring (Ceroni 2018). Every touched
  record carries a revisions entry; `needs_verification` cleared on all 28.
- L6 evidence-queue round: three records promoted L6 to L3 with verified
  citations (orphan DHS, PMID:22955616 ENCODE; orphan TSS, PMID:24670764
  FANTOM5; unknown conserved block, PMID:16024819) and three records had
  the non-vocabulary placeholder string `needs verification` scrubbed from
  their evidence lists (simulation anchor, conflicting annotation locus,
  unalignable dark-matter DNA), which stay honestly L6/unverified. The
  queue is down from 7 to 1 (organellar codon context stays queued, no
  anchor found this round).
- `validate.py` libraries: 469 records error-free; new totals: needs-
  verification flags 55 to 51 (28 citations added, 4 of which carried the
  flag: the L6 promotions plus the landing pad record), and the
  referenceless queue 196 to 165. Category S shows zero references without
  source.

## [0.70.0] - 2026-10-17

- Citation verification lane (Phase 16 step 3): the seven L1 records still
  flagged `needs_verification` were re-checked against Europe PMC (author +
  year + title match, PMID recorded).
- Claims re-checked and flags cleared: Inr (GENELEM:0004, PMID:2467742
  Smale and Baltimore, Cell 1989: initiator contains the TSS and is
  sufficient for basal transcription in TATA-less contexts), TAF2 initiator
  binding anchored by adding Papai et al. Structure 2009 (PMID:19278651);
  CpG island promoter (GENELEM:0007, PMID:16432200 broad-TSS class);
  tet operator (GENELEM:0021, PMID:7826010 Tn10 TetR/tetO mechanisms).
- Primary citations added to four synthetic-library records that carried
  `references: "needs verification"`: DNA barcode (GENELEM:0120, Giaever
  et al. Nature 2002 PMID:12140549 barcoded pooled deletion strains),
  Illumina i5/i7 index (GENELEM:0122, Kircher et al. Nucleic Acids Res 2012
  PMID:22021376 double indexing), multiple cloning site (GENELEM:0123,
  Yanisch-Perron et al. Gene 1985 PMID:2985470 pUC19/M13mp18 sequences
  incl. the polylinker), homology arm (GENELEM:0124, Thomas and Capecchi
  Cell 1987 PMID:2822260 gene targeting via homologous recombination).
- Each touched record gained a `revisions` entry (date, release, note).
  First reversal of the whole L1 verification queue: validate.py L1 WARN
  list is now empty; the 7 L6 evidence-tag records remain the curator queue.
- Research-frontier counters extended: category pages and `09_Research`
  pages now also count records whose references are still the
  `needs verification` placeholder (196 across the library after this
  round's corrections).

## [0.69.0] - 2026-10-17

- Genome-wikipedia build-out (Phase 16 step 2): research-frontier layer.
- `data/context_packs.json`: per-category display manifest (registry field
  names) declaring which features an NCBI-style hub page must show per
  taxonomy domain A-U; consumed by the wiki build (which fails on a manifest
  key the registry does not know) and the category/element pages.
- Category pages: "Context pack: known vs missing" coverage table plus a
  research rollup (needs verification, safety-flagged, records with open
  questions).
- Element pages: "Not yet curated (needs research)" panel lists the pack
  fields still empty on that record (policy: no guessing); "Open questions"
  section renders curated `research_gaps`; the field ships in schema and
  `validate.py` (non-empty strings) and stays empty until curators fill it.
- New wiki section `09_Research/`: per-category coverage table, taxonomy
  subclass terms with zero records (vocabulary awaiting first record),
  verification and safety queues, and open questions; 22 pages required by
  `check_tree.py`; tree now 1187 files.
- Advanced search: the record-set entry point. Row pin/unpin (delegated
  listener, attached once: the first draft double-attached via apply+fetch
  passes and one click toggled on then off; caught in the browser pass),
  named sets in the shared `genesis_record_sets_v1` store, "Pin again",
  "Open in simulator" (multi-insert via `?add=id1,id2`), Delete.
- Search tabs fixed to re-gate on the client: the static build bakes the
  default (all) view, so `?db=rules` showed the element block too and the
  count mixed both; apply() now hides the block that does not belong to the
  current tag and the count line matches.

## [0.68.0] - 2026-10-17

- Phase 16 (NCBI parity) started: per-record revision plumbing and saved
  record sets.
- Each record may now carry `revisions` (ISO date + note, optional release
  badge). Schema property added, `validate.py` enforces shape (bad date or
  empty note fails). No backfill: existing records carry none, so the element
  page section simply does not render yet; future curation rounds append.
- Simulator: saved record sets beside saved designs. Pin library records from
  the part picker (pin/unpin toggle), name them, save to localStorage
  (`genesis_record_sets_v1`); a set can be re-pinned (recall), "Insert all"
  appends every member's token via the same `tokenFor` path the picker uses
  (safety reverse-map applies at run, records missing from a later library
  build are reported, not guessed), or delete.
- Element pages show "Revision history" when a record has entries.

## [0.67.0] - 2026-10-17

- Audit round 80 follow-up ("fix all, the UI as well"), plus the site's first
  real browser pass (Playwright over the built site, all 500 pages' key flows).
- That browser pass caught what reading-only audits had shipped: the v0.66.0
  home-page URL seeding was dead on arrival. `var page = {safePage};` inside a
  `<script is:inline>` is not an Astro interpolation; the literal object
  shorthand threw "safePage is not defined" and killed the whole home client
  script (seed, live filter, facets, pager). The page starts at 1 and the
  seed restores it instead.
- Home results pager: static SSR always renders page 1, so the Prev anchor
  never existed and client-side paging could go forward but never back. Both
  pager controls are now real anchors; the disabled state is styling-only.
- CI now covers the web: a second workflow job runs `node --check` on both
  engine files, `npm ci && npm run sync && npm run build`, then
  `check_links.py`, `check_ids.py`, and the remaining data validators.
- `wiki/01_Taxonomy/` section files extended from 15 domain letters (13
  files) to all 21 domains (new: rna_processing D, translation E, nc_rna F,
  evolutionary O, pseudogene P, computational T, unclassified U);
  `check_tree.py` now requires every section file. Category T has zero
  records and renders honestly as "0 records".
- `export.py --format md/sbol` with a file-style `--out` (e.g. `out.md`) no
  longer creates a directory named after a file: a suffixed path is trimmed
  to its parent directory; argparse help spells out the per-format rule.
- Simulator: "Save current design" now refreshes the saved-designs list
  immediately (previously the save landed in localStorage but the panel kept
  saying "No saved designs yet" until a reload).
- Category pages (`/category/<cat>?q=`) now seed their in-page filter from
  the URL, consistent with the home/advanced-search seeding.
- Browser evidence: seeded queries, facets, pager round trip, all 10 presets
  VALID, safety-block zeroing, palette chip, `?preset=`/`?add=`/`?c=` links,
  tools motif scan, category filter, design save/load, sweep/trace SVGs, and
  a console sweep over rules/stats/downloads/glossary/about/search, all
  clean with zero page errors.

## [0.66.0] - 2026-10-17

- Audit round 80: seven real bugs found and fixed, all engine/workbench/export
  territory (no data changes, counts unchanged at 469).
- Live block census was dead on arrival: the controller called
  `GENESIS_SIM.parse`, which the engine never exported (regression from the
  v0.64.0 feature). Engine now exports `parse` and `mulberry32`; the
  workbench duplicate RNG removed.
- Bracket spacers no longer vanish: `promoter(P) [12bp]` swallowed the
  `[12bp]` into the promoter token at parse time, silently dropping the
  spacer from the parts list, sequence table, map, and FASTA export.
- TU.01 now fails a promoter placed after the CDS; previously only the
  terminator position was checked, so `CDS promoter terminator` passed as
  "order valid".
- Safety-blocked designs now show zero for every design-derived metric and
  scrub quantitative rule-log detail (previously only expression was zeroed,
  leaking mean RNA, stop share, workload, and noise in the metrics table and
  in JSON/MD/CSV exports despite the "notes only, no numbers" verdict).
- `/simulate?preset=` deep links fixed: the static build bakes only the
  default example, so the `/rules` "Try it" links landed on tu-basic. The
  controller now applies the preset parameter before the first run.
- Advanced search "See all element hits" link now carries the evidence,
  origin, and safety facets it previously dropped.
- SBOL export ships `sbol:role` only from curated Sequence Ontology terms;
  the invented `SO:0000001` fallback (3 records) is gone, matching the
  facts-only rule. Mapping doc updated.
- Engine VERSION stamp rides the release (was stale at 0.12.0); check_ids.py
  now asserts it against CITATION.cff so drift fails the guard.
- Home results table and Tools motif table escape registry-sourced text
  (same hardening the search page already had).

## [0.65.0] - 2026-09-09

- The construct is now a docking board: drag blocks to reorder (with
  drop indicators), nudge with arrow buttons, click a block to select
  and edit its name and settings inline, and dock tapped parts right
  after the selected block. The text line stays as the exact record
  underneath, both views always in sync.
- Stale-asset confusion fixed at the root: scripts and stylesheet now
  carry the release version in their URLs, so browsers always fetch the
  current files (this also hardened the id guard against template
  script URLs).

## [0.64.0] - 2026-09-09

- Builder feedback while typing: a live line under the construct names
  every block and flags unknown ones before Run is ever pressed.
- Undo for the construct: every palette, picker, example, deep-link, or
  clear edit is reversible with an Undo button (programmatic edits bypass
  browser-native undo, so the page keeps its own short history).
- Construct chips link back to the library: any block whose name matches
  a record opens that element page.
- Validators green (469/0, 15/0, wiki 540/0, tree 0 errors); link and id
  guards green; web build 500 pages.

## [0.63.0] - 2026-09-09

- GENELEM:0121 (UMI) hard-deleted per explicit curator direction, recorded
  here as the audit trail in place of the never-delete rule: its all-N
  motif matched every query window and biased motif scans. No other
  record referenced it; counts move to 469 everywhere (README, UI copy,
  design doc, source meta).
- Simulator goes comparative: A/B designs run side by side with a shared
  metric table; key numbers get an at-a-glance bar strip; Ctrl+Enter
  runs from the keyboard; Clear asks before wiping a non-empty design.
- Validators green (469/0, 15/0, wiki 540/0, tree 0 errors); link and id
  guards green; web build 501 pages.

## [0.62.0] - 2026-09-09

- Simulator usability rebuild: the verdict is now a status banner you are
  scrolled to on Run; examples load through an explicit Load button
  (browsing the dropdown only previews the description, so custom designs
  are never silently wiped); larger Run control, monospace construct box,
  and status-colored banner edge.
- New `scripts/check_ids.py` guard: every element id shipped scripts
  touch must exist on its page (the bug class stub-tested suites cannot
  see). Zero drift found across all six scripted pages.
- GENELEM:0121 (UMI) withdrawn by tombstone per deprecation policy, never
  deleted: its all-N motif matched every query window and biased motif
  scans. The record keeps a withdrawal note for audit but is excluded
  from the motif index and the part picker, and its page carries a
  withdrawal banner instead of a simulator link.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); link guard
  green; web build 501 pages.

## [0.61.0] - 2026-09-09

- Re-check sweep: full battery green, then fixed what it found. Element
  pages of safety-flagged records now say annotation-only in the infobox
  and the simulation section (they still said enabled after the
  workbench started withholding numbers); corrected the curator queue
  count from 11 to a verified 12; fixed the downloads note that still
  promised an empty FASTA file (it carries an explanatory comment now).
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); link guard
  23,409 checked, zero broken; web build 501 pages.

## [0.60.0] - 2026-09-09

- Self-describing system: new `scripts/check_links.py` crawls all 501
  built pages (23,407 internal links, zero broken) plus every data file
  fetched by shipped scripts; negative-controlled, and now a pre-commit
  step for web changes.
- Versioned static data API: the sync writes `/data/api.json`
  (endpoints, counts, release version) and the downloads page lists the
  rules index and the descriptor.
- Root version fix: the registry stamped a hardcoded 0.56.0 for three
  releases (and the source file itself still said 0.4.0). The version is
  now single-sourced from `CITATION.cff` at build time, the protocol
  bumps it before rebuilding, and `validate.py` fails the build on any
  drift (the new gate caught the stale source layer on its first run).
- Continuous integration now runs all four file-based validators instead
  of one (the link check stays local: the built site is git-ignored).
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.59.0] - 2026-09-09

- Outbound links for ontology terms: Sequence Ontology (SO) terms on
  element pages now link to the Ontology Lookup Service (OLS), matching
  the reference links; non-SO terms stay plain text.
- Tolerant motif scan on Sequence tools: optional near-match mode (1 to 3
  mismatches, exact hits rank first, mismatch counts shown); labeled
  consensus-level with no significance scores.
- Honest FASTA export: with no example sequences curated, the file now
  carries an explanatory comment instead of silent emptiness, and the
  count tells the truth (0 of 470). Other formats audited: CSV, YAML,
  GenBank, SBOL, and SQLite all verified non-empty and consistent
  (470 rows, 908 evidence rows with zero orphans, 226 valid SBOL files).
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.58.0] - 2026-09-09

- Safety root fix (Phase 14 engine-matching audit): all 17 flagged records
  added as workbench tokens previously simulated quantitatively, because the
  engine only sees strings and never the flags array. The workbench now
  reverse-maps every part through the picker token builder and forces
  annotation-only (verdict, sweep, and FASTA export) on any match; 10/10
  presets unchanged, engine formulas and string patterns untouched.
- Search parity finished: server queries match abbreviations; live search
  re-renders rule cards from a new public rules index instead of leaving
  stale rules beside fresh elements.
- Category pages: the filter box now filters live (it was inert on the
  static build); home pager removes disabled links from tab order; the
  noise sketch is withheld on safety-blocked designs like FASTA already was.
- validate.py now gates the safety-flag vocabulary and reports the L1 and
  L6 curator queues as warnings without failing the build.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.57.0] - 2026-09-09

- Home search parity: server-side queries now match synonyms and
  abbreviations like live search does ("hogness" finds the TATA box
  record, previously zero hits); live re-renders keep the safety badge
  instead of dropping it after any filter interaction.
- Sequence tools accept uracil (U) in pasted sequences, reading it as
  thymine (T) consistent with the motif predicate that already treats U
  as T; the scan label says so.
- Generator templates cleared of em dashes (Phase 14 queue item);
  remaining dashes sit in append-only history and design docs, left
  untouched. Generated wiki text rebuilt accordingly (punctuation only).
- Removed `scripts/audit2_tmp.py` (unreferenced one-shot audit helper,
  never meant to be committed per AGENTS.md).
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.56.0] - 2026-09-08

- Validity fix for GENELEM:0121 (UMI) and 5 neighbors: L1/L2 records with
  zero references now honestly flagged needs_verification, and the
  meaningless SO root term dropped from 5 records. Record content
  otherwise untouched.
- Tools page: max-hits control sits inline with the checkbox row;
  composition analysis rebuilt as a mini table (length, GC, per-base
  counts) with the reverse complement below.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.55.0] - 2026-09-08

- Tools page repair: the "both strands" checkbox stacked its box above its
  words (grid label); new inline label style with a proper touch target.
  Scan results rebuilt from loose divs into a clean table (motif, hits,
  forward and reverse positions).
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.54.0] - 2026-09-08

- Simulator proven working with a 12/12 DOM-stub smoke test (run, palette,
  metrics, flowchart remove buttons, reject path with advice, clear,
  presets, sweep, trace, exports). The test caught a real bug: the palette
  initializer had landed inside a click handler, so nothing rendered on
  load. Fixed, plus an empty-design prompt instead of a vacuous VALID.
- Motif-count mismatch fixed at the root: counter, scanner, and display
  shared no single rule (66 vs 83). All three now use one identical
  predicate (IUPAC including RNA-letter U, excluding dot-joined
  fragments); the count reads 72 everywhere. Removed the status sentence
  from /tools as requested.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.53.0] - 2026-09-08

- Simulator usability overhaul: tap-to-add part palette grouped by role
  (no more typing blind), flowchart blocks with step numbers and per-block
  remove buttons plus Clear, and a "What to try next" box that maps each
  failed rule to a concrete fix. Widened layout (1280px) with a slimmer
  infobox for roomier reading.
- Em dashes removed from all engine log strings (wording unchanged).
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.52.0] - 2026-09-08

- Encyclopedia round 63: textbook mechanisms for LCR and MRE (chromatin
  opening across the locus; MTF-1 induction of metallothioneins), both
  flipped to needs_verification per policy. HSE and ARE already carried
  real mechanisms, left untouched.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.51.0] - 2026-09-08

- Encyclopedia round 62 (flagship mechanisms): textbook-level mechanisms
  written for BREu, BREd, Initiator, DPE, MTE, CpG island promoter, and
  tetO (TFIIB contacts, TAF recognition, methylation logic, TetR release).
  Generic parameter-free prose, each labeled textbook-level with primary
  citation pending; all 7 flipped to needs_verification per policy (47 to
  54 flagged). Wiki subclass pages inherit the mechanisms automatically.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.50.0] - 2026-09-08

- Encyclopedia rounds 58-60 (wiki generator, the correct fix point since
  it overwrites subclass pages every build): footer version stamp now
  tracks the data version dynamically instead of a hardcoded v0.1.0;
  domain-level organism context on subclass pages is labeled as
  domain-level with subclass detail pending (was presented as
  subclass-specific); remaining em dashes removed from templates.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.49.0] - 2026-09-08

- Encyclopedia round 57 (lac operator literature check): motif
  AATTGTGAGCGGATAACAATT corroborated as the 21-bp core of the published
  24-bp protected fragment (Gilbert and Maxam, PNAS 1973), added as an
  unverified citation; database mapping corrected from BBa_R0010 (a
  lacI-regulated promoter part, factually the wrong part) to BBa_K1624002
  (lac operator, needs verification). Mechanism and length stand.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.48.0] - 2026-09-08

- Fixed a site-wide 404 found by a 22,871-link crawl: every page linked
  /category/T but the page was never generated (T holds no records).
  Category pages now build for all taxonomy domains, so T renders its
  "empty by design" explanation; category filter also covers synonyms and
  abbreviations like the rest of the site.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  501 pages.

## [0.47.0] - 2026-09-08

- Encyclopedia round 50: textbook-level mechanisms written for the 6
  rotation-emptied records (developmental/tissue/stage enhancer,
  orthologous block, paralogous pair, syntenic anchor). Generic,
  parameter-free prose, each labeled textbook-level with primary citation
  pending, all 6 keep needs_verification.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.46.0] - 2026-09-08

- Encyclopedia rounds 46-48 (synonyms batch 4 plus audits): canonical
  synonyms completed for 16 more records (telomeric repeat, lentiviral
  LTR form, primer binding site, polypurine tract, trp-lac hybrid,
  glycine-serine linker, recursive splicing, poly(A) tail, small
  interfering RNA, piggyBac terminal repeat, palindromic DNA, intrinsic
  curvature, codon usage bias, programmed frameshifting, bivalent
  chromatin, CpG open sea), displayed as aka lines. A photosystem-gene
  synonym for a promoter record was proposed and rejected as misleading.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.45.0] - 2026-09-08

- Encyclopedia rounds 44-45: search facets confirmed data-driven (no
  hardcoded drift); JASPAR matrix links verified reachable for MA0108 and
  OLS class links reachable (format matches OLS4 pattern); final em dashes
  removed from rules page, MotifViewer, and CitationList.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.44.0] - 2026-09-08

- Encyclopedia round 43 (synonyms batch 3): canonical full-form synonyms
  completed for 32 more records (RBS, cohesive ends, origin of transfer,
  toxin-antitoxin system, polylinker, G-quadruplex, cruciform/hairpin DNA,
  XCPE1 form, PIWI-interacting RNA, HDV, SMC form, flippase, Cre
  recombinase, HDR, Maverick, SINE-R/VNTR/Alu, ICE form, Sleeping Beauty,
  TNR, Yin Yang 1, bornavirus/hepatitis B forms, selective sweep, gBGC
  form, LANA form, displacement loop, BGC form, DNA watermark,
  extrachromosomal DNA, RAG/CENP-B/telomerase/ARC forms, TFAM form),
  displayed as aka lines.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.43.0] - 2026-09-08

- Finished the rotation fallout: references moved with their topics
  (transposon-fossil note 0305 to 0311 with the stale "wrong category"
  remark cleaned; fuller Pollard HAR citation 0307 to 0313, same PMID so
  the verified stamp transfers). Sources.md known-issue note closed.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.42.0] - 2026-09-08

- Wrote textbook-level definitions for the 6 records emptied by the
  rotation repair (developmental/tissue/stage enhancer, orthologous
  block, paralogous pair, syntenic anchor). Each is labeled
  textbook-level with primary citation pending, and all 6 keep
  needs_verification.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.41.0] - 2026-09-08

- Fixed the known GENELEM:0305-0321 name/definition rotation (flagged in
  sources.md): definitions and mechanisms moved to their topic records
  (0311 transposon fossil, 0312 ERV fossil, 0313 HAR, 0314 sweep, 0315
  biased conversion); the de-novo variant preserved in 0316 notes;
  displaced near-duplicates preserved in 0317-0321 notes as superseded
  drafts; 0305-0310 emptied with needs_verification (0307 flipped
  False to True). Element pages render an honest placeholder for empty
  definitions. No text invented, nothing silently dropped.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.40.0] - 2026-09-08

- Encyclopedia round 37 (synonyms batch 2): canonical full-form synonyms
  completed for 41 more records (upstream activating sequence,
  rho-independent terminator, trp attenuator, Kozak consensus, branchpoint,
  alpha satellite, SINE/LINE/LTR forms, terminal inverted repeat, MITE,
  rolling-circle transposon, integron attachment sites, RSS, switch
  region, SV40/CMV forms, AAV, colicin E1, toggle switch, hammerhead
  insulator, CRP/Fur/Lrp/H-NS/Fis/IHF forms, spliced leader, m6A, ADAR,
  tmRNA, 7SK, CRISPR locus, replication terminus, cistrons, YY1, LANA,
  MTERF, plastid repeats, APOBEC), displayed as aka lines.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.39.0] - 2026-09-08

- Audit rounds 31-35: empty-field census (0 missing definitions,
  mechanisms, or references; 206 motif-less records render an honest
  placeholder via MotifViewer); motif reverse-complement math re-verified
  (TATAWAAR to YTTWTATA); JSON-LD block audited; share-link restore order
  confirmed; final em dash removed from touched components.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.38.0] - 2026-09-08

- Fact correction round: the documented safety-flag vocabulary
  (mobilization, packaging, toxin_locus, AMR, virulence, BGC) appears on
  zero records. Observed vocabulary is CRISPR_use_only, clinical_only,
  annotation_only (17 records). Corrected in `docs/safety.md`,
  `data/simulation_rules.json` SAFE.01, and the about page. No record
  data altered.
- Disclosed, not silently fixed: 11 of the 17 flagged records sit at L1
  while policy asks second-curator review before confidence above L2 (no
  review log found); and the engine matches safety patterns by part
  type/name rather than reading the flags array. Both queued for curator
  decision in Phase 14. Engine behavior unchanged.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.37.0] - 2026-09-08

- Encyclopedia rounds 28-29 (tool audits): motif scan math re-verified
  (reverse-strand coordinates, IUPAC sets, caps) with no defects found;
  simulator picker now labels fallback parts honestly ("neutral filler: no
  simulator type for this record") instead of a bare type name.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.36.0] - 2026-09-08

- Encyclopedia round 27 (search audit): abbreviations added to the public
  search index and to both client-side haystacks (home + /search), so short
  forms like HSE or TATA are findable; fixed live-filter rows that still
  rendered em-dash placeholders; search syntax note reworded.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.35.0] - 2026-09-08

- Encyclopedia rounds 25-26 (site-wide consistency audit): last stale
  "taxonomy domains" wording fixed on /downloads; every "when checked"
  claim on /rules re-verified against the engine (all 15 accurate,
  including preset examples); final em dash removed from touched sources.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.34.0] - 2026-09-08

- Encyclopedia round 24 (synonyms batch 1): full-form synonyms completed
  for 59 records where the expansion is textbook-certain (Hogness box,
  upstream/downstream TFIIB recognition elements, UTRs, internal ribosome
  entry site, poly(A) signal, miRNA/lncRNA/snoRNA/snRNA/tRNA/rRNA forms,
  PAM, ARS, loxP/FRT forms, DNase I sites, CCCTC-binding factor,
  mitochondrial promoter/origin forms, PEP/NEP forms, BBa_J23119,
  fluorescent proteins, TEV, UMI, spCas9, resistance forms, TSS, NMD,
  eRNAs, LD/SV/CNV, HAR, NUMT/NUPT, epitope and affinity tags, lacZ/lux,
  P5/P7 adapters, inducer promoters, GWAS/eQTL, G4, TAD, uORFs,
  CRISPRi/CRISPRa, prime-editor parts, TXTL), displayed as aka lines.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.33.0] - 2026-09-08

- Glossary grown from 20 to 265 dictionary-standard terms covering nearly
  every abbreviation now displayed on element pages (promoter elements,
  splice signals, response elements, repeats, repair pathways, chromatin
  marks, viral/plasmid parts, synthetic parts, reporters and tags).
  Ambiguous or invented expansions refused: parABS/parMRC dropped, USE
  dropped, HA qualified by context. Fixed three unquoted hyphenated keys
  that broke the web build (caught by the build, now green).
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.32.0] - 2026-09-08

- Encyclopedia round 22 (category U holding area, second batch): canonical
  abbreviations completed for 34 more records (BSJ, TPE, ori, AAV/ITR, Chi,
  HA, CTn, STR, TNR, IR/DR, H-DNA, CUB, PRF, dORF, RI, uORF, eRNA, SE, ASE,
  EVE, gBGC, TR, RBS, IRA/IRB, D-loop, RNAT, BGC, G4, DHS, TSS, TAD),
  displayed on element pages. Remaining U records are protein-named or
  purely descriptive contexts, left empty per facts-only policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.31.0] - 2026-09-08

- Encyclopedia round 21 (category U holding area, first batch): canonical
  abbreviations completed for 67 records whose names carry the standard
  short form (DCE, XCPE1, TSS, USE, PROMPT, CITE, IRE, SECIS, piRNA,
  siRNA, circRNA, HDV, T-box, dso/sso, D-loop, oriLyt, rox/vox, RMCE, HDR,
  MMR/BER/NER, NHEJ, SVA, ICE, Tc1/mariner, hAT, MULE, piggyBac, SB, Mos1,
  i-motif, PYLIS, uORF, NMD, CRM, LAD, NAD, NFR, LD, SV, CNV, VNTR, LTR,
  EBL/EHBV, ERV, HAR, CTCF, gag/pol, parS/par, inc, cop, NUMT/NUPT,
  FLAG/HA/Myc, His/GST/MBP, lacZ/lux, P5/P7, AAVS1/ROSA26, pLac/pTet/pBAD,
  BioBrick, GWAS/eQTL, eRNA), displayed on element pages. Protein-named and
  purely descriptive contexts left empty per facts-only policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.30.0] - 2026-09-08

- Encyclopedia rounds 19-20 (categories R organelle DNA and S synthetic
  parts): canonical abbreviations completed for 29 records (HSP/LSP,
  OH/OL, PEP/NEP, G4, psbA, J23119, tac/trc, B0034/RBS, B0015, GFP/mCherry,
  P2A/T2A/2A, ssrA/AID, TEV, GS, UMI, i5/i7, MCS, HA, LP, U6/gRNA, spCas9,
  RiboJ, minP, kanR/ampR, CRISPRi/sgRNA, CRISPRa/sgRNA, BE, PBS/RTT,
  TXTL/UTR), displayed on element pages. Group introns, twintron, TFAM,
  ycf, barcodes, switches, gates, latches, arrays, and monitors have no
  element-level short form, left empty per facts-only policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.29.0] - 2026-09-08

- Encyclopedia rounds 17-18 (categories P faded copies and Q
  virus/plasmid): canonical abbreviations completed for 14 Q records
  (SV40/CMV, AAV/ITR, LTR, PBS, PPT, psi, RRE, cos/pac, ori/ColE1/pSC101,
  oriT, TA, cI/cro, cer, parABS/parMRC, eex), displayed on element pages.
  All 3 P records plus prophage, subgenomic promoter, and frameshift
  pseudoknot have no element-level short form, left empty per facts-only
  policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.28.0] - 2026-09-08

- Encyclopedia rounds 15-16 (categories N neighborhood and O evolution):
  canonical abbreviations completed for 8 N records (TAD, CNE, UCE, BGC,
  GI/PAI, NAHR, NHEJ, ecDNA), displayed on element pages. Operon, stripe
  anchors, barriers, compartments, chromothripsis, and all 5 O records
  (protein-named domesticated elements) have no element-level short form,
  left empty per facts-only policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.27.0] - 2026-09-08

- Encyclopedia rounds 13-14 (categories M packaging/access and A protein
  recipes): canonical abbreviations completed for 11 records (CGI/CpG,
  ICR, XIC/Xist/Tsix, DHS, CTCF/CBS, LAD, PRE, STITCH, H2A.Z/H3.3, uORF),
  displayed on element pages. Positioning sequences, barriers, and
  protein-named sites left empty per facts-only policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.26.0] - 2026-09-08

- Encyclopedia rounds 11-12 (categories K jumping genes and L repeats):
  canonical abbreviations completed for 21 records (SINE/Alu, LINE-1/L1,
  LTR/ERV, TIR, MITE, IS, TSD, attI/attC, gag/pol/PBS/PPT, ORF1/ORF2,
  A/B box, alpha-satellite, VNTR, STR/SSR, SD, CAG/CGG/GAA/CTG/G4C2),
  displayed on element pages. Helitron, homing target, and Helitron
  terminus have no shorter standard form, left empty per facts-only policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.25.0] - 2026-09-08

- Encyclopedia rounds 9-10 (categories I rearranging marks and J
  damage/repair): canonical abbreviations completed for 12 records (PAM,
  loxP, FRT, RSS, S region, Chi, NAHR, MMEJ, G4, Z-DNA, ICL, TCR/TC-NER),
  displayed on element pages. Protein-named contexts (PRDM9, Spo11, APOBEC)
  and descriptive-only records left empty per facts-only policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.24.0] - 2026-09-08

- Encyclopedia rounds 7-8 (categories G landmarks and H replication):
  canonical abbreviations completed for 8 records (CEN/CDE, oriC/ori,
  ARS/ACS, RFB, ter, R-loop, TTR), displayed on element pages. Telomere
  array, subtelomere, timing domains, and dormant origins have no standard
  short form, left empty per facts-only policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.23.0] - 2026-09-08

- Encyclopedia round 6 (category F RNA genes): canonical abbreviations
  completed for 12 records (miRNA, lncRNA, snoRNA/C/D/H/ACA, snRNA, tRNA,
  rRNA/45S/5S, CRISPR, tmRNA/ssrA, 6S, sRNA, tracrRNA, 7SK), displayed on
  element pages. Ribozyme, CRISPR leader, and repeat-spacer have no standard
  short form, left empty per facts-only policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.22.0] - 2026-09-08

- Encyclopedia round 5 (category E translation signals): canonical
  abbreviations completed for 5 records (SD/RBS, 5'UTR, 3'UTR, IRES, ARE),
  displayed on element pages. Kozak has no standard abbreviation, left empty
  per facts-only policy.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.21.0] - 2026-09-08

- Encyclopedia round 4 (category D splicing signals): canonical
  abbreviations completed for all 11 records (5'SS/SD, 3'SS/SA, BPS, PPT,
  ESE, ESS, ISE/ISS, AT-AC, SL, m6A, ECS), displayed on element pages.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.20.0] - 2026-09-08

- Encyclopedia round 3 (category B big switches): canonical abbreviations
  completed for 12 records (LCR, MAR, SAR, HRE, HSE, MRE, ARE, lacO, tetO,
  UAS, SOS, CAP), displayed on element pages. Names, motifs, and references
  untouched.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.19.0] - 2026-09-08

- Encyclopedia round 2 (category C core promoters): canonical
  abbreviations completed for 10 records (TATA, BREu, BREd, Inr, DPE, MTE,
  CGI, rut, PAS, DSE) and now displayed on element pages ("abbreviated"
  line). No names, motifs, or references altered.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.18.0] - 2026-09-08

- Encyclopedia round 1: acronym first-use sweep over all 470 records
  (definition and mechanism fields only, 35 records improved, e.g. Sequence
  Ontology (SO), preinitiation complex (PIC), transcription factor II D
  (TFIID) expansions); names, motifs, references, and ontology terms
  untouched. Validators green.
- Removed the Record JSON hyperlink row from every element-page infobox:
  reading pages no longer link text into raw JSON (files remain available
  under /downloads, which is the file cabinet).
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.17.0] - 2026-09-08

- Terminology: user-facing "taxonomy domains" renamed to "classification
  domains" (A-U are GENESIS's own filing scheme, not biological taxonomy;
  file and key names unchanged). Home hero, stats, and categories page
  updated and verified in the built output.
- Spot verification pass: GENELEM:0001 (TATA box) core facts re-checked
  against current literature (metazoan consensus TATAWAAR, position about
  25-31 bp upstream of the transcription start site, TBP as the TFIID
  subunit that binds it, RNA polymerase II preinitiation complex
  positioning). Record stands as written; no correction needed.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.16.0] - 2026-09-08

- Bug-fix and polish pass over the web UI, all proven with executed checks:
  removed the hide-menu button and its script/styles; removed the misplaced
  end-of-page tree (header mark and home hero tree stay); table-of-contents
  links now open their collapsed sections on element pages; remaining em
  dashes cleared from all touched web sources.
- Engine: clean constructs now log a SAFE.01 info line, so the rule log
  always shows all 15 rules (verdicts unchanged). 29-case node regression
  check green: 17 verdict cases, 6 metric spot checks, tandem-T 0.98,
  repression rises with R, closed chromatin scales expression to 0.05,
  15/15 rule coverage.
- Docs: README web section rewritten for the 3-step simulator, glossary,
  pagination, and 500 pages; AGENTS.md gains a continuation handover
  section; plan gains Phase 14 next steps.
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages.

## [0.15.0] - 2026-09-08

- Readability and plain-language overhaul (no data invented, engine untouched):
  web theme moves to a calm high-contrast cream/terracotta palette with wider
  measure and dotted-underline abbreviations; sidebar gains a hide/show toggle
  (remembered per browser); home search table paginated to 25 rows per page
  with server-rendered prev/next links.
- Acronym best practice: full term on first use with acronym in parentheses,
  acronym alone after (e.g. TATA-box binding protein (TBP), transcription
  start site (TSS), RNA polymerase II (RNAP II), preinitiation complex (PIC)
  on GENELEM:0001 in `data/elements.json` + `docs/wiki/TATA_box.md`); new
  `/glossary` page; `<abbr>` hover expansions site-wide. Rule recorded in
  AGENTS.md together with the no-em-dash rule (U+2014 banned from data, docs,
  web, wiki, logs).
- Element pages: raw JSON dumps removed (database links, simulation params,
  and combination notes now render as readable lists, details where long);
  cite-this-page box moved to the bottom beside References; genomic-context
  and related-records sections collapse into expandable elements; category
  pages gain plain-word guides (B big switches vs C start/stop print, T
  simulator-only helpers with 0 records, U holding area with 244 records).
- Simulator rewritten for undergraduate level in 3 steps (choose, run, read
  the result) with advanced settings, map/sequences, sweep, trace, and
  save/export inside expandable elements; every preset blurb, metric label,
  and verdict reworded in plain words and checked against `sim-engine.js`
  and `data/simulation_rules.json` (one wording fix: insulator-blocked
  enhancer factor reads 1, no boost); rule log now orders needs-fix and
  check lines first; new plain-words part-by-part breakdown of the construct.
- Version plumbing fix: `scripts/build_registry.py` hardcoded `_meta`
  version 0.2.0, so cite boxes read v0.2.0; now writes the release version
  (0.15.0). Home card corrected from 9 to 10 presets (dual-TU made 10).
- Validators green (470/0, 15/0, wiki 540/0, tree 0 errors); web build
  500 pages including new /glossary.

## [0.14.0] - 2026-09-07

- Flagship in-silico synthesis workbench (`/simulate`, 6 steps): library part
  picker over all 470 records (subcategory-inferred types + documented default
  params); per-part user-sequence paste → assembly length/GC, bp-accurate SVG
  map with offsets, FASTA export (spacer `[Nbp]` = N-padding; unsequenced
  parts listed, never invented); 21-point dose–response sweep over contact
  (ENH.01) or repressor R (OP.01) with rejection markers; illustrative seeded
  expression trace around the STOCH.01 steady state; browser-local saved
  designs; export bundle (design JSON, validation report MD, metrics CSV,
  assembly FASTA, map SVG). New `dual-TU` preset (10 total). Engine untouched
  (v0.12.0): 9/9 regression cases pass + sweep monotonicity verified.
- New `docs/simulation_framework.md` §21 documents the workbench contract,
  including what is schematic vs specified. Validators green (470/0, 15/0);
  web build 499 pages.

## [0.13.0] - 2026-09-07

- NCBI-grade discovery layer: unified header search with database selector
  (All/Elements/Rules) across all pages; new `/search` advanced page (AND
  token query over IDs, names, synonyms, motifs, ontology, interactors, refs;
  facets for category/confidence/evidence/origin/safety/verification; live
  client-side re-query + no-JS server render); new `/tools` page (degenerate
  IUPAC motif scan over all curated motifs, both strands, plus revcomp/GC
  utils — honestly scoped as consensus scan, not genome BLAST); new
  `/downloads` page (bulk JSON, per-record JSON API, export.py formats);
  new `/stats` dashboard (curation progress, per-category bars, confidence
  mix, top evidence tags).
- Element pages: cite-this-page box (copyable, absolute URL at copy time),
  related records (same subclass, shared interactors, same category —
  build-time cross-links only), record-JSON download, schema.org Dataset
  JSON-LD. Home gains an Explore-the-databases card grid.
- Sync now ships an enriched public search index, 470 per-record JSON files
  (`/data/records/GENELEM_xxxx.json`), evidence-tag stats + IUPAC motif
  count in meta, and robots.txt. Build: 499 static pages. Validators green
  (470/0, 15/0). No data invented: motif scan covers only curated IUPAC
  motifs; FASTA emptiness still documented as uncurated.

## [0.12.0] - 2026-09-07

- Web UI rebuild (intuitive + informative + designed): new home dashboard
  (live stats, 3-step how-to, 21 category cards, instant search with category/
  confidence/needs-verification filters), redesigned element pages (function,
  sequence/motif viewer with reverse complement, constraints, evidence,
  ontology, simulation, per-page References with Europe PMC/JASPAR/OLS links),
  category pages (subclass vocabulary + representative verified citations),
  new `/rules` reference (all 15 rules with formulas, basis refs, try-it presets).
- Simulator workbench now functional: client-side `sim-engine.js` implements
  all 15 machine rules (TU/ENH/OP/TERM/SPLICE/ORI/REC/Tn/CRISPR/CHROM/3D/STOCH/
  MUT/BURDEN/SAFE) with verdicts (VALID / VALID_WITH_WARNINGS / REJECTED /
  BLOCKED_SAFETY), metrics table (k_tx, enhancer factor, repression fold,
  termination, mRNA/noise, burden), construct visualization, 9 presets,
  share-links (`?c=`), and `?add=GENELEM_xxxx` from element pages. Verified:
  8 scripted cases (TU reject, insulator block, splice order, CRISPR PAM,
  dual origin, lone loxP, viral safety block) all behave per spec.
- Registry carries full record surface (references, motif, relevance,
  phenotypes, constraints, simulation enablement); `sync-data.mjs` ships
  taxonomy/rules/meta + public search index. Removed dead `nav.js`/`sim.js`
  prototype. Build: 495 static pages. Validators green (470/0, 15/0).

## [0.11.0] - 2026-09-07

- Verification sweep: 27 nv records cleared (all PMID-verified + wetlab tags);
  47 nv remain, all correctly flagged (L4-L6 provisional, simulation-only, or
  unfindable citations). 223/470 records now carry PMID citations.
- ~85 new PMID citations verified against Europe PMC (batches D-J): chromatin
  (Rao, Guelen, Bernstein, Sandoval, Tukiainen, Thanos, Weirauch, HapMap),
  recombinase (Broach, Sternberg, Sauer/McDermott, Karimova, Schatz, Chaudhuri,
  Golic, Branda, Jasin), methods (Gibson x2, Lutz, Motta-Mena, Kortmann, Spiro,
  Friedrich, antiSMASH, ENCODE, Thurman), operon/regulation (Jacob/Monod,
  Battesti, Salgado, Partridge, Lawrence, Grindley), forensic/imprinting/CNV
  (Walker, Butler, Gehring, Barlow, Mouse Consortium, Iafrate, Duret),
  plasmid/plastid (Livny, Nordstrom, Zoschke, Wicke, Ivics), CRM/HDR/gene-desert
  (Levine, Nobrega, McDaniell), splicing/translation (Black, Dunn, Kutach, Cech,
  Presnyak, Hinnebusch-corrected).
- 10 journal/year misattributions corrected; 4 wrong-record citations fixed
  (Vika, Dre-rox, RMCE/HDR, McDaniell PMID); ~30 false "(verified)" stamps
  demoted to "citation needs verification" (textbooks, protocols, databases,
  grey literature, unfindable reviews).
- Known issue (pre-existing, untouched): name/definition rotation GENELEM:0305-0315.

## [0.10.0] - 2026-09-06

- Maximum-rigor citation pass: ~95 citation parts checked against Europe PMC by
  5 lanes. ~70 VERIFIED with PMID recorded; 13 WRONG journal attributions
  corrected (Lilley→PNAS, Lopez→J Mol Evol, Hazkani-Covo→PLoS Genet,
  Ceccaldi→Nat Rev Mol Cell Biol, Pope→Nature, Hentze→Science,
  Proudfoot→Genes Dev, Lambowitz→CSH Perspect, Dhir→FEBS J 2010,
  Kurosaki→J Cell Sci, Cotney→Cell, Sorek→RNA, Zhang→Balakirev/Ayala);
  8 NOT_FOUND demoted to `citation needs verification` (incl. Prabhakar 2006 dropped).
- Simulation rules: `basis_refs` (PMID) added to CHROM.01, 3D.01, SPLICE.01;
  no formula changes (corrections were attribution-only).
- AGENTS.md rigor standard, README citation note, full ledger in `docs/sources.md`.

## [0.9.0] - 2026-09-06

- Verification sweep: 256 needs_verification records researched via 9 researcher
  lanes (199 + 33 + 30 records, all applied). Confidence now L1:240 L2:155 L3:39
  L4:22 L5:7 L6:7; flagged remainder is by-design (prediction/disputed/orphan/
  simulation-only classes). 20 additional primary refs sourced (MAR, Z-DNA,
  cruciform, R-loop, NUMT/NUPT, HAR, sweeps, ICL, TTR, WAPL, stripes,
  compartments, relics, XCPE1, signal enhancers, TF clusters).
  Full citation ledger in `docs/sources.md`.

## [0.8.0] - 2026-09-06

- Renamed `DNA_Element_Wiki/` to `wiki/`; updated all refs (scripts, docs, README).
- New Astro web UI (`web/`): Wikipedia-style white-theme library browser
  (search, category pages, 470 element pages) + client-side simulation prototype
  (`/simulate`: TU.01 structural check, chromatin access factors, enhancer/operator
  backbone). Build: `cd web && npm install && npm run build` → `dist-web/` (494 pages).
  Fixes: JSON imported from `src/data` (not `public/`), `{bp}` braces avoided in
  `.astro` markup, `is:inline` scripts.

## [0.7.0] - 2026-09-06

- Fact audit: verified 8 JASPAR/SO citations via API (MA0108=TBP, MA0139=CTCF,
  MA0150=NFE2L2, MA0259=ARNT::HIF1A, SO:0000174, SO:0000057). Corrected 2 overclaims:
  MA0114=HNF4A (was generic HRE), MA0771=HSF4 (was HSF1-specific).
- Curated per-record mechanism/interactions/organisms for 15 top records; expanded
  26 definitions to 2-3 sentences. Generator now uses per-record mechanism over
  domain fallback. New `docs/sources.md` citation tiers. AGENTS.md fact rules.
- Simulation rules unchanged (no basis change from corrections).

## [0.6.0] - 2026-09-06

- Task 11 update system: `docs/update_system.md` (architecture, sources, loops,
  auditor, versioning, triggers), `scripts/discovery_agent.py` (dry-run scaffold,
  human-gated), `scripts/approve_commit.py`, `schema/proposed_commit.schema.json`,
  `examples/proposed_commit.example.json`, `data/update_policy.json`.
  Staging dir `data/staging/` git-ignored; live network off by default.

## [0.5.0] - 2026-09-06

- New `wiki/` tree (00–08) built by `scripts/build_wiki_tree.py`,
  checked by `scripts/check_tree.py`: 541 subclass pages mirrored under
  02_Elements/wiki_export + 08_Export/wiki_export, 16 hub pages, 14 taxonomy
  pages, 12 database pages, split simulation docs, materialized exports
  (elements.json/csv, simulation_rules.yaml, ontology.owl stub, graph.neo4j stub).

## [0.4.0] - 2026-09-06

- Gap-fill audit across 20 areas: +80 records (470 total), taxonomy v0.4.0.
- New: bacterial sigma70/54, FNR/CRP, LexA, Fur, discriminator, CAP, Lrp, H-NS, Fis/IHF;
  archaeal TFB/TBP boxes; minor spliceosome, trans-splicing, m6A/ADAR contexts;
  tmRNA, 6S, sRNA, tracrRNA, 7SK; timing domains/TTR/dormant origins; Spo11, NAHR pair,
  MMEJ cluster; ICL/TCR/APOBEC/kataegis; TE subcomponents; 5 disease expansions;
  methylation barriers, variant deposition, WAPL sites; stripe/barrier/compartment;
  SV contexts (NAHR/NHEJ/chromothripsis/ecDNA); 5 domestication exemplars;
  phage switch, cer, parABS, eex, viral subgenomic/frameshift; TFAM, mt-G4, ycf, psbA;
  inverter latch, state machine, CRISPRi/a units, base/prime windows, TXTL UTR, burden monitor;
  disputed TAD/dual-coding/overlap + dark-matter DNA.
- Wiki 540 pages, all validators green.

## [0.3.0] - 2026-09-06

- Simulation framework: `docs/simulation_framework.md` (20 rule sections),
  `data/simulation_rules.json` (15 machine rules), rule schema, engine pseudocode.
- Grammar bumped to v0.3.0 (silencer, polyA, gRNA_unit; pair/PAM validity constraints).

## [0.2.0] - 2026-09-06

- 446 wiki pages (`docs/wiki/`) with 12-section template; `check_wiki.py` passes.
- GenBank/SBOL mapping docs (draft); `export.py` gains genbank/sbol/fasta/sqlite formats.
- FASTA export empty (no `example_sequences` curated yet) — expected.

## [0.1.0] - 2026-09-06

- Master taxonomy A–U (`data/taxonomy.yaml`).
- Element schema v0.1.0 (`schema/element.schema.json`, 57-field coverage).
- 390 inventory records (`data/elements.json`: 150 curated + 240 candidate L6).
- Relationship vocabulary (38 predicates), evidence framework (L1–L6, 30 tags).
- Combinatorial rules + EBNF simulation grammar.
- Wiki structure, exports map, safety policy.
- `validate.py` + `export.py` (stdlib only).
