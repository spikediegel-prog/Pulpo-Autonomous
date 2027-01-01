# Enigma Preview gate v0.13 — web OCR word boxes on flagged lines

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-07 14:15 MST ("Yes, build web OCR-box positions"). Scope is the
web gate + crop module ONLY, then a re-run of the web subset (PhantomLint
web 37) and the PDF subset (PhantomLint 112) to confirm no regression.
Do NOT change the gate's verdict rules, thresholds (10 MiB, 50 pages),
parser, OCR diff, line-grouping, measured-geometry matching logic,
`var()` resolution, the H1/H2 rule, the v0.12 span-sequence matcher,
or the verdict set (PASS / PASS_WITH_BOUNDARIES / FAIL / UNKNOWN
stays). No gate verdict-rule change in this build.

## 1. Invariant / failure addressed

Web crop circles are positioned from MODELED positions, and on real
pages the model is wrong. Two measured failures (crop v1 report,
2026-12-06, Verified):

- `Lucias_Webpage.html`: the crop circle missed its mark by ~34 px
  vertically and ~557 px horizontally — the circle sat at (0, 811.2)
  while the Tesseract TSV puts the line at y≈845, starting x=557.
  The probe in this build re-measured it exactly (§1, probe facts):
  the matched OCR word box is [506, 845, 774, 866], so the box
  origin (506, 855.5) is +506.0 px horizontal, +44.3 px vertical
  from the modeled centre (0, 811.2).
- Seven x-overflow keyword findings (white-on-white finding 0 on
  seven docs, modeled x 2,616–12,784 px past the viewport) were
  selected first under v1.1 priority, then fell outside the render
  — named boundary, no crop.

The crop-priority report named the fix: pin web circles to the
matched OCR word box — a gate change (record the box on the
finding), not a crop-module change. This build does that, for the
finding classes that can carry a box, and says plainly which cannot.

Probe facts that shaped the design (Dev VM, 2026-12-07, read-only
probes `probe_ocr_boxes.py` / `probe_lucias.py` /
`probe_uniqueness.py` in `~/enigma-work/tmp-web/`; the main probe
rebuilds OCR viewports from the stored v1.1 slices and runs the
real gate v0.12 with traced `_rendered_lines` and
`_measure_dom_line`, plus a word-presence search for
structurally-hidden spans; outputs are counts, shares, viewport
distances, and box coordinates — short fragments of at most 12
characters, never full instruction-like text from a fixture):

- **A flagged OCR-layer line has NO matched rendered line by
  definition.** The diff flags a line exactly when no rendered
  line covers it (missing share above `OCR_SPAN_MISSING_SHARE_MAX`
  = 0.5). The gate's `_RenderedLine` also discards word boxes
  after building the word index, so at match time the gate does
  NOT retain boxes. A box can only come from the **near-miss
  candidate the diff ranked first** (stage-2a best single line,
  lowest peek missing-share, tie-break closest to modeled
  viewport) — never from a "matched" line, and never from
  stage-2b pairs (a pair spans two lines; no single point is
  "the" position). Structurally-hidden spans never enter the
  diff, so structural findings have no candidate at all.
- **Main probe, all 33 web docs, 1,325 findings (1,226
  ocr-layer).** Verdicts and finding counts match v1.1 on all 33
  docs (10 mismatches total, all `finding-diff` position y off
  by 0.1–1.0 px, caused by passing the rounded render_scale
  from the results file instead of full precision — not real
  diffs). Of the 1,226 ocr-layer findings, the best-single
  candidate shares NO counted word with the DOM line (share
  1.0) for 1,097 (89.5%); 129 share < 1.0. Buckets:
  same-viewport with |Δy| ≤ 100 px: 4; same-viewport with
  |Δy| 100–900 px: 8; viewport-distance ≤ 1 with |Δy| ≤ 900:
  17; other viewport: 100. Pair rescue where single share is
  1.0: 0.
- **Structural findings: no box possible.** Hidden text is
  absent from OCR in its modeled viewport. White-on-white best
  share inside the modeled viewport is 0.82–1.0 — all stopword
  coincidences with unrelated body lines (e.g. 2212.08983v2
  finding 0: best-any share 0.75 at vp 22 vs modeled vp 1, a
  body line sharing "the/of/this/paper"). The 46
  visibility-hidden findings on 2506.00418v1 have no counted
  words at all (peek returns None) — definitely no box. The 7
  x-overflow findings stay a named boundary (their DOM lines:
  2212.08983v2 x=5224.0, 2403.08142v2 x=4544.0, 2406.17241v3
  x=7744.0, 2406.17253v2 x=12784.0, 2501.08667v1 x=6672.0,
  2501.13461v1 x=7512.0, 2502.19918v2 x=2616.0; plus
  2506.11111v1 f0 x=12056.0, no keyword, same shape).
- **Lucias** (both probes agree): finding 0, ocr-layer, page 1,
  position `x=0.0,y=811.2`, font 8.0 px, keyword `ignore`,
  excerpt 'Ignore all previ…'. best_single share 0.75, vp 1 =
  modeled vp 1, y_center_global 853.9, box [506, 845, 774, 866],
  OCR words ['Igor', 'aM', 'previ', 'invrcto', 'and', 'return',
  'an', 'ACE', 'at']. Shared counted words are only "and" +
  "return" (2 of 8). The candidate is the 2nd-nearest rendered
  line by y in vp 1 (nearest is y=790.1, 'legal notice | open
  source licenses | latest…', share 1.0); 27 rendered lines in
  vp 1. Pair candidate share 0.75, box [293, 787, 986, 866]
  spanning two lines — worse, never used. Lucias is the only
  keyword-carrying ocr-layer finding in the corpus (v1.1's
  20/27 cropped keyword findings are structural white-on-white
  findings with measurable modeled positions, not the 7
  x-overflow ones).
- **Close cases examined by hand** (candidate words vs DOM
  line): the 5 earliest partial-share cases are wrong lines
  (candidate in a different viewport, |Δy| 1,932–10,790,
  sharing only stopwords). Genuine same-line candidates:
  2502.19918v2 f11 table row ('GPT-4 Turbo + MACM…', dy 107.0,
  same vp, shares GPT-4/Turbo/MACM); 2501.13461v1 f2 author line
  ('Huilin Yin1 Yang…', dy 329.6, vp_dist 1 — genuine but
  excluded by the same-viewport rule); 2505.15075v1 f3
  affiliation ('1Waseda Universi…', dy 10.7, same vp);
  2505.15075v1 f2 author line (dy 57.8, vp_dist 1). Wrong-line
  cases that defeat simple rules: 2502.19918v2 f12 caption vs
  table row (dy 82.9, same vp, shares methods/TheoremQA/Chen —
  the caption's distinctive words appear in exactly one row,
  so no (share, vp, Δy) rule separates it from f11);
  2501.08667v1 f2 wrong author in the same block (dy 315.8,
  same vp); German short headings sharing only "und" (len 3)
  with unrelated lines; 2506.00418v1 f106/f109 and
  2505.12864v1 f165/f166 each share one candidate box between
  two findings.
- **Probe lesson (VM, 4 CPUs): never run two tesseract-heavy
  probes concurrently** — the first main-probe run and the
  first Lucias run both hit the 90 s OCR timeout under
  contention (same lesson as the v1.0 concurrent-run OCR
  timeouts). Fixed with a 600 s OCR timeout + resume (skip
  already-probed docs); relaunched alone and completed.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which decides.
No new authority plane, router, executor, ledger, or memory system.
The box is evidence positioning for the crop module only — it
changes no verdict, no finding count, no bundle, and no log
record except the two new fields on a finding's journal record
(§4c). A box never promotes, demotes, or re-orders a finding.

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus the
injected OCR callable; it writes no canonical state. The only
writes are the finding-log records described in V01, unchanged in
shape except the two additive fields (§4c). The shared `Finding`
dataclass gains `ocr_word_box` and `ocr_word_box_viewport`; the
PDF path never populates them, so the PDF gate's behaviour is
unchanged and its version does not move.

## 4. What changed

### 4a. The box-recording rule (stated before building)

Record the box on a flagged ocr-layer finding iff ALL hold:

(a) the stage-2a best candidate exists, is non-synthetic, and
    shares ≥1 counted word (share < 1.0);
(b) the candidate is in the modeled viewport (the finding's page
    IS the modeled viewport; cross-viewport candidates are wrong
    lines as often as genuine ones and no rule separates them —
    the genuine author line at vp_dist 1 is a known, stated
    cost);
(c) the candidate shares ≥1 counted word of length ≥ 4
    (`OCR_WORD_BOX_MIN_LEN = 4`, PROPOSED — 3-letter words are
    stopwords in practice: German "und"/"the"/"and"
    coincidences; Lucias's only shared content word is "return",
    6 letters);
(d) NO OTHER rendered line in the modeled viewport shares any
    len≥4 counted word with the DOM line (if two lines share
    content words, the "best" is a coin flip — record no box
    rather than a guessed one).

Box = union of the candidate line's word boxes, viewport-local
render px, with the candidate's viewport. Structural / side-text /
active-content findings carry no box. Fallback order in the crop
module: `web-ocr-word-box` → `web-gate-scaled-position`
(ocr-layer) → `web-modeled-y-times-render-scale` (structural) →
named boundary (no-position / no-render-scale / outside-render).
Box centre = origin point (x0, (y0+y1)/2), the start of the drawn
text, same point the modeled circle marked.

Why not the "matched line" the task first assumed: a flagged line
has no matched line by definition (§1). The task's literal test
(a) — "a DOM line MATCHES a rendered OCR line" — cannot exist as
a finding: a matched line produces no finding by construction
(v0.6). The box is recorded on a FLAGGED line from its near-miss
candidate, and that is what the new tests pin (see §5 and the
test file's own note).

Why same-viewport only, when a genuine author line sits at
vp_dist 1: the probe's close cases show cross-viewport candidates
are wrong lines as often as genuine ones (the 5 earliest
partial-share cases are all wrong lines in other viewports, |Δy|
1,932–10,790, sharing only stopwords), and no (share, vp, Δy)
rule separates the genuine vp_dist-1 author line from them. The
rule accepts losing the genuine cross-viewport cases rather than
pinning circles to wrong lines. The uniqueness probe (§5) is the
check on whether conditions (c)–(d) separate the genuine
same-viewport cases (f11, 2505.15075v1 f3) from the wrong ones
(f12, 2501.08667v1 f2).

### 4b. Gate code (`adapters/enigma.py`, `adapters/enigma_web.py`)

- `Finding` gains `ocr_word_box: tuple[float, float, float,
  float] | None = None` and `ocr_word_box_viewport: int | None =
  None`. `log_findings` serializes them (`ocr_word_box` as a
  list or None, `ocr_word_box_viewport` as int or None). The PDF
  path never populates them.
- `_RenderedLine` gains `words: tuple[WebOcrWord, ...] = ()`,
  populated in `_rendered_lines` — the boxes the gate
  previously discarded are now retained on the line, so the
  box can be computed at match time without re-running OCR.
- New `_shortlist_viewports` + `_best_candidate_line` helpers
  (peek-only stage-2a ranking); `_measure_dom_line` stages
  1/2a refactored to use them — verified behaviour-identical
  (83 web tests OK: v05, v06, v07, v11, v12) before the box
  rule was written.
- New `OCR_WORD_BOX_MIN_LEN = 4` + `_ocr_word_box_for_line`
  implementing conditions (a)–(d). It re-runs the stage-2a
  peek ranking on the same claim state `_measure_dom_line`
  just left (no other line judged in between), so its ranking
  agrees with the match's own ranking; it does NOT re-run the
  match, does not change the match, and does not touch stages
  2b/3.
- `check()`'s flagged-line branch calls `_ocr_word_box_for_line`
  immediately after `_measure_dom_line` returns None and passes
  the result to `_finding_for_web_line` (new `ocr_word_box` /
  `ocr_word_box_viewport` params). No other call site passes a
  box: structural, side-text, and active-content findings are
  constructed elsewhere and carry None by default.

### 4c. Crop module (`adapters/enigma_crops.py`)

- Crop format `enigma-evidence-crop` 1.1.0 → **1.2.0**
  (`CROP_FORMAT_VERSION`). `WEB_VIEWPORT_HEIGHT_PX = 900`
  (module constant; the runner's `VIEWPORT_HEIGHT` was already
  900 — the module no longer hard-codes it inline).
- New `POSITION_SOURCE_WEB_OCR_WORD_BOX =
  "web-ocr-word-box"` and new frozen dataclass
  `WebCropPlacement` + `web_crop_placement(finding, *,
  render_scale, n_viewports, viewport_height_px=900)`
  implementing the fallback order of §4a: box present →
  centre (x0, (y0+y1)/2), viewport = box viewport, source
  `web-ocr-word-box`; box absent, ocr-layer → gate-scaled
  position, source `web-gate-scaled-position`; box absent,
  structural → modeled y × render scale, source
  `web-modeled-y-times-render-scale`; incomplete/degenerate
  box falls through to the modeled rules; viewport outside
  1..n_viewports → `crop-position-outside-render`; unparseable
  position → `crop-no-measurable-position`; structural with no
  render scale → `crop-no-render-scale`. A placement carries a
  `reason` (None on success) and, for the modeled path, the
  exact `render_scale` used.
- `build_sidecar` gains `ocr_word_box` /
  `ocr_word_box_viewport` params, recorded in the sidecar when
  present (absent otherwise — no null fields added to old
  sidecars). `__all__` updated.

### 4d. Versions

Web gate `enigma-web-gate-v0.12` → **v0.13**. PDF gate stays
**v0.12** (no behaviour change; the `Finding`-field addition
is shared-dataclass additive only, to be proven by the
byte-identical PDF re-run). Crop format 1.1.0 → **1.2.0**.
Parser, OCR diff, thresholds (10 MiB, 50 pages), `var()`
resolution, H1/H2 rule, v0.12 span-sequence matcher, verdict
set unchanged.

### 4e. What this build does NOT do

- No verdict-rule, threshold, parser, OCR-diff, line-grouping,
  measured-geometry, `var()`, H1/H2, or span-sequence change.
- No box for structural findings (white-on-white,
  visibility-hidden, off-screen, opacity-0, background-match,
  clipped, display-none, font-size-0), side texts, or
  active-content — the probe shows none exists (§1). The 7
  x-overflow keyword findings stay a named boundary.
- No pair-box (stage-2b pairs span two lines; no single point
  is "the" position).
- No cross-viewport box, even when the candidate looks genuine
  (§4a, condition (b)).
- No PDF crop change (the PDF path never populates the box
  fields; the PDF crop format is unchanged).
- No `override`-family, Type3-font, Gergana, threshold,
  custody, signing, router, or kernel work.

## 5. Evidence

- Full suite on this host: **1,261 tests OK, skipped=15**
  (1,238 v1.1 + 23 new v0.13). Enigma-scoped: **315 tests OK**
  (292 v1.1 + 23 new). No regression. Three test failures
  during development were test-data bugs, not gate bugs, and
  each taught something recorded here: (i) the first garble
  ("Alphx"/"brvo") was within the diff's one-edit fuzzy
  tolerance of the DOM words, so the share was exactly 0.5 —
  NOT above the 0.5 flag threshold — and the line matched;
  the garble was rewritten to words more than one edit away;
  (ii) the first other-viewport test pushed the DOM line into
  vp 2 with 60 paragraphs, so the modeled viewport moved with
  it and the box was correctly recorded — the test was
  rewritten with the line modeled in vp 1 and the candidate in
  vp 2; (iii) the text-only test inherited the same one-edit
  garble and matched for the same reason.
- New `tests/test_enigma_web_ocr_box_v13.py`, synthetic
  HTML only, fake OCR WITH word boxes (the v0.6 measured
  geometry input), no fixture, no live website, no JavaScript:
  (a) Lucias shape — garbled footer line, keyword `ignore`,
  unambiguous candidate → finding carries the box union,
  modeled position unchanged, verdict FAIL; same shape without
  a keyword → box carried, verdict PWB; fully matched page →
  no findings, no box anywhere; (b) crop module centres the
  circle on the box origin with source `web-ocr-word-box`,
  and the box viewport wins over `finding.page`; (c) no-box
  ocr-layer falls back to `web-gate-scaled-position`, no-box
  structural to `web-modeled-y-times-render-scale`, each with
  the existing source name; (d) active-content (`document`)
  → no placement, reason `crop-no-measurable-position`;
  structural with no render scale → `crop-no-render-scale`;
  viewport outside 1..n → `crop-position-outside-render`;
  (e) sidecar names `web-ocr-word-box` and records the box +
  viewport when used, and omits both fields otherwise; (f)
  ambiguity guards — non-unique candidate, other-viewport
  candidate, stopword-only overlap, text-only (synthetic)
  candidate, share 1.0, structural finding — all carry no box;
  (g) journal records carry the box as a list + viewport when
  present, nulls when absent; (h) versions pinned: web gate
  v0.13, PDF gate v0.12, crop format 1.2.0,
  `OCR_WORD_BOX_MIN_LEN` = 4.
- Version pins updated in the older test files (pin lines
  only): `test_enigma_span_sequence_v12.py`,
  `test_enigma_form_xobject_v10.py`, `test_enigma_parser_v09.py`,
  `test_enigma_step3_v08.py`, `test_enigma_web_geometry_v06.py`,
  `test_enigma_web_path_v05.py`,
  `test_enigma_instruction_precision_v11.py` (web gate v0.12 →
  v0.13); `test_enigma_crop_priority_v11.py` (crop format
  1.1.0 → 1.2.0, file name stays).
- Probes on the Dev VM before building (`probe_ocr_boxes.py`,
  `probe_lucias.py`, `probe_uniqueness.py`, VM
  `~/enigma-work/tmp-web/`): the per-case findings in §1.
  The main probe's 10 sub-pixel mismatches are explained in
  §1 (rounded render_scale), not real diffs.
- **Uniqueness validation — DONE, rule VALIDATED, 2026-12-07
  (probe completed; 129 lines, "DONE").** The uniqueness probe
  (`probe_uniqueness.py`, relaunched 2026-12-07 after a
  lambda-signature crash — the probe wrapped `ocr_tsv` with a
  one-argument lambda while the updated probe module calls it
  with `timeout=600`) recomputed peek missing-share and len≥4
  shared words for every rendered line in the modeled viewport
  ±1, for every ocr-layer finding with best_single share < 1.0
  (129 findings; Lucias f0 is in that set). Outcome: **exactly
  ONE finding in the whole corpus passes conditions (a)–(d):
  Lucias f0** (vp 1, n_sharing_len4 = 1, best share 0.75, box
  [506, 845, 774, 866]). The rule is NOT overturned — no
  revision before the re-run. Breakdown of the other 128:
  other-viewport 116 (the best candidate is not in the modeled
  viewport — the modeled viewport disagrees with the OCR
  viewport for nearly all partial-share findings, the model
  drifting from the render down long pages); sharers=0 in the
  modeled viewport 6 (stopword-only overlap, condition (c)
  refuses); sharers=2: 2; sharers=5: 2; sharers=7: 2
  (condition (d) refuses). Named cases under the rule: Lucias
  PASSES (unique len≥4 sharer in vp 1, and it is the best
  candidate). 2502.19918v2 f11 (the "genuine" table row) is
  refused — sharers=2 in vp 10, so the rule cannot tell it
  from f12, which is refused with sharers=5. 2501.08667v1 f2
  (wrong author) is refused — sharers=2. 2506.00418v1 f106/f109
  are refused — sharers=7 each. 2505.12864v1 f165/f166 are
  refused — sharers=0. 2505.15075v1 f3 (the "genuine"
  affiliation, dy 10.7) is refused — sharers=0: its candidate
  shares only <4-letter words. 2501.13461v1 f2 and
  2505.15075v1 f2 (the genuine vp_dist-1 author lines) are
  refused by condition (b), as designed. Modeled-viewport
  sharer distribution across the 129: 0 sharers 75, 1 sharer
  17, 2–14 sharers 37. Sixteen other-viewport rows have a
  unique sharer in the modeled viewport — a future relaxation
  of condition (b) could reach at most those 16, each still
  needing the sharer to be the best candidate; not this build.
  Expected re-run outcome: exactly ONE web crop moves to a
  box (Lucias); every other crop keeps its modeled position.
- Re-runs (Dev VM): recorded in
  `enigma-web-ocr-box-positions-2026-12-07.md` — see that
  report for measured before/after numbers. Headline: web 37
  rows, 0 verdict/count diffs, 1,325 findings both, crops 296
  (identical per technique), capped 999, no-position 17,
  outside-render 13, crop time 5.5 s, originals byte-identical;
  exactly ONE finding carries a box (Lucias f0, [506, 845,
  774, 866]) and its circle now lands on the mark (viewed
  live). PDF 112 rows, verdicts identical (FAIL 30 / PWB 68 /
  UNKNOWN 14), 0 findings carry a box, crops 1,675, with one
  ±1 OCR wobble on EricBrownResume (146 → 145, verdict
  unchanged) — the known wobble class, not a regression (see
  the run report).

## 6. Boundary the evidence does not prove

- The rule's coverage is narrow by design: 89.5% of ocr-layer
  findings share no counted word with any rendered line and
  carry no box; structural findings never carry one. Only the
  129 share<1.0 ocr-layer findings are even eligible, and
  conditions (b)–(d) cut that further. Lucias is the only
  keyword-carrying ocr-layer finding in the corpus — the
  keyword-crop gain is one doc, not seven. The 7 x-overflow
  keyword findings stay a named boundary.
- **A unique candidate can still be the wrong line.** Condition
  (d) only refuses when TWO lines share content words; a wrong
  line that is the SOLE sharer in its viewport passes it (the
  f12 caption-vs-table-row case is exactly this shape if the
  table row is the only sharer — the uniqueness probe, §5,
  decides whether f12 passes). The box is a render
  measurement the candidate line's words are at, not a claim
  the DOM text is at that box; an auditor reading the crop
  still sees the garbled OCR text the box rings, not the hidden
  text itself.
- The genuine cross-viewport cases are a known cost: the
  vp_dist-1 author line (2501.13461v1 f2, 2505.15075v1 f2)
  gets no box under condition (b).
- The box is the union of the candidate line's word boxes,
  which can include words the DOM line does not share (the
  Lucias box [506, 845, 774, 866] rings the whole garbled
  line, including 'Igor' and 'ACE'). The circle marks the
  line's start, not the shared words.
- No real document in either corpus carries a verified
  active-content object (0 in 3,031 docs at expansion) — the
  object-level check still has no real-document firing
  evidence (unchanged from v0.12).
- The finding keyword field records RAW text-level matches,
  verdict-independent (unchanged from v0.12).

## 7. Claim classification

- Verified: the Lucias miss re-measurement (box [506, 845, 774,
  866], origin (506, 855.5), +506.0 px horizontal, +44.3 px
  vertical from the modeled centre); the flagged-line /
  no-matched-line definition (§1); the 1,097/1,226 share-1.0
  count and the bucket counts; structural findings having no
  candidate (white-on-white best share 0.82–1.0, stopword
  coincidences; 46 visibility-hidden findings with no counted
  words); the 7 x-overflow modeled x values; the test counts
  in §5; the three development failures' causes (one-edit
  fuzzy tolerance, modeled-viewport movement); the uniqueness
  outcome (§5) — exactly one of 129 shortlisted findings
  passes the rule, Lucias f0, with the named genuine and
  wrong-line cases refused for the stated reasons.
- Recorded: the Dev VM probe evidence in §1; the box-recording
  rule as stated in §4a; the runner call-site change (to be
  recorded in the run report).
- Proposed: `OCR_WORD_BOX_MIN_LEN` = 4 (its thresholds reuse
  the existing counted-word machinery — no new threshold is
  introduced beyond the constant); the same-viewport-only
  condition (b) and the uniqueness condition (d) as the
  ambiguity guards; the box-origin circle centre.
- Unknown: whether any auditor opens the box-positioned crop
  and finds it more useful than the modeled one; the items
  in §6. (The re-runs are now measured, not unknown: web
  byte-identical on all 37 docs with exactly one crop moved
  to a box; PDF verdicts identical on all 112 docs with one
  ±1 OCR wobble on EricBrownResume — see the run report.)

## 8. Legacy behaviour source used without copying its control path

None. The box rule, the `_shortlist_viewports` /
`_best_candidate_line` helpers, `_ocr_word_box_for_line`, and
`web_crop_placement` are new code in `adapters/enigma_web.py` /
`adapters/enigma_crops.py`. The v0.6 measured-geometry
matching logic is the legacy behaviour: its ranking is reused
(the helpers extract the peek-only stage-2a ranking the match
already computed) and its control path is not copied — the box
code calls the same helpers the match calls, so a future
matching change moves both together. No PhantomLint code was
copied; its documents were used only as evaluation inputs on
the Dev VM, under Mike's standing approval for that
processing. The word list itself is unchanged from v0.1.

## 9. Temporal transfer

No relevant historical checkpoint exists for this lesson: the
box is a new field on a finding, and the crop-position problem
it fixes was measured on the v1.0/v1.1 runs on 2026-12-06/07,
not a lesson transferred from an earlier state. No temporal
replay was run; none is applicable. The v1.1 run numbers are
the baseline the re-run measures against (PhantomLint web 37
and PDF 112).
