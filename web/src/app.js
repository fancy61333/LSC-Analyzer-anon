/* LSC Analyzer — web UI (single-file build; runs offline in any browser).
 *
 * Two builds are produced from this source:
 *   private : the graded character inventory is embedded (compressed)
 *   public  : no inventory is embedded, the user loads one they may use
 * Neither build shows the inventory's file name or size, matching the desktop
 * application's status line.
 */
(function () {
  'use strict';

  var G = window.LSC;
  var EMBED = window.LSC_EMBED || {};

  var EXPORT_COLUMNS = ['title', 'N', 'ACD', 'ACD_star', 'HDCR', 'OOVR',
    'TL_star', 'LSC_char', 'LSC', 'corpus_band'];
  var LEVEL_COLOR = {
    A: '#27AE60', B: '#2ECC71', C: '#F39C12',
    D: '#E67E22', E: '#C0392B', OOV: '#95A5A6'
  };

  var inventory = null;      // char -> level
  var variantMap = Object.create(null);
  var bands = null;          // corpus-relative cut-points, if a reference is loaded
  var rows = [];             // accumulated results

  function $(id) { return document.getElementById(id); }

  function bytesToB64(bytes) {
    var s = '', chunk = 0x8000, i;
    for (i = 0; i < bytes.length; i += chunk) {
      s += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    }
    return btoa(s);
  }

  function setInventoryStatus() {
    var el = $('invStatus');
    if (inventory) {
      el.textContent = 'Graded character inventory: loaded';
      el.className = 'status ok';
    } else {
      el.textContent = 'No character inventory loaded. The graded inventory is ' +
        'not distributed with this software — load a copy you are entitled to ' +
        'use to start analysing text.';
      el.className = 'status bad';
    }
    $('btnAnalyze').disabled = !inventory;
    $('btnFile').disabled = !inventory;
  }

  function setBandsStatus() {
    var el = $('refStatus');
    if (bands) {
      el.textContent = 'Reference corpus: ' + bands.n + ' text(s) · ' +
        bands.scheme;
      el.className = 'status ok';
    } else {
      el.textContent = 'Reference corpus: not loaded (corpus band unavailable)';
      el.className = 'status muted';
    }
  }

  function tell(msg, bad) {
    var el = $('message');
    el.textContent = msg || '';
    el.className = 'message' + (bad ? ' bad' : '');
  }

  // ------------------------------------------------------------ inventory
  function readInventoryFile(file, done) {
    var fr = new FileReader();
    fr.onerror = function () { done(new Error('could not read the file')); };
    fr.onload = function () {
      var buf = new Uint8Array(fr.result);
      var magic = String.fromCharCode.apply(null, buf.subarray(0, 5));
      try {
        if (magic === 'LSCN1') {                       // packed form
          done(null, G.loadInventoryPacked(bytesToB64(buf.subarray(5))));
        } else {                                       // plain CSV
          var text = new TextDecoder('utf-8').decode(buf);
          done(null, G.loadInventoryCsv(text));
        }
      } catch (e) { done(e); }
    };
    fr.readAsArrayBuffer(file);
  }

  // ----------------------------------------------------------------- input
  function collect(text, title) {
    var res = G.analyze(text, inventory, variantMap, bands);
    if (res.error) { tell(res.error, true); return null; }
    return res;
  }

  function addRow(title, res) {
    rows.push({
      title: title, N: res.N, ACD: res.ACD, ACD_star: res.ACD_star,
      HDCR: res.HDCR, OOVR: res.OOVR, TL_star: res.TL_star,
      LSC_char: res.LSC_char, LSC: res.LSC,
      corpus_band: res.corpus_band || ''
    });
    renderRow(rows[rows.length - 1]);
  }

  /* N is a count, everything else is a measured value: the desktop build
   * prints the count as an integer and the rest to four decimals. */
  function cellText(key, v) {
    if (typeof v !== 'number') return String(v);
    return (key === 'N') ? String(v) : v.toFixed(4);
  }

  function renderRow(row) {
    var tb = $('tbody');
    var tr = document.createElement('tr');
    EXPORT_COLUMNS.forEach(function (k) {
      var td = document.createElement('td');
      td.textContent = cellText(k, row[k]);
      tr.appendChild(td);
    });
    tb.appendChild(tr);
  }

  function showSingle(res) {
    $('mLSC').textContent = res.LSC.toFixed(2);
    $('mACD').textContent = res.ACD_star.toFixed(3);
    $('mHDCR').textContent = (res.HDCR * 100).toFixed(2) + '%';
    $('mOOVR').textContent = (res.OOVR * 100).toFixed(2) + '%';
    $('mTL').textContent = res.TL_star.toFixed(3);
    $('mN').textContent = String(res.N);
    $('mLSCchar').textContent = res.LSC_char.toFixed(2);
    $('mBand').textContent = res.corpus_band ? ('Band ' + res.corpus_band) : '—';
    var d = res.char_distribution, parts = [];
    ['A', 'B', 'C', 'D', 'E', 'OOV'].forEach(function (k) {
      if (d[k]) parts.push(k + ':' + d[k]);
    });
    $('mDist').textContent = parts.join('  ');

    var html = '';
    res.profile.forEach(function (p) {
      var col = LEVEL_COLOR[p.label] || '#333';
      html += '<span class="ch">' + p.char +
        '<i style="color:' + col + '">[' + p.label + ']</i></span>';
    });
    $('profile').innerHTML = html;
  }

  function clearAll() {
    rows = [];
    $('tbody').innerHTML = '';
    $('input').value = '';
    $('profile').innerHTML = '';
    ['mLSC', 'mACD', 'mHDCR', 'mOOVR', 'mTL', 'mN', 'mLSCchar', 'mBand',
      'mDist'].forEach(function (id) { $(id).textContent = '—'; });
    tell('');
  }

  // --------------------------------------------------------------- batch
  function handleBatchFile(file, done) {
    var fr = new FileReader();
    fr.onload = function () {
      var text = new TextDecoder('utf-8').decode(new Uint8Array(fr.result));
      var n = 0;
      if (/\.csv$/i.test(file.name)) {
        var parsed = G.parseCsv(text);
        var head = parsed.length ? Object.keys(parsed[0]) : [];
        var lower = {};
        head.forEach(function (h) { lower[h.toLowerCase().trim()] = h; });
        var tcol = lower['title'] || lower['clean_title'];
        var xcol = lower['text'] || lower['content'] || lower['content_clean'];
        parsed.forEach(function (r, i) {
          var t, x;
          if (xcol) {
            x = r[xcol] || '';
            t = (tcol && r[tcol]) || ('row' + (i + 1));
          } else {
            var vals = Object.keys(r).map(function (k) { return r[k]; })
              .filter(function (v) { return v; });
            x = vals.length ? vals[vals.length - 1] : '';
            t = vals.length ? vals[0] : ('row' + (i + 1));
          }
          if (!x.trim()) return;
          var res = collect(x, t);
          if (res) { addRow(t, res); n++; }
        });
      } else {
        var res2 = collect(text, file.name);
        if (res2) { addRow(file.name, res2); n++; }
      }
      done(n);
    };
    fr.onerror = function () { done(0, new Error('could not read ' + file.name)); };
    fr.readAsArrayBuffer(file);
  }

  // --------------------------------------------------------------- export
  function exportCsv() {
    if (!rows.length) { tell('Nothing to export yet.', true); return; }
    var lines = [EXPORT_COLUMNS.join(',')];
    rows.forEach(function (r) {
      lines.push(EXPORT_COLUMNS.map(function (k) {
        var s = cellText(k, r[k]);
        return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
      }).join(','));
    });
    var blob = new Blob(['﻿' + lines.join('\r\n')],
      {type: 'text/csv;charset=utf-8'});
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'lsc_results.csv';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () {
      URL.revokeObjectURL(a.href);
      document.body.removeChild(a);
    }, 0);
    tell('Exported ' + rows.length + ' row(s).');
  }

  // ----------------------------------------------------------------- init
  function boot() {
    if (EMBED.variantMap) variantMap = G.loadVariantMap(EMBED.variantMap);
    if (EMBED.inventory) {
      try {
        inventory = G.loadInventoryPacked(EMBED.inventory);
      } catch (e) {
        tell('The embedded inventory could not be read: ' + e.message, true);
      }
    }
    if (EMBED.bands) bands = {cuts: EMBED.bands, n: 0, sizes: {},
      scheme: 'frozen-band-lower-bound'};

    $('disc').textContent = G.DISCLAIMER;
    $('ver').textContent = 'v' + G.RELEASE_VERSION + ' · spec ' + G.SPEC_VERSION;
    setInventoryStatus();
    setBandsStatus();

    $('btnAnalyze').addEventListener('click', function () {
      if (!inventory) { tell('Load a character inventory first.', true); return; }
      var text = $('input').value.trim();
      if (!text) { tell('Please paste a poem first.', true); return; }
      var res = collect(text, '(input)');
      if (!res) return;
      showSingle(res);
      addRow('(input)', res);
      tell('');
    });

    $('btnClear').addEventListener('click', clearAll);
    $('btnExport').addEventListener('click', exportCsv);

    $('btnInventory').addEventListener('click', function () {
      $('fileInventory').click();
    });
    $('fileInventory').addEventListener('change', function (e) {
      var f = e.target.files && e.target.files[0];
      e.target.value = '';
      if (!f) return;
      readInventoryFile(f, function (err, inv) {
        if (err) { tell('Could not read that file: ' + err.message, true); return; }
        if (!inv || !Object.keys(inv).length) {
          tell('That file contains no character entries.', true);
          return;
        }
        inventory = inv;
        setInventoryStatus();
        tell('');
      });
    });

    $('btnRef').addEventListener('click', function () { $('fileRef').click(); });
    $('fileRef').addEventListener('change', function (e) {
      var f = e.target.files && e.target.files[0];
      e.target.value = '';
      if (!f) return;
      var fr = new FileReader();
      fr.onload = function () {
        var text = new TextDecoder('utf-8').decode(new Uint8Array(fr.result));
        bands = G.loadReferenceBands(text);
        if (!bands) { tell('That file has no usable banding column.', true); }
        setBandsStatus();
      };
      fr.readAsArrayBuffer(f);
    });

    $('btnFile').addEventListener('click', function () { $('fileBatch').click(); });
    $('fileBatch').addEventListener('change', function (e) {
      var files = Array.prototype.slice.call(e.target.files || []);
      e.target.value = '';
      if (!files.length) return;
      var pending = files.length, total = 0;
      files.forEach(function (f) {
        handleBatchFile(f, function (n, err) {
          total += n;
          if (err) tell(err.message, true);
          if (--pending === 0) tell('Analysed ' + total + ' text(s).');
        });
      });
    });

    if ('serviceWorker' in navigator && location.protocol.indexOf('http') === 0) {
      try { navigator.serviceWorker.register('sw.js'); } catch (e) { /* offline file */ }
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
