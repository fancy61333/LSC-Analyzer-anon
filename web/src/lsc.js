/* LSC scoring core — JavaScript port of core/lsc.py (spec 1.0.2).
 *
 * Kept numerically identical to the Python original: same constants, same
 * order of operations, and a round() that reproduces CPython's round-half-to-
 * even instead of the browser's round-half-away-from-zero. tests in
 * tools/verify_web.py run both over the whole reference corpus and compare.
 */
(function () {
  'use strict';

  var W_ACD = 0.45, W_HDCR = 0.25, W_OOVR = 0.20, W_LEN = 0.10;
  var W_CHAR_ACD = 0.50, W_CHAR_HDCR = 0.278, W_CHAR_OOVR = 0.222;
  var OOV_VALUE = 6, ACD_MIN = 1.0, ACD_SPAN = 5.0, N_REF_MAX = 317;
  var HDCR_LEVELS = [4, 5];
  var LEVEL_LABEL = {1: 'A', 2: 'B', 3: 'C', 4: 'D', 5: 'E', 6: 'OOV'};

  var SPEC_VERSION = '1.0.2';
  var RELEASE_VERSION = '1.0.0';

  var DISCLAIMER =
    'LSC measures character-level textual demand. It does not estimate overall ' +
    'readability, literary difficulty, or individual learner proficiency.';

  // ---------------------------------------------------------------- rounding
  // CPython's round() rounds the exact decimal value of the double, ties to
  // even. Math.round() is half-up and works on the binary value, so it
  // disagrees both on ties (0.125 -> 0.12, not 0.13) and on values that merely
  // print as a tie (20.975 is stored as 20.97499... -> 20.97).
  //
  // toFixed() is specified to round the exact value correctly, so it gives a
  // faithful decimal expansion to work from; the tie test is then a string
  // comparison against "5000...", which cannot be fooled by binary drift.
  function incDigits(s) {
    var a = s.split(''), i = a.length - 1;
    for (; i >= 0; i--) {
      if (a[i] === '9') { a[i] = '0'; continue; }
      a[i] = String.fromCharCode(a[i].charCodeAt(0) + 1);
      return a.join('');
    }
    return '1' + a.join('');
  }

  function pyRound(x, nd) {
    if (!isFinite(x)) return x;
    if (nd < 0) return Math.round(x);
    var s = x.toFixed(30);                 // no exponent below 1e21
    var neg = s.charAt(0) === '-';
    if (neg) s = s.slice(1);
    var dot = s.indexOf('.');
    var intp = dot < 0 ? s : s.slice(0, dot);
    var frac = dot < 0 ? '' : s.slice(dot + 1);

    if (frac.length <= nd) {
      while (frac.length < nd) frac += '0';
      return Number((neg ? '-' : '') + intp + (nd > 0 ? '.' + frac : ''));
    }

    var keep = frac.slice(0, nd);
    var rest = frac.slice(nd);
    var half = '5';
    for (var z = 1; z < rest.length; z++) half += '0';

    var up = false;
    if (rest > half) up = true;
    else if (rest === half) {
      var last = nd > 0 ? keep.charAt(keep.length - 1)
        : intp.charAt(intp.length - 1);
      if (Number(last) % 2 !== 0) up = true;      // exact tie -> to even
    }

    if (up) {
      if (nd === 0) {
        intp = incDigits(intp);
      } else {
        var bumped = incDigits(keep);
        if (bumped.length > keep.length) {
          keep = bumped.slice(1);
          intp = incDigits(intp);
        } else {
          keep = bumped;
        }
      }
    }
    return Number((neg ? '-' : '') + intp + (nd > 0 ? '.' + keep : ''));
  }

  // ------------------------------------------------------------ inflate
  // Minimal zlib/deflate reader. The embedded inventory ships as a zlib
  // stream (same packing as the desktop build), and this avoids depending on
  // DecompressionStream, which older mobile browsers do not have.
  var LEN_BASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31,
    35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
  var LEN_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2,
    3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
  var DIST_BASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193,
    257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385,
    24577];
  var DIST_EXTRA = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8,
    9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
  var CLEN_ORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14,
    1, 15];

  function buildTree(lengths, n) {
    var counts = new Int32Array(16), i;
    for (i = 0; i < n; i++) counts[lengths[i]]++;
    counts[0] = 0;
    var offs = new Int32Array(16);
    for (i = 1; i < 15; i++) offs[i + 1] = offs[i] + counts[i];
    var symbols = new Int32Array(n);
    var cursor = Int32Array.from(offs);
    for (i = 0; i < n; i++) if (lengths[i]) symbols[cursor[lengths[i]]++] = i;
    return {counts: counts, symbols: symbols};
  }

  function inflate(bytes, start) {
    var sp = start || 0, bb = 0, bc = 0;
    var out = [];

    function bits(n) {
      var v = bb;
      while (bc < n) { v |= bytes[sp++] << bc; bc += 8; }
      bb = v >>> n; bc -= n;
      return v & ((1 << n) - 1);
    }

    function decode(t) {
      var code = 0, first = 0, index = 0, len, count;
      for (len = 1; len <= 15; len++) {
        code |= bits(1);
        count = t.counts[len];
        if (code - first < count) return t.symbols[index + (code - first)];
        index += count;
        first = (first + count) << 1;
        code <<= 1;
      }
      throw new Error('inflate: invalid huffman code');
    }

    var last, type;
    do {
      last = bits(1);
      type = bits(2);
      if (type === 0) {
        bb = 0; bc = 0;                       // discard to the byte boundary
        var len = bytes[sp] | (bytes[sp + 1] << 8);
        sp += 4;
        for (var i = 0; i < len; i++) out.push(bytes[sp++]);
      } else if (type === 1 || type === 2) {
        var lt, dt;
        if (type === 1) {
          var fl = new Uint8Array(288);
          for (var a = 0; a < 144; a++) fl[a] = 8;
          for (a = 144; a < 256; a++) fl[a] = 9;
          for (a = 256; a < 280; a++) fl[a] = 7;
          for (a = 280; a < 288; a++) fl[a] = 8;
          lt = buildTree(fl, 288);
          var fd = new Uint8Array(30);
          fd.fill(5);
          dt = buildTree(fd, 30);
        } else {
          var hlit = bits(5) + 257, hdist = bits(5) + 1, hclen = bits(4) + 4;
          var cl = new Uint8Array(19);
          for (var c = 0; c < hclen; c++) cl[CLEN_ORDER[c]] = bits(3);
          var ct = buildTree(cl, 19);
          var lens = new Uint8Array(hlit + hdist);
          var k = 0;
          while (k < hlit + hdist) {
            var sym = decode(ct);
            if (sym < 16) lens[k++] = sym;
            else {
              var rep, prev;
              if (sym === 16) {
                if (k === 0) throw new Error('inflate: no previous length');
                prev = lens[k - 1]; rep = 3 + bits(2);
                while (rep--) lens[k++] = prev;
              } else if (sym === 17) {
                rep = 3 + bits(3);
                while (rep--) lens[k++] = 0;
              } else {
                rep = 11 + bits(7);
                while (rep--) lens[k++] = 0;
              }
            }
          }
          lt = buildTree(lens.subarray(0, hlit), hlit);
          dt = buildTree(lens.subarray(hlit), hdist);
        }
        for (;;) {
          var s = decode(lt);
          if (s === 256) break;
          if (s < 256) { out.push(s); continue; }
          var li = s - 257;
          var length = LEN_BASE[li] + bits(LEN_EXTRA[li]);
          var ds = decode(dt);
          var dist = DIST_BASE[ds] + bits(DIST_EXTRA[ds]);
          var from = out.length - dist;
          if (from < 0) throw new Error('inflate: distance too far back');
          for (var q = 0; q < length; q++) out.push(out[from + q]);
        }
      } else {
        throw new Error('inflate: bad block type');
      }
    } while (!last);

    return new Uint8Array(out);
  }

  /* Decoded here rather than via atob/Buffer so the core works in any host:
   * a browser, a service worker, or a bare script context under node. */
  var B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
  function b64ToBytes(s) {
    s = String(s).replace(/[\s=]/g, '');
    var out = new Uint8Array(((s.length * 3) >> 2) + 3);
    var p = 0, buffer = 0, bits = 0, i, v;
    for (i = 0; i < s.length; i++) {
      v = B64.indexOf(s.charAt(i));
      if (v < 0) continue;
      buffer = (buffer << 6) | v;
      bits += 6;
      if (bits >= 8) { bits -= 8; out[p++] = (buffer >> bits) & 0xFF; }
    }
    return out.subarray(0, p);
  }

  function utf8ToStr(bytes) {
    if (typeof TextDecoder !== 'undefined') {
      return new TextDecoder('utf-8').decode(bytes);
    }
    var s = '';
    for (var i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
    return decodeURIComponent(escape(s));
  }

  /* zlib(CMF|FLG | payload) -> bytes. Mirrors tools/pack_inventory.py. */
  function inflateZlib(b64) {
    var b = b64ToBytes(b64);
    if (b.length < 2) throw new Error('packed inventory is truncated');
    if (((b[0] << 8) | b[1]) % 31 !== 0) throw new Error('bad zlib header');
    return inflate(b, 2);
  }

  // ------------------------------------------------------------- inventory
  /* Decode the packed blob: uint32 n | uint32 chars_len | chars | n levels. */
  function loadInventoryPacked(b64) {
    var raw = inflateZlib(b64);
    var n = (raw[0] << 24) | (raw[1] << 16) | (raw[2] << 8) | raw[3];
    var clen = (raw[4] << 24) | (raw[5] << 16) | (raw[6] << 8) | raw[7];
    var chars = utf8ToStr(raw.subarray(8, 8 + clen));
    var levels = raw.subarray(8 + clen, 8 + clen + n);
    if (chars.length !== n || levels.length !== n) {
      throw new Error('packed inventory is inconsistent');
    }
    var inv = Object.create(null);
    for (var i = 0; i < n; i++) inv[chars[i]] = levels[i];
    return inv;
  }

  /* CSV with char,level_value columns - the form a user can supply. */
  function loadInventoryCsv(text) {
    var rows = parseCsv(text);
    var inv = Object.create(null);
    for (var i = 0; i < rows.length; i++) {
      var r = rows[i];
      var ch = (r['char'] || '').trim();
      if (!ch) continue;
      var lv = parseInt(r['level_value'], 10);
      if (isNaN(lv)) continue;
      inv[ch] = lv;
    }
    return inv;
  }

  function loadVariantMap(text) {
    var vmap = Object.create(null), lines = String(text || '').split('\n');
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i].replace(/\r$/, '');
      if (!line || line.charAt(0) === '#') continue;
      var parts = line.split('\t');
      if (parts.length !== 2) continue;
      var src = parts[0].trim(), dst = parts[1].trim();
      if (src && dst) vmap[src] = dst;
    }
    return vmap;
  }

  // ------------------------------------------------------------------ CSV
  function parseCsv(text) {
    text = String(text || '').replace(/^﻿/, '');
    var rows = [], row = [], field = '', quoted = false, i = 0;
    function endField() { row.push(field); field = ''; }
    function endRow() { endField(); rows.push(row); row = []; }
    while (i < text.length) {
      var c = text.charAt(i);
      if (quoted) {
        if (c === '"') {
          if (text.charAt(i + 1) === '"') { field += '"'; i += 2; continue; }
          quoted = false; i++; continue;
        }
        field += c; i++; continue;
      }
      if (c === '"') { quoted = true; i++; continue; }
      if (c === ',') { endField(); i++; continue; }
      if (c === '\r') { i++; continue; }
      if (c === '\n') { endRow(); i++; continue; }
      field += c; i++;
    }
    if (field !== '' || row.length) endRow();
    if (!rows.length) return [];
    var head = rows.shift();
    var out = [];
    for (var r = 0; r < rows.length; r++) {
      if (rows[r].length === 1 && rows[r][0] === '') continue;
      var o = {};
      for (var h = 0; h < head.length; h++) o[head[h].trim()] = rows[r][h];
      out.push(o);
    }
    return out;
  }

  // -------------------------------------------------------------- analysis
  function normalize(text, inventory, variantMap) {
    var out = '', i, ch, o;
    for (i = 0; i < text.length; i++) {
      ch = text.charAt(i);
      o = ch.charCodeAt(0);
      // keep CJK ideographs only; drop punctuation, latin, digits, spaces
      if (!(o >= 0x4E00 && o <= 0x9FFF) &&
          !(o >= 0x3400 && o <= 0x4DBF) &&
          !(o >= 0xF900 && o <= 0xFAFF)) continue;
      out += (ch in inventory) ? ch : (variantMap[ch] || ch);
    }
    return out;
  }

  function analyze(text, inventory, variantMap, bands) {
    var clean = normalize(text || '', inventory, variantMap);
    var n = clean.length;
    if (n === 0) return {error: 'empty text after normalisation'};

    var levelSum = 0, hdCount = 0, oovCount = 0;
    var dist = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0};
    var profile = [], i, ch, lv;

    for (i = 0; i < n; i++) {
      ch = clean.charAt(i);
      lv = (ch in inventory) ? inventory[ch] : OOV_VALUE;
      levelSum += lv;
      dist[lv]++;
      if (lv === OOV_VALUE) oovCount++;
      else if (HDCR_LEVELS.indexOf(lv) >= 0) hdCount++;
      profile.push({char: ch, level: lv, label: LEVEL_LABEL[lv] || '?'});
    }

    var acd = levelSum / n;
    var acdStar = (acd - ACD_MIN) / ACD_SPAN;
    var hdcr = hdCount / n;
    var oovr = oovCount / n;
    var tlStar = Math.min(Math.log(n + 1) / Math.log(N_REF_MAX + 1), 1.0);

    var charShare = W_ACD * acdStar + W_HDCR * hdcr + W_OOVR * oovr;
    var lsc = 100.0 * (charShare + W_LEN * tlStar);
    var lscChar = 100.0 * (W_CHAR_ACD * acdStar + W_CHAR_HDCR * hdcr +
      W_CHAR_OOVR * oovr);

    var result = {
      N: n,
      ACD: pyRound(acd, 4),
      ACD_star: pyRound(acdStar, 4),
      HDCR: pyRound(hdcr, 4),
      OOVR: pyRound(oovr, 4),
      TL_star: pyRound(tlStar, 4),
      LSC_char: pyRound(lscChar, 2),
      LSC: pyRound(lsc, 2),
      char_distribution: {},
      profile: profile,
      text_normalized: clean
    };
    for (var k in dist) {
      if (dist[k]) result.char_distribution[LEVEL_LABEL[k]] = dist[k];
    }
    if (bands) result.corpus_band = bandOf(pyRound(lsc, 2), bands);
    return result;
  }

  // ----------------------------------------------------------------- bands
  /* Cut-points read off the frozen final_band column - never recomputed as
   * quantiles, because the reference grouping is not five equal fifths. */
  function loadReferenceBands(csvText) {
    var rows = parseCsv(csvText), i, r;
    var kept = [];
    for (i = 0; i < rows.length; i++) {
      r = rows[i];
      if ((r['in_poetry_corpus'] || '').trim() !== 'Y') continue;
      if ((r['is_duplicate'] || '').trim() === 'Y') continue;
      kept.push(r);
    }
    var byBand = {};
    for (i = 0; i < kept.length; i++) {
      r = kept[i];
      var b = parseInt((r['final_band'] || '').trim(), 10);
      var gp = parseFloat(r['LSC']);
      if (isNaN(b) || isNaN(gp)) continue;
      (byBand[b] || (byBand[b] = [])).push(gp);
    }
    var keys = Object.keys(byBand).map(Number).sort(function (a, b) { return a - b; });
    if (keys.length >= 5) {
      var cuts = [], sizes = {}, all = [];
      for (i = 0; i < keys.length; i++) {
        var v = byBand[keys[i]];
        sizes[keys[i]] = v.length;
        all = all.concat(v);
        if (keys[i] >= 2) cuts.push(Math.min.apply(null, v));
      }
      all.sort(function (a, b) { return a - b; });
      return {
        cuts: cuts, min: all[0], max: all[all.length - 1], n: all.length,
        sizes: sizes, scheme: 'frozen-band-lower-bound'
      };
    }
    var gps = [];
    for (i = 0; i < kept.length; i++) {
      var g = parseFloat(kept[i]['LSC']);
      if (!isNaN(g)) gps.push(g);
    }
    if (gps.length < 5) return null;
    gps.sort(function (a, b) { return a - b; });
    var k = Math.floor(gps.length / 5);
    return {
      cuts: [gps[k], gps[2 * k], gps[3 * k], gps[4 * k]],
      min: gps[0], max: gps[gps.length - 1], n: gps.length, sizes: {},
      scheme: 'equal-quantile-fallback'
    };
  }

  function bandOf(lsc, bands) {
    if (!bands) return null;
    for (var i = 0; i < bands.cuts.length; i++) {
      if (lsc < bands.cuts[i]) return i + 1;
    }
    return 5;
  }

  var API = {
    SPEC_VERSION: SPEC_VERSION,
    RELEASE_VERSION: RELEASE_VERSION,
    DISCLAIMER: DISCLAIMER,
    OOV_VALUE: OOV_VALUE,
    N_REF_MAX: N_REF_MAX,
    LEVEL_LABEL: LEVEL_LABEL,
    pyRound: pyRound,
    inflate: inflate,
    inflateZlib: inflateZlib,
    loadInventoryPacked: loadInventoryPacked,
    loadInventoryCsv: loadInventoryCsv,
    loadVariantMap: loadVariantMap,
    parseCsv: parseCsv,
    normalize: normalize,
    analyze: analyze,
    loadReferenceBands: loadReferenceBands,
    bandOf: bandOf
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = API;
  else if (typeof globalThis !== 'undefined') globalThis.LSC = API;
})();
