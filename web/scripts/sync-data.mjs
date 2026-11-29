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

function project(record) {
  const flags = Array.isArray(record.safety_flags) ? [...record.safety_flags] : [];
  const refs = record.references || '';
  const entry = {
    id: record.id,
    name: record.name,
    category: record.category,
    subcategory: record.subcategory || '',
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
    databases: { ...(record.databases || {}) },
    ontology_terms: [...(record.ontology_terms || [])],
    natural_vs_synthetic: record.natural_vs_synthetic,
    confidence: record.confidence,
    experimental_evidence: [...(record.experimental_evidence || [])],
    safety_flags: flags,
    references: refs,
    notes: record.notes || '',
    revisions: [...(record.revisions || [])],
    research_gaps: [...(record.research_gaps || [])],
    needs_verification: Boolean(record.needs_verification),
    evidence_review_pending: record.confidence === 'L6',
    dated_citation_present: /\bverified \d{4}-\d{2}-\d{2}\b/.test(refs),
  };
  if (flags.length > 0) {
    Object.assign(entry, {
      definition: 'This record is available for classification and evidence annotation.',
      biological_role: '',
      mechanism: '',
      molecular_interactions: [],
      motif: '',
      length_range: '',
      species_domain_applicability: [],
      organism_examples: [],
      databases: {},
      ontology_terms: [],
      synonyms: [],
      abbreviations: [],
      references: '',
      notes: '',
      revisions: [],
      research_gaps: [],
      dated_citation_present: false,
    });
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
