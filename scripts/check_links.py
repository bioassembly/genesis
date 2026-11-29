#!/usr/bin/env python3
"""Resolve built routes, assets, forms, and fragments at the deployment base."""

import argparse
import json
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

from catalog import ROOT

HOST = "https://static-check.invalid"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = set()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for attr, value in attrs:
            if value and attr in {"href", "src", "action", "poster"}:
                self.targets.add(value)
            if value and attr == "id":
                self.ids.add(value)


@lru_cache(maxsize=None)
def parse_page(path):
    page = Page()
    page.feed(path.read_text(encoding="utf-8"))
    return page


def check_target(dist, base, route, target):
    resolved = urlsplit(urljoin(HOST + route, target))
    if resolved.scheme != "https" or resolved.netloc != "static-check.invalid":
        return None
    path = unquote(resolved.path)
    if base != "/" and (path != base and not path.startswith(base + "/")):
        return "outside deployment base"
    relative = path[len(base):].lstrip("/")
    candidate = (dist / relative).resolve()
    if not candidate.is_relative_to(dist):
        return "outside build output"
    if candidate.is_dir():
        candidate /= "index.html"
    if not candidate.is_file():
        return "missing file"
    if resolved.fragment and candidate.suffix == ".html":
        if unquote(resolved.fragment) not in parse_page(candidate).ids:
            return "missing fragment"
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", type=Path, default=ROOT / "dist-web")
    parser.add_argument("--base", help="expected deployment prefix")
    args = parser.parse_args()
    dist = args.dist.resolve()
    meta = dist / "data/meta.json"
    if not meta.is_file():
        print("ERR build metadata missing; sync and build the website first")
        return 1
    built_base = json.loads(meta.read_text())["base"]
    base = (args.base.rstrip("/") or "/") if args.base else built_base
    if base != built_base:
        print(f"ERR built base {built_base} differs from expected base {base}")
        return 1
    prefix = "" if base == "/" else base
    pages = sorted(dist.rglob("*.html"))
    errors, checked = [], 0
    for page in pages:
        relative = page.relative_to(dist).as_posix()
        route = prefix + "/" + relative.removesuffix("index.html")
        for target in sorted(parse_page(page).targets):
            checked += 1
            error = check_target(dist, base, route, target)
            if error:
                errors.append(f"{relative} -> {target} ({error})")
    if not pages:
        errors.append("no built pages")
    print(f"pages: {len(pages)} links checked: {checked} broken: {len(errors)} at {base}")
    for error in errors[:30]:
        print("BROKEN", error)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
