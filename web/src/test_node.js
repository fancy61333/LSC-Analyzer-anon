// Node harness used by tools/verify_web.py.
//
// Scores the reference corpus with the browser core (web/src/lsc.js), twice:
// once from the raw CSV and once from the packed blob the web build embeds, so
// that the inflate implementation is covered as well as the arithmetic.
'use strict';

var fs = require('fs');
var G = require('./lsc.js');

// --round <values.json>: print pyRound() for a list of [x, ndigits] pairs, so
// the Python side can cross-check the rounding itself and not just the corpus.
if (process.argv[2] === '--round') {
  var pairs = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
  process.stdout.write(JSON.stringify(pairs.map(function (p) {
    return G.pyRound(p[0], p[1]);
  })));
  return;
}

var invCsv = process.argv[2];
var vmapPath = process.argv[3];
var textsJson = process.argv[4];
var binPath = process.argv[5] || '';
var corpusCsv = process.argv[6] || '';

var inv = G.loadInventoryCsv(fs.readFileSync(invCsv, 'utf8'));
var vmap = G.loadVariantMap(fs.readFileSync(vmapPath, 'utf8'));
var texts = JSON.parse(fs.readFileSync(textsJson, 'utf8'));
var bands = corpusCsv ? G.loadReferenceBands(fs.readFileSync(corpusCsv, 'utf8')) : null;

var invPacked = null;
if (binPath && fs.existsSync(binPath)) {
  var buf = fs.readFileSync(binPath);
  // strip the LSCN1 file magic; the rest is the zlib stream
  invPacked = G.loadInventoryPacked(buf.slice(5).toString('base64'));
}

var KEYS = ['N', 'ACD', 'ACD_star', 'HDCR', 'OOVR', 'TL_star', 'LSC',
  'LSC_char', 'corpus_band', 'text_normalized'];
var packedMismatch = 0;
var rows = texts.map(function (t) {
  var a = G.analyze(t.text, inv, vmap, bands);
  if (invPacked) {
    var b = G.analyze(t.text, invPacked, vmap, bands);
    for (var i = 0; i < KEYS.length; i++) {
      if (String(a[KEYS[i]]) !== String(b[KEYS[i]])) packedMismatch++;
    }
  }
  return {
    id: t.id, N: a.N, ACD: a.ACD, ACD_star: a.ACD_star, HDCR: a.HDCR,
    OOVR: a.OOVR, TL_star: a.TL_star, LSC: a.LSC, LSC_char: a.LSC_char,
    corpus_band: a.corpus_band || null, text_normalized: a.text_normalized
  };
});

process.stdout.write(JSON.stringify({packedMismatch: packedMismatch, rows: rows}));
