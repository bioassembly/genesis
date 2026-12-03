# GENESIS scientific curation rubric

This document defines how GENESIS classifies records, verifies bibliographic metadata, assesses scientific claims, maps external ontologies and databases, and separates automated checks from human scientific review.

Automated validators (`scripts/validate.py`) enforce schema structure, metadata consistency, and safety boundaries. They do **not** prove scientific correctness or independent replication.

## 1. Record-kind classification and precedence rules

GENESIS keeps all stable record identifiers (`GENELEM:xxxx`) and all 20 biological domains (`A` to `S` and `U`). Each record also carries two orthogonal classification fields:

- `natural_vs_synthetic`: origin (`natural`, `synthetic`, or `natural_and_synthetic`). Origin is kept separate from `record_kind` so engineered parts (such as synthetic promoters or peptide linkers) do not collide with structural or functional types.
- `record_kind`: structural and conceptual type, chosen from six mutually exclusive classes plus `unclassified`.
- `epistemic_status`: scientific consensus state (`established`, `candidate`, `disputed`, `unreviewed`), kept strictly separate from biological type.

### Supported `record_kind` values

| Value | Inclusion criteria | Representative examples |
|---|---|---|
| `sequence_motif` | Discrete short nucleic acid or peptide recognition, binding, cleavage, or signal motif typically specified by a short consensus or recognition sequence (usually under ~50 base pairs, nucleotides, or residues). | TATA box, Initiator, Shine-Dalgarno sequence, Kozak sequence, splice donor GT, polyadenylation signal AAUAAA, CTCF binding site, loxP site. |
| `regulatory_element` | Discrete cis-acting DNA or RNA regulatory element that is composite, modular, or RNA-structure-defined rather than reducible to a single short consensus motif. | Enhancer, silencer, insulator, intrinsic terminator (hairpin plus poly-U tract), internal ribosome entry site (IRES), composite bacterial operator or synthetic promoter cassette. |
| `functional_region` | Larger chromosomal, structural, replication, epigenomic, or evolutionary genomic interval defined by region-level properties rather than a discrete transcriptional or translational switch. | Origin of replication (`oriC`), telomere repeat array, CpG island, topologically associating domain (TAD) boundary, ultraconserved element (UCE). |
| `coding_or_rna_unit` | Transcribed functional RNA locus, translated coding or peptide unit, or multi-component transcribed array or operon. | Upstream open reading frame (uORF), clustered regularly interspaced short palindromic repeats (CRISPR) array, non-coding RNA gene, synthetic peptide linker coding unit. |
| `mobile_or_repetitive_element` | Transposable element, retroelement, integration unit, or dispersed or tandem repeat family defined primarily by mobility or repeat-family homology. | Short interspersed nuclear element (SINE) Alu, LINE-1, insertion sequence, long terminal repeat retrotransposon. |
| `genomic_context` | Broader sequence composition, assay-defined signal class, annotation disagreement, or chromosomal phenomenon rather than a single discrete functional part. | Orphan DNase hypersensitive site, unknown conserved block, conflicting annotation locus, mitochondrial G-quadruplex context, candidate genome-wide association study (GWAS) expression quantitative trait locus (eQTL). |
| `unclassified` | Default for records that have not yet been audited or where conceptual classification remains genuinely ambiguous. Never bulk-guess classifications. | Unaudited records or boundary cases awaiting curator review. |

### Deterministic precedence rules (resolving conceptual overlap)

Because a short sequence motif can also function in cis-regulation, apply these rules in strict order:

1. **Context over entity:** If the entry describes an assay-defined signal class, annotation disagreement, chromosomal neighborhood, or broader phenomenon rather than a discrete physical part, assign `genomic_context`.
2. **Mobility or repeat family:** If the entry is defined primarily as a mobile genetic element or repeat family, assign `mobile_or_repetitive_element`.
3. **Transcribed or translated unit:** If the entry is defined as a transcribed RNA locus, coding unit, or multi-component array, assign `coding_or_rna_unit`.
4. **Short sequence motif over composite regulatory element:** If the entry is defined primarily by a single short recognition or signal sequence motif (typically under ~50 base pairs or nucleotides), assign `sequence_motif` (its regulatory role is captured by `category` and `biological_role`). Otherwise, if it is a discrete cis-acting DNA or RNA regulatory element (composite, modular, or RNA-structure-defined), assign `regulatory_element`.
5. **Regional interval:** If the entry is a larger chromosomal, structural, replication, epigenomic, or conserved interval, assign `functional_region`.
6. **Ambiguity fallback:** If classification remains genuinely uncertain after review, assign `unclassified` and document the ambiguity in `verification.claim_assessment_note` or `verification.limitations`.

## 2. Scientific verification dimensions

Every migrated record distinguishes six dimensions explicitly:

1. **Biological evidence tier (`confidence`, `experimental_evidence`):** Assigned from `L1` to `L6` using the controlled evidence vocabulary in `data/evidence_levels.json`. Multiple evidence tags are a structural prerequisite for `L1`, not automatic proof of independent experimental replication; curators must verify that cited studies actually provide independent experimental support.
2. **Citation metadata verification (`sources[]`, `verification.citation_metadata`):**
   - Each entry in `sources[]` declares `kind`: `primary_research`, `review`, `specification`, or `database_record`, plus `role` (`supports_definition`, `supports_motif`, `supports_mechanism`, `supports_evidence_tier`, `supports_dispute`, `background_context`), `metadata_checked` (ISO date), and `checked_against` (such as `Europe PMC`, `Crossref`, or `iGEM Registry`).
   - `citation_metadata: "verified"` requires **every** entry in `sources[]` to carry a verified date and registry, and at least one verified `primary_research`, `review`, or `specification` source. A database record or ontology term alone cannot satisfy literature verification.
   - `citation_metadata: "partial"` indicates some entries in `sources[]` are metadata-checked while others remain unchecked or incomplete.
3. **Scientific claim assessment (`verification.claim_assessment`, `claim_assessment_scope`, `source_access`, `claim_assessment_note`, `limitations`):**
   - Separates bibliographic existence checks from actual evaluation of biological text.
   - `claim_assessment` distinguishes `unassessed`, `ai_assisted`, and `curator_reviewed` (human curator assessment).
   - `source_access` records honestly what text was actually inspected: `none`, `metadata_only`, `abstract_only`, `full_text_and_abstract`, or `full_text`.
   - `limitations` records taxonomic boundaries, minority-class exceptions, conflicting evidence, or incomplete verification attempts.
4. **Independent expert review (`verification.expert_review`, `expert_reviewer`, `expert_review_date`):**
   - Values: `none`, `pending`, `reviewed`.
   - `reviewed` requires a real, identifiable human domain expert and ISO date. Automated or AI-assisted workflows must leave `expert_review: "none"` (or `"pending"`) and empty reviewer fields. Never fabricate reviewer identities or approvals.
5. **External ontology and database mapping (`xrefs[]`, `verification.xref_mapping`):**
   - Each mapping records `db`, `id`, `label`, `relation`, `verified_date`, and `checked_against` (such as `EBI OLS4`, `JASPAR API`, `Dfam API`, `Rfam API`).
   - Mapping `relation` follows Simple Knowledge Organization System (SKOS) directionality from **GENESIS record to external term**:
     - `exact`: the external term matches the GENESIS concept at the same granularity.
     - `broad`: the external term is **broader** (more general) than the GENESIS record (for example, `GENELEM:0020` lac operator -> `broad` `SO:0000057` `operator`).
     - `narrow`: the external term is **narrower** (more specific) than the GENESIS record (for example, `GENELEM:0064` SINE Alu -> `narrow` `Dfam:DF000000002` `AluY`).
     - `related`: the external term is associatively linked rather than a strict subtype or supertype (for example, a transcription factor binding matrix such as `JASPAR:MA0108.3` linked to the TATA box).
   - Use `xref_mapping: "not_applicable"` with empty `xrefs: []` and a check date when live registry searches confirm no appropriate external term exists.
6. **Public safety classification (`safety_flags`, `schema/public_policy.json`):**
   - Safety-flagged records remain strictly annotation-only across `data/elements.json` and every derived artifact, enforced via the shared fail-closed allowlist in `schema/public_policy.json`.

## 3. Conservative `needs_verification` semantics

GENESIS preserves the legacy boolean `needs_verification` for backward compatibility, with conservative semantics on migrated records (records carrying a `verification` block):

- `needs_verification` remains `true` whenever substantive human scientific review is still outstanding, including **all** AI-assisted records (`claim_assessment: "ai_assisted"`, `expert_review: "none"`).
- Clearing `needs_verification` to `false` on a migrated record requires:
  1. `verification.citation_metadata == "verified"`,
  2. human assessment (`claim_assessment == "curator_reviewed"` or `expert_review == "reviewed"`),
  3. `confidence != "L6"`, and
  4. no `safety_flags`.
- Use the structured `verification` fields (`citation_metadata`, `claim_assessment`, `xref_mapping`, `expert_review`) to communicate partial progress transparently rather than clearing `needs_verification` prematurely.

## 4. Authoritative structured fields and deterministic legacy projection

On migrated records in `data/elements.json`, `sources[]` and `xrefs[]` are the single authoritative fields. Legacy `references`, `ontology_terms`, and `databases` are omitted from migrated source records to prevent drift and are derived deterministically in `scripts/catalog.py` (`public_projection`) and `web/scripts/sync-data.mjs` (`project`) for the website, JSON API, CSV, SQLite, and Markdown outputs.

## 5. Seven-point pilot curation checklist

Before finalizing a curated non-sensitive record:

1. **Safety check:** Confirm the record has no biosecurity, pathogen, toxin, immune-evasion, or biological-design sensitivity.
2. **Classification check:** Assign `record_kind` using the precedence rules (or `unclassified` if genuinely ambiguous) and assign `epistemic_status`.
3. **Definition and scope check:** Verify the definition is accurate, non-circular, and avoids false universal claims across lineages.
4. **Motif and length check:** Verify any International Union of Pure and Applied Chemistry (IUPAC) motif against cited sources, distinguish motif length from typical element length, and leave `motif` empty when no consensus sequence applies.
5. **Live bibliographic check:** Verify every entry in `sources[]` against Europe PMC, Crossref, or an authoritative registry; record `kind`, `role`, `metadata_checked`, `checked_against`, and honest `source_access`.
6. **Evidence tier check:** Confirm whether cited sources actually justify the assigned `confidence` tier and `experimental_evidence` tags; downgrade over-claimed tiers and keep `L6` when evidence is insufficient.
7. **Live cross-reference and limitations check:** Verify applicable `xrefs[]` with exact SKOS-aligned `relation`, record at least one concrete biological caveat or unresolved uncertainty in `verification.limitations`, and document unsuccessful checks honestly rather than forcing completion.

## 6. Structured claim proposal and verification workflow

Both artificial intelligence (AI) agents and human curators can submit structured additions, updates, scientific disputes, or review sign-offs using the versioned JavaScript Object Notation (JSON) envelope defined in `schema/claim_proposal.schema.json` (`schema_version: "1.0.0"`).

### Proposal envelope essentials

Each proposal declares:
- `claim_type`: `new_element`, `update_record`, `dispute_record`, or `annotation_review`.
- `claimant`: claimant identifier, display name, and `mode` (`agent_assisted` or `human`), plus optional affiliation or model metadata.
- `target_id` (for existing `GENELEM:xxxx` records) with `proposed_changes` (partial patch) or `proposed_element` (full record for `new_element` or full replacement), plus optional top-level `sources`, `xrefs`, `verification`, `limitations`, and `dispute` fields.

### Deterministic verification and anti-fabrication gates

Run the standard-library Command-Line Interface (CLI) `scripts/verify_claims.py` before accepting any proposal or curation batch:

```bash
python3 scripts/verify_claims.py proposal.json
python3 scripts/verify_claims.py --catalog --migrated-only
```

Deterministic mode makes zero network calls (safe for Continuous Integration (CI)) and produces a structured JSON verification report covering:
1. **Schema compliance:** validates the proposal envelope against `schema/claim_proposal.schema.json` and the materialized candidate record against `schema/element.schema.json` and `schema/public_record.schema.json`.
2. **Fail-closed safety boundary:** runs `catalog.flagged_boundary_errors`, blocks removal of existing `safety_flags`, rejects withheld fields or restricted content patterns in proposal prose on flagged records, and always renders `candidate_public_preview` through `catalog.public_projection`.
3. **Rubric and verification consistency:** enforces taxonomy placement, `catalog.evidence_review_reasons`, `catalog.verification_errors`, epistemic compatibility (disputed claims cannot claim `L1`; `L5` cannot claim `established`), canonical PubMed Identifier (PMID), PubMed Central Identifier (PMCID), Digital Object Identifier (DOI), Sequence Ontology (SO), JASPAR, Dfam, and Rfam identifier syntax, real calendar dates, and typography rules.
4. **Anti-fabrication enforcement:** rejects `agent_assisted` proposals that self-approve `expert_review: "reviewed"`, set `claim_assessment: "curator_reviewed"`, or clear `needs_verification: false`, and rejects automated or placeholder identities in human reviewer fields.
5. **Review-risk classification:** assigns each proposal a human-oversight tier: `P0` (`critical`) for any safety-flagged record, `P1` (`high`) for anti-fabrication failures, live mismatches, schema errors, disputes, new element classes, or `L1` promotions, `P2` (`medium`) for clean `agent_assisted` or `needs_verification: true` updates, and `P3` (`low`) for clean human-verified updates with zero warnings.

### Optional live registry cross-checks

Pass `--live` outside deterministic CI to cross-check `PMID`, `PMCID`, `DOI`, `SO`, `JASPAR`, `Dfam`, and `Rfam` entries over Internet Protocol version 4 (IPv4) against Europe PMC, National Center for Biotechnology Information (NCBI) PubMed, Crossref, European Bioinformatics Institute (EBI) Ontology Lookup Service (OLS4), JASPAR, Dfam, and Rfam APIs:

```bash
python3 scripts/verify_claims.py proposal.json --live
```

Live checks detect missing identifiers, publication-year mismatches, obsolete SO terms, and label drift while skipping outbound queries for safety-flagged records.

## 7. Governance review queue and ontology drift audit

To focus limited human expert review on the highest-risk entries, run the stdlib-only governance auditor `scripts/audit_governance.py`:

```bash
python3 scripts/audit_governance.py --format json
python3 scripts/audit_governance.py --format markdown --tier P0 --tier P1 --limit 25
python3 scripts/audit_governance.py --check-live
```

Deterministic mode makes zero network calls (CI-safe), routes all output through `catalog.public_projection` so safety-flagged entries never expose withheld fields, and groups active review items by tier:

- **P0 (Safety sign-off):** All safety-flagged annotation-only records pending independent second-curator sign-off, prioritizing any detected boundary violations first.
- **P1 (Disputed and conflicting claims):** Records with rubric or verification conflicts, `disputed` or `L5` claims, contrasting `supports_dispute` literature sources, or `L1` consensus claims lacking two independent verified citations.
- **P2 (AI-assisted awaiting expert sign-off):** Structured AI-assisted or curator-staged records awaiting independent human domain-expert review, prioritizing high-authority `L1` entries and records missing a mechanism limitation note.
- **P3 (Unverified and L6 legacy backlog):** Unmigrated standard records, `L6` evidence-pending records, and entries missing dated citations, mechanisms, or external mappings.

Records that are non-flagged, migrated, verified, non-disputed, and independently expert-reviewed with `needs_verification: false` are counted as `cleared` and omitted from the active queue. Outside CI, `--check-live` queries EBI OLS4 over IPv4 in read-only mode to detect obsolete, missing, or label-drifted SO terms across non-flagged records and `data/taxonomy.json` without modifying source data.


