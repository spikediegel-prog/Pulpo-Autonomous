# Enigma evidence crops v1.3 — box-carrying findings join tier 0

2026-12-07. Mike approved the build 2026-12-07 23:55 MST ("Yes,
build promoting box-carrying findings in the selector"). Crop
module only; both gates are untouched (web gate v0.14, PDF gate
v0.12). The gate change this closes is the web gate v0.14 (see
`docs/ENIGMA_PREVIEW_GATE_V14.md`); this record covers the
crop-format side.

## 1. Invariant / failure addressed

The v0.14 run recorded matched OCR word boxes for three web
findings — Lucias f0 ([506, 845, 774, 866], vp 1),
2505.12864v1 f191 ([9, 803, 1270, 821], vp 23),
2506.00418v1 f120 ([96, 583, 461, 594], vp 16) — but the run's
own crop generation cut a circle only for Lucias (its doc's
only finding). f191 and f120 are keyword-free at indices
191/120 on docs with 251/152 findings; the v1.1 selector
(keyword-first, 25/doc cap) capped them out and only findings
0–24 got crops. A box the selector never picks is a circle no
auditor ever sees. Placement was verified out-of-run in v0.14
(both circles land on their marks, viewed live); this build
makes the RUN itself cut those circles.

## 2. Authority gained / narrowed / unchanged

Authority unchanged. The crop module never issues a permit,
never changes a verdict, and never writes to canonical state
(v1.0 §2). Selection changes WHICH findings get cropped within
the unchanged cap, not the cap (25/doc), not any verdict,
finding count, or bundle. A finding with neither a box nor a
measurable position still gets no crop and a named boundary.
The reveal still shows the redacted excerpt only — the box
coordinates are numbers in the sidecar, not text in the
artifact.

## 3. Canonical state mutations

None. Crop generation is evidence production, not a governance
decision (v1.0 §3). The finding log gains no new record type;
four finding records change one field each (`crop_sha256`:
two gain a crop hash, two lose one — §5), and the hash chain
is recomputed by replaying the archived journal through
`BatchedJournal` (§4c).

## 4. What changed

### 4a. The selection rule (stated before building)

`select_crop_findings` in `adapters/enigma_crops.py`, tiers in
order:

- **0 — must-see:** the finding carries a keyword in
  `fail_keywords` (the receipt's verdict-driving keywords),
  OR it carries a well-formed measured OCR word box
  (`_has_measured_box`). Neither half demotes the other: a
  fail-keyword finding and a box finding in the same tier are
  ordered by gate index, and a box finding never displaces a
  keyword finding — it displaces tier 2.
- **1 — keyword-carrying:** unchanged (any
  `instruction_keywords`, none verdict-driving).
- **2 — everything else:** unchanged.

Gate order inside a tier is unchanged; the 25-crop/doc cap is
unchanged; the reveal is unchanged (redacted excerpt only).

"Carries a box" means four numbers with positive width and
height — the same validity rule `web_crop_placement` uses; an
incomplete or degenerate box is not a measurement there, so it
must not promote here either. The gate never writes a
degenerate box, so this changes nothing on real findings; it
is a guard, pinned by a test.

Rationale (recorded): a box means the position is measured,
not modeled — the finding an auditor can actually see is the
one that must not be capped out. Keyword findings and box
findings are both "must-see" evidence; neither tier demotes
the other.

### 4b. Displacement rule (stated before building)

The cap is 25/doc. If promoting the box findings displaced a
crop from ANY keyword-carrying finding (tier 0 or tier 1) on
any doc, the build was to STOP and report it before
finalizing. Displacement of tier-2 findings only is the
intended effect. Measured outcome (§5): no keyword finding
was displaced anywhere. The two displaced findings are both
tier 2, keyword-free, box-free: 2505.12864v1 f24 (ocr-layer)
and 2506.00418v1 f24 (visibility-hidden).

### 4c. Runner call sites (harness, not repo code)

No gate re-run, no OCR re-run. The Dev VM replay script
`~/enigma-work/replay_crops_v13.py` replays crop generation
on the stored v0.14 findings pool: it rebuilds `Finding`
objects from the archived results rows, recovers each doc's
full-precision `render_scale` (§4d), and calls the runners'
own `generate_crops_web` / `generate_crops_pdf` with the new
selector. It then rewrites the results rows (new `crops`
blocks + `crop_seconds`), recomputes the summary `crops`
blocks, and regenerates `findings.jsonl` by replaying the
archived journal records through a fresh `BatchedJournal`
with only the four affected `crop_sha256` values changed.

### 4d. Scale recovery (harness)

The results rows carry only `round(scale, 3)`, which would
shift structural circles by up to ~10 px. Full-precision
scales were recovered two ways, both from stored artifacts,
no OCR re-run:

1. From archived structural crop sidecars (20 docs).
2. For 8 docs whose only structural findings failed
   placement (huge-x white-on-white, outside the render — so
   no sidecar was ever written): by inverting the archived
   outside-render reason string, which records the centre to
   0.1 px. For a candidate viewport vp, scale =
   (recorded_y + (vp−1)·900) / modeled_y; the row's
   round(scale, 3) pins exactly one vp. The inverted value
   differs from the true scale by at most 0.05/modeled_y,
   which reproduces the reason string exactly and affects
   nothing else on those docs. Cross-checked wherever both
   sources exist (2507.01234v1: sidecar 0.7782858472331411
   vs inverted 0.778285, agreement to 1e-4).

### 4e. Version

Crop format `enigma-evidence-crop` 1.2.0 → **1.3.0**
(`CROP_FORMAT_VERSION`). The format itself — magnification,
circle, reveal, sidecar fields, journal linkage — is unchanged
except the selection rule and the version stamp in new
sidecars; only the tier rule changes, and the version bump
marks that. Web gate stays v0.14; PDF gate stays v0.12.

### 4f. What this build does NOT do

- No gate verdict rule, threshold, parser, OCR-diff,
  line-grouping, measured-geometry, `var()`, H1/H2,
  span-sequence, or (b′)/(d′) box-rule change.
- No cap change (25/doc), no reveal change (redacted
  excerpt only).
- No `override`-family, Type3-font, Gergana, threshold,
  custody, signing, router, or kernel work.

## 5. Evidence

- v1.1/v1.2 baseline, web 37 docs (v0.14 run): 296 crops
  generated, capped out 999, no-position 17, outside-render
  13, originals byte-identical, journal 1,358 records
  verifying. Keyword findings cropped 20/27; the 7 without
  crops are the x-overflow white-on-white finding 0s.
  Lucias FAIL, 1 finding, 1 crop (box-positioned).
  f191/f120 recorded boxes but no run crops.
- v1.1/v1.2 baseline, PDF 112 docs (v0.14 run): 1,675 crops,
  11,011 findings; verdicts FAIL 30 / PWB 68 / UNKNOWN 14;
  0 findings carry a box.
- Unit tests: 13 new v1.3 tests OK on this host (336
  Enigma-scoped: 323 v0.14 + 13; full repo suite 1,282 OK,
  skipped=15) and on the Dev VM (336 Enigma-scoped). The
  rule is pinned in `tests/test_enigma_crop_priority_v13.py`:
  box joins tier 0 with a fail-keyword finding; box outranks
  tier 1 and tier 2; box does not displace a fail-keyword
  finding at the cap; the v0.14 shape (box displaces tier 2
  only); degenerate box does not promote; missing box
  attribute means none (PDF selection byte-identical to
  v1.1); box without fail keywords is still tier 0; box
  finding without a position is selected but not cropped;
  box finding outside the render raises, never guesses;
  reveal carries the excerpt only. Version pins in the v1.1,
  v13, and v14 test files moved to 1.3.0.
- Re-run (Dev VM, crop-only replay on the v0.14 findings
  pool, same stored renders): full numbers in
  `enigma-evidence-crops-box-priority-2026-12-07.md`.
  Headline: web 37 rows, crops **296** (unchanged — see the
  correction below), per-doc PNG sets and hashes identical
  to v0.14 except the two box docs; PDF 112 rows, crops
  **1,675**, PNG sets and hashes byte-identical throughout.
  Both new run crops are byte-identical to the v0.14
  out-of-run verification crops (same PNG md5s) and their
  circles land on their marks, viewed live. The regenerated
  journals verify under `DurableJournal.read(verify=True)`:
  1,358 web + 11,123 PDF records; exactly four finding
  records changed `crop_sha256` (f191/f120 gained, the two
  f24s lost). Baselines archived in place on the VM
  (`phantomlint-run-web-crops-v14/`,
  `phantomlint-run-crops-v14/`).

### Correction to the build brief's expected count

The brief expected web crops 296 → 298. That arithmetic was
wrong: both box docs were already at the cap (2505.12864v1
generated 24 only because finding 1, active-content, consumes
a slot without a crop; 2506.00418v1 generated 25). Under
v1.3, f191/f120 take f24's slot on each doc; f1 still
consumes its slot. So the total stays **296** and the change
is two swaps, not two additions. The displacement rule (§4b)
anticipated exactly this (tier-2 displacement as the
intended effect); no keyword finding was displaced, so no
hard stop was triggered. The rule is correct; the brief's
expected total was not, and the measured number governs.

## 6. Boundary the evidence does not prove

- The ±2 bound and (d′) depletion-dependence are v0.14
  properties this build inherits, not things it measures:
  whether (d) should be evaluated on raw indexes is still
  UNKNOWN, and whether the ±2 bound generalises beyond
  these 37 docs is UNKNOWN.
- A unique candidate can still be the wrong line (v0.13 §6);
  f120's box rings a heavily garbled line — an auditor sees
  garbage, but the circle lands where the line rendered.
- The 7 x-overflow keyword findings stay a named boundary:
  no box exists for them, and no modeled position can reach
  them either.
- The tier 0 / tier 1 / tier 2 order is a priority claim,
  not an auditor-behaviour measurement: no auditor has
  observed a box-positioned run crop and found it more
  useful than the crop it displaced.
- The replay's scale inversion is exact only as far as the
  recorded reason strings reach (0.1 px); it was
  cross-checked on one doc (2507.01234v1) and asserted
  identical on all eight inverted docs via the unchanged
  boundary lists.

## 7. Claim classification

- Verified: the v0.14 baseline numbers (§5); the replay
  counts and the four journal changes (§5); the test counts
  in §5; the two run-crop circle placements, viewed live.
- Recorded: the tier rule as stated in §4a; the
  displacement rule and its measured outcome (§4b, §5); the
  replay method and scale recovery (§4c, §4d).
- Proposed: box-carrying findings as tier-0 "must-see"
  evidence — the promotion is a judgement that a measured
  position is worth a capped-out tier-2 crop, pinned by
  tests, not measured against auditor behaviour.
- Unknown: whether any auditor opens the box-positioned run
  crops and finds them more useful than the displaced tier-2
  crops; the items in §6.

## 8. Legacy behaviour source used without copying its control path

The v1.1 keyword-tier order is the legacy behaviour. Its
intent — FAIL-driving and keyword-carrying findings first —
is kept; its mechanism — tiers by keyword only — is extended,
not replaced, with the box half of tier 0. Nothing keyword
loses its place: the new tier 0 is a superset of the old
tier 0 plus box findings, and gate order inside a tier is
unchanged, so a doc with no box findings selects exactly as
in v1.1 (the PDF run proves it: byte-identical).

## 9. Temporal transfer

No relevant historical checkpoint exists for this selection
rule: no earlier build promoted a finding on a measured
position, because the box field did not exist before v0.13
and the ±2 relaxation that produced the second and third
boxes did not exist before v0.14. The v0.14 run numbers are
the baseline it is measured against in the replay
(before/after on the same findings pool), not a checkpoint
the lesson is replayed against. Recorded explicitly as no
temporal replay, per AGENTS.md.
