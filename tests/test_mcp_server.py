"""Unit tests for the zero-dependency GENESIS JSON-RPC 2.0 stdio MCP server."""

import copy
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import audit_governance  # noqa: E402
import mcp_server  # noqa: E402
from catalog import (  # noqa: E402
    ANNOTATION_ONLY_DEFINITION,
    public_projection,
    release_version,
)
from schema_checks import schema_errors  # noqa: E402


def _rpc(req_id, method, params=None):
    msg = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        msg["params"] = params
    return msg


def _call_tool(server, req_id, name, arguments=None):
    return server.handle_message(
        _rpc(req_id, "tools/call", {"name": name, "arguments": arguments or {}})
    )


def _valid_ai_proposal():
    return {
        "schema_version": "1.0.0",
        "proposal_id": "mcp-test-update-0001",
        "submitted_at": "2026-12-03T12:00:00Z",
        "claim_type": "update_record",
        "target_id": "GENELEM:0001",
        "target_release": release_version(),
        "claimant": {
            "id": "agent-test-01",
            "name": "GENESIS MCP Verification Test Agent",
            "mode": "agent_assisted",
            "model": "test-model",
        },
        "claim_summary": "Update notes on TATA box core promoter record with explicit lineage caveat.",
        "rationale": "Preserves verified sources, xrefs, and AI-assisted status while checking offline verification through MCP.",
        "proposed_changes": {
            "notes": "Offline MCP verification smoke check.",
        },
    }


class TestMCPProtocolHandshakeAndErrors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = mcp_server.GenesisMCPServer()

    def test_initialize_handshake_and_version_negotiation(self):
        self.assertIn("2025-11-25", mcp_server.SUPPORTED_PROTOCOL_VERSIONS)
        resp_latest = self.server.handle_message(
            _rpc(
                100,
                "initialize",
                {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "test-client-2025-11", "version": "1.0"},
                },
            )
        )
        self.assertEqual(resp_latest["result"]["protocolVersion"], "2025-11-25")

        resp = self.server.handle_message(
            _rpc(
                1,
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "test-client", "version": "1.0"},
                },
            )
        )
        self.assertEqual(resp["jsonrpc"], "2.0")
        self.assertEqual(resp["id"], 1)
        result = resp["result"]
        self.assertEqual(result["protocolVersion"], "2025-06-18")
        self.assertEqual(result["serverInfo"]["name"], "genesis-mcp")
        self.assertEqual(result["serverInfo"]["version"], release_version())
        self.assertIn("tools", result["capabilities"])

        fallback = self.server.handle_message(
            _rpc(2, "initialize", {"protocolVersion": "2099-01-01"})
        )
        self.assertEqual(
            fallback["result"]["protocolVersion"], mcp_server.DEFAULT_PROTOCOL_VERSION
        )

    def test_notifications_produce_no_response_and_ping_succeeds(self):
        notif = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        self.assertIsNone(self.server.handle_message(notif))
        ping = self.server.handle_message(_rpc("p1", "ping"))
        self.assertEqual(ping, {"jsonrpc": "2.0", "id": "p1", "result": {}})

    def test_tools_list_declares_five_read_only_tools(self):
        resp = self.server.handle_message(_rpc(3, "tools/list"))
        tools = resp["result"]["tools"]
        names = [tool["name"] for tool in tools]
        self.assertEqual(
            names,
            [
                "search_elements",
                "get_element",
                "scan_motifs",
                "verify_claim_proposal",
                "get_review_queue",
            ],
        )
        for tool in tools:
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertIs(tool["inputSchema"]["additionalProperties"], False)
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["annotations"]["destructiveHint"])
            self.assertFalse(tool["annotations"]["openWorldHint"])

    def test_jsonrpc_protocol_error_codes(self):
        invalid_obj = self.server.handle_message(["not", "an", "object"])
        self.assertEqual(invalid_obj["error"]["code"], mcp_server.INVALID_REQUEST)

        bad_ver = self.server.handle_message({"jsonrpc": "1.0", "id": 1, "method": "ping"})
        self.assertEqual(bad_ver["error"]["code"], mcp_server.INVALID_REQUEST)

        bool_id = self.server.handle_message({"jsonrpc": "2.0", "id": True, "method": "ping"})
        self.assertEqual(bool_id["error"]["code"], mcp_server.INVALID_REQUEST)

        unknown_method = self.server.handle_message(_rpc(4, "resources/read"))
        self.assertEqual(unknown_method["error"]["code"], mcp_server.METHOD_NOT_FOUND)

        unknown_tool = _call_tool(self.server, 5, "nonexistent_tool", {})
        self.assertEqual(unknown_tool["error"]["code"], mcp_server.INVALID_PARAMS)

        bad_args = self.server.handle_message(
            _rpc(6, "tools/call", {"name": "get_element", "arguments": ["bad"]})
        )
        self.assertEqual(bad_args["error"]["code"], mcp_server.INVALID_PARAMS)

    def test_stdio_stream_and_parse_error_handling(self):
        lines = [
            json.dumps(_rpc(1, "initialize", {"protocolVersion": "2024-11-05"})),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            "",
            "{invalid json",
            json.dumps(_rpc(2, "tools/list")),
        ]
        out = io.StringIO()
        rc = self.server.run_stdio(io.StringIO("\n".join(lines) + "\n"), out)
        self.assertEqual(rc, 0)
        responses = [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]
        # Notification produces no response -> exactly 3 responses.
        self.assertEqual(len(responses), 3)
        self.assertEqual(responses[0]["id"], 1)
        self.assertEqual(responses[0]["result"]["protocolVersion"], "2024-11-05")
        self.assertEqual(responses[1]["error"]["code"], mcp_server.PARSE_ERROR)
        self.assertEqual(responses[2]["id"], 2)
        self.assertEqual(len(responses[2]["result"]["tools"]), 5)

    def test_subprocess_stdio_roundtrip(self):
        payload = "\n".join(
            [
                json.dumps(_rpc(1, "initialize", {"protocolVersion": "2025-03-26"})),
                json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
                json.dumps(
                    _rpc(2, "tools/call", {"name": "get_element", "arguments": {"id": "GENELEM:0001"}})
                ),
            ]
        ) + "\n"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts/mcp_server.py")],
            input=payload,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertEqual(proc.stderr, "")
        responses = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(responses), 2)
        self.assertEqual(responses[0]["result"]["serverInfo"]["name"], "genesis-mcp")
        self.assertFalse(responses[1]["result"]["isError"])
        self.assertEqual(
            responses[1]["result"]["structuredContent"]["record"]["id"], "GENELEM:0001"
        )


class TestMCPToolExecution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = mcp_server.GenesisMCPServer()
        cls.raw_elements = json.loads(
            (ROOT / "data/elements.json").read_text(encoding="utf-8")
        )["elements"]
        cls.raw_by_id = {rec["id"]: rec for rec in cls.raw_elements}
        cls.public_schema = json.loads(
            (ROOT / "schema/public_record.schema.json").read_text(encoding="utf-8")
        )

    def test_search_elements_ranking_facets_and_pagination(self):
        resp = _call_tool(self.server, 10, "search_elements", {"query": "TATA box", "limit": 5})
        self.assertFalse(resp["result"]["isError"])
        data = resp["result"]["structuredContent"]
        self.assertGreaterEqual(data["total_matches"], 1)
        self.assertEqual(data["results"][0]["id"], "GENELEM:0001")
        # Text content matches structuredContent JSON.
        parsed_text = json.loads(resp["result"]["content"][0]["text"])
        self.assertEqual(parsed_text, data)

        disputed = _call_tool(
            self.server,
            11,
            "search_elements",
            {"epistemic_status": "disputed", "include_safety_flagged": False, "limit": 20},
        )["result"]["structuredContent"]
        self.assertGreaterEqual(disputed["total_matches"], 1)
        for item in disputed["results"]:
            self.assertEqual(item["epistemic_status"], "disputed")
            self.assertEqual(item["safety_flags"], [])

        paged = _call_tool(
            self.server, 12, "search_elements", {"category": "C", "limit": 2, "offset": 1}
        )["result"]["structuredContent"]
        self.assertEqual(paged["returned"], 2)
        self.assertEqual(paged["offset"], 1)
        for item in paged["results"]:
            self.assertEqual(item["category"], "C")

        bad_cat = _call_tool(self.server, 13, "search_elements", {"category": "Z"})
        self.assertTrue(bad_cat["result"]["isError"])

    def test_search_elements_origin_enum_supports_natural_and_synthetic(self):
        expected_origins = ("natural", "synthetic", "natural_and_synthetic")
        self.assertEqual(mcp_server.VALID_ORIGINS, expected_origins)

        proposal_schema = json.loads(
            (ROOT / "schema/claim_proposal.schema.json").read_text(encoding="utf-8")
        )
        schema_origins = tuple(
            proposal_schema["properties"]["proposed_element"]["properties"]["natural_vs_synthetic"]["enum"]
        )
        self.assertEqual(mcp_server.VALID_ORIGINS, schema_origins)

        tools = self.server.handle_message(_rpc(14, "tools/list"))["result"]["tools"]
        search_tool = next(t for t in tools if t["name"] == "search_elements")
        self.assertEqual(
            tuple(search_tool["inputSchema"]["properties"]["natural_vs_synthetic"]["enum"]),
            expected_origins,
        )

        # Reject legacy 'both' origin value and accept 'natural_and_synthetic'.
        bad_origin = _call_tool(self.server, 15, "search_elements", {"natural_vs_synthetic": "both"})
        self.assertTrue(bad_origin["result"]["isError"])

        live_ok = _call_tool(
            self.server, 16, "search_elements", {"natural_vs_synthetic": "natural_and_synthetic"}
        )
        self.assertFalse(live_ok["result"]["isError"])

        # Synthetic catalog fixture verifies natural_and_synthetic filtering returns exact match.
        rec_nat = copy.deepcopy(self.raw_by_id["GENELEM:0001"])
        rec_syn = copy.deepcopy(next(r for r in self.raw_elements if r["natural_vs_synthetic"] == "synthetic"))
        rec_hybrid = copy.deepcopy(self.raw_by_id["GENELEM:0001"])
        rec_hybrid["id"] = "GENELEM:9901"
        rec_hybrid["name"] = "Hybrid natural and synthetic promoter element"
        rec_hybrid["natural_vs_synthetic"] = "natural_and_synthetic"
        with tempfile.TemporaryDirectory(prefix="genesis-mcp-origin-") as td:
            cat_path = Path(td) / "elements.json"
            cat_path.write_text(
                json.dumps(
                    {
                        "_meta": {"version": release_version(), "count": 3},
                        "elements": [rec_nat, rec_syn, rec_hybrid],
                    }
                ),
                encoding="utf-8",
            )
            srv = mcp_server.GenesisMCPServer(catalog_path=cat_path)
            filtered = _call_tool(
                srv, 17, "search_elements", {"natural_vs_synthetic": "natural_and_synthetic"}
            )
            self.assertFalse(filtered["result"]["isError"])
            data = filtered["result"]["structuredContent"]
            self.assertEqual(data["total_matches"], 1)
            self.assertEqual(data["results"][0]["id"], "GENELEM:9901")
            self.assertEqual(data["results"][0]["natural_vs_synthetic"], "natural_and_synthetic")

    def test_get_element_projection_context_and_errors(self):
        resp = _call_tool(
            self.server,
            20,
            "get_element",
            {"id": "genelem_0001", "include_jsonld_context": True},
        )
        self.assertFalse(resp["result"]["isError"])
        data = resp["result"]["structuredContent"]
        self.assertEqual(data["@context"], mcp_server.CONTEXT_JSONLD_URL)
        self.assertFalse(data["annotation_only"])
        self.assertEqual(data["record"], public_projection(self.raw_by_id["GENELEM:0001"]))
        self.assertEqual(
            list(schema_errors(data["record"], self.public_schema, "GENELEM:0001")),
            [],
        )

        missing = _call_tool(self.server, 21, "get_element", {"id": "GENELEM:9999"})
        self.assertTrue(missing["result"]["isError"])
        malformed = _call_tool(self.server, 22, "get_element", {"id": "NOT_AN_ID"})
        self.assertTrue(malformed["result"]["isError"])

    def test_scan_motifs_forward_reverse_rna_mismatch_and_validation(self):
        # TATAAAAG matches GENELEM:0001 (TATAWAAR) at 1-based position 3 on forward strand.
        fwd = _call_tool(
            self.server,
            30,
            "scan_motifs",
            {"sequence": "GCTATAAAAGAA", "both_strands": False},
        )["result"]["structuredContent"]
        self.assertTrue(fwd["safety_flagged_excluded"])
        expected_indexed = sum(
            1
            for rec in self.raw_elements
            if not rec.get("safety_flags")
            and mcp_server.IUPAC_MOTIF_RE.fullmatch((rec.get("motif") or "").strip())
        )
        self.assertEqual(fwd["motifs_indexed"], expected_indexed)
        tata_fwd = next(m for m in fwd["matches"] if m["id"] == "GENELEM:0001")
        self.assertEqual(tata_fwd["forward_hits"][0]["position"], 3)
        self.assertEqual(tata_fwd["forward_hits"][0]["end"], 10)
        self.assertEqual(tata_fwd["forward_hits"][0]["mismatches"], 0)
        self.assertEqual(tata_fwd["reverse_hits"], [])

        # Reverse complement of GCTATAAAAGAA is TTCTTTTATAGC; CTTTTATA sits at 1-based pos 3..10.
        rev_both = _call_tool(
            self.server,
            31,
            "scan_motifs",
            {"sequence": "TTCTTTTATAGC", "both_strands": True},
        )["result"]["structuredContent"]
        tata_rev = next(m for m in rev_both["matches"] if m["id"] == "GENELEM:0001")
        self.assertEqual(tata_rev["reverse_hits"][0]["position"], 3)
        self.assertEqual(tata_rev["reverse_hits"][0]["end"], 10)
        self.assertEqual(tata_rev["reverse_hits"][0]["strand"], "-")
        self.assertEqual(tata_rev["reverse_hits"][0]["matched_sequence"], "CTTTTATA")

        # RNA U is normalized to T.
        rna = _call_tool(
            self.server,
            32,
            "scan_motifs",
            {"sequence": "GCUAUAAAAGAA", "both_strands": False},
        )["result"]["structuredContent"]
        self.assertTrue(any(m["id"] == "GENELEM:0001" for m in rna["matches"]))

        # Tolerant 1-mismatch scan finds TATACAAG against TATAWAAR.
        mm = _call_tool(
            self.server,
            33,
            "scan_motifs",
            {"sequence": "GCTATACAAGAA", "both_strands": False, "max_mismatches": 1},
        )["result"]["structuredContent"]
        tata_mm = next(m for m in mm["matches"] if m["id"] == "GENELEM:0001")
        self.assertEqual(tata_mm["forward_hits"][0]["position"], 3)
        self.assertEqual(tata_mm["forward_hits"][0]["mismatches"], 1)

        # Reject invalid characters and oversized input.
        self.assertTrue(
            _call_tool(self.server, 34, "scan_motifs", {"sequence": "ACGTXYZ"})["result"]["isError"]
        )
        self.assertTrue(
            _call_tool(self.server, 35, "scan_motifs", {"sequence": "A" * 20001})["result"]["isError"]
        )

    def test_verify_claim_proposal_offline_and_anti_fabrication(self):
        ok_resp = _call_tool(
            self.server, 40, "verify_claim_proposal", {"proposal": _valid_ai_proposal()}
        )
        self.assertFalse(ok_resp["result"]["isError"])
        rep = ok_resp["result"]["structuredContent"]
        self.assertTrue(rep["valid"])
        self.assertTrue(rep["offline_only"])
        self.assertFalse(rep["checks"]["live_registries"]["enabled"])
        self.assertEqual(rep["review_risk"]["tier"], "P2")

        # Agent attempting to self-approve expert_review must fail anti-fabrication.
        bad_prop = _valid_ai_proposal()
        bad_prop["proposal_id"] = "mcp-test-bad-expert-0001"
        bad_prop["proposed_changes"] = {
            "needs_verification": False,
            "verification": {
                **self.raw_by_id["GENELEM:0001"]["verification"],
                "expert_review": "reviewed",
                "expert_reviewer": "AI Reviewer Bot",
                "expert_review_date": "2026-12-03",
            },
        }
        bad_rep = _call_tool(
            self.server, 41, "verify_claim_proposal", {"proposal": bad_prop}
        )["result"]["structuredContent"]
        self.assertFalse(bad_rep["valid"])
        self.assertFalse(bad_rep["checks"]["anti_fabrication"]["ok"])
        self.assertEqual(bad_rep["review_risk"]["tier"], "P1")

    def test_get_review_queue_matches_governance_auditor(self):
        resp = _call_tool(
            self.server,
            50,
            "get_review_queue",
            {"tiers": ["P0", "P1"], "limit": 5},
        )
        self.assertFalse(resp["result"]["isError"])
        mcp_queue = resp["result"]["structuredContent"]
        direct_queue = audit_governance.build_review_queue(
            tiers=["P0", "P1"], limit=5, check_live=False
        )
        self.assertEqual(mcp_queue, direct_queue)
        self.assertEqual(mcp_queue["summary"]["safety_flagged_records"], 17)
        self.assertEqual(mcp_queue["summary"]["tier_counts"]["P0"], 17)
        self.assertEqual(mcp_queue["review_queue"]["P0"]["returned"], 5)

        bad_tier = _call_tool(self.server, 51, "get_review_queue", {"tiers": ["P9"]})
        self.assertTrue(bad_tier["result"]["isError"])


class TestMCPSafetyRedactionParity(unittest.TestCase):
    def test_all_live_flagged_records_match_public_projection(self):
        server = mcp_server.GenesisMCPServer()
        raw_elements = json.loads(
            (ROOT / "data/elements.json").read_text(encoding="utf-8")
        )["elements"]
        flagged = [rec for rec in raw_elements if rec.get("safety_flags")]
        self.assertEqual(len(flagged), 17)
        indexed_motif_ids = {item["id"] for item in server._motif_index}

        for rec in flagged:
            self.assertNotIn(rec["id"], indexed_motif_ids)
            data = _call_tool(server, rec["id"], "get_element", {"id": rec["id"]})["result"][
                "structuredContent"
            ]
            self.assertTrue(data["annotation_only"])
            self.assertEqual(data["record"], public_projection(rec))
            self.assertEqual(data["record"]["definition"], ANNOTATION_ONLY_DEFINITION)
            self.assertEqual(data["record"]["motif"], "")
            self.assertEqual(data["record"]["mechanism"], "")
            self.assertEqual(data["record"]["references"], "")
            self.assertEqual(data["record"]["sources"], [])
            self.assertEqual(data["record"]["xrefs"], [])
            self.assertEqual(data["record"]["databases"], {})

    def test_synthetic_flagged_canaries_never_leak_across_any_mcp_tool(self):
        canaries = [
            "ACGTTGCATGCA",
            "CANARY_SECRET_MECHANISM",
            "CANARY_SECRET_ROLE",
            "CANARY_SECRET_REF",
            "CANARY_SECRET_NOTE",
            "CANARY_SECRET_DEFINITION",
            "CANARY_SECRET_REV",
            "CANARY_SECRET_XREF",
        ]
        raw_elements = json.loads(
            (ROOT / "data/elements.json").read_text(encoding="utf-8")
        )["elements"]
        standard_rec = copy.deepcopy(raw_elements[0])
        flagged_rec = copy.deepcopy(
            next(rec for rec in raw_elements if rec["id"] == "GENELEM:0410")
        )
        # Deliberately violate source policy with restricted fields to verify fail-closed parity.
        flagged_rec.update(
            {
                "definition": "CANARY_SECRET_DEFINITION",
                "biological_role": "CANARY_SECRET_ROLE",
                "mechanism": "CANARY_SECRET_MECHANISM",
                "motif": "ACGTTGCATGCA",
                "length_range": "12-12",
                "references": "CANARY_SECRET_REF",
                "notes": "CANARY_SECRET_NOTE",
                "sources": [
                    {
                        "id": "PMID:8643494",
                        "kind": "primary_research",
                        "citation": "CANARY_SECRET_REF",
                        "role": "supports_mechanism",
                        "metadata_checked": "2026-11-29",
                        "checked_against": "Europe PMC",
                    }
                ],
                "xrefs": [
                    {
                        "db": "SO",
                        "id": "SO:0000174",
                        "label": "CANARY_SECRET_XREF",
                        "relation": "related",
                        "verified_date": "2026-11-29",
                        "checked_against": "EBI OLS4",
                    }
                ],
                "revisions": [{"date": "2026-12-03", "note": "CANARY_SECRET_REV"}],
            }
        )

        with tempfile.TemporaryDirectory(prefix="genesis-mcp-safety-") as td:
            cat_path = Path(td) / "elements.json"
            cat_path.write_text(
                json.dumps(
                    {
                        "_meta": {"version": release_version(), "count": 2},
                        "elements": [standard_rec, flagged_rec],
                    }
                ),
                encoding="utf-8",
            )
            server = mcp_server.GenesisMCPServer(catalog_path=cat_path)
            expected_pub = public_projection(flagged_rec)

            # 1. get_element: exact public_projection parity, zero canary leaks.
            got = _call_tool(server, 1, "get_element", {"id": "GENELEM:0410"})["result"][
                "structuredContent"
            ]
            self.assertTrue(got["annotation_only"])
            self.assertEqual(got["record"], expected_pub)
            got_blob = json.dumps(got)
            for token in canaries:
                self.assertNotIn(token, got_blob)

            # 2. search_elements: withheld canary strings never match; ID search returns redacted summary.
            for secret_query in ("CANARY_SECRET_MECHANISM", "ACGTTGCATGCA", "CANARY_SECRET_XREF"):
                hit = _call_tool(server, 2, "search_elements", {"query": secret_query})["result"][
                    "structuredContent"
                ]
                self.assertEqual(hit["total_matches"], 0)

            by_id = _call_tool(server, 3, "search_elements", {"query": "GENELEM:0410"})["result"][
                "structuredContent"
            ]
            self.assertEqual(by_id["total_matches"], 1)
            self.assertTrue(by_id["results"][0]["annotation_only"])
            self.assertEqual(by_id["results"][0]["motif"], "")
            self.assertEqual(by_id["results"][0]["definition"], ANNOTATION_ONLY_DEFINITION)
            by_id_blob = json.dumps(by_id)
            for token in canaries:
                self.assertNotIn(token, by_id_blob)

            # 3. scan_motifs: flagged motif is strictly excluded even on exact sequence match.
            scan = _call_tool(
                server,
                4,
                "scan_motifs",
                {"sequence": "AAAAACGTTGCATGCAAAAA", "both_strands": True, "max_mismatches": 1},
            )["result"]["structuredContent"]
            self.assertFalse(any(m["id"] == "GENELEM:0410" for m in scan["matches"]))
            scan_blob = json.dumps(scan)
            for token in canaries:
                self.assertNotIn(token, scan_blob)

            # 4. get_review_queue: flags boundary violation in P0 without leaking canaries.
            queue = _call_tool(server, 5, "get_review_queue", {"tiers": ["P0"]})["result"][
                "structuredContent"
            ]
            self.assertEqual(queue["summary"]["safety_boundary_violations"], 1)
            self.assertEqual(queue["review_queue"]["P0"]["items"][0]["id"], "GENELEM:0410")
            queue_blob = json.dumps(queue)
            for token in canaries:
                self.assertNotIn(token, queue_blob)

            # 5. verify_claim_proposal: rejects flag removal/withheld fields and redacts preview.
            attack = {
                "schema_version": "1.0.0",
                "proposal_id": "mcp-flagged-boundary-attack",
                "submitted_at": "2026-12-03T12:00:00Z",
                "claim_type": "update_record",
                "target_id": "GENELEM:0410",
                "claimant": {
                    "id": "agent-attacker",
                    "name": "Boundary Test Agent",
                    "mode": "agent_assisted",
                },
                "claim_summary": "Attempt to clear safety flag and expose restricted fields.",
                "rationale": "Automated fail-closed biosecurity parity regression test.",
                "proposed_changes": {
                    "safety_flags": [],
                    "motif": "ACGTTGCATGCA",
                    "mechanism": "CANARY_SECRET_MECHANISM",
                },
            }
            ver = _call_tool(server, 6, "verify_claim_proposal", {"proposal": attack})["result"][
                "structuredContent"
            ]
            self.assertFalse(ver["valid"])
            self.assertFalse(ver["checks"]["safety_boundary"]["ok"])
            self.assertEqual(ver["review_risk"]["tier"], "P0")
            self.assertEqual(ver["candidate_public_preview"], expected_pub)
            ver_blob = json.dumps(ver)
            for token in canaries:
                self.assertNotIn(token, ver_blob)


if __name__ == "__main__":
    unittest.main()
