#!/usr/bin/env python3
"""Check the JS/DOM id contract across shipped Astro pages and inline/public scripts."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "web" / "src" / "pages"
PUBLIC = ROOT / "web" / "public"

DEF = re.compile(r'''id\s*=\s*["']([A-Za-z][\w:.-]*)["']''')
SCRIPT = re.compile(r"<script(?P<attrs>[^>]*?)>(?P<body>.*?)</script>", re.S)
IMPORT = re.compile(r"""import\s+\S+\s+from\s+["']([^"']+\.astro)["']""")
GET = re.compile(r'''getElementById\(\s*["']([^"']+)["']\s*\)''')
DOLLAR = re.compile(r'''\$\(\s*["']([^"']+)["']\s*\)''')
QUERY = re.compile(r'''querySelector(?:All)?\(\s*["']#([A-Za-z][\w-]*)''')


def ids_in(text):
    return set(DEF.findall(text))


def scripts_of(page):
    """Yield script bodies for inline scripts and src-resolved public files."""
    text = page.read_text()
    for m in SCRIPT.finditer(text):
        attrs, body = m.group("attrs"), m.group("body")
        src = re.search(r'''src\s*=\s*\{?\s*(?:sitePath\()?\s*[`"']([^`"']+)[`"']''', attrs)
        if src:
            path = src.group(1).split("?")[0].split("${")[0]
            target = PUBLIC / path.lstrip("/")
            if target.is_file():
                yield str(target.relative_to(ROOT)), target.read_text()
        elif "is:inline" in attrs and body.strip():
            yield f"{page.relative_to(ROOT)} <inline>", body


def defined_for(page):
    seen = ids_in(page.read_text())
    text = page.read_text()
    for imp in IMPORT.findall(text):
        comp = (page.parent / imp).resolve()
        if comp.is_file():
            seen |= ids_in(comp.read_text())
    layout = ROOT / "web" / "src" / "layouts" / "WikiLayout.astro"
    if layout.is_file():
        seen |= ids_in(layout.read_text())
    return seen


def main():
    pages = sorted(PAGES.rglob("*.astro"))
    missing, checked = [], 0
    for page in pages:
        defined = defined_for(page)
        for origin, body in scripts_of(page):
            for ref in set(GET.findall(body)) | set(DOLLAR.findall(body)) | set(QUERY.findall(body)):
                checked += 1
                if ref not in defined:
                    missing.append(f"{page.relative_to(ROOT)} [{origin}] #{ref}")
    print(f"pages: {len(pages)} id refs checked: {checked} missing: {len(missing)}")
    for item in sorted(set(missing))[:30]:
        print("MISSING", item)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
