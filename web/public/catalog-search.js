(function (global) {
  'use strict';

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  function recordUrl(base, id) {
    return base + 'element/' + id.replace(':', '_');
  }

  function haystack(entry, detailed) {
    var parts = [
      entry.id,
      entry.name,
      (entry.synonyms || []).join(' '),
      (entry.abbreviations || []).join(' '),
      (entry.ontology_terms || []).join(' '),
      entry.definition,
      entry.motif || '',
      entry.biological_role || '',
    ];
    if (detailed) {
      parts.push(
        entry.subcategory || '',
        entry.mechanism || '',
        entry.references || '',
        (entry.molecular_interactions || []).join(' '),
        (entry.experimental_evidence || []).join(' ')
      );
    }
    return parts.join(' ').toLowerCase();
  }

  function relevanceScore(entry, rawQuery, detailed) {
    var q = String(rawQuery || '').trim().toLowerCase();
    if (!q) return 0;
    var score = 0;
    var id = String(entry.id || '').toLowerCase();
    var name = String(entry.name || '').toLowerCase();
    var abbrs = (entry.abbreviations || []).map(function (s) { return String(s).toLowerCase(); });
    var syns = (entry.synonyms || []).map(function (s) { return String(s).toLowerCase(); });
    var sos = (entry.ontology_terms || []).map(function (s) { return String(s).toLowerCase(); });
    var motif = String(entry.motif || '').toLowerCase();
    var role = String(entry.biological_role || '').toLowerCase();
    var defn = String(entry.definition || '').toLowerCase();
    var sub = String(entry.subcategory || '').toLowerCase();
    var extra = detailed
      ? [entry.mechanism || '', entry.references || '', (entry.molecular_interactions || []).join(' '), (entry.experimental_evidence || []).join(' ')].join(' ').toLowerCase()
      : '';

    if (id === q) score += 1000;
    if (name === q) score += 600;
    if (abbrs.indexOf(q) >= 0 || sos.indexOf(q) >= 0) score += 500;
    if (syns.indexOf(q) >= 0) score += 450;
    if (name.indexOf(q) === 0) score += 250;
    else if (name.indexOf(q) > 0) score += 150;

    var toks = q.split(/\s+/).filter(Boolean);
    for (var i = 0; i < toks.length; i++) {
      var tok = toks[i];
      if (id.indexOf(tok) >= 0) score += 120;
      if (name.indexOf(tok) >= 0) score += 80;
      if (abbrs.some(function (a) { return a.indexOf(tok) >= 0; })) score += 65;
      if (syns.some(function (s) { return s.indexOf(tok) >= 0; })) score += 55;
      if (sos.some(function (s) { return s.indexOf(tok) >= 0; })) score += 50;
      if (motif && motif.indexOf(tok) >= 0) score += 45;
      if (sub.indexOf(tok) >= 0 || role.indexOf(tok) >= 0) score += 25;
      if (defn.indexOf(tok) >= 0) score += 12;
      if (extra && extra.indexOf(tok) >= 0) score += 8;
    }
    if (!entry.needs_verification) score += 3;
    return score;
  }

  function sortByRelevance(entries, rawQuery, detailed) {
    var q = String(rawQuery || '').trim();
    if (!q) return entries.slice();
    return entries.slice().sort(function (a, b) {
      var diff = relevanceScore(b, q, detailed) - relevanceScore(a, q, detailed);
      if (diff !== 0) return diff;
      return String(a.id || '').localeCompare(String(b.id || ''));
    });
  }

  function badges(entry) {
    return (entry.needs_verification ? ' <span class="badge nv">needs verification</span>' : '')
      + ((entry.safety_flags || []).length ? ' <span class="badge safe">Reference only</span>' : '');
  }

  function renderRow(base, entry, pinState) {
    var href = recordUrl(base, entry.id);
    var row = '<tr><td class="mono"><a href="' + href + '">' + esc(entry.id) + '</a></td>'
      + '<td><a href="' + href + '">' + esc(entry.name) + '</a>' + badges(entry) + '</td>'
      + '<td>' + esc(entry.category) + '</td>'
      + '<td><span class="badge conf-' + esc(entry.confidence) + '">' + esc(entry.confidence) + '</span></td>'
      + '<td>' + esc(entry.biological_role || entry.definition || 'Pending annotation') + '</td>'
      + '<td class="mono">' + esc(entry.motif || 'not listed') + '</td>';
    if (pinState !== undefined) {
      row += '<td><button type="button" class="secondary" data-srpin="' + esc(entry.id) + '">'
        + (pinState ? 'Unpin' : 'Pin') + '</button></td>';
    }
    return row + '</tr>';
  }

  function loadIndex(base) {
    return fetch(base + 'data/registry.json').then(function (response) {
      if (!response.ok) throw new Error('Index unavailable');
      return response.json();
    }).then(function (data) {
      if (!Array.isArray(data)) throw new Error('Invalid index');
      return data;
    });
  }

  global.GENESIS_SEARCH = {
    esc: esc,
    recordUrl: recordUrl,
    haystack: haystack,
    relevanceScore: relevanceScore,
    sortByRelevance: sortByRelevance,
    renderRow: renderRow,
    loadIndex: loadIndex,
  };
})(typeof window !== 'undefined' ? window : globalThis);
