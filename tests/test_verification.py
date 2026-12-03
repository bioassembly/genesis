"""Unit tests for the GENESIS genomic claim proposal schema and verifier CLI."""

import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import verify_claims  # noqa: E402
from catalog import ANNOTATION_ONLY_DEFINITION  # noqa: E402


def _base_sources():
    return [
        {
            "id": "PMID:8643494",
            "kind": "primary_research",
            "citation": "Nikolov DB et al. Proc Natl Acad Sci U S A 1996;93:4862-4867",
            "role": "supports_mechanism",
            "metadata_checked": "2026-11-29",
            "checked_against": "Europe PMC",
        },
        {
            "id": "PMID:12651739",
            "kind": "review",
            "citation": "Smale ST, Kadonaga JT. Annu Rev Biochem 2003;72:449-479",
            "role": "supports_definition",
            "metadata_checked": "2026-11-29",
            "checked_against": "Europe PMC",
        },
    ]


def _base_xrefs():
    return [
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
    ]


def _ai_verification():
    return {
        "citation_metadata": "verified",
        "citation_metadata_checked": "2026-11-29",
        "claim_assessment": "ai_assisted",
        "claim_assessment_date": "2026-12-03",
        "claim_assessment_scope": ["definition", "mechanism", "evidence_tier", "xrefs", "limitations"],
        "source_access": "abstract_only",
        "claim_assessment_note": "Verified abstracts on Europe PMC and ontology labels on EBI OLS4.",
        "xref_mapping": "verified",
        "xref_mapping_checked": "2026-11-29",
        "expert_review": "none",
        "expert_reviewer": "",
        "expert_review_date": "",
        "limitations": [
            "Consensus motif degeneracy varies across eukaryotic lineages and full texts were not read."
        ],
    }


def _human_verification():
    return {
        "citation_metadata": "verified",
        "citation_metadata_checked": "2026-12-03",
        "claim_assessment": "curator_reviewed",
        "claim_assessment_date": "2026-12-03",
        "claim_assessment_scope": ["definition", "mechanism", "evidence_tier", "xrefs", "limitations"],
        "source_access": "full_text_and_abstract",
        "claim_assessment_note": "Checked primary crystallography and review full texts independently.",
        "xref_mapping": "verified",
        "xref_mapping_checked": "2026-12-03",
        "expert_review": "reviewed",
        "expert_reviewer": "Dr. Elena Vance (ORCID:0000-0002-1825-0097)",
        "expert_review_date": "2026-12-03",
        "limitations": [
            "TATA-containing promoters represent a minority of mammalian RNA polymerase II promoters."
        ],
    }


def _valid_ai_update_proposal():
    return {
        "schema_version": "1.0.0",
        "proposal_id": "prop-ai-0001",
        "submitted_at": "2026-12-03T10:00:00Z",
        "claim_type": "update_record",
        "claimant": {
            "id": "agent:genesis-curator-v1",
            "name": "GENESIS Curator Agent",
            "mode": "agent_assisted",
            "model": "test-model-1",
        },
        "target_id": "GENELEM:0001",
        "target_release": "0.83.0",
        "claim_summary": "Refresh structured verification metadata for TATA box.",
        "rationale": "Confirms structured sources, xrefs, and conservative AI-assisted verification bounds.",
        "proposed_changes": {
            "needs_verification": True,
            "epistemic_status": "established",
        },
        "sources": _base_sources(),
        "xrefs": _base_xrefs(),
        "verification": _ai_verification(),
    }


def _valid_human_review_proposal():
    return {
        "schema_version": "1.0.0",
        "proposal_id": "prop-human-0001",
        "submitted_at": "2026-12-03",
        "claim_type": "annotation_review",
        "claimant": {
            "id": "orcid:0000-0002-1825-0097",
            "name": "Dr. Elena Vance",
            "mode": "human",
            "affiliation": "Bioassembly Curation Panel",
        },
        "target_id": "GENELEM:0001",
        "target_release": "0.83.0",
        "claim_summary": "Independent human expert review sign-off for TATA box record.",
        "rationale": "Full-text primary literature and ontology mappings confirmed by domain expert.",
        "proposed_changes": {
            "needs_verification": False,
        },
        "sources": _base_sources(),
        "xrefs": _base_xrefs(),
        "verification": _human_verification(),
    }


class ClaimVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = verify_claims.load_verification_context()

    def test_claim_proposal_schema_stays_aligned_with_element_schema(self):
        prop_schema = self.ctx["proposal_schema"]
        elem_schema = self.ctx["element_schema"]
        elem_props = set(elem_schema["properties"])
        self.assertEqual(set(prop_schema["properties"]["proposed_element"]["properties"]), elem_props)
        self.assertEqual(set(prop_schema["properties"]["proposed_changes"]["properties"]), elem_props)
        self.assertEqual(
            prop_schema["properties"]["sources"]["items"]["properties"]["role"]["enum"],
            elem_schema["properties"]["sources"]["items"]["properties"]["role"]["enum"],
        )
        self.assertEqual(
            prop_schema["properties"]["xrefs"]["items"]["properties"]["db"]["enum"],
            elem_schema["properties"]["xrefs"]["items"]["properties"]["db"]["enum"],
        )
        self.assertEqual(
            prop_schema["properties"]["verification"]["properties"]["expert_review"]["enum"],
            elem_schema["properties"]["verification"]["properties"]["expert_review"]["enum"],
        )
        raw_text = (ROOT / "schema/claim_proposal.schema.json").read_text(encoding="utf-8")
        self.assertNotIn("\u2014", raw_text)
        self.assertNotIn(" \u00b7 ", raw_text)

    def test_valid_ai_and_human_proposals_pass_with_expected_risk_tiers(self):
        ai_report = verify_claims.verify_proposal(_valid_ai_update_proposal(), self.ctx)
        self.assertTrue(ai_report["valid"], ai_report["errors"])
        self.assertEqual(ai_report["status"], "pass")
        self.assertEqual(ai_report["review_risk"]["tier"], "P2")
        self.assertEqual(ai_report["review_risk"]["level"], "medium")
        self.assertTrue(ai_report["review_risk"]["requires_human_review"])

        human_report = verify_claims.verify_proposal(_valid_human_review_proposal(), self.ctx)
        self.assertTrue(human_report["valid"], human_report["errors"])
        self.assertEqual(human_report["status"], "pass")
        self.assertEqual(human_report["review_risk"]["tier"], "P3")
        self.assertEqual(human_report["review_risk"]["level"], "low")
        self.assertFalse(human_report["review_risk"]["requires_human_review"])

    def test_legacy_record_migration_patch_retires_inherited_legacy_fields(self):
        # Find a real unmigrated standard record with legacy references
        legacy_target = next(
            rec for rec in self.ctx["elements"]
            if not rec.get("safety_flags") and "verification" not in rec and rec.get("references")
        )
        proposal = _valid_ai_update_proposal()
        proposal["proposal_id"] = "prop-migrate-legacy"
        proposal["target_id"] = legacy_target["id"]
        proposal["proposed_changes"] = {
            "record_kind": "regulatory_element",
            "epistemic_status": "established",
            "confidence": "L2",
            "experimental_evidence": ["reporter assay supported"],
            "mechanism": "Validated mechanism documented in cited literature.",
            "needs_verification": True,
        }
        report = verify_claims.verify_proposal(proposal, self.ctx)
        self.assertTrue(report["valid"], report["errors"])
        self.assertTrue(any("retired inherited legacy references" in n for n in report["notes"]), report["notes"])

        # Explicitly supplying legacy references alongside structured sources must still fail
        bad = copy.deepcopy(proposal)
        bad["proposed_changes"]["references"] = "PMID:8643494 (verified 2026-11-29)"
        bad_report = verify_claims.verify_proposal(bad, self.ctx)
        self.assertFalse(bad_report["valid"])
        self.assertTrue(any("omit legacy references" in e for e in bad_report["errors"]), bad_report["errors"])

    def test_new_element_and_dispute_proposals(self):
        new_prop = {
            "schema_version": "1.0.0",
            "proposal_id": "prop-new-9999",
            "submitted_at": "2026-12-03",
            "claim_type": "new_element",
            "claimant": {
                "id": "agent:genesis-discovery",
                "name": "GENESIS Discovery Agent",
                "mode": "agent_assisted",
            },
            "target_id": None,
            "claim_summary": "Propose a candidate core promoter motif class for curator triage.",
            "rationale": "Abstract review supports a candidate motif class with conservative L6 evidence status.",
            "proposed_element": {
                "id": "GENELEM:9999",
                "name": "Candidate synthetic core motif",
                "category": "C",
                "subcategory": "TATA_box",
                "record_kind": "sequence_motif",
                "epistemic_status": "candidate",
                "definition": "Candidate short promoter recognition motif awaiting full experimental evaluation.",
                "mechanism": "Putatively recruits initiation factors based on preliminary reporter data.",
                "confidence": "L6",
                "natural_vs_synthetic": "synthetic",
                "needs_verification": True,
                "experimental_evidence": [],
                "sources": _base_sources(),
                "xrefs": [],
                "verification": {
                    **_ai_verification(),
                    "xref_mapping": "not_applicable",
                    "xref_mapping_checked": "2026-12-03",
                },
            },
        }
        rep = verify_claims.verify_proposal(new_prop, self.ctx)
        self.assertTrue(rep["valid"], rep["errors"])
        self.assertEqual(rep["review_risk"]["tier"], "P1")
        self.assertEqual(rep["review_risk"]["level"], "high")

        # Duplicate existing ID must fail
        dup = copy.deepcopy(new_prop)
        dup["proposed_element"]["id"] = "GENELEM:0001"
        dup_rep = verify_claims.verify_proposal(dup, self.ctx)
        self.assertFalse(dup_rep["valid"])
        self.assertTrue(any("already exists" in e for e in dup_rep["errors"]), dup_rep["errors"])

        # Valid dispute_record proposal
        dispute_prop = {
            "schema_version": "1.0.0",
            "proposal_id": "prop-dispute-0001",
            "submitted_at": "2026-12-03",
            "claim_type": "dispute_record",
            "claimant": {
                "id": "orcid:0000-0003-1111-2222",
                "name": "Dr. Samuel Ortiz",
                "mode": "human",
            },
            "target_id": "GENELEM:0001",
            "claim_summary": "Dispute broad taxonomic generalization on TATA box mechanism.",
            "rationale": "Cited comparative studies indicate alternative initiation complexes dominate in several lineages.",
            "dispute": {
                "disputed_fields": ["mechanism", "confidence"],
                "position": "Evidence supports lineage-restricted rather than universal mechanism claims.",
                "requested_epistemic_status": "disputed",
                "requested_confidence": "L5",
            },
            "proposed_changes": {
                "epistemic_status": "disputed",
                "confidence": "L5",
                "needs_verification": True,
            },
            "sources": [
                {
                    "id": "PMID:27708011",
                    "kind": "primary_research",
                    "citation": "Guo JU, Bartel DP. Science 2016;353:aaf5371",
                    "role": "supports_dispute",
                    "metadata_checked": "2026-12-03",
                    "checked_against": "Europe PMC",
                }
            ],
        }
        disp_rep = verify_claims.verify_proposal(dispute_prop, self.ctx)
        self.assertTrue(disp_rep["valid"], disp_rep["errors"])
        self.assertEqual(disp_rep["review_risk"]["tier"], "P1")
        self.assertEqual(disp_rep["review_risk"]["level"], "high")

        # Unknown disputed field must fail
        bad_disp = copy.deepcopy(dispute_prop)
        bad_disp["dispute"]["disputed_fields"] = ["nonexistent_field"]
        bad_disp_rep = verify_claims.verify_proposal(bad_disp, self.ctx)
        self.assertFalse(bad_disp_rep["valid"])
        self.assertTrue(any("unknown element fields" in e for e in bad_disp_rep["errors"]))

    def test_safety_flagged_boundary_and_fail_closed_redaction(self):
        flagged_id = next(rec["id"] for rec in self.ctx["elements"] if rec.get("safety_flags"))

        # Valid annotation-only revision on a safety-flagged record passes with P0/critical risk
        safe_update = {
            "schema_version": "1.0.0",
            "proposal_id": "prop-flagged-safe",
            "submitted_at": "2026-12-03",
            "claim_type": "update_record",
            "claimant": {
                "id": "orcid:0000-0002-1825-0097",
                "name": "Dr. Elena Vance",
                "mode": "human",
            },
            "target_id": flagged_id,
            "claim_summary": "Confirm annotation-only classification pending second curator sign-off.",
            "rationale": "Preserves fail-closed redaction boundary without adding withheld fields.",
            "proposed_changes": {
                "revisions": [
                    {
                        "date": "2026-12-03",
                        "release": "0.83.0",
                        "note": "Checked annotation-only status for safety queue review.",
                    }
                ],
                "needs_verification": True,
            },
        }
        safe_rep = verify_claims.verify_proposal(safe_update, self.ctx)
        self.assertTrue(safe_rep["valid"], safe_rep["errors"])
        self.assertEqual(safe_rep["review_risk"]["tier"], "P0")
        self.assertEqual(safe_rep["review_risk"]["level"], "critical")
        self.assertEqual(safe_rep["candidate_public_preview"]["definition"], ANNOTATION_ONLY_DEFINITION)
        self.assertEqual(safe_rep["candidate_public_preview"]["motif"], "")

        # Restricted payload on flagged record must fail and stay redacted in preview
        unsafe_payload = copy.deepcopy(safe_update)
        unsafe_payload["proposal_id"] = "prop-flagged-unsafe"
        unsafe_payload["proposed_changes"] = {
            "definition": "Attempting to replace annotation-only placeholder.",
            "motif": "ACGTACGTACGT",
            "mechanism": "Restricted mechanism text.",
            "needs_verification": False,
        }
        unsafe_payload["sources"] = _base_sources()
        unsafe_rep = verify_claims.verify_proposal(unsafe_payload, self.ctx)
        self.assertFalse(unsafe_rep["valid"])
        self.assertFalse(unsafe_rep["checks"]["safety_boundary"]["ok"])
        self.assertEqual(unsafe_rep["review_risk"]["tier"], "P0")
        self.assertTrue(any("annotation-only definition" in e for e in unsafe_rep["errors"]))
        self.assertTrue(any("exposes withheld fields" in e for e in unsafe_rep["errors"]))
        # Fail-closed preview must never leak restricted motif/mechanism/definition
        preview = unsafe_rep["candidate_public_preview"]
        self.assertEqual(preview["definition"], ANNOTATION_ONLY_DEFINITION)
        self.assertEqual(preview["motif"], "")
        self.assertEqual(preview["mechanism"], "")
        self.assertEqual(preview["sources"], [])

        # Stripping safety_flags on an existing flagged record must fail AND keep preview redacted
        strip_attack = copy.deepcopy(safe_update)
        strip_attack["proposal_id"] = "prop-flagged-strip"
        strip_attack["proposed_changes"] = {
            "safety_flags": [],
            "motif": "GATTACAGATTACA",
            "mechanism": "Attempting to unflag and expose restricted text.",
        }
        strip_rep = verify_claims.verify_proposal(strip_attack, self.ctx)
        self.assertFalse(strip_rep["valid"])
        self.assertFalse(strip_rep["checks"]["safety_boundary"]["ok"])
        self.assertEqual(strip_rep["review_risk"]["tier"], "P0")
        self.assertTrue(any("cannot remove existing safety_flags" in e for e in strip_rep["errors"]))
        self.assertEqual(strip_rep["candidate_public_preview"]["motif"], "")
        self.assertEqual(strip_rep["candidate_public_preview"]["mechanism"], "")
        self.assertEqual(strip_rep["candidate_public_preview"]["definition"], ANNOTATION_ONLY_DEFINITION)

        # Restricted content patterns inside proposal prose on a flagged record must be rejected
        prose_leak = copy.deepcopy(safe_update)
        prose_leak["proposal_id"] = "prop-flagged-prose"
        prose_leak["rationale"] = "Proposed primer pair and rescue plasmid steps for testing ACGTACGTACGT."
        prose_rep = verify_claims.verify_proposal(prose_leak, self.ctx)
        self.assertFalse(prose_rep["valid"])
        self.assertTrue(any("restricted content pattern" in e for e in prose_rep["errors"]))

    def test_anti_fabrication_rejects_ai_self_approval_and_premature_clearance(self):
        # 1. AI claiming expert_review='reviewed' even with a plausible human name
        self_approve = _valid_ai_update_proposal()
        self_approve["verification"]["expert_review"] = "reviewed"
        self_approve["verification"]["expert_reviewer"] = "Dr. Ada Lovelace"
        self_approve["verification"]["expert_review_date"] = "2026-12-03"
        rep1 = verify_claims.verify_proposal(self_approve, self.ctx)
        self.assertFalse(rep1["valid"])
        self.assertFalse(rep1["checks"]["anti_fabrication"]["ok"])
        self.assertEqual(rep1["review_risk"]["tier"], "P1")
        self.assertTrue(any("cannot self-approve expert_review" in e for e in rep1["errors"]))

        # 2. AI claiming claim_assessment='curator_reviewed'
        curator_spoof = _valid_ai_update_proposal()
        curator_spoof["verification"]["claim_assessment"] = "curator_reviewed"
        rep2 = verify_claims.verify_proposal(curator_spoof, self.ctx)
        self.assertFalse(rep2["valid"])
        self.assertTrue(any("claim_assessment='curator_reviewed'" in e for e in rep2["errors"]))

        # 3. AI setting needs_verification=False on a migrated record
        premature = _valid_ai_update_proposal()
        premature["proposed_changes"]["needs_verification"] = False
        rep3 = verify_claims.verify_proposal(premature, self.ctx)
        self.assertFalse(rep3["valid"])
        self.assertTrue(any("cannot set needs_verification=false" in e for e in rep3["errors"]))

        # 4. AI trying to set needs_verification=False on an unmigrated legacy record
        legacy_id = next(
            rec["id"] for rec in self.ctx["elements"]
            if not rec.get("safety_flags") and "verification" not in rec and rec.get("confidence") != "L6"
        )
        legacy_bypass = {
            "schema_version": "1.0.0",
            "proposal_id": "prop-ai-legacy-bypass",
            "submitted_at": "2026-12-03",
            "claim_type": "update_record",
            "claimant": {
                "id": "agent:bypass",
                "name": "Bypass Agent",
                "mode": "agent_assisted",
            },
            "target_id": legacy_id,
            "claim_summary": "Attempt to clear needs_verification on a legacy record via agent.",
            "rationale": "Testing anti-fabrication enforcement on legacy records.",
            "proposed_changes": {"needs_verification": False},
        }
        rep4 = verify_claims.verify_proposal(legacy_bypass, self.ctx)
        self.assertFalse(rep4["valid"])
        self.assertTrue(any("cannot set needs_verification=false" in e for e in rep4["errors"]))

        # 5. Human mode spoofing an automated name or AI expert reviewer
        bot_human = _valid_human_review_proposal()
        bot_human["claimant"]["name"] = "Automated GPT Curator"
        bot_human["verification"]["expert_reviewer"] = "Claude AI Bot"
        rep5 = verify_claims.verify_proposal(bot_human, self.ctx)
        self.assertFalse(rep5["valid"])
        self.assertTrue(any("human claimant name" in e for e in rep5["errors"]))
        self.assertTrue(any("real human expert_reviewer" in e for e in rep5["errors"]))

        # 6. Single-source L1 inflation produces warning and elevates risk to P1
        single_l1 = _valid_ai_update_proposal()
        single_l1["sources"] = [_base_sources()[0]]
        rep6 = verify_claims.verify_proposal(single_l1, self.ctx)
        self.assertTrue(rep6["valid"], rep6["errors"])
        self.assertEqual(rep6["status"], "pass_with_warnings")
        self.assertEqual(rep6["review_risk"]["tier"], "P1")
        self.assertTrue(any("fewer than 2 distinct literature sources" in w for w in rep6["warnings"]))

    def test_malformed_citations_xrefs_dates_epistemic_conflicts_and_typography(self):
        # Malformed PMID, ontology ID in sources, unversioned JASPAR, 7-digit Dfam, invalid calendar date
        bad = _valid_ai_update_proposal()
        bad["submitted_at"] = "2026-02-31"
        bad["sources"] = [
            {
                "id": "PMID:0000",
                "kind": "primary_research",
                "citation": "Placeholder needs verification 2020",
                "role": "supports_definition",
                "metadata_checked": "2026-11-29",
                "checked_against": "Europe PMC",
            },
            {
                "id": "JASPAR:MA0108",
                "kind": "review",
                "citation": "JASPAR matrix only",
                "role": "supports_motif",
                "metadata_checked": "",
                "checked_against": "",
            },
        ]
        bad["xrefs"] = [
            {
                "db": "JASPAR",
                "id": "MA0108",
                "label": "TBP",
                "relation": "related",
                "verified_date": "2026-11-29",
                "checked_against": "JASPAR API",
            },
            {
                "db": "Dfam",
                "id": "DF0000002",
                "label": "AluY",
                "relation": "narrow",
                "verified_date": "2026-11-29",
                "checked_against": "Dfam API",
            },
        ]
        bad["claim_summary"] = "Check bad em dash \u2014 and middot \u00b7 text."
        rep = verify_claims.verify_proposal(bad, self.ctx)
        self.assertFalse(rep["valid"])
        errs = "\n".join(rep["errors"])
        self.assertIn("invalid calendar date", errs)
        self.assertIn("malformed literature identifier", errs)
        self.assertIn("placeholder text", errs)
        self.assertIn("ontology or database identifier", errs)
        self.assertIn("malformed JASPAR accession", errs)
        self.assertIn("malformed Dfam accession", errs)
        self.assertIn("em dash", errs)
        self.assertIn("middot", errs)

        # Incompatible disputed epistemic_status + L1 confidence
        conflict = _valid_ai_update_proposal()
        conflict["proposed_changes"]["epistemic_status"] = "disputed"
        conflict["proposed_changes"]["confidence"] = "L1"
        rep_c = verify_claims.verify_proposal(conflict, self.ctx)
        self.assertFalse(rep_c["valid"])
        self.assertTrue(any("incompatible with L1" in e for e in rep_c["errors"]))

    def test_live_registry_crosschecks_with_mocked_ipv4_fetcher(self):
        calls = []

        def mock_fetcher(url: str):
            calls.append(url)
            if "europepmc" in url and "EXT_ID%3A8643494" in url:
                return 200, {
                    "resultList": {
                        "result": [
                            {
                                "pmid": "8643494",
                                "pubYear": "1996",
                                "authorString": "Nikolov DB, Chen H, Halay ED.",
                                "title": "Crystal structure of a human TATA box-binding protein/TATA element complex.",
                            }
                        ]
                    }
                }, ""
            if "europepmc" in url and "EXT_ID%3A99999999" in url:
                return 200, {"resultList": {"result": []}}, ""
            if "esummary.fcgi" in url and "id=99999999" in url:
                return 200, {"result": {"99999999": {"error": "cannot get document summary"}}}, ""
            if "crossref.org/works/10.1038%2Fnature01234" in url:
                return 200, {
                    "message": {
                        "title": ["Verified Nature Study"],
                        "issued": {"date-parts": [[2003, 5, 1]]},
                    }
                }, ""
            if "crossref.org/works/10.9999%2Fmissing" in url:
                return 404, None, "HTTP 404"
            if "ols4/api/ontologies/so/terms" in url and "SO_0000174" in url:
                return 200, {
                    "_embedded": {
                        "terms": [{"obo_id": "SO:0000174", "label": "TATA_box", "is_obsolete": False}]
                    }
                }, ""
            if "ols4/api/ontologies/so/terms" in url and "SO_0000999" in url:
                return 200, {
                    "_embedded": {
                        "terms": [{"obo_id": "SO:0000999", "label": "obsolete_term", "is_obsolete": True}]
                    }
                }, ""
            if "jaspar.elixir.no/api/v1/matrix/MA0108.3" in url:
                return 200, {"matrix_id": "MA0108.3", "name": "TBP"}, ""
            if "dfam.org/api/families/DF000000002" in url:
                return 200, {"accession": "DF000000002", "name": "AluY"}, ""
            if "rfam.org/family/RF00001" in url:
                return 200, {"rfam": {"acc": "RF00001", "id": "5S_rRNA"}}, ""
            return 404, None, f"unhandled {url}"

        # 1. All live registries pass cleanly (and cache deduplicates across repeated proposals)
        ok_prop = _valid_ai_update_proposal()
        ok_prop["sources"] = [
            _base_sources()[0],
            {
                "id": "DOI:10.1038/nature01234",
                "kind": "review",
                "citation": "Smale ST, Kadonaga JT. Nature 2003",
                "role": "supports_definition",
                "metadata_checked": "2026-12-03",
                "checked_against": "Crossref",
            },
        ]
        ok_prop["xrefs"] = [
            *_base_xrefs(),
            {
                "db": "Dfam",
                "id": "DF000000002",
                "label": "AluY",
                "relation": "related",
                "verified_date": "2026-12-03",
                "checked_against": "Dfam API",
            },
            {
                "db": "Rfam",
                "id": "RF00001",
                "label": "5S_rRNA",
                "relation": "related",
                "verified_date": "2026-12-03",
                "checked_against": "Rfam API",
            },
        ]
        bundle = verify_claims.verify_proposals([ok_prop, ok_prop], self.ctx, live=True, fetcher=mock_fetcher)
        self.assertEqual(bundle["summary"]["failed"], 0, bundle["reports"][0]["errors"])
        self.assertEqual(bundle["reports"][0]["checks"]["live_registries"]["checked"], 6)
        self.assertEqual(len(calls), 6, "live cache should deduplicate repeated lookups across proposals")

        # 2. Missing PMID, 404 DOI, obsolete SO, and publication year mismatch all fail live checks
        bad_live = _valid_ai_update_proposal()
        bad_live["sources"] = [
            {
                "id": "PMID:8643494",
                "kind": "primary_research",
                "citation": "Nikolov DB et al. Wrong Year 2021",
                "role": "supports_mechanism",
                "metadata_checked": "2026-12-03",
                "checked_against": "Europe PMC",
            },
            {
                "id": "PMID:99999999",
                "kind": "review",
                "citation": "Fabricated Paper 2024",
                "role": "supports_definition",
                "metadata_checked": "2026-12-03",
                "checked_against": "Europe PMC",
            },
            {
                "id": "DOI:10.9999/missing",
                "kind": "review",
                "citation": "Missing DOI Paper 2024",
                "role": "background_context",
                "metadata_checked": "2026-12-03",
                "checked_against": "Crossref",
            },
        ]
        bad_live["xrefs"] = [
            {
                "db": "SO",
                "id": "SO:0000999",
                "label": "obsolete_term",
                "relation": "exact",
                "verified_date": "2026-12-03",
                "checked_against": "EBI OLS4",
            }
        ]
        bad_rep = verify_claims.verify_proposal(bad_live, self.ctx, live=True, fetcher=mock_fetcher)
        self.assertFalse(bad_rep["valid"])
        self.assertFalse(bad_rep["checks"]["live_registries"]["ok"])
        self.assertEqual(bad_rep["review_risk"]["tier"], "P1")
        live_errs = "\n".join(bad_rep["checks"]["live_registries"]["errors"])
        self.assertIn("publication year 1996 does not match", live_errs)
        self.assertIn("PMID:99999999 not found", live_errs)
        self.assertIn("DOI:10.9999/missing not found", live_errs)
        self.assertIn("is obsolete in EBI OLS4", live_errs)

        # 3. Safety-flagged targets never trigger outbound live API requests
        flagged_id = next(rec["id"] for rec in self.ctx["elements"] if rec.get("safety_flags"))
        calls_before = len(calls)
        flagged_live = {
            "schema_version": "1.0.0",
            "proposal_id": "prop-flagged-no-live",
            "submitted_at": "2026-12-03",
            "claim_type": "update_record",
            "claimant": {"id": "orcid:0000-0002-1825-0097", "name": "Dr. Elena Vance", "mode": "human"},
            "target_id": flagged_id,
            "claim_summary": "Verify flagged record skips live network requests even under --live.",
            "rationale": "Safety-flagged records must remain strictly isolated from external queries.",
            "proposed_changes": {"safety_flags": [], "sources": _base_sources()},
        }
        fl_rep = verify_claims.verify_proposal(flagged_live, self.ctx, live=True, fetcher=mock_fetcher)
        self.assertFalse(fl_rep["valid"])
        self.assertEqual(len(calls), calls_before, "live lookups must not execute on safety-flagged targets")

    def test_cli_end_to_end_and_catalog_dogfood(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            ok_file = tmp / "ok.json"
            ok_file.write_text(json.dumps(_valid_ai_update_proposal()), encoding="utf-8")
            out_file = tmp / "report.json"

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = verify_claims.main([str(ok_file), "--out", str(out_file)])
            self.assertEqual(rc, 0)
            written = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(written["summary"]["passed"], 1)
            self.assertEqual(written["summary"]["failed"], 0)

            bad_prop = _valid_ai_update_proposal()
            bad_prop["proposed_changes"]["needs_verification"] = False
            bad_file = tmp / "bad.json"
            bad_file.write_text(json.dumps({"proposals": [bad_prop]}), encoding="utf-8")
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = verify_claims.main([str(bad_file), "--compact"])
            self.assertEqual(rc2, 1)
            parsed = json.loads(buf2.getvalue())
            self.assertEqual(parsed["summary"]["failed"], 1)

            # Invalid JSON returns exit code 2
            broken = tmp / "broken.json"
            broken.write_text("{not-json", encoding="utf-8")
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                rc3 = verify_claims.main([str(broken)])
            self.assertEqual(rc3, 2)

        # Dogfood CLI against all migrated catalog records
        cat_buf = io.StringIO()
        with redirect_stdout(cat_buf):
            rc_cat = verify_claims.main(["--catalog", "--migrated-only", "--compact"])
        self.assertEqual(rc_cat, 0)
        cat_report = json.loads(cat_buf.getvalue())
        self.assertGreaterEqual(cat_report["summary"]["total"], 31)
        self.assertEqual(cat_report["summary"]["failed"], 0)


if __name__ == "__main__":
    unittest.main()
