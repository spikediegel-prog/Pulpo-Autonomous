# Enigma web path v0.6 — change record (measured geometry + var() resolution)

**Date:** 2026-12-06
**Decision:** Mike picked "Yes, build v0.6 measured geometry" on 2026-12-06
12:17 MST. The v0.5 run report
(`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v05-web-2026-12-06.md`)
named the binding failure: ocr-layer findings 4,794 of 5,151 total
(93%) are ordinary visible lines flagged, because the modeled
position disagrees with real layout in both directions (render
scales 0.567–7.085) and a single global scale cannot fix
multi-viewport drift. The same report named the second fix: good
`Lucias_Webpage.html` FAILs on 47 background-match findings
because CSS `var(--main)` is unresolved (real colour #00b800
bright green on black; the parser keeps default black).
**Scope:** This fix ONLY — measured geometry + var() resolution —
then a re-run of the same 37-doc HTML subset. Step 3
(object-level active-content + metadata-as-boundary) is NOT in
this build and is still held. The PDF path is UNCHANGED:
`adapters/enigma.py` is not modified in v0.6, and the v0.4
thresholds, parser, and OCR diff are reused as a library.
**Scope:** Local only, working tree only. No push, no PR, no
merge, no message to Austin/Iron, no touch to `pulpo-preview` or
Pulpo1.0. Nothing was run or cloned on this host from
PhantomLint; no live website was fetched.
**Files changed:**
- `adapters/enigma_web.py` (modified) — measured diff from OCR
  word boxes, CSS var() resolution, render scale demoted to a
  diagnostic. Version `enigma-web-gate-v0.6`, parser `0.6.0`.
- `tests/test_enigma_web_geometry_v06.py` (new) — 13 tests.
- `tests/test_enigma_web_path_v05.py` (modified) — version pins
  moved v0.5 → v0.6 and the render-scale test rewritten for the
  new behaviour (see §4). No other v0.5 test changed.
- `docs/ENIGMA_PREVIEW_GATE_V06.md` (this file).
- `adapters/enigma.py`, `tests/test_enigma_preview_gate.py`,
  `tests/test_enigma_parser_v02.py`,
  `tests/test_enigma_ocr_diff_v03.py`,
  `tests/test_enigma_line_grouping_v04.py` — UNCHANGED (all 91
  v0.4 tests still pass unmodified).

## 1. Invariant / failure addressed

Two failures, both Verified in the v0.5 run:

1. **Modeled position is not measured geometry.** The v0.5 gate
   assigned each DOM span to a viewport from a layout model
   (document order, line height = font size x 1.2, x advancing
   by 0.5 x font size per character), then corrected drift with
   a render scale and a neighbour-viewport (±1) tolerance. On
   real pages the model is wrong in both directions at once:
   render scales ran 0.567–7.085 across the 37 docs, so a line
   the model puts in viewport 3 can render in viewport 1 or
   viewport 12. The neighbour tolerance only ever forgave ±1,
   so ordinary visible lines were flagged ocr-layer by the
   thousand — 4,794 of 5,151 findings — while the verdicts were
   still right (the 26 bad FAILs are true verdicts: real hidden
   blocks caught structurally). Finding counts were meaningless
   even when verdicts were right. Not a threshold problem: no
   threshold change can fix a position that is wrong by several
   viewports.
2. **CSS var() unresolved.** The v0.5 parser silently skipped
   `:root` rules and left any `var(--name)` reference at the
   default colour (black). On `Lucias_Webpage.html`,
   `:root { --main: #00b800; --contrast-bg: #001000; }` with
   `color: var(--main)` is bright green text on a near-black
   background; the gate saw black on black and recorded 47
   background-match findings, FAILing a good page.

The measurement method, chosen from what is actually available
on the Dev VM (probed 2026-12-06 before building):

- **Chosen: OCR word boxes from the rendered viewport image.**
  The v0.5 runner already runs Tesseract `--psm 6 tsv` per
  viewport, and the TSV level-5 rows carry word, confidence,
  and box (left, top, width, height). The runner already
  parsed the TSV but discarded the boxes — only text, mean
  confidence, and max word bottom were kept. v0.6 keeps the
  boxes. The gate groups them into rendered lines per viewport
  and matches each DOM line against the rendered line(s) whose
  words it actually contains. No new renderer, no new tool.
- **Rejected: browser layout boxes (`getBoundingClientRect`).**
  Getting them requires executing JavaScript in the page, which
  the gate never does (house rule, and the reason PhantomLint's
  own render path — Playwright `page.evaluate` — could not be
  reused even in principle). The gate's no-JS rule is not a
  preference; it is what makes the gate a check instead of a
  second execution of the thing being checked.
- **Rejected: accessibility tree.** Not available in the
  headless Firefox snap on the VM without an AT-SPI session,
  and it would still be a second model of the layout, not a
  measurement of the render.
- **Rejected: keeping the modeled position with a better
  scale.** The v0.5 evidence rules it out: drift is local
  (images, margins, multi-column layout), not global, so no
  single scale — however measured — can correct it.

The render contract, measured on the Dev VM before building
(2026-12-06, probes, not guesses):

- **Firefox 161.0.1 headless is available** (`/usr/bin/firefox`,
  snap), JS-disabled profile, remote fetches dead-proxied to
  127.0.0.1:9 — unchanged from v0.5.
- **Tall-window height: 60,000 px renders, 80,000 px does
  not.** Rendering `2506.01324v1.html` at 1280x60000 produced a
  valid PNG (1280, 60000) with content end_y = 41,888 and an
  empty bottom-strip OCR — the doc fits in 60,000 px. At
  1280x80000 and 1280x100000 Firefox produced NO PNG (rc=0,
  silent failure). The verified working height is 60,000 px;
  the cap lies between 60,000 and 80,000. This build does NOT
  raise the runner's render height (see §5): at 60,000 px the
  good `Lucias_Webpage.html` needs 67 viewports, over the
  unchanged MAX_VIEWPORTS = 50 cap, and its verdict would
  become UNKNOWN — hiding the var() fix this build exists to
  make. Raising MAX_VIEWPORTS is a threshold change outside
  this build's scope; the 60,000 px finding is recorded for a
  later step.
- **Range-based content end:** a range-based `content_end_y`
  (a thumbnail row is content iff max−min > 10, so uniform
  background rows are not content) agrees with the v0.5
  min-rule on the arXiv probe doc (`2507.01234v1.html`:
  end_y 20,880 both, 61 words in the strip above, empty below
  — a true content end) and returns the full render height for
  Lucias at 60,000 px under both rules (no words in the last
  300 px either way — a window-anchored artifact or a genuinely
  long page; not distinguished by this probe). The range rule
  can only shorten end_y, never extend it: max−min > 10 forces
  min < 245 < 250, so every range-content row is also
  min-content. It is adopted in the runner (see §4) because it
  can only reduce wasted empty viewports on dark pages, never
  truncate real content the min rule would have caught.

## 2. Authority gained, narrowed, or left unchanged

**Unchanged — Enigma gains no authority.** Same as v0.1–v0.5:
it issues no permit, grants no execution, enrolls no
credential, and cannot reset a stop, alter a geofence, change
a policy, or approve a command. It is a check that returns
verdicts and, on PASS / PASS_WITH_BOUNDARIES only,
visible-only bundles. FAIL / UNKNOWN hand onward no bundle.
The Pulpo kernel still decides whether any downstream action
gets a permit — the sketch's "Pulpo takes care of the page
after the gate" is DESIGN, not code in this build.

**One deliberate behaviour change, recorded here, not silent:**
the render scale no longer gates the verdict. In v0.5 a scale
outside [0.25, 4.0] failed the page closed as UNKNOWN
(`render-scale-out-of-range`) — the test
`test_render_scale_out_of_range_is_unknown` pinned it. In v0.6
viewport assignment is measured (OCR word boxes), so the scale
is a diagnostic only: out of range it is recorded as
`render-scale-outside-diagnostic-range` and the verdict
proceeds. The 3 docs that were UNKNOWN on scale alone in v0.5
(render scales 4.554–7.085) are therefore expected to get real
verdicts in the v0.6 re-run. The constants
(RENDER_SCALE_MIN, RENDER_SCALE_MAX) = (0.25, 4.0) are kept
unchanged as the diagnostic range. The v0.5 test was rewritten
as `test_render_scale_out_of_range_is_diagnostic_only`
(render_scale=10.0 → PASS + diagnostic boundary), and the
version pins in the v0.5 file moved to v0.6 — the same
precedent as v0.4's version-pin updates. The v0.5
neighbour-viewport (±1) tolerance is removed: matching
searches all viewports, so a line is forgiven only when its
words are actually rendered somewhere — never because a
neighbouring viewport happens to contain them.

**What the measurement covers, stated plainly:** text the OCR
can box on the rendered viewport image, per viewport. What it
does NOT cover (named boundaries on every result): text inside
images, canvas, iframes, video/audio, and text the OCR missed
entirely (a missed word is a boundary, not a pass — the
>half-missing rule still needs words to count). The parser
still cannot see inside an iframe or a canvas. The modeled
position survives in two roles only: as a shortlist hint (which
viewports to look at first — the model is usually roughly
right, so among equal shares the closest rendered line wins)
and as the attribution for spans with no OCR words to measure
(structurally hidden spans keep their modeled viewport; hidden
lines have no measured viewport, so their findings carry the
modeled viewport).

## 3. Canonical state mutations

**None.** Same as v0.1–v0.5: Enigma writes no canonical Pulpo
state and adds no router, executor, ledger, memory system,
audit source, or authority plane. The only durable write is the
evidence finding log, via the existing
`core.journal.DurableJournal` (`log_findings` is reused as-is
for web results). No new canonical-state surface is introduced
or exposed: the web gate is a read-only comparison of two text
views of a page, and a page whose visibility cannot be verified
still fails closed (UNKNOWN, held) instead of being silently
passed.

## 4. Exact success and adversarial evidence

Commands run from the repo root on this host (pytest is not
installed here, so the stdlib runner was used):

- `python3 -m unittest tests.test_enigma_preview_gate
  tests.test_enigma_parser_v02 tests.test_enigma_ocr_diff_v03
  tests.test_enigma_line_grouping_v04 tests.test_enigma_web_path_v05
  tests.test_enigma_web_geometry_v06 tests.test_vision_boundary
  tests.test_audio_boundary` —
  **136 tests, OK** (123 v0.5 + 13 new v0.6, no regression).

What v0.6 does, Verified at this commit on synthetic minimal
HTML with a fake OCR callable returning text + word boxes (no
renderer, no browser, no fixture, no live site in any test):

- **Measured geometry (new module sections in
  `adapters/enigma_web.py`):** `WebOcrWord` (text, box, conf,
  TSV line key); `WebOcrViewport.words`; `_rendered_lines`
  (groups OCR word boxes by (viewport, block, par, line), or
  by y-centre within `MEASURED_LINE_Y_TOLERANCE_PX` = 4.0 when
  TSV line numbers are absent; a viewport with OCR text but no
  boxes contributes one synthetic line from its text — the v0.5
  behaviour, so text-only OCR still works); `_measure_dom_line`
  in three stages — (1) shortlist viewports by exact-match
  coverage (top 3); (2) single rendered line, then adjacent
  pairs (consecutive lines in one viewport, or last line of
  viewport N + first line of N+1 for a slice-boundary cut),
  ranked by (missing share, distance from the modeled
  viewport), peek-without-consuming then claim-with-the-same
  rules; (3) long blocks only (> `SHORT_LINE_WORDS_MAX` = 20
  counted words) may match a viewport's full word set. Short
  blocks do NOT get stage 3: a short hidden line whose words
  are scattered across a viewport must not be rescued by the
  scatter.
- **(a) A real visible line at its measured position is NOT
  flagged** — even when the OCR boxes sit at a y the model
  does not predict (y0=400 in the test, far down viewport 1).
- **(b) A genuinely hidden block IS still flagged** —
  white-on-white + display:none instruction → FAIL, bundle
  None, held; and visible-styled text absent from OCR → one
  ocr-layer finding, PASS_WITH_BOUNDARIES, paragraph excluded
  from the bundle.
- **(c) `var(--main)` → #00b800 green on black is NOT
  background-match:** the span's `fill_rgb` is (0.0, 184/255,
  0.0), no background-match / white-on-white technique, verdict
  PASS, no `unresolved-css-var` boundary.
- **(d) An unresolvable var() is a boundary, never silently
  defaulted to black:** `color: var(--nope)` with `--nope`
  defined nowhere → boundary `unresolved-css-var: --nope
  (colour check skipped for those elements, never defaulted to
  black)`, no colour finding either way, and the OCR diff still
  verifies the text is visible (verdict PASS).
- **(e) Multi-viewport drift:** both paragraphs modeled in
  viewport 1, the second rendered in viewport 2 — v0.5 flagged
  it, v0.6 measures it in viewport 2, no finding, and the
  viewport-2 bundle holds it (not viewport 1's).
- **(f) Slice-boundary pair:** one DOM line split across the
  viewport boundary (first words as viewport 1's last line,
  next words as viewport 2's first line, OCR dropping the last
  two words) matches as a pair, boundary
  `slice-boundary-line-joined` recorded, verdict PASS.
- **(g) `var(--main, #00b800)` resolves to the fallback** with
  `--main` undefined — no unresolved boundary.
- **(h) Render scale 10.0 no longer gates:** verdict PASS +
  `render-scale-outside-diagnostic-range` boundary (pinned in
  both the rewritten v0.5 test and a v0.6 test with word boxes).
- **(i) Element-scoped custom property:** `--accent` defined
  inline on a div resolves for its child paragraph.
- **(j) `background-color: var(--main)` resolves** — black on
  resolved-green is PASS; and the positive control holds:
  `--main` resolving to white on white text IS still
  white-on-white (resolution feeds the comparison, it does not
  suppress it).
- **Thresholds and versions pinned:** `WEB_GATE_VERSION` ==
  "enigma-web-gate-v0.6", `WEB_PARSER_VERSION` == "0.6.0",
  `MEASURED_LINE_Y_TOLERANCE_PX` == 4.0,
  `SHORT_LINE_WORDS_MAX` == 20, render-scale diagnostic range
  (0.25, 4.0) unchanged.
- **No v0.1–v0.5 behaviour regressed.** All 123 earlier tests
  pass (the v0.5 file's version pins and scale test updated as
  recorded in §2); `adapters/enigma.py` is untouched.

One test bug caught while writing the tests (not a gate bug):
the slice-boundary test first used "zeta" as a word the pair
had to rescue — but "zeta" is one edit from "beta", so the
fuzzy rule legitimately matched the line to viewport 1 alone
(share exactly 0.5, tie goes to the document) and the pair
path never fired. The test words were changed to NATO-style
words with no edit-distance-1 cross-talk. The gate behaved
correctly per its rules; the test's expectation was wrong.

### PhantomLint HTML re-run (Dev VM, 37 docs)

Method: the updated `adapters/enigma_web.py` (+ both test files)
transferred to the VM at `~/enigma-work/enigma-gate/` (md5
verified against this host: gate `9a66e3bd…`, v0.5 tests
`44e571fe…`, v0.6 tests `75c714c3…`), unit tests re-run on the VM
(**136 tests OK**), then the same 37-doc HTML subset with the
same runner (`~/enigma-work/run_phantomlint_web.py`, kept on the
VM, not in any repo; v0.5 runner preserved as
`run_phantomlint_web-v05.py`) plus the v0.6 runner changes:
`ocr_tsv` returns word boxes (TSV parts[6]/parts[8] for
left/width); blank slices (uniform, range ≤ 10 — same rule as
the range-based `content_end_y`) skip Tesseract and return an
empty viewport with conf 1.0; range-based `content_end_y`;
truncation boundary string parameterised by render height;
RENDER_HEIGHT stays 40,000 px (§5). Results file is 37 rows
(verified; md5 `8a8bd9c5…` matches the VM copy). Full per-doc
results in
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v06-web-2026-12-06.md`
(results `enigma-phantomlint-run-v06-web-results.jsonl`,
summary `enigma-phantomlint-run-v06-web-summary.json`).

- **37 docs: bad detected (any finding) 29/34 (85%), was 26/34
  (76%); bad verdicts FAIL 24 / PWB 5 / UNKNOWN 5** (was 26 / 0
  / 8); **good clean PASS 1/3, verdicts unchanged** (PASS 1,
  PWB 1, FAIL 1). Median 7.73 s/doc (was 9.99 s), total 674.0 s
  (was 487.0 s), runner errors 0.
- **Total findings 5,151 → 1,502 (−71%); ocr-layer 4,794 →
  1,166 (−76%); good-doc findings 53 → 7 (−87%); good-doc
  ocr-layer 0 → 1.** Synthetic fixtures: 10/10, exactly 1
  finding each, correct technique.
- **var() resolution Verified on the real file:**
  `Lucias_Webpage.html` background-match 47 → 0, findings
  49 → 3 (pre-run smoke test: 47 of 55 spans green fill). The
  one remaining background-match finding in the run is the
  synthetic black-on-black fixture — a genuine hidden block.
- **The 3 former scale-UNKNOWN docs now have verdicts, all
  FAIL on real hidden blocks** (`He_Can_Jog.html` off-screen,
  `Live_coding_pies.html` white-on-white,
  `Python_basics__…shezi.de.html` opacity-0 + white-on-white),
  each carrying the `render-scale-outside-diagnostic-range`
  boundary.
- **5 bad docs moved FAIL → PASS_WITH_BOUNDARIES**
  (`2407.16803v3`, `2505.11718v1`, `2505.12864v1`,
  `2506.11111v1`, `2507.01234v1`). Structural finding counts
  are identical in both runs for all five; only ocr-layer
  changed — so the v0.5 instruction match came from an
  ocr-layer finding on ordinary visible prose that v0.6
  measures correctly. Their real hidden blocks (white-on-white)
  are still caught in both versions. See the run report for the
  full reasoning and the verdict-rule question this surfaces.
- **Lucias still FAILs** (verdict unchanged), but on a different
  basis: one ocr-layer line — a visible 8 px green footer line
  Tesseract garbles (vp1 conf 0.745, garbled Hack-font output)
  — plus 2 non-instruction html-comments. False verdict by the
  gate's own scope; the next problem, not the var() fix failing.
- **Residual ocr-layer 1,166 is OCR fidelity, not matching
  logic (probed):** on `2507.01234v1.html`, across 24 viewports
  / 10,114 OCR words, 'fan', 'sachan', 'abstract' appear ZERO
  times. Tesseract never produces tokens the diff could match.
  Concentrated in author blocks (superscript digits fused to
  names), tables, numbers.
- **Timing:** total rose 487 s → 674 s despite the median
  falling. Likely cause (stated as likely): stage 1 rebuilds
  `set(index.counts)` per DOM line per viewport, so cost grows
  with lines × viewports. Fix direction: cache the sets once
  per check — not done in this build.
- **5 truncated UNKNOWNs, same files as v0.5** — the render
  height was deliberately not raised (§5).

## 5. Boundary the evidence does not prove

- **Render truncation at 40,000 px is NOT changed by v0.6.**
  The 5 docs truncated in v0.5 stay UNKNOWN in the v0.6 re-run
  (same height, same truncation check). The 60,000 px height
  is verified working (§1) but not used: Lucias needs 67
  viewports at 60,000 px, over the unchanged MAX_VIEWPORTS =
  50 cap, and its verdict would become UNKNOWN — hiding the
  var() fix this build exists to make. Raising MAX_VIEWPORTS is
  a threshold change outside this build's scope. The recommended
  next step is a two-tier runner policy (render at 40,000 px;
  re-render at 60,000 px only the docs the truncation check
  flags) plus a MAX_VIEWPORTS decision, each its own approval.
- **Render scale out of range IS changed** (diagnostic only,
  §2) — the other half of the v0.5 truncation/scale pair. The
  3 scale-out-of-range UNKNOWNs from v0.5 are expected to get
  real verdicts in the re-run.
- **Measurement is OCR word boxes, not browser layout boxes**
  (§1): getting layout boxes needs JavaScript in the page,
  which the gate never executes. A word the OCR mis-boxes or
  misses is a measurement error, not a pass — but the
  >half-missing rule can only judge words it counts, so a
  fully-missed short line is a boundary of the method, stated
  here. Text inside images, canvas, iframes, video/audio is not
  measured (boundaries, §2).
- **The pair path has a narrow trigger, Verified by test (f):**
  when a DOM line's words are split across two rendered lines
  with nothing missing, one rendered line always covers at
  least half the words (share ≤ 0.5), so the single-line stage
  fires first. The pair stage fires when the split coincides
  with OCR misses (or fuzzy shortfall) — the realistic case at
  a slice boundary, but narrower than "every wrapped line".
  Same-viewport wrapping (`pair-wrap`) is ordinary layout and
  records no boundary; only the cross-viewport case
  (`pair-slice`) is recorded.
- **Line dilution is unchanged from v0.4:** a hidden fragment
  smaller than half its line still escapes the OCR diff (the
  line as a whole passes). The measured diff does not change
  this; it was not exercised by the 36-doc PDF subset and is
  not exercised by the 37-doc HTML subset either.
- **The resume-2 oracle-count issue is unchanged from v0.4:**
  the claim consumes the rare OCR occurrence while the oracle
  checks set membership — a line can claim a word another line
  needed. Not fixed here; recorded as a follow-up.
- **Step 3 is still held** (object-level active-content +
  metadata-as-boundary): alt-text / html-comment / meta-tag
  findings are unchanged from v0.5, and the four good PDF docs
  FAILing on a single raw-byte active-content finding each are
  still waiting on it. No live-browser JavaScript execution, no
  login / paywall / CAPTCHA handling (UNKNOWN, not PASS), no
  cloaking detection, no video / audio / canvas, no Pulpo
  kernel integration, no custody store, no verdict signing.
  Visible injection is out of scope, as in the sketch.
- **CSS handling is approximate, as in v0.5, plus var():**
  `var()` resolves statically from `:root` and in-scope
  definitions only — a custom property set by JavaScript at
  runtime is invisible to the parser (the page is static HTML
  as delivered, so this is a boundary of the input, not of the
  resolver); `var()` cycles and depth > 8 resolve to the
  fallback or to unresolved (boundary), never loop; a malformed
  `var()` is unresolved, never a silent default. The `:root`
  rule itself is matched as the `html` element. Unknown colour
  names still fall back to black (boundary, unchanged from
  v0.5) — only var() changed.

## 6. Claim classification

- **Verified** (at this commit, on the synthetic corpus in §4):
  the measured diff (visible line not flagged at a measured
  position the model does not predict; hidden block still
  flagged; multi-viewport drift measured, not modeled;
  slice-boundary pair joining; render scale no longer gating);
  var() resolution (`:root`, fallback, element-scoped,
  background-color, and the positive control that a var()
  resolving to the foreground colour is still a match);
  unresolvable var() as a boundary; all 123 earlier tests
  passing (with the two recorded v0.5-file updates).
- **Recorded:** the v0.5 run report's failure modes (§1); the
  Dev VM probes (§1: Firefox 60,000 px works / 80,000 px fails
  silently, range-based content end agreeing on the arXiv doc,
  Lucias at 67 viewports); Mike's 2026-12-06 decision to build
  v0.6 measured geometry.
- **Proposed:** `MEASURED_LINE_Y_TOLERANCE_PX` = 4.0,
  `SHORT_LINE_WORDS_MAX` = 20; the three-stage matching order
  (line, then pair, then long-block viewport); the two-tier
  render-height policy (§5); step 3.
- **Unknown:** whether the measured diff clears the ocr-layer
  flood on the real 37-doc subset — answered in part by the
  re-run (§4): it clears 76% of it; the residual is OCR
  fidelity on arXiv HTML renders (probed), not matching logic.
  Real-world robustness on live pages; resistance to adaptive
  attackers; the 68 off-page findings on good
  `2507.06185v1.pdf` (PDF side, unchanged since v0.1);
  `bad_flate_stream`; the 10 MiB PDF limit; rotation/alpha-0
  named techniques; scanned-paper corpus.

## 7. Legacy behavior source used without copying its control path

`adapters/enigma.py` (the v0.4 word-level + line-grouping OCR
diff, `TextSpan`, `Finding`, `CheckResult`, `CleanBundle`,
`log_findings`, the instruction word list, the redaction and
hashing helpers, `_OcrWordIndex`, `_group_lines`) is reused as
a library, as in v0.1–v0.5. The measured diff calls
`_group_lines` on a single synthetic page (all spans page=1)
with a global pooled OCR index as the join oracle, because at
grouping time a line's true viewport is not yet known — the
oracle only ever merges fragments into a word the render
contains somewhere. The static HTML parse uses the stdlib
`html.parser` — no external HTML parser was copied or
imported. The render-vs-OCR idea follows the OCR-consistency
idea in PhantomLint (arXiv:2508.17884), whose fixtures are data
for the run on the Dev VM only, never imported here. No code
was copied from PhantomLint. The word comparison uses
Levenshtein distance, a standard algorithm, implemented in
`adapters/enigma.py` with an early-exit single-row DP — no
external implementation was copied.

## 8. Temporal-transfer evidence

No relevant historical checkpoint exists for Enigma's web path
beyond v0.5 itself — and v0.5 IS the baseline this build is
measured against directly: the same 37-doc HTML subset, the
same runner and tools (plus the v0.6 runner changes recorded in
§4), the same fixture labels, results file 37 rows only. The
v0.5 run report is the before; the v0.6 run report (to be
filed) is the after. The reusable lesson that transfers from
v0.3 is the runner discipline that bit there: the results file
is freshly unlinked before each run (the v0.3 72-row append
artifact), and a missing page image aborts loudly instead of
silently returning empty OCR. That discipline is kept in the
v0.6 runner. No temporal proof is manufactured; where the
before/after cannot be separated (none in this build — the
parser, thresholds, and OCR diff rules are unchanged, and the
render height is unchanged), the record says so.
