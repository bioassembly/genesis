/** Citation helpers: parse per-record `references` strings into linkable items.
 * Rules: only link what is verifiable (PMID -> Europe PMC, JASPAR MA -> JASPAR,
 * SO -> OLS). Anything else renders as plain text. Never invent links.
 */
export interface CiteItem {
  text: string;
  pmids: string[];
  jaspar: string[];
  soTerms: string[];
  verified: boolean;
}

export function parseReferences(refs: string): CiteItem[] {
  if (!refs || ['', 'needs verification'].includes(refs.trim().toLowerCase())) return [];
  return refs
    .split(';')
    .map((s) => s.trim())
    .filter(Boolean)
    .map((text) => ({
      text,
      pmids: [...text.matchAll(/PMID:(\d+)/g)].map((m) => m[1]),
      jaspar: [...text.matchAll(/MA(\d{4})/g)].map((m) => m[1]),
      soTerms: [...text.matchAll(/SO:(\d+)/g)].map((m) => m[1]),
      verified: /\bverified \d{4}-\d{2}-\d{2}\b/.test(text),
    }));
}

export function pmidUrl(pmid: string): string {
  return `https://europepmc.org/article/MED/${pmid}`;
}

export function jasparUrl(ma: string): string {
  return `https://jaspar.elixir.no/matrix/MA${ma}/`;
}

export function soUrl(so: string): string {
  return `https://www.ebi.ac.uk/ols4/ontologies/so/classes/http%253A%252F%252Fpurl.obolibrary.org%252Fobo%252FSO_${so}`;
}

export function dfamUrl(acc: string): string {
  return `https://dfam.org/family/${acc}`;
}

export function doiUrl(doi: string): string {
  return `https://doi.org/${doi}`;
}

export function sourceUrl(id: string): string | null {
  if (/^PMID:\d+$/.test(id)) return pmidUrl(id.slice(5));
  if (/^PMCID:PMC\d+$/.test(id)) return `https://europepmc.org/article/PMC/${id.slice(6)}`;
  if (/^DOI:10\.\d{4,9}\/\S+$/.test(id)) return doiUrl(id.slice(4));
  return null;
}

export function xrefUrl(x: { db: string; id: string; verified_date?: string }): string | null {
  if (!x.verified_date) return null;
  if (x.db === 'SO' && /^SO:\d{7}$/.test(x.id)) return soUrl(x.id.slice(3));
  if (x.db === 'JASPAR' && /^MA\d{4}(?:\.\d+)?$/.test(x.id)) return jasparUrl(x.id.slice(2));
  if (x.db === 'Dfam' && /^DF\d{9}$/.test(x.id)) return dfamUrl(x.id);
  if (x.db === 'Rfam' && /^RF\d{5}$/.test(x.id)) return `https://rfam.org/family/${x.id}`;
  return null;
}

export const RECORD_KIND_LABELS: Record<string, string> = {
  sequence_motif: 'Sequence motif',
  regulatory_element: 'Regulatory element',
  functional_region: 'Functional region',
  coding_or_rna_unit: 'Coding or RNA unit',
  mobile_or_repetitive_element: 'Mobile or repetitive element',
  genomic_context: 'Genomic context',
  unclassified: 'Unclassified',
};

export const EPISTEMIC_LABELS: Record<string, string> = {
  established: 'Established',
  candidate: 'Candidate',
  disputed: 'Disputed',
  unreviewed: 'Unreviewed',
};

export const CLAIM_ASSESSMENT_LABELS: Record<string, string> = {
  unassessed: 'Not yet assessed',
  ai_assisted: 'AI-assisted curation (human review pending)',
  curator_reviewed: 'Human curator reviewed',
};

export const SOURCE_ACCESS_LABELS: Record<string, string> = {
  none: 'None',
  metadata_only: 'Bibliographic metadata only',
  abstract_only: 'Abstracts inspected',
  full_text_and_abstract: 'Full text and abstracts inspected',
  full_text: 'Full text inspected',
};

export const EXPERT_REVIEW_LABELS: Record<string, string> = {
  none: 'None (no independent expert review)',
  pending: 'Pending independent expert review',
  reviewed: 'Independently expert reviewed',
};

export const SOURCE_KIND_LABELS: Record<string, string> = {
  primary_research: 'Primary research',
  review: 'Review',
  specification: 'Specification',
  database_record: 'Database record',
};

export const SOURCE_ROLE_LABELS: Record<string, string> = {
  supports_definition: 'Supports definition',
  supports_motif: 'Supports motif',
  supports_mechanism: 'Supports mechanism',
  supports_evidence_tier: 'Supports evidence tier',
  supports_dispute: 'Documents dispute or caveat',
  background_context: 'Background context',
};

export const XREF_RELATION_LABELS: Record<string, string> = {
  exact: 'Exact match',
  broad: 'Broad (external term is broader)',
  narrow: 'Narrow (external term is narrower)',
  related: 'Related',
};

export const EVIDENCE_TIER_LABELS: Record<string, string> = {
  L1: 'Multiple experimental systems',
  L2: 'Experimental support (at least one system)',
  L3: 'Computational and conservation support',
  L4: 'Single computational signal',
  L5: 'Hypothetical or disputed',
  L6: 'Evidence tier pending review',
};

export interface DatabaseLinkItem {
  text: string;
  href: string | null;
}

/** Split semicolon-delimited database mappings and link only verified JASPAR or Dfam accessions. */
export function parseDatabaseLinks(value: string): DatabaseLinkItem[] {
  return String(value || '')
    .split(';')
    .map((s) => s.trim())
    .filter(Boolean)
    .map((text) => {
      const verified = /\bverified \d{4}-\d{2}-\d{2}\b/.test(text);
      const jaspar = verified ? text.match(/\bJASPAR:MA(\d{4}(?:\.\d+)?)\b/) : null;
      if (jaspar) return { text, href: jasparUrl(jaspar[1]) };
      const dfam = verified ? text.match(/\bDfam:(DF\d{9})\b/) : null;
      if (dfam) return { text, href: dfamUrl(dfam[1]) };
      return { text, href: null };
    });
}

/** Render IUPAC motif with per-base boxes; returns null when motif is free text. */
const IUPAC = new Set('ACGTRYSWKMBDHVNU'.split(''));
const RC: Record<string, string> = {
  A: 'T', T: 'A', C: 'G', G: 'C', R: 'Y', Y: 'R', S: 'S', W: 'W',
  K: 'M', M: 'K', B: 'V', V: 'B', D: 'H', H: 'D', N: 'N', U: 'A',
};

export function motifKind(motif: string): 'iupac' | 'text' | 'none' {
  const m = (motif || '').trim();
  if (!m) return 'none';
  const core = m;
  if (core.length >= 4 && core.length <= 40 && [...core.toUpperCase()].every((c) => IUPAC.has(c))) {
    return 'iupac';
  }
  return 'text';
}

export function motifBases(motif: string): string[] {
  return motif.replace(/[^A-Za-z]/g, '').toUpperCase().split('');
}

export function reverseComplement(motif: string): string {
  return motifBases(motif).map((b) => RC[b] ?? b).reverse().join('');
}

export function catalogCitation(version: string, year: string): string {
  return `Bioassembly, & GENESIS contributors. (${year}). GENESIS: Genomic element reference catalog (Version ${version}) [Data set]. GitHub. https://github.com/bioassembly/genesis`;
}

export function catalogBibtex(version: string, year: string): string {
  return [
    `@misc{bioassembly_genesis_${year},`,
    `  author       = {{Bioassembly} and {GENESIS contributors}},`,
    `  title        = {{GENESIS}: Genomic element reference catalog},`,
    `  year         = {${year}},`,
    `  version      = {${version}},`,
    `  howpublished = {GitHub},`,
    `  url          = {https://github.com/bioassembly/genesis},`,
    `  note         = {Version ${version} [Data set]}`,
    `}`,
  ].join('\n');
}
