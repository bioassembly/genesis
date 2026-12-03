import type { APIRoute } from 'astro';
import taxonomy from '../data/taxonomy.json';
import meta from '../data/meta.json';
import { sitePath } from '../site';

export const GET: APIRoute = ({ site }) => {
  const origin = (site?.origin || 'https://bioassembly.github.io').replace(/\/$/, '');
  const m = meta as any;
  const tax = taxonomy as Record<string, { name: string; so: string; subclasses: string[] }>;
  const aiAssisted = m.byClaimAssessment?.ai_assisted || 0;
  const url = (path: string) => origin + sitePath(path);

  const domainLines = Object.keys(tax)
    .sort()
    .map((code) => {
      const info = tax[code];
      const count = m.byCat?.[code] || 0;
      const soSuffix = info.so ? `, Sequence Ontology anchor ${info.so}` : '';
      return `- [Domain ${code}: ${info.name}](${url(`category/${code}`)}): ${count} records${soSuffix}.`;
    });

  const body = [
    '# GENESIS (Bioassembly)',
    '',
    `> Versioned, fail-closed reference library and semantic verification layer for ${m.count} genomic element classes across ${m.domains} biological and synthetic-biology domains (version ${m.version}, released ${m.dateReleased}).`,
    '',
    '## Epistemic and biosecurity boundaries',
    '',
    `- Pre-1.0 reference catalog under active curation: ${m.datedCitationPresent} standard records carry dated primary literature citation checks, ${aiAssisted} carry Artificial Intelligence (AI)-assisted structured verification metadata (expert_review: "none"), ${m.needsVerification} records retain needs_verification: true, and ${m.evidenceReviewPending} remain at evidence tier L6 (evidence pending). Independent human expert peer review is not implied.`,
    `- Fail-closed biosecurity policy: ${m.safetyFlagged} safety-flagged records are strictly annotation-only across all static files, exports, JavaScript Object Notation for Linked Data (JSON-LD) consumers, and Model Context Protocol (MCP) tools. Restricted sequence fields (motif, length_range) and operational details are withheld, and flagged records are excluded from International Union of Pure and Applied Chemistry (IUPAC) motif scanning.`,
    '- Scope boundary: GENESIS curates genomic element classes, consensus motifs, and source-checked metadata. It is not a genome browser, Basic Local Alignment Search Tool (BLAST) database, or wetlab protocol manual.',
    '',
    '## Machine-readable endpoints',
    '',
    `- [Static Application Programming Interface (API) manifest](${url('data/api.json')}): Versioned index of all static data endpoints and catalog counts.`,
    `- [Full public registry](${url('data/registry.json')}): All ${m.count} public element records conforming to schema/public_record.schema.json with fail-closed redaction applied.`,
    `- [Single record JavaScript Object Notation (JSON) template](${url('data/records/GENELEM_0001.json')}): Per-record JSON file (replace GENELEM_0001 with GENELEM_xxxx for any stable identifier).`,
    `- [JSON-LD semantic context](${url('data/context.jsonld')}): JSON-LD 1.1 context mapping GENESIS public fields to Schema.org (Bioschemas BioChemEntity), Simple Knowledge Organization System (SKOS), and World Wide Web Consortium Provenance Ontology (PROV-O).`,
    `- [Taxonomy vocabulary](${url('data/taxonomy.json')}): ${m.domains} active biological and synthetic-biology domains (A to S and U), Sequence Ontology (SO) domain anchors, and subclasses.`,
    `- [Release metadata](${url('data/meta.json')}): Counts by domain, evidence tier (L1 to L6), structural record_kind, epistemic_status, verification state, and curated IUPAC motifs (${m.iupacMotifs}).`,
    `- [Domain context packs](${url('data/context_packs.json')}): Tracked curation fields per taxonomy domain.`,
    '',
    '## Reference site pages',
    '',
    `- [Catalog home](${url('')}): Search and browse all ${m.domains} domains.`,
    `- [Advanced search](${url('search')}): Filter by domain, evidence tier, and verification status.`,
    `- [Sequence tools](${url('tools')}): Client-side consensus scan against ${m.iupacMotifs} curated non-flagged IUPAC motifs.`,
    `- [Downloads and citation](${url('downloads')}): Static JSON endpoints, American Psychological Association (APA) 7th edition citation, and BibTeX.`,
    `- [Statistics](${url('stats')}): Domain coverage, evidence tiers, and curation progress.`,
    `- [About and methodology](${url('about')}): Evidence rubric (L1 to L6), verification dimensions, and safety policy.`,
    `- [Glossary](${url('glossary')}): Definitions of GENESIS terms, fields, and evidence tiers.`,
    '',
    '## Local MCP server and verification tools',
    '',
    '- Source repository: https://github.com/bioassembly/genesis (Massachusetts Institute of Technology (MIT) license, Python 3.10+ standard library only).',
    '- Local standard input/output (stdio) MCP server: `python3 scripts/mcp_server.py` implementing JavaScript Object Notation Remote Procedure Call (JSON-RPC) 2.0 (`initialize`, `tools/list`, `tools/call`, `ping`).',
    '- Safe read-only and verification MCP tools (all routed through `catalog.public_projection`): `search_elements`, `get_element`, `scan_motifs`, `verify_claim_proposal`, and `get_review_queue`.',
    '- Offline claim proposal verifier Command-Line Interface (CLI): `python3 scripts/verify_claims.py <proposal.json>`.',
    '- Risk-stratified governance review queue CLI: `python3 scripts/audit_governance.py --format json`.',
    '- Deterministic verification and calibration benchmark CLI (pre-expert-review testbed): `python3 scripts/eval_benchmark.py --export-tasks` and `python3 scripts/eval_benchmark.py --score <predictions.json>` (epistemic status, SKOS relation, citation fidelity, and fail-closed safety boundary tasks routed through `catalog.public_projection`).',
    '',
    '## Taxonomy domains',
    '',
    ...domainLines,
    '',
  ].join('\n');

  return new Response(body, {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
};
