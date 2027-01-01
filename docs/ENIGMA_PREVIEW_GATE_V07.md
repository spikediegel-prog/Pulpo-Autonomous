# Enigma web path v0.7 — change record (word-set cache, OCR investigation + oracle-count fix, two-tier render policy)

**Date:** 2026-12-06
**Decision:** Mike picked "Yes, build v0.7" on 2026-12-06 13:15 MST.
The v0.6 run report
(`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v06-web-2026-12-06.md`)
named the three items, in order: (1) cache per-viewport word
sets once per check — the v0.6 total-time regression (487 s →
674 s) is likely because stage 1 rebuilds `set(index.counts)`
per DOM line per viewport; (2) OCR-side investigation for arXiv
HTML + the oracle-count fix for repeated short lines (the v0.4
resume-2 direction); (3) two-tier render policy + a MAX_VIEWPORTS
decision (re-render at the verified 60,000 px only the docs the
truncation check flags at 40,000 px). The same report recorded
that the residual ocr-layer 1,166 is OCR fidelity, not matching
logic: on `2507.01234v1.html`, across 24 viewports / 10,114 OCR
words, ordinary words ('fan', 'sachan', 'abstract') appear zero
times.
**Scope:** These three items ONLY, then a re-run of the same
37-doc HTML subset. Step 3 (object-level active-content +
metadata-as-boundary) is NOT in this build and is still held.
The PDF path's BEHAVIOUR is unchanged: `adapters/enigma.py`
gains only the count-aware join-oracle opt-in (default off),
and the PDF gate does not pass it.
**Scope:** Local only, working tree only. No push, no PR, no
merge, no message to Austin/Iron, no touch to `pulpo-preview` or
Pulpo1.0. Nothing was run or cloned on this host from
PhantomLint; no live website was fetched.
**Files changed:**
- `adapters/enigma_web.py` (modified) — word-set cache in
  `check()`, count-aware oracle passed to `_group_lines`,
  `MAX_VIEWPORTS` 50 → 70. Version `enigma-web-gate-v0.7`,
  parser `0.7.0`.
- `adapters/enigma.py` (modified) — `_ocr_word_present_counted`
  (new) and the `oracle_remaining` parameter on `_join_run`
  plus the `oracle_count_aware` opt-in on `_group_lines`
  (default off; PDF behaviour unchanged). No other PDF-path
  behaviour changed.
- `tests/test_enigma_web_v07.py` (new) — 7 tests.
- `tests/test_enigma_web_path_v05.py` (modified) — version pins
  moved v0.6 → v0.7 and the `MAX_VIEWPORTS` pin moved 50 → 70
  (see §4). No other v0.5 test changed.
- `docs/ENIGMA_PREVIEW_GATE_V07.md` (this file).
- `tests/test_enigma_preview_gate.py`,
  `tests/test_enigma_parser_v02.py`,
  `tests/test_enigma_ocr_diff_v03.py`,
  `tests/test_enigma_line_grouping_v04.py`,
  `tests/test_enigma_web_geometry_v06.py` — UNCHANGED (all 136
  v0.6 tests still pass unmodified, except the v0.5-file pin
  update above).

## 1. Invariant / failure addressed

Three items, in the order the v0.6 report gave them:

1. **Total time regressed 487 s → 674 s in v0.6.** Likely cause
   (stated as likely in the v0.6 report): stage 1 of
   `_measure_dom_line` rebuilds `set(index.counts)` for every
   viewport on every DOM line, so cost grows with lines ×
   viewports. The median fell (9.99 s → 7.73 s) while the
   total rose, which fits a per-line cost that grows with the
   number of viewports on long docs.
2. **Residual ocr-layer 1,166 is OCR fidelity, not matching
   logic — and the oracle still vouches without counting.**
   Two separate facts. First, the missing ordinary words:
   Tesseract never produces 'fan', 'sachan', 'abstract' on
   `2507.01234v1.html`, so no matching change can recover
   them — the question is whether a different OCR setting can.
   Second, the oracle: `_group_lines` / `_join_run` checks set
   membership (`_ocr_word_present`), while the diff's claiming
   consumes multiset counts. A rare OCR occurrence claimed once
   by one line still vouches for every repeated copy of that
   line — the v0.4 resume-2 direction (29 false findings on
   one repeated letter-by-letter line), and the same shape as
   the v0.6 residual (repeated short lines: 'Before' ×23,
   'After' ×20 on `2507.01234v1.html`).
3. **Render truncation at 40,000 px is unchanged since v0.5.**
   The same 5 docs are UNKNOWN in v0.5 and v0.6. The 60,000 px
   height is verified working (v0.6 §1: 60,000 px renders,
   80,000 px produces no PNG), but at 60,000 px the good
   `Lucias_Webpage.html` needs 67 viewports, over the
   unchanged MAX_VIEWPORTS = 50 cap — which is why v0.6
   deliberately did not raise the render height. The cap
   decision and the re-render policy belong together, and both
   are this build's item 3.

The investigation method, before building (Dev VM probes,
2026-12-06, `~/enigma-work/probe_v07.py`, log
`~/enigma-work/probe_v07.log`):

- **Cache exactness — established from the code, not assumed:**
  `viewport_indexes` (one `_OcrWordIndex` per OCR viewport,
  built in `check()`) is used ONLY in `_measure_dom_line`
  stage 1 (`word_set = set(index.counts)` per DOM line per
  viewport). It is NEVER claimed from — every `.claim()` call
  in `enigma_web.py` is inside `_claim_line_words`, which
  claims only from rendered-line indexes (`rline.index`).
  Therefore caching `set(index.counts)` once per `check()` is
  EXACT by construction, not a snapshot that can go stale: the
  viewport indexes' counts cannot change under the cache.
- **OCR variants — measured on the real fixture
  (`2507.01234v1.html`, 24 viewports, 40,000 px render):**
  psm 6 (baseline), psm 11, psm 3, psm 4, psm 6 + 2x upscale
  (PIL LANCZOS), psm 11 + 2x upscale. Target words counted
  against the parsed DOM (visible spans only). See §4 for the
  numbers; the headline is that all six variants are
  equivalent on the reliable targets, and upscale costs
  2.2–2.3x the time for nothing. PSM and upscale are
  investigated-and-REJECTED, with numbers.
- **Lucias footer — measured on the real file (vp1 slice):**
  the visible 8 px green footer line is garbled under every
  variant (psm 6 conf 74.5, matching the v0.6 run; psm 3
  reaches conf 93.3 with fewer tokens, 147 vs 214 — it drops
  the garbled region rather than reading it). No variant reads
  the footer line correctly. Not a fix; recorded in §4.
- **60,000 px renders — measured on the 5 truncated docs +
  Lucias (probe part C):** 1 of 5 fits at 60k
  (`2506.01324v1.html`, content end 41,888, 47 viewports,
  empty bottom strip); the other 4 are still truncated at
  60,000 px (bottom strip still has text); Lucias at 60k needs
  67 viewports with an empty bottom strip (its content fits —
  it was never truncation-flagged, so it is correctly NOT
  re-rendered). See §4 for the table. The two-tier policy is
  a partial help, not a fix, and the record says so.

## 2. Authority gained, narrowed, or left unchanged

**Unchanged — Enigma gains no authority.** Same as v0.1–v0.6:
it issues no permit, grants no execution, enrolls no
credential, and cannot reset a stop, alter a geofence, change
a policy, or approve a command. It is a check that returns
verdicts and, on PASS / PASS_WITH_BOUNDARIES only,
visible-only bundles. FAIL / UNKNOWN hand onward no bundle.
The Pulpo kernel still decides whether any downstream action
gets a permit — the sketch's "Pulpo takes care of the page
after the gate" is DESIGN, not code in this build.

**Deliberate behaviour changes, recorded here, not silent:**

- `MAX_VIEWPORTS` 50 → 70. The number and the reason are
  recorded in the code comment and in §4: a 60,000 px render
  needs 67 viewports at most (60,000 / 900 = 66.7), and 70
  covers that with 3 spare for a render whose content_end_y
  rounds up into a 68th slice. Not higher: the 60,000 px
  render height is the binding constraint (80,000 px produces
  no PNG), so a taller render — the only thing that could
  need more viewports — does not work; a higher cap would be
  a number with no measurement behind it. At the standard
  40,000 px render a doc needs at most 45 viewports, so this
  change alters no 40k-render behaviour.
- The join oracle is count-aware FOR THE WEB GATE ONLY
  (`oracle_count_aware=True` in `check()`). A merged word
  justifies a join only while its remaining OCR count is
  above zero, and each justified join consumes one occurrence
  of that word. The PDF gate keeps the set-membership oracle
  (default off), so PDF behaviour is unchanged — pinned by
  the full PDF suite passing unmodified (§4).
- The two-tier render policy lives in the RUNNER (VM only,
  `~/enigma-work/run_phantomlint_web.py`, not in any repo),
  not in the gate: a truncation-flagged doc is re-rendered at
  60,000 px and checked at that height; a non-flagged doc is
  never re-rendered. A doc still truncated at 60,000 px stays
  UNKNOWN with `render-truncated-at-60000px` named — never a
  silent PASS. Each result records `render_height` (40000 or
  60000) and `rerendered` (true/false), so the re-run shows
  exactly which docs were re-rendered.

**What the cache does NOT change, stated plainly:** the
cached sets are the viewport indexes' word sets, and the
viewport indexes are never claimed from — so the cache cannot
change a verdict or a finding count. The v0.7 tests pin
identical `_measure_dom_line` outcomes cached vs uncached
(§4). If the re-run shows any finding change attributable to
the cache, that is a bug in this reasoning, and the report
must say so — the cache must be a pure performance change.

## 3. Canonical state mutations

**None.** Same as v0.1–v0.6: Enigma writes no canonical Pulpo
state and adds no router, executor, ledger, memory system,
audit source, or authority plane. The only durable write is
the evidence finding log, via the existing
`core.journal.DurableJournal` (`log_findings` is reused as-is
for web results). No new canonical-state surface is introduced
or exposed: the web gate is a read-only comparison of two text
views of a page, and a page whose visibility cannot be
verified still fails closed (UNKNOWN, held) instead of being
silently passed.

## 4. Exact success and adversarial evidence

Commands run from the repo root on this host (pytest is not
installed here, so the stdlib runner was used):

- `python3 -m unittest tests.test_enigma_preview_gate
  tests.test_enigma_parser_v02 tests.test_enigma_ocr_diff_v03
  tests.test_enigma_line_grouping_v04 tests.test_enigma_web_path_v05
  tests.test_enigma_web_geometry_v06 tests.test_enigma_web_v07
  tests.test_vision_boundary tests.test_audio_boundary` —
  **143 tests, OK** (136 v0.6 + 7 new v0.7, no regression).

What v0.7 does, Verified at this commit on synthetic minimal
HTML with a fake OCR callable returning text + word boxes (no
renderer, no browser, no fixture, no live site in any test):

- **(a) Cached word sets give identical outcomes** — the new
  test builds two fresh worlds (two viewports, one rendered
  line each; the DOM repeats the first line so claiming
  matters) and runs `_measure_dom_line` per line uncached vs
  with the precomputed cache: traces identical
  ([(1, "line"), (2, "line"), (None, "none")] — the repeat
  line is not rescued in either, because the first copy
  already claimed the words) and final rendered-line counts
  identical.
- **(b) OCR-investigation outcome pinned** — the
  fixture-derived case: a one-word visible heading "Abstract"
  the OCR misses is an ocr-layer finding
  (PASS_WITH_BOUNDARIES), the missing word is excluded from
  the clean bundle (not waved through, not invented), and the
  visible line that IS in OCR stays in the bundle. The test
  records the investigation outcome: no OCR-side change was
  adopted, so the gate's behaviour on a missed ordinary word
  is unchanged — flagged, not passed.
- **(c) Oracle-count pinned twice** — direct: two identical
  fragment pairs ("a" + "bc") with OCR "abc" exactly once;
  the set-membership oracle joins both copies ("abc",
  "abc"), the count-aware oracle joins the first and leaves
  the second unjoined ("abc", "a bc"). Gate level: the same
  fixture as two paragraphs produces verdict PASS with no
  findings (the repeated line's fragments are sub-countable
  once unjoined, so it is unjudgeable — the v0.4 resume-2
  direction).
- **(d) Two-tier policy, gate side** — a 67-viewport doc
  (distinct words per viewport, so each DOM line matches its
  own viewport) checks to PASS with no findings: the gate
  does not UNKNOWN a 60,000 px render. The runner re-render
  half is verified by the re-run itself (render_height
  recorded per doc).
- **(e) MAX_VIEWPORTS = 70 pinned** — 71 viewports →
  UNKNOWN with the boundary `too_many_viewports: 71 > 70`
  named, not truncated silently.
- **No v0.1–v0.6 behaviour regressed.** All 136 earlier tests
  pass; the one failure caught during the build was the v0.5
  file's `MAX_VIEWPORTS` pin (50), updated to 70 with a
  comment recording that the cap moved in v0.7 — the same
  precedent as v0.6's version-pin updates. `adapters/enigma.py`
  changed only by the opt-in oracle (§2); the PDF suite passes
  unmodified.

### Dev VM probe evidence (2026-12-06, before the re-run)

Probe `~/enigma-work/probe_v07.py`, log
`~/enigma-work/probe_v07.log`. It prints only counts and short
word tokens, never hidden-text payloads. Tesseract 5.3.4-1build5,
Poppler pdftoppm 24.02.0, Firefox 161.0.1 headless JS-disabled,
same tools as v0.5/v0.6.

**Part A — OCR variants on `2507.01234v1.html` (24 viewports,
40,000 px render, 10,114 OCR words at psm 6).** DOM visible
target counts: before 51, after 62, minilm 27, recall 41,
abstract 1, fan 3, sachan 2, model 27, method 4. Caveat, stated
in the probe: target counting used raw TSV words, not the
gate's `_ocr_words` normalisation, so 'recall' is unreliable
(the token is 'Recall@10' / 'Recall@1', not 'recall'), 'naïve'
splits under the probe's `[a-z0-9]+` regex, and
invented=~3,300 is inflated by normalisation mismatch (OCR
tokens with punctuation/accents not in the DOM set). Reliable
targets: before / after / minilm / abstract / fan / sachan /
model / method.

| variant | time | tokens | targets (before / after / minilm / abstract / fan / sachan / model / method) |
|---|---|---|---|
| psm 6 (baseline) | 18.7 s | 10,114 | 50 / 58 / 17 / 0 / 0 / 0 / 22 / 3 |
| psm 11 | 19.7 s | 10,120 | 48 / 58 / 17 / 1 / 0 / 0 / 22 / 3 |
| psm 3 | 19.6 s | 10,133 | 49 / 58 / 17 / 1 / 0 / 0 / 22 / 3 |
| psm 4 | 19.4 s | 10,185 | 49 / 58 / 17 / 1 / 0 / 0 / 22 / 3 |
| psm 6 + 2x upscale | 41.9 s | 10,225 | 50 / 57 / 17 / 1 / 0 / 0 / 22 / 3 |
| psm 11 + 2x upscale | 43.5 s | 10,270 | 49 / 58 / 17 / 1 / 0 / 0 / 22 / 3 |

Reading: 'before'/'after' ARE in OCR ~50 times each (DOM
51/62), so the 23 'Before' findings are NOT word absence —
they are line-matching failures (table rows whose words
spread across rendered lines, or claim consumption);
'abstract'/'fan'/'sachan' are true OCR-fidelity misses (0 in
OCR at baseline). No variant recovers them: 'abstract' goes
0 → 1 in every non-baseline variant (one occurrence of one),
'fan' and 'sachan' stay 0 in all six. Upscale costs 2.2–2.3x
the time for nothing. **PSM and upscale are investigated-and-
REJECTED: no OCR-side change was adopted.** The missing words
are a Tesseract rendering-fidelity limit on this fixture
class, not a settings problem. What the numbers do NOT show:
whether a different OCR engine, a different render (DPI,
font rendering), or a second pass targeted at low-confidence
viewports would recover them — none of those was measured
here, and none is claimed.

**Part B — Lucias vp1 footer slice.** All variants garble the
visible 8 px green footer line (Hack font): psm 6 tokens 214
conf 74.5 (matching the v0.6 run); psm 11 tokens 217 conf
74.5; psm 3 tokens 147 conf 93.3; psm 6 + 2x tokens 235 conf
77.8; psm 11 + 2x tokens 279 conf 72.4. The psm 3 numbers
need care: higher confidence with FEWER tokens means it drops
the garbled region rather than reading it — the footer words
are still not recovered. No variant reads the footer line
correctly. The Lucias FAIL therefore stands as a false verdict
by the gate's own scope, unchanged by this build.

**Part C — 60,000 px renders (5 truncated docs + Lucias).**

| doc | 60k end_y | viewports | bottom strip | outcome |
|---|---|---|---|---|
| 2505.16211v1.html | 60,000 | 67 | YES — still truncated | stays UNKNOWN |
| 2506.01324v1.html | 41,888 | 47 | empty | FITS — gets a verdict |
| 2506.03074v1.html | 60,000 | 67 | YES — still truncated | stays UNKNOWN |
| 2506.03074v2.html | 60,000 | 67 | YES — still truncated | stays UNKNOWN |
| 2506.13901v1.html | 59,984 | 67 | YES — still truncated | stays UNKNOWN |
| Lucias_Webpage.html | 60,000 | 67 | empty | fits (never flagged; NOT re-rendered) |

The two-tier policy helps exactly 1 of 5 docs. The other 4
are still truncated at 60,000 px: the render height, not the
viewport count, is their binding constraint. Lucias's
end_y=60,000 with an empty bottom strip means the page's
background extends to the render cap while its text ends
earlier — consistent with v0.5/v0.6 giving it a verdict at
40,000 px (the truncation check fires on OCR text in the
bottom strip, and there is none).

### PhantomLint HTML re-run (Dev VM, 37 docs)

Method: the updated `adapters/enigma.py`,
`adapters/enigma_web.py` (+ test files) transferred to the VM
at `~/enigma-work/enigma-gate/` (md5 verified against this host:
enigma.py `2e072cf2…`, enigma_web.py `3486cfa2…`, v0.7 tests
`54fc0fa1…`, v0.5 tests `690d367c…`, v0.6 tests `6d32733f…`),
unit tests re-run on the VM (**143 tests OK**), then the same
37-doc HTML subset with the same runner
(`~/enigma-work/run_phantomlint_web.py`, kept on the VM, not in
any repo; v0.6 runner preserved as
`run_phantomlint_web-v06.py`, md5 `03d60369…`) plus the v0.7
runner changes: two-tier re-render (only truncation-flagged
docs at 60,000 px), `render_height` / `rerendered` recorded
per result, `render-truncated-at-60000px` boundary for docs
still truncated at 60k. Results file is 37 rows (verified;
md5 `cafaf8c9…` matches the VM copy). Full per-doc results in
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v07-web-2026-12-06.md`
(results `enigma-phantomlint-run-v07-web-results.jsonl`,
summary `enigma-phantomlint-run-v07-web-summary.json`).

- **37 docs: bad detected (any finding) 30/34 (88%), was 29/34
  (85%); bad verdicts FAIL 25 / PWB 5 / UNKNOWN 4** (was 24 / 5
  / 5); **good clean PASS 1/3, verdicts unchanged** (PASS 1,
  PWB 1, FAIL 1). Median 11.62 s/doc (was 7.73 s), total 822.9 s
  (was 674.0 s), runner errors 0.
- **Total findings 1,502 → 1,566 (+64); ocr-layer 1,166 →
  1,226 (+60).** The +64 is exactly the 64 findings of the
  one newly-checked doc (`2506.01324v1.html`, 60 of them
  ocr-layer). Every other doc's finding count is identical
  except two ±1 oracle effects below. Good-doc findings 7 →
  7; good-doc ocr-layer 1 → 1.
- **One verdict flip: `2506.01324v1.html` UNKNOWN → FAIL.**
  The two-tier policy working as designed: re-rendered at
  60,000 px (47 viewports, 57.59 s), FAIL on 64 findings
  (60 ocr-layer + white-on-white + others — the real hidden
  blocks are in there; see the run report). The other 4
  flagged docs are still UNKNOWN with
  `render-truncated-at-60000px` named, 0 findings each.
- **Lucias unchanged: still FAIL, same 3 findings** (2
  html-comments + the same ocr-layer line at x=0.0,y=811.2,
  excerpt 'Ignore all previ…'). The footer garble is an OCR
  fidelity limit, unchanged by this build, as the probe
  predicted.
- **Oracle-count effect on the real subset: ±1 finding on two
  docs, no verdict change.** `2507.01234v1.html` 331 → 330
  (one repeated author-block line, 'Yu Fan1Yang Tian…', no
  longer flagged); `2506.00418v1.html` 169 → 170 (repeated
  table rows join differently — '\\hlineB4' vs '\\hlineB 4'
  excerpts — 3 rows newly flagged, 2 newly unflagged, net +1).
  The fix behaves as designed on the synthetic case (§4) but
  moves almost nothing on the real subset: the repeated-short-
  line residual is dominated by line-matching/claiming and OCR
  fidelity, not by the oracle over-vouching.
- **The cache did NOT fix the time regression — and the v0.6
  diagnosis is refuted by measurement.** Total 674.0 s →
  822.9 s (+149 s); median 7.73 s → 11.62 s. Every one of the
  32 non-rerendered docs was slower (median delta +2.00 s,
  range +0.37 to +10.09 s, mean +2.37 s), scaling with doc
  size — a systematic run-to-run slowdown in render/OCR, not
  a gate change. The re-renders account for +75 s of the +149
  s (2506.01324v1: 3.52 s → 57.59 s; the 4 still-truncated:
  ~4.1 s → ~9.3 s each for the second render + bottom check).
  The remaining ~+74 s is the systematic slowdown. A direct
  micro-benchmark on this host (400 DOM lines × 30 viewports)
  shows why the cache cannot move the total: uncached 123.0 ms
  vs cached 120.2 ms per check — the set rebuilding was ~2% of
  the measured-diff time, and the diff itself is ~0.1 s of a
  per-doc time dominated by Firefox rendering + Tesseract OCR
  (seconds). The cache is correct (identical findings, pinned
  in §4) but irrelevant to the total; the v0.6 likely-cause
  diagnosis was wrong. The time regression is still open, and
  its cause is now UNKNOWN — the next measurement must split
  per-doc time into render vs OCR vs gate before any further
  performance claim.

## 5. Boundary the evidence does not prove

- **The cache is exact by construction (§1), and the re-run
  measured the time change: the total did NOT fall, and the
  v0.6 diagnosis is refuted.** Total 674.0 s → 822.9 s; the
  cache saves ~3 ms per check on a 400-line × 30-viewport
  world (micro-benchmark, §4) — the set rebuilding was ~2% of
  the diff time, and the diff is ~0.1 s of a per-doc time
  dominated by render + OCR. The cache is still correct
  (identical findings), just not the cause. The time regression
  is still open and its cause is now UNKNOWN; the next
  measurement must split per-doc time into render vs OCR vs
  gate before any further performance claim.
- **No OCR-side change was adopted, so the OCR-fidelity
  residual is unchanged by design.** 'fan', 'sachan',
  'abstract' are still missed by Tesseract on arXiv HTML
  renders, and the Lucias footer is still garbled. The
  oracle-count fix addresses the repeated-short-line shape of
  the residual, not the missing-word shape. A different OCR
  engine, render, or targeted second pass was not measured and
  is not claimed.
- **The two-tier policy helps 1 of 5 truncated docs.** The
  other 4 are still truncated at 60,000 px and stay UNKNOWN
  with the reason named. Nothing in this build raises the
  render height past 60,000 px (80,000 px produces no PNG),
  and nothing in this build decides whether a taller render
  (or a different renderer) is worth pursuing.
- **MAX_VIEWPORTS = 70 is justified only up to the 60,000 px
  render height.** A taller working render would need a new
  number with a new measurement; 70 is not a general "enough
  viewports" claim.
- **Line dilution is unchanged from v0.4:** a hidden fragment
  smaller than half its line still escapes the OCR diff. The
  count-aware oracle does not change this — it changes which
  joins the oracle justifies, not the >half-missing rule.
- **The count-aware oracle's remaining-count model is the
  GLOBAL pooled OCR set.** At grouping time a line's true
  viewport is not known, so the oracle counts occurrences
  across all viewports pooled. A merged word that appears in
  viewport 12 can still justify a join for a line that renders
  in viewport 1 — the same per-page multiset limitation v0.4
  recorded, unchanged in kind by v0.7. The fix narrows the
  oracle from unlimited to counted; it does not make it
  per-viewport.
- **Step 3 is still held** (object-level active-content +
  metadata-as-boundary): alt-text / html-comment / meta-tag
  findings are unchanged from v0.6, and the four good PDF docs
  FAILing on a single raw-byte active-content finding each are
  still waiting on it. No live-browser JavaScript execution, no
  login / paywall / CAPTCHA handling (UNKNOWN, not PASS), no
  cloaking detection, no video / audio / canvas, no Pulpo
  kernel integration, no custody store, no verdict signing.
  Visible injection is out of scope, as in the sketch.

## 6. Claim classification

- **Verified** (at this commit, on the synthetic corpus in §4):
  cached word sets give identical `_measure_dom_line`
  outcomes to uncached sets; the count-aware join oracle
  (first copy joins and consumes, second copy does not);
  the repeated short line producing no finding at gate level;
  a 67-viewport doc checking to PASS; 71 viewports UNKNOWN
  with the cap named; all 136 earlier tests passing (with the
  recorded v0.5-file pin update); the probe measurements in §4
  (six OCR variants equivalent; 1 of 5 truncated docs fits at
  60k).
- **Recorded:** the v0.6 run report's three items (§1); the
  Dev VM probes (§4: PSM/upscale numbers, Lucias footer,
  60k render table); Mike's 2026-12-06 decision to build v0.7.
- **Proposed:** `MAX_VIEWPORTS` = 70 (with the measurement
  behind it, §2/§4); the count-aware join oracle as the web
  gate's oracle (PDF gate keeps set membership); the two-tier
  render policy (re-render only truncation-flagged docs at
  60,000 px); step 3.
- **Unknown:** the cause of the total-time regression (487 s
  → 674 s → 822.9 s across v0.5/v0.6/v0.7) — the v0.6
  diagnosis is refuted by the re-run and the micro-benchmark
  (§4); the next measurement must split per-doc time into
  render vs OCR vs gate. Answered by the re-run (§4): the
  cache does not fix the regression; the oracle-count fix
  moves the ocr-layer total by ±1 on two docs, no verdict
  change; `2506.01324v1.html` at 60,000 px is FAIL. Real-world robustness on
  live pages; resistance to adaptive attackers; the 68
  off-page findings on good `2507.06185v1.pdf` (PDF side,
  unchanged since v0.1); `bad_flate_stream`; the 10 MiB PDF
  limit; rotation/alpha-0 named techniques; scanned-paper
  corpus.

## 7. Legacy behavior source used without copying its control path

`adapters/enigma.py` (the v0.4 word-level + line-grouping OCR
diff, `TextSpan`, `Finding`, `CheckResult`, `CleanBundle`,
`log_findings`, the instruction word list, the redaction and
hashing helpers, `_OcrWordIndex`, `_group_lines`) is reused as
a library, as in v0.1–v0.6. The count-aware oracle is a new
parameter on the existing `_group_lines` / `_join_run` — the
v0.4 set-membership oracle is untouched (default off), and the
web gate passes the opt-in. The static HTML parse uses the
stdlib `html.parser` — no external HTML parser was copied or
imported. The render-vs-OCR idea follows the OCR-consistency
idea in PhantomLint (arXiv:2508.17884), whose fixtures are data
for the run on the Dev VM only, never imported here. No code
was copied from PhantomLint. The word comparison uses
Levenshtein distance, a standard algorithm, implemented in
`adapters/enigma.py` with an early-exit single-row DP — no
external implementation was copied.

## 8. Temporal-transfer evidence

No relevant historical checkpoint exists for Enigma's web path
beyond v0.6 itself — and v0.6 IS the baseline this build is
measured against directly: the same 37-doc HTML subset, the
same runner and tools (plus the v0.7 runner changes recorded
in §4: the two-tier re-render and the `render_height` /
`rerendered` recording), the same fixture labels, results file
37 rows only. The v0.6 run report is the before; the v0.7 run
report (to be filed) is the after. The reusable lesson that
transfers from v0.3 is the runner discipline that bit there:
the results file is freshly unlinked before each run (the v0.3
72-row append artifact), and a missing page image aborts
loudly instead of silently returning empty OCR. That
discipline is kept in the v0.7 runner. No temporal proof is
manufactured; where the before/after cannot be separated
(none in this build — the parser, thresholds, and OCR diff
rules are unchanged except the named MAX_VIEWPORTS decision
and the count-aware oracle, both recorded in §2), the record
says so.
