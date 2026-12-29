# -*- coding: utf-8 -*-
"""Package a source snapshot for building on macOS.

PyInstaller cannot cross-compile, so a Mac needs the sources. Three shapes:

    python tools/make_mac_source.py                sources + inventory + corpus
    python tools/make_mac_source.py --public       sources only
    python tools/make_mac_source.py --inventory    inventory + corpus only

Output: dist/LSC-Analyzer-mac-source-YYYYMMDD.zip
        dist/LSC-Analyzer-mac-source-YYYYMMDD-public.zip
        dist/LSC-Analyzer-mac-inventory-YYYYMMDD.zip

The default archive carries the graded inventory and the reference corpus. It is
for your own machines only: do not upload it, do not mail it to a reviewer, do
not attach it to anything public.

The other two exist so the two halves can travel separately. `--public` is safe
to hand to anybody - it builds the public profile, which starts without an
inventory and asks the user to load one. `--inventory` is the part that has to
stay private; send it over a channel you control and drop it into the same
data/ directory before running ./build_macos.sh, which then produces the full
build. Splitting the trip does not remove the need to move the inventory, it
only keeps it out of the archive that travels the public leg.

Run from the project root.
"""

import datetime
import os
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))

# tracked nowhere on purpose, but needed for a full local build
EXTRA = [
    os.path.join('data', 'char_inventory.csv'),
    os.path.join('data', 'corpus_frozen.csv'),
    os.path.join('data', 'poems_82_text.csv'),
    os.path.join('data', 'titles_82.tsv'),
]

TOP = 'LSC-Analyzer'


def tracked_files():
    out = subprocess.run(['git', 'ls-files'], cwd=ROOT,
                         stdout=subprocess.PIPE, check=True)
    return sorted(out.stdout.decode('utf-8').split('\n'))


# Kept out of the archive that may be handed to somebody:
#
#   docs/          working notes. The takedown draft names the author, the
#                  corpus notes quote figures that are not published.
#   these tools/   scratch scripts left over from the study. They hard-code
#                  per-poem figures, the band cut-points and the rejected
#                  weightings - results that have not been reported yet. They
#                  live in this repository only because it is private.
#
# Keep the list in step with the public tree, and rely on the check at the end
# of main() to catch anything that gets added here and forgotten there.
INTERNAL = [
    'docs/',
    'tools/robustness.py',
    'tools/probe_precision.py',
    'tools/probe_couplets.py',
    'tools/verify_two.py',
    'tools/fix_two_poems.py',
    'tools/fix_excerpt82.py',
    'tools/scan_local_text.py',
    'tools/match_82_text.py',
]

# Values that must not appear in anything that leaves your hands. File *names*
# are fine - the scripts have to be able to refer to the data files - so these
# are all figures and identities.
#
# They live in tools/_audit_keywords.txt (one per line, '#' comments), which
# .gitignore keeps out of the repository. That file is not decoration: printing
# the blocklist here would publish the very numbers and names it exists to
# catch, and this repository may be published after the embargo.
KEYWORD_FILE = 'tools/_audit_keywords.txt'

SCANNABLE = ('.py', '.md', '.sh', '.tsv', '.txt', '.yml', '.cff', '.spec',
             '.bat', '.csv', '.js', '.html', '.json')

SELF = 'tools/make_mac_source.py'


def load_forbidden():
    path = os.path.join(ROOT, KEYWORD_FILE)
    if not os.path.exists(path):
        sys.stderr.write(
            '!! %s is missing, so the leak scan would check nothing and would\n'
            '!! report a clean result for the wrong reason. Create it (one\n'
            '!! value per line) before trusting any "clean" from this script.\n'
            % KEYWORD_FILE)
        return None
    with open(path, encoding='utf-8') as fh:
        return [ln.strip() for ln in fh if ln.strip() and not ln.startswith('#')]


def is_internal(rel):
    for prefix in INTERNAL:
        if rel == prefix.rstrip('/') or rel.startswith(prefix):
            return True
    return False


def scan(text, name):
    low = text.lower()
    return [w for w in FORBIDDEN if w.lower() in low]


FORBIDDEN = []


def main():
    global FORBIDDEN
    args = sys.argv[1:]
    public = '--public' in args
    inventory_only = '--inventory' in args

    forbidden = load_forbidden()
    if forbidden is None:
        return 2
    FORBIDDEN = forbidden

    if public and inventory_only:
        sys.stderr.write('pick one: --public or --inventory\n')
        return 2

    stamp = datetime.date.today().strftime('%Y%m%d')
    out_dir = os.path.join(ROOT, 'dist')
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    if inventory_only:
        target = os.path.join(out_dir, 'LSC-Analyzer-mac-inventory-%s.zip'
                              % stamp)
    elif public:
        target = os.path.join(out_dir, 'LSC-Analyzer-mac-source-%s-public.zip'
                              % stamp)
    else:
        target = os.path.join(out_dir, 'LSC-Analyzer-mac-source-%s.zip' % stamp)

    if os.path.exists(target):
        os.remove(target)

    if inventory_only:
        names = []
    else:
        names = [n for n in tracked_files()
                 if n.strip() and not (public and is_internal(n))]

    written = 0
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel in names:
            src = os.path.join(ROOT, rel)
            if not os.path.isfile(src):
                continue
            z.write(src, '%s/%s' % (TOP, rel.replace('\\', '/')))
            written += 1
        if not public:
            for rel in EXTRA:
                src = os.path.join(ROOT, rel)
                if os.path.exists(src):
                    z.write(src, '%s/%s' % (TOP, rel.replace('\\', '/')))
                    written += 1
                elif inventory_only:
                    print('warning: %s missing, skipped' % rel)

    print('written   : %s (%d files, %d bytes)'
          % (target, written, os.path.getsize(target)))

    if public:
        dirty = []
        with zipfile.ZipFile(target) as z:
            for n in z.namelist():
                if not n.endswith(SCANNABLE):
                    continue
                if n.endswith(SELF):
                    continue      # this file carries the list it checks against
                hits = scan(z.read(n).decode('utf-8', 'replace'), n)
                if hits:
                    dirty.append((n, hits))
        if dirty:
            for n, hits in dirty:
                print('LEAK      : %s -> %s' % (n, ', '.join(hits)))
            print('refusing to leave this archive on disk')
            os.remove(target)
            return 1

    if inventory_only:
        print('contents  : the graded inventory and the reference corpus')
        print('reminder  : private. Drop it into data/ on the Mac before '
              './build_macos.sh')
    elif public:
        print('contents  : committed sources only; no docs/, no inventory, '
              'no corpus')
        print('note      : builds the public profile - it starts without an '
              'inventory')
    else:
        print('contents  : committed sources + docs/ + the local data files')
        print('reminder  : carries the inventory and the reference corpus - '
              'your own machines only')
    return 0


if __name__ == '__main__':
    sys.exit(main())
