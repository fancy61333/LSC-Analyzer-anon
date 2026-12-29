LSC Analyzer v1.0.0
====================

A standalone implementation of the LyraScalaChinese index (LSC) and its
length-independent variant LSC_char for classical Chinese poetry.

This package is what is sent when the software is requested during peer
review. It carries no author name, no affiliation and no contact address on
purpose: the review is masked, so identifying information has been left out
rather than removed by accident. Nothing in it has been made anonymous by
deletion - simply, nothing here ever carried those details.


What is in here
---------------

  windows/LSC-Analyzer-Windows-v1.0.0.zip
      Windows 10 / 11. Unzip and run LSC-Analyzer.exe. No Python installation
      is needed.

  macos/LSC-Analyzer-mac-source-<date>-public.zip
      Sources for building on a Mac. Unzip, then run ./build_macos.sh.
      PyInstaller cannot cross-compile, so the .app has to be produced on a
      Mac; the .app is not in this package for that reason. macOS users who
      only want to score a text should use the browser build below, which
      needs no building at all.

  browser/LSC-Analyzer-web-v1.0.0-public.html
      One self-contained file. Open it in any browser on any system -
      Windows, macOS, Linux, Android, iOS. No server, no installation. On a
      phone or tablet, "Add to Home screen" gives it an icon and lets it run
      offline.

The three are the same scoring code. core/lsc.py is the desktop core and
web/src/lsc.js is the browser core; tools/verify_web.py runs both over the
82-poem reference set and reports zero differences, so a score does not depend
on which build produced it.


What is not in here, and why
----------------------------

The build starts with no graded character inventory loaded. The status line
says so and Analyze stays disabled until one is loaded. Use "Load inventory..."
and point the application at a copy you are entitled to use, in either of two
forms:

  - a CSV with char,level_value columns, or
  - the packed .bin form written by tools/pack_inventory.py.

The inventory used in the associated study derives from prior work of the
research group that owns it and is subject to that group's intellectual-
property position. It is therefore not ours to redistribute, and no copy of
it - plain text, packed, or otherwise - appears in this package, in the
repository, or in any release asset. Requests for it should go to the owning
group, not to us.

For the same class of reason the per-poem figures of the 82-poem reference
corpus are not distributed: those are results of the associated study and are
not published yet. The corpus-relative band is read from those files and is
therefore unavailable here. Every other measure - LSC, ACD*, HDCR, OOVR, TL*,
LSC_char and the per-character profile - works as soon as an inventory is
loaded.


Verifying the build
-------------------

From a source checkout:

  python tools/pack_inventory.py            # private: packs the inventory
  python tools/pack_inventory.py --public   # public : packs nothing
  python tools/build_web.py --public        # browser build, no inventory
  python tools/verify_web.py                # browser core vs Python core

tools/audit_leak.py re-checks a finished archive for inventory content and for
author-identifying strings. It was run on every asset in this package.

MIT licensed.
