# Machine-readable exports

Source of truth: `data/elements.json`, validated against `schema/element.schema.json`. All exports apply the public redaction boundary in `scripts/catalog.py` so safety-flagged records stay annotation-only.

| Format | Command | Notes |
|---|---|---|
| CSV | `python3 scripts/export.py --format csv --out /tmp/genesis-elements.csv` | Lossless flat table preserving the original 11 columns (`id`, `name`, `category`, `subcategory`, `confidence`, `motif`, `length_range`, `natural_vs_synthetic`, `needs_verification`, `safety_flags`, `definition`) followed by `biological_role`, `mechanism`, `ontology_terms`, `databases`, `references`, and `dated_citation_present` |
| JSON | `python3 scripts/export.py --format json --out /tmp/genesis-elements.json` | Versioned published projection (`version`, `date_released`, `count`) matching `schema/public_record.schema.json` |
| Markdown (per record) | `python3 scripts/export.py --format md --out /tmp/genesis-md/` | One untruncated Markdown table page per element identifier |
| SQLite | `python3 scripts/export.py --format sqlite --out /tmp/genesis-elements.sqlite` | Deterministic rebuild of `elements`, `evidence`, and `ontology_terms` tables |
| Markdown wiki (by taxonomy) | `python3 scripts/generate_wiki.py` | Generates per-domain and per-subclass Markdown pages into git-ignored `docs/wiki/` using the identical public safety projection |

## Minimal valid source record

See [examples/element_minimal.json](../examples/element_minimal.json):

```json
{
  "id": "GENELEM:0001",
  "name": "TATA box example",
  "category": "C",
  "subcategory": "TATA_box",
  "definition": "AT-rich core promoter element bound by TATA-box binding protein (TBP) ~25-30 bp upstream of transcription start site (TSS).",
  "confidence": "L6",
  "natural_vs_synthetic": "natural",
  "needs_verification": true,
  "motif": "TATAWAAR",
  "experimental_evidence": []
}
```
