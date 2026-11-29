# Pull request

## What changed

## Checks

- [ ] Commit messages follow Conventional Commits (`<type>(<scope>): <summary>`)
- [ ] `python3 scripts/validate.py`
- [ ] `python3 scripts/generate_wiki.py && python3 scripts/check_wiki.py`
- [ ] `python3 -m unittest discover -s tests`
- [ ] Website touched: `npm run sync --prefix web && npm run build --prefix web && python3 scripts/check_links.py && python3 scripts/check_release.py && node --test tests/web.mjs`

## Safety

- [ ] No wetlab protocols for refuse categories; safety-flagged records stay annotation-only.
