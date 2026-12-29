#!/usr/bin/env python3
"""Serve a built web version on the LAN so a phone can open it.

The Android route is a browser build, so it needs somewhere to live. Publishing
it somewhere public is not an option for the build that carries the graded
inventory, so this serves it from your own machine instead: nothing leaves the
Wi-Fi network, and closing the terminal takes it down.

    python tools/serve_web.py                 # the build with the inventory
    python tools/serve_web.py --public        # the inventory-free build
    python tools/serve_web.py --port 8080

Then open the printed address in the phone's browser. In Chrome on Android,
"Add to Home screen" turns it into a tile that looks like an app; the service
worker lets it keep working when you are offline afterwards.
"""

import argparse
import functools
import http.server
import os
import socket
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, 'dist')


def lan_ip():
    """Best guess at this machine's address on the local network."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        return s.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--public', action='store_true',
                    help='serve the inventory-free build instead')
    ap.add_argument('--port', type=int, default=8000)
    args = ap.parse_args()

    folder = os.path.join(DIST, 'web-public' if args.public else 'web-private')
    if not os.path.isfile(os.path.join(folder, 'index.html')):
        sys.stderr.write('Nothing to serve at %s\n' % folder)
        sys.stderr.write('Run tools/build_web.py first.\n')
        return 1

    class NoStore(http.server.SimpleHTTPRequestHandler):
        # SimpleHTTP sends no revalidation hints, so a phone would happily keep
        # serving yesterday's copy after a rebuild.
        def end_headers(self):
            self.send_header('Cache-Control', 'no-store')
            super().end_headers()

        def log_message(self, fmt, *a):
            # One line per request looks harmless until the server is started
            # from a launcher that never drains the pipe: the buffer fills,
            # the write blocks, and every request afterwards hangs and returns
            # an empty reply. Only chatter when someone is watching.
            try:
                if not sys.stderr.isatty():
                    return
                sys.stderr.write('%s %s\n' % (self.address_string(), fmt % a))
            except (OSError, ValueError, AttributeError):
                pass

    handler = functools.partial(NoStore, directory=folder)

    addr = lan_ip()
    print()
    print('Serving  : %s' % ('public build (no inventory)' if args.public
                             else 'private build (inventory embedded)'))
    print('Folder   : %s' % folder)
    print()
    print('On this computer : http://127.0.0.1:%d/' % args.port)
    print('On your phone    : http://%s:%d/' % (addr, args.port))
    print()
    print('The phone has to be on the same Wi-Fi. Ctrl+C stops the server.')
    print()
    sys.stdout.flush()

    srv = http.server.ThreadingHTTPServer(('0.0.0.0', args.port), handler)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print('\nStopped.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
