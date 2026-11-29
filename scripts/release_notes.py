#!/usr/bin/env python3
"""Verify release tag parity and extract GitHub Release notes from CHANGELOG.md. Stdlib only."""

import argparse
import json
import re
from pathlib import Path

from catalog import ROOT, release_version


def build_release_notes(tag):
    version = release_version()
    expected_tag = f"v{version}"
    if tag != expected_tag:
        raise ValueError(f"Tag {tag} does not match CITATION.cff version {expected_tag}")

    web_pkg = json.loads((ROOT / "web/package.json").read_text())
    if web_pkg.get("version") != version:
        raise ValueError(f"web/package.json version {web_pkg.get('version')} != {version}")

    elements_doc = json.loads((ROOT / "data/elements.json").read_text())
    if elements_doc.get("_meta", {}).get("version") != version:
        raise ValueError(f"data/elements.json version {elements_doc.get('_meta', {}).get('version')} != {version}")

    count = len(elements_doc["elements"])
    changelog = (ROOT / "CHANGELOG.md").read_text()
    match = re.search(
        rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)",
        changelog,
        re.M | re.S,
    )
    if not match:
        raise ValueError(f"No CHANGELOG.md section found for version {version}")

    body = match.group(1).strip()
    return (
        f"{body}\n\n"
        f"### Attached catalog snapshots ({count} records)\n"
        f"- `genesis-{tag}-elements.csv`: lossless flat table of permitted public element fields\n"
        f"- `genesis-{tag}-elements.json`: published JSON records matching `schema/public_record.schema.json`\n"
        f"- `genesis-{tag}-elements.sqlite`: SQLite database (`elements`, `evidence`, and `ontology_terms` tables)\n"
        f"- `SHA256SUMS.txt`: SHA-256 checksums for all attached snapshots\n"
    )


def main():
    ap = argparse.ArgumentParser(description="Verify release tag and build GitHub Release notes.")
    ap.add_argument("--tag", required=True, help="Git tag name, e.g. v0.81.2")
    ap.add_argument("--out", type=Path, help="Optional output path for Markdown notes")
    args = ap.parse_args()

    notes = build_release_notes(args.tag)
    if args.out:
        args.out.write_text(notes, encoding="utf-8")
        print(f"wrote release notes for {args.tag} -> {args.out}")
    else:
        print(notes, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
