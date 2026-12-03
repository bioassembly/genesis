#!/usr/bin/env python3
"""Risk-stratified human-oversight review queue and external drift auditor for GENESIS.

Stdlib only (Python 3.10+). Triages catalog records into deterministic review-by-exception
queues (P0 safety sign-off, P1 disputed/conflicting claims and L1 inflation candidates,
P2 AI-assisted records awaiting expert sign-off, P3 unverified/L6 legacy backlog), enforces
fail-closed redaction on safety-flagged records via catalog.public_projection, and offers
an isolated --check-live audit against EBI OLS4 to detect obsolete Sequence Ontology terms
without modifying source data.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
from collections import Counter
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from catalog import (  # noqa: E402
    EXPECTED_DOMAINS,
    FLAGGED_CONTENT_PATTERNS,
    LEGACY_BIB_RE,
    ROOT,
    SAFETY_FLAGS,
    evidence_review_reasons,
    evidence_tag_groups,
    flagged_boundary_errors,
    normalize_sources,
    normalize_verification,
    normalize_xrefs,
    parse_taxonomy,
    public_projection,
    release_version,
    verification_errors,
)
from verify_claims import fetch_json_ipv4  # noqa: E402

SCHEMA_VERSION = "1.0.0"
TIER_ORDER = ("P0", "P1", "P2", "P3")
SO_ID_RE = re.compile(r"^SO:[0-9]{7}$")
OBO_SO_IRI_RE = re.compile(r"SO_([0-9]{7})\b")

TIER_METADATA = {
    "P0": {
        "key": "safety_signoff",
        "label": "Safety sign-off",
        "heading": "P0: Safety Sign-Off",
        "description": (
            "Safety-flagged annotation-only records pending independent second-curator "
            "safety sign-off or boundary repair."
        ),
    },
    "P1": {
        "key": "disputed_and_conflicting",
        "label": "Disputed and conflicting claims",
        "heading": "P1: Disputed and Conflicting Claims",
        "description": (
            "Disputed or L5 conflicting-evidence claims, metadata or rubric conflicts, "
            "and unmigrated L1 consensus inflation candidates."
        ),
    },
    "P2": {
        "key": "ai_assisted_expert_signoff",
        "label": "AI-assisted awaiting expert sign-off",
        "heading": "P2: Artificial Intelligence-Assisted Records Pending Expert Sign-Off",
        "description": (
            "Structured AI-assisted or curator-staged records awaiting independent human "
            "domain-expert sign-off or completion of missing limitation notes."
        ),
    },
    "P3": {
        "key": "unverified_legacy_backlog",
        "label": "Unverified and L6 legacy backlog",
        "heading": "P3: Unverified and L6 Legacy Backlog",
        "description": (
            "Unmigrated standard records, L6 evidence-pending entries, and records missing "
            "structured verification, mechanisms, or external cross-references."
        ),
    },
}


def _load_taxonomy(taxonomy_path: Path | None = None) -> dict:
    if taxonomy_path is None:
        return parse_taxonomy()
    raw = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    domains = raw.get("domains")
    if not isinstance(domains, dict) or not domains:
        raise ValueError("taxonomy file must declare a non-empty domains object")
    normalized = {}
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


def load_catalog_bundle(
    catalog_path: Path | None = None,
    taxonomy_path: Path | None = None,
) -> dict:
    """Load catalog records, taxonomy, and evidence vocabulary without mutating source files."""
    cat_path = catalog_path or (ROOT / "data/elements.json")
    raw_doc = json.loads(cat_path.read_text(encoding="utf-8"))
    if not isinstance(raw_doc, dict) or not isinstance(raw_doc.get("elements"), list):
        raise ValueError(f"{cat_path}: expected JSON object with an 'elements' list")
    elements = raw_doc["elements"]
    meta = raw_doc.get("_meta") if isinstance(raw_doc.get("_meta"), dict) else {}
    return {
        "catalog_path": cat_path,
        "catalog_version": str(meta.get("version") or release_version()),
        "elements": elements,
        "taxonomy": _load_taxonomy(taxonomy_path),
        "tag_groups": evidence_tag_groups(),
    }


def _safe_flagged_text(value: str, fallback: str) -> str:
    text = str(value or "")
    for pattern in FLAGGED_CONTENT_PATTERNS:
        if pattern.search(text):
            return fallback
    return text


def _count_distinct_legacy_bib_ids(references: str) -> int:
    return len(set(LEGACY_BIB_RE.findall(str(references or ""))))


def _count_distinct_structured_lit_sources(sources: list[dict]) -> int:
    return len(
        {
            (src["id"].strip(), src["citation"].strip())
            for src in sources
            if src["kind"] in {"primary_research", "review"}
        }
    )


def triage_record(raw_record: dict, tag_groups: dict, taxonomy: dict) -> dict:
    """Classify a single catalog record into P0, P1, P2, P3, or cleared.

    Always projects through catalog.public_projection so safety-flagged entries never
    expose withheld fields or restricted biological text in triage output.
    """
    raw_flags = list(raw_record.get("safety_flags") or [])
    is_flagged = bool(raw_flags)
    boundary_errs = flagged_boundary_errors(raw_record) if is_flagged else []
    unknown_flags = sorted(set(raw_flags) - SAFETY_FLAGS)

    # Always derive outward-facing fields from the fail-closed public projection.
    pub = public_projection(raw_record)
    verif = normalize_verification(pub.get("verification"))

    safe_name = (
        _safe_flagged_text(pub["name"], "[redacted pending safety review]")
        if is_flagged
        else pub["name"]
    )
    safe_subcategory = _safe_flagged_text(pub["subcategory"], "") if is_flagged else pub["subcategory"]

    base_entry = {
        "id": pub["id"],
        "name": safe_name,
        "category": pub["category"],
        "subcategory": safe_subcategory,
        "record_kind": pub["record_kind"],
        "epistemic_status": pub["epistemic_status"],
        "confidence": pub["confidence"],
        "natural_vs_synthetic": pub["natural_vs_synthetic"],
        "safety_flags": list(pub["safety_flags"]),
        "needs_verification": bool(pub["needs_verification"]),
        "migrated": False if is_flagged else ("verification" in raw_record),
        "claim_assessment": verif["claim_assessment"],
        "expert_review": verif["expert_review"],
        "dated_citation_present": bool(pub["dated_citation_present"]),
    }

    # Tier P0: Safety-flagged records (strictly annotation-only, second-curator sign-off).
    if is_flagged:
        reasons: list[str] = []
        details: list[str] = []
        score = 1000
        if boundary_errs:
            score += 100
            reasons.append("safety_boundary_violation")
            details.extend(boundary_errs)
        if unknown_flags:
            score += 60
            reasons.append("unknown_safety_flag")
            details.append(f"unknown safety flags: {', '.join(unknown_flags)}")
        if pub["confidence"] == "L1":
            score += 50
            reasons.append("flagged_l1_policy_violation")
            details.append("safety-flagged record cannot carry L1 without separate review workflow")
        reasons.append("safety_flagged_second_curator_signoff")
        if pub["confidence"] == "L6":
            score += 5
            reasons.append("evidence_tier_l6_pending")
        action = (
            "Repair annotation-only safety boundary violation and complete independent second-curator safety sign-off."
            if (boundary_errs or unknown_flags or pub["confidence"] == "L1")
            else "Complete independent second-curator safety sign-off and confirm annotation-only boundary compliance."
        )
        return {
            **base_entry,
            "tier": "P0",
            "tier_label": TIER_METADATA["P0"]["label"],
            "priority_score": score,
            "reasons": reasons,
            "conflict_details": details,
            "missing_fields": [],
            "boundary_violation": bool(boundary_errs or unknown_flags),
            "recommended_action": action,
        }

    # Standard (non-flagged) record analysis.
    has_verif = "verification" in raw_record
    has_sources = "sources" in raw_record
    has_xrefs = "xrefs" in raw_record
    sources = normalize_sources(pub.get("sources")) if has_sources else []
    xrefs = normalize_xrefs(pub.get("xrefs")) if has_xrefs else []
    dated = bool(pub["dated_citation_present"])
    conf = pub["confidence"]
    epi = pub["epistemic_status"]
    kind = pub["record_kind"]
    mech = str(pub.get("mechanism") or "").strip()
    limitations = list(verif.get("limitations") or [])
    has_any_mapping = bool(xrefs or pub.get("ontology_terms") or pub.get("databases"))

    # Collect missing curation fields in canonical deterministic order.
    missing_fields: list[str] = []
    if not has_verif:
        missing_fields.append("verification")
    if not has_sources:
        missing_fields.append("sources")
    if not has_xrefs:
        missing_fields.append("xrefs")
    if not raw_record.get("record_kind") or kind == "unclassified":
        missing_fields.append("record_kind")
    if not raw_record.get("epistemic_status") or epi == "unreviewed":
        missing_fields.append("epistemic_status")
    if not dated:
        missing_fields.append("dated_citation")
    if not mech:
        missing_fields.append("mechanism")
    if has_verif and not limitations:
        missing_fields.append("limitations")
    if has_verif and not mech and not any("mechanism" in str(item).lower() for item in limitations):
        missing_fields.append("mechanism_limitation_note")
    if not has_any_mapping and not (has_verif and verif["xref_mapping"] == "not_applicable"):
        missing_fields.append("external_mapping")

    # Deterministic rubric, verification, taxonomy, and epistemic conflicts.
    conflict_details: list[str] = []
    cat = pub["category"]
    if cat not in taxonomy:
        conflict_details.append(f"category {cat!r} is outside taxonomy")
    else:
        sub = pub["subcategory"]
        if sub and sub not in taxonomy[cat]["subclasses"]:
            conflict_details.append(f"subclass {sub!r} is outside domain {cat}")
    conflict_details.extend(evidence_review_reasons(raw_record, tag_groups))
    conflict_details.extend(verification_errors(raw_record))
    if epi == "disputed" and conf == "L1":
        conflict_details.append("epistemic_status='disputed' is incompatible with L1 consensus tier")
    if conf == "L5" and epi == "established":
        conflict_details.append("confidence='L5' is incompatible with epistemic_status='established'")

    is_disputed_status = epi == "disputed" or conf == "L5"
    has_dispute_source = any(src["role"] == "supports_dispute" for src in sources)

    # L1 consensus inflation checks.
    l1_missing_dated = conf == "L1" and not dated
    if conf == "L1":
        if has_sources:
            lit_count = _count_distinct_structured_lit_sources(sources)
        else:
            lit_count = _count_distinct_legacy_bib_ids(raw_record.get("references", ""))
        l1_single_source = dated and lit_count < 2
    else:
        l1_single_source = False
    l1_metadata_only = conf == "L1" and has_verif and verif["source_access"] == "metadata_only"

    # Secondary curation signals shared across tiers.
    ai_awaiting_expert = (
        has_verif
        and verif["claim_assessment"] == "ai_assisted"
        and verif["expert_review"] != "reviewed"
    )
    expert_pending = has_verif and verif["expert_review"] == "pending"
    migrated_incomplete = has_verif and (
        "mechanism_limitation_note" in missing_fields
        or "limitations" in missing_fields
        or verif["citation_metadata"] != "verified"
        or verif["xref_mapping"] == "unchecked"
    )

    # Tier P1: Disputed claims, conflicting metadata/rubric errors, or L1 inflation risk.
    if (
        conflict_details
        or is_disputed_status
        or has_dispute_source
        or l1_missing_dated
        or l1_single_source
        or l1_metadata_only
    ):
        reasons = []
        score = 700
        if conflict_details:
            score += 95
            reasons.append("conflicting_metadata_or_rubric_violation")
        if is_disputed_status:
            score += 80
            reasons.append("disputed_or_l5_claim")
        if has_dispute_source:
            score += 65
            reasons.append("conflicting_literature_source")
        if l1_missing_dated:
            score += 50
            reasons.append("l1_missing_dated_citation")
        if l1_single_source:
            score += 30
            reasons.append("l1_single_source_inflation_risk")
        if l1_metadata_only:
            score += 20
            reasons.append("l1_metadata_only_source_access")
        if ai_awaiting_expert:
            score += 10
            reasons.append("ai_assisted_awaiting_expert_review")
        if "mechanism_limitation_note" in missing_fields:
            score += 5
            reasons.append("empty_mechanism_without_limitation_note")
        if not has_verif:
            score += 5
            reasons.append("unmigrated_legacy_record")
        if not mech:
            score += 5
            reasons.append("missing_mechanism")

        if conflict_details:
            action = "Resolve rubric, taxonomy, or verification metadata conflicts before publication."
        elif is_disputed_status:
            action = "Assign domain expert to adjudicate disputed biology and verify balanced supporting/contrasting sources."
        elif has_dispute_source:
            action = "Review contrasting literature source with domain expert to confirm epistemic status and scope caveats."
        elif l1_missing_dated:
            action = "Audit L1 claim: verify primary multi-system citations or downgrade evidence tier."
        else:
            action = "Audit L1 consensus claim against >=2 independent studies or downgrade to L2 during structured migration."

        return {
            **base_entry,
            "tier": "P1",
            "tier_label": TIER_METADATA["P1"]["label"],
            "priority_score": score,
            "reasons": reasons,
            "conflict_details": conflict_details,
            "missing_fields": missing_fields,
            "boundary_violation": False,
            "recommended_action": action,
        }

    # Tier P2: Structured AI-assisted or curator-staged records awaiting independent expert sign-off.
    if (
        ai_awaiting_expert
        or expert_pending
        or (
            has_verif
            and verif["claim_assessment"] == "curator_reviewed"
            and (pub["needs_verification"] or verif["expert_review"] != "reviewed")
        )
    ):
        reasons = []
        score = 400
        if ai_awaiting_expert:
            reasons.append("ai_assisted_awaiting_expert_review")
        if expert_pending:
            reasons.append("expert_review_pending")
        if verif["claim_assessment"] == "curator_reviewed" and verif["expert_review"] != "reviewed":
            reasons.append("curator_reviewed_awaiting_expert_signoff")
        if conf == "L1":
            score += 30
            reasons.append("high_authority_l1_review")
        elif conf == "L6":
            score += 10
            reasons.append("evidence_tier_l6_pending")
        elif conf == "L2":
            score += 5
        if migrated_incomplete:
            score += 20
            if "mechanism_limitation_note" in missing_fields:
                reasons.append("empty_mechanism_without_limitation_note")
            if "limitations" in missing_fields:
                reasons.append("missing_limitations")
            if verif["citation_metadata"] != "verified":
                reasons.append("citation_metadata_not_verified")
            if verif["xref_mapping"] == "unchecked":
                reasons.append("xref_mapping_unchecked")
        if verif["source_access"] in {"none", "metadata_only"}:
            score += 15
            reasons.append("limited_source_access")
        if kind == "unclassified":
            score += 5
            reasons.append("unclassified_record_kind")

        if "empty_mechanism_without_limitation_note" in reasons:
            action = "Add curated mechanism or explicit limitation note, then route for independent domain-expert review."
        elif conf == "L6":
            action = "Resolve missing primary literature evidence and route for independent domain-expert review."
        else:
            action = "Route AI-assisted curated record to independent human domain expert for sign-off."

        return {
            **base_entry,
            "tier": "P2",
            "tier_label": TIER_METADATA["P2"]["label"],
            "priority_score": score,
            "reasons": reasons,
            "conflict_details": [],
            "missing_fields": missing_fields,
            "boundary_violation": False,
            "recommended_action": action,
        }

    # Tier P3: Unverified, L6 evidence-pending, and unmigrated legacy backlog.
    p3_reasons: list[str] = []
    score = 100
    if conf == "L6":
        score += 40
        p3_reasons.append("evidence_tier_l6_pending")
    if not dated:
        score += 25
        p3_reasons.append("missing_dated_citation")
    if pub["needs_verification"]:
        score += 15
        p3_reasons.append("needs_verification_flag")
    if not (has_verif and has_sources and has_xrefs):
        score += 10
        p3_reasons.append("unmigrated_legacy_record")
    if not mech and not (has_verif and any("mechanism" in str(x).lower() for x in limitations)):
        score += 10
        p3_reasons.append("missing_mechanism")
    if "external_mapping" in missing_fields:
        score += 5
        p3_reasons.append("missing_external_mapping")
    if kind == "unclassified":
        score += 5
        p3_reasons.append("unclassified_record_kind")
    if epi == "unreviewed":
        score += 5
        p3_reasons.append("unreviewed_epistemic_status")
    if has_verif and verif["claim_assessment"] == "unassessed":
        score += 10
        p3_reasons.append("claim_unassessed")
    if has_verif and verif["expert_review"] != "reviewed":
        score += 5
        p3_reasons.append("no_independent_expert_review")

    if p3_reasons:
        if conf == "L6":
            action = "Verify primary literature, migrate to structured verification schema, and assess evidence tier."
        elif not dated:
            action = "Verify primary literature citations against Europe PMC or Crossref and migrate to structured schema."
        else:
            action = "Migrate legacy record to structured verification, sources, xrefs, record_kind, and epistemic_status."
        return {
            **base_entry,
            "tier": "P3",
            "tier_label": TIER_METADATA["P3"]["label"],
            "priority_score": score,
            "reasons": p3_reasons,
            "conflict_details": [],
            "missing_fields": missing_fields,
            "boundary_violation": False,
            "recommended_action": action,
        }

    # Cleared: fully migrated, verified, non-flagged, non-disputed, independently expert-reviewed.
    return {
        **base_entry,
        "tier": "cleared",
        "tier_label": "Cleared (no review required)",
        "priority_score": 0,
        "reasons": [],
        "conflict_details": [],
        "missing_fields": [],
        "boundary_violation": False,
        "recommended_action": "No review action required.",
    }


def collect_so_references(elements: list[dict], taxonomy: dict) -> dict[str, dict]:
    """Collect unique Sequence Ontology (SO) terms across non-flagged records and taxonomy anchors."""
    refs: dict[str, dict] = {}

    def ensure(so_id: str) -> dict:
        if so_id not in refs:
            refs[so_id] = {
                "id": so_id,
                "record_ids": set(),
                "labels": set(),
                "taxonomy_domains": set(),
                "sources": set(),
            }
        return refs[so_id]

    for raw_record in elements:
        # Defense in depth: skip safety-flagged records and always project through public_projection.
        if raw_record.get("safety_flags"):
            continue
        pub = public_projection(raw_record)
        rec_id = pub["id"]
        for xref in pub.get("xrefs", []):
            if xref.get("db") == "SO":
                so_id = str(xref.get("id", "")).strip()
                if SO_ID_RE.fullmatch(so_id):
                    slot = ensure(so_id)
                    slot["record_ids"].add(rec_id)
                    label = str(xref.get("label", "")).strip()
                    if label:
                        slot["labels"].add(label)
                    slot["sources"].add("xrefs")
        for term in pub.get("ontology_terms", []):
            so_id = str(term).strip()
            if SO_ID_RE.fullmatch(so_id):
                slot = ensure(so_id)
                slot["record_ids"].add(rec_id)
                slot["sources"].add("ontology_terms")

    for domain_letter, domain_info in sorted(taxonomy.items()):
        so_id = str(domain_info.get("so", "")).strip()
        if SO_ID_RE.fullmatch(so_id):
            slot = ensure(so_id)
            slot["taxonomy_domains"].add(domain_letter)
            slot["sources"].add("taxonomy")

    return {
        so_id: {
            "id": so_id,
            "record_ids": sorted(slot["record_ids"]),
            "labels": sorted(slot["labels"]),
            "taxonomy_domains": sorted(slot["taxonomy_domains"]),
            "sources": sorted(slot["sources"]),
        }
        for so_id, slot in sorted(refs.items())
    }


def _extract_ols4_replacements(term: dict) -> list[str]:
    candidates: list[str] = []
    raw_values = []
    for key in ("term_replaced_by", "replaced_by"):
        val = term.get(key)
        if isinstance(val, str):
            raw_values.append(val)
        elif isinstance(val, list):
            raw_values.extend(str(item) for item in val)
    annotation = term.get("annotation")
    if isinstance(annotation, dict):
        for key in ("term replaced by", "term_replaced_by", "consider"):
            val = annotation.get(key)
            if isinstance(val, str):
                raw_values.append(val)
            elif isinstance(val, list):
                raw_values.extend(str(item) for item in val)
    for text in raw_values:
        cleaned = text.strip()
        if not cleaned:
            continue
        if SO_ID_RE.fullmatch(cleaned):
            candidates.append(cleaned)
        else:
            match = OBO_SO_IRI_RE.search(cleaned)
            if match:
                candidates.append(f"SO:{match.group(1)}")
    return sorted(set(candidates))


def check_live_so_drift(
    elements: list[dict],
    taxonomy: dict,
    *,
    timeout: int = 15,
    fetcher=None,
    limit: int | None = None,
) -> dict:
    """Query EBI OLS4 over IPv4 to detect obsolete, missing, or label-drifted SO terms.

    Read-only: never modifies source data. Always skips safety-flagged records.
    """
    so_refs = collect_so_references(elements, taxonomy)
    so_ids = sorted(so_refs)
    if limit is not None:
        so_ids = so_ids[:limit]

    fetch = fetcher or (lambda url: fetch_json_ipv4(url, timeout=timeout))

    ok_count = 0
    obsolete_terms: list[dict] = []
    not_found_terms: list[dict] = []
    label_drift_terms: list[dict] = []
    network_errors: list[dict] = []

    for so_id in so_ids:
        ref = so_refs[so_id]
        short = so_id.replace(":", "_")
        url = (
            "https://www.ebi.ac.uk/ols4/api/ontologies/so/terms?"
            + urllib.parse.urlencode({"iri": f"http://purl.obolibrary.org/obo/{short}"})
        )
        status, data, err = fetch(url)
        if status == 404:
            not_found_terms.append(
                {
                    "id": so_id,
                    "record_ids": ref["record_ids"],
                    "taxonomy_domains": ref["taxonomy_domains"],
                    "local_labels": ref["labels"],
                    "detail": "HTTP 404 from EBI OLS4",
                }
            )
            continue
        if status == 0 or not isinstance(data, dict):
            network_errors.append(
                {
                    "id": so_id,
                    "record_ids": ref["record_ids"],
                    "taxonomy_domains": ref["taxonomy_domains"],
                    "detail": err or "unexpected EBI OLS4 response",
                }
            )
            continue

        terms = (data.get("_embedded") or {}).get("terms") or []
        if not terms:
            not_found_terms.append(
                {
                    "id": so_id,
                    "record_ids": ref["record_ids"],
                    "taxonomy_domains": ref["taxonomy_domains"],
                    "local_labels": ref["labels"],
                    "detail": "term not returned by EBI OLS4",
                }
            )
            continue

        term = terms[0]
        remote_label = str(term.get("label") or "")
        is_obsolete = bool(term.get("is_obsolete"))
        if is_obsolete:
            obsolete_terms.append(
                {
                    "id": so_id,
                    "remote_label": remote_label,
                    "local_labels": ref["labels"],
                    "replacement_candidates": _extract_ols4_replacements(term),
                    "record_ids": ref["record_ids"],
                    "taxonomy_domains": ref["taxonomy_domains"],
                }
            )
            continue

        mismatched_labels = [
            lbl for lbl in ref["labels"]
            if remote_label and lbl.lower() != remote_label.lower()
        ]
        if mismatched_labels:
            label_drift_terms.append(
                {
                    "id": so_id,
                    "remote_label": remote_label,
                    "local_labels": ref["labels"],
                    "mismatched_labels": mismatched_labels,
                    "record_ids": ref["record_ids"],
                    "taxonomy_domains": ref["taxonomy_domains"],
                }
            )
            continue

        ok_count += 1

    has_drift = bool(obsolete_terms or not_found_terms or label_drift_terms)
    has_errors = bool(network_errors)
    return {
        "enabled": True,
        "registry": "EBI OLS4 (Sequence Ontology)",
        "unique_so_terms_indexed": len(so_refs),
        "checked": len(so_ids),
        "ok_count": ok_count,
        "obsolete_count": len(obsolete_terms),
        "not_found_count": len(not_found_terms),
        "label_drift_count": len(label_drift_terms),
        "network_error_count": len(network_errors),
        "has_drift": has_drift,
        "has_errors": has_errors,
        "obsolete_terms": obsolete_terms,
        "not_found_terms": not_found_terms,
        "label_drift_terms": label_drift_terms,
        "network_errors": network_errors,
    }


def build_review_queue(
    catalog_path: Path | None = None,
    *,
    taxonomy_path: Path | None = None,
    tiers: list[str] | tuple[str, ...] | None = None,
    domain: str | None = None,
    limit: int | None = None,
    check_live: bool = False,
    timeout: int = 15,
    fetcher=None,
    live_limit: int | None = None,
) -> dict:
    """Build a deterministic risk-stratified governance review queue and optional drift report."""
    bundle = load_catalog_bundle(catalog_path, taxonomy_path)
    elements = bundle["elements"]
    taxonomy = bundle["taxonomy"]
    tag_groups = bundle["tag_groups"]

    selected_tiers = list(TIER_ORDER) if not tiers else [t for t in TIER_ORDER if t in set(tiers)]
    if domain is not None:
        domain = domain.strip().upper()
        if domain not in taxonomy and domain not in EXPECTED_DOMAINS:
            raise ValueError(f"unknown taxonomy domain: {domain!r}")
    if limit is not None and limit < 0:
        raise ValueError("--limit must be a non-negative integer")
    if live_limit is not None and live_limit < 0:
        raise ValueError("--live-limit must be a non-negative integer")

    grouped: dict[str, list[dict]] = {tier: [] for tier in TIER_ORDER}
    cleared_count = 0
    safety_flagged_count = 0
    boundary_violation_count = 0
    reason_counts: Counter[str] = Counter()
    missing_field_counts: Counter[str] = Counter()
    domain_tier_counts: dict[str, dict[str, int]] = {}

    for raw_record in elements:
        if domain is not None and raw_record.get("category") != domain:
            continue
        item = triage_record(raw_record, tag_groups, taxonomy)
        if item["safety_flags"]:
            safety_flagged_count += 1
        if item["boundary_violation"]:
            boundary_violation_count += 1
        tier = item["tier"]
        if tier == "cleared":
            cleared_count += 1
            continue
        grouped[tier].append(item)
        for reason in item["reasons"]:
            reason_counts[reason] += 1
        for field in item["missing_fields"]:
            missing_field_counts[field] += 1
        dom = item["category"]
        if dom not in domain_tier_counts:
            domain_tier_counts[dom] = {t: 0 for t in TIER_ORDER}
        domain_tier_counts[dom][tier] += 1

    for tier in TIER_ORDER:
        grouped[tier].sort(key=lambda entry: (-entry["priority_score"], entry["id"]))

    review_queue: dict[str, dict] = {}
    for tier in selected_tiers:
        all_items = grouped[tier]
        sliced = all_items[:limit] if limit is not None else all_items
        meta = TIER_METADATA[tier]
        review_queue[tier] = {
            "tier": tier,
            "key": meta["key"],
            "label": meta["label"],
            "description": meta["description"],
            "total": len(all_items),
            "returned": len(sliced),
            "items": sliced,
        }

    if check_live:
        scoped_elements = (
            [rec for rec in elements if rec.get("category") == domain]
            if domain is not None
            else elements
        )
        scoped_taxonomy = (
            {domain: taxonomy[domain]} if (domain is not None and domain in taxonomy) else taxonomy
        )
        drift_report = check_live_so_drift(
            scoped_elements,
            scoped_taxonomy,
            timeout=timeout,
            fetcher=fetcher,
            limit=live_limit,
        )
    else:
        scoped_elements = (
            [rec for rec in elements if rec.get("category") == domain]
            if domain is not None
            else elements
        )
        scoped_taxonomy = (
            {domain: taxonomy[domain]} if (domain is not None and domain in taxonomy) else taxonomy
        )
        so_refs = collect_so_references(scoped_elements, scoped_taxonomy)
        drift_report = {
            "enabled": False,
            "registry": "EBI OLS4 (Sequence Ontology)",
            "unique_so_terms_indexed": len(so_refs),
            "checked": 0,
            "ok_count": 0,
            "obsolete_count": 0,
            "not_found_count": 0,
            "label_drift_count": 0,
            "network_error_count": 0,
            "has_drift": False,
            "has_errors": False,
            "obsolete_terms": [],
            "not_found_terms": [],
            "label_drift_terms": [],
            "network_errors": [],
        }

    queued_total = sum(len(grouped[t]) for t in TIER_ORDER)
    return {
        "tool": "genesis-audit-governance",
        "schema_version": SCHEMA_VERSION,
        "catalog_version": bundle["catalog_version"],
        "live_check_enabled": bool(check_live),
        "filters": {
            "tiers": selected_tiers,
            "domain": domain,
            "limit": limit,
        },
        "summary": {
            "total_records": queued_total + cleared_count,
            "queued_records": queued_total,
            "cleared_records": cleared_count,
            "safety_flagged_records": safety_flagged_count,
            "safety_boundary_violations": boundary_violation_count,
            "tier_counts": {t: len(grouped[t]) for t in TIER_ORDER},
            "reason_counts": dict(sorted(reason_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
            "missing_field_counts": dict(
                sorted(missing_field_counts.items(), key=lambda kv: (-kv[1], kv[0]))
            ),
            "domain_tier_counts": dict(sorted(domain_tier_counts.items())),
        },
        "review_queue": review_queue,
        "registry_drift": drift_report,
    }


def _md_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def render_markdown(report: dict) -> str:
    """Render a deterministic Markdown triage report with zero em dashes or middots."""
    summary = report["summary"]
    drift = report["registry_drift"]
    filters = report["filters"]
    lines: list[str] = [
        "# GENESIS Governance Review Queue",
        "",
        "Risk-stratified human-oversight queue for Artificial Intelligence (AI)-assisted and legacy "
        "catalog curation, generated by `scripts/audit_governance.py` using fail-closed safety "
        "projection (`catalog.public_projection`).",
        "",
        f"- Catalog version: `{report['catalog_version']}`",
        f"- Total records audited: `{summary['total_records']}` "
        f"(queued: `{summary['queued_records']}`, cleared: `{summary['cleared_records']}`)",
        f"- Safety-flagged records (annotation-only): `{summary['safety_flagged_records']}` "
        f"(boundary violations: `{summary['safety_boundary_violations']}`)",
        f"- Active filters: tiers `{', '.join(filters['tiers'])}`, "
        f"domain `{filters['domain'] or 'all'}`, per-tier limit `{filters['limit'] if filters['limit'] is not None else 'none'}`",
        f"- Live Sequence Ontology (SO) drift check via European Bioinformatics Institute (EBI) "
        f"Ontology Lookup Service (OLS4): `{'enabled' if drift['enabled'] else 'offline'}` "
        f"(indexed unique SO terms: `{drift['unique_so_terms_indexed']}`)",
        "",
        "## Review Tier Summary",
        "",
        "| Tier | Queue | Queued | Shown | Scope |",
        "|---|---|---:|---:|---|",
    ]

    for tier in TIER_ORDER:
        meta = TIER_METADATA[tier]
        queued = summary["tier_counts"][tier]
        shown = report["review_queue"][tier]["returned"] if tier in report["review_queue"] else 0
        lines.append(
            f"| `{tier}` | {_md_cell(meta['label'])} | {queued} | {shown} | {_md_cell(meta['description'])} |"
        )

    if summary["reason_counts"]:
        lines.extend(
            [
                "",
                "## Risk Signal Counts",
                "",
                "| Signal | Records |",
                "|---|---:|",
            ]
        )
        for reason, count in summary["reason_counts"].items():
            lines.append(f"| `{_md_cell(reason)}` | {count} |")

    for tier in filters["tiers"]:
        bucket = report["review_queue"][tier]
        meta = TIER_METADATA[tier]
        lines.extend(
            [
                "",
                f"## {meta['heading']}",
                "",
                f"{meta['description']} Showing `{bucket['returned']}` of `{bucket['total']}` record(s).",
                "",
            ]
        )
        if not bucket["items"]:
            lines.append("No records in this tier for the current filter.")
            continue

        lines.extend(
            [
                "| ID | Name | Domain | Confidence | Status | Signals | Recommended Action |",
                "|---|---|---|---|---|---|---|",
            ]
        )
        for item in bucket["items"]:
            status_parts = [item["epistemic_status"]]
            if item["safety_flags"]:
                status_parts.append(f"flags: {', '.join(item['safety_flags'])}")
            else:
                status_parts.append(f"assessment: {item['claim_assessment']}")
                status_parts.append(f"expert: {item['expert_review']}")
            signals = ", ".join(item["reasons"])
            lines.append(
                f"| `{_md_cell(item['id'])}` | {_md_cell(item['name'])} | `{_md_cell(item['category'])}` "
                f"| `{_md_cell(item['confidence'])}` | {_md_cell('; '.join(status_parts))} "
                f"| `{_md_cell(signals)}` | {_md_cell(item['recommended_action'])} |"
            )

    lines.extend(["", "## External Sequence Ontology Drift Audit", ""])
    if not drift["enabled"]:
        lines.append(
            f"Offline deterministic mode: `{drift['unique_so_terms_indexed']}` unique SO terms "
            "were indexed across non-flagged records and taxonomy domain anchors. Run "
            "`python3 scripts/audit_governance.py --check-live` outside Continuous Integration (CI) "
            "to query EBI OLS4 for obsolete or drifted terms."
        )
    else:
        lines.append(
            f"Checked `{drift['checked']}` of `{drift['unique_so_terms_indexed']}` unique SO terms "
            f"against EBI OLS4: `{drift['ok_count']}` active/aligned, `{drift['obsolete_count']}` obsolete, "
            f"`{drift['not_found_count']}` not found, `{drift['label_drift_count']}` label drift, "
            f"`{drift['network_error_count']}` network error(s)."
        )
        if drift["obsolete_terms"]:
            lines.extend(
                [
                    "",
                    "### Obsolete Sequence Ontology Terms",
                    "",
                    "| SO Term | Remote Label | Replacements | Affected Records | Taxonomy Domains |",
                    "|---|---|---|---|---|",
                ]
            )
            for row in drift["obsolete_terms"]:
                repl = ", ".join(row["replacement_candidates"]) or "none listed"
                recs = ", ".join(row["record_ids"]) or "none"
                doms = ", ".join(row["taxonomy_domains"]) or "none"
                lines.append(
                    f"| `{_md_cell(row['id'])}` | {_md_cell(row['remote_label'])} "
                    f"| {_md_cell(repl)} | {_md_cell(recs)} | {_md_cell(doms)} |"
                )
        if drift["not_found_terms"]:
            lines.extend(
                [
                    "",
                    "### Missing Sequence Ontology Terms",
                    "",
                    "| SO Term | Detail | Affected Records | Taxonomy Domains |",
                    "|---|---|---|---|",
                ]
            )
            for row in drift["not_found_terms"]:
                recs = ", ".join(row["record_ids"]) or "none"
                doms = ", ".join(row["taxonomy_domains"]) or "none"
                lines.append(
                    f"| `{_md_cell(row['id'])}` | {_md_cell(row['detail'])} "
                    f"| {_md_cell(recs)} | {_md_cell(doms)} |"
                )
        if drift["label_drift_terms"]:
            lines.extend(
                [
                    "",
                    "### Label Drift",
                    "",
                    "| SO Term | Local Label(s) | EBI OLS4 Label | Affected Records |",
                    "|---|---|---|---|",
                ]
            )
            for row in drift["label_drift_terms"]:
                local = ", ".join(row["mismatched_labels"])
                recs = ", ".join(row["record_ids"]) or "none"
                lines.append(
                    f"| `{_md_cell(row['id'])}` | {_md_cell(local)} "
                    f"| {_md_cell(row['remote_label'])} | {_md_cell(recs)} |"
                )
        if drift["network_errors"]:
            lines.extend(
                [
                    "",
                    "### Lookup Errors",
                    "",
                    "| SO Term | Error | Affected Records |",
                    "|---|---|---|",
                ]
            )
            for row in drift["network_errors"]:
                recs = ", ".join(row["record_ids"]) or "none"
                lines.append(
                    f"| `{_md_cell(row['id'])}` | {_md_cell(row['detail'])} | {_md_cell(recs)} |"
                )

    return "\n".join(lines) + "\n"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build deterministic GENESIS governance review queues and optional EBI OLS4 drift audits."
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown", "md"),
        default="json",
        help="Output format: json (default) or markdown/md.",
    )
    parser.add_argument(
        "--tier",
        dest="tiers",
        action="append",
        choices=TIER_ORDER,
        default=None,
        help="Restrict output to one or more review tiers (repeatable: --tier P0 --tier P1).",
    )
    parser.add_argument(
        "--domain",
        default=None,
        help="Restrict triage to a single taxonomy domain letter (A-S or U).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of items returned per tier (summary retains full counts).",
    )
    parser.add_argument(
        "--catalog-path",
        type=Path,
        default=None,
        help="Override path to elements.json (default: data/elements.json).",
    )
    parser.add_argument(
        "--taxonomy-path",
        type=Path,
        default=None,
        help="Override path to taxonomy.json (default: data/taxonomy.json).",
    )
    parser.add_argument(
        "--check-live",
        action="store_true",
        help="Query EBI OLS4 over IPv4 to detect obsolete or drifted Sequence Ontology terms (read-only).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=15,
        help="Per-request HTTP timeout in seconds when --check-live is enabled (default: 15).",
    )
    parser.add_argument(
        "--live-limit",
        type=int,
        default=None,
        help="Optional cap on unique SO terms queried when --check-live is enabled.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Write the JSON or Markdown report to this file instead of stdout.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Emit compact single-line JSON (ignored for Markdown format).",
    )
    return parser


def main(argv: list[str] | None = None, *, fetcher=None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        report = build_review_queue(
            catalog_path=args.catalog_path,
            taxonomy_path=args.taxonomy_path,
            tiers=args.tiers,
            domain=args.domain,
            limit=args.limit,
            check_live=args.check_live,
            timeout=args.timeout,
            fetcher=fetcher,
            live_limit=args.live_limit,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if args.format in {"markdown", "md"}:
        output = render_markdown(report)
    else:
        output = (
            json.dumps(
                report,
                indent=None if args.compact else 2,
                ensure_ascii=False,
            )
            + "\n"
        )

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)

    has_safety_violation = report["summary"]["safety_boundary_violations"] > 0
    drift = report["registry_drift"]
    has_live_issue = bool(drift["enabled"] and (drift["has_drift"] or drift["has_errors"]))
    return 1 if (has_safety_violation or has_live_issue) else 0


if __name__ == "__main__":
    raise SystemExit(main())
