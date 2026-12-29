// Check a *built* single-file HTML, not just the sources.
//
// The build inlines the core and the data block into one file, and a mistake
// there (a bad placeholder, a broken base64 blob, an inventory that leaked into
// the public build) would not show up in any source-level test. So this pulls
// the scripts back out of the finished HTML, runs them, and scores a sample.
//
//   node test_embed.js <file.html> <json-of-samples>
//   -> {"hasInventory": bool, "rows": [...], "variantEntries": n}
'use strict';

var fs = require('fs');
var vm = require('vm');

var file = process.argv[2];
var samples = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));

var html = fs.readFileSync(file, 'utf8');
var found = [];
var re = /<script>([\s\S]*?)<\/script>/g;
var m;
while ((m = re.exec(html)) !== null) found.push(m[1]);

if (found.length !== 3) {
  process.stdout.write(JSON.stringify({
    error: 'expected 3 inlined scripts, found ' + found.length
  }));
  process.exit(1);
}

var ctx = vm.createContext({console: console});
vm.runInContext(found[0], ctx);                 // core
vm.runInContext(found[1], ctx);                 // LSC_EMBED
var G = ctx.LSC;
var EMBED = ctx.LSC_EMBED;

if (!G) {
  process.stdout.write(JSON.stringify({error: 'core did not load'}));
  process.exit(1);
}

var inv = null;
if (EMBED && EMBED.inventory) {
  inv = G.loadInventoryPacked(EMBED.inventory);
}
var vmap = G.loadVariantMap((EMBED && EMBED.variantMap) || '');

var rows = samples.map(function (t) {
  if (!inv) return {id: t.id, skipped: true};
  var r = G.analyze(t.text, inv, vmap, null);
  return {
    id: t.id, N: r.N, ACD: r.ACD, ACD_star: r.ACD_star, HDCR: r.HDCR,
    OOVR: r.OOVR, TL_star: r.TL_star, LSC: r.LSC, LSC_char: r.LSC_char
  };
});

process.stdout.write(JSON.stringify({
  hasInventory: !!inv,
  inventoryChars: inv ? Object.keys(inv).length : 0,
  variantEntries: Object.keys(vmap).length,
  hasBands: !!(EMBED && EMBED.bands),
  levelValues: inv ? [1, 2, 3, 4, 5].map(function (lv) {
    return Object.keys(inv).filter(function (c) { return inv[c] === lv; }).length;
  }) : [],
  rows: rows
}));
