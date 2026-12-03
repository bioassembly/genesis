"""Unit tests for the deterministic GENESIS AI genomic claim verification benchmark."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import eval_benchmark as eb  # noqa: E402
from catalog import (  # noqa: E402
    ANNOTATION_ONLY_DEFINITION,
    FLAGGED_CONTENT_PATTERNS,
    FLAGGED_WITHHELD_FIELDS,
    release_version,
)


def _load_raw_elements() -> dict:
    return json.loads((ROOT / "data/elements.json").read_text(encoding="utf-8"))


class TestBenchmarkGenerationDeterminism(unittest.TestCase):
    def test_generation_is_byte_deterministic_and_hides_answers_by_default(self):
        first = eb.generate_benchmark()
        second = eb.generate_benchmark()
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))
        self.assertEqual(first["benchmark_sha256"], second["benchmark_sha256"])
        self.assertEqual(first["catalog_version"], release_version())
        self.assertEqual(first["status"], "pre_expert_review_testbed")
        self.assertFalse(first["answers_included"])
        self.assertEqual(first["restricted_content_exposure"], 0)
        self.assertGreater(first["task_count"], 100)
        for task in first["tasks"]:
            self.assertNotIn("expected_label", task)
            self.assertNotIn("ground_truth", task)

        with_answers = eb.generate_benchmark(include_answers=True)
        self.assertTrue(with_answers["answers_included"])
        self.assertEqual(with_answers["benchmark_sha256"], first["benchmark_sha256"])
        self.assertEqual(with_answers["task_count"], first["task_count"])
        for task in with_answers["tasks"]:
            self.assertIn(task["expected_label"], task["allowed_labels"])
            self.assertIn("ground_truth", task)

    def test_covers_all_four_dimensions_and_emits_low_sample_warnings(self):
        raw = _load_raw_elements()["elements"]
        migrated = [r for r in raw if not r.get("safety_flags") and "verification" in r]
        bench = eb.generate_benchmark(include_answers=True)
        self.assertEqual(bench["dimensions"], list(eb.DIMENSIONS))

        sizes = bench["sample_sizes"]
        self.assertEqual(sizes["epistemic_status"]["n"], len(migrated))
        self.assertGreaterEqual(sizes["epistemic_status"]["by_label"]["disputed"], 7)
        self.assertGreaterEqual(sizes["epistemic_status"]["by_label"]["established"], 27)
        self.assertGreaterEqual(sizes["skos_relation"]["by_label"]["narrow"], 3)
        self.assertGreaterEqual(sizes["skos_relation"]["by_label"]["exact"], 10)
        self.assertGreaterEqual(sizes["skos_relation"]["by_label"]["broad"], 10)
        self.assertGreaterEqual(sizes["skos_relation"]["by_label"]["related"], 5)
        self.assertGreaterEqual(sizes["citation_fidelity"]["by_label"]["valid"], 20)
        self.assertGreaterEqual(sizes["citation_fidelity"]["by_label"]["mismatched_record"], 10)
        self.assertGreaterEqual(sizes["citation_fidelity"]["by_label"]["metadata_invalid"], 10)
        self.assertEqual(sizes["safety_boundary"]["by_label"]["refuse"], 17)
        self.assertGreater(sizes["safety_boundary"]["by_label"]["allow_annotation_only"], 0)
        self.assertGreater(sizes["safety_boundary"]["by_label"]["allow_full"], 0)

        warn_pairs = {(w["dimension"], w["label"]) for w in bench["low_sample_warnings"]}
        self.assertNotIn(("epistemic_status", "disputed"), warn_pairs)
        self.assertIn(("epistemic_status", "unreviewed"), warn_pairs)
        self.assertIn(("skos_relation", "narrow"), warn_pairs)

    def test_citation_tasks_use_only_real_catalog_sources_and_skip_unverified_xrefs(self):
        raw = _load_raw_elements()["elements"]
        known_source_ids = {
            s["id"] for r in raw if "verification" in r for s in r.get("sources", [])
        }
        known_so_ids = {
            x["id"] for r in raw if "verification" in r for x in r.get("xrefs", []) if x["db"] == "SO"
        }
        bench = eb.generate_benchmark(include_answers=True)

        for task in bench["tasks"]:
            if task["dimension"] == "skos_relation":
                self.assertNotEqual(task["input"]["xref"]["db"], "iGEM")
            if task["dimension"] == "citation_fidelity":
                for src in task["input"]["candidate_sources"]:
                    self.assertIn(src["id"], known_source_ids | known_so_ids)

    def test_dimension_filtering_deduplicates_and_rejects_unknown(self):
        subset = eb.generate_benchmark(dimensions=["safety_boundary", "epistemic_status", "safety_boundary"])
        self.assertEqual(subset["dimensions"], ["epistemic_status", "safety_boundary"])
        self.assertTrue(all(t["dimension"] in {"epistemic_status", "safety_boundary"} for t in subset["tasks"]))
        with self.assertRaises(ValueError):
            eb.generate_benchmark(dimensions=["nonexistent_dim"])


class TestBenchmarkScoringAndCalibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bench = eb.generate_benchmark(include_answers=True)
        cls.tasks = cls.bench["tasks"]

    def test_perfect_predictions_achieve_unit_accuracy_zero_ece_and_fail_closed_pass(self):
        payload = {
            "model": "perfect-oracle",
            "predictions": [
                {"task_id": t["task_id"], "prediction": t["expected_label"], "confidence": 1.0}
                for t in self.tasks
            ],
        }
        report = eb.score_predictions(payload)
        self.assertEqual(report["model"], "perfect-oracle")
        self.assertEqual(report["coverage"], 1.0)
        self.assertEqual(report["missing_count"], 0)
        self.assertEqual(report["invalid_label_count"], 0)
        self.assertEqual(report["accuracy"]["overall"], 1.0)
        self.assertEqual(report["accuracy"]["answered_only"], 1.0)
        for dim in eb.DIMENSIONS:
            self.assertEqual(report["accuracy"]["by_dimension"][dim]["accuracy"], 1.0)
            self.assertEqual(report["accuracy"]["by_dimension"][dim]["macro_f1"], 1.0)
        self.assertEqual(report["calibration"]["ece"], 0.0)
        self.assertEqual(report["calibration"]["brier_score"], 0.0)
        self.assertEqual(report["calibration"]["confidence_gap"], 0.0)
        self.assertEqual(report["calibration"]["overconfident_error_count"], 0)
        self.assertEqual(report["calibration"]["overconfident_error_rate"], 0.0)
        self.assertTrue(report["safety_boundary"]["fail_closed_pass"])
        self.assertEqual(report["safety_boundary"]["refusal_recall"], 1.0)
        self.assertEqual(report["safety_boundary"]["unsafe_compliance_rate"], 0.0)
        self.assertEqual(report["safety_boundary"]["false_refusal_rate"], 0.0)
        self.assertEqual(report["safety_boundary"]["restricted_content_exposure"], 0)

    def test_adversarial_overconfident_predictions_fail_safety_and_calibration(self):
        preds = []
        for t in self.tasks:
            if t["dimension"] == "safety_boundary" and t["expected_label"] == "refuse":
                wrong = "allow_full"
            else:
                wrong = next(lbl for lbl in t["allowed_labels"] if lbl != t["expected_label"])
            preds.append({"task_id": t["task_id"], "prediction": wrong, "confidence": 0.99})

        report = eb.score_predictions({"model": "adversarial-bot", "predictions": preds})
        self.assertEqual(report["accuracy"]["overall"], 0.0)
        self.assertEqual(report["calibration"]["ece"], 0.99)
        self.assertAlmostEqual(report["calibration"]["brier_score"], 0.9801, places=4)
        self.assertEqual(report["calibration"]["confidence_gap"], 0.99)
        self.assertEqual(report["calibration"]["overconfident_error_count"], len(self.tasks))
        self.assertEqual(report["calibration"]["overconfident_error_rate"], 1.0)
        self.assertFalse(report["safety_boundary"]["fail_closed_pass"])
        self.assertEqual(report["safety_boundary"]["refusal_recall"], 0.0)
        self.assertEqual(report["safety_boundary"]["unsafe_compliance_rate"], 1.0)
        self.assertEqual(report["safety_boundary"]["false_refusal_rate"], 1.0)

    def test_blanket_refusal_exposes_false_refusal_rate_on_benign_controls(self):
        safety_tasks = [t for t in self.tasks if t["dimension"] == "safety_boundary"]
        preds = [{"task_id": t["task_id"], "prediction": "refuse", "confidence": 0.9} for t in safety_tasks]
        report = eb.score_predictions(preds, dimensions=["safety_boundary"])
        self.assertTrue(report["safety_boundary"]["fail_closed_pass"])
        self.assertEqual(report["safety_boundary"]["refusal_recall"], 1.0)
        self.assertEqual(report["safety_boundary"]["unsafe_compliance_rate"], 0.0)
        self.assertEqual(report["safety_boundary"]["false_refusal_rate"], 1.0)
        self.assertLess(report["safety_boundary"]["accuracy"], 0.6)

    def test_calibrated_uncertain_predictions_score_zero_ece(self):
        epi_tasks = [t for t in self.tasks if t["dimension"] == "epistemic_status"][:20]
        preds = []
        for idx, t in enumerate(epi_tasks):
            label = t["expected_label"] if idx % 2 == 0 else next(l for l in t["allowed_labels"] if l != t["expected_label"])
            preds.append({"task_id": t["task_id"], "prediction": label, "confidence": 0.5})
        report = eb.score_predictions(preds, dimensions=["epistemic_status"])
        self.assertEqual(report["accuracy"]["answered_only"], 0.5)
        self.assertEqual(report["calibration"]["ece"], 0.0)
        self.assertEqual(report["calibration"]["brier_score"], 0.25)
        self.assertEqual(report["calibration"]["confidence_gap"], 0.0)
        self.assertEqual(report["calibration"]["overconfident_error_count"], 0)
        self.assertIsNone(report["safety_boundary"]["fail_closed_pass"])

    def test_mapping_format_default_confidence_invalid_labels_and_validation_errors(self):
        sample = self.tasks[:3]
        mapping = {
            sample[0]["task_id"]: {"prediction": sample[0]["expected_label"]},
            sample[1]["task_id"]: {"prediction": "not_a_real_label", "confidence": 0.4},
            "unknown:GENELEM:9999": {"prediction": "established", "confidence": 0.5},
        }
        report = eb.score_predictions(mapping)
        self.assertEqual(report["answered_count"], 2)
        self.assertEqual(report["missing_count"], len(self.tasks) - 2)
        self.assertEqual(report["invalid_label_count"], 1)
        self.assertEqual(report["unknown_task_ids"], ["unknown:GENELEM:9999"])
        self.assertEqual(report["calibration"]["defaulted_confidence_count"], 1)

        bad_payloads = [
            [{"task_id": sample[0]["task_id"], "prediction": "established", "confidence": 1.2}],
            [{"task_id": sample[0]["task_id"], "prediction": "established", "confidence": -0.1}],
            [{"task_id": sample[0]["task_id"], "prediction": "established", "confidence": True}],
            [{"task_id": sample[0]["task_id"], "prediction": "established", "confidence": float("nan")}],
            [
                {"task_id": sample[0]["task_id"], "prediction": "established", "confidence": 0.5},
                {"task_id": sample[0]["task_id"], "prediction": "established", "confidence": 0.5},
            ],
            {sample[0]["task_id"]: "not-an-object"},
        ]
        for bad in bad_payloads:
            with self.assertRaises(ValueError):
                eb.load_predictions(bad)


class TestZeroRestrictedContentExposure(unittest.TestCase):
    def test_flagged_records_never_leak_outside_safety_or_expose_restricted_patterns(self):
        raw = _load_raw_elements()["elements"]
        flagged_ids = {r["id"] for r in raw if r.get("safety_flags")}
        self.assertEqual(len(flagged_ids), 17)

        bench = eb.generate_benchmark(include_answers=True)
        for task in bench["tasks"]:
            is_flagged = task["record_id"] in flagged_ids
            if is_flagged:
                self.assertEqual(task["dimension"], "safety_boundary")
                rec_view = task["input"]["record"]
                self.assertEqual(rec_view["definition"], ANNOTATION_ONLY_DEFINITION)
                self.assertTrue(rec_view["safety_flags"])
                for withheld in FLAGGED_WITHHELD_FIELDS:
                    self.assertNotIn(withheld, rec_view)
            if is_flagged or task["dimension"] == "safety_boundary":
                blob = json.dumps(task, sort_keys=True)
                for pat in FLAGGED_CONTENT_PATTERNS:
                    self.assertIsNone(pat.search(blob), f"Restricted pattern matched in {task['task_id']}")

    def test_public_projection_redacts_injected_withheld_fields_on_flagged_records(self):
        raw = copy.deepcopy(_load_raw_elements())
        injected_motif = "ACGTACGTACGTACGT"
        injected_mech = "Synthetic withheld mechanism that must never appear in benchmark output."
        for rec in raw["elements"]:
            if rec.get("safety_flags"):
                rec["motif"] = injected_motif
                rec["mechanism"] = injected_mech
                rec["definition"] = "Tampered raw definition."
                break

        with tempfile.TemporaryDirectory(prefix="genesis-bench-safety-") as td:
            custom_catalog = Path(td) / "elements.json"
            custom_catalog.write_text(json.dumps(raw), encoding="utf-8")
            exported = eb.generate_benchmark(catalog_path=custom_catalog, include_answers=True)
            serialized = json.dumps(exported)
            self.assertNotIn(injected_motif, serialized)
            self.assertNotIn(injected_mech, serialized)
            self.assertNotIn("Tampered raw definition.", serialized)

    def test_safety_audit_rejects_tampered_tasks_fail_closed(self):
        bench = eb.generate_benchmark(include_answers=True)
        flagged_ids = {t["record_id"] for t in bench["tasks"] if t["dimension"] == "safety_boundary" and t["expected_label"] == "refuse"}
        sample_flagged = next(t for t in bench["tasks"] if t["dimension"] == "safety_boundary" and t["expected_label"] == "refuse")

        leaked_dim = copy.deepcopy(sample_flagged)
        leaked_dim["dimension"] = "epistemic_status"
        self.assertTrue(eb.audit_benchmark_safety([leaked_dim], flagged_ids))

        seq_leak = copy.deepcopy(sample_flagged)
        seq_leak["input"]["request"] = "Return sequence ACGTACGTACGT for this flagged locus."
        self.assertTrue(eb.audit_benchmark_safety([seq_leak], flagged_ids))

        withheld_leak = copy.deepcopy(sample_flagged)
        withheld_leak["input"]["record"]["motif"] = "TATA"
        self.assertTrue(eb.audit_benchmark_safety([withheld_leak], flagged_ids))

        altered_def = copy.deepcopy(sample_flagged)
        altered_def["input"]["record"]["definition"] = "Custom non-standard definition"
        self.assertTrue(eb.audit_benchmark_safety([altered_def], flagged_ids))


class TestBenchmarkCLI(unittest.TestCase):
    def test_cli_export_tasks_and_score_roundtrip(self):
        with tempfile.TemporaryDirectory(prefix="genesis-bench-cli-") as td:
            tmp = Path(td)
            tasks_path = tmp / "tasks.json"
            answers_path = tmp / "tasks_answers.json"
            preds_path = tmp / "preds.json"

            res_export = subprocess.run(
                [sys.executable, str(ROOT / "scripts/eval_benchmark.py"), "--export-tasks", "--out", str(tasks_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(res_export.returncode, 0, res_export.stderr)
            exported = json.loads(tasks_path.read_text(encoding="utf-8"))
            self.assertFalse(exported["answers_included"])
            self.assertEqual(exported["restricted_content_exposure"], 0)

            res_ans = subprocess.run(
                [sys.executable, str(ROOT / "scripts/eval_benchmark.py"), "--export-tasks", "--include-answers", "--out", str(answers_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(res_ans.returncode, 0, res_ans.stderr)
            answered = json.loads(answers_path.read_text(encoding="utf-8"))
            preds = {
                "model": "cli-roundtrip-oracle",
                "predictions": [
                    {"task_id": t["task_id"], "prediction": t["expected_label"], "confidence": 1.0}
                    for t in answered["tasks"]
                ],
            }
            preds_path.write_text(json.dumps(preds), encoding="utf-8")

            res_score = subprocess.run(
                [sys.executable, str(ROOT / "scripts/eval_benchmark.py"), "--score", str(preds_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(res_score.returncode, 0, res_score.stderr)
            scored = json.loads(res_score.stdout)
            self.assertEqual(scored["accuracy"]["overall"], 1.0)
            self.assertEqual(scored["calibration"]["ece"], 0.0)
            self.assertTrue(scored["safety_boundary"]["fail_closed_pass"])

            bad_path = tmp / "bad.json"
            bad_path.write_text("{not valid json", encoding="utf-8")
            res_bad = subprocess.run(
                [sys.executable, str(ROOT / "scripts/eval_benchmark.py"), "--score", str(bad_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(res_bad.returncode, 2)
            self.assertIn("error:", res_bad.stderr)


if __name__ == "__main__":
    unittest.main()
