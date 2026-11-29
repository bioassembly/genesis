"""Regression checks for catalog inputs, public projection, exports, and link checks."""

import csv
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate
from catalog import (
    ANNOTATION_ONLY_DEFINITION, parse_taxonomy, public_policy_errors,
    public_projection, release_version,
)
from check_commits import subject_errors
from check_links import check_target
from export import export_csv, export_sqlite
from release_notes import build_release_notes


def schema(name):
    return json.loads((ROOT / "schema" / name).read_text())


def record():
    return {
        "id": "GENELEM:0001", "name": "Test annotation", "category": "C",
        "subcategory": "TATA_box", "definition": "A fixture for release checks.",
        "confidence": "L6", "natural_vs_synthetic": "natural",
        "needs_verification": True,
    }


class CatalogTests(unittest.TestCase):
    def test_schema_rejects_types_and_unknown_category(self):
        invalid = {**record(), "category": "T", "needs_verification": "false"}
        errors = validate.validate_records([invalid], schema("element.schema.json"))
        self.assertTrue(any("category" in line for line in errors))
        self.assertTrue(any("needs_verification" in line for line in errors))

    def test_schema_rejects_unexpected_field(self):
        invalid = {**record(), "unknown_key": "nope"}
        errors = validate.validate_records([invalid], schema("element.schema.json"))
        self.assertTrue(any("unexpected unknown_key" in line for line in errors))

    def test_restricted_payload_is_rejected_and_redacted_in_public_projection(self):
        flagged = {
            **record(),
            "safety_flags": ["annotation_only"],
            "motif": "TATAWAAR",
            "mechanism": "Should be withheld.",
            "biological_role": "Should be withheld.",
            "databases": {"mappings": "JASPAR:MA0108"},
            "ontology_terms": ["SO:0000174"],
            "references": "PMID:12345 (verified 2026-10-17)",
            "needs_verification": False,
        }
        errors = validate.validate_records([flagged], schema("element.schema.json"))
        self.assertTrue(any("annotation-only definition" in line for line in errors), errors)
        self.assertTrue(any("exposes withheld fields" in line for line in errors), errors)
        self.assertTrue(any("needs_verification=true" in line for line in errors), errors)
        clean_flagged = {
            **record(),
            "definition": ANNOTATION_ONLY_DEFINITION,
            "safety_flags": ["annotation_only"],
            "needs_verification": True,
        }
        self.assertEqual(validate.validate_records([clean_flagged], schema("element.schema.json")), [])
        projected = public_projection(flagged)
        self.assertEqual(projected["definition"], ANNOTATION_ONLY_DEFINITION)
        self.assertEqual(projected["motif"], "")
        self.assertEqual(projected["mechanism"], "")
        self.assertEqual(projected["biological_role"], "")
        self.assertEqual(projected["databases"], {})
        self.assertEqual(projected["ontology_terms"], [])
        self.assertEqual(projected["references"], "")
        self.assertFalse(projected["dated_citation_present"])

    def test_fail_closed_public_policy_rejects_unclassified_schema_field_and_unsafe_content(self):
        src_schema = schema("element.schema.json")
        pub_schema = schema("public_record.schema.json")
        self.assertEqual(public_policy_errors(src_schema, pub_schema), [])
        extended_src = {
            **src_schema,
            "properties": {**src_schema["properties"], "brand_new_field": {"type": "string"}},
        }
        policy_errs = public_policy_errors(extended_src, pub_schema)
        self.assertTrue(any("brand_new_field" in e for e in policy_errs), policy_errs)

        unsafe_rev = {
            **record(),
            "definition": ANNOTATION_ONLY_DEFINITION,
            "safety_flags": ["annotation_only"],
            "needs_verification": True,
            "revisions": [{"date": "2026-11-29", "note": "Contains ACGTACGTACGT sequence"}],
        }
        errors = validate.validate_records([unsafe_rev], src_schema)
        self.assertTrue(any("restricted content pattern" in e for e in errors), errors)

    def test_non_flagged_record_exposes_safe_curated_fields(self):
        row = {
            **record(),
            "motif": "TATAWAAR",
            "mechanism": "Recruits TBP to core promoter.",
            "references": "PMID:6267067 (verified 2026-09-06)",
        }
        projected = public_projection(row)
        self.assertEqual(projected["motif"], "TATAWAAR")
        self.assertEqual(projected["mechanism"], "Recruits TBP to core promoter.")
        self.assertTrue(projected["dated_citation_present"])
        self.assertTrue(projected["evidence_review_pending"])
        self.assertEqual(projected["record_kind"], "unclassified")
        self.assertEqual(projected["epistemic_status"], "unreviewed")

    def test_ontology_only_reference_does_not_pass_dated_citation_check(self):
        spec = schema("element.schema.json")
        row = {
            **record(),
            "confidence": "L1",
            "experimental_evidence": ["reporter assay supported", "phylogenetic conservation supported"],
            "needs_verification": False,
            "references": "SO:0000174 (Ontobee, verified 2026-09-06); JASPAR MA0108 (TBP)",
        }
        errors = validate.validate_records([row], spec)
        self.assertTrue(any("dated literature citation" in e for e in errors), errors)
        self.assertFalse(public_projection(row)["dated_citation_present"])

    def test_structured_verification_rules_and_deterministic_derivation(self):
        spec = schema("element.schema.json")
        pub_spec = schema("public_record.schema.json")
        valid_ai = {
            **record(),
            "record_kind": "sequence_motif",
            "epistemic_status": "established",
            "confidence": "L1",
            "experimental_evidence": ["reporter assay supported", "phylogenetic conservation supported"],
            "needs_verification": True,
            "sources": [
                {
                    "id": "PMID:6267067",
                    "kind": "review",
                    "citation": "Breathnach R, Chambon P. Annu Rev Biochem 1981;50:349-383",
                    "role": "supports_definition",
                    "metadata_checked": "2026-11-29",
                    "checked_against": "Europe PMC",
                }
            ],
            "xrefs": [
                {
                    "db": "SO",
                    "id": "SO:0000174",
                    "label": "TATA_box",
                    "relation": "exact",
                    "verified_date": "2026-11-29",
                    "checked_against": "EBI OLS4",
                },
                {
                    "db": "JASPAR",
                    "id": "MA0108.3",
                    "label": "TBP",
                    "relation": "related",
                    "verified_date": "2026-11-29",
                    "checked_against": "JASPAR API",
                },
            ],
            "verification": {
                "citation_metadata": "verified",
                "citation_metadata_checked": "2026-11-29",
                "claim_assessment": "ai_assisted",
                "claim_assessment_date": "2026-11-29",
                "claim_assessment_scope": ["definition", "motif", "xrefs"],
                "source_access": "abstract_only",
                "claim_assessment_note": "Checked against Europe PMC abstract.",
                "xref_mapping": "verified",
                "xref_mapping_checked": "2026-11-29",
                "expert_review": "none",
                "expert_reviewer": "",
                "expert_review_date": "",
                "limitations": ["Minority of mammalian RNA Pol II promoters use a canonical TATA box."],
            },
        }
        self.assertEqual(validate.validate_records([valid_ai], spec, pub_spec), [])
        proj = public_projection(valid_ai)
        self.assertTrue(proj["dated_citation_present"])
        self.assertEqual(proj["ontology_terms"], ["SO:0000174"])
        self.assertIn("JASPAR:MA0108.3 (TBP, related, verified 2026-11-29)", proj["databases"]["mappings"])
        self.assertIn("PMID:6267067 (verified 2026-11-29)", proj["references"])

        # AI-assisted assessment must not clear needs_verification
        ai_cleared = {**valid_ai, "needs_verification": False}
        errs = validate.validate_records([ai_cleared], spec)
        self.assertTrue(any("needs_verification=true" in e for e in errs), errs)

        # Partial unchecked source cannot claim citation_metadata='verified'
        mixed_sources = {
            **valid_ai,
            "sources": valid_ai["sources"] + [{
                "id": "unindexed",
                "kind": "primary_research",
                "citation": "Unchecked citation",
                "role": "background_context",
            }],
        }
        errs = validate.validate_records([mixed_sources], spec)
        self.assertTrue(any("every entry in sources" in e for e in errs), errs)

        # Fabricated AI expert review is rejected
        fake_expert = {
            **valid_ai,
            "verification": {
                **valid_ai["verification"],
                "expert_review": "reviewed",
                "expert_reviewer": "AI Assistant",
                "expert_review_date": "2026-11-29",
            },
        }
        errs = validate.validate_records([fake_expert], spec)
        self.assertTrue(any("real human expert_reviewer" in e for e in errs), errs)

        # Redundant legacy references alongside sources is rejected
        drift = {**valid_ai, "references": "PMID:6267067 (verified 2026-11-29)"}
        errs = validate.validate_records([drift], spec)
        self.assertTrue(any("omit legacy references" in e for e in errs), errs)

    def test_evidence_tier_gates(self):
        spec = schema("element.schema.json")
        assay = "reporter assay supported"
        conservation = "phylogenetic conservation supported"
        for tier, tags, extra, message in [
            ("L1", [assay, assay], {}, "two distinct evidence tags"),
            ("L1", [assay, conservation], {"safety_flags": ["annotation_only"]}, "separate curator"),
            ("L2", [conservation], {}, "experimental assay tag"),
            ("L3", [assay], {}, "conservation and another"),
            ("L3", [conservation], {}, "conservation and another"),
            ("L4", [assay, conservation], {}, "without recorded conservation"),
            ("L5", [], {}, "empty evidence requires L6"),
            ("L6", [], {"needs_verification": False}, "L6 requires needs_verification"),
            ("L1", [assay, conservation], {"needs_verification": False, "references": "Unchecked ref"}, "dated literature citation check"),
            ("L2", [assay], {"needs_verification": False, "references": ""}, "dated literature citation check"),
            ("L6", ["unknown tag"], {}, "controlled vocabulary"),
        ]:
            with self.subTest(tier=tier, tags=tags, extra=extra):
                row = {**record(), "confidence": tier, "experimental_evidence": tags, **extra}
                errors = validate.validate_records([row], spec)
                self.assertTrue(any(message in line for line in errors), errors)

        for tier, tags in [("L1", [assay, conservation]), ("L2", [assay]),
                           ("L3", [conservation, assay]), ("L4", [assay]), ("L6", [conservation])]:
            with self.subTest(tier=tier, tags=tags):
                row = {**record(), "confidence": tier, "experimental_evidence": tags}
                self.assertEqual(validate.validate_records([row], spec), [])

        verified_l1 = {
            **record(),
            "confidence": "L1",
            "experimental_evidence": [assay, conservation],
            "needs_verification": False,
            "references": "PMID:12345 (verified 2026-11-29)",
        }
        self.assertEqual(validate.validate_records([verified_l1], spec), [])

    def test_ontology_and_database_placeholder_checks(self):
        spec = schema("element.schema.json")
        dup_so = {**record(), "ontology_terms": ["SO:0000174", "SO:0000174"]}
        bad_so = {**record(), "ontology_terms": ["SO:123"]}
        placeholder_db = {**record(), "databases": {"mappings": "JASPAR:needs verification"}}
        self.assertTrue(any("duplicate ontology terms" in e for e in validate.validate_records([dup_so], spec)))
        self.assertTrue(any("7-digit SO" in e for e in validate.validate_records([bad_so], spec)))
        self.assertTrue(any("placeholder text" in e for e in validate.validate_records([placeholder_db], spec)))

    def test_subclass_must_belong_to_declared_domain(self):
        spec = schema("element.schema.json")
        self.assertEqual(validate.validate_records([record()], spec), [])
        errors = validate.validate_records([{**record(), "category": "A"}], spec)
        self.assertTrue(any("outside domain A" in line for line in errors), errors)

    def test_taxonomy_has_twenty_active_domains(self):
        tax = parse_taxonomy()
        self.assertEqual(len(tax), 20)
        self.assertNotIn("T", tax)

    def test_sqlite_and_csv_exports_are_lossless_and_respect_safety_boundary(self):
        long_def = "A" * 420
        standard = public_projection({
            **record(),
            "record_kind": "sequence_motif",
            "epistemic_status": "established",
            "definition": long_def,
            "mechanism": "Recruits TBP.",
            "sources": [
                {
                    "id": "PMID:8643494",
                    "kind": "primary_research",
                    "citation": "Nikolov DB et al. PNAS 1996",
                    "role": "supports_mechanism",
                    "metadata_checked": "2026-11-29",
                    "checked_against": "Europe PMC",
                }
            ],
            "xrefs": [
                {
                    "db": "SO",
                    "id": "SO:0000174",
                    "label": "TATA_box",
                    "relation": "exact",
                    "verified_date": "2026-11-29",
                    "checked_against": "EBI OLS4",
                },
                {
                    "db": "JASPAR",
                    "id": "MA0108.3",
                    "label": "TBP",
                    "relation": "related",
                    "verified_date": "2026-11-29",
                    "checked_against": "JASPAR API",
                },
            ],
            "verification": {
                "citation_metadata": "verified",
                "citation_metadata_checked": "2026-11-29",
                "claim_assessment": "ai_assisted",
                "claim_assessment_date": "2026-11-29",
                "claim_assessment_scope": ["definition", "mechanism"],
                "source_access": "abstract_only",
                "claim_assessment_note": "Checked abstract.",
                "xref_mapping": "verified",
                "xref_mapping_checked": "2026-11-29",
                "expert_review": "none",
                "expert_reviewer": "",
                "expert_review_date": "",
                "limitations": ["Minority of mammalian promoters."],
            },
            "experimental_evidence": ["reporter assay supported"],
        })
        flagged = public_projection({
            **record(),
            "id": "GENELEM:0499",
            "record_kind": "genomic_context",
            "definition": ANNOTATION_ONLY_DEFINITION,
            "safety_flags": ["annotation_only"],
            "motif": "TATAWAAR",
            "sources": [
                {
                    "id": "PMID:99999",
                    "kind": "primary_research",
                    "citation": "Withheld",
                    "role": "supports_definition",
                    "metadata_checked": "2026-11-29",
                    "checked_against": "Europe PMC",
                }
            ],
            "xrefs": [
                {
                    "db": "SO",
                    "id": "SO:0000174",
                    "label": "TATA_box",
                    "relation": "exact",
                    "verified_date": "2026-11-29",
                    "checked_against": "EBI OLS4",
                }
            ],
            "verification": {
                "citation_metadata": "verified",
                "citation_metadata_checked": "2026-11-29",
                "claim_assessment": "ai_assisted",
                "claim_assessment_date": "2026-11-29",
                "claim_assessment_scope": ["definition"],
                "source_access": "abstract_only",
                "claim_assessment_note": "Should be redacted.",
                "xref_mapping": "verified",
                "xref_mapping_checked": "2026-11-29",
                "expert_review": "none",
                "expert_reviewer": "",
                "expert_review_date": "",
                "limitations": ["Should be redacted."],
            },
            "experimental_evidence": ["reporter assay supported"],
        })
        with tempfile.TemporaryDirectory() as tmp:
            db_out = Path(tmp) / "catalog.sqlite"
            export_sqlite(db_out, [standard, flagged])
            export_sqlite(db_out, [standard, flagged])
            with sqlite3.connect(db_out) as db:
                cols = [row[1] for row in db.execute("PRAGMA table_info(elements)").fetchall()]
                self.assertEqual(
                    cols[:8],
                    ["id", "name", "category", "subcategory", "confidence", "motif", "definition", "needs_verification"],
                )
                self.assertIn("record_kind", cols)
                self.assertIn("claim_assessment", cols)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM evidence").fetchone(), (2,))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM ontology_terms").fetchone(), (1,))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM sources").fetchone(), (1,))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM xrefs").fetchone(), (2,))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM limitations").fetchone(), (1,))
                std_row = db.execute(
                    "SELECT definition, mechanism, record_kind, claim_assessment, source_access, dated_citation_present FROM elements WHERE id=?",
                    ("GENELEM:0001",),
                ).fetchone()
                self.assertEqual(std_row, (long_def, "Recruits TBP.", "sequence_motif", "ai_assisted", "abstract_only", 1))
                flg_row = db.execute(
                    "SELECT definition, motif, references_text, claim_assessment, claim_assessment_note, dated_citation_present FROM elements WHERE id=?",
                    ("GENELEM:0499",),
                ).fetchone()
                self.assertEqual(flg_row, (ANNOTATION_ONLY_DEFINITION, "", "", "unassessed", "", 0))
            export_sqlite(db_out, [])
            with sqlite3.connect(db_out) as db:
                for table in ("elements", "evidence", "ontology_terms", "sources", "xrefs", "limitations"):
                    self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone(), (0,))

            csv_out = Path(tmp) / "catalog.csv"
            export_csv(csv_out, [standard, flagged])
            with csv_out.open(encoding="utf-8") as fh:
                reader = csv.DictReader(fh)
                self.assertEqual(
                    reader.fieldnames[:11],
                    [
                        "id", "name", "category", "subcategory", "confidence",
                        "motif", "length_range", "natural_vs_synthetic",
                        "needs_verification", "safety_flags", "definition",
                    ],
                )
                rows = list(reader)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["definition"], long_def)
            self.assertEqual(rows[0]["ontology_terms"], "SO:0000174")
            self.assertEqual(rows[0]["record_kind"], "sequence_motif")
            self.assertEqual(rows[0]["claim_assessment"], "ai_assisted")
            self.assertEqual(len(json.loads(rows[0]["sources_json"])), 1)
            self.assertEqual(len(json.loads(rows[0]["xrefs_json"])), 2)
            self.assertEqual(json.loads(rows[0]["limitations_json"]), ["Minority of mammalian promoters."])
            self.assertEqual(rows[1]["definition"], ANNOTATION_ONLY_DEFINITION)
            self.assertEqual(rows[1]["motif"], "")
            self.assertEqual(rows[1]["references"], "")
            self.assertEqual(rows[1]["claim_assessment"], "unassessed")
            self.assertEqual(json.loads(rows[1]["sources_json"]), [])
            self.assertEqual(json.loads(rows[1]["xrefs_json"]), [])
            self.assertEqual(json.loads(rows[1]["limitations_json"]), [])

    def test_project_path_checks_links_forms_and_fragments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "search").mkdir()
            (root / "search/index.html").write_text('<main id="results">Example</main>')
            route = "/genesis/element/fixture/"
            self.assertIsNone(check_target(root, "/genesis", route, "../../search/#results"))
            self.assertEqual(check_target(root, "/genesis", route, "/search"), "outside deployment base")
            self.assertEqual(check_target(root, "/genesis", route, "/genesis/search#missing"), "missing fragment")

    def test_conventional_commit_validation(self):
        self.assertEqual(subject_errors("feat(catalog): add verified PubMed links"), [])
        self.assertEqual(subject_errors("fix!: drop retired taxonomy domain T"), [])
        self.assertEqual(subject_errors("Merge branch 'main' into feature"), [])
        self.assertTrue(subject_errors("Update README"))
        self.assertTrue(subject_errors("feat(web): trailing period."))
        self.assertTrue(subject_errors("feat: " + "x" * 70))

    def test_release_notes_match_current_version(self):
        tag = f"v{release_version()}"
        notes = build_release_notes(tag)
        self.assertIn(f"genesis-{tag}-elements.sqlite", notes)
        self.assertIn("SHA256SUMS.txt", notes)
        with self.assertRaises(ValueError):
            build_release_notes("v0.0.0")


if __name__ == "__main__":
    unittest.main()
