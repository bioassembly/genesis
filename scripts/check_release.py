#!/usr/bin/env python3
"""Check that the built static site contains the exact published catalog and safe redactions."""

import argparse
import json
from pathlib import Path

from catalog import ROOT, parse_taxonomy, public_projection, release_version
from schema_checks import schema_errors

PUBLIC_ASSETS = {"favicon.svg", "style.css", "robots.txt", "catalog-search.js", "sitemap.xml"}
DATA_FILES = {"api.json", "context_packs.json", "meta.json", "registry.json", "taxonomy.json"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", type=Path, default=ROOT / "dist-web")
    args = parser.parse_args()
    dist = args.dist
    schema = json.loads((ROOT / "schema/public_record.schema.json").read_text())
    elements = json.loads((ROOT / "data/elements.json").read_text())["elements"]
    manifest = json.loads((dist / "data/api.json").read_text())
    meta = json.loads((dist / "data/meta.json").read_text())
    index = json.loads((dist / "data/registry.json").read_text())
    taxonomy = json.loads((dist / "data/taxonomy.json").read_text())
    errors = []

    def expect(condition, message):
        if not condition:
            errors.append(message)

    version = release_version()
    expect(manifest.get("version") == meta.get("version") == version, "release version differs from citation")
    expect(manifest.get("counts") == {"records": len(elements), "domains": len(taxonomy)}, "incorrect manifest counts")
    expect(taxonomy == parse_taxonomy(), "taxonomy differs from its source")
    expect(len(index) == len(elements), "search index count differs from the catalog")
    expect(
        meta.get("evidenceReviewPending") == sum(row["confidence"] == "L6" for row in elements),
        "incorrect evidence review count",
    )
    prefix = meta["base"].rstrip("/") + "/data/"
    expected_endpoints = {prefix + name for name in DATA_FILES | {"records/GENELEM_xxxx.json"}}
    expect({value["path"] for value in manifest["endpoints"]} == expected_endpoints, "invalid published endpoints")

    expected = PUBLIC_ASSETS | {"404.html", "index.html"}
    expected.update(
        f"{route}/index.html"
        for route in ("about", "categories", "downloads", "glossary", "search", "stats", "tools")
    )
    expected.update(f"category/{key}/index.html" for key in taxonomy)
    expected.update("data/" + file for file in DATA_FILES)

    for i, original in enumerate(elements):
        label = original["id"]
        slug = label.replace(":", "_")
        rel_path = f"data/records/{slug}.json"
        page_path = f"element/{slug}/index.html"
        expected.update((rel_path, page_path))
        if i >= len(index):
            continue
        row = index[i]
        projected = public_projection(original)
        errors.extend(schema_errors(row, schema, label))
        expect(row == projected, f"{label}: record differs from the public projection")
        if original.get("safety_flags"):
            expect(
                not row["motif"] and not row["mechanism"] and not row["references"] and not row["databases"],
                f"{label}: safety-flagged record leaked restricted fields",
            )
        if (dist / rel_path).is_file():
            expect(json.loads((dist / rel_path).read_text()) == row, f"{label}: download differs from search")

    actual = {path.relative_to(dist).as_posix() for path in dist.rglob("*") if path.is_file()}
    expect(not any(path.is_symlink() for path in dist.rglob("*")), "public artifact contains a symbolic link")
    for path in sorted(expected - actual):
        errors.append(f"missing {path}")
    for path in sorted(actual - expected):
        errors.append(f"unexpected public asset {path}")

    print(f"site artifact: {len(index)} records, {len(actual)} files, {len(errors)} errors")
    for error in errors[:30]:
        print("ERR", error)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
