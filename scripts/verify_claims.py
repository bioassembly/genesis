#!/usr/bin/env python3
"""Deterministic and optional live verifier for GENESIS genomic claim proposals.

Stdlib only (Python 3.10+). Validates AI-assisted and human claim proposals
against schema/claim_proposal.schema.json, element and public record schemas,
fail-closed safety boundaries (schema/public_policy.json), rubric evidence
rules, structured verification consistency, anti-fabrication guards, and
optional IPv4-only live registry checks (--live).
"""

from __future__ import annotations

import argparse
import copy
import datetime
import http.client
import json
import os
import re
import socket
import ssl
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from catalog import (  # noqa: E402
    ANNOTATION_ONLY_DEFINITION,
    DISALLOWED_EXPERT_PATTERNS,
    FLAGGED_ALLOWED_SOURCE_FIELDS,
    FLAGGED_CONTENT_PATTERNS,
    LEGACY_BIB_RE,
    LITERATURE_SOURCE_KINDS,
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
    record_dated_citation_present,
    release_version,
    verification_errors,
)
from schema_checks import schema_errors  # noqa: E402

PROPOSAL_SCHEMA_VERSION = "1.0.0"

STRICT_PMID_RE = re.compile(r"^PMID:[1-9][0-9]*$")
STRICT_PMCID_RE = re.compile(r"^PMCID:PMC[1-9][0-9]*$")
STRICT_DOI_RE = re.compile(r"^DOI:10\.[0-9]{4,9}/[^\s]+$")
NON_LIT_SOURCE_PREFIX_RE = re.compile(
    r"^(?:SO|JASPAR|DFAM|RFAM|IGEM|GENCODE|REGULONDB|ENSEMBL|ENCODE):",
    re.IGNORECASE,
)
PLACEHOLDER_TEXT_RE = re.compile(
    r"\b(?:needs verification|tbd|todo|placeholder|lorem ipsum|n/a)\b",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"\b(1[89][0-9]{2}|20[0-9]{2})\b")

XREF_PATTERNS = {
    "SO": re.compile(r"^SO:[0-9]{7}$"),
    "JASPAR": re.compile(r"^(?:MA|UN|CN|PB|PF|PH|SD)[0-9]{4}\.[0-9]+$"),
    "Dfam": re.compile(r"^DF[0-9]{9}(?:\.[0-9]+)?$"),
    "Rfam": re.compile(r"^RF[0-9]{5}$"),
    "iGEM": re.compile(r"^BBa_[A-Za-z0-9_]+$"),
}

EM_DASH = "\u2014"
MIDDOT_SEP = " \u00b7 "


class _IPv4HTTPSConnection(http.client.HTTPSConnection):
    """HTTPS connection restricted to IPv4 (AF_INET) sockets."""

    def connect(self):
        last_err = None
        addrinfos = socket.getaddrinfo(
            self.host, self.port, socket.AF_INET, socket.SOCK_STREAM
        )
        for family, socktype, proto, _, sockaddr in addrinfos:
            sock = None
            try:
                sock = socket.socket(family, socktype, proto)
                sock.settimeout(self.timeout)
                sock.connect(sockaddr)
                if self._tunnel_host:
                    self.sock = sock
                    self._tunnel()
                self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
                return
            except OSError as exc:
                last_err = exc
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass
                self.sock = None
        raise last_err or OSError(f"IPv4 connection failed for {self.host}:{self.port}")


class _IPv4HTTPSHandler(urllib.request.HTTPSHandler):
    """urllib HTTPS handler using IPv4-only sockets without global monkey-patching."""

    def https_open(self, req):
        return self.do_open(_IPv4HTTPSConnection, req, context=self._context)


def fetch_json_ipv4(url: str, timeout: int = 15, retries: int = 2) -> tuple[int, dict | list | None, str]:
    """Fetch JSON over HTTPS using IPv4 only. Returns (status_code, payload, error_message)."""
    user_agent = f"GENESIS-VerifyClaims/{release_version()} (+https://github.com/bioassembly/genesis)"
    opener = urllib.request.build_opener(
        _IPv4HTTPSHandler(context=ssl.create_default_context())
    )
    last_err = ""
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": user_agent, "Accept": "application/json"},
            )
            with opener.open(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
                return int(getattr(resp, "status", 200)), json.loads(raw), ""
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return 404, None, f"HTTP 404 for {url}"
            last_err = f"HTTP {exc.code}: {exc.reason}"
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_err = str(exc)
        if attempt < retries:
            time.sleep(0.5 * (attempt + 1))
    return 0, None, last_err


def load_verification_context(catalog_path: Path | None = None) -> dict:
    """Load schemas, vocabularies, and the current catalog snapshot."""
    cat_path = catalog_path or (ROOT / "data/elements.json")
    catalog_doc = json.loads(cat_path.read_text(encoding="utf-8"))
    elements = catalog_doc.get("elements", [])
    return {
        "proposal_schema": json.loads(
            (ROOT / "schema/claim_proposal.schema.json").read_text(encoding="utf-8")
        ),
        "element_schema": json.loads(
            (ROOT / "schema/element.schema.json").read_text(encoding="utf-8")
        ),
        "public_schema": json.loads(
            (ROOT / "schema/public_record.schema.json").read_text(encoding="utf-8")
        ),
        "taxonomy": parse_taxonomy(),
        "tag_groups": evidence_tag_groups(),
        "elements": elements,
        "elements_by_id": {rec["id"]: rec for rec in elements if isinstance(rec, dict) and "id" in rec},
        "catalog_version": str(catalog_doc.get("_meta", {}).get("version") or release_version()),
    }


def _check_calendar_date(value: str, label: str, errors: list[str]) -> None:
    if not value:
        return
    date_part = value[:10]
    try:
        datetime.date.fromisoformat(date_part)
    except ValueError:
        errors.append(f"{label}: invalid calendar date {value!r}")


def _find_typography_issues(value, path: str, issues: list[str]) -> None:
    if isinstance(value, str):
        if EM_DASH in value:
            issues.append(f"{path}: contains disallowed em dash (U+2014)")
        if MIDDOT_SEP in value:
            issues.append(f"{path}: contains disallowed middot separator (U+00B7)")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            _find_typography_issues(item, f"{path}[{idx}]", issues)
    elif isinstance(value, dict):
        for key, item in value.items():
            _find_typography_issues(item, f"{path}.{key}", issues)


def _scan_flagged_proposal_text(proposal: dict, errors: list[str]) -> None:
    """Ensure proposal envelope text fields touching a flagged record contain no restricted content."""
    text_fields: list[tuple[str, str]] = [
        ("claim_summary", str(proposal.get("claim_summary", ""))),
        ("rationale", str(proposal.get("rationale", ""))),
    ]
    for idx, lim in enumerate(proposal.get("limitations") or []):
        text_fields.append((f"limitations[{idx}]", str(lim)))
    dispute = proposal.get("dispute")
    if isinstance(dispute, dict):
        text_fields.append(("dispute.position", str(dispute.get("position", ""))))
    meta = proposal.get("metadata")
    if isinstance(meta, dict):
        for key, val in meta.items():
            if isinstance(val, str):
                text_fields.append((f"metadata.{key}", val))
    for container_name in ("proposed_changes", "proposed_element"):
        container = proposal.get(container_name)
        if isinstance(container, dict):
            verif = container.get("verification")
            if isinstance(verif, dict) and verif.get("claim_assessment_note"):
                text_fields.append(
                    (f"{container_name}.verification.claim_assessment_note", str(verif["claim_assessment_note"]))
                )
    top_verif = proposal.get("verification")
    if isinstance(top_verif, dict) and top_verif.get("claim_assessment_note"):
        text_fields.append(
            ("verification.claim_assessment_note", str(top_verif["claim_assessment_note"]))
        )
    for field_name, text in text_fields:
        for pattern in FLAGGED_CONTENT_PATTERNS:
            if pattern.search(text):
                errors.append(
                    f"safety-flagged proposal field {field_name} matches restricted content pattern"
                )
                break


def _apply_envelope_structured_fields(
    proposal: dict,
    candidate: dict,
    payload_source: dict | None,
    is_patch: bool,
    errors: list[str],
    notes: list[str],
) -> None:
    """Merge optional top-level sources, xrefs, verification, and limitations onto candidate."""
    explicit_legacy_refs = bool(
        isinstance(payload_source, dict) and payload_source.get("references")
    )
    explicit_legacy_ont_or_db = bool(
        isinstance(payload_source, dict)
        and (payload_source.get("ontology_terms") or payload_source.get("databases"))
    )

    for key in ("sources", "xrefs", "verification"):
        if key in proposal:
            if isinstance(payload_source, dict) and key in payload_source and payload_source[key] != proposal[key]:
                errors.append(
                    f"conflicting {key} provided at both proposal top level and payload"
                )
            else:
                candidate[key] = copy.deepcopy(proposal[key])

    if "limitations" in proposal:
        lims = list(proposal["limitations"])
        if "verification" in candidate and isinstance(candidate["verification"], dict):
            existing_lims = candidate["verification"].get("limitations")
            if existing_lims and existing_lims != lims:
                errors.append(
                    "conflicting limitations provided at proposal top level and verification.limitations"
                )
            else:
                candidate["verification"]["limitations"] = lims

    # On partial patches migrating a legacy catalog record, retire inherited legacy
    # fields automatically unless the proposal itself supplied them alongside structured fields.
    if is_patch:
        if "sources" in candidate and not explicit_legacy_refs and "references" in candidate:
            del candidate["references"]
            notes.append("retired inherited legacy references field during structured sources merge")
        if "xrefs" in candidate and not explicit_legacy_ont_or_db:
            retired = []
            if "ontology_terms" in candidate:
                del candidate["ontology_terms"]
                retired.append("ontology_terms")
            if "databases" in candidate:
                del candidate["databases"]
                retired.append("databases")
            if retired:
                notes.append(
                    f"retired inherited legacy {', '.join(retired)} field(s) during structured xrefs merge"
                )


def _materialize_candidate(
    proposal: dict,
    elements_by_id: dict[str, dict],
) -> tuple[dict | None, dict | None, list[str], list[str]]:
    """Construct the candidate element record from the proposal and target catalog record."""
    errors: list[str] = []
    notes: list[str] = []
    claim_type = proposal.get("claim_type")
    target_id = proposal.get("target_id")
    has_full = "proposed_element" in proposal
    has_patch = "proposed_changes" in proposal

    if has_full and has_patch:
        errors.append("proposal must not supply both proposed_element and proposed_changes")
        return None, None, errors, notes

    if claim_type == "new_element":
        if target_id is not None:
            errors.append("new_element proposal must omit target_id or set target_id=null")
        if "dispute" in proposal:
            errors.append("new_element proposal must not include a dispute block")
        if not has_full:
            errors.append("new_element proposal requires proposed_element")
            return None, None, errors, notes
        candidate = copy.deepcopy(proposal["proposed_element"])
        cid = candidate.get("id")
        if cid in elements_by_id:
            errors.append(f"proposed_element id {cid} already exists in catalog; use update_record")
        _apply_envelope_structured_fields(
            proposal, candidate, proposal["proposed_element"], False, errors, notes
        )
        return candidate, None, errors, notes

    if not target_id:
        errors.append(f"{claim_type} proposal requires target_id")
        return None, None, errors, notes

    target = elements_by_id.get(target_id)
    if target is None:
        errors.append(f"target_id {target_id} was not found in catalog")
        return None, None, errors, notes

    if has_full:
        candidate = copy.deepcopy(proposal["proposed_element"])
        if candidate.get("id") != target_id:
            errors.append(
                f"proposed_element id {candidate.get('id')!r} does not match target_id {target_id!r}"
            )
        _apply_envelope_structured_fields(
            proposal, candidate, proposal["proposed_element"], False, errors, notes
        )
        return candidate, target, errors, notes

    patch = proposal.get("proposed_changes")
    if isinstance(patch, dict) and "id" in patch and patch["id"] != target_id:
        errors.append(f"proposed_changes cannot modify record id ({patch['id']!r} != {target_id!r})")

    has_any_change = bool(
        (isinstance(patch, dict) and len(patch) > 0)
        or any(k in proposal for k in ("sources", "xrefs", "verification", "limitations"))
    )
    if claim_type == "update_record" and not has_any_change:
        errors.append(
            "update_record proposal must supply proposed_changes, proposed_element, or structured fields"
        )
    if claim_type == "annotation_review":
        has_verif = "verification" in proposal or (
            isinstance(patch, dict) and "verification" in patch
        )
        if not has_verif:
            errors.append("annotation_review proposal requires a verification block")

    candidate = copy.deepcopy(target)
    if isinstance(patch, dict):
        for key, val in patch.items():
            candidate[key] = copy.deepcopy(val)
    _apply_envelope_structured_fields(proposal, candidate, patch, True, errors, notes)
    return candidate, target, errors, notes


def _check_safety_boundary(
    proposal: dict,
    candidate: dict,
    target: dict | None,
    public_schema: dict,
    errors: list[str],
) -> tuple[bool, dict]:
    """Enforce fail-closed biosecurity rules on flagged records and proposals touching them."""
    target_flags = set((target or {}).get("safety_flags") or [])
    candidate_flags = set(candidate.get("safety_flags") or [])
    unknown_flags = sorted(candidate_flags - SAFETY_FLAGS)
    if unknown_flags:
        errors.append(f"unknown safety flags: {', '.join(unknown_flags)}")

    if target_flags:
        removed = sorted(target_flags - candidate_flags)
        if removed:
            errors.append(
                f"cannot remove existing safety_flags ({', '.join(removed)}) via proposal; "
                "requires independent second-curator safety review"
            )

    is_flagged = bool(target_flags or candidate_flags)
    effective_candidate = candidate
    if is_flagged:
        withheld_top = [
            k for k in ("sources", "xrefs", "verification")
            if (k == "verification" and k in proposal) or bool(proposal.get(k))
        ]
        if withheld_top:
            errors.append(
                f"safety-flagged proposal must not attach withheld top-level field(s): {', '.join(withheld_top)}"
            )
        if target_flags - candidate_flags:
            effective_candidate = copy.deepcopy(candidate)
            effective_candidate["safety_flags"] = sorted(target_flags | candidate_flags)
        for reason in flagged_boundary_errors(effective_candidate):
            errors.append(reason)
        _scan_flagged_proposal_text(proposal, errors)

    preview = public_projection(effective_candidate)
    if is_flagged:
        if (
            preview.get("definition") != ANNOTATION_ONLY_DEFINITION
            or preview.get("motif")
            or preview.get("mechanism")
            or preview.get("references")
            or preview.get("sources")
            or preview.get("xrefs")
            or preview.get("databases")
            or preview.get("ontology_terms")
        ):
            errors.append("safety-flagged public projection failed fail-closed redaction check")
    pub_errs = list(
        schema_errors(preview, public_schema, f"{effective_candidate.get('id', 'candidate')} (public)")
    )
    for err in pub_errs:
        errors.append(f"public projection schema error: {err}")
    return is_flagged, preview


def _l1_inflation_flags(candidate: dict) -> tuple[bool, bool, bool]:
    """Return (missing_dated, single_source, metadata_only) L1 consensus inflation flags."""
    if candidate.get("confidence") != "L1" or candidate.get("safety_flags"):
        return False, False, False
    dated = record_dated_citation_present(candidate)
    missing_dated = not dated
    if "sources" in candidate:
        lit_count = len(
            {
                (src["id"].strip(), src["citation"].strip())
                for src in normalize_sources(candidate.get("sources"))
                if src["kind"] in {"primary_research", "review"}
            }
        )
    else:
        lit_count = len(set(LEGACY_BIB_RE.findall(str(candidate.get("references") or ""))))
    single_source = dated and lit_count < 2
    verif = candidate.get("verification") if isinstance(candidate.get("verification"), dict) else None
    metadata_only = bool(verif and verif.get("source_access") == "metadata_only")
    return missing_dated, single_source, metadata_only


def _check_anti_fabrication(
    proposal: dict,
    candidate: dict,
    target: dict | None,
    errors: list[str],
    warnings: list[str],
) -> None:
    """Reject AI self-approval, fabricated reviewer identities, and premature verification clearance."""
    claimant = proposal.get("claimant") or {}
    mode = claimant.get("mode", "")
    claimant_name = str(claimant.get("name", "")).strip()
    verif = candidate.get("verification") if isinstance(candidate.get("verification"), dict) else None

    if mode == "agent_assisted":
        if verif is not None:
            if (
                verif.get("expert_review") == "reviewed"
                or str(verif.get("expert_reviewer", "")).strip()
                or str(verif.get("expert_review_date", "")).strip()
            ):
                errors.append(
                    "anti-fabrication: agent_assisted proposal cannot self-approve "
                    "expert_review='reviewed' or populate expert reviewer fields"
                )
            if verif.get("claim_assessment") == "curator_reviewed":
                errors.append(
                    "anti-fabrication: agent_assisted proposal cannot set "
                    "claim_assessment='curator_reviewed'; use 'ai_assisted' or 'unassessed'"
                )
        if candidate.get("needs_verification") is False:
            # Read-only catalog self-audit of an unchanged unmigrated legacy record warns
            # rather than failing anti-fabrication, while any agent edit stays blocked.
            is_unchanged_legacy_audit = (
                target is not None
                and "verification" not in target
                and target.get("needs_verification") is False
                and candidate == target
                and proposal.get("proposal_id") == f"catalog-audit:{target.get('id')}"
            )
            if is_unchanged_legacy_audit:
                warnings.append(
                    "unmigrated legacy record retains needs_verification=false without a "
                    "structured verification block; independent human review is still required"
                )
            else:
                errors.append(
                    "anti-fabrication: agent_assisted proposal cannot set needs_verification=false; "
                    "independent human review is required"
                )
        if (
            target is not None
            and target.get("confidence") in {"L2", "L3", "L4", "L5", "L6"}
            and candidate.get("confidence") == "L1"
        ):
            warnings.append(
                "agent_assisted proposal promotes confidence tier to L1; "
                "requires human verification of independent multi-system evidence"
            )
    elif mode == "human":
        if DISALLOWED_EXPERT_PATTERNS.search(claimant_name):
            errors.append(
                "anti-fabrication: human claimant name matches disallowed automated or placeholder pattern"
            )
        if claimant.get("model"):
            warnings.append(
                "human claimant included a model identifier; use mode='agent_assisted' if AI-assisted"
            )
        if (
            proposal.get("claim_type") == "new_element"
            and candidate.get("needs_verification") is False
            and verif is None
        ):
            errors.append(
                "anti-fabrication: new_element with needs_verification=false requires a structured verification block"
            )

    if verif is not None:
        if verif.get("source_access") == "metadata_only" and candidate.get("confidence") in {"L1", "L2"}:
            warnings.append(
                f"confidence {candidate['confidence']} claimed with source_access='metadata_only'; "
                "inspect abstracts or full text before finalizing experimental tier"
            )

    l1_missing_dated, l1_single_source, _ = _l1_inflation_flags(candidate)
    if l1_missing_dated:
        warnings.append(
            "L1 consensus claim lacks a verified dated literature citation; "
            "verify primary multi-system citations or downgrade evidence tier"
        )
    if l1_single_source:
        warnings.append(
            "L1 requires independent multi-system experimental support; "
            "fewer than 2 distinct literature sources provided"
        )


def _check_citation_and_xref_format(
    proposal: dict,
    candidate: dict,
    errors: list[str],
    warnings: list[str],
) -> None:
    """Validate citation ID formats, xref accession syntax, real calendar dates, and typography."""
    _check_calendar_date(str(proposal.get("submitted_at", "")), "submitted_at", errors)
    for idx, rev in enumerate(candidate.get("revisions") or []):
        _check_calendar_date(str(rev.get("date", "")), f"revisions[{idx}].date", errors)

    if "verification" in candidate and isinstance(candidate["verification"], dict):
        v = candidate["verification"]
        for field in (
            "citation_metadata_checked",
            "claim_assessment_date",
            "xref_mapping_checked",
            "expert_review_date",
        ):
            _check_calendar_date(str(v.get(field, "")), f"verification.{field}", errors)

    for idx, src in enumerate(normalize_sources(candidate.get("sources"))):
        sid = src["id"].strip()
        cit = src["citation"].strip()
        checked_against = src["checked_against"].strip()
        _check_calendar_date(src["metadata_checked"], f"sources[{idx}].metadata_checked", errors)
        if PLACEHOLDER_TEXT_RE.search(cit):
            errors.append(f"sources[{idx}].citation contains placeholder text")
        if checked_against and PLACEHOLDER_TEXT_RE.search(checked_against):
            errors.append(f"sources[{idx}].checked_against contains placeholder text")
        if src["kind"] in {"primary_research", "review"}:
            if NON_LIT_SOURCE_PREFIX_RE.match(sid):
                errors.append(
                    f"sources[{idx}] uses ontology or database identifier {sid!r} for {src['kind']}; "
                    "use PMID, PMCID, DOI, or place mappings in xrefs"
                )
            elif sid != "unindexed" and not (
                STRICT_PMID_RE.fullmatch(sid)
                or STRICT_PMCID_RE.fullmatch(sid)
                or STRICT_DOI_RE.fullmatch(sid)
            ):
                errors.append(
                    f"sources[{idx}] malformed literature identifier {sid!r}; "
                    "expected PMID:<positive-int>, PMCID:PMC<positive-int>, DOI:10.xxxx/..., or 'unindexed'"
                )
        elif src["kind"] == "specification":
            if sid.startswith(("PMID:", "PMCID:", "DOI:")) and not (
                STRICT_PMID_RE.fullmatch(sid)
                or STRICT_PMCID_RE.fullmatch(sid)
                or STRICT_DOI_RE.fullmatch(sid)
            ):
                errors.append(f"sources[{idx}] malformed bibliographic identifier {sid!r}")

    for idx, xref in enumerate(normalize_xrefs(candidate.get("xrefs"))):
        xid = xref["id"].strip()
        label = xref["label"].strip()
        db = xref["db"]
        checked_against = xref["checked_against"].strip()
        _check_calendar_date(xref["verified_date"], f"xrefs[{idx}].verified_date", errors)
        if PLACEHOLDER_TEXT_RE.search(xid) or PLACEHOLDER_TEXT_RE.search(label):
            errors.append(f"xrefs[{idx}] contains placeholder text in id or label")
        if checked_against and PLACEHOLDER_TEXT_RE.search(checked_against):
            errors.append(f"xrefs[{idx}].checked_against contains placeholder text")
        pat = XREF_PATTERNS.get(db)
        if pat is not None and not pat.fullmatch(xid):
            errors.append(f"xrefs[{idx}] malformed {db} accession {xid!r}")

    # Legacy field hygiene when present on unmigrated records
    terms = candidate.get("ontology_terms") or []
    if len(terms) != len(set(terms)):
        errors.append("ontology_terms contains duplicate entries")
    for term in terms:
        if not re.fullmatch(r"SO:[0-9]{7}", str(term)):
            errors.append(f"ontology_terms entry {term!r} must be a 7-digit SO identifier")
    for db_key, db_val in (candidate.get("databases") or {}).items():
        if "needs verification" in str(db_val).lower():
            errors.append(f"databases.{db_key} contains uncurated placeholder text")

    typo_issues: list[str] = []
    _find_typography_issues(proposal, "proposal", typo_issues)
    if typo_issues:
        errors.extend(typo_issues)


def _check_rubric_and_epistemic(
    proposal: dict,
    candidate: dict,
    taxonomy: dict,
    tag_groups: dict,
    element_fields: set[str],
    errors: list[str],
    warnings: list[str],
) -> None:
    """Enforce GENESIS taxonomy, evidence tier rubric, dispute rules, and completeness advisories."""
    cat = candidate.get("category", "")
    if cat not in taxonomy:
        errors.append(f"category {cat!r} is outside GENESIS taxonomy")
    else:
        sub = candidate.get("subcategory", "")
        if sub and sub not in taxonomy[cat]["subclasses"]:
            errors.append(f"subclass {sub!r} is outside domain {cat}")

    errors.extend(evidence_review_reasons(candidate, tag_groups))

    epi = candidate.get("epistemic_status", "")
    conf = candidate.get("confidence", "")
    if epi == "disputed" and conf == "L1":
        errors.append("epistemic_status='disputed' is incompatible with L1 consensus tier")
    if conf == "L5" and epi == "established":
        errors.append("confidence='L5' (hypothetical or disputed) is incompatible with epistemic_status='established'")

    if any(not str(rev.get("note", "")).strip() for rev in candidate.get("revisions") or []):
        errors.append("empty revision note")
    if any(not str(gap).strip() for gap in candidate.get("research_gaps") or []):
        errors.append("empty research_gaps entry")

    proposed_gaps = False
    for key in ("proposed_element", "proposed_changes"):
        if isinstance(proposal.get(key), dict) and proposal[key].get("research_gaps"):
            proposed_gaps = True
    if proposed_gaps:
        warnings.append("research_gaps is deprecated since v0.83.0; use verification.limitations instead")

    if proposal.get("claim_type") == "dispute_record":
        dispute = proposal.get("dispute")
        if not isinstance(dispute, dict):
            errors.append("dispute_record proposal requires a dispute object")
        else:
            bad_fields = [f for f in dispute.get("disputed_fields", []) if f not in element_fields]
            if bad_fields:
                errors.append(f"dispute.disputed_fields references unknown element fields: {', '.join(bad_fields)}")
            sources = normalize_sources(candidate.get("sources"))
            if sources and not any(s["role"] == "supports_dispute" for s in sources):
                warnings.append("dispute_record proposal has no source tagged with role='supports_dispute'")
            if epi == "established" and not dispute.get("requested_epistemic_status"):
                warnings.append(
                    "dispute_record targets an established record without requesting epistemic_status change"
                )

    if not candidate.get("safety_flags") and "verification" in candidate:
        verif = normalize_verification(candidate.get("verification"))
        limitations = verif["limitations"]
        if not limitations:
            warnings.append("migrated record has empty verification.limitations")
        mech = str(candidate.get("mechanism", "")).strip()
        if not mech and not any("mechanism" in str(item).lower() for item in limitations):
            warnings.append("empty mechanism without an explanatory limitation note")


def _normalize_ascii_lower(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower()


def _citation_years(citation: str) -> set[str]:
    return set(YEAR_RE.findall(citation))


def verify_live_registries(
    candidate: dict,
    *,
    timeout: int = 15,
    fetcher=None,
    cache: dict | None = None,
) -> dict:
    """Cross-check structured sources and xrefs against authoritative APIs over IPv4."""
    result = {
        "enabled": True,
        "ok": True,
        "checked": 0,
        "errors": [],
        "warnings": [],
        "results": [],
    }
    if candidate.get("safety_flags"):
        result["warnings"].append("live registry lookups skipped for safety-flagged record")
        return result

    fetch = fetcher or (lambda url: fetch_json_ipv4(url, timeout=timeout))
    memo = cache if cache is not None else {}

    def cached_fetch(cache_key: tuple[str, str], url: str):
        if cache_key not in memo:
            memo[cache_key] = fetch(url)
        return memo[cache_key]

    # Check literature sources (PMID, PMCID, DOI)
    for src in normalize_sources(candidate.get("sources")):
        sid = src["id"].strip()
        cit = src["citation"].strip()
        cit_years = _citation_years(cit)

        if STRICT_PMID_RE.fullmatch(sid):
            result["checked"] += 1
            num = sid.split(":", 1)[1]
            url = (
                "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
                + urllib.parse.urlencode(
                    {"query": f"EXT_ID:{num} AND SRC:MED", "format": "json", "resultType": "core"}
                )
            )
            status, data, err = cached_fetch(("EPMC_PMID", num), url)
            entry = {"kind": "source", "registry": "Europe PMC", "id": sid, "status": "ok"}
            hits = (
                ((data.get("resultList") or {}).get("result") or [])
                if status != 0 and isinstance(data, dict)
                else []
            )
            pub_year = ""
            first_author = ""
            title = ""
            if hits:
                hit = hits[0]
                pub_year = str(hit.get("pubYear") or "")
                author_str = str(hit.get("authorString") or "")
                first_author = author_str.split(",")[0].strip().split(" ")[0] if author_str else ""
                title = str(hit.get("title") or "")
            else:
                fb_url = (
                    "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?"
                    + urllib.parse.urlencode({"db": "pubmed", "id": num, "retmode": "json"})
                )
                fb_status, fb_data, fb_err = cached_fetch(("NCBI_PMID", num), fb_url)
                item = (
                    ((fb_data or {}).get("result") or {}).get(num)
                    if isinstance(fb_data, dict)
                    else None
                )
                if fb_status == 0:
                    entry["status"] = "network_error"
                    entry["detail"] = err or fb_err or "lookup failed"
                    result["errors"].append(f"live check failed for {sid}: {entry['detail']}")
                    result["results"].append(entry)
                    continue
                if not isinstance(item, dict) or item.get("error"):
                    if status == 0:
                        entry["status"] = "network_error"
                        entry["detail"] = err or "Europe PMC unavailable and NCBI PubMed returned no record"
                        result["errors"].append(f"live check failed for {sid}: {entry['detail']}")
                    else:
                        entry["status"] = "not_found"
                        entry["detail"] = "not found in Europe PMC or NCBI PubMed"
                        result["errors"].append(f"live check: {sid} not found in Europe PMC or NCBI PubMed")
                    result["results"].append(entry)
                    continue
                entry["registry"] = "NCBI PubMed"
                pub_year = str(item.get("pubdate") or "")[:4]
                authors = item.get("authors") or []
                first_author = str(authors[0].get("name", "")).split(" ")[0] if authors else ""
                title = str(item.get("title") or "")

            entry["year"] = pub_year
            entry["title"] = title[:160]
            if pub_year and cit_years and pub_year not in cit_years:
                entry["status"] = "mismatch"
                result["errors"].append(
                    f"live check: {sid} publication year {pub_year} does not match citation years {sorted(cit_years)}"
                )
            elif first_author and len(first_author) >= 3:
                if _normalize_ascii_lower(first_author) not in _normalize_ascii_lower(cit):
                    result["warnings"].append(
                        f"live check: {sid} first author surname {first_author!r} not matched in citation"
                    )
            result["results"].append(entry)

        elif STRICT_PMCID_RE.fullmatch(sid):
            result["checked"] += 1
            pmcid = sid.split(":", 1)[1]
            url = (
                "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
                + urllib.parse.urlencode(
                    {"query": f"PMCID:{pmcid}", "format": "json", "resultType": "core"}
                )
            )
            status, data, err = cached_fetch(("EPMC_PMCID", pmcid), url)
            entry = {"kind": "source", "registry": "Europe PMC", "id": sid, "status": "ok"}
            if status == 0 or not isinstance(data, dict):
                entry["status"] = "network_error"
                entry["detail"] = err or "unexpected response"
                result["errors"].append(f"live check failed for {sid}: {entry['detail']}")
                result["results"].append(entry)
                continue
            hits = (data.get("resultList") or {}).get("result") or []
            if not hits:
                entry["status"] = "not_found"
                result["errors"].append(f"live check: {sid} not found in Europe PMC")
                result["results"].append(entry)
                continue
            pub_year = str(hits[0].get("pubYear") or "")
            entry["year"] = pub_year
            entry["title"] = str(hits[0].get("title") or "")[:160]
            if pub_year and cit_years and pub_year not in cit_years:
                entry["status"] = "mismatch"
                result["errors"].append(
                    f"live check: {sid} publication year {pub_year} does not match citation years {sorted(cit_years)}"
                )
            result["results"].append(entry)

        elif STRICT_DOI_RE.fullmatch(sid):
            result["checked"] += 1
            clean_doi = sid.split(":", 1)[1]
            url = "https://api.crossref.org/works/" + urllib.parse.quote(clean_doi, safe="")
            status, data, err = cached_fetch(("CROSSREF", clean_doi), url)
            entry = {"kind": "source", "registry": "Crossref", "id": sid, "status": "ok"}
            if status == 404:
                entry["status"] = "not_found"
                result["errors"].append(f"live check: {sid} not found in Crossref")
                result["results"].append(entry)
                continue
            if status == 0 or not isinstance(data, dict):
                entry["status"] = "network_error"
                entry["detail"] = err or "unexpected response"
                result["errors"].append(f"live check failed for {sid}: {entry['detail']}")
                result["results"].append(entry)
                continue
            msg = data.get("message") or {}
            pub_year = ""
            for key in ("published-print", "published-online", "issued"):
                parts = ((msg.get(key) or {}).get("date-parts") or [[]])[0]
                if parts:
                    pub_year = str(parts[0])
                    break
            entry["year"] = pub_year
            entry["title"] = str((msg.get("title") or [""])[0])[:160]
            if pub_year and cit_years and pub_year not in cit_years:
                entry["status"] = "mismatch"
                result["errors"].append(
                    f"live check: {sid} publication year {pub_year} does not match citation years {sorted(cit_years)}"
                )
            result["results"].append(entry)

    # Check external xrefs (SO, JASPAR, Dfam, Rfam)
    for xref in normalize_xrefs(candidate.get("xrefs")):
        db = xref["db"]
        xid = xref["id"].strip()
        label = xref["label"].strip()

        if db == "SO" and XREF_PATTERNS["SO"].fullmatch(xid):
            result["checked"] += 1
            short = xid.replace(":", "_")
            url = (
                "https://www.ebi.ac.uk/ols4/api/ontologies/so/terms?"
                + urllib.parse.urlencode({"iri": f"http://purl.obolibrary.org/obo/{short}"})
            )
            status, data, err = cached_fetch(("OLS4_SO", xid), url)
            entry = {"kind": "xref", "registry": "EBI OLS4", "id": xid, "status": "ok"}
            if status == 404:
                entry["status"] = "not_found"
                result["errors"].append(f"live check: {xid} not found in EBI OLS4")
                result["results"].append(entry)
                continue
            if status == 0 or not isinstance(data, dict):
                entry["status"] = "network_error"
                entry["detail"] = err or "unexpected response"
                result["errors"].append(f"live check failed for {xid}: {entry['detail']}")
                result["results"].append(entry)
                continue
            terms = (data.get("_embedded") or {}).get("terms") or []
            if not terms:
                entry["status"] = "not_found"
                result["errors"].append(f"live check: {xid} not found in EBI OLS4")
                result["results"].append(entry)
                continue
            term = terms[0]
            remote_label = str(term.get("label") or "")
            entry["remote_label"] = remote_label
            entry["is_obsolete"] = bool(term.get("is_obsolete"))
            if entry["is_obsolete"]:
                entry["status"] = "obsolete"
                result["errors"].append(f"live check: {xid} ({remote_label}) is obsolete in EBI OLS4")
            elif remote_label and remote_label.lower() != label.lower():
                result["warnings"].append(
                    f"live check: {xid} label mismatch (proposal has {label!r}, EBI OLS4 has {remote_label!r})"
                )
            result["results"].append(entry)

        elif db == "JASPAR" and XREF_PATTERNS["JASPAR"].fullmatch(xid):
            result["checked"] += 1
            url = f"https://jaspar.elixir.no/api/v1/matrix/{urllib.parse.quote(xid, safe='')}/?format=json"
            status, data, err = cached_fetch(("JASPAR", xid), url)
            entry = {"kind": "xref", "registry": "JASPAR API", "id": xid, "status": "ok"}
            if status == 404:
                entry["status"] = "not_found"
                result["errors"].append(f"live check: JASPAR:{xid} not found in JASPAR API")
                result["results"].append(entry)
                continue
            if status == 0 or not isinstance(data, dict):
                entry["status"] = "network_error"
                entry["detail"] = err or "unexpected response"
                result["errors"].append(f"live check failed for JASPAR:{xid}: {entry['detail']}")
                result["results"].append(entry)
                continue
            remote_name = str(data.get("name") or "")
            entry["remote_label"] = remote_name
            if remote_name and remote_name.lower() not in label.lower() and label.lower() not in remote_name.lower():
                result["warnings"].append(
                    f"live check: JASPAR:{xid} name mismatch (proposal has {label!r}, JASPAR API has {remote_name!r})"
                )
            result["results"].append(entry)

        elif db == "Dfam" and XREF_PATTERNS["Dfam"].fullmatch(xid):
            result["checked"] += 1
            url = f"https://dfam.org/api/families/{urllib.parse.quote(xid, safe='')}"
            status, data, err = cached_fetch(("DFAM", xid), url)
            entry = {"kind": "xref", "registry": "Dfam API", "id": xid, "status": "ok"}
            if status == 404:
                entry["status"] = "not_found"
                result["errors"].append(f"live check: Dfam:{xid} not found in Dfam API")
                result["results"].append(entry)
                continue
            if status == 0 or not isinstance(data, dict):
                entry["status"] = "network_error"
                entry["detail"] = err or "unexpected response"
                result["errors"].append(f"live check failed for Dfam:{xid}: {entry['detail']}")
                result["results"].append(entry)
                continue
            remote_name = str(data.get("name") or data.get("title") or "")
            entry["remote_label"] = remote_name
            if remote_name and remote_name.lower() not in label.lower() and label.lower() not in remote_name.lower():
                result["warnings"].append(
                    f"live check: Dfam:{xid} name mismatch (proposal has {label!r}, Dfam API has {remote_name!r})"
                )
            result["results"].append(entry)

        elif db == "Rfam" and XREF_PATTERNS["Rfam"].fullmatch(xid):
            result["checked"] += 1
            url = f"https://rfam.org/family/{urllib.parse.quote(xid, safe='')}?content-type=application/json"
            status, data, err = cached_fetch(("RFAM", xid), url)
            entry = {"kind": "xref", "registry": "Rfam API", "id": xid, "status": "ok"}
            if status == 404:
                entry["status"] = "not_found"
                result["errors"].append(f"live check: Rfam:{xid} not found in Rfam API")
                result["results"].append(entry)
                continue
            if status == 0 or not isinstance(data, dict):
                entry["status"] = "network_error"
                entry["detail"] = err or "unexpected response"
                result["errors"].append(f"live check failed for Rfam:{xid}: {entry['detail']}")
                result["results"].append(entry)
                continue
            fam = data.get("rfam") if isinstance(data.get("rfam"), dict) else data
            remote_name = str(fam.get("id") or fam.get("description") or "")
            entry["remote_label"] = remote_name
            result["results"].append(entry)

    result["ok"] = len(result["errors"]) == 0
    return result


def classify_review_risk(
    proposal: dict,
    candidate: dict | None,
    target: dict | None,
    checks: dict,
    warnings: list[str],
    is_flagged: bool,
) -> dict:
    """Assign a P0-P3 review-risk classification to guide human oversight."""
    reasons: list[str] = []
    claim_type = proposal.get("claim_type", "")
    mode = (proposal.get("claimant") or {}).get("mode", "")

    # P0 / critical: any biosecurity / safety-flagged boundary involvement
    if is_flagged or not checks["safety_boundary"]["ok"]:
        if is_flagged:
            reasons.append("touches safety-flagged annotation-only record (second-curator safety review)")
        if not checks["safety_boundary"]["ok"]:
            reasons.append("safety boundary violation detected")
        return {
            "level": "critical",
            "tier": "P0",
            "requires_human_review": True,
            "reasons": reasons,
        }

    # P1 / high: anti-fabrication, live mismatches, schema/rubric conflicts, disputes, new elements, L1 inflation
    high_triggers = []
    if not checks["anti_fabrication"]["ok"]:
        high_triggers.append("anti-fabrication policy violation")
    if checks["live_registries"]["enabled"] and not checks["live_registries"]["ok"]:
        high_triggers.append("live registry cross-check failed")
    if not checks["envelope_schema"]["ok"] or not checks["candidate_schema"]["ok"]:
        high_triggers.append("schema compliance failure")
    if not checks["rubric_evidence"]["ok"] or not checks["verification_consistency"]["ok"]:
        high_triggers.append("rubric or structured verification conflict")
    if claim_type == "dispute_record":
        high_triggers.append("scientific dispute proposal")
    if candidate is not None:
        if candidate.get("epistemic_status") == "disputed" or candidate.get("confidence") == "L5":
            high_triggers.append("disputed or L5 epistemic status")
        if any(src["role"] == "supports_dispute" for src in normalize_sources(candidate.get("sources"))):
            high_triggers.append("contrasting literature source (supports_dispute)")
        if claim_type == "new_element":
            high_triggers.append("new genomic element class addition")
        if (
            target is not None
            and target.get("confidence") != "L1"
            and candidate.get("confidence") == "L1"
        ):
            high_triggers.append("confidence promotion to L1 consensus tier")
        l1_missing_dated, l1_single_source, l1_metadata_only = _l1_inflation_flags(candidate)
        if l1_missing_dated:
            high_triggers.append("L1 claim missing dated literature citation")
        if l1_single_source:
            high_triggers.append("potential single-study L1 evidence inflation")
        if l1_metadata_only:
            high_triggers.append("L1 claim assessed with metadata_only source access")
    elif any("L1 requires independent" in w for w in warnings):
        high_triggers.append("potential single-study L1 evidence inflation")
    if high_triggers:
        return {
            "level": "high",
            "tier": "P1",
            "requires_human_review": True,
            "reasons": high_triggers,
        }

    # P2 / medium: AI-assisted proposals, unmigrated legacy records, unresolved needs_verification, L6, or warnings
    medium_triggers = []
    verif = (
        candidate.get("verification")
        if isinstance(candidate, dict) and isinstance(candidate.get("verification"), dict)
        else None
    )
    if mode == "agent_assisted":
        medium_triggers.append("agent_assisted proposal awaiting independent human review")
    if candidate is not None and verif is None:
        medium_triggers.append("unmigrated legacy record lacks structured verification block")
    if verif is not None and not (
        verif.get("claim_assessment") == "curator_reviewed"
        or verif.get("expert_review") == "reviewed"
    ):
        medium_triggers.append("structured verification lacks human curator or expert review")
    if candidate is not None and candidate.get("needs_verification"):
        medium_triggers.append("candidate retains needs_verification=true")
    if candidate is not None and candidate.get("confidence") == "L6":
        medium_triggers.append("confidence remains L6 evidence-pending")
    if not checks["citation_and_xref_format"]["ok"]:
        medium_triggers.append("deterministic citation or cross-reference format errors")
    if warnings:
        medium_triggers.append(f"{len(warnings)} curation warning(s) require review")
    if medium_triggers:
        return {
            "level": "medium",
            "tier": "P2",
            "requires_human_review": True,
            "reasons": medium_triggers,
        }

    # P3 / low: clean human-verified update with structured verification, needs_verification=false, and zero warnings
    return {
        "level": "low",
        "tier": "P3",
        "requires_human_review": False,
        "reasons": ["human-verified proposal passed all deterministic checks with zero warnings"],
    }


def verify_proposal(
    proposal: dict,
    context: dict | None = None,
    *,
    live: bool = False,
    timeout: int = 15,
    fetcher=None,
    live_cache: dict | None = None,
) -> dict:
    """Verify a single claim proposal and return a structured JSON-serializable report."""
    ctx = context if context is not None else load_verification_context()
    proposal_id = str(proposal.get("proposal_id", "<unknown>")) if isinstance(proposal, dict) else "<invalid>"
    claim_type = str(proposal.get("claim_type", "")) if isinstance(proposal, dict) else ""
    target_id = proposal.get("target_id") if isinstance(proposal, dict) else None
    claimant_mode = (
        str((proposal.get("claimant") or {}).get("mode", ""))
        if isinstance(proposal, dict) and isinstance(proposal.get("claimant"), dict)
        else ""
    )

    checks = {
        "envelope_schema": {"ok": True, "errors": []},
        "candidate_schema": {"ok": True, "errors": []},
        "safety_boundary": {"ok": True, "errors": []},
        "rubric_evidence": {"ok": True, "errors": []},
        "verification_consistency": {"ok": True, "errors": []},
        "anti_fabrication": {"ok": True, "errors": []},
        "citation_and_xref_format": {"ok": True, "errors": []},
        "live_registries": {
            "enabled": bool(live),
            "ok": True,
            "checked": 0,
            "errors": [],
            "warnings": [],
            "results": [],
        },
    }
    warnings: list[str] = []
    notes: list[str] = []
    candidate_preview = None
    candidate = None
    target = None
    is_flagged = False

    # 1. Envelope schema check
    env_errs = list(schema_errors(proposal, ctx["proposal_schema"], proposal_id))
    checks["envelope_schema"]["errors"] = env_errs
    checks["envelope_schema"]["ok"] = len(env_errs) == 0

    if not env_errs:
        # 2. Materialize candidate element record
        candidate, target, mat_errs, mat_notes = _materialize_candidate(
            proposal, ctx["elements_by_id"]
        )
        notes.extend(mat_notes)
        if mat_errs:
            checks["envelope_schema"]["errors"].extend(mat_errs)
            checks["envelope_schema"]["ok"] = False

    if candidate is not None:
        cand_label = str(candidate.get("id") or proposal_id)
        cand_schema_errs = list(schema_errors(candidate, ctx["element_schema"], cand_label))
        checks["candidate_schema"]["errors"] = cand_schema_errs
        checks["candidate_schema"]["ok"] = len(cand_schema_errs) == 0

        if not cand_schema_errs:
            # 3. Fail-closed safety boundary check
            safety_errs: list[str] = []
            is_flagged, candidate_preview = _check_safety_boundary(
                proposal, candidate, target, ctx["public_schema"], safety_errs
            )
            checks["safety_boundary"]["errors"] = safety_errs
            checks["safety_boundary"]["ok"] = len(safety_errs) == 0

            # 4. Rubric evidence and epistemic rules
            rubric_errs: list[str] = []
            _check_rubric_and_epistemic(
                proposal,
                candidate,
                ctx["taxonomy"],
                ctx["tag_groups"],
                set(ctx["element_schema"]["properties"]),
                rubric_errs,
                warnings,
            )
            checks["rubric_evidence"]["errors"] = rubric_errs
            checks["rubric_evidence"]["ok"] = len(rubric_errs) == 0

            # 5. Structured verification consistency (from scripts/catalog.py)
            verif_errs = list(verification_errors(candidate))
            checks["verification_consistency"]["errors"] = verif_errs
            checks["verification_consistency"]["ok"] = len(verif_errs) == 0

            # 6. Anti-fabrication rules
            anti_fab_errs: list[str] = []
            _check_anti_fabrication(proposal, candidate, target, anti_fab_errs, warnings)
            checks["anti_fabrication"]["errors"] = anti_fab_errs
            checks["anti_fabrication"]["ok"] = len(anti_fab_errs) == 0

            # 7. Citation/xref format, real calendar dates, and typography
            fmt_errs: list[str] = []
            _check_citation_and_xref_format(proposal, candidate, fmt_errs, warnings)
            checks["citation_and_xref_format"]["errors"] = fmt_errs
            checks["citation_and_xref_format"]["ok"] = len(fmt_errs) == 0

            # 8. Optional isolated live registry checks (IPv4 only)
            if live:
                live_target = (
                    {**candidate, "safety_flags": sorted(set((target or {}).get("safety_flags") or []) | set(candidate.get("safety_flags") or []))}
                    if is_flagged
                    else candidate
                )
                live_res = verify_live_registries(
                    live_target,
                    timeout=timeout,
                    fetcher=fetcher,
                    cache=live_cache,
                )
                checks["live_registries"] = live_res
                warnings.extend(live_res["warnings"])

    all_errors: list[str] = []
    for section in (
        "envelope_schema",
        "candidate_schema",
        "safety_boundary",
        "rubric_evidence",
        "verification_consistency",
        "anti_fabrication",
        "citation_and_xref_format",
        "live_registries",
    ):
        all_errors.extend(checks[section]["errors"])

    valid = len(all_errors) == 0
    if not valid:
        status = "fail"
    elif warnings:
        status = "pass_with_warnings"
    else:
        status = "pass"

    review_risk = classify_review_risk(
        proposal if isinstance(proposal, dict) else {},
        candidate,
        target,
        checks,
        warnings,
        is_flagged,
    )

    return {
        "proposal_id": proposal_id,
        "claim_type": claim_type,
        "target_id": target_id if target_id is not None else (candidate.get("id") if isinstance(candidate, dict) else None),
        "claimant_mode": claimant_mode,
        "status": status,
        "valid": valid,
        "review_risk": review_risk,
        "checks": checks,
        "errors": all_errors,
        "warnings": warnings,
        "notes": notes,
        "candidate_public_preview": candidate_preview,
    }


def verify_proposals(
    proposals: list[dict],
    context: dict | None = None,
    *,
    live: bool = False,
    timeout: int = 15,
    fetcher=None,
) -> dict:
    """Verify a list of claim proposals and return an aggregated JSON report."""
    ctx = context if context is not None else load_verification_context()
    live_cache: dict = {}
    reports = [
        verify_proposal(
            prop,
            ctx,
            live=live,
            timeout=timeout,
            fetcher=fetcher,
            live_cache=live_cache,
        )
        for prop in proposals
    ]
    risk_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    passed = 0
    passed_with_warnings = 0
    failed = 0
    for rep in reports:
        level = rep["review_risk"]["level"]
        if level in risk_counts:
            risk_counts[level] += 1
        if rep["status"] == "pass":
            passed += 1
        elif rep["status"] == "pass_with_warnings":
            passed_with_warnings += 1
        else:
            failed += 1

    return {
        "tool": "genesis-verify-claims",
        "schema_version": PROPOSAL_SCHEMA_VERSION,
        "catalog_version": ctx["catalog_version"],
        "live_mode": bool(live),
        "summary": {
            "total": len(reports),
            "passed": passed,
            "passed_with_warnings": passed_with_warnings,
            "failed": failed,
            "risk_counts": risk_counts,
        },
        "reports": reports,
    }


def proposal_from_catalog_record(record: dict, catalog_version: str) -> dict:
    """Wrap an existing catalog record as a verification envelope for catalog dogfooding."""
    rec_id = record["id"]
    verif = record.get("verification") if isinstance(record.get("verification"), dict) else None
    is_human_verified = bool(
        verif
        and (
            verif.get("claim_assessment") == "curator_reviewed"
            or verif.get("expert_review") == "reviewed"
        )
    )
    if is_human_verified:
        claimant = {
            "id": "curator:genesis-catalog-audit",
            "name": "GENESIS Catalog Audit",
            "mode": "human",
        }
    else:
        claimant = {
            "id": "agent:genesis-catalog-audit",
            "name": "GENESIS Catalog Audit Agent",
            "mode": "agent_assisted",
        }
    submitted = (
        (verif.get("claim_assessment_date") if verif else "")
        or (record.get("revisions") or [{}])[-1].get("date", "")
        or datetime.date.today().isoformat()
    )
    return {
        "schema_version": PROPOSAL_SCHEMA_VERSION,
        "proposal_id": f"catalog-audit:{rec_id}",
        "submitted_at": submitted,
        "claim_type": "update_record",
        "claimant": claimant,
        "target_id": rec_id,
        "target_release": catalog_version,
        "claim_summary": f"Catalog self-audit of {rec_id} ({record.get('name', 'unnamed')}).",
        "rationale": "Deterministic self-check of live catalog record against GENESIS claim verification rules.",
        "proposed_changes": {
            "confidence": record["confidence"],
            "needs_verification": record["needs_verification"],
        },
    }


def load_proposals_from_path(path_arg: str) -> list[dict]:
    """Load one or more proposals from a JSON file path or '-' for stdin."""
    raw_text = sys.stdin.read() if path_arg == "-" else Path(path_arg).read_text(encoding="utf-8")
    data = json.loads(raw_text)
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "proposals" in data and isinstance(data["proposals"], list):
        return data["proposals"]
    if isinstance(data, dict):
        return [data]
    raise ValueError(f"{path_arg}: expected a JSON proposal object or list of proposals")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify GENESIS AI-assisted or human genomic claim proposals."
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Path(s) to claim proposal JSON files (object, list, or {proposals: [...]}); use '-' for stdin.",
    )
    parser.add_argument(
        "--catalog",
        action="store_true",
        help="Dogfood verification against live records in data/elements.json.",
    )
    parser.add_argument(
        "--ids",
        nargs="+",
        default=[],
        help="Restrict --catalog verification to specific GENELEM:xxxx record IDs.",
    )
    parser.add_argument(
        "--migrated-only",
        action="store_true",
        help="Restrict --catalog verification to records with structured verification metadata.",
    )
    parser.add_argument(
        "--catalog-path",
        type=Path,
        default=None,
        help="Override path to elements.json (default: data/elements.json).",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Enable IPv4 live cross-checks against Europe PMC, PubMed, Crossref, EBI OLS4, JASPAR, Dfam, and Rfam.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=15,
        help="Per-request HTTP timeout in seconds when --live is enabled (default: 15).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Write the JSON verification report to this file.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Emit compact single-line JSON.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if not args.files and not args.catalog:
        parser.error("provide at least one proposal JSON file or --catalog")

    ctx = load_verification_context(args.catalog_path)
    proposals: list[dict] = []

    try:
        for path_arg in args.files:
            proposals.extend(load_proposals_from_path(path_arg))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if args.catalog:
        wanted = set(args.ids)
        records = ctx["elements"]
        if wanted:
            missing = sorted(wanted - set(ctx["elements_by_id"]))
            if missing:
                print(
                    json.dumps({"error": f"unknown catalog record id(s): {', '.join(missing)}"}),
                    file=sys.stderr,
                )
                return 2
            records = [rec for rec in records if rec["id"] in wanted]
        if args.migrated_only:
            records = [rec for rec in records if "verification" in rec]
        proposals.extend(
            proposal_from_catalog_record(rec, ctx["catalog_version"]) for rec in records
        )

    bundle = verify_proposals(proposals, ctx, live=args.live, timeout=args.timeout)
    payload = json.dumps(
        bundle,
        indent=None if args.compact else 2,
        ensure_ascii=False,
    )
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(payload + "\n", encoding="utf-8")
    else:
        try:
            sys.stdout.write(payload + "\n")
            sys.stdout.flush()
        except BrokenPipeError:
            try:
                devnull = os.open(os.devnull, os.O_WRONLY)
                try:
                    os.dup2(devnull, sys.stdout.fileno())
                finally:
                    os.close(devnull)
            except (OSError, ValueError):
                pass
    return 0 if bundle["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
