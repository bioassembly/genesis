#!/usr/bin/env python3
"""Validate element records, taxonomy, evidence vocabulary, relationships, and context packs."""

import json
import re

from catalog import (
    ROOT, SAFETY_FLAGS, evidence_review_reasons, evidence_tag_groups,
    flagged_boundary_errors, parse_taxonomy, public_policy_errors,
    public_projection, verification_errors,
)
from schema_checks import schema_errors


def validate_records(elements, schema, public_schema=None):
    errors = []
    seen = set()
    taxonomy = parse_taxonomy()
    tag_groups = evidence_tag_groups()
    for i, record in enumerate(elements):
        label = record.get("id", f"element[{i}]") if isinstance(record, dict) else f"element[{i}]"
        field_errors = list(schema_errors(record, schema, label))
        errors.extend(field_errors)
        if field_errors:
            continue
        if record["id"] in seen:
            errors.append(f"{label}: duplicate identifier")
        seen.add(record["id"])
        domain = taxonomy[record["category"]]
        subcategory = record.get("subcategory")
        if subcategory and subcategory not in domain["subclasses"]:
            errors.append(f"{label}: subclass {subcategory!r} is outside domain {record['category']}")
        errors.extend(f"{label}: {reason}" for reason in evidence_review_reasons(record, tag_groups))
        errors.extend(f"{label}: {reason}" for reason in verification_errors(record))
        flags = set(record.get("safety_flags", []))
        if flags - SAFETY_FLAGS:
            errors.append(f"{label}: unknown safety flags")
        errors.extend(f"{label}: {reason}" for reason in flagged_boundary_errors(record))
        if any(not entry["note"].strip() for entry in record.get("revisions", [])):
            errors.append(f"{label}: empty revision note")
        if any(not gap.strip() for gap in record.get("research_gaps", [])):
            errors.append(f"{label}: empty research gap")
        terms = record.get("ontology_terms", [])
        if len(terms) != len(set(terms)):
            errors.append(f"{label}: duplicate ontology terms")
        if any(not re.fullmatch(r"SO:\d{7}", term) for term in terms):
            errors.append(f"{label}: ontology_terms must contain 7-digit SO identifiers")
        for db_key, db_val in record.get("databases", {}).items():
            if "needs verification" in str(db_val).lower():
                errors.append(f"{label}: databases.{db_key} contains uncurated placeholder text")
        if public_schema is not None:
            errors.extend(schema_errors(public_projection(record), public_schema, f"{label} (public)"))
    return errors


def validate_metadata(schema, public_schema=None):
    errors = []
    if public_schema is not None:
        errors.extend(public_policy_errors(schema, public_schema))
    taxonomy = parse_taxonomy()
    rels_doc = json.loads((ROOT / "data/relationships.json").read_text())
    if rels_doc.get("status") != "reserved_unpopulated":
        errors.append("relationships.json: expected status='reserved_unpopulated'")
    rels = rels_doc.get("relations", [])
    rel_names = [r.get("name") for r in rels if isinstance(r, dict)]
    if not rels or len(rel_names) != len(set(rel_names)) or any(not n for n in rel_names):
        errors.append("relationships.json: invalid or duplicate relation names")
    packs = json.loads((ROOT / "data/context_packs.json").read_text())
    known_fields = set(schema["properties"])
    core = packs.get("_meta", {}).get("core", [])
    unknown_core = [f for f in core if f not in known_fields]
    if unknown_core:
        errors.append(f"context_packs.json: unknown core fields {unknown_core}")
    domain_packs = packs.get("packs", {})
    if set(domain_packs) != set(taxonomy):
        errors.append("context_packs.json: pack domains differ from taxonomy.json")
    for cat, fields in domain_packs.items():
        unknown = [f for f in fields if f not in known_fields]
        if unknown:
            errors.append(f"context_packs.json: unknown fields for {cat}: {unknown}")
    minimal = json.loads((ROOT / "examples/element_minimal.json").read_text())
    errors.extend(validate_records([minimal], schema))
    return errors


def main():
    schema = json.loads((ROOT / "schema/element.schema.json").read_text())
    public_schema = json.loads((ROOT / "schema/public_record.schema.json").read_text())
    source = json.loads((ROOT / "data/elements.json").read_text())
    elements = source.get("elements") if isinstance(source, dict) else None
    if not isinstance(elements, list) or not elements:
        print("ERR expected a nonempty elements list")
        return 1
    errors = validate_records(elements, schema, public_schema)
    if source.get("_meta", {}).get("count") != len(elements):
        errors.append("inventory metadata count differs from the record count")
    if not errors:
        errors.extend(validate_metadata(schema, public_schema))
    print(f"records: {len(elements)} errors: {len(errors)}")
    for error in errors[:20]:
        print("ERR", error)
    if not errors:
        pending = sum(e["confidence"] == "L6" for e in elements)
        flagged = sum(bool(e.get("safety_flags")) for e in elements)
        print(f"curation: {pending} evidence tiers pending, {flagged} safety-flagged (annotation-only)")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
