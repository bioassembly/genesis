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
)


def _format_databases(databases):
    if not databases:
        return ""
    if list(databases) == ["mappings"]:
        return str(databases["mappings"])
    return "; ".join(f"{k}: {v}" for k, v in sorted(databases.items()))


def export_csv(out, records):
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_COLUMNS)
        for e in records:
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
            ])


def export_sqlite(out, records):
    with closing(sqlite3.connect(out)) as con, con:
        con.execute("BEGIN")
        con.execute("DROP TABLE IF EXISTS ontology_terms")
        con.execute("DROP TABLE IF EXISTS evidence")
        con.execute("DROP TABLE IF EXISTS elements")
        con.execute(
            "CREATE TABLE elements("
            "id TEXT PRIMARY KEY, name TEXT, category TEXT, subcategory TEXT, "
            "confidence TEXT, motif TEXT, definition TEXT, needs_verification INTEGER, "
            "length_range TEXT, natural_vs_synthetic TEXT, biological_role TEXT, "
            "mechanism TEXT, databases TEXT, references_text TEXT, safety_flags TEXT, "
            "dated_citation_present INTEGER)"
        )
        con.execute("CREATE TABLE evidence(id TEXT, tag TEXT)")
        con.execute("CREATE TABLE ontology_terms(id TEXT, term TEXT)")
        con.executemany(
            "INSERT INTO elements VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                (
                    e["id"], e["name"], e["category"], e["subcategory"],
                    e["confidence"], e["motif"], e["definition"],
                    int(bool(e["needs_verification"])), e["length_range"],
                    e["natural_vs_synthetic"], e["biological_role"], e["mechanism"],
                    _format_databases(e["databases"]), e["references"],
                    ";".join(e["safety_flags"]), int(bool(e["dated_citation_present"])),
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
            rows = [
                f"| {k} | {str(e.get(k, '')).replace('|', '/')} |"
                for k in (
                    "id", "category", "subcategory", "confidence",
                    "natural_vs_synthetic", "motif", "length_range",
                    "biological_role", "mechanism", "definition",
                    "ontology_terms", "databases", "references",
                    "experimental_evidence", "dated_citation_present",
                    "needs_verification", "safety_flags",
                )
            ]
            (out / f"{e['id'].replace(':', '_')}.md").write_text(
                f"# {e['name']}\n\n| field | value |\n|---|---|\n" + "\n".join(rows) + "\n",
                encoding="utf-8",
            )
    elif args.format == "sqlite":
        export_sqlite(out, records)

    print(f"exported {len(records)} records ({args.format}) -> {out}")


if __name__ == "__main__":
    main()
