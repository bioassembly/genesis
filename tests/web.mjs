import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const site = new URL('../dist-web/', import.meta.url);
const meta = JSON.parse(readFileSync(new URL('data/meta.json', site)));
const root = meta.base.replace(/\/$/, '') + '/';
const sharedHelper = readFileSync(new URL('catalog-search.js', site), 'utf8');

function page(path, scriptMarker, deps = {}) {
  const { search = '?q=fixture', ...envDeps } = deps;
  const html = readFileSync(new URL(path, site), 'utf8');
  const htmlTag = html.match(/<html\b[^>]*>/)[0];
  const declaredRoot = htmlTag.match(/\bdata-site-root="([^"]*)"/)?.[1];
  assert.equal(declaredRoot, root);
  const script = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)]
    .map(match => match[1]).find(source => source.includes(scriptMarker));
  assert.ok(script, 'shipped page script exists');
  const nodes = new Map([...html.matchAll(/\sid="([^"]+)"/g)].map(match => [match[1], {
    handlers: new Map(), value: '', textContent: '', checked: false, hidden: false, style: {},
    addEventListener(event, fn) { this.handlers.set(event, fn); },
  }]));
  const rows = { innerHTML: '' };
  const location = new URL('https://example.invalid' + root + 'search/' + search);
  const win = { location };
  const ctx = vm.createContext({
    URL, URLSearchParams,
    window: win,
    history: { replaceState(_, __, url) { location.href = url; } },
    document: {
      documentElement: { dataset: { siteRoot: declaredRoot } },
      getElementById: id => nodes.get(id) || null,
      querySelector: selector => ['#s-els tbody', '#results tbody'].includes(selector)
        ? rows : { textContent: 'GENESIS citation' },
      querySelectorAll: () => [],
    },
    ...envDeps,
  });
  vm.runInContext(sharedHelper, ctx);
  vm.runInContext(script, ctx);
  return { nodes, rows, location };
}

test('catalog home finds records by their identifier', async () => {
  const fixture = { id: 'GENELEM:0001', name: 'Fixture element', category: 'C', confidence: 'L6', motif: 'TATAWAAR' };
  const { nodes, rows } = page('index.html', "getElementById('f-q')", {
    fetch: async () => ({ ok: true, json: async () => [fixture] }),
  });
  await new Promise(setImmediate);
  const query = nodes.get('f-q');
  query.value = 'genElem:0001';
  query.handlers.get('input')();
  assert.equal(query.handlers.has('change'), false);
  assert.match(rows.innerHTML, /Fixture element/);
  assert.match(rows.innerHTML, /TATAWAAR/);
  assert.match(nodes.get('result-count').textContent, /1 to 1 of 1/);
});

test('advanced search uses the served path, updates the result link and preserves facets', async () => {
  const requests = [];
  const fixture = {
    id: 'GENELEM:0001', name: 'Fixture catalog record', category: 'C', confidence: 'L6',
    definition: 'Fixture annotation', references: '', needs_verification: true,
  };
  const { nodes, rows, location } = page('search/index.html', "getElementById('s-q')", {
    fetch: async (url) => {
      requests.push(url);
      return { ok: true, json: async () => [fixture] };
    },
  });
  await new Promise(setImmediate);
  assert.ok(requests.includes(root + 'data/registry.json'));
  assert.match(rows.innerHTML, /Fixture catalog record/);
  assert.ok(rows.innerHTML.includes(root + 'element/GENELEM_0001'));
  assert.equal(nodes.get('s-q').handlers.has('change'), false);
  nodes.get('s-cat').value = 'A';
  nodes.get('s-cat').handlers.get('change')();
  assert.equal(location.searchParams.get('cat'), 'A');
  assert.equal(rows.innerHTML, '');
});

test('failed search displays a useful fallback and keeps form submission available', async () => {
  const { nodes } = page('search/index.html', "getElementById('s-q')", {
    fetch: async () => ({ ok: false }),
  });
  await new Promise(setImmediate);
  assert.match(nodes.get('s-count').textContent, /Search is unavailable/);
  nodes.get('s-form').handlers.get('submit')({ preventDefault: () => assert.fail('Form should remain available') });
});

test('a rejected clipboard request shows manual copy instructions', async () => {
  const { nodes } = page('downloads/index.html', "getElementById('dl-copy')", {
    navigator: { clipboard: { writeText: async () => { throw new Error('denied'); } } },
  });
  await nodes.get('dl-copy').handlers.get('click')();
  assert.match(nodes.get('dl-copy-status').textContent, /Select the citation text/);
});

test('sequence tools page displays the curated IUPAC motif count', () => {
  const html = readFileSync(new URL('tools/index.html', site), 'utf8');
  assert.ok(meta.iupacMotifs > 0);
  assert.ok(html.includes(`${meta.iupacMotifs} curated IUPAC motifs`));
});

test('about and downloads pages include standard APA and BibTeX citations for the current version', () => {
  for (const route of ['about/index.html', 'downloads/index.html']) {
    const html = readFileSync(new URL(route, site), 'utf8');
    assert.ok(html.includes(`Bioassembly, &amp; GENESIS contributors. (${meta.releaseYear}).`));
    assert.ok(html.includes(`(Version ${meta.version}) [Data set]`));
    assert.ok(html.includes(`@misc{bioassembly_genesis_${meta.releaseYear}`));
    assert.ok(html.includes('author       = {{Bioassembly} and {GENESIS contributors}}'));
    assert.ok(html.includes(`version      = {${meta.version}}`));
    assert.ok(html.includes('https://github.com/bioassembly/genesis'));
  }
});

test('relevance search ranks exact name and SO matches above description matches', async () => {
  const fixtures = [
    { id: 'GENELEM:0001', name: 'Other element', category: 'C', confidence: 'L2', definition: 'Mentioned alongside Kozak scanning.', ontology_terms: [] },
    { id: 'GENELEM:0028', name: 'Kozak sequence', category: 'E', confidence: 'L1', definition: 'Translation initiation consensus.', ontology_terms: ['SO:0001647'] },
  ];
  const { nodes, rows } = page('search/index.html', "getElementById('s-q')", {
    fetch: async () => ({ ok: true, json: async () => fixtures }),
  });
  await new Promise(setImmediate);
  nodes.get('s-q').value = 'Kozak';
  nodes.get('s-sort').value = 'relevance';
  nodes.get('s-q').handlers.get('input')();
  assert.ok(rows.innerHTML.indexOf('GENELEM:0028') < rows.innerHTML.indexOf('GENELEM:0001'));
});

test('element pages show plain-English tier labels, structured verification, and verified links', () => {
  const tata = readFileSync(new URL('element/GENELEM_0001/index.html', site), 'utf8');
  assert.ok(tata.includes('Multiple experimental systems'));
  assert.ok(tata.includes('https://jaspar.elixir.no/matrix/MA0108.3/'));
  assert.ok(tata.includes('Verification and review status'));
  assert.ok(tata.includes('AI-assisted curation (human review pending)'));
  assert.ok(tata.includes('None (no independent expert review)'));
  assert.ok(tata.includes('Limitations and biological context'));
  assert.ok(tata.includes('Sequence motif'));
  const alu = readFileSync(new URL('element/GENELEM_0064/index.html', site), 'utf8');
  assert.ok(alu.includes('https://dfam.org/family/DF000000002'));
  assert.ok(alu.includes('SO:0000206'));
  assert.ok(alu.includes('Narrow (external term is narrower)'));
  assert.ok(alu.includes('Broad (external term is broader)'));
  const j23119 = readFileSync(new URL('element/GENELEM_0111/index.html', site), 'utf8');
  assert.ok(j23119.includes('BBa_J23119'));
  assert.ok(j23119.includes('unverified'));
  const g4 = readFileSync(new URL('element/GENELEM_0385/index.html', site), 'utf8');
  assert.ok(g4.includes('Disputed'));
  assert.ok(g4.includes('Documents dispute or caveat'));
});

test('SEO metadata, hyperlinked breadcrumbs, motif labels, and sitemap.xml are built', () => {
  const home = readFileSync(new URL('index.html', site), 'utf8');
  assert.ok(home.includes('<link rel="canonical"'));
  assert.ok(home.includes('property="og:site_name" content="GENESIS (Bioassembly)"'));
  assert.ok(home.indexOf('id="search"') < home.indexOf('Browse by category'));
  assert.ok(home.includes('class="inline"><input id="f-nv"'));
  const kozak = readFileSync(new URL('element/GENELEM_0028/index.html', site), 'utf8');
  assert.ok(kozak.includes(`href="${root}category/E"`));
  assert.ok(kozak.includes('IUPAC motif'));
  assert.ok(kozak.includes('Motif length'));
  assert.ok(kozak.includes('Typical element length'));
  assert.ok(kozak.includes('<b>Biological role:</b>'));
  assert.ok(kozak.includes('class="cite-box-head"'));
  const sitemap = readFileSync(new URL('sitemap.xml', site), 'utf8');
  assert.ok(sitemap.includes('<urlset'));
  assert.ok(sitemap.includes('element/GENELEM_0001'));
  assert.ok(sitemap.includes(`<lastmod>${meta.dateReleased}</lastmod>`));
});

test('llms.txt agent discovery file is built with live counts, endpoints, MCP tools, and clean typography', () => {
  const llms = readFileSync(new URL('llms.txt', site), 'utf8');
  assert.ok(llms.startsWith('# GENESIS (Bioassembly)'));
  assert.ok(llms.includes(`version ${meta.version}`));
  assert.ok(llms.includes(`${meta.count} genomic element classes`));
  assert.ok(llms.includes(`${meta.safetyFlagged} safety-flagged records`));
  assert.ok(llms.includes(`${root}data/api.json`));
  assert.ok(llms.includes(`${root}data/registry.json`));
  assert.ok(llms.includes(`${root}data/context.jsonld`));
  assert.ok(llms.includes(`${root}data/taxonomy.json`));
  assert.ok(llms.includes('scripts/mcp_server.py'));
  assert.ok(llms.includes('scripts/eval_benchmark.py'));
  for (const tool of [
    'search_elements',
    'get_element',
    'scan_motifs',
    'verify_claim_proposal',
    'get_review_queue',
  ]) {
    assert.ok(llms.includes(tool), `llms.txt should document MCP tool ${tool}`);
  }
  assert.equal(llms.includes('\u2014'), false, 'llms.txt must not contain em dashes');
  assert.equal(llms.includes(' \u00b7 '), false, 'llms.txt must not contain middot separators');
});

test('data/context.jsonld maps all public record fields to Schema.org, SKOS, and PROV-O', () => {
  const contextDoc = JSON.parse(readFileSync(new URL('data/context.jsonld', site), 'utf8'));
  const publicSchema = JSON.parse(
    readFileSync(new URL('../schema/public_record.schema.json', import.meta.url), 'utf8')
  );
  const apiManifest = JSON.parse(readFileSync(new URL('data/api.json', site), 'utf8'));
  const ctx = contextDoc['@context'];

  assert.equal(contextDoc['schema:version'], meta.version);
  assert.equal(contextDoc['schema:dateModified'], meta.dateReleased);
  assert.equal(ctx['@version'], 1.1);
  assert.equal(ctx.schema, 'https://schema.org/');
  assert.equal(ctx.skos, 'http://www.w3.org/2004/02/skos/core#');
  assert.equal(ctx.prov, 'http://www.w3.org/ns/prov#');
  assert.equal(ctx.GenomicElement, 'schema:BioChemEntity');
  assert.equal(ctx.sources['@id'], 'prov:hadPrimarySource');
  assert.equal(ctx.verification['@id'], 'prov:wasGeneratedBy');
  assert.equal(ctx.revisions['@id'], 'prov:wasRevisionOf');
  assert.equal(ctx.xrefs['@context'].exact, 'skos:exactMatch');
  assert.equal(ctx.xrefs['@context'].broad, 'skos:broadMatch');
  assert.equal(ctx.xrefs['@context'].narrow, 'skos:narrowMatch');
  assert.equal(ctx.xrefs['@context'].related, 'skos:relatedMatch');

  for (const prop of Object.keys(publicSchema.properties)) {
    assert.ok(Object.prototype.hasOwnProperty.call(ctx, prop), `context.jsonld missing ${prop}`);
  }
  assert.ok(
    apiManifest.endpoints.some((entry) => entry.path === `${root}data/context.jsonld`),
    'api.json should publish data/context.jsonld endpoint'
  );
});

test('advanced search filters by record_kind, epistemic_status, and verification with URL sync and empty state', async () => {
  const fixtures = [
    {
      id: 'GENELEM:0001', name: 'TATA box', category: 'C', confidence: 'L1',
      record_kind: 'sequence_motif', epistemic_status: 'established',
      definition: 'Core promoter motif.', motif: 'TATAWAAR',
      dated_citation_present: true, needs_verification: true,
      verification: {
        claim_assessment: 'ai_assisted', citation_metadata: 'verified',
        xref_mapping: 'verified', expert_review: 'none',
      },
      xrefs: [{ db: 'JASPAR', id: 'MA0108.3', label: 'TBP', relation: 'related' }],
    },
    {
      id: 'GENELEM:0385', name: 'G-quadruplex', category: 'O', confidence: 'L5',
      record_kind: 'sequence_motif', epistemic_status: 'disputed',
      definition: 'Secondary structure with disputed in-vivo necessity.', motif: '',
      dated_citation_present: true, needs_verification: true,
      verification: {
        claim_assessment: 'ai_assisted', citation_metadata: 'verified',
        xref_mapping: 'not_applicable', expert_review: 'none',
      },
      xrefs: [],
    },
    {
      id: 'GENELEM:0064', name: 'Alu element', category: 'J', confidence: 'L2',
      record_kind: 'mobile_or_repetitive_element', epistemic_status: 'established',
      definition: 'Primate SINE retrotransposon.', motif: '',
      dated_citation_present: true, needs_verification: true,
      verification: {
        claim_assessment: 'ai_assisted', citation_metadata: 'verified',
        xref_mapping: 'verified', expert_review: 'none',
      },
      xrefs: [{ db: 'Dfam', id: 'DF000000002', label: 'AluY', relation: 'narrow' }],
    },
    {
      id: 'GENELEM:0400', name: 'Legacy unreviewed locus', category: 'U', confidence: 'L6',
      record_kind: 'unclassified', epistemic_status: 'unreviewed',
      definition: 'Pending annotation.', motif: '',
      dated_citation_present: false, needs_verification: true,
      verification: {
        claim_assessment: 'unassessed', citation_metadata: 'unchecked',
        xref_mapping: 'unchecked', expert_review: 'none',
      },
      xrefs: [],
    },
  ];
  const { nodes, rows, location } = page('search/index.html', "getElementById('s-q')", {
    search: '',
    fetch: async () => ({ ok: true, json: async () => fixtures }),
  });
  await new Promise(setImmediate);

  // Filter by record_kind
  nodes.get('s-kind').value = 'mobile_or_repetitive_element';
  nodes.get('s-kind').handlers.get('change')();
  assert.equal(location.searchParams.get('kind'), 'mobile_or_repetitive_element');
  assert.match(rows.innerHTML, /GENELEM:0064/);
  assert.doesNotMatch(rows.innerHTML, /GENELEM:0001/);
  assert.equal(nodes.get('s-empty').hidden, true);

  // Combine with epistemic_status -> empty state shown cleanly
  nodes.get('s-epistemic').value = 'disputed';
  nodes.get('s-epistemic').handlers.get('change')();
  assert.equal(location.searchParams.get('epistemic'), 'disputed');
  assert.equal(rows.innerHTML, '');
  assert.equal(nodes.get('s-empty').hidden, false);
  assert.equal(nodes.get('s-empty').style.display, '');
  assert.match(nodes.get('s-empty-msg').textContent, /No records match the current filters/);

  // Switch record_kind to sequence_motif -> matches GENELEM:0385 only
  nodes.get('s-kind').value = 'sequence_motif';
  nodes.get('s-kind').handlers.get('change')();
  assert.match(rows.innerHTML, /GENELEM:0385/);
  assert.doesNotMatch(rows.innerHTML, /GENELEM:0001/);
  assert.equal(nodes.get('s-empty').hidden, true);

  // Reset all filters via button -> restores full list and clears URL params
  nodes.get('s-reset').handlers.get('click')();
  assert.equal(nodes.get('s-kind').value, '');
  assert.equal(nodes.get('s-epistemic').value, '');
  assert.equal(nodes.get('s-verif').value, '');
  assert.equal(location.searchParams.toString(), '');
  assert.match(rows.innerHTML, /GENELEM:0001/);
  assert.match(rows.innerHTML, /GENELEM:0400/);

  // Filter by verification statuses
  nodes.get('s-verif').value = 'xref_verified';
  nodes.get('s-verif').handlers.get('change')();
  assert.equal(location.searchParams.get('verif'), 'xref_verified');
  assert.match(rows.innerHTML, /GENELEM:0001/);
  assert.match(rows.innerHTML, /GENELEM:0064/);
  assert.doesNotMatch(rows.innerHTML, /GENELEM:0385/);
  assert.doesNotMatch(rows.innerHTML, /GENELEM:0400/);

  nodes.get('s-verif').value = 'unassessed';
  nodes.get('s-verif').handlers.get('change')();
  assert.match(rows.innerHTML, /GENELEM:0400/);
  assert.doesNotMatch(rows.innerHTML, /GENELEM:0001/);

  nodes.get('s-verif').value = 'expert_reviewed';
  nodes.get('s-verif').handlers.get('change')();
  assert.equal(location.searchParams.get('verif'), 'expert_reviewed');
  assert.equal(rows.innerHTML, '');
  assert.equal(nodes.get('s-empty').hidden, false);
  assert.match(nodes.get('s-empty-msg').textContent, /independent expert review/);
});

test('advanced search hydrates record_kind, epistemic_status, and verification facets from URL parameters', async () => {
  const fixtures = [
    {
      id: 'GENELEM:0001', name: 'TATA box', category: 'C', confidence: 'L1',
      record_kind: 'sequence_motif', epistemic_status: 'established',
      definition: 'Core promoter motif.', dated_citation_present: true,
      verification: { claim_assessment: 'ai_assisted', citation_metadata: 'verified', xref_mapping: 'verified', expert_review: 'none' },
      xrefs: [],
    },
    {
      id: 'GENELEM:0385', name: 'G-quadruplex', category: 'O', confidence: 'L5',
      record_kind: 'sequence_motif', epistemic_status: 'disputed',
      definition: 'Disputed structure.', dated_citation_present: true,
      verification: { claim_assessment: 'ai_assisted', citation_metadata: 'verified', xref_mapping: 'not_applicable', expert_review: 'none' },
      xrefs: [],
    },
  ];
  const { nodes, rows, location } = page('search/index.html', "getElementById('s-q')", {
    search: '?kind=sequence_motif&epistemic=established&verif=citation_verified',
    fetch: async () => ({ ok: true, json: async () => fixtures }),
  });
  await new Promise(setImmediate);

  assert.equal(nodes.get('s-kind').value, 'sequence_motif');
  assert.equal(nodes.get('s-epistemic').value, 'established');
  assert.equal(nodes.get('s-verif').value, 'citation_verified');
  assert.match(rows.innerHTML, /GENELEM:0001/);
  assert.doesNotMatch(rows.innerHTML, /GENELEM:0385/);
  assert.equal(location.searchParams.get('kind'), 'sequence_motif');
  assert.equal(location.searchParams.get('epistemic'), 'established');
  assert.equal(location.searchParams.get('verif'), 'citation_verified');
});

test('search indexes xrefs (JASPAR and Dfam IDs, CURIEs, labels), record_kind, and epistemic_status with relevance ranking', async () => {
  const liveRegistry = JSON.parse(readFileSync(new URL('data/registry.json', site), 'utf8'));
  const { nodes, rows } = page('search/index.html', "getElementById('s-q')", {
    search: '',
    fetch: async () => ({ ok: true, json: async () => liveRegistry }),
  });
  await new Promise(setImmediate);

  // Live JASPAR accession and CURIE lookup
  for (const query of ['MA0108.3', 'JASPAR:MA0108.3']) {
    nodes.get('s-q').value = query;
    nodes.get('s-q').handlers.get('input')();
    assert.match(rows.innerHTML, /GENELEM:0001/, `expected TATA box for query ${query}`);
    assert.ok(rows.innerHTML.indexOf('GENELEM:0001') < 300, `GENELEM:0001 should rank first for ${query}`);
  }

  // Live Dfam accession, CURIE, and label lookup
  for (const query of ['DF000000002', 'Dfam:DF000000002', 'AluY']) {
    nodes.get('s-q').value = query;
    nodes.get('s-q').handlers.get('input')();
    assert.match(rows.innerHTML, /GENELEM:0064/, `expected Alu element for query ${query}`);
    assert.ok(rows.innerHTML.indexOf('GENELEM:0064') < 300, `GENELEM:0064 should rank first for ${query}`);
  }

  // Relevance ranking: exact xref, record_kind, and epistemic_status outrank plain definition mentions
  const rankFixtures = [
    {
      id: 'GENELEM:0901', name: 'Mention only', category: 'C', confidence: 'L2',
      record_kind: 'unclassified', epistemic_status: 'unreviewed',
      definition: 'Discusses JASPAR:MA0108.3, sequence_motif (sequence motif) classification, and disputed claims.',
      xrefs: [],
    },
    {
      id: 'GENELEM:0902', name: 'Structured match', category: 'C', confidence: 'L2',
      record_kind: 'sequence_motif', epistemic_status: 'disputed',
      definition: 'Curated element with structured fields.',
      xrefs: [{ db: 'JASPAR', id: 'MA0108.3', label: 'TBP', relation: 'related' }],
    },
  ];
  const ranked = page('search/index.html', "getElementById('s-q')", {
    search: '',
    fetch: async () => ({ ok: true, json: async () => rankFixtures }),
  });
  await new Promise(setImmediate);
  ranked.nodes.get('s-sort').value = 'relevance';

  for (const qText of ['MA0108.3', 'JASPAR:MA0108.3', 'sequence_motif', 'sequence motif', 'disputed']) {
    ranked.nodes.get('s-q').value = qText;
    ranked.nodes.get('s-q').handlers.get('input')();
    const posStructured = ranked.rows.innerHTML.indexOf('GENELEM:0902');
    const posMention = ranked.rows.innerHTML.indexOf('GENELEM:0901');
    assert.ok(posStructured >= 0 && posMention >= 0, `both records should match "${qText}"`);
    assert.ok(
      posStructured < posMention,
      `structured match should outrank definition mention for "${qText}"`
    );
  }

  // Home page quick search also finds records by Dfam xref ID through shared catalog-search.js
  const home = page('index.html', "getElementById('f-q')", {
    search: '',
    fetch: async () => ({ ok: true, json: async () => liveRegistry }),
  });
  await new Promise(setImmediate);
  home.nodes.get('f-q').value = 'DF000000002';
  home.nodes.get('f-q').handlers.get('input')();
  assert.match(home.rows.innerHTML, /GENELEM:0064/);
});

test('downloads page documents version compatibility, SHA-256 checksums, and curl/Python/JSON-LD/MCP quickstarts', () => {
  const html = readFileSync(new URL('downloads/index.html', site), 'utf8');
  const css = readFileSync(new URL('style.css', site), 'utf8');

  // Static data endpoints and agent discovery links honor deployment base path
  assert.ok(html.includes(`href="${root}data/api.json"`));
  assert.ok(html.includes(`href="${root}data/registry.json"`));
  assert.ok(html.includes(`href="${root}data/context.jsonld"`));
  assert.ok(html.includes(`href="${root}llms.txt"`));
  assert.ok(html.includes(`href="${root}data/records/GENELEM_0001.json"`));

  // Versioning and compatibility contract
  assert.ok(html.includes('id="compatibility"'));
  assert.ok(html.includes('schema/public_record.schema.json'));
  assert.ok(html.includes('schema/public_policy.json'));
  assert.ok(html.includes('GENELEM:xxxx'));
  assert.ok(html.includes('CHANGELOG.md'));

  // SHA-256 checksum verification guidance for tagged release snapshots
  assert.ok(html.includes('id="checksums"'));
  assert.ok(html.includes('SHA256SUMS.txt'));
  assert.ok(html.includes('sha256sum -c'));
  assert.ok(html.includes('shasum -a 256 -c'));
  assert.ok(html.includes(`genesis-v${meta.version}-elements.json`));

  // Copy-ready curl, Python, JSON-LD, and local MCP usage examples
  assert.ok(html.includes('id="quickstart"'));
  assert.ok(html.includes('curl -sSL'));
  assert.ok(html.includes(`${root}data/api.json`));
  assert.ok(html.includes('from urllib.request import urlopen'));
  assert.ok(html.includes(`${root}data/registry.json`));
  assert.ok(html.includes(`${root}data/context.jsonld`));
  assert.ok(html.includes('GenomicElement'));
  assert.ok(html.includes('scripts/mcp_server.py'));
  assert.ok(html.includes('2025-11-25'));
  assert.ok(html.includes('2025-03-26'));
  assert.ok(html.includes('include_jsonld_context'));
  assert.ok(html.includes('mcpServers'));

  // Clean typography
  assert.equal(html.includes('\u2014'), false, 'downloads page must not contain em dashes');
  assert.equal(html.includes(' \u00b7 '), false, 'downloads page must not contain middot separators');

  // Keyboard focus outlines and mobile responsive nav/table styles shipped in style.css
  assert.ok(css.includes(':focus-visible'));
  assert.ok(css.includes('button:focus-visible'));
  assert.ok(css.includes('.skip-link:focus-visible'));
  assert.ok(css.includes('@media (max-width: 860px)'));
  assert.ok(css.includes('@media (max-width: 640px)'));
  assert.ok(css.includes('.table-wrap table.wikitable'));
});

test('built pages avoid middle dots, jammed badges, badge clutter, and expose external database search safely', () => {
  const css = readFileSync(new URL('style.css', site), 'utf8');
  assert.ok(css.includes('.badge.ok'), 'style.css must style .badge.ok');
  assert.ok(css.includes('.meta-line'), 'style.css must style .meta-line');
  assert.ok(css.includes('.ext-links'), 'style.css must style .ext-links');

  const routes = [
    'index.html',
    'search/index.html',
    'categories/index.html',
    'category/C/index.html',
    'element/GENELEM_0001/index.html',
    'element/GENELEM_0410/index.html',
    'about/index.html',
    'stats/index.html',
  ];
  for (const route of routes) {
    const html = readFileSync(new URL(route, site), 'utf8');
    assert.equal(html.includes('\u00b7'), false, `${route} must not contain middle dots`);
    assert.equal(html.includes('&middot;'), false, `${route} must not contain &middot;`);
    assert.equal(/<\/a><span class="(?:badge|status-note)/.test(html), false, `${route} must separate links from status labels`);
    assert.equal(/<\/span><span class="(?:badge|status-note)/.test(html), false, `${route} must separate adjacent badges/status labels`);
  }

  const tata = readFileSync(new URL('element/GENELEM_0001/index.html', site), 'utf8');
  assert.equal((tata.match(/class="badge nv"/g) || []).length, 0, 'element page should not repeat yellow nv pill badges');
  assert.ok(tata.includes('Search external databases:'));
  assert.ok(tata.includes('https://www.ebi.ac.uk/ols4/search?q='));
  assert.ok(tata.includes('https://jaspar.elixir.no/search?q='));
  assert.ok(tata.includes('https://rfam.org/search?q='));
  assert.ok(tata.includes('https://dfam.org/browse?name_prefix='));

  const flagged = readFileSync(new URL('element/GENELEM_0410/index.html', site), 'utf8');
  assert.equal(flagged.includes('Search external databases:'), false, 'safety-flagged page must not render external database search links');
  assert.ok(flagged.includes('Reference only'));

  const trna = readFileSync(new URL('element/GENELEM_0047/index.html', site), 'utf8');
  assert.ok(trna.includes('https://rfam.org/family/RF00005'), 'tRNA page should link to live-verified Rfam RF00005');
  const ires = readFileSync(new URL('element/GENELEM_0032/index.html', site), 'utf8');
  assert.ok(ires.includes('https://rfam.org/family/RF00061'), 'IRES page should link to live-verified Rfam RF00061');
  const sva = readFileSync(new URL('element/GENELEM_0206/index.html', site), 'utf8');
  assert.ok(sva.includes('https://dfam.org/family/DF000001067'), 'SVA page should link to live-verified Dfam DF000001067');
  const yy1 = readFileSync(new URL('element/GENELEM_0270/index.html', site), 'utf8');
  assert.ok(yy1.includes('https://jaspar.elixir.no/matrix/MA0095.2/'), 'YY1 page should link to live-verified JASPAR MA0095.2');

  // Deduplicated organism display (never "Species (Species)") and plain empty-motif copy
  const mar = readFileSync(new URL('element/GENELEM_0014/index.html', site), 'utf8');
  assert.equal(mar.includes('(Homo sapiens, Mus musculus, Drosophila melanogaster)'), false, 'element page must not duplicate identical organism_examples and species_domain_applicability');
  const enhancer = readFileSync(new URL('element/GENELEM_0008/index.html', site), 'utf8');
  assert.equal(enhancer.includes('Empty beats a guessed pattern'), false, 'MotifViewer must not include slogan copy');
  assert.ok(enhancer.includes('No sequence motif recorded.'));

  const llms = readFileSync(new URL('llms.txt', site), 'utf8');
  assert.equal(/\bgovernance\b/i.test(llms), false, 'llms.txt should avoid opaque governance jargon');
});
