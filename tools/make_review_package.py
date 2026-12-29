"""Assemble the package that is sent when the software is requested.

The manuscript says the software is available from the authors on reasonable
request, so a request will arrive and something has to be sent. This builds
that something: one archive holding all three platform builds, with the
repository URL blanked out of the text files, because the URL carries the
GitHub account name and would undo a masked review the moment it was opened.

It does not add the graded inventory. The inventory is not ours to
redistribute - see docs/availability_statement.md - so the distributed build
starts with no inventory loaded and says so on screen.

    python tools/make_review_package.py

Output: dist/LSC-Analyzer-<version>-review.zip
Then:   python tools/audit_leak.py --public dist/...-review.zip
        python tools/scan_identity.py      dist/...-review.zip
"""

import datetime
import glob
import os
import re
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, 'dist')

VERSION = 'v1.0.0'

# Any GitHub URL, whatever the account. Matching generically keeps the account
# name out of this file, which matters: this file is committed.
URL_RE = re.compile(rb'https?://github\.com/[A-Za-z0-9_./-]*')
URL_PLACEHOLDER = b'<repository URL withheld during masked review>'

# Text members are rewritten; binaries are left byte-identical.
TEXT_EXT = ('.md', '.cff', '.txt', '.py', '.sh', '.yml', '.json', '.html',
            '.spec', '.bat', '.tsv', '.csv')

README_SRC = os.path.join(ROOT, 'docs', 'review_package_readme.txt')


def find_asset(pattern):
    """Newest match in dist/, so a stale asset is not silently reused."""
    hits = glob.glob(os.path.join(DIST, pattern))
    if not hits:
        return None
    return max(hits, key=os.path.getmtime)


def rewrite_text(data):
    return URL_RE.sub(URL_PLACEHOLDER, data)


def copy_scrubbed(src_zip, out_zip, arc_prefix, member_prefix):
    """Copy a zip, blanking repository URLs in its text members."""
    n_text = 0
    n_urls = 0
    with zipfile.ZipFile(src_zip) as src, \
            zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            data = src.read(info)
            if info.filename.lower().endswith(TEXT_EXT):
                n_text += 1
                n_urls += len(URL_RE.findall(data))
                data = rewrite_text(data)
            dst.writestr(info, data)
    return n_text, n_urls


def main(argv=None):
    assets = [
        ('windows', 'LSC-Analyzer-Windows-%s.zip' % VERSION, 'windows'),
        ('browser', 'LSC-Analyzer-web-%s-public.html' % VERSION, 'browser'),
        ('macos', 'LSC-Analyzer-mac-source-*-public.zip', 'macos'),
    ]

    plan = []
    for label, pattern, folder in assets:
        path = find_asset(pattern)
        if path is None:
            sys.stderr.write('!! missing asset: dist/%s\n' % pattern)
            return 2
        plan.append((label, path, folder))

    stamp = datetime.date.today().strftime('%Y%m%d')
    top = 'LSC-Analyzer-%s-review' % VERSION
    out = os.path.join(DIST, top + '.zip')
    tmp = os.path.join(DIST, '_scrub_%s' % stamp)
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)

    total_urls = 0
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as dst:
        dst.writestr('%s/README.txt' % top,
                     open(README_SRC, encoding='utf-8').read())
        for label, path, folder in plan:
            arc = '%s/%s/%s' % (top, folder, os.path.basename(path))
            if path.lower().endswith('.zip'):
                scrubbed = os.path.join(tmp, folder + '.zip')
                n_text, n_urls = copy_scrubbed(path, scrubbed, arc, folder)
                total_urls += n_urls
                print('  %-8s %-52s %d url(s) blanked in %d text member(s)'
                      % (folder, os.path.basename(path), n_urls, n_text))
                dst.write(scrubbed, arc)
            else:
                data = open(path, 'rb').read()
                n_urls = len(URL_RE.findall(data))
                total_urls += n_urls
                print('  %-8s %-52s %d url(s) blanked'
                      % (folder, os.path.basename(path), n_urls))
                dst.writestr(arc, rewrite_text(data))

    shutil.rmtree(tmp)
    print('written   : %s (%d bytes)' % (out, os.path.getsize(out)))
    print('urls      : %d blanked in total' % total_urls)
    print('')
    print('before sending it, run:')
    print('  python tools/audit_leak.py --public %s' % os.path.relpath(out, ROOT))
    print('  python tools/scan_identity.py      %s' % os.path.relpath(out, ROOT))
    return 0


if __name__ == '__main__':
    sys.exit(main())
