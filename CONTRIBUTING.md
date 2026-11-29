# Contributing to GENESIS

## Setup

The catalog tools use Python 3.10 or later and the standard library only. The static website uses Node.js 22 or later with the locked dependencies in `web/package-lock.json` (`npm ci --prefix web`).

## Commit convention

GENESIS uses [Conventional Commits 1.0.0](https://www.conventionalcommits.org/):

```text
<type>(<optional-scope>): <short imperative summary>
```

Allowed types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`. Add `!` before `:` for breaking changes (for example, `feat(schema)!: remove retired fields`). Keep subject lines at or under 72 characters with no trailing period.

Examples:
- `feat(catalog): add verified PubMed citations for domain C records`
- `fix(web): preserve category filter on browser back navigation`
- `docs(readme): clarify safety redaction boundary`
- `ci(release): attach SQLite snapshot to GitHub Releases`

Pull requests are automatically checked with `python3 scripts/check_commits.py`.

## Workflow

1. Declare the release version in `CITATION.cff`, `web/package.json`, `data/elements.json` (`_meta.version`), and `CHANGELOG.md` according to `AGENTS.md`.
2. Edit authoritative files under `data/` using `schema/element.schema.json`, `data/taxonomy.json`, and `data/evidence_levels.json`.
3. Attach verifiable primary citations (with PubMed IDs where available) and mark uncertain claims with `needs_verification: true`. Preserve stable record identifiers and annotation-only limits on safety-flagged entries.
4. Run the validators and unit tests:
   - `python3 scripts/validate.py`
   - `python3 scripts/generate_wiki.py && python3 scripts/check_wiki.py`
   - `python3 -m unittest discover -s tests`
5. If `data/` or `web/` changed, sync, build, and verify the website:
   - `node --check web/public/catalog-search.js`
   - `npm run sync --prefix web && npm run build --prefix web`
   - `python3 scripts/check_ids.py && python3 scripts/check_links.py && python3 scripts/check_release.py`
   - `node --test tests/web.mjs`
6. Update `CHANGELOG.md` and `docs/plan.md`, then commit using Conventional Commits.
