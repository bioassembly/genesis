import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const site = new URL('../dist-web/', import.meta.url);
const meta = JSON.parse(readFileSync(new URL('data/meta.json', site)));
const root = meta.base.replace(/\/$/, '') + '/';
const sharedHelper = readFileSync(new URL('catalog-search.js', site), 'utf8');

function page(path, scriptMarker, deps = {}) {
  const html = readFileSync(new URL(path, site), 'utf8');
  const htmlTag = html.match(/<html\b[^>]*>/)[0];
  const declaredRoot = htmlTag.match(/\bdata-site-root="([^"]*)"/)?.[1];
  assert.equal(declaredRoot, root);
  const script = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)]
    .map(match => match[1]).find(source => source.includes(scriptMarker));
  assert.ok(script, 'shipped page script exists');
  const nodes = new Map([...html.matchAll(/\sid="([^"]+)"/g)].map(match => [match[1], {
    handlers: new Map(), value: '', textContent: '', checked: false, style: {},
    addEventListener(event, fn) { this.handlers.set(event, fn); },
  }]));
  const rows = { innerHTML: '' };
  const location = new URL('https://example.invalid' + root + 'search/?q=fixture');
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
    ...deps,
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
