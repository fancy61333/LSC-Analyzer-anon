# -*- coding: utf-8 -*-
"""Check that the browser core agrees with the Python core, poem by poem.

The web build is a second implementation of the same spec, so it is checked the
same way the desktop build is: every poem in the reference corpus is scored by
both and the figures are compared field by field.

    python tools/verify_web.py

Requires node on PATH (or in $NODE). Run from the project root.
"""

import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(ROOT, 'core'))

import lsc  # noqa: E402

DATA = os.path.join(ROOT, 'data')
POEMS = os.path.join(DATA, 'poems_82_text.csv')
INVENTORY = os.path.join(DATA, 'char_inventory.csv')
VARIANT = os.path.join(DATA, 'variant_map.tsv')
CORPUS = os.path.join(DATA, 'corpus_frozen.csv')
PACKED = os.path.join(ROOT, 'build_data', 'char_inventory.bin')
NODE_JS = os.path.join(ROOT, 'web', 'src', 'test_node.js')

FIELDS = ['N', 'ACD', 'ACD_star', 'HDCR', 'OOVR', 'TL_star', 'LSC',
          'LSC_char', 'corpus_band', 'text_normalized']


def check_rounding(node, tmp):
    """round() itself, cross-checked on a dense sweep plus known ties.

    The corpus happens to exercise only a handful of ties, so the function is
    swept directly: 0.005 steps (where ties actually occur at 2-4 decimals) plus
    the values that historically disagreed between Python and JS.
    """
    pairs = []
    for i in range(0, 4001):                     # 0.000 .. 20.000
        for nd in (2, 3, 4):
            pairs.append([i / 200.0, nd])
    for x in (0.125, 0.375, 20.975, 0.00625, 2.5, 1.005, 31.0, 0.0, 4.945):
        for nd in (0, 1, 2, 3, 4):
            pairs.append([x, nd])

    path = os.path.join(tmp, 'round.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(pairs, f)

    proc = subprocess.run([node, NODE_JS, '--round', path],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr.decode('utf-8', 'replace'))
        return 1
    got = json.loads(proc.stdout.decode('utf-8'))

    bad = 0
    for (x, nd), g in zip(pairs, got):
        e = round(x, nd)
        if abs(e - g) > 1e-12:
            if bad < 10:
                print('ROUND    round(%r, %d) python=%r js=%r' % (x, nd, e, g))
            bad += 1
    print('round() checks       : %d (%d mismatch)' % (len(pairs), bad))
    return bad


def check_artifacts(node, tmp, poems, expected):
    """Run the finished single-file HTML files, if they have been built."""
    sys.path.insert(0, HERE)
    import build_web

    samples_path = os.path.join(tmp, 'samples.json')
    with open(samples_path, 'w', encoding='utf-8') as f:
        json.dump(poems, f, ensure_ascii=False)

    embed_js = os.path.join(ROOT, 'web', 'src', 'test_embed.js')
    by_id = {str(r['id']): r for r in expected}
    bad = 0

    targets = [
        ('LSC-Analyzer-web-%s.html' % build_web.VERSION, True),
        ('LSC-Analyzer-web-%s-public.html' % build_web.VERSION, False),
    ]
    for name, want_inventory in targets:
        path = os.path.join(ROOT, 'dist', name)
        if not os.path.exists(path):
            print('artifact  : %s (not built, skipped)' % name)
            continue
        proc = subprocess.run([node, embed_js, path, samples_path],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode != 0:
            print('artifact  : %s -> node failed: %s'
                  % (name, proc.stderr.decode('utf-8', 'replace')[:300]))
            bad += 1
            continue
        data = json.loads(proc.stdout.decode('utf-8'))
        if data.get('hasInventory') != want_inventory:
            print('artifact  : %s -> hasInventory=%s, expected %s'
                  % (name, data.get('hasInventory'), want_inventory))
            bad += 1
            continue
        diffs = 0
        if want_inventory:
            for row in data['rows']:
                exp = by_id.get(str(row['id']))
                for k in ('N', 'ACD', 'ACD_star', 'HDCR', 'OOVR', 'TL_star',
                          'LSC', 'LSC_char'):
                    if abs(float(exp[k]) - float(row[k])) > 1e-9:
                        print('artifact  : %s id=%s %s python=%s js=%s'
                              % (name, row['id'], k, exp[k], row[k]))
                        diffs += 1
        bad += diffs
        print('artifact  : %s -> %d poems, inventory=%s, variants=%d, diffs=%d'
              % (name, len(data['rows']), data.get('hasInventory'),
                 data.get('variantEntries', 0), diffs))
    return bad


def find_node():
    for cand in (os.environ.get('NODE'), 'node', 'node.exe'):
        if not cand:
            continue
        try:
            subprocess.run([cand, '--version'], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, check=True)
            return cand
        except (OSError, subprocess.CalledProcessError):
            continue
    return None


def main():
    for p in (POEMS, INVENTORY, VARIANT):
        if not os.path.exists(p):
            sys.stderr.write('ERROR: missing %s\n' % p)
            return 2

    node = find_node()
    if not node:
        sys.stderr.write('ERROR: node not found (set $NODE)\n')
        return 2

    inv = lsc.load_inventory(INVENTORY)
    bands = lsc.load_reference_bands(CORPUS) if os.path.exists(CORPUS) else None

    poems = []
    with open(POEMS, 'r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            text = (row.get('text') or '').strip()
            if text:
                poems.append({'id': row.get('id'), 'text': text})

    expected = []
    for p in poems:
        r = lsc.analyze(p['text'], inventory=inv, reference_bands=bands)
        expected.append({'id': p['id'],
                         **{k: r.get(k) for k in FIELDS}})

    tmp = tempfile.mkdtemp(prefix='lsc_web_')
    texts_path = os.path.join(tmp, 'texts.json')
    with open(texts_path, 'w', encoding='utf-8') as f:
        json.dump(poems, f, ensure_ascii=False)

    # read the bytes and decode explicitly: the console locale is not UTF-8
    # and node's output is full of Han characters
    proc = subprocess.run(
        [node, NODE_JS, INVENTORY, VARIANT, texts_path, PACKED, CORPUS],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr.decode('utf-8', 'replace'))
        return 3
    payload = json.loads(proc.stdout.decode('utf-8'))
    got = {r['id']: r for r in payload['rows']}

    bad = 0
    for exp in expected:
        act = got.get(exp['id'])
        if act is None:
            print('MISSING  id=%s' % exp['id'])
            bad += 1
            continue
        for k in FIELDS:
            a, b = exp[k], act.get(k)
            if isinstance(a, str) or isinstance(b, str):
                ok = str(a) == str(b)          # normalised text
            elif a is None or b is None:
                ok = (a is None) == (b is None)
            else:
                ok = abs(float(a) - float(b)) < 1e-9   # 0.0 vs 0 is not a diff
            if not ok:
                print('DIFF     id=%s %-14s python=%s js=%s'
                      % (exp['id'], k, a, b))
                bad += 1

    print('poems compared      : %d' % len(expected))
    print('field differences   : %d' % bad)
    print('packed-vs-csv diffs : %d' % payload['packedMismatch'])
    bad += check_rounding(node, tmp)
    bad += check_artifacts(node, tmp, poems, expected)
    if bad or payload['packedMismatch']:
        print('RESULT: FAIL')
        return 1
    print('RESULT: OK - the browser core reproduces the Python core exactly')
    return 0


if __name__ == '__main__':
    sys.exit(main())
