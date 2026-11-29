"""Shared source readers and publication policy for the GENESIS catalog."""

import copy
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_DOMAINS = set("ABCDEFGHIJKLMNOPQRSU")
RESTRICTED_FIELDS = ("motif", "length_range")

ISO_DATE_RE = re.compile(r"^2[0-9]{3}-[0-9]{2}-[0-9]{2}$")
BIB_ID_RE = re.compile(r"^(?:PMID:\d+|PMCID:PMC\d+|DOI:10\.\d{4,9}/\S+)$")
LEGACY_BIB_RE = re.compile(r"\b(?:PMID:\d+|PMCID:PMC\d+|(?:DOI:)?10\.\d{4,9}/\S+)\b")
LEGACY_VERIFIED_RE = re.compile(r"\bverified \d{4}-\d{2}-\d{2}\b")
LITERATURE_SOURCE_KINDS = {"primary_research", "review", "specification"}
DISALLOWED_EXPERT_PATTERNS = re.compile(
    r"\b(?:ai|llm|gpt|claude|gemini|bot|automated|unknown|tbd|none|n/a)\b",
    re.IGNORECASE,
)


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


def default_verification():
    return copy.deepcopy(FLAGGED_REDACTED_DEFAULTS["verification"])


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


def normalize_sources(raw_sources):
    out = []
    for item in raw_sources or []:
        out.append({
            "id": item["id"],
            "kind": item["kind"],
            "citation": item["citation"],
            "role": item["role"],
            "metadata_checked": item.get("metadata_checked", ""),
            "checked_against": item.get("checked_against", ""),
        })
    return out


def normalize_xrefs(raw_xrefs):
    out = []
    for item in raw_xrefs or []:
        out.append({
            "db": item["db"],
            "id": item["id"],
            "label": item["label"],
            "relation": item["relation"],
            "verified_date": item.get("verified_date", ""),
            "checked_against": item.get("checked_against", ""),
        })
    return out


def normalize_verification(raw_verification):
    base = default_verification()
    if not raw_verification:
        return base
    for key in base:
        if key in raw_verification:
            val = raw_verification[key]
            base[key] = list(val) if isinstance(val, list) else val
    return base


def derive_legacy_references(sources):
    parts = []
    for src in sources:
        sid = src["id"]
        cit = src["citation"]
        checked = src.get("metadata_checked", "")
        if sid == "unindexed":
            parts.append(f"{cit} (verified {checked})" if checked else cit)
        elif checked:
            parts.append(f"{cit}, {sid} (verified {checked})")
        else:
            parts.append(f"{cit}, {sid}")
    return "; ".join(parts)


def derive_legacy_ontology_terms(xrefs):
    return [x["id"] for x in xrefs if x["db"] == "SO"]


def derive_legacy_databases(xrefs):
    parts = []
    for x in xrefs:
        if x["db"] == "SO":
            continue
        meta = [x["label"], x["relation"]]
        if x.get("verified_date"):
            meta.append(f"verified {x['verified_date']}")
        parts.append(f"{x['db']}:{x['id']} ({', '.join(meta)})")
    return {"mappings": "; ".join(parts)} if parts else {}


def missing_citation(value):
    return value.strip().lower() in ("", "needs verification")


def dated_citation(value):
    """Check whether a legacy reference string has a dated bibliographic citation (PMID, PMCID, or DOI)."""
    for segment in str(value or "").split(";"):
        seg = segment.strip()
        if LEGACY_VERIFIED_RE.search(seg) and LEGACY_BIB_RE.search(seg):
            return True
    return False


def has_verified_literature_source(sources):
    """Return True if structured sources include at least one metadata-checked literature/specification source."""
    for src in sources:
        if (
            src["kind"] in LITERATURE_SOURCE_KINDS
            and bool(src.get("metadata_checked"))
            and bool(src.get("checked_against"))
        ):
            return True
    return False


def record_dated_citation_present(record):
    if "sources" in record:
        return has_verified_literature_source(normalize_sources(record.get("sources")))
    return dated_citation(record.get("references", ""))


def evidence_review_reasons(record, groups):
    """Check metadata consistency required by the rubric. Validators do not prove scientific correctness."""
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
    if not record_dated_citation_present(record) and not record["needs_verification"]:
        reasons.append("records without a dated literature citation check require needs_verification=true")
    return reasons


def verification_errors(record):
    """Validate structured sources, xrefs, verification consistency, and conservative review gates."""
    reasons = []
    has_sources_key = "sources" in record
    has_xrefs_key = "xrefs" in record
    has_verif_key = "verification" in record
    sources = normalize_sources(record.get("sources"))
    xrefs = normalize_xrefs(record.get("xrefs"))

    if has_sources_key and record.get("references"):
        reasons.append("migrated record with structured sources must omit legacy references to prevent drift")
    if has_xrefs_key and (record.get("ontology_terms") or record.get("databases")):
        reasons.append("migrated record with structured xrefs must omit legacy ontology_terms and databases to prevent drift")

    seen_sources = set()
    for idx, src in enumerate(sources):
        sid = src["id"].strip()
        cit = src["citation"].strip()
        if not sid or not cit:
            reasons.append(f"sources[{idx}] requires non-empty id and citation")
            continue
        if sid.startswith("SO:"):
            reasons.append(f"sources[{idx}] contains Sequence Ontology ID {sid}; place ontology terms in xrefs")
        if bool(src["metadata_checked"]) != bool(src["checked_against"].strip()):
            reasons.append(f"sources[{idx}] must pair metadata_checked date with checked_against registry")
        if src["kind"] in {"primary_research", "review"} and src["metadata_checked"] and not BIB_ID_RE.fullmatch(sid):
            reasons.append(f"sources[{idx}] metadata-checked literature source must use PMID, PMCID, or DOI id")
        if sid != "unindexed":
            key = (sid, src["role"])
            if key in seen_sources:
                reasons.append(f"duplicate source entry for {sid} ({src['role']})")
            seen_sources.add(key)

    seen_xrefs = set()
    for idx, x in enumerate(xrefs):
        xid = x["id"].strip()
        label = x["label"].strip()
        if not xid or not label:
            reasons.append(f"xrefs[{idx}] requires non-empty id and label")
            continue
        if x["db"] == "SO" and not re.fullmatch(r"SO:\d{7}", xid):
            reasons.append(f"xrefs[{idx}] SO identifier must be 7-digit SO:xxxxxxx")
        if bool(x["verified_date"]) != bool(x["checked_against"].strip()):
            reasons.append(f"xrefs[{idx}] must pair verified_date with checked_against registry")
        key = (x["db"], xid)
        if key in seen_xrefs:
            reasons.append(f"duplicate xref entry for {x['db']}:{xid}")
        seen_xrefs.add(key)

    if not has_verif_key:
        return reasons

    verif = normalize_verification(record.get("verification"))
    cm = verif["citation_metadata"]
    cm_date = verif["citation_metadata_checked"]
    if cm == "verified":
        if not sources:
            reasons.append("verification.citation_metadata='verified' requires at least one entry in sources")
        elif any(not (s["metadata_checked"] and s["checked_against"].strip()) for s in sources):
            reasons.append("verification.citation_metadata='verified' requires every entry in sources to be metadata-checked")
        elif not has_verified_literature_source(sources):
            reasons.append("verification.citation_metadata='verified' requires at least one verified primary_research, review, or specification source")
        if not ISO_DATE_RE.fullmatch(cm_date):
            reasons.append("verification.citation_metadata='verified' requires citation_metadata_checked ISO date")
    elif cm == "partial":
        if not any(s["metadata_checked"] and s["checked_against"].strip() for s in sources):
            reasons.append("verification.citation_metadata='partial' requires at least one metadata-checked source")
        if not ISO_DATE_RE.fullmatch(cm_date):
            reasons.append("verification.citation_metadata='partial' requires citation_metadata_checked ISO date")
    elif cm_date:
        reasons.append("verification.citation_metadata='unchecked' must leave citation_metadata_checked empty")

    ca = verif["claim_assessment"]
    ca_date = verif["claim_assessment_date"]
    if ca in {"ai_assisted", "curator_reviewed"}:
        if not ISO_DATE_RE.fullmatch(ca_date):
            reasons.append(f"verification.claim_assessment='{ca}' requires claim_assessment_date ISO date")
        if not verif["claim_assessment_scope"]:
            reasons.append(f"verification.claim_assessment='{ca}' requires non-empty claim_assessment_scope")
        if verif["source_access"] == "none":
            reasons.append(f"verification.claim_assessment='{ca}' requires source_access other than 'none'")
        if not verif["claim_assessment_note"].strip():
            reasons.append(f"verification.claim_assessment='{ca}' requires a non-empty claim_assessment_note")
    else:
        if ca_date or verif["source_access"] != "none":
            reasons.append("verification.claim_assessment='unassessed' must leave date empty and source_access='none'")

    xm = verif["xref_mapping"]
    xm_date = verif["xref_mapping_checked"]
    if xm == "verified":
        if not xrefs:
            reasons.append("verification.xref_mapping='verified' requires at least one entry in xrefs")
        elif any(not (x["verified_date"] and x["checked_against"].strip()) for x in xrefs):
            reasons.append("verification.xref_mapping='verified' requires every entry in xrefs to be verified")
        if not ISO_DATE_RE.fullmatch(xm_date):
            reasons.append("verification.xref_mapping='verified' requires xref_mapping_checked ISO date")
    elif xm == "partial":
        if not any(x["verified_date"] and x["checked_against"].strip() for x in xrefs):
            reasons.append("verification.xref_mapping='partial' requires at least one verified entry in xrefs")
        if not ISO_DATE_RE.fullmatch(xm_date):
            reasons.append("verification.xref_mapping='partial' requires xref_mapping_checked ISO date")
    elif xm == "not_applicable":
        if xrefs:
            reasons.append("verification.xref_mapping='not_applicable' requires empty xrefs")
        if not ISO_DATE_RE.fullmatch(xm_date):
            reasons.append("verification.xref_mapping='not_applicable' requires xref_mapping_checked ISO date")
    elif xm_date:
        reasons.append("verification.xref_mapping='unchecked' must leave xref_mapping_checked empty")

    er = verif["expert_review"]
    reviewer = verif["expert_reviewer"].strip()
    er_date = verif["expert_review_date"]
    if er == "reviewed":
        if not reviewer or DISALLOWED_EXPERT_PATTERNS.search(reviewer):
            reasons.append("verification.expert_review='reviewed' requires a real human expert_reviewer identity")
        if not ISO_DATE_RE.fullmatch(er_date):
            reasons.append("verification.expert_review='reviewed' requires expert_review_date ISO date")
    else:
        if reviewer or er_date:
            reasons.append(f"verification.expert_review='{er}' must leave expert_reviewer and expert_review_date empty")

    if any(not str(item).strip() for item in verif["limitations"]):
        reasons.append("verification.limitations entries must be non-empty strings")

    # Conservative needs_verification semantics on migrated records:
    # AI-assisted assessment alone does not clear needs_verification.
    human_assessed = ca == "curator_reviewed" or er == "reviewed"
    if not record["needs_verification"] and not (cm == "verified" and human_assessed):
        reasons.append(
            "migrated record requires needs_verification=true until citation metadata is verified "
            "and human curator_reviewed or expert_review='reviewed' assessment is recorded"
        )
    return reasons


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
    """Build the published reference record, deriving legacy fields and fail-closed redacting flagged entries."""
    flags = list(record.get("safety_flags", []))
    sources = normalize_sources(record.get("sources"))
    xrefs = normalize_xrefs(record.get("xrefs"))
    verification = normalize_verification(record.get("verification"))

    has_sources = "sources" in record
    has_xrefs = "xrefs" in record
    refs = derive_legacy_references(sources) if has_sources else record.get("references", "")
    ontology_terms = derive_legacy_ontology_terms(xrefs) if has_xrefs else list(record.get("ontology_terms", []))
    databases = derive_legacy_databases(xrefs) if has_xrefs else dict(record.get("databases", {}))
    dated = has_verified_literature_source(sources) if has_sources else dated_citation(refs)

    entry = {
        "id": record["id"],
        "name": record["name"],
        "category": record["category"],
        "subcategory": record.get("subcategory", ""),
        "record_kind": record.get("record_kind", "unclassified"),
        "epistemic_status": record.get("epistemic_status", "unreviewed"),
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
        "databases": databases,
        "ontology_terms": ontology_terms,
        "natural_vs_synthetic": record["natural_vs_synthetic"],
        "confidence": record["confidence"],
        "experimental_evidence": list(record.get("experimental_evidence", [])),
        "safety_flags": flags,
        "references": refs,
        "notes": record.get("notes", ""),
        "sources": sources,
        "xrefs": xrefs,
        "verification": verification,
        "revisions": list(record.get("revisions", [])),
        "research_gaps": list(record.get("research_gaps", [])),
        "needs_verification": bool(record["needs_verification"]),
        "evidence_review_pending": record["confidence"] == "L6",
        "dated_citation_present": dated,
    }
    if flags:
        redacted = {}
        for key in FLAGGED_PRESERVED_PUBLIC_FIELDS:
            redacted[key] = copy.deepcopy(entry[key])
        for key, default_val in FLAGGED_REDACTED_DEFAULTS.items():
            redacted[key] = copy.deepcopy(default_val)
        return redacted
    return entry
