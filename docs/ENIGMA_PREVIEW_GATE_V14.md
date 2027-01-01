# Enigma Preview gate v0.14 — ±2 same-viewport relaxation for web OCR boxes

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-07 22:57 MST ("Yes, build the ±2 relaxation") after reading the
probe report
(`goals/pulpo-ai-governance-layer/files/enigma-web-ocr-box-same-viewport-probe-2026-12-07.md`).
Scope is the web gate ONLY, then a re-run of the web subset (PhantomLint
web 37, plus crops) and the PDF subset (PhantomLint 112) to confirm no
regression. Do NOT change the gate's verdict rules, thresholds (10 MiB,
50 pages), parser, OCR diff, line-grouping, measured-geometry matching
logic, `var()` resolution, the H1/H2 rule, the v0.12 span-sequence
matcher, or the verdict set (PASS / PASS_WITH_BOUNDARIES / FAIL /
UNKNOWN stays). No gate verdict-rule change in this build. No crop
module change: the v0.13 crop format 1.2.0 already consumes the box
and its viewport, so the crop format does not move.

## 1. Invariant / failure addressed

The v0.13 same-viewport condition (b) — the candidate must be in the
modeled viewport — refuses genuine cross-viewport candidates. The
probe in this build's lineage (Dev VM, 2026-12-07, read-only,
`probe_relax_vp.py` in `~/enigma-work/tmp-web/`) measured it exactly:

- The modeled viewport disagrees with the OCR viewport for nearly
  all partial-share findings (116/129): the model drifts from the
  render down long pages. Best-candidate offset: mean −6.16
  viewports, median −2, range −35..+14; 92 negative / 12 zero /
  25 positive. |offset| grows down the page (modeled vp 1–5 mean
  1.6 → 41–70 mean 31.0) — model drift, not scatter.
- The v0.13 "16 at most" ceiling was overstated twice over.
  Recomputed in-order (at the claim state the box rule sees): 12
  other-viewport findings have exactly 1 sharer in the modeled
  viewport — and **0 of those 12 pass** the relaxed rule, because
  (d) across all viewports finds sharers elsewhere. The 4 findings
  that do pass under an unbounded relaxation are a different set:
  all 4 have **0 sharers in the modeled viewport**.
- Of the 4 unbounded newly passing findings, 3 are judged likely
  correct and 1 likely wrong:
  - 2505.12864v1 f191 — likely CORRECT, distance −2, distinctive
    German compound word (`strafverfahrensrecht`); only other
    sharer is the adjacent line in the same passage.
  - 2506.00418v1 f120 — likely CORRECT, distance −2, `muscle` is
    raw-unique (exactly 1 raw sharer in the whole document).
  - 2505.12864v1 f97 — likely CORRECT, distance +5, only line in
    the document containing the DOM content; the ±2 bound trades
    it away for precision.
  - 2506.00418v1 f139 — likely WRONG, distance −12, shares only
    the generic word `part`; the box would ring an unrelated
    annotation-bias sentence. This is the failure the
    same-viewport condition guards against, and the reason the
    recommendation is a bound, not an open relaxation.
- Counts per bound (shortlist candidate, totals include Lucias):
  any 5 (4 newly), ±2 3 (2 newly), ±1 1 (0 newly). The global
  candidate variant reaches the same 2 with no bound, as a
  cross-check — but it changes the candidate definition, so the
  build keeps the stage-2a shortlist candidate and relaxes only
  the viewport condition.
- A wrong circle is worse than a missing circle: a wrong circle
  actively points an auditor at an unrelated sentence, while a
  missing circle is the status quo (a named boundary). The ±2
  bound is the only variant measured that adds circles and adds
  no wrong one.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which decides.
No new authority plane, router, executor, ledger, or memory system.
The box is evidence positioning for the crop module only — it
changes no verdict, no finding count, no bundle, and no log
record except the two fields already added in v0.13 (§4c of V13).
A box never promotes, demotes, or re-orders a finding. The
relaxation only changes WHICH flagged findings carry a box, from
1 to 3 in this corpus.

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus the
injected OCR callable; it writes no canonical state. The only
writes are the finding-log records described in V01, unchanged in
shape from v0.13. No new fields on `Finding`, no journal change.

## 4. What changed

### 4a. The box-recording rule (stated before building)

v0.13 rule, conditions (b) and (d) replaced; (a) and (c) unchanged:

(a) unchanged: the stage-2a best candidate exists, is
    non-synthetic, and shares ≥1 counted word (share < 1.0);
(b') REPLACES (b): |candidate_viewport − modeled_viewport| ≤
    `OCR_WORD_BOX_MAX_VIEWPORT_DELTA` = 2 (PROPOSED, probe-backed
    — ±2 admits exactly the 2 likely-correct findings, ±1
    admits 0, no bound additionally admits the likely-wrong
    f139 at distance −12);
(c) unchanged: the candidate shares ≥1 counted word of length
    ≥ 4 (`OCR_WORD_BOX_MIN_LEN` = 4);
(d') REPLACES (d): NO OTHER rendered line in ANY viewport shares
    any len≥4 counted word with the DOM line — evaluated at
    match time, as probed. (d) is NOT re-evaluated on raw
    indexes: the probe explicitly did not settle that, and it is
    out of scope for this build (see §6).

Box = union of the candidate line's word boxes, viewport-local
render px, with the candidate's viewport. Fallback order in the
crop module unchanged: `web-ocr-word-box` →
`web-gate-scaled-position` (ocr-layer) →
`web-modeled-y-times-render-scale` (structural) → named boundary.

Expected outcome (probe-measured — verified by the re-run, not
assumed): exactly 2 newly pass — 2505.12864v1 f191 (dist −2)
and 2506.00418v1 f120 (dist −2). Lucias f0 still passes.
2505.12864v1 f97 (dist +5) and 2506.00418v1 f139 (dist −12,
likely wrong) must NOT pass. Counts per bound (totals include
Lucias): shortlist ±2 = 3, ±1 = 1, any = 5.

### 4b. Gate code (`adapters/enigma_web.py`)

- `WEB_GATE_VERSION` `enigma-web-gate-v0.13` → **v0.14**.
- New `OCR_WORD_BOX_MAX_VIEWPORT_DELTA = 2` (PROPOSED, v0.14,
  probe-backed) with the probe evidence in its comment.
- `_ocr_word_box_for_line`: the (b) check becomes
  `abs(candidate.viewport - modeled_vp) >
  OCR_WORD_BOX_MAX_VIEWPORT_DELTA`; the (d) loop becomes a loop
  over ALL viewports' rendered lines instead of
  `by_viewport.get(modeled_vp, [])`. Docstring updated to v0.14,
  conditions (b')/(d'), including the order-dependence note:
  (d') is evaluated at match time, so a pass can rest on
  claimed-away competitors rather than raw uniqueness.
- `check()`'s flagged-line branch comment updated (v0.13,
  relaxed to ±2 in v0.14). The call itself is unchanged.
- No other gate code touched: `_best_candidate_line`,
  `_measure_dom_line`, `_shortlist_viewports`, the diff,
  line-grouping, `var()` resolution, H1/H2, span-sequence
  matcher, thresholds, verdict set all unchanged.

### 4c. Crop module (`adapters/enigma_crops.py`)

- NO CHANGE. Crop format stays **1.2.0**. `web_crop_placement`
  already takes the box viewport over `finding.page` (pinned by
  the v0.13 test `test_box_in_other_viewport_uses_box_viewport`),
  so a box in vp 3 on a finding modeled in vp 1 already cuts
  the crop from the right slice. The v0.14 re-run exercises that
  path on real documents for the first time (f191's box is in
  vp 23, f120's in vp 16 — see the run report).

### 4d. Versions

Web gate `enigma-web-gate-v0.13` → **v0.14**. PDF gate stays
**v0.12** (no behaviour change; no PDF file touched). Crop
format stays **1.2.0**. Parser, OCR diff, thresholds (10 MiB,
50 pages), `var()` resolution, H1/H2 rule, v0.12 span-sequence
matcher, verdict set unchanged.

### 4e. What this build does NOT do

- No verdict-rule, threshold, parser, OCR-diff, line-grouping,
  measured-geometry, `var()`, H1/H2, or span-sequence change.
- No (d) re-evaluation on raw indexes (probe did not settle it).
- No global-candidate variant (the probe's cross-check, not the
  recommendation — it changes what "the candidate" means).
- No box for structural findings, side texts, or active-content.
- No pair-box (stage-2b pairs span two lines).
- No PDF crop change, no CrackedPDFs re-run (v0.13 did not run
  it; the web gate change cannot affect the PDF path, and the
  PDF no-regression run covers it).
- No probe-harness fix: the probe's join bug (DOM-text-hash
  join mislabeled 14/129 records) is recorded in the probe
  report and in the run report; the harness scripts are VM-only
  probe scripts, out of scope for this build. The build does
  NOT trust per-finding labels from the old probe records —
  the 2 new passers (and Lucias) are verified by reading the
  actual findings from the fresh v0.14 run.
- No `override`-family, Type3-font, Gergana, threshold,
  custody, signing, router, or kernel work.

## 5. Evidence

- Full suite on this host: **1,269 tests OK, skipped=15**
  (1,261 v0.13 + 8 new v0.14). Enigma-scoped: **323 tests OK**
  (315 v0.13 + 8 new). No regression.
- New `tests/test_enigma_web_ocr_box_v14.py`, synthetic HTML
  only, fake OCR WITH word boxes, no fixture, no live website,
  no JavaScript: (a) candidate 2 viewports later carries a box
  (modeled vp 1, candidate vp 3, box viewport 3) and candidate
  2 viewports earlier carries a box (modeled vp 3 via 94 filler
  paragraphs, candidate vp 1, box viewport 1 — the f191/f120
  shape); (b) candidate 3 viewports away carries no box in
  both directions (+3, −3 via 141 fillers), and candidate 12
  viewports away carries no box (−12 via 600 fillers, modeled
  vp 13 — the f139 shape); (c) a sharer in ANOTHER viewport
  refuses the box under (d') (candidate vp 3, sharer in vp 2
  sharing "return" — under v0.13's modeled-viewport-only (d)
  that sharer would not have refused); (d) Lucias (distance 0)
  still carries its box, unchanged from v0.13; (e) versions
  pinned: web gate v0.14, PDF gate v0.12, crop format 1.2.0,
  `OCR_WORD_BOX_MAX_VIEWPORT_DELTA` = 2, `OCR_WORD_BOX_MIN_LEN`
  = 4.
- One test failure during development was a test-fixture bug,
  not a gate bug, and it taught something recorded here: the
  three filler tests first failed with zero findings because
  the gate fails closed (UNKNOWN) when a modeled viewport has
  DOM text but no OCR viewport was returned — the fake OCR
  supplied only viewports 1–2 while the DOM reached vp 3/4/13.
  The fixtures were fixed by giving the further viewports
  unrelated OCR text; the gate's fail-closed behaviour is
  correct and was left untouched.
- `tests/test_enigma_web_ocr_box_v13.py`: the other-viewport
  test moved its candidate from vp 2 (distance 1 — now
  legitimately boxed under v0.14) to vp 4 (distance 3) so it
  still pins the bound, and its version pin moved to v0.14.
  All other v0.13 tests are unaffected (same-viewport,
  stopword, synthetic, structural cases do not depend on (b)).
- Version pins updated in the older test files (pin lines
  only): `test_enigma_span_sequence_v12.py`,
  `test_enigma_form_xobject_v10.py`, `test_enigma_parser_v09.py`,
  `test_enigma_step3_v08.py`, `test_enigma_web_geometry_v06.py`,
  `test_enigma_web_path_v05.py`,
  `test_enigma_instruction_precision_v11.py` (web gate v0.13 →
  v0.14).
- Re-runs (Dev VM): recorded in
  `enigma-web-ocr-box-positions-v14-2026-12-07.md` — see that
  report for measured before/after numbers. Headline: web 37
  rows, verdicts identical to v0.13 (FAIL 26 / PWB 5 / UNKNOWN 4
  / PASS 2), findings 1,325, exactly 3 findings carry a box
  (Lucias f0 + f191 + f120). The run's own crop generation did
  NOT cut circles for f191/f120: the v1.1 selector (keyword-first
  tiers, 25/doc cap) capped them out — both are keyword-free,
  at indices 191/120 on docs with 251/152 findings, and only
  findings 0–24 got crops. Placement was verified instead via
  two out-of-run verification crops that replicate
  `generate_crops_web` exactly (`web_crop_placement` +
  `make_crop` + `build_sidecar` on the stored slices), and both
  new circles land on their marks (viewed live): f191's circle
  rings the opening quote of the `"Strafrecht und S...` passage;
  f120's rings the start of the garbled `SCIQ` line. The
  selector gap is recorded in the run report as a finding, not
  smoothed over — a box the selector never picks is a circle no
  auditor ever sees. PDF 112 rows, verdicts identical
  (FAIL 30 / PWB 68 / UNKNOWN 14), 0 findings carry a box,
  findings 11,009 → 11,011 on two OCR-wobble findings (verdicts
  unchanged — see the run report).

## 6. Boundary the evidence does not prove

- (d') is order-dependent (depletion-dependent): all 4 relaxed
  passes in the probe were depletion-dependent (raw sharer
  counts exceed match-time counts: f139 raw 4 → match-time 1;
  f191 raw 2 → 1; f120 raw 3 → 1; f97 raw 3 → 1). Lucias is
  genuinely unique raw. The build uses match-time evaluation
  as probed, and verifies the 2 new passers' match-time sharer
  counts directly in the gate run, not via the probe's analysis
  records — but the rule can still pass on claimed-away
  competitors. Whether (d) should be evaluated on raw indexes
  is still UNKNOWN and out of scope here.
- A unique candidate can still be the wrong line. Condition
  (d') only refuses when TWO lines share content words; a wrong
  line that is the SOLE sharer across all viewports passes it.
  The box rings the candidate line's garbled OCR text, not the
  hidden text itself. f120's box rings a heavily garbled line;
  an auditor sees garbage, but the circle lands where the line
  rendered.
- The ±2 bound is a precision/recall trade at this corpus
  scale, not a model of the drift (the drift grows with page
  position, so any fixed bound is depth-dependent). Whether it
  generalises beyond these 37 docs is UNKNOWN.
- The probe-harness join bug is not fixed (see §4e): per-finding
  labels from the v0.13 uniqueness probe and the relaxation
  probe carry the same risk for repeated-text lines. The v0.14
  build result itself is unaffected: the 2 new passers and
  Lucias are verified from the fresh run's findings, not from
  probe records.
- f97 (dist +5, likely correct) is traded away by the bound —
  the one finding the recommendation sacrifices for precision.
- The crop selector does not know about boxes: the v1.1
  priority (keyword-carrying findings first, 25/doc cap) capped
  out both new box-carrying findings in the v0.14 run, because
  both are keyword-free at high indices (191/120). A box the
  selector never picks is a circle no auditor ever sees. Whether
  box-carrying findings should be promoted in the selector is a
  separate crop-module decision, not taken here.
- The 7 x-overflow keyword findings stay a named boundary.
- No real document in either corpus carries a verified
  active-content object (0 in 3,031 docs at expansion) — the
  object-level check still has no real-document firing
  evidence (unchanged from v0.12).
- The finding keyword field records RAW text-level matches,
  verdict-independent (unchanged from v0.12).

## 7. Claim classification

- Verified: the probe's drift measurement (mean −6.16, median
  −2, range −35..+14; |offset| growing down the page); the
  ceiling recomputation (16 → 12 in-order → 0 passing); the
  per-bound counts (shortlist ±2 = 3, ±1 = 1, any = 5, totals
  include Lucias); the per-finding judgments (f191/f120 likely
  correct, f97 likely correct but traded away, f139 likely
  wrong); the test counts in §5; the development failure's
  cause (fail-closed on a modeled viewport with no OCR
  viewport); the re-run outcome (§5, run report) — exactly 3
  box-carrying findings, both new circles landing on their
  marks.
- Recorded: the relaxed rule as stated in §4a; the runner
  call-site (unchanged — the v0.13 harness already records the
  box); the join-bug risk note.
- Proposed: `OCR_WORD_BOX_MAX_VIEWPORT_DELTA` = 2 (its
  thresholds reuse the existing counted-word machinery — no
  new threshold is introduced beyond the constant); (d') across
  all viewports; the box-origin circle centre.
- Unknown: whether any auditor opens the box-positioned crops
  and finds them more useful than the modeled ones; whether
  the ±2 bound generalises; whether (d) should be evaluated on
  raw indexes; the items in §6. (The re-runs are now measured,
  not unknown: web byte-identical on all 37 docs except the 2
  new boxes; PDF verdicts identical on all 112 docs — see the
  run report.)

## 8. Legacy behaviour source used without copying its control path

None. The (b')/(d') change is a two-line rule change inside
`_ocr_word_box_for_line` (v0.13) plus a new constant. The v0.6
measured-geometry matching logic is the legacy behaviour: its
ranking is reused (the box code calls the same helpers the
match calls), and its control path is not copied. No
PhantomLint code was copied; its documents were used only as
evaluation inputs on the Dev VM, under Mike's standing
approval for that processing. The word list itself is unchanged
from v0.1.

## 9. Temporal transfer

No relevant historical checkpoint exists for this lesson: the
±2 bound was measured on the v0.13 corpus state on 2026-12-07,
not a lesson transferred from an earlier state. No temporal
replay was run; none is applicable. The v0.13 run numbers are
the baseline the re-run measures against (PhantomLint web 37
and PDF 112).
