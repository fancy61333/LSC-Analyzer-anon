# LSC Analyzer

**A Character-Level Text Profiling Tool for Classical Chinese Poetry**

LSC Analyzer is a standalone desktop and browser application that computes the
**LyraScalaChinese (LSC)** for classical Chinese poetry — a character-level
profile of how demanding a text is, relative to a graded character inventory.

> LSC measures character-level textual demand. It does not estimate overall
> readability, literary difficulty, or individual learner proficiency.

The LSC Analyzer is publicly available in an anonymized repository to facilitate
reproducibility and further research.

---

## Scope of this repository

This repository distributes the scoring code, the application, and a limited
set of public evaluation inputs. It does **not** distribute the graded character
inventory or the expert reference data used in the associated study.

| Not included | Reason |
|---|---|
| **The graded character inventory** (`char_inventory.csv` / `.bin`) | It derives from prior work of the research group and is subject to that group's intellectual-property position; it is not ours to redistribute as an open data file. No copy of it — plain-text, packed, or otherwise — is included here. |
| **Expert ratings and reference data** (`reference.json`, gold pair directions, reference scores) | These are internal evaluation materials and are not part of the public release. |
| **Raw model responses and internal result archives** | These may contain derived evaluation information and are retained for internal analysis rather than public distribution. |

The application starts with no inventory loaded. The status line says so and
*Analyze* stays disabled until you load one. Use **Load inventory …** and point
the application at a `char,level_value` CSV you are entitled to use. A
researcher holding the inventory can load it into the distributed build and
reproduce the reported analyses in full.

Nothing is withheld about *how* the score is computed: every constant and weight
is readable in `core/lsc.py`. What is withheld is one input asset and the
unpublished expert-reference materials.

---

## Public pairwise evaluation data

To support inspection and partial reproduction of the LLM evaluation, the
repository includes the 17 normalized poem passages used as model inputs and
the complete set of 136 unordered poem pairs.

Location: [`data/llm_pairwise/`](data/llm_pairwise/)

The release contains poem texts, anonymous poem IDs, pair identifiers, and the
three prompt-condition specifications (Direct, Criteria, and Grade). Each
unordered pair can be presented in both A/B orders for bidirectional evaluation.

The public files do **not** contain expert judgments, gold pair directions,
character-grade assignments, model outputs, or the internal reference files
used to calculate agreement scores. The Grade prompt is documented, but its
character-level grade sequences must be supplied by a researcher who is
authorized to use the inventory.

The poems are classical texts reproduced as normalized model inputs; punctuation
has been removed. The data package is therefore an input release, not a release
of the study's evaluation labels or full private evaluation corpus.

See [`data/llm_pairwise/README.md`](data/llm_pairwise/README.md) for the data
schema and scope.

---

## What it does

```
input poem
   -> character normalisation (CJK ideographs only; punctuation, digits,
      whitespace and latin characters removed)
   -> glyph normalisation (traditional / non-standard forms -> standard form)
   -> matching against a graded character inventory
   -> component measures: ACD*  /  HDCR  /  OOVR  /  TL*
   -> LSC
   -> character profile (+ corpus-relative band, when a reference corpus
      is present)
   -> CSV export
```

Features:

- **Single text** — paste a poem, press *Analyze*
- **Batch input** — load `.txt` (one poem per file) or `.csv` (`title`, `text` columns)
- **Metrics panel** — LSC, ACD\*, HDCR, OOVR, TL\*, N, LSC_char, corpus band
- **Character profile** — every character tagged and colour-coded
- **CSV export** — UTF-8 with BOM, opens cleanly in Excel
- **Disclaimer** — the scope statement is fixed at the bottom of the interface

The definitions of the component measures, the weighting scheme and the band
boundaries belong to the associated study and are not restated here. This
repository documents the tool, not the method.

---

## Included files

| Path | Content |
|---|---|
| `core/lsc.py` | Scoring core (all constants and weights) |
| `gui/app.py` | Desktop application (PySide6) |
| `web/src/` | JavaScript port of the scoring core + browser UI |
| `samples/sample_poems.csv` | Public-domain sample poems in batch-input format |
| `data/llm_pairwise/` | Public normalized poem inputs, 136 unordered pair IDs, and prompt specifications; no expert labels or grade inventory |
| `tools/` | Build, web-assembly and leak-audit helpers |
| `tests/` | Regression and consistency tests (require the withheld assets; otherwise SKIP) |
| `build_*.bat`, `build_macos.sh`, `LSC-Analyzer.spec` | Build scripts |
| `LICENSE`, `CITATION.cff` | MIT licence and citation metadata |

---

## Building from source

### Desktop (Python + PySide6)

```bash
pip install pyinstaller pyside6
python tools/pack_inventory.py --help     # inventory packing helper
```

Build scripts stage only the code and the glyph-normalisation table; they fail
if the inventory or the reference corpus is found in a distributed archive:

```bat
build_windows_public.bat          REM Windows
```

```bash
./build_macos.sh --public         # macOS
```

### Browser build (Android, iOS, ChromeOS)

`tools/build_web.py` assembles the `web/` sources into one self-contained HTML
file — no server-side code, no install step, works offline once loaded:

```bash
python tools/build_web.py --public   # no inventory embedded
python tools/verify_web.py           # JS core vs Python core check
```

Serve a build on your own Wi-Fi to use it on a phone:

```bash
python tools/serve_web.py
```

---

## Tests

The tests validate the implementation against the reference corpus and therefore
need the withheld assets; in a public clone they report `SKIPPED`:

```bash
python tests/regression_82.py
python tests/test_bands.py
python tests/test_coefficients.py
python tests/test_inventory_pack.py
python tools/verify_web.py
```

---

## Licence and citation

The application is released for research use under the MIT licence (`LICENSE`). The
graded character inventory is **not** covered by that licence: it is not
distributed with the software in any form, and the MIT grant applies to the code
only. See `CITATION.cff` for citation metadata.

**Disclaimer (displayed in the application interface):**

> LSC measures character-level textual demand. It does not estimate overall
> readability, literary difficulty, or individual learner proficiency.
