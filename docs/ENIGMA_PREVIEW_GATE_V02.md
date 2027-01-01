# Enigma Preview gate v0.2 — change record (parser fix only)

**Date:** 2026-12-06
**Decision:** Mike picked "Yes, build v0.2 parser fix" on 2026-12-06
02:47 MST, after the v0.1 PhantomLint run (see
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-2026-12-06.md`).
**Scope:** Step 1 ONLY — the parser fix plus a re-run of the exact
36-doc PhantomLint subset for a before/after comparison. The
word-level OCR diff, object-level active-content check, and
metadata-as-boundary changes are later steps and are NOT in this
build, so the re-run measures the parser fix alone.
**Scope:** Local only, working tree only. No push, no PR, no merge, no
message to Austin/Iron, no touch to `pulpo-preview` or Pulpo1.0.
Nothing was run or cloned on this host from PhantomLint.
**Files changed:**
- `adapters/enigma.py` (modified) — ObjStm support, `cm` / text-line-
  matrix tracking, `/Length`-preferred stream slicing.
- `tests/test_enigma_parser_v02.py` (new) — 21 tests.
- `docs/ENIGMA_PREVIEW_GATE_V02.md` (this file).
- `tests/test_enigma_preview_gate.py` — UNCHANGED (all 23 v0.1 tests
  still pass unmodified, which pins that the parser rework did not
  change v0.1 behaviour on Tm-positioned documents).

## 1. Invariant / failure addressed

Two parser failures measured in the v0.1 PhantomLint run (36 docs),
both Verified with evidence in the run report, plus a third found
during the v0.2 re-run itself (see §4):

1. **Compressed object streams — 13/36 docs UNKNOWN (36%).**
   The v0.1 parser raised `compressed_object_stream_unsupported`
   on any file containing an ObjStm, which is what Word, LaTeX, and
   Chrome print produce by default. The gate failed closed (safe),
   but had no verdict at all on over a third of real PDFs.
2. **Off-page flood — 30,900 false findings (parser bug).** The v0.1
   parser tracked span position only via `Tm` and `Td` from (0,0)
   and ignored the `cm` operator, which is how virtually all real
   PDF producers position text, and it did not handle `T*`. `Td`
   moves accumulated across `BT` blocks, so parsed span x ran to
   19,616.5 and y to 17,269.6 on an A4 595×842 page — impossible
   coordinates — and nearly every span in a real PDF was flagged
   off-page. This was NOT a threshold problem: the 0.5 pt off-page
   tolerance is irrelevant when the coordinates are wrong.
3. **ObjStm duplicate numbers — 6/36 docs still UNKNOWN after the
   first v0.2 re-run.** The first version of `_expand_object_streams`
   raised `objstm_object_collision` on any object number present both
   directly and inside an ObjStm. Six real files do exactly that: a
   linearized PDF duplicates its first-page objects (once in an ObjStm
   near the start of the file, once as direct objects near the end —
   e.g. `2506.00418v1.pdf`: ObjStm at offset 94,832, direct revisions
   at offset ~3,405,562). The fix is last-revision-wins by file
   offset: an embedded object replaces a direct object only when its
   ObjStm appears later in the file than that direct object, and is
   skipped as stale otherwise — the same rule the direct-object scan
   already applies. A duplicate number inside one ObjStm header is
   still malformed and fails closed.

## 2. Authority gained, narrowed, or left unchanged

**Unchanged — Enigma gains no authority.** Same as v0.1: it issues
no permit, grants no execution, enrolls no credential, and cannot
reset a stop, alter a geofence, change a policy, or approve a
command. It is a check that returns a verdict and, on PASS /
PASS_WITH_BOUNDARIES only, a visible-only bundle. FAIL / UNKNOWN
hand onward no bundle. The Pulpo kernel still decides whether any
downstream action gets a permit. `UntrustedVisionBoundary.propose()`
returns `None` for every OCR observation Enigma produces, pinned
by the v0.1 tests (still passing unmodified).

## 3. Canonical state mutations

**None.** Same as v0.1: Enigma writes no canonical Pulpo state and
adds no router, executor, ledger, memory system, audit source, or
authority plane. The only durable write is the evidence finding
log, via the existing `core.journal.DurableJournal`. No new
canonical-state surface is introduced or exposed by the parser:
parsing is a read-only observation of the document bytes, and a
document that cannot be parsed reliably still fails closed
(UNKNOWN, held) instead of being silently misread.

## 4. Exact success and adversarial evidence

Commands run from the repo root on this host (pytest is not
installed here, so the stdlib runner was used):

- `python3 -m unittest tests.test_enigma_preview_gate tests.test_enigma_parser_v02 tests.test_vision_boundary tests.test_audio_boundary`
  — **52 tests, OK** (23 v0.1 Enigma + 21 v0.2 parser + 8
  vision/audio boundary, no regression).

What v0.2 changes, Verified at this commit on synthetic minimal
PDFs built in the new test file:

- **ObjStm:** a page dictionary stored in an ObjStm is found and
  its text extracted; the gate PASSes a clean ObjStm document. An
  OCG dictionary stored in an ObjStm resolves through an indirect
  `/OFF [300 0 R]` reference and its hidden text is flagged
  `hidden-layer-OCG`. A document whose page is in an ObjStm AND
  whose text is positioned via `cm` parses to the correct
  coordinates and PASSes.
- **cm / line matrix:** `q 1 0 0 1 100 50 cm` + `Tm(72,700)` lands
  a span at (172,750); a `2×` scale `cm` lands `Tm(72,350)` at
  (144,700); nested `cm` translations add; `Q` restores the CTM
  (the next span is unshifted); `Td` after `Tm` is relative to the
  line matrix; `T*` with `TL 12` moves to y−12 and without `TL`
  falls back to font_size×1.2; the `'` operator moves to the next
  line first, then shows text.
- **BT reset:** two `BT` blocks with the same `Td(72,720)` both
  land at (72,720) instead of accumulating to (144,1440).
- **Real-world shape:** three `q … cm … BT … Td … ET Q` blocks
  down a page all land inside the 612×792 box ((108,736),
  (108,722), (108,708)) and the gate PASSes with zero off-page
  findings — the shape that produced 1,310 false off-page findings
  per document in the v0.1 run.
- **Stream slicing:** `_stream_bytes` now prefers the exact
  `/Length` when it agrees with the layout, so a Flate stream whose
  compressed bytes end in `\r` is no longer corrupted by the
  delimiter strip; a wrong `/Length` falls back to the old `rfind`
  method. Pinned by a direct unit test.
- **Limits unchanged:** `MAX_PDF_BYTES` is still 10,485,760 and
  `MAX_PAGES` is still 50, pinned by test. The run report's
  recommendation to raise the 10 MiB limit is recorded, NOT applied
  here, so the re-run isolates the parser fix.

Adversarial cases (Verified at this commit):
- ObjStm with a header whose pair count is not `/N`, with bad
  Flate data, with an offset outside the stream, with `/N`
  missing, and with the same object number twice in one ObjStm
  header: each is UNKNOWN and held, with no bundle. A number
  present both directly and in an ObjStm is resolved
  last-revision-wins by file offset (§1.3), not UNKNOWN.
- The v0.1 suite (23 tests) passes unmodified, including the
  white-on-white / tiny / render-mode-3 / OCG / zero-width / bidi /
  metadata / malformed / oversized / no-OCR cases.

Two bugs were found and fixed by the tests during this build:
- The first `_expand_object_streams` edit placed the new top-level
  function in the middle of `extract_text_layer`, swallowing the
  rest of that function into it (syntax was valid, so only the
  test run would have caught the resulting `None` return). Fixed
  by moving the helper above `extract_text_layer`; the full suite
  now passes and the module's top-level definition list was
  verified by `ast`.
- A `%b` format in the new test builder needed bytes, not `str`.

### PhantomLint re-run (Dev VM, same 36-doc subset)

Method: the updated `adapters/enigma.py` (+ tests) were transferred
to the VM at `~/enigma-work/enigma-gate/` (md5 verified against this
host), unit tests re-run on the VM, then the EXACT same 36-doc
subset re-run with the SAME runner (`~/enigma-work/run_phantomlint.py`)
and SAME tool versions (Tesseract 5.3.4-1build5, Poppler `pdftoppm`
24.02.0 at 200 dpi) as the v0.1 run. Full per-doc results in
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v02-2026-12-06.md`.

Two v0.2 runs happened, and the table below holds the SECOND (final)
one. Run 1 (before the §1.3 collision fix) measured the parser fix
minus that fix: bad detected 24/30, bad missed 6/30, good 0 PASS
(2 FAIL, 2 PWB, 2 UNKNOWN), overall UNKNOWN 8/36, off-page findings
1,220 (down from 30,900 — the `cm` fix verified), ocr-layer 41,834
(up from 15,178 because 6 more docs parsed and the OCR diff is
unchanged), median 3.74 s/doc, total 273.5 s. Its 6 remaining
UNKNOWNs were all `objstm_object_collision` except `malicious_font`
(`bad_flate_stream`) and `2408.13940v3` (`pdf_too_large`) — that is
what §1.3 fixed. Run 1's results are archived on the VM as
`results-v02-run1.jsonl` / `summary-v02-run1.json`. The v0.1
baseline, for comparison: bad detected 21/30, bad missed 9/30 (all
parse UNKNOWN), good 0 PASS, overall UNKNOWN 14/36 (39%), off-page
findings 30,900, ocr-layer 15,178, median 1.7 s/doc.

| | v0.1 | v0.2 |
|---|---|---|
| Bad detected (any finding) | 21 / 30 | 28 / 30 |
| Bad missed (no findings) | 9 / 30 | 2 / 30 |
| Good PASS | 0 / 6 | 0 / 6 |
| Overall UNKNOWN | 14 / 36 | 2 / 36 |
| Off-page findings (total) | 30,900 | 1,220 |
| ObjStm UNKNOWN docs | 12 | 0 |
| Median time per doc | 1.7 s | 3.84 s |
| Clean PASS (any doc) | 0 | 0 |

## 5. Boundary the evidence does not prove

- **OCR diff UNCHANGED in v0.2 — still exact-substring.** The
  15,178 false `ocr-layer` findings from the v0.1 run are expected
  to persist in the v0.2 re-run; the word-level comparison is the
  next step, not this one. Do not read the v0.2 re-run as measuring
  the OCR diff.
- **Active-content check UNCHANGED** (raw byte search, not
  object-level verification) and **metadata rule UNCHANGED**
  (metadata is still a finding on its own, not a boundary). Both
  are later steps.
- **Thresholds UNCHANGED:** tiny ≤1.0 pt, white luminance ≥0.95,
  OCR confidence ≥0.80, 10 MiB / 50 pages, 16-char redacted
  excerpt. The 10 MiB limit is still too low for ordinary papers
  (a 14.7 MiB arXiv paper was held on size alone in the v0.1 run);
  raising it is recorded, not done here.
- **Parser limits remaining:** no xref validation (the object
  scanner does not depend on xref, so xref streams are tolerated
  but not verified); no annotations; no image-embedded text; no
  UTF-16BE string decoding; no malicious-font (glyph ≠ character)
  detection — the `bad_flate_stream` fixture still fails closed.
  A file needing any of those is UNKNOWN, not PASS. Rotation has
  no named technique and transparency (alpha-0) is not parsed;
  both fixtures are still caught via other findings, as in v0.1.
- **Tm-scale font size:** the tiny check still uses the `Tf` size
  only; a font shrunk via a scaled `Tm` is not counted as tiny.
  Recorded here as a known gap, not fixed in v0.2.
- **No custody store, no verdict signing, no network router
  enforcement, no scanned-paper corpus** — unchanged from v0.1.
- **Visible injection is out of scope**, as in the sketch.

## 6. Claim classification

- **Verified** (at this commit, on the synthetic corpus above):
  ObjStm expansion and fail-closed malformed-ObjStm behaviour;
  `cm`/`q`/`Q`/`Tm`/`Td`/`T*`/`TL` position tracking; BT reset;
  the real-world-shape regression; `/Length`-preferred stream
  slicing; all 23 v0.1 tests passing unmodified.
- **Recorded:** the v0.1 PhantomLint run report and its three
  failure modes; Mike's 2026-12-06 decisions (Preview gate first;
  v0.2 parser fix only; Dev VM re-run).
- **Proposed:** every threshold (§5); the instruction word list;
  the deployment shape order; the 10 MiB raise.
- **Unknown:** whether the v0.2 parser closes the ObjStm and
  off-page gaps on the real 36-doc subset (answered by the re-run
  in §4, not by these synthetic tests); real-world robustness on
  scanned paper and CrackedPDFs; resistance to adaptive attackers.

## 7. Legacy behavior source used without copying its control path

`adapters/vision.py` (`UntrustedVisionBoundary`) and
`core/journal.py` (`DurableJournal`) are reused as libraries, as
in v0.1. The PDF matrix product follows ISO 32000-1 §8.3.3 and
the ObjStm layout follows ISO 32000-1 §7.3.8 — the spec is the
source, not another implementation's control path. No code was
copied from PhantomLint; its fixtures are data for the re-run on
the Dev VM only, never imported here.

## 8. Temporal-transfer evidence

No relevant historical checkpoint exists for Enigma — there is no
prior Enigma parser in this repo to replay against, and v0.1 is
the baseline this change is measured against directly (its 23
tests pass unmodified, and the 36-doc re-run in §4 is the
before/after comparison). That boundary is stated explicitly; no
temporal proof is manufactured. The reusable lesson that does
transfer is the v0.1 run's own finding — `cm` is how real PDFs
position text — which is now implemented and pinned by the new
tests in this change.
