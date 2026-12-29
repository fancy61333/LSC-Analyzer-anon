# -*- coding: utf-8 -*-
"""Coefficient test: guard the two index definitions.

Two claims are asserted, both against the frozen reference corpus:

  1. LSC      = 100 * (0.45*ACD* + 0.25*HDCR + 0.20*OOVR + 0.10*TL*)
  2. LSC_char = 100 * (0.50*ACD* + 0.278*HDCR + 0.222*OOVR)

Claim 2 is the one worth guarding. LSC_char carries the three character-layer
terms on their own 0-100 scale, and it is computed from the coefficients above
rather than from an unrounded renormalisation over 0.90. The two agree to three
decimal places but not to the corpus's own rounding, so the coefficients are
fixed as written and the test fails if anyone reverts them.

Residuals are computed from the *text* (full-precision components), which is
what the shipped software does, so the tolerance is a hundredth of a point.
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, '..')
sys.path.insert(0, os.path.join(BASE, 'core'))
import lsc

from _skip import require
require('data/poems_82_text.csv', 'data/corpus_frozen.csv')

TOL = 0.011        # one hundredth of a LSC point

frozen = {}
with open(os.path.join(BASE, 'data', 'corpus_frozen.csv'), encoding='utf-8-sig') as f:
    for row in csv.DictReader(f):
        if row.get('in_poetry_corpus') == 'Y' and row.get('is_duplicate') == 'N':
            frozen[row['id']] = row

with open(os.path.join(BASE, 'data', 'poems_82_text.csv'), encoding='utf-8-sig') as f:
    texts = list(csv.DictReader(f))

inv = lsc.load_inventory()

worst = {'LSC': 0.0, 'LSC_char': 0.0, 'LSC_char_renorm': 0.0}
for t in texts:
    fr = frozen.get(t['id'])
    if fr is None:
        continue
    res = lsc.analyze(t['text'], inv)
    a, h, o = res['ACD_star'], res['HDCR'], res['OOVR']
    tl = res['TL_star']
    # recompute from full precision, not from the rounded dict
    char_share = lsc.W_ACD * (res['ACD'] - 1) / 5 + lsc.W_HDCR * h + lsc.W_OOVR * o
    worst['LSC'] = max(worst['LSC'],
                        abs(100.0 * (char_share + lsc.W_LEN * tl) - float(fr['LSC'])))
    worst['LSC_char'] = max(worst['LSC_char'],
                             abs(res['LSC_char'] - float(fr['LSC_char'])))
    renorm = 100.0 * (char_share / lsc.W_CHAR)
    worst['LSC_char_renorm'] = max(worst['LSC_char_renorm'],
                                    abs(renorm - float(fr['LSC_char'])))

print('LSC Analyzer spec %s - coefficient test' % lsc.SPEC_VERSION)
print('=' * 62)
print('poems                                  : %d' % len(texts))
print('LSC      vs reference column          : %.4f  (tol %.3f)'
      % (worst['LSC'], TOL))
print('LSC_char vs reference column (0.278/0.222) : %.4f  (tol %.3f)'
      % (worst['LSC_char'], TOL))
print('LSC_char via share/0.90 (must exceed tol)  : %.4f'
      % worst['LSC_char_renorm'])
print()

ok = (worst['LSC'] <= TOL
      and worst['LSC_char'] <= TOL
      and worst['LSC_char_renorm'] > TOL)

print('weights in use : LSC %.2f/%.2f/%.2f/%.2f | LSC_char %.3f/%.3f/%.3f'
      % (lsc.W_ACD, lsc.W_HDCR, lsc.W_OOVR, lsc.W_LEN,
         lsc.W_CHAR_ACD, lsc.W_CHAR_HDCR, lsc.W_CHAR_OOVR))
print('RESULT: %s' % ('COEFFICIENTS MATCH THE REFERENCE COLUMNS' if ok
                      else 'MISMATCH - see the residuals above'))
sys.exit(0 if ok else 1)
