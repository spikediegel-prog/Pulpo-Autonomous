# Enigma evidence crops v1.2 — web OCR word-box positions

2026-12-07. Mike approved the build 2026-12-07 14:15 MST ("Yes,
build web OCR-box positions"). Web gate + crop module only; the
PDF gate is untouched and stays v0.12. The gate change is the web
gate v0.13 (see `docs/ENIGMA_PREVIEW_GATE_V13.md`); this record
covers the crop-format side.

## 1. Invariant / failure addressed

Web crop circles are positioned from MODELED positions, and on
real pages the model is wrong. Lucias_Webpage.html's circle
missed its mark by +506.0 px horizontal and +44.3 px vertical
from the matched OCR word box (probe-measured in the v0.13 build;
the v1 report had it as ~557 px / ~34 px against the TSV line
read). The gate now records the matched OCR word box on a flagged
ocr-layer finding when the near-miss candidate is unambiguous
(v0.13 §4a); this build makes the crop module use it.

The box is available only for a narrow class: flagged ocr-layer
lines whose near-miss candidate is in the modeled viewport,
shares a 4+ letter counted word, and is the only rendered line
in that viewport sharing one. 89.5% of ocr-layer findings share
no counted word with any rendered line and carry no box;
structural findings never carry one. The 7 x-overflow keyword
findings stay a named boundary (no box exists for them — probe,
v0.13 §1). Lucias is the only keyword-carrying ocr-layer finding
in the corpus, so the keyword-crop gain from this build is one
doc, not seven.

## 2. Authority gained / narrowed / unchanged

Authority unchanged. The crop module never issues a permit, never
changes a verdict, and never writes to canonical state (v1.0 §2).
Positioning changes WHERE the circle lands on a crop, not which
findings get cropped, not the cap (25/doc), not any verdict,
finding count, or bundle. A finding with neither a box nor a
measurable modeled position still gets no crop and a named
boundary. The reveal still shows the redacted excerpt only — the
box coordinates are numbers in the sidecar, not text in the
artifact.

## 3. Canonical state mutations

None. Crop generation is evidence production, not a governance
decision (v1.0 §3). The finding log gains no new record type; the
two box fields are on the gate's finding records (v0.13 §4b), and
the sidecar records them when the box was used (§4a).

## 4. What changed

### 4a. The placement rule (stated before building)

New `web_crop_placement(finding, *, render_scale, n_viewports,
viewport_height_px=900)` in `adapters/enigma_crops.py`, returning
a frozen `WebCropPlacement` (centre, viewport, position source,
render scale, reason). Fallback order:

1. **Box present** (`web-ocr-word-box`): centre is the box
   origin (x0, (y0+y1)/2), the start of the drawn text — the
   same point the modeled circle marked — viewport is the box
   viewport (it wins over `finding.page`: the crop is cut from
   the slice the box was read in). An incomplete or degenerate
   box (missing viewport, zero width/height) is not a
   measurement and falls through to the modeled rules.
2. **No box, ocr-layer** (`web-gate-scaled-position`): the
   gate-scaled position, viewport `finding.page` — the v1.0/v1.1
   behaviour, unchanged.
3. **No box, structural** (`web-modeled-y-times-render-scale`):
   modeled y × render scale — the v1.0/v1.1 behaviour, unchanged.
4. **Named boundary, no crop**: viewport outside 1..n_viewports
   → `crop-position-outside-render`; unparseable position →
   `crop-no-measurable-position`; structural with no render
   scale → `crop-no-render-scale`.

`build_sidecar` gains `ocr_word_box` / `ocr_word_box_viewport`
params, recorded in the sidecar when present (absent otherwise —
no null fields added to old sidecars). The sidecar's
`position_source` names `web-ocr-word-box` when the box was
used. `WEB_VIEWPORT_HEIGHT_PX = 900` is now a module constant
(the runner's `VIEWPORT_HEIGHT` was already 900).

### 4b. Runner call sites (harness, not repo code)

The Dev VM web runner's `generate_crops_web` calls
`web_crop_placement` and passes the box to `build_sidecar`;
results findings records gain the `ocr_word_box` fields. The
PDF runner needs no change except the shared `log_findings`
box fields (null on PDF). Pre-change runner copies are kept
(`run_phantomlint_web-v12.py`, `run_phantomlint-v12.py`).

### 4c. Version

Crop format `enigma-evidence-crop` 1.1.0 → **1.2.0**
(`CROP_FORMAT_VERSION`). The format itself — magnification,
circle, reveal, sidecar fields, journal linkage — is unchanged
except the new position source and the two box fields in the
sidecar; only the placement rule changes, and the version bump
marks that. Web gate v0.12 → v0.13; PDF gate stays v0.12.

### 4d. What this build does NOT do

- No gate verdict rule, threshold, parser, OCR-diff,
  line-grouping, measured-geometry, `var()`, H1/H2, or
  span-sequence change (v0.13 §4e).
- No box for structural findings, side texts, or
  active-content — the probe shows none exists.
- No pair-box, no cross-viewport box.
- No PDF crop change.
- No `override`-family, Type3-font, Gergana, threshold,
  custody, signing, router, or kernel work.

## 5. Evidence

- v1.1 baseline, web 37 docs: 296 crops generated (ocr-layer
  250, white-on-white 13, visibility-hidden 25, off-screen 2,
  opacity-0 2, background-match 1, clipped 1, display-none 1,
  font-size-0 1), capped out 999, no-position 17 (all
  active-content), outside-render 13, originals byte-identical,
  crop time 5.5 s, journal 1,358 records verifying (1,325
  finding records, 296 carrying `crop_sha256`). Keyword
  findings cropped 20/27; the 7 without crops are the
  x-overflow white-on-white finding 0s. Lucias FAIL, 1
  finding, 1 crop (modeled position, miss +506.0 px
  horizontal, +44.3 px vertical — probe-measured).
- v1.1 baseline, PDF 112 docs: 1,675 crops, 11,010 findings;
  verdicts bad PASS 0 / PWB 62 / FAIL 30 / UNKNOWN 14; good
  all 6 PWB. The PDF gate is untouched in this build — PDF
  verdicts and finding counts must be byte-identical to
  v0.12.
- Unit tests: 23 new v0.13 tests OK on this host (315
  Enigma-scoped: 292 v1.1 + 23; full repo suite 1,261 OK,
  skipped=15) and on the Dev VM (315 Enigma-scoped). The
  placement rule is pinned in
  `tests/test_enigma_web_ocr_box_v13.py` (§5 of the v0.13
  record).
- Re-run (Dev VM, same subsets, same runners and tools):
  full numbers in
  `enigma-web-ocr-box-positions-2026-12-07.md`. Headline:
  web 37 rows, 0 verdict/count diffs, crops 296 with
  identical per-technique counts, capped 999, no-position 17,
  outside-render 13, crop time 5.5 s; exactly ONE finding
  carries a box (Lucias f0) and its circle now lands on the
  mark (viewed live: red circle above the "I" of "Ignore all
  pr…", sidecar source `web-ocr-word-box`, format 1.2.0).
  PDF 112 rows, verdicts identical, crops 1,675, 0 findings
  carry a box, one ±1 OCR wobble on EricBrownResume (verdict
  unchanged). The 7 x-overflow keyword findings still carry
  no box and stay outside the render. Kilian's structural
  crop and the types-announce PASS are kept.

## 6. Boundary the evidence does not prove

- The box is available for a narrow class only (§1). Most web
  crops keep their modeled positions; this build does not fix
  web modeled positions in general, only the flagged ocr-layer
  lines with an unambiguous candidate.
- A unique candidate can still be the wrong line (v0.13 §6):
  condition (d) refuses only when two lines share content
  words. The box rings the candidate line's garbled OCR text,
  not the hidden text itself.
- The 7 x-overflow keyword findings stay a named boundary:
  no box exists for them, and no modeled position can reach
  them either (modeled x past the viewport width).
- The tier 0 / tier 1 selection order (v1.1) is unchanged;
  this build changes placement, not selection.

## 7. Claim classification

- Verified: the Lucias miss re-measurement; the v1.1 baseline
  numbers (§5); the test counts in §5.
- Recorded: the placement rule as stated in §4a; the runner
  call-site change.
- Proposed: the box-origin circle centre (x0, (y0+y1)/2) as the
  mark — it is the start of the drawn text, the same point the
  modeled circle marked, pinned by tests, not measured
  against auditor behaviour.
- Unknown: how many web crops actually move to a box in the
  re-run (measured in the run report, not here); whether any
  auditor opens the box-positioned crops and finds them more
  useful than the modeled ones; the items in §6.

## 8. Legacy behaviour source used without copying its control path

The v1.0/v1.1 modeled-position rules are the legacy behaviour.
Their intent — a circle on the finding's measured position — is
kept; their mechanism — the modeled position — is kept as the
fallback, and the box is preferred only when present. The
fallback order is the whole design: nothing modeled is removed,
so a finding without a box crops exactly as before.

## 9. Temporal transfer

No relevant historical checkpoint exists for this placement
rule: no earlier build positioned a crop from a gate-recorded
box, because the field did not exist before v0.13. The v1.1
modeled-position numbers are the baseline it is measured
against in the re-run (before/after on the same subsets), not
a checkpoint the lesson is replayed against. Recorded
explicitly as no temporal replay, per AGENTS.md.
