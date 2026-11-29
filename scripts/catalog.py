"""Shared source readers and publication policy for the GENESIS catalog."""

import copy
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_DOMAINS = set("ABCDEFGHIJKLMNOPQRSU")
RESTRICTED_FIELDS = ("motif", "length_range")


def load_public_policy():
    return json.loads((ROOT / "schema/public_policy.json").read_text(encoding="utf-8"))


PUBLIC_POLICY = load_public_policy()
SAFETY_FLAGS = set(PUBLIC_POLICY["safety_flags"])
ANNOTATION_ONLY_DEFINITION = PUBLIC_POLICY["annotation_only_definition"]
FLAGGED_ALLOWED_SOURCE_FIELDS = set(PUBLIC_POLICY["source_fields"]["flagged_allowed"])
FLAGGED_WITHHELD_FIELDS = tuple(PUBLIC_POLICY["source_fields"]["standard_only"])
FLAGGED_PRESERVED_PUBLIC_FIELDS = set(PUBLIC_POLICY["public_fields"]["flagged_preserved"])
FLAGGED_REDACTED_DEFAULTS = PUBLIC_POLICY["public_fields"]["flagged_redacted_defaults"]
FLAGGED_CONTENT_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in PUBLIC_POLICY.get("flagged_content_denylist_patterns", [])
)


def release_version():
    return re.search(r"^version:\s*(\S+)\s*$", (ROOT / "CITATION.cff").read_text(), re.M)[1]


def release_date():
    match = re.search(r"^date-released:\s*(\d{4}-\d{2}-\d{2})\s*$", (ROOT / "CITATION.cff").read_text(), re.M)
    return match[1] if match else ""


def parse_taxonomy():
    raw = json.loads((ROOT / "data/taxonomy.json").read_text())
    domains = raw.get("domains")
    if not isinstance(domains, dict) or set(domains) != EXPECTED_DOMAINS:
        raise ValueError("Expected taxonomy domains A through S and U")
    seen = set()
    normalized = {}
    for letter, domain in sorted(domains.items()):
        name = domain.get("name", "")
        subclasses = domain.get("subclasses", [])
        if not name or not isinstance(subclasses, list) or not subclasses:
            raise ValueError(f"Taxonomy domain {letter} must declare a name and subclasses")
        for term in subclasses:
            if term in seen or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", term):
                raise ValueError(f"Duplicate or invalid subclass {term!r} in domain {letter}")
            seen.add(term)
        normalized[letter] = {
            "name": name,
            "so": domain.get("so", ""),
            "subclasses": list(subclasses),
        }
    return normalized


def evidence_tag_groups():
    raw = json.loads((ROOT / "data/evidence_levels.json").read_text())
    groups_raw = raw.get("evidence_tags", {})
    if set(groups_raw) != {"experimental", "conservation", "association"}:
        raise ValueError("Evidence vocabulary must declare experimental, conservation, and association groups")
    groups = {}
    for name, tags in groups_raw.items():
        if not isinstance(tags, list) or len(set(tags)) != len(tags):
            raise ValueError(f"Duplicate or invalid evidence tags in {name}")
        groups[name] = set(tags)
    if len(set().union(*groups.values())) != sum(map(len, groups.values())):
        raise ValueError("Evidence tags must belong to exactly one group")
    return groups


def evidence_review_reasons(record, groups):
    """Check the metadata required by the rubric. A curator assesses the claim."""
    tier = record["confidence"]
    tags = set(record.get("experimental_evidence", []))
    conservation = tags & groups["conservation"]
    reasons = []
    if tags - set().union(*groups.values()):
        reasons.append("evidence tags outside the controlled vocabulary")
    if not tags and tier != "L6":
        reasons.append("empty evidence requires L6")
    if tier == "L6" and not record["needs_verification"]:
        reasons.append("L6 requires needs_verification=true")
    if tier == "L1" and len(tags) < 2:
        reasons.append("L1 requires two distinct evidence tags")
    if tier == "L1" and record.get("safety_flags"):
        reasons.append("L1 on a flagged annotation requires a separate curator review workflow")
    if tier in {"L1", "L2"} and not tags.intersection(groups["experimental"]):
        reasons.append(f"{tier} requires an experimental assay tag")
    if tier == "L3" and (not conservation or tags == conservation):
        reasons.append("L3 requires conservation and another evidence tag")
    if tier == "L4" and conservation:
        reasons.append("L4 applies to predictions without recorded conservation support")
    if not dated_citation(record.get("references", "")) and not record["needs_verification"]:
        reasons.append("records without a dated citation check require needs_verification=true")
    return reasons


def missing_citation(value):
    return value.strip().lower() in ("", "needs verification")


def dated_citation(value):
    return bool(re.search(r"\bverified \d{4}-\d{2}-\d{2}\b", value))


def public_policy_errors(source_schema, public_schema, policy=None):
    """Fail closed: every source and public schema property must be classified in public_policy.json."""
    pol = PUBLIC_POLICY if policy is None else policy
    errors = []
    src_allowed = set(pol.get("source_fields", {}).get("flagged_allowed", []))
    src_std = set(pol.get("source_fields", {}).get("standard_only", []))
    src_props = set(source_schema.get("properties", {}))
    overlap = sorted(src_allowed & src_std)
    if overlap:
        errors.append(f"public_policy.json: overlapping source fields {overlap}")
    unclassified = sorted(src_props - (src_allowed | src_std))
    if unclassified:
        errors.append(f"public_policy.json: unclassified source schema fields {unclassified}")
    extra = sorted((src_allowed | src_std) - src_props)
    if extra:
        errors.append(f"public_policy.json: unknown source fields not in schema {extra}")

    pub_preserved = set(pol.get("public_fields", {}).get("flagged_preserved", []))
    pub_redacted = set(pol.get("public_fields", {}).get("flagged_redacted_defaults", {}))
    pub_props = set(public_schema.get("properties", {}))
    pub_overlap = sorted(pub_preserved & pub_redacted)
    if pub_overlap:
        errors.append(f"public_policy.json: overlapping public fields {pub_overlap}")
    pub_unclassified = sorted(pub_props - (pub_preserved | pub_redacted))
    if pub_unclassified:
        errors.append(f"public_policy.json: unclassified public schema fields {pub_unclassified}")
    pub_extra = sorted((pub_preserved | pub_redacted) - pub_props)
    if pub_extra:
        errors.append(f"public_policy.json: unknown public fields not in schema {pub_extra}")
    return errors


def flagged_boundary_errors(record):
    """Enforce fail-closed public allowlist and content checks on safety-flagged source records."""
    if not record.get("safety_flags"):
        return []
    reasons = []
    if record.get("definition") != ANNOTATION_ONLY_DEFINITION:
        reasons.append("safety-flagged record must use the standard annotation-only definition")
    disallowed = sorted(
        field for field, value in record.items()
        if field not in FLAGGED_ALLOWED_SOURCE_FIELDS and value
    )
    if disallowed:
        reasons.append(f"safety-flagged record exposes withheld fields: {', '.join(disallowed)}")
    if not record.get("needs_verification"):
        reasons.append("safety-flagged record requires needs_verification=true pending second-curator review")
    text_fields = [
        ("name", str(record.get("name", ""))),
        ("subcategory", str(record.get("subcategory", ""))),
    ]
    for idx, rev in enumerate(record.get("revisions", [])):
        text_fields.append((f"revisions[{idx}].note", str(rev.get("note", ""))))
    for field_name, text in text_fields:
        for pattern in FLAGGED_CONTENT_PATTERNS:
            if pattern.search(text):
                reasons.append(f"safety-flagged record allowed field {field_name} matches restricted content pattern")
                break
    return reasons


def annotation_record(record):
    """Return the public projection so all downstream tools share one safety boundary."""
    return public_projection(record)


def public_projection(record):
    """Build the published reference record, applying fail-closed allowlisting to safety-flagged entries."""
    flags = list(record.get("safety_flags", []))
    refs = record.get("references", "")
    entry = {
        "id": record["id"],
        "name": record["name"],
        "category": record["category"],
        "subcategory": record.get("subcategory", ""),
        "synonyms": list(record.get("synonyms", [])),
        "abbreviations": list(record.get("abbreviations", [])),
        "definition": record["definition"],
        "biological_role": record.get("biological_role", ""),
        "mechanism": record.get("mechanism", ""),
        "molecular_interactions": list(record.get("molecular_interactions", [])),
        "motif": record.get("motif", ""),
        "length_range": record.get("length_range", ""),
        "species_domain_applicability": list(record.get("species_domain_applicability", [])),
        "organism_examples": list(record.get("organism_examples", [])),
        "databases": dict(record.get("databases", {})),
        "ontology_terms": list(record.get("ontology_terms", [])),
        "natural_vs_synthetic": record["natural_vs_synthetic"],
        "confidence": record["confidence"],
        "experimental_evidence": list(record.get("experimental_evidence", [])),
        "safety_flags": flags,
        "references": refs,
        "notes": record.get("notes", ""),
        "revisions": list(record.get("revisions", [])),
        "research_gaps": list(record.get("research_gaps", [])),
        "needs_verification": bool(record["needs_verification"]),
        "evidence_review_pending": record["confidence"] == "L6",
        "dated_citation_present": dated_citation(refs),
    }
    if flags:
        redacted = {}
        for key in FLAGGED_PRESERVED_PUBLIC_FIELDS:
            redacted[key] = copy.deepcopy(entry[key])
        for key, default_val in FLAGGED_REDACTED_DEFAULTS.items():
            redacted[key] = copy.deepcopy(default_val)
        return redacted
    return entry
