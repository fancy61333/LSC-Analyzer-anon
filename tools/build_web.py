# -*- coding: utf-8 -*-
"""Assemble the single-file web build of LSC Analyzer.

Why a web build at all
----------------------
PyInstaller cannot cross-compile and Qt for Android is a research project of
its own, so the browser is the only target that runs on Android, iOS, macOS and
Windows from one artefact. Everything is inlined into one HTML file: no server,
no install, no network. It can be mailed to a phone, opened from a file manager,
or dropped on any static host.

Two modes
---------

    python tools/build_web.py             private: the inventory is embedded
    python tools/build_web.py --public    public : no inventory; the user loads
                                          a copy they are entitled to use

The embedded inventory is packed exactly like the desktop bundle
(zlib, see tools/pack_inventory.py): compressed, not encrypted. That is the
same protection the .exe already has and no more, which is why the mode that
leaves the building omits it entirely.

    python tools/build_web.py --embed-bands

writes the corpus band cut-points into the file. They belong to the reference
corpus and are not published, so this is off by default; use it only for a copy
that stays on your own machines.

Run from the project root.
"""

import base64
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'core'))

import pack_inventory  # noqa: E402

WEB_SRC = os.path.join(ROOT, 'web', 'src')
DATA = os.path.join(ROOT, 'data')
VERSION = 'v1.0.0'

PLACEHOLDER_CORE = '/*__CORE_JS__*/'
PLACEHOLDER_EMBED = '/*__EMBED__*/'
PLACEHOLDER_APP = '/*__APP_JS__*/'

# shipped next to every build: makes the page installable when it is served
SITE_FILES = ['manifest.json', 'sw.js', 'icon.svg']


def read(path):
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def write(path, text):
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    return os.path.getsize(path)


def script_safe(js):
    """A '</script' inside an inlined script would end the tag early."""
    return js.replace('</script', '<\\/script')


def embed_inventory():
    """zlib(base64) of the packed payload, minus the file magic."""
    src = os.path.join(DATA, 'char_inventory.csv')
    if not os.path.exists(src):
        sys.stderr.write(
            'ERROR: %s not found.\n'
            'The graded inventory is not distributed with the repository. '
            'Place the file in data/ before a private build, or pass --public.\n'
            % src)
        return None
    chars, levels = pack_inventory.read_csv(src)
    payload, _blob = pack_inventory.pack(chars, levels)
    return len(chars), base64.b64encode(pack_inventory.zlib.compress(payload, 9)).decode('ascii')


def read_band_cuts():
    import lsc
    bands = lsc.load_reference_bands(os.path.join(DATA, 'corpus_frozen.csv'))
    return bands['cuts'] if bands else None


def variant_table():
    """The two-column body of variant_map.tsv, without the provenance header.

    The header lines are useful in the repository and the desktop bundle, but
    inlined into a page they are just weight and noise - the table itself is
    what the normaliser needs.
    """
    lines = []
    for line in read(os.path.join(DATA, 'variant_map.tsv')).splitlines():
        if not line or line.startswith('#'):
            continue
        parts = line.split('\t')
        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
            lines.append(line)
    return '\n'.join(lines)


def assemble(public, embed_bands):
    html = read(os.path.join(WEB_SRC, 'index.html'))
    core = read(os.path.join(WEB_SRC, 'lsc.js'))
    app = read(os.path.join(WEB_SRC, 'app.js'))
    variant = variant_table()

    n_chars = 0
    inv_b64 = None
    if not public:
        got = embed_inventory()
        if got is None:
            return None
        n_chars, inv_b64 = got

    cuts = None
    if embed_bands:
        cuts = read_band_cuts()
        print('bands     : cut-points embedded (%s)' % (cuts,))

    embed = {'inventory': inv_b64, 'variantMap': variant, 'bands': cuts}
    html = html.replace(PLACEHOLDER_CORE, script_safe(core))
    html = html.replace(PLACEHOLDER_EMBED,
                        'var LSC_EMBED = %s;' % json.dumps(embed, ensure_ascii=False))
    html = html.replace(PLACEHOLDER_APP, script_safe(app))
    return html, n_chars


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    public = '--public' in argv
    embed_bands = '--embed-bands' in argv
    out_arg = None
    for i, a in enumerate(argv):
        if a == '--out' and i + 1 < len(argv):
            out_arg = argv[i + 1]
    out_dir = os.path.abspath(out_arg) if out_arg else os.path.join(ROOT, 'dist')

    built = assemble(public, embed_bands)
    if built is None:
        return 2
    html, n_chars = built

    suffix = '-public' if public else ''
    name = 'LSC-Analyzer-web-%s%s.html' % (VERSION, suffix)
    target = os.path.join(out_dir, name)
    size = write(target, html)

    print('mode      : %s' % ('public (no inventory embedded)' if public
                              else 'private (inventory embedded, compressed)'))
    if not public:
        print('inventory : embedded')
    print('written   : %s (%d bytes)' % (target, size))

    # a deployable copy: index.html + the PWA files, ready for any static host
    site = os.path.join(out_dir, 'web-public' if public else 'web-private')
    write(os.path.join(site, 'index.html'), html)
    for f in SITE_FILES:
        shutil.copyfile(os.path.join(WEB_SRC, f), os.path.join(site, f))
    print('site      : %s (index.html + %s)' % (site, ', '.join(SITE_FILES)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
