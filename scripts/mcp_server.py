#!/usr/bin/env python3
"""Zero-dependency JSON-RPC 2.0 stdio Model Context Protocol (MCP) server for GENESIS.

Python 3.10+ standard library only. Exposes read-only catalog search, element lookup,
consensus International Union of Pure and Applied Chemistry (IUPAC) motif scanning,
offline claim proposal verification, and risk-stratified governance review triage.

Every tool routes element data strictly through catalog.public_projection so all
safety-flagged records remain annotation-only and excluded from motif scanning.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from typing import Any, TextIO

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import audit_governance  # noqa: E402
import verify_claims  # noqa: E402
from catalog import (  # noqa: E402
    ROOT,
    parse_taxonomy,
    public_projection,
    release_version,
)

SERVER_NAME = "genesis-mcp"
SUPPORTED_PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL_VERSION = "2025-03-26"
CONTEXT_JSONLD_URL = "https://bioassembly.github.io/genesis/data/context.jsonld"

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

MAX_SEQUENCE_LENGTH = 20000
VALID_CONFIDENCE = ("L1", "L2", "L3", "L4", "L5", "L6")
VALID_RECORD_KINDS = (
    "sequence_motif",
    "regulatory_element",
    "functional_region",
    "coding_or_rna_unit",
    "mobile_or_repetitive_element",
    "genomic_context",
    "unclassified",
)
VALID_EPISTEMIC_STATUSES = ("established", "candidate", "disputed", "unreviewed")
VALID_ORIGINS = ("natural", "synthetic", "natural_and_synthetic")
VALID_TIERS = ("P0", "P1", "P2", "P3")

ELEMENT_ID_RE = re.compile(r"^GENELEM:[0-9]{4}$")
IUPAC_MOTIF_RE = re.compile(r"^[ACGTURYSWKMBDHVN]{4,40}$", re.IGNORECASE)
DNA_CLEAN_RE = re.compile(r"^[ACGTN]+$")

IUPAC_SETS = {
    "A": "A",
    "C": "C",
    "G": "G",
    "T": "T",
    "U": "T",
    "R": "AG",
    "Y": "CT",
    "S": "GC",
    "W": "AT",
    "K": "GT",
    "M": "AC",
    "B": "CGT",
    "D": "AGT",
    "H": "ACT",
    "V": "ACG",
    "N": "ACGT",
}
RC_TABLE = str.maketrans("ACGTN", "TGCAN")

READ_ONLY_ANNOTATIONS = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "search_elements",
        "description": (
            "Search and filter public GENESIS genomic element classes by free-text query "
            "and structured facets. Results come strictly from catalog.public_projection "
            "so safety-flagged records remain annotation-only."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Free-text search over public fields (identifier, name, synonyms, Sequence Ontology terms, xrefs, motif, definition).",
                },
                "category": {
                    "type": "string",
                    "description": "Taxonomy domain code (A through S or U).",
                },
                "confidence": {
                    "type": "string",
                    "enum": list(VALID_CONFIDENCE),
                    "description": "Evidence tier filter (L1 to L6).",
                },
                "record_kind": {
                    "type": "string",
                    "enum": list(VALID_RECORD_KINDS),
                    "description": "Structural record_kind classification filter.",
                },
                "epistemic_status": {
                    "type": "string",
                    "enum": list(VALID_EPISTEMIC_STATUSES),
                    "description": "Epistemic status filter.",
                },
                "natural_vs_synthetic": {
                    "type": "string",
                    "enum": list(VALID_ORIGINS),
                    "description": "Origin class filter.",
                },
                "needs_verification": {
                    "type": "boolean",
                    "description": "Filter by needs_verification flag.",
                },
                "include_safety_flagged": {
                    "type": "boolean",
                    "default": True,
                    "description": "Include annotation-only safety-flagged records (always redacted).",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 100,
                    "default": 20,
                    "description": "Maximum number of results to return (1 to 100).",
                },
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Pagination offset.",
                },
            },
        },
        "annotations": READ_ONLY_ANNOTATIONS,
    },
    {
        "name": "get_element",
        "description": (
            "Retrieve the complete fail-closed public projection for one genomic element "
            "record by stable GENELEM:xxxx identifier."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["id"],
            "properties": {
                "id": {
                    "type": "string",
                    "description": "Stable GENESIS identifier (e.g. GENELEM:0001).",
                },
                "include_jsonld_context": {
                    "type": "boolean",
                    "default": False,
                    "description": "Include top-level @context URL pointing to GENESIS data/context.jsonld.",
                },
            },
        },
        "annotations": READ_ONLY_ANNOTATIONS,
    },
    {
        "name": "scan_motifs",
        "description": (
            "Scan a DNA or RNA sequence (up to 20,000 bp) against curated non-flagged "
            "GENESIS IUPAC consensus motifs. Consensus-level scan only (not a genome "
            "BLAST and no significance scores). Safety-flagged records are always excluded."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["sequence"],
            "properties": {
                "sequence": {
                    "type": "string",
                    "description": "DNA/RNA sequence using A, C, G, T, U, or N (whitespace ignored; U normalized to T; max 20,000 bp).",
                },
                "both_strands": {
                    "type": "boolean",
                    "default": True,
                    "description": "Scan both forward (+) and reverse-complement (-) strands.",
                },
                "max_mismatches": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 3,
                    "default": 0,
                    "description": "Allowed IUPAC mismatches per hit (0 to 3).",
                },
                "max_hits_per_motif": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 20,
                    "default": 5,
                    "description": "Maximum hit positions reported per strand per motif (1 to 20).",
                },
                "max_motifs": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200,
                    "default": 100,
                    "description": "Maximum matched motifs to return (1 to 200).",
                },
            },
        },
        "annotations": READ_ONLY_ANNOTATIONS,
    },
    {
        "name": "verify_claim_proposal",
        "description": (
            "Deterministically validate a GENESIS genomic claim proposal (new_element, "
            "update_record, dispute_record, or annotation_review) against proposal and "
            "element schemas, fail-closed safety policy, rubric rules, verification "
            "consistency, and anti-fabrication guards (offline, read-only)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["proposal"],
            "properties": {
                "proposal": {
                    "type": "object",
                    "description": "Claim proposal JSON object conforming to schema/claim_proposal.schema.json.",
                },
            },
        },
        "annotations": READ_ONLY_ANNOTATIONS,
    },
    {
        "name": "get_review_queue",
        "description": (
            "Return the deterministic risk-stratified human-oversight review queue "
            "(P0 safety sign-off, P1 disputed/conflicting claims and L1 inflation "
            "candidates, P2 AI-assisted awaiting expert sign-off, P3 legacy backlog) "
            "with fail-closed safety projection applied."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "tiers": {
                    "type": "array",
                    "items": {"type": "string", "enum": list(VALID_TIERS)},
                    "description": "Review tiers to include (subset of P0, P1, P2, P3; default all).",
                },
                "domain": {
                    "type": "string",
                    "description": "Filter queue to one taxonomy domain code (A through S or U).",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 500,
                    "default": 25,
                    "description": "Maximum records returned per tier (0 to 500; summary counts always reflect the full filtered scope).",
                },
            },
        },
        "annotations": READ_ONLY_ANNOTATIONS,
    },
]


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_unknown_args(arguments: dict[str, Any], allowed: set[str]) -> None:
    extra = sorted(set(arguments) - allowed)
    if extra:
        raise ValueError(f"unexpected argument(s): {', '.join(extra)}")


def _load_taxonomy(taxonomy_path: Path | None) -> dict[str, dict[str, Any]]:
    if taxonomy_path is None:
        return parse_taxonomy()
    raw = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    domains = raw.get("domains")
    if not isinstance(domains, dict) or not domains:
        raise ValueError("taxonomy file must declare a non-empty domains object")
    normalized: dict[str, dict[str, Any]] = {}
    for letter, domain in sorted(domains.items()):
        name = domain.get("name", "")
        subclasses = domain.get("subclasses", [])
        if not name or not isinstance(subclasses, list):
            raise ValueError(f"taxonomy domain {letter!r} must declare name and subclasses")
        normalized[letter] = {
            "name": name,
            "so": domain.get("so", ""),
            "subclasses": list(subclasses),
        }
    return normalized


def _motif_regex(motif: str) -> re.Pattern[str]:
    parts = [f"[{IUPAC_SETS[ch]}]" for ch in motif]
    return re.compile(f"(?=({''.join(parts)}))")


def _reverse_complement(seq: str) -> str:
    return seq.translate(RC_TABLE)[::-1]


def _scan_strand(
    seq: str,
    motif: str,
    exact_re: re.Pattern[str],
    max_mismatches: int,
) -> list[tuple[int, int]]:
    """Return list of (1-based start on scanned strand, mismatches) hits."""
    if max_mismatches == 0:
        return [(match.start() + 1, 0) for match in exact_re.finditer(seq)]
    mlen = len(motif)
    allowed_sets = [IUPAC_SETS[ch] for ch in motif]
    hits: list[tuple[int, int]] = []
    for idx in range(len(seq) - mlen + 1):
        mm = 0
        for offset, allowed in enumerate(allowed_sets):
            if seq[idx + offset] not in allowed:
                mm += 1
                if mm > max_mismatches:
                    break
        if mm <= max_mismatches:
            hits.append((idx + 1, mm))
    return hits


def _record_haystack(entry: dict[str, Any]) -> str:
    xref_bits = []
    for x in entry.get("xrefs", []):
        xref_bits.append(f"{x.get('db', '')} {x.get('id', '')} {x.get('label', '')}")
    parts = [
        entry["id"],
        entry["name"],
        entry.get("category", ""),
        entry.get("subcategory", ""),
        entry.get("record_kind", ""),
        entry.get("epistemic_status", ""),
        " ".join(entry.get("synonyms", [])),
        " ".join(entry.get("abbreviations", [])),
        " ".join(entry.get("ontology_terms", [])),
        " ".join(xref_bits),
        entry.get("definition", ""),
        entry.get("motif", ""),
        entry.get("biological_role", ""),
        entry.get("mechanism", ""),
        entry.get("references", ""),
        " ".join(entry.get("molecular_interactions", [])),
        " ".join(entry.get("experimental_evidence", [])),
    ]
    return " ".join(parts).lower()


def _relevance_score(entry: dict[str, Any], raw_query: str) -> int:
    q = raw_query.strip().lower()
    if not q:
        return 0
    score = 0
    eid = entry["id"].lower()
    name = entry["name"].lower()
    abbrs = [s.lower() for s in entry.get("abbreviations", [])]
    syns = [s.lower() for s in entry.get("synonyms", [])]
    sos = [s.lower() for s in entry.get("ontology_terms", [])]
    xref_ids = [str(x.get("id", "")).lower() for x in entry.get("xrefs", [])]
    xref_labels = [str(x.get("label", "")).lower() for x in entry.get("xrefs", [])]
    motif = entry.get("motif", "").lower()
    role = entry.get("biological_role", "").lower()
    defn = entry.get("definition", "").lower()
    sub = entry.get("subcategory", "").lower()
    extra = " ".join(
        [
            entry.get("mechanism", ""),
            entry.get("references", ""),
            " ".join(entry.get("molecular_interactions", [])),
            " ".join(entry.get("experimental_evidence", [])),
        ]
    ).lower()

    if eid == q:
        score += 1000
    if name == q:
        score += 600
    if q in abbrs or q in sos or q in xref_ids:
        score += 500
    if q in syns:
        score += 450
    if name.startswith(q):
        score += 250
    elif q in name:
        score += 150

    for tok in q.split():
        if tok in eid:
            score += 120
        if tok in name:
            score += 80
        if any(tok in a for a in abbrs):
            score += 65
        if any(tok in s for s in syns):
            score += 55
        if any(tok in s for s in sos) or any(tok in x for x in xref_ids):
            score += 50
        if any(tok in lbl for lbl in xref_labels):
            score += 45
        if motif and tok in motif:
            score += 45
        if tok in sub or tok in role:
            score += 25
        if tok in defn:
            score += 12
        if tok in extra:
            score += 8
    if not entry.get("needs_verification"):
        score += 3
    return score


class GenesisMCPServer:
    """In-process and stdio JSON-RPC 2.0 MCP server for GENESIS."""

    def __init__(
        self,
        catalog_path: Path | None = None,
        taxonomy_path: Path | None = None,
    ) -> None:
        self.catalog_path = catalog_path or (ROOT / "data/elements.json")
        self.taxonomy_path = taxonomy_path
        self.taxonomy = _load_taxonomy(taxonomy_path)

        raw_doc = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        if not isinstance(raw_doc, dict) or not isinstance(raw_doc.get("elements"), list):
            raise ValueError(f"{self.catalog_path}: expected JSON object with an 'elements' list")
        meta = raw_doc.get("_meta") if isinstance(raw_doc.get("_meta"), dict) else {}
        self.catalog_version = str(meta.get("version") or release_version())

        # Route every element record strictly through fail-closed catalog.public_projection.
        self.public_records: list[dict[str, Any]] = [
            public_projection(raw_rec) for raw_rec in raw_doc["elements"]
        ]
        self.public_by_id: dict[str, dict[str, Any]] = {
            rec["id"]: rec for rec in self.public_records
        }
        self._haystacks: dict[str, str] = {
            rec["id"]: _record_haystack(rec) for rec in self.public_records
        }

        # Motif index excludes every safety-flagged record (defense in depth).
        self._motif_index: list[dict[str, Any]] = []
        for rec in self.public_records:
            if rec.get("safety_flags"):
                continue
            motif_raw = rec.get("motif", "").strip().upper()
            if IUPAC_MOTIF_RE.fullmatch(motif_raw):
                self._motif_index.append(
                    {
                        "id": rec["id"],
                        "name": rec["name"],
                        "category": rec["category"],
                        "confidence": rec["confidence"],
                        "epistemic_status": rec["epistemic_status"],
                        "needs_verification": rec["needs_verification"],
                        "motif": motif_raw,
                        "regex": _motif_regex(motif_raw),
                    }
                )

        # Verification context loaded once for offline verify_claim_proposal calls.
        self.verification_context = verify_claims.load_verification_context(self.catalog_path)
        if taxonomy_path is not None:
            self.verification_context["taxonomy"] = self.taxonomy

        self._tool_handlers = {
            "search_elements": self.tool_search_elements,
            "get_element": self.tool_get_element,
            "scan_motifs": self.tool_scan_motifs,
            "verify_claim_proposal": self.tool_verify_claim_proposal,
            "get_review_queue": self.tool_get_review_queue,
        }

    def tool_search_elements(self, arguments: dict[str, Any]) -> dict[str, Any]:
        _check_unknown_args(
            arguments,
            {
                "query",
                "category",
                "confidence",
                "record_kind",
                "epistemic_status",
                "natural_vs_synthetic",
                "needs_verification",
                "include_safety_flagged",
                "limit",
                "offset",
            },
        )
        query = arguments.get("query", "")
        if not isinstance(query, str):
            raise ValueError("query must be a string")
        query = query.strip()

        category = arguments.get("category")
        if category is not None:
            if not isinstance(category, str) or not category.strip():
                raise ValueError("category must be a non-empty domain code")
            category = category.strip().upper()
            if category not in self.taxonomy:
                raise ValueError(f"unknown category domain: {category!r}")

        confidence = arguments.get("confidence")
        if confidence is not None:
            if not isinstance(confidence, str) or confidence not in VALID_CONFIDENCE:
                raise ValueError(f"confidence must be one of {', '.join(VALID_CONFIDENCE)}")

        record_kind = arguments.get("record_kind")
        if record_kind is not None:
            if not isinstance(record_kind, str) or record_kind not in VALID_RECORD_KINDS:
                raise ValueError(f"record_kind must be one of {', '.join(VALID_RECORD_KINDS)}")

        epistemic_status = arguments.get("epistemic_status")
        if epistemic_status is not None:
            if not isinstance(epistemic_status, str) or epistemic_status not in VALID_EPISTEMIC_STATUSES:
                raise ValueError(f"epistemic_status must be one of {', '.join(VALID_EPISTEMIC_STATUSES)}")

        origin = arguments.get("natural_vs_synthetic")
        if origin is not None:
            if not isinstance(origin, str) or origin not in VALID_ORIGINS:
                raise ValueError(f"natural_vs_synthetic must be one of {', '.join(VALID_ORIGINS)}")

        needs_verification = arguments.get("needs_verification")
        if needs_verification is not None and not isinstance(needs_verification, bool):
            raise ValueError("needs_verification must be a boolean")

        include_flagged = arguments.get("include_safety_flagged", True)
        if not isinstance(include_flagged, bool):
            raise ValueError("include_safety_flagged must be a boolean")

        limit = arguments.get("limit", 20)
        if not _is_int(limit) or limit < 1 or limit > 100:
            raise ValueError("limit must be an integer between 1 and 100")

        offset = arguments.get("offset", 0)
        if not _is_int(offset) or offset < 0:
            raise ValueError("offset must be a non-negative integer")

        tokens = query.lower().split() if query else []
        matched: list[tuple[int, dict[str, Any]]] = []
        for rec in self.public_records:
            if not include_flagged and rec["safety_flags"]:
                continue
            if category is not None and rec["category"] != category:
                continue
            if confidence is not None and rec["confidence"] != confidence:
                continue
            if record_kind is not None and rec["record_kind"] != record_kind:
                continue
            if epistemic_status is not None and rec["epistemic_status"] != epistemic_status:
                continue
            if origin is not None and rec["natural_vs_synthetic"] != origin:
                continue
            if needs_verification is not None and rec["needs_verification"] != needs_verification:
                continue
            if tokens:
                hay = self._haystacks[rec["id"]]
                if not all(tok in hay for tok in tokens):
                    continue
                score = _relevance_score(rec, query)
            else:
                score = 0
            matched.append((score, rec))

        if tokens:
            matched.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
        else:
            matched.sort(key=lambda pair: pair[1]["id"])

        sliced = matched[offset : offset + limit]
        results = []
        for score, rec in sliced:
            verif = rec["verification"]
            results.append(
                {
                    "id": rec["id"],
                    "name": rec["name"],
                    "category": rec["category"],
                    "subcategory": rec["subcategory"],
                    "record_kind": rec["record_kind"],
                    "epistemic_status": rec["epistemic_status"],
                    "confidence": rec["confidence"],
                    "natural_vs_synthetic": rec["natural_vs_synthetic"],
                    "motif": rec["motif"],
                    "definition": rec["definition"],
                    "ontology_terms": list(rec["ontology_terms"]),
                    "safety_flags": list(rec["safety_flags"]),
                    "annotation_only": bool(rec["safety_flags"]),
                    "needs_verification": rec["needs_verification"],
                    "dated_citation_present": rec["dated_citation_present"],
                    "verification_summary": {
                        "citation_metadata": verif["citation_metadata"],
                        "claim_assessment": verif["claim_assessment"],
                        "xref_mapping": verif["xref_mapping"],
                        "expert_review": verif["expert_review"],
                    },
                    "score": score,
                }
            )

        return {
            "catalog_version": self.catalog_version,
            "total_matches": len(matched),
            "returned": len(results),
            "offset": offset,
            "limit": limit,
            "results": results,
        }

    def tool_get_element(self, arguments: dict[str, Any]) -> dict[str, Any]:
        _check_unknown_args(arguments, {"id", "include_jsonld_context"})
        raw_id = arguments.get("id")
        if not isinstance(raw_id, str) or not raw_id.strip():
            raise ValueError("id must be a non-empty string (e.g. GENELEM:0001)")
        norm_id = raw_id.strip().upper().replace("_", ":")
        if not ELEMENT_ID_RE.fullmatch(norm_id):
            raise ValueError(f"invalid element identifier {raw_id!r}; expected GENELEM:xxxx")

        include_context = arguments.get("include_jsonld_context", False)
        if not isinstance(include_context, bool):
            raise ValueError("include_jsonld_context must be a boolean")

        record = self.public_by_id.get(norm_id)
        if record is None:
            raise ValueError(f"element not found: {norm_id}")

        domain_code = record["category"]
        domain_info = self.taxonomy.get(domain_code, {"name": "", "so": ""})
        payload: dict[str, Any] = {
            "catalog_version": self.catalog_version,
            "context_url": CONTEXT_JSONLD_URL,
            "annotation_only": bool(record["safety_flags"]),
            "domain": {
                "code": domain_code,
                "name": domain_info["name"],
                "so": domain_info.get("so", ""),
            },
            "record": copy.deepcopy(record),
        }
        if include_context:
            payload["@context"] = CONTEXT_JSONLD_URL
        return payload

    def tool_scan_motifs(self, arguments: dict[str, Any]) -> dict[str, Any]:
        _check_unknown_args(
            arguments,
            {"sequence", "both_strands", "max_mismatches", "max_hits_per_motif", "max_motifs"},
        )
        raw_seq = arguments.get("sequence")
        if not isinstance(raw_seq, str):
            raise ValueError("sequence must be a string")
        cleaned = re.sub(r"\s+", "", raw_seq).upper().replace("U", "T")
        if not cleaned:
            raise ValueError("sequence must be non-empty")
        if len(cleaned) > MAX_SEQUENCE_LENGTH:
            raise ValueError(f"sequence exceeds maximum length of {MAX_SEQUENCE_LENGTH} bp")
        if not DNA_CLEAN_RE.fullmatch(cleaned):
            raise ValueError("sequence must contain only A, C, G, T, U, N, and whitespace")

        both_strands = arguments.get("both_strands", True)
        if not isinstance(both_strands, bool):
            raise ValueError("both_strands must be a boolean")

        max_mismatches = arguments.get("max_mismatches", 0)
        if not _is_int(max_mismatches) or max_mismatches < 0 or max_mismatches > 3:
            raise ValueError("max_mismatches must be an integer between 0 and 3")

        max_hits = arguments.get("max_hits_per_motif", 5)
        if not _is_int(max_hits) or max_hits < 1 or max_hits > 20:
            raise ValueError("max_hits_per_motif must be an integer between 1 and 20")

        max_motifs = arguments.get("max_motifs", 100)
        if not _is_int(max_motifs) or max_motifs < 1 or max_motifs > 200:
            raise ValueError("max_motifs must be an integer between 1 and 200")

        seq_len = len(cleaned)
        rev_seq = _reverse_complement(cleaned) if both_strands else None

        rows: list[dict[str, Any]] = []
        for item in self._motif_index:
            motif = item["motif"]
            mlen = len(motif)
            if mlen > seq_len:
                continue
            fwd_raw = _scan_strand(cleaned, motif, item["regex"], max_mismatches)
            rev_raw = _scan_strand(rev_seq, motif, item["regex"], max_mismatches) if rev_seq is not None else []
            if not fwd_raw and not rev_raw:
                continue

            exact_hits = sum(1 for _, mm in fwd_raw if mm == 0) + sum(1 for _, mm in rev_raw if mm == 0)
            total_hits = len(fwd_raw) + len(rev_raw)

            fwd_hits = [
                {
                    "position": pos,
                    "end": pos + mlen - 1,
                    "strand": "+",
                    "mismatches": mm,
                    "matched_sequence": cleaned[pos - 1 : pos - 1 + mlen],
                }
                for pos, mm in fwd_raw[:max_hits]
            ]
            rev_hits = []
            for pos, mm in rev_raw[:max_hits]:
                fwd_start = seq_len - pos - mlen + 2
                rev_hits.append(
                    {
                        "position": fwd_start,
                        "end": fwd_start + mlen - 1,
                        "strand": "-",
                        "mismatches": mm,
                        "matched_sequence": cleaned[fwd_start - 1 : fwd_start - 1 + mlen],
                    }
                )

            rows.append(
                {
                    "id": item["id"],
                    "name": item["name"],
                    "category": item["category"],
                    "confidence": item["confidence"],
                    "epistemic_status": item["epistemic_status"],
                    "needs_verification": item["needs_verification"],
                    "motif": motif,
                    "motif_length": mlen,
                    "total_hits": total_hits,
                    "exact_hits": exact_hits,
                    "forward_hits": fwd_hits,
                    "reverse_hits": rev_hits,
                    "forward_truncated": max(0, len(fwd_raw) - max_hits),
                    "reverse_truncated": max(0, len(rev_raw) - max_hits),
                }
            )

        rows.sort(key=lambda r: (-r["exact_hits"], -r["total_hits"], r["id"]))
        returned_rows = rows[:max_motifs]
        return {
            "catalog_version": self.catalog_version,
            "sequence_length_bp": seq_len,
            "both_strands": both_strands,
            "max_mismatches": max_mismatches,
            "motifs_indexed": len(self._motif_index),
            "safety_flagged_excluded": True,
            "scope": (
                "Consensus-level IUPAC motif scan over curated non-flagged GENESIS motifs only; "
                "not a genome BLAST and no statistical significance scores are computed. "
                "All safety-flagged records are excluded."
            ),
            "total_motifs_matched": len(rows),
            "returned": len(returned_rows),
            "matches": returned_rows,
        }

    def tool_verify_claim_proposal(self, arguments: dict[str, Any]) -> dict[str, Any]:
        _check_unknown_args(arguments, {"proposal"})
        proposal = arguments.get("proposal")
        if not isinstance(proposal, dict):
            raise ValueError("proposal must be a JSON object")

        report = verify_claims.verify_proposal(
            proposal,
            self.verification_context,
            live=False,
        )
        # Defense in depth: ensure any candidate preview respects catalog.public_projection.
        preview = report.get("candidate_public_preview")
        if isinstance(preview, dict) and preview.get("safety_flags"):
            report["candidate_public_preview"] = public_projection(preview)

        report["catalog_version"] = self.catalog_version
        report["offline_only"] = True
        return report

    def tool_get_review_queue(self, arguments: dict[str, Any]) -> dict[str, Any]:
        _check_unknown_args(arguments, {"tiers", "domain", "limit"})
        tiers = arguments.get("tiers")
        if tiers is not None:
            if not isinstance(tiers, list) or not tiers:
                raise ValueError("tiers must be a non-empty list of tier codes (P0 to P3)")
            normalized_tiers = []
            for item in tiers:
                if not isinstance(item, str) or item not in VALID_TIERS:
                    raise ValueError(f"invalid review tier {item!r}; expected one of {', '.join(VALID_TIERS)}")
                if item not in normalized_tiers:
                    normalized_tiers.append(item)
            tiers = normalized_tiers

        domain = arguments.get("domain")
        if domain is not None:
            if not isinstance(domain, str) or not domain.strip():
                raise ValueError("domain must be a non-empty domain code")
            domain = domain.strip().upper()
            if domain not in self.taxonomy:
                raise ValueError(f"unknown taxonomy domain: {domain!r}")

        limit = arguments.get("limit", 25)
        if not _is_int(limit) or limit < 0 or limit > 500:
            raise ValueError("limit must be an integer between 0 and 500")

        return audit_governance.build_review_queue(
            self.catalog_path,
            taxonomy_path=self.taxonomy_path,
            tiers=tiers,
            domain=domain,
            limit=limit,
            check_live=False,
        )

    @staticmethod
    def _error_response(req_id: Any, code: int, message: str) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": code, "message": message},
        }

    @staticmethod
    def _result_response(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": result,
        }

    def handle_message(self, message: Any) -> dict[str, Any] | None:
        """Process one decoded JSON-RPC 2.0 request or notification."""
        if not isinstance(message, dict):
            return self._error_response(None, INVALID_REQUEST, "Invalid Request: expected JSON object")

        has_id = "id" in message
        req_id = message.get("id")
        if has_id and (isinstance(req_id, bool) or (req_id is not None and not isinstance(req_id, (int, str)))):
            return self._error_response(None, INVALID_REQUEST, "Invalid Request: id must be string, integer, or null")

        if message.get("jsonrpc") != "2.0":
            return self._error_response(req_id if has_id else None, INVALID_REQUEST, "Invalid Request: jsonrpc must be '2.0'")

        method = message.get("method")
        if not isinstance(method, str) or not method:
            return self._error_response(req_id if has_id else None, INVALID_REQUEST, "Invalid Request: method must be a non-empty string")

        params = message.get("params")
        if params is None:
            params = {}
        elif not isinstance(params, dict):
            if not has_id:
                return None
            return self._error_response(req_id, INVALID_PARAMS, "Invalid params: expected JSON object")

        # Notifications carry no id and must not receive a response.
        if not has_id:
            return None

        if method == "initialize":
            requested = params.get("protocolVersion")
            negotiated = (
                requested
                if isinstance(requested, str) and requested in SUPPORTED_PROTOCOL_VERSIONS
                else DEFAULT_PROTOCOL_VERSION
            )
            return self._result_response(
                req_id,
                {
                    "protocolVersion": negotiated,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {
                        "name": SERVER_NAME,
                        "version": self.catalog_version,
                    },
                    "instructions": (
                        "Read-only and verification Model Context Protocol (MCP) server for "
                        "Bioassembly GENESIS genomic element classes. All responses route "
                        "through fail-closed catalog.public_projection so safety-flagged "
                        "records stay annotation-only and excluded from motif scanning."
                    ),
                },
            )

        if method == "ping":
            return self._result_response(req_id, {})

        if method == "tools/list":
            return self._result_response(req_id, {"tools": copy.deepcopy(TOOL_DEFINITIONS)})

        if method == "tools/call":
            tool_name = params.get("name")
            if not isinstance(tool_name, str) or not tool_name:
                return self._error_response(req_id, INVALID_PARAMS, "Invalid params: tool name must be a non-empty string")
            handler = self._tool_handlers.get(tool_name)
            if handler is None:
                return self._error_response(req_id, INVALID_PARAMS, f"Unknown tool: {tool_name}")

            raw_args = params.get("arguments", {})
            if raw_args is None:
                raw_args = {}
            if not isinstance(raw_args, dict):
                return self._error_response(req_id, INVALID_PARAMS, "Invalid params: arguments must be a JSON object")

            try:
                payload = handler(raw_args)
                return self._result_response(
                    req_id,
                    {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(payload, indent=2, ensure_ascii=True),
                            }
                        ],
                        "structuredContent": payload,
                        "isError": False,
                    },
                )
            except ValueError as exc:
                err_payload = {"error": str(exc)}
                return self._result_response(
                    req_id,
                    {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(err_payload, ensure_ascii=True),
                            }
                        ],
                        "structuredContent": err_payload,
                        "isError": True,
                    },
                )
            except Exception as exc:
                return self._error_response(req_id, INTERNAL_ERROR, f"Internal error: {exc}")

        return self._error_response(req_id, METHOD_NOT_FOUND, f"Method not found: {method}")

    def run_stdio(self, in_stream: TextIO | None = None, out_stream: TextIO | None = None) -> int:
        """Serve newline-delimited JSON-RPC 2.0 MCP messages over stdio until EOF."""
        reader = in_stream if in_stream is not None else sys.stdin
        writer = out_stream if out_stream is not None else sys.stdout
        for raw_line in reader:
            line = raw_line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                err = self._error_response(None, PARSE_ERROR, "Parse error: invalid JSON")
                writer.write(json.dumps(err, ensure_ascii=True) + "\n")
                writer.flush()
                continue
            response = self.handle_message(message)
            if response is not None:
                writer.write(json.dumps(response, ensure_ascii=True) + "\n")
                writer.flush()
        return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the zero-dependency GENESIS JSON-RPC 2.0 stdio MCP server."
    )
    parser.add_argument(
        "--catalog",
        type=Path,
        default=None,
        help="Optional path to an elements.json catalog file (defaults to data/elements.json).",
    )
    parser.add_argument(
        "--taxonomy",
        type=Path,
        default=None,
        help="Optional path to a taxonomy.json file (defaults to data/taxonomy.json).",
    )
    parser.add_argument(
        "--version",
        action="store_true",
        help="Print server name and GENESIS catalog version and exit.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    server = GenesisMCPServer(catalog_path=args.catalog, taxonomy_path=args.taxonomy)
    if args.version:
        print(f"{SERVER_NAME} {server.catalog_version}")
        return 0
    return server.run_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
