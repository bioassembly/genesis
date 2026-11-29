#!/usr/bin/env python3
"""Export portable snapshots of GENESIS element records. Stdlib only."""

import argparse
import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from catalog import ROOT, public_projection, release_date, release_version

CSV_COLUMNS = (
    "id", "name", "category", "subcategory", "confidence",
    "motif", "length_range", "natural_vs_synthetic",
    "needs_verification", "safety_flags", "definition",
    "biological_role", "mechanism", "ontology_terms",
    "databases", "references", "dated_citation_present",
    "record_kind", "epistemic_status",
    "citation_metadata_status", "citation_metadata_checked",
    "claim_assessment", "claim_assessment_date", "claim_assessment_scope",
    "source_access", "claim_assessment_note",
    "xref_mapping_status", "xref_mapping_checked",
    "expert_review", "expert_reviewer", "expert_review_date",
    "sources_json", "xrefs_json", "limitations_json",
)


def _format_databases(databases):
    if not databases:
        return ""
    if list(databases) == ["mappings"]:
        return str(databases["mappings"])
    return "; ".join(f"{k}: {v}" for k, v in sorted(databases.items()))


def _compact_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def export_csv(out, records):
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_COLUMNS)
        for e in records:
            v = e["verification"]
            writer.writerow([
                e["id"],
                e["name"],
                e["category"],
                e["subcategory"],
                e["confidence"],
                e["motif"],
                e["length_range"],
                e["natural_vs_synthetic"],
                e["needs_verification"],
                ";".join(e["safety_flags"]),
                e["definition"],
                e["biological_role"],
                e["mechanism"],
                ";".join(e["ontology_terms"]),
                _format_databases(e["databases"]),
                e["references"],
                e["dated_citation_present"],
                e["record_kind"],
                e["epistemic_status"],
                v["citation_metadata"],
                v["citation_metadata_checked"],
                v["claim_assessment"],
                v["claim_assessment_date"],
                ";".join(v["claim_assessment_scope"]),
                v["source_access"],
                v["claim_assessment_note"],
                v["xref_mapping"],
                v["xref_mapping_checked"],
                v["expert_review"],
                v["expert_reviewer"],
                v["expert_review_date"],
                _compact_json(e["sources"]),
                _compact_json(e["xrefs"]),
                _compact_json(v["limitations"]),
            ])


def export_sqlite(out, records):
    with closing(sqlite3.connect(out)) as con, con:
        con.execute("BEGIN")
        for table in ("limitations", "xrefs", "sources", "ontology_terms", "evidence", "elements"):
            con.execute(f"DROP TABLE IF EXISTS {table}")
        con.execute(
            "CREATE TABLE elements("
            "id TEXT PRIMARY KEY, name TEXT, category TEXT, subcategory TEXT, "
            "confidence TEXT, motif TEXT, definition TEXT, needs_verification INTEGER, "
            "length_range TEXT, natural_vs_synthetic TEXT, biological_role TEXT, "
            "mechanism TEXT, databases TEXT, references_text TEXT, safety_flags TEXT, "
            "dated_citation_present INTEGER, record_kind TEXT, epistemic_status TEXT, "
            "citation_metadata_status TEXT, citation_metadata_checked TEXT, "
            "claim_assessment TEXT, claim_assessment_date TEXT, claim_assessment_scope TEXT, "
            "source_access TEXT, claim_assessment_note TEXT, xref_mapping_status TEXT, "
            "xref_mapping_checked TEXT, expert_review TEXT, expert_reviewer TEXT, "
            "expert_review_date TEXT)"
        )
        con.execute("CREATE TABLE evidence(id TEXT, tag TEXT)")
        con.execute("CREATE TABLE ontology_terms(id TEXT, term TEXT)")
        con.execute(
            "CREATE TABLE sources("
            "id TEXT, source_id TEXT, kind TEXT, citation TEXT, role TEXT, "
            "metadata_checked TEXT, checked_against TEXT)"
        )
        con.execute(
            "CREATE TABLE xrefs("
            "id TEXT, db TEXT, xref_id TEXT, label TEXT, relation TEXT, "
            "verified_date TEXT, checked_against TEXT)"
        )
        con.execute("CREATE TABLE limitations(id TEXT, limitation TEXT)")
        con.executemany(
            "INSERT INTO elements VALUES(" + ",".join("?" * 30) + ")",
            (
                (
                    e["id"], e["name"], e["category"], e["subcategory"],
                    e["confidence"], e["motif"], e["definition"],
                    int(bool(e["needs_verification"])), e["length_range"],
                    e["natural_vs_synthetic"], e["biological_role"], e["mechanism"],
                    _format_databases(e["databases"]), e["references"],
                    ";".join(e["safety_flags"]), int(bool(e["dated_citation_present"])),
                    e["record_kind"], e["epistemic_status"],
                    e["verification"]["citation_metadata"],
                    e["verification"]["citation_metadata_checked"],
                    e["verification"]["claim_assessment"],
                    e["verification"]["claim_assessment_date"],
                    ";".join(e["verification"]["claim_assessment_scope"]),
                    e["verification"]["source_access"],
                    e["verification"]["claim_assessment_note"],
                    e["verification"]["xref_mapping"],
                    e["verification"]["xref_mapping_checked"],
                    e["verification"]["expert_review"],
                    e["verification"]["expert_reviewer"],
                    e["verification"]["expert_review_date"],
                )
                for e in records
            ),
        )
        con.executemany(
            "INSERT INTO evidence VALUES(?,?)",
            (
                (e["id"], tag)
                for e in records
                for tag in dict.fromkeys(e.get("experimental_evidence", []))
            ),
        )
        con.executemany(
            "INSERT INTO ontology_terms VALUES(?,?)",
            (
                (e["id"], term)
                for e in records
                for term in dict.fromkeys(e.get("ontology_terms", []))
            ),
        )
        con.executemany(
            "INSERT INTO sources VALUES(?,?,?,?,?,?,?)",
            (
                (
                    e["id"], s["id"], s["kind"], s["citation"], s["role"],
                    s["metadata_checked"], s["checked_against"],
                )
                for e in records
                for s in e.get("sources", [])
            ),
        )
        con.executemany(
            "INSERT INTO xrefs VALUES(?,?,?,?,?,?,?)",
            (
                (
                    e["id"], x["db"], x["id"], x["label"], x["relation"],
                    x["verified_date"], x["checked_against"],
                )
                for e in records
                for x in e.get("xrefs", [])
            ),
        )
        con.executemany(
            "INSERT INTO limitations VALUES(?,?)",
            (
                (e["id"], item)
                for e in records
                for item in e["verification"].get("limitations", [])
            ),
        )


def main():
    ap = argparse.ArgumentParser(description="Export GENESIS element records.")
    ap.add_argument("--format", choices=["csv", "json", "md", "sqlite"], required=True)
    ap.add_argument("--out", required=True, help="Output file path for csv/json/sqlite, or directory for md")
    args = ap.parse_args()

    raw = json.loads((ROOT / "data/elements.json").read_text())["elements"]
    records = [public_projection(e) for e in raw]
    out = Path(args.out)

    if args.format != "md":
        out.parent.mkdir(parents=True, exist_ok=True)

    if args.format == "csv":
        export_csv(out, records)
    elif args.format == "json":
        payload = {
            "_meta": {
                "version": release_version(),
                "date_released": release_date(),
                "count": len(records),
            },
            "elements": records,
        }
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    elif args.format == "md":
        out.mkdir(parents=True, exist_ok=True)
        for e in records:
            v = e["verification"]
            flat = {
                "id": e["id"],
                "category": e["category"],
                "subcategory": e["subcategory"],
                "record_kind": e["record_kind"],
                "epistemic_status": e["epistemic_status"],
                "confidence": e["confidence"],
                "natural_vs_synthetic": e["natural_vs_synthetic"],
                "motif": e["motif"],
                "length_range": e["length_range"],
                "biological_role": e["biological_role"],
                "mechanism": e["mechanism"],
                "definition": e["definition"],
                "ontology_terms": e["ontology_terms"],
                "databases": e["databases"],
                "references": e["references"],
                "experimental_evidence": e["experimental_evidence"],
                "citation_metadata": v["citation_metadata"],
                "claim_assessment": v["claim_assessment"],
                "source_access": v["source_access"],
                "xref_mapping": v["xref_mapping"],
                "expert_review": v["expert_review"],
                "limitations": v["limitations"],
                "sources": e["sources"],
                "xrefs": e["xrefs"],
                "dated_citation_present": e["dated_citation_present"],
                "needs_verification": e["needs_verification"],
                "safety_flags": e["safety_flags"],
            }
            rows = [f"| {k} | {str(val).replace('|', '/')} |" for k, val in flat.items()]
            (out / f"{e['id'].replace(':', '_')}.md").write_text(
                f"# {e['name']}\n\n| field | value |\n|---|---|\n" + "\n".join(rows) + "\n",
                encoding="utf-8",
            )
    elif args.format == "sqlite":
        export_sqlite(out, records)

    print(f"exported {len(records)} records ({args.format}) -> {out}")


if __name__ == "__main__":
    main()
