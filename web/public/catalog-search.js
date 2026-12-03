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

  function xrefEntries(entry) {
    var list = entry && Array.isArray(entry.xrefs) ? entry.xrefs : [];
    var out = [];
    for (var i = 0; i < list.length; i++) {
      var x = list[i];
      if (!x || typeof x !== 'object') continue;
      var db = String(x.db || '').trim();
      var id = String(x.id || '').trim();
      var label = String(x.label || '').trim();
      var curie = db && id && id.toLowerCase().indexOf(db.toLowerCase() + ':') !== 0
        ? (db + ':' + id)
        : id;
      out.push({ db: db, id: id, curie: curie, label: label });
    }
    return out;
  }

  function databaseValues(entry) {
    if (!entry || !entry.databases || typeof entry.databases !== 'object') return '';
    return Object.keys(entry.databases).map(function (k) {
      return String(entry.databases[k] || '');
    }).join(' ');
  }

  function haystack(entry, detailed) {
    var kind = String(entry.record_kind || '');
    var epistemic = String(entry.epistemic_status || '');
    var xrefs = xrefEntries(entry);
    var xrefText = xrefs.map(function (x) {
      return [x.db, x.id, x.curie, x.label, x.label.replace(/_/g, ' ')].join(' ');
    }).join(' ');
    var parts = [
      entry.id,
      entry.name,
      kind,
      kind.replace(/_/g, ' '),
      epistemic,
      (entry.synonyms || []).join(' '),
      (entry.abbreviations || []).join(' '),
      (entry.ontology_terms || []).join(' '),
      xrefText,
      entry.definition,
      entry.motif || '',
      entry.biological_role || '',
    ];
    if (detailed) {
      parts.push(
        entry.subcategory || '',
        entry.mechanism || '',
        entry.references || '',
        databaseValues(entry),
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
    var kind = String(entry.record_kind || '').toLowerCase();
    var kindSpaced = kind.replace(/_/g, ' ');
    var epistemic = String(entry.epistemic_status || '').toLowerCase();
    var abbrs = (entry.abbreviations || []).map(function (s) { return String(s).toLowerCase(); });
    var syns = (entry.synonyms || []).map(function (s) { return String(s).toLowerCase(); });
    var sos = (entry.ontology_terms || []).map(function (s) { return String(s).toLowerCase(); });
    var xrefs = xrefEntries(entry);
    var xrefDbs = xrefs.map(function (x) { return x.db.toLowerCase(); }).filter(Boolean);
    var xrefIds = xrefs.map(function (x) { return x.id.toLowerCase(); }).filter(Boolean);
    var xrefCuries = xrefs.map(function (x) { return x.curie.toLowerCase(); }).filter(Boolean);
    var xrefLabels = xrefs.map(function (x) { return x.label.toLowerCase(); }).filter(Boolean);
    var xrefLabelsSpaced = xrefLabels.map(function (l) { return l.replace(/_/g, ' '); });
    var motif = String(entry.motif || '').toLowerCase();
    var role = String(entry.biological_role || '').toLowerCase();
    var defn = String(entry.definition || '').toLowerCase();
    var sub = String(entry.subcategory || '').toLowerCase();
    var extra = detailed
      ? [entry.mechanism || '', entry.references || '', databaseValues(entry), (entry.molecular_interactions || []).join(' '), (entry.experimental_evidence || []).join(' ')].join(' ').toLowerCase()
      : '';

    if (id === q) score += 1000;
    if (name === q) score += 600;
    if (abbrs.indexOf(q) >= 0 || sos.indexOf(q) >= 0 || xrefIds.indexOf(q) >= 0 || xrefCuries.indexOf(q) >= 0) score += 500;
    if (syns.indexOf(q) >= 0 || xrefLabels.indexOf(q) >= 0 || xrefLabelsSpaced.indexOf(q) >= 0) score += 450;
    if (name.indexOf(q) === 0) score += 250;
    else if (name.indexOf(q) > 0) score += 150;
    if (kind && (kind === q || kindSpaced === q)) score += 200;
    if (epistemic && epistemic === q) score += 180;

    var toks = q.split(/\s+/).filter(Boolean);
    for (var i = 0; i < toks.length; i++) {
      var tok = toks[i];
      if (id.indexOf(tok) >= 0) score += 120;
      if (name.indexOf(tok) >= 0) score += 80;
      if (abbrs.some(function (a) { return a.indexOf(tok) >= 0; })) score += 65;
      if (syns.some(function (s) { return s.indexOf(tok) >= 0; })) score += 55;
      if (sos.some(function (s) { return s.indexOf(tok) >= 0; })
          || xrefIds.some(function (x) { return x.indexOf(tok) >= 0; })
          || xrefCuries.some(function (x) { return x.indexOf(tok) >= 0; })) score += 50;
      if (xrefLabels.some(function (l) { return l.indexOf(tok) >= 0; })
          || xrefLabelsSpaced.some(function (l) { return l.indexOf(tok) >= 0; })) score += 45;
      if (motif && motif.indexOf(tok) >= 0) score += 45;
      if (xrefDbs.some(function (d) { return d.indexOf(tok) >= 0; })) score += 35;
      if (kind && (kind.indexOf(tok) >= 0 || kindSpaced.indexOf(tok) >= 0)) score += 30;
      if (epistemic && epistemic.indexOf(tok) >= 0) score += 30;
      if (sub.indexOf(tok) >= 0 || role.indexOf(tok) >= 0) score += 25;
      if (defn.indexOf(tok) >= 0) score += 12;
      if (extra && extra.indexOf(tok) >= 0) score += 8;
    }
    if (!entry.needs_verification) score += 3;
    return score;
  }

  function matchesVerification(entry, filterValue) {
    if (!filterValue) return true;
    var v = (entry && entry.verification && typeof entry.verification === 'object') ? entry.verification : {};
    var claim = v.claim_assessment || 'unassessed';
    if (filterValue === 'ai_assisted' || filterValue === 'curator_reviewed' || filterValue === 'unassessed') {
      return claim === filterValue;
    }
    if (filterValue === 'citation_verified') return v.citation_metadata === 'verified';
    if (filterValue === 'dated_citation') return Boolean(entry && entry.dated_citation_present);
    if (filterValue === 'xref_verified') return v.xref_mapping === 'verified';
    if (filterValue === 'expert_reviewed') return v.expert_review === 'reviewed';
    return false;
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
    var out = '';
    if ((entry.safety_flags || []).length) {
      out += ' <span class="badge safe">Reference only</span>';
    }
    if (entry.needs_verification) {
      out += ' <span class="status-note">(needs verification)</span>';
    }
    return out;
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
    matchesVerification: matchesVerification,
    renderRow: renderRow,
    loadIndex: loadIndex,
  };
})(typeof window !== 'undefined' ? window : globalThis);
