# -*- coding: utf-8 -*-
"""
LSC Analyzer — scoring core (spec 1.0.2)

LSC = LyraScalaChinese

Only the measures the manuscript reports are exposed: LSC, its four components
(ACD*, HDCR, OOVR, TL*), N, LSC_char and the corpus-relative band. An earlier
build also carried an inverse display score (100 - LSC); it was dropped
because the manuscript does not report it.

    ACD*  = (ACD - 1) / 5
    TL*   = min(ln(N+1) / ln(N_ref_max+1), 1),   N_ref_max = 317
    LSC      = 100 * (0.45*ACD* + 0.25*HDCR + 0.20*OOVR + 0.10*TL*)
    LSC_char = 100 * (0.50*ACD* + 0.278*HDCR + 0.222*OOVR)

The LSC weights are applied directly: 0.45 / 0.25 / 0.20 / 0.10. (Earlier
builds reached the character layer through 0.90 x (0.50 / 0.278 / 0.222),
which expands to 0.45 / 0.2502 / 0.1998; the difference is < 0.003 LSC points
but it is not "exact", so it was removed.)

LSC_char is the character-only variant: the same three character-layer terms
carried on their own 0-100 scale, with the length term left out. It answers
"how hard is this text's vocabulary, independently of how long the text is",
and it is reported alongside LSC so the two can be read against each other.

Because 0.278 / 0.222 are 3-dp printings of 0.277778 / 0.222222,
LSC = 0.90*LSC_char + 10*TL* holds only approximately; LSC itself is
computed from the 0.45 / 0.25 / 0.20 / 0.10 weights alone.
"""

import csv
import math
import os
import struct
import zlib

# ---------------------------------------------------------------------------
# Frozen constants (spec 1.0.2 — do not change without a version bump)
# ---------------------------------------------------------------------------
SPEC_VERSION = '1.0.2'      # algorithm spec - bump it whenever a constant moves
RELEASE_VERSION = '1.0.0'   # version label of the distributed build

W_ACD = 0.45      # LSC weight of ACD*
W_HDCR = 0.25     # LSC weight of HDCR
W_OOVR = 0.20     # LSC weight of OOVR
W_LEN = 0.10      # LSC weight of TL*
W_CHAR = W_ACD + W_HDCR + W_OOVR   # 0.90 — the character layer's total share

# LSC_char: the same three character-layer terms renormalised over 0.90, so
# that the character layer alone spans the full 0-100 scale.
W_CHAR_ACD = 0.50
W_CHAR_HDCR = 0.278
W_CHAR_OOVR = 0.222

OOV_VALUE = 6     # numeric value assigned to a character outside the inventory
ACD_MIN = 1.0     # ACD normalisation floor (level value of the easiest band)
ACD_SPAN = 5.0    # ACD normalisation span (6 - 1)
N_REF_MAX = 317   # reference maximum length; denominator of TL*

HDCR_LEVELS = (4, 5)   # 丁 + 戊 count as high-difficulty characters

LEVEL_LABEL = {1: 'A', 2: 'B', 3: 'C', 4: 'D', 5: 'E', OOV_VALUE: 'OOV'}
LEVEL_NAME = {1: '甲级', 2: '乙级', 3: '丙级', 4: '丁级', 5: '戊级', OOV_VALUE: '超纲'}

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_INVENTORY = os.path.join(HERE, '..', 'data', 'char_inventory.csv')
# what the released bundles actually carry - see tools/pack_inventory.py
DEFAULT_INVENTORY_PACKED = os.path.join(HERE, '..', 'data', 'char_inventory.bin')
DEFAULT_REFERENCE = os.path.join(HERE, '..', 'data', 'corpus_frozen.csv')
DEFAULT_VARIANT_MAP = os.path.join(HERE, '..', 'data', 'variant_map.tsv')

_INVENTORY_MAGIC = b'LSCN1'


class InventoryMissing(Exception):
    """No graded character inventory is available.

    The inventory is not distributed with the software - see the "What is not
    included" section of the README. A public bundle therefore starts empty and
    the user has to point the application at a copy they are entitled to use.
    """


def find_inventory():
    """Path of the first inventory file that exists, or None.

    Packed blob first (what a private bundle carries), raw CSV second (what a
    research checkout has). Neither is present in a public build.
    """
    for p in (DEFAULT_INVENTORY_PACKED, DEFAULT_INVENTORY):
        if os.path.exists(p):
            return p
    return None


def load_inventory(path=None):
    """Load the graded character inventory: char -> level value (1..5).

    Accepts either form:
      * a packed, compressed blob (`char_inventory.bin`) - what a private
        bundle carries, produced by tools/pack_inventory.py;
      * the raw CSV (`char_inventory.csv`) - the research source file,
        deliberately not distributed.

    With no argument the packed blob is preferred and the CSV is the fallback,
    so the same code path works in a source checkout and in a frozen bundle.
    Raises InventoryMissing when neither is present, which is the normal state
    of a public build.
    """
    if path is None:
        path = find_inventory()
        if path is None:
            raise InventoryMissing(
                'No graded character inventory found.\n\n'
                'LSC Analyzer is distributed without one. Supply a copy you '
                'are entitled to use: a CSV with char,level_value columns, or '
                'the packed .bin form written by tools/pack_inventory.py.')

    with open(path, 'rb') as f:
        head = f.read(5)

    if head == _INVENTORY_MAGIC:
        return _load_inventory_packed(path)

    inv = {}
    with open(path, 'r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            ch = (row.get('char') or '').strip()
            if not ch:
                continue
            try:
                inv[ch] = int(row['level_value'])
            except (TypeError, ValueError):
                continue
    return inv


def _load_inventory_packed(path):
    """Read the packed inventory blob written by tools/pack_inventory.py.

    Format: b'LSCN1' | zlib( uint32 n | uint32 chars_len | chars | n level
    bytes ). Compressed, not encrypted - see the note in tools/pack_inventory.py
    about what that does and does not guarantee.
    """
    blob = open(path, 'rb').read()
    if blob[:5] != _INVENTORY_MAGIC:
        raise ValueError('not a packed inventory: %s' % path)
    raw = zlib.decompress(blob[5:])
    n, chars_len = struct.unpack('>II', raw[:8])
    chars = raw[8:8 + chars_len].decode('utf-8')
    levels = raw[8 + chars_len:8 + chars_len + n]
    if len(chars) != n or len(levels) != n:
        raise ValueError('packed inventory is inconsistent: %s' % path)
    return dict(zip(chars, levels))


def load_variant_map(path=DEFAULT_VARIANT_MAP):
    """Glyph normalisation table: traditional / non-standard form -> standard form.

    Generated by tools/build_variant_map.py (from zhconv, zh-cn). Source glyphs
    that occur in the frozen reference corpus are excluded at build time, so the
    table can never move a graded figure. Missing file -> empty table.
    """
    vmap = {}
    if not os.path.exists(path):
        return vmap
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n')
            if not line or line.startswith('#'):
                continue
            parts = line.split('\t')
            if len(parts) != 2:
                continue
            src, dst = parts[0].strip(), parts[1].strip()
            if src and dst:
                vmap[src] = dst
    return vmap


def normalize(text, inventory=None, variant_map=None):
    """Strip punctuation, whitespace, digits and latin characters, then apply
    glyph normalisation.

    Two steps:
      1. keep CJK ideographs only (punctuation, latin, digits, spacing dropped);
      2. any character the inventory does not contain is looked up in the glyph
         table and replaced by its standard form (traditional -> simplified, and
         other established one-to-one mappings).

    Characters that are already in the inventory are left untouched, so a
    standard-form text is scored exactly as written. Variant forms that the
    reference corpus itself uses (峯, 邨, 敎 …) are deliberately not merged —
    see tools/build_variant_map.py and docs/corpus_provenance.md.
    """
    if inventory is None:
        inventory = load_inventory()
    if variant_map is None:
        variant_map = load_variant_map()

    out = []
    for ch in text or '':
        o = ord(ch)
        if not (0x4E00 <= o <= 0x9FFF or 0x3400 <= o <= 0x4DBF or 0xF900 <= o <= 0xFAFF):
            continue                       # punctuation, latin, digits, spaces
        if ch in inventory:
            out.append(ch)                 # standard form already
        else:
            out.append(variant_map.get(ch, ch))
    return ''.join(out)


def analyze(text, inventory=None, reference_bands=None):
    """Score one poem.

    Returns a dict with N, ACD, ACD*, HDCR, OOVR, TL*, LSC_char, LSC,
    the A-E / OOV character profile, and (if reference_bands given) the
    corpus-relative band.
    """
    if inventory is None:
        inventory = load_inventory()

    clean = normalize(text, inventory)
    n = len(clean)
    if n == 0:
        return {'error': 'empty text after normalisation'}

    level_sum = 0
    hd_count = 0
    oov_count = 0
    dist = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, OOV_VALUE: 0}
    profile = []

    for ch in clean:
        lv = inventory.get(ch, OOV_VALUE)
        level_sum += lv
        dist[lv] = dist.get(lv, 0) + 1
        if lv == OOV_VALUE:
            oov_count += 1
        elif lv in HDCR_LEVELS:
            hd_count += 1
        profile.append({'char': ch, 'level': lv, 'label': LEVEL_LABEL.get(lv, '?')})

    acd = level_sum / n
    acd_star = (acd - ACD_MIN) / ACD_SPAN
    hdcr = hd_count / n
    oovr = oov_count / n
    # TL* is a normalised index, so it saturates at 1. The clamp does not bind
    # for a text inside the reference range; it only stops texts longer than the
    # reference maximum from pushing the length term above its 10% weight.
    tl_star = min(math.log(n + 1) / math.log(N_REF_MAX + 1), 1.0)

    # weights applied directly (no intermediate rounding)
    char_share = W_ACD * acd_star + W_HDCR * hdcr + W_OOVR * oovr   # .45/.25/.20
    lsc = 100.0 * (char_share + W_LEN * tl_star)
    lsc_char = 100.0 * (W_CHAR_ACD * acd_star + W_CHAR_HDCR * hdcr
                         + W_CHAR_OOVR * oovr)

    result = {
        'N': n,
        'ACD': round(acd, 4),
        'ACD_star': round(acd_star, 4),
        'HDCR': round(hdcr, 4),
        'OOVR': round(oovr, 4),
        'TL_star': round(tl_star, 4),
        'LSC_char': round(lsc_char, 2),
        'LSC': round(lsc, 2),
        'char_distribution': {LEVEL_LABEL[k]: v for k, v in dist.items() if v},
        'profile': profile,
        'text_normalized': clean,
    }

    if reference_bands:
        # compare on the published two-decimal scale: the cut-points are read
        # off the frozen LSC column, which is itself rounded to two decimals
        result['corpus_band'] = band_of(round(lsc, 2), reference_bands)
    return result


def load_reference_bands(path=DEFAULT_REFERENCE):
    """Cut-points of the five corpus bands, taken from the frozen assignment.

    The bands are read off the frozen `final_band` column rather than being
    recomputed as quantiles, because the reference grouping is not five equal
    fifths: the group sizes differ slightly. Band k therefore covers every LSC
    from its own lower bound up to the lower bound of band k+1.

    The cut-points are not hard-coded here. They belong to the reference corpus,
    which is not distributed with this software; with no reference file the band
    is simply left unset and every other measure still works.

    Reproducing the frozen banding is asserted by tests/test_bands.py.
    """
    rows = []
    with open(path, 'r', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            if (row.get('in_poetry_corpus') or '').strip() != 'Y':
                continue
            if (row.get('is_duplicate') or '').strip() == 'Y':
                continue
            rows.append(row)

    by_band = {}
    for row in rows:
        try:
            b = int(str(row.get('final_band') or '').strip())
            gp = float(row['LSC'])
        except (TypeError, ValueError):
            continue
        by_band.setdefault(b, []).append(gp)

    if len(by_band) >= 5:
        sizes = {b: len(v) for b, v in sorted(by_band.items())}
        cuts = [min(by_band[b]) for b in sorted(by_band) if b >= 2]
        allgp = sorted(g for v in by_band.values() for g in v)
        return {'cuts': cuts, 'min': allgp[0], 'max': allgp[-1],
                'n': len(allgp), 'sizes': sizes,
                'scheme': 'frozen-band-lower-bound'}

    # fallback for a corpus file without the frozen band column
    gps = sorted(float(r['LSC']) for r in rows if r.get('LSC'))
    if len(gps) < 5:
        return None
    k = len(gps) // 5
    return {'cuts': [gps[i * k] for i in range(1, 5)], 'min': gps[0],
            'max': gps[-1], 'n': len(gps), 'sizes': {},
            'scheme': 'equal-quantile-fallback'}


def band_of(lsc, bands):
    """Corpus-relative band 1 (easiest) .. 5 (hardest)."""
    if not bands:
        return None
    for i, c in enumerate(bands['cuts'], start=1):
        if lsc < c:
            return i
    return 5


DISCLAIMER = (
    "LSC measures character-level textual demand. It does not estimate overall "
    "readability, literary difficulty, or individual learner proficiency."
)


if __name__ == '__main__':
    inv = load_inventory()
    bands = load_reference_bands()
    demo = "白日依山尽，黄河入海流。欲穷千里目，更上一层楼。"
    r = analyze(demo, inv, bands)
    print("诗     :", demo)
    print("字级标注:", ' '.join(f"{p['char']}[{p['label']}]" for p in r['profile']))
    print("-" * 60)
    print(f"N      (字数)   : {r['N']}")
    print(f"ACD    (平均字级): {r['ACD']}")
    print(f"ACD*   (归一)   : {r['ACD_star']}")
    print(f"HDCR   (高难字) : {r['HDCR']:.2%}")
    print(f"OOVR   (超纲字) : {r['OOVR']:.2%}")
    print(f"TL*    (长度)   : {r['TL_star']}")
    print(f"LSC_char       : {r['LSC_char']}")
    print(f"LSC            : {r['LSC']}")
    print(f"Corpus band     : Band {r.get('corpus_band')}")
    print("字级分布:", r['char_distribution'])
    print("-" * 60)
    print(DISCLAIMER)
