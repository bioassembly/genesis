# Public launch runbook

Bioassembly GENESIS (`v0.85.1`) is an open, pre-1.0 scientific reference preview hosted at `https://github.com/bioassembly/genesis` and deployed via GitHub Actions to GitHub Pages (`https://bioassembly.github.io/genesis/`). It is under active curation and has not undergone independent scientific peer review.

## Release boundary

- [x] Enforce one consistent public annotation-only boundary across `data/elements.json`, `scripts/generate_wiki.py`, built website pages, search index, individual JSON downloads, and portable exports (`scripts/validate.py`, `scripts/check_release.py`).
- [x] Preserve stable record identifiers (`GENELEM:xxxx`). Keep all 17 safety-flagged records strictly annotation-only and excluded from `/tools` motif scanning.
- [x] Remove the discontinued simulator, dead scaffold scripts, empty stub exports, and committed generated wiki mirrors.
- [x] Provide a public scientific correction issue template (`.github/ISSUE_TEMPLATE/scientific-correction.md`) and direct Private Vulnerability Reporting link (`.github/ISSUE_TEMPLATE/config.yml`, [SECURITY.md](../../SECURITY.md)).
- [x] Complete owner-approved Option 1 historical Git commit remediation (`b8d2cc4`, tag `v0.82.0` clean single-commit baseline; local pre-remediation backup archived).
- [x] Verify GitHub Private Vulnerability Reporting is enabled on `bioassembly/genesis` (confirmed live "Report a vulnerability" advisory link on `https://github.com/bioassembly/genesis/security`, [SECURITY.md](../../SECURITY.md)).
- [x] Auto-publish verified builds on pushes to `main` via `.github/workflows/validate.yml` (`needs: verify`) so live GitHub Pages (`https://bioassembly.github.io/genesis/`) stays current without manual workflow dispatch.
- [ ] Complete independent second-curator sign-off on flagged records before promoting any flagged record above `L2`.

## Rehearse the build locally

1. Validate catalog data, on-demand Markdown generation, and Python unit tests:
   ```bash
   python3 scripts/validate.py
   python3 scripts/generate_wiki.py
   python3 scripts/check_wiki.py
   python3 -m unittest discover -s tests
   ```
2. Install locked web dependencies and verify the root build (`/`):
   ```bash
   npm ci --prefix web
   node --check web/public/catalog-search.js
   python3 scripts/check_ids.py
   npm run sync --prefix web
   npm run build --prefix web
   python3 scripts/check_links.py --base /
   python3 scripts/check_release.py
   node --test tests/web.mjs
   python3 scripts/check_browser.py --skip-if-missing
   ```
   Continuous Integration (CI) runs `python3 scripts/check_browser.py --skip-if-missing` in the root verification step of `.github/workflows/validate.yml`; omit `--skip-if-missing` locally when Chrome or Chromium is installed to require headless desktop and mobile browser checks.
3. Verify the GitHub Pages project-path build (`/genesis`) and dependency audit:
   ```bash
   GENESIS_BASE_PATH=/genesis npm run sync --prefix web
   GENESIS_BASE_PATH=/genesis npm run build --prefix web
   python3 scripts/check_links.py --base /genesis
   python3 scripts/check_release.py
   node --test tests/web.mjs
   npm audit --prefix web --omit=dev --audit-level=high
   ```

## Publish to GitHub Pages

1. In GitHub repository settings for `bioassembly/genesis`, enable **Pages** with **GitHub Actions** as the build and deployment source.
2. Restrict the `github-pages` environment to the `main` branch.
3. Push to `main`: `.github/workflows/validate.yml` automatically validates and deploys to GitHub Pages once `verify` passes (manual **Validate and publish** dispatch remains available if needed).
4. Verify the live site at `https://bioassembly.github.io/genesis/` (homepage search, domain pages, element pages, `/tools` motif scan, JSON downloads, and version label).
5. Tag the release commit in git. To roll back a defective release, revert on `main` and re-dispatch the workflow. [Architecture](../architecture.md)
