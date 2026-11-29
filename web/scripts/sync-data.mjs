import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { base } from './site-config.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const out = path.join(root, 'web/src/data');
const pub = path.join(root, 'web/public/data');

const read = (name) => JSON.parse(fs.readFileSync(path.join(root, name), 'utf8'));
const write = (folder, name, value) => fs.writeFileSync(path.join(folder, name), JSON.stringify(value) + '\n');

const citationText = fs.readFileSync(path.join(root, 'CITATION.cff'), 'utf8');
const versionMatch = citationText.match(/^version:\s*(\S+)\s*$/m);
if (!versionMatch) throw new Error('Missing version in CITATION.cff');
const version = versionMatch[1];
const dateMatch = citationText.match(/^date-released:\s*(\d{4}-\d{2}-\d{2})\s*$/m);
if (!dateMatch) throw new Error('Missing date-released in CITATION.cff');
const dateReleased = dateMatch[1];
const releaseYear = dateReleased.slice(0, 4);

const source = read('data/elements.json');
const publicPolicy = read('schema/public_policy.json');
const FLAGGED_PRESERVED = publicPolicy.public_fields.flagged_preserved;
const FLAGGED_REDACTED_DEFAULTS = publicPolicy.public_fields.flagged_redacted_defaults;
const LITERATURE_SOURCE_KINDS = new Set(['primary_research', 'review', 'specification']);
const LEGACY_VERIFIED_RE = /\bverified \d{4}-\d{2}-\d{2}\b/;
const LEGACY_BIB_RE = /\b(?:PMID:\d+|PMCID:PMC\d+|(?:DOI:)?10\.\d{4,9}\/\S+)\b/;

const taxonomyDoc = read('data/taxonomy.json');
const domains = Object.fromEntries(
  Object.entries(taxonomyDoc.domains || {}).sort(([a], [b]) => a.localeCompare(b)).map(([letter, d]) => [
    letter,
    { name: d.name, so: d.so || '', subclasses: d.subclasses },
  ])
);
if (Object.keys(domains).length !== 20 || Object.values(domains).some((d) => !d.subclasses?.length)) {
  throw new Error('data/taxonomy.json must declare 20 active domains with subclasses');
}

const contextPacks = read('data/context_packs.json');
const prefix = base === '/' ? '' : base;
const at = (name) => prefix + '/data/' + name;

function normalizeSources(raw) {
  return (raw || []).map((item) => ({
    id: item.id,
    kind: item.kind,
    citation: item.citation,
    role: item.role,
    metadata_checked: item.metadata_checked || '',
    checked_against: item.checked_against || '',
  }));
}

function normalizeXrefs(raw) {
  return (raw || []).map((item) => ({
    db: item.db,
    id: item.id,
    label: item.label,
    relation: item.relation,
    verified_date: item.verified_date || '',
    checked_against: item.checked_against || '',
  }));
}

function normalizeVerification(raw) {
  const baseVerif = structuredClone(FLAGGED_REDACTED_DEFAULTS.verification);
  if (!raw) return baseVerif;
  for (const key of Object.keys(baseVerif)) {
    if (key in raw) {
      const val = raw[key];
      baseVerif[key] = Array.isArray(val) ? [...val] : val;
    }
  }
  return baseVerif;
}

function deriveLegacyReferences(sources) {
  return sources.map((src) => {
    const sid = src.id;
    const cit = src.citation;
    const checked = src.metadata_checked || '';
    if (sid === 'unindexed') return checked ? `${cit} (verified ${checked})` : cit;
    if (checked) return `${cit}, ${sid} (verified ${checked})`;
    return `${cit}, ${sid}`;
  }).join('; ');
}

function deriveLegacyOntologyTerms(xrefs) {
  return xrefs.filter((x) => x.db === 'SO').map((x) => x.id);
}

function deriveLegacyDatabases(xrefs) {
  const parts = [];
  for (const x of xrefs) {
    if (x.db === 'SO') continue;
    const meta = [x.label, x.relation];
    if (x.verified_date) meta.push(`verified ${x.verified_date}`);
    parts.push(`${x.db}:${x.id} (${meta.join(', ')})`);
  }
  return parts.length ? { mappings: parts.join('; ') } : {};
}

function legacyDatedCitation(refs) {
  for (const segment of String(refs || '').split(';')) {
    const seg = segment.trim();
    if (LEGACY_VERIFIED_RE.test(seg) && LEGACY_BIB_RE.test(seg)) return true;
  }
  return false;
}

function hasVerifiedLiteratureSource(sources) {
  return sources.some((src) =>
    LITERATURE_SOURCE_KINDS.has(src.kind) && Boolean(src.metadata_checked) && Boolean(src.checked_against)
  );
}

function project(record) {
  const flags = Array.isArray(record.safety_flags) ? [...record.safety_flags] : [];
  const hasSources = Object.prototype.hasOwnProperty.call(record, 'sources');
  const hasXrefs = Object.prototype.hasOwnProperty.call(record, 'xrefs');
  const sources = normalizeSources(record.sources);
  const xrefs = normalizeXrefs(record.xrefs);
  const verification = normalizeVerification(record.verification);
  const refs = hasSources ? deriveLegacyReferences(sources) : (record.references || '');
  const ontology_terms = hasXrefs ? deriveLegacyOntologyTerms(xrefs) : [...(record.ontology_terms || [])];
  const databases = hasXrefs ? deriveLegacyDatabases(xrefs) : { ...(record.databases || {}) };
  const dated = hasSources ? hasVerifiedLiteratureSource(sources) : legacyDatedCitation(refs);

  const entry = {
    id: record.id,
    name: record.name,
    category: record.category,
    subcategory: record.subcategory || '',
    record_kind: record.record_kind || 'unclassified',
    epistemic_status: record.epistemic_status || 'unreviewed',
    synonyms: [...(record.synonyms || [])],
    abbreviations: [...(record.abbreviations || [])],
    definition: record.definition,
    biological_role: record.biological_role || '',
    mechanism: record.mechanism || '',
    molecular_interactions: [...(record.molecular_interactions || [])],
    motif: record.motif || '',
    length_range: record.length_range || '',
    species_domain_applicability: [...(record.species_domain_applicability || [])],
    organism_examples: [...(record.organism_examples || [])],
    databases,
    ontology_terms,
    natural_vs_synthetic: record.natural_vs_synthetic,
    confidence: record.confidence,
    experimental_evidence: [...(record.experimental_evidence || [])],
    safety_flags: flags,
    references: refs,
    notes: record.notes || '',
    sources,
    xrefs,
    verification,
    revisions: [...(record.revisions || [])],
    research_gaps: [...(record.research_gaps || [])],
    needs_verification: Boolean(record.needs_verification),
    evidence_review_pending: record.confidence === 'L6',
    dated_citation_present: dated,
  };
  if (flags.length > 0) {
    const redacted = {};
    for (const key of FLAGGED_PRESERVED) {
      redacted[key] = structuredClone(entry[key]);
    }
    for (const [key, defaultVal] of Object.entries(FLAGGED_REDACTED_DEFAULTS)) {
      redacted[key] = structuredClone(defaultVal);
    }
    return redacted;
  }
  return entry;
}

const records = source.elements.map(project);
const meta = {
  count: records.length,
  domains: Object.keys(domains).length,
  byCat: {},
  byConf: {},
  byEv: {},
  byKind: {},
  byEpistemic: {},
  byClaimAssessment: {},
  byCitationMetadata: {},
  needsVerification: 0,
  evidenceReviewPending: 0,
  datedCitationPresent: 0,
  safetyFlagged: 0,
  iupacMotifs: 0,
  version,
  dateReleased,
  releaseYear,
  base,
};

for (const e of records) {
  meta.byCat[e.category] = (meta.byCat[e.category] || 0) + 1;
  meta.byConf[e.confidence] = (meta.byConf[e.confidence] || 0) + 1;
  meta.byKind[e.record_kind] = (meta.byKind[e.record_kind] || 0) + 1;
  meta.byEpistemic[e.epistemic_status] = (meta.byEpistemic[e.epistemic_status] || 0) + 1;
  meta.byClaimAssessment[e.verification.claim_assessment] = (meta.byClaimAssessment[e.verification.claim_assessment] || 0) + 1;
  meta.byCitationMetadata[e.verification.citation_metadata] = (meta.byCitationMetadata[e.verification.citation_metadata] || 0) + 1;
  for (const tag of new Set(e.experimental_evidence)) meta.byEv[tag] = (meta.byEv[tag] || 0) + 1;
  if (e.needs_verification) meta.needsVerification++;
  if (e.evidence_review_pending) meta.evidenceReviewPending++;
  if (e.dated_citation_present) meta.datedCitationPresent++;
  if (e.safety_flags.length) meta.safetyFlagged++;
  if (!e.safety_flags.length && /^[ACGTURYSWKMBDHVN]{4,40}$/i.test((e.motif || '').trim())) {
    meta.iupacMotifs++;
  }
}
meta.topEvidence = Object.entries(meta.byEv)
  .sort((a, b) => b[1] - a[1])
  .slice(0, 12)
  .map(([tag, n]) => ({ tag, n }));

fs.mkdirSync(out, { recursive: true });
fs.mkdirSync(pub, { recursive: true });
const siteData = {
  'taxonomy.json': domains,
  'context_packs.json': contextPacks,
  'meta.json': meta,
  'registry.json': records,
};
for (const [file, value] of Object.entries(siteData)) {
  write(out, file, value);
  write(pub, file, value);
}

const recordDir = path.join(pub, 'records');
fs.mkdirSync(recordDir, { recursive: true });
const wanted = new Set();
for (const entry of records) {
  const file = entry.id.replace(':', '_') + '.json';
  if (!/^GENELEM_[0-9]{4}\.json$/.test(file) || wanted.has(file)) {
    throw new Error('Invalid or duplicate record identifier: ' + entry.id);
  }
  wanted.add(file);
  write(recordDir, file, entry);
}
for (const file of fs.readdirSync(recordDir)) {
  if (file.endsWith('.json') && !wanted.has(file)) fs.unlinkSync(path.join(recordDir, file));
}

const endpoints = [
  { path: at('registry.json'), description: 'Search index for all records in this release.' },
  { path: at('records/GENELEM_xxxx.json'), description: 'One released record. Replace xxxx with the four-digit record number.' },
  { path: at('taxonomy.json'), description: 'Classification domains and subclass vocabulary.' },
  { path: at('context_packs.json'), description: 'Fields used by the category coverage tables.' },
  { path: at('meta.json'), description: 'Release counts and evidence metadata.' },
  { path: at('api.json'), description: 'This data index.' },
];
write(pub, 'api.json', {
  name: 'GENESIS static data',
  version: meta.version,
  counts: { records: meta.count, domains: meta.domains },
  endpoints,
});
console.log(`Synced ${meta.count} records and ${meta.domains} domains at ${base}`);
