#!/usr/bin/env python3
"""Check that every taxonomy domain and subclass has the generated sections."""

from catalog import ROOT, parse_taxonomy, release_version

REQUIRED = (
    "## 1. Definition", "## 2. Molecular mechanism", "## 3. Known examples",
    "## 4. Sequence features", "## 5. Organisms", "## 6. Experimental",
    "## 7. Databases", "## 8. Related",
    "## 9. Open questions", "## 10. Evidence", "## 11. Uncertain",
)


def expected_pages():
    domains = parse_taxonomy()
    return {
        "index.md",
        *(f"DOMAIN_{cat}_{domain['name']}.md" for cat, domain in domains.items()),
        *(f"{term}.md" for domain in domains.values() for term in domain["subclasses"]),
    }


def main():
    expected = expected_pages()
    pages = {p.name: p for p in (ROOT / "docs/wiki").glob("*.md")}
    bad = []
    for name in sorted(expected - pages.keys()):
        bad.append(f"missing {name}")
    for name in sorted(pages.keys() - expected):
        bad.append(f"unexpected {name}")
    pending = 0
    revision = release_version()
    for name, page in pages.items():
        if name == "index.md":
            continue
        content = page.read_text()
        missing = [heading for heading in REQUIRED if heading not in content]
        if missing:
            bad.append(f"{name}: missing sections {missing}")
        if not name.startswith("DOMAIN_") and f"v{revision}" not in content:
            bad.append(f"{name}: missing current release version")
        pending += "needs verification" in content
    print(f"pages: {len(pages) - ('index.md' in pages)} bad: {len(bad)} with_needs_verification: {pending}")
    for error in bad[:20]:
        print("ERR", error)
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
