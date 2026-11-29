#!/usr/bin/env python3
"""Validate commit subjects against Conventional Commits 1.0.0. Stdlib only."""

import argparse
import re
import subprocess
import sys

TYPES = (
    "feat", "fix", "docs", "style", "refactor",
    "perf", "test", "build", "ci", "chore", "revert",
)
SUBJECT_RE = re.compile(
    rf"^(?:{'|'.join(TYPES)})(?:\([a-z0-9][a-z0-9._/-]*\))?!?: [^\s].*$"
)
MAX_LEN = 72


def subject_errors(subject, allow_merges=True):
    line = subject.strip()
    if not line:
        return ["empty commit subject"]
    if allow_merges and (line.startswith("Merge ") or line.startswith('Revert "')):
        return []
    errors = []
    if len(line) > MAX_LEN:
        errors.append(f"subject exceeds {MAX_LEN} characters ({len(line)})")
    if not SUBJECT_RE.fullmatch(line):
        errors.append("must match Conventional Commits: <type>(<optional-scope>): <summary>")
    if line.endswith("."):
        errors.append("subject should not end with a trailing period")
    return errors


def subjects_in_range(rev_range):
    out = subprocess.check_output(
        ["git", "log", "--format=%H\t%s", rev_range], text=True
    )
    entries = []
    for row in out.splitlines():
        if "\t" in row:
            sha, subj = row.split("\t", 1)
            entries.append((sha[:7], subj))
    return entries


def main():
    ap = argparse.ArgumentParser(description="Check Conventional Commit subjects.")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--range", help="Git revision range such as origin/main..HEAD")
    group.add_argument("--message", help="Single commit subject to validate")
    ap.add_argument("--no-allow-merges", action="store_true")
    args = ap.parse_args()

    allow_merges = not args.no_allow_merges
    items = [("message", args.message)] if args.message is not None else subjects_in_range(args.range)
    failures = []
    for label, subj in items:
        for err in subject_errors(subj, allow_merges=allow_merges):
            failures.append(f"{label}: {err} ({subj!r})")

    print(f"commits checked: {len(items)} errors: {len(failures)}")
    for item in failures[:20]:
        print("ERR", item)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
