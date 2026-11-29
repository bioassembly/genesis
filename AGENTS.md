# AGENTS.md - GENESIS repository maintenance protocol

Every change to data, schema, scripts, docs, or web source MUST follow this loop.

The catalog tools use Python 3.10+ and the standard library only (validated on 3.12). The website uses Astro 7 on Node.js 22+ and builds to `dist-web/`. Install locked web dependencies with `npm ci --prefix web`.

## 1. Change protocol (mandatory order)

1. Declare the release version first (`CITATION.cff`, `web/package.json`, and `CHANGELOG.md` heading). Then edit source (`data/`, `schema/`, `scripts/`, `docs/`, `examples/`, `web/`).
2. Run catalog validation and Markdown generation checks:
   `python3 scripts/validate.py && python3 scripts/generate_wiki.py && python3 scripts/check_wiki.py && python3 -m unittest discover -s tests`
3. If `data/` or `web/` changed, sync, build, and verify the website:
   `node --check web/public/catalog-search.js && python3 scripts/check_ids.py && npm run sync --prefix web && npm run build --prefix web && python3 scripts/check_links.py && python3 scripts/check_release.py && node --test tests/web.mjs`
4. Update logs in the same commit:
   - `CHANGELOG.md`: append-only entry under the new version heading.
   - `docs/plan.md`: tick or update roadmap items if changed.
   - `README.md`: counts, layout table, and quickstart only if changed.
   - `CITATION.cff` and `web/package.json`: confirm version matches `CHANGELOG.md`.
5. State what changed plus executed validator and test output. Never claim done without executed evidence.

## 2. File authority map

| Change | Must also update |
|---|---|
| `data/elements.json` | `_meta.count` / `_meta.version`, `validate.py`, website sync/build, CHANGELOG, README counts (if changed) |
| `data/taxonomy.json` | `data/context_packs.json` (if domains change), `validate.py`, `generate_wiki.py`, website sync/build, CHANGELOG |
| `data/evidence_levels.json` | `validate.py`, `web/src/pages/about.astro` (if tier definitions change), CHANGELOG |
| `schema/*` | `examples/element_minimal.json`, validators and `sync-data.mjs` touching it, CHANGELOG |
| `scripts/*` | rerun affected checks and `tests/test_catalog.py`, CHANGELOG |
| `docs/sources.md` | update when new citations are verified against primary literature |
| `docs/wiki/`, `web/src/data/`, `web/public/data/`, `dist-web/` | GENERATED git-ignored output; never hand-edit |

## 3. Hard rules

- Python standard library only; no third-party Python dependencies. Python 3.10+.
- Safety-flagged records stay annotation-only. No wetlab protocols for refuse categories; restricted sequence fields stay redacted from published exports and browser tools.
- Facts only. No invented citations, motifs, database IDs, or parameters. Leave uncurated fields empty (`""` / `[]`) with `needs_verification: true` rather than guessing.
- Citation rigor: primary literature citations verified against Europe PMC (author + year + title match) with PMID recorded and date-stamped (`(verified YYYY-MM-DD)`). Never write bare `JASPAR:MAxxxx` or `SO:xxxxxxx` assertions without verification or a `needs verification` suffix.
- Minimal diffs. No drive-by reformatting.
- Never use the em dash character (U+2014) or middot separator (` · `, U+00B7). Use commas, colons, parentheses, or hyphens instead across data, docs, web, CHANGELOG, and comments.
- Acronyms: spell out the full term on first use with the acronym in parentheses, then use the acronym alone. Do not introduce an acronym in a heading.

## 4. Pre-commit checklist

- [ ] Commit message follows Conventional Commits (`<type>(<scope>): <summary>`, <= 72 chars, no trailing period)
- [ ] `validate.py`, `generate_wiki.py`, `check_wiki.py`, and `unittest` pass
- [ ] Web touched: `sync`, `build`, `check_ids.py`, `check_links.py`, `check_release.py`, and `node --test tests/web.mjs` pass
- [ ] `CHANGELOG.md` appended, `CITATION.cff`, `web/package.json`, and `data/elements.json` versions match, README counts current
- [ ] No stray em dashes (U+2014) introduced
