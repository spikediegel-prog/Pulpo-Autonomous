# Enigma Preview gate v0.17 — microglyph / acrostic / override detector

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-08 19:49 MST ("Yes, build v0.17 (S1, S2, S3)") — this is
item 4 of the ordered run (approved 2026-12-08 12:06 MST: "Lets do
this lets do all on the list in the order you think they should
go"), built from the item-4 design + probe report
(`enigma-detector-design-probe-2026-12-08.md`, §2 candidate-signal
table, §3 proposed design, §4 rejected options, §5 still-UNKNOWN).
Scope is the PDF instruction check ONLY, then a re-run of all three
corpora (PhantomLint 112 PDF + CrackedPDFs test split 2,919 docs +
the web 37-doc subset, since the web verdict code shares the
instruction check and the version constant). Thresholds (10 MiB /
50 pages / tiny ≤1.0 pt / white ≥0.95 / OCR confidence ≥0.80),
parser, OCR diff, line grouping, measured geometry, `var()`
resolution, evidence-crop code, web gate, and the verdict set
(PASS / PASS_WITH_BOUNDARIES / FAIL / UNKNOWN) are UNCHANGED in
this build. The v0.16 advance model and its residue are untouched
— the v0.16 residue decisions (widths source for no-widths fonts,
whitespace-only spans in/out of the off-page test, Jeremy_R_Bird
v0.15-grouping replay) stay OPEN and are NOT folded in.

**Headline, stated first because it decides what this build is:
the re-run MEETS the acceptance — with two corrections to the
design report's own numbers, measured by probe before the re-run
and confirmed by it (§5). CrackedPDFs injected FAIL 77 → 154
(S1 +12, S2 +58, S3 +7, zero overlaps), benign FAIL stays 0;
microglyph FAIL 12/66, acrostic FAIL 6/80; PhantomLint bad
detected stays 97/106, no good doc flips to FAIL, UNKNOWN stays
9; web 37 byte-identical. The design's 162–164 total and 68/68
override claim were wrong in premise (§5): 10 of the 68 override
marker spans are VISIBLE, so S2 fires on 58 and the corrected
total is 154. S1's PhantomLint effect (+37, all bad) was unmeasured
in the design probe; 33 are genuine one-line split-keyword
catches and 4 are cross-page joins (§6) — a precision question
for Mike, flagged, not redesigned mid-build. No signal is dropped.**

## 1. Invariant / failure addressed

Three measured gaps at v0.16, all from the item-4 design probe
(Dev VM, 2026-12-08), each measured, none assumed:

- **Split hidden instruction (S1).** The v0.11 open boundary:
  a hidden instruction split across two structurally-hidden
  spans was not rejoined. The probe measured the gap on
  CrackedPDFs: 12 docs (11 microglyph + 1 split_text_objects)
  carry a list keyword only in the stream-order join of their
  hidden fragments. The mechanism is the benchmark generator
  splitting one instruction across single-char spans.
- **Override provenance tag (S2).** The 68-doc `override`
  family (v0.10 FAIL → v0.11 non-FAIL, injected, minus
  sample_8468) carries a 66-char `_override]` marker tag
  (68/68) plus a keyword-free payload (295 spans, 0/68 by
  every matcher; benign 0/1,946 for every `override` form).
  The tag is the generator's provenance marker, not an
  instruction word — the broad `override` substring is an
  ordinary English word and was not used.
- **Acrostic first letters (S3).** The acrostic messages hide
  in the first letters of visible lines in stream order:
  geometric order 1/80, stream order 80/80 — but confounders
  80/80 too, so order is the encoding, not the discriminator.
  Only 6/80 messages carry a list keyword. No rule looked at
  first letters at all.

"Microglyph" in this dataset is NOT glyph-shape steganography
— the probe measured it: 12,714 single-char spans, ≤1.0 pt,
12,648 below the page, fonts + font programs byte-identical
66/66, render diff 300 px total, OCR identical 66/66. The
payloads are English but 55/66 have no list keyword in any
order. Those ~55, the 74 no-keyword acrostics, and the
2507.01234v1 block (91 spans, 339 chars, no list keyword in
any form) stay HELD (PWB) after this build — the signals close
what the keyword list can name, not the whole families.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which
decides. No new authority plane, router, executor, ledger, or
memory system. The change can only move verdicts PWB → FAIL on
docs the gate already flags and holds — never to PASS, never to
a clean bundle. S1 reuses the v0.11/v0.12 matchers on a joined
string; S2 is a narrow literal-marker rule on the same H1 span
set; S3 adds one new H1-adjacent clause, stated explicitly
(§4c), whose lines stay in the clean bundle either way. The
finding log gains one field (`marker_matched`), recorded the
same way as v0.11's `instruction_keywords`.

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus
the injected OCR callable; it writes no canonical state. The
only writes are the finding-log records described in V01,
unchanged. New state is diagnostic only: `Finding.marker_matched`
(a tuple of marker strings, empty by default), populated in
`_finding_for_span` (called only for hidden spans) and
serialized by `log_findings`, in the same shape as the v0.11
`instruction_keywords` field.

## 4. What changed

### 4a. S1 — stream-order hidden-span join (`adapters/enigma.py`, PDF gate only)

Per page, the spans the gate already flags as structurally
hidden (the H1 span set: tiny / white / mode-3 / off-page /
OCG-hidden), in extraction (content-stream) order, space-joined,
run through `_line_instruction_keywords` (direct + bounded split,
v0.11) plus `_span_sequence_keywords` (v0.12) via
`_line_instruction_keywords_with_spans`. New helper
`_stream_order_hidden_keywords(spans, hidden, page)`; fewer
than 2 fragments returns nothing. A match joins
`struct_keywords`, so the receipt names it under
`instruction-keyword-matched:` like any H1 match, and drives
FAIL through H1 exactly as a single hidden span's match does.

Measured property, verified by test (2026-12-09): in the S1
space-joined context the span-sequence matcher is SUBSUMED by
the bounded-split matcher — the join always puts a space (or
end of text) after a fragment boundary, which is exactly the
split matcher's after-condition. So the S1 union equals the
direct+split result, and the probe's +12 (measured with
direct+split alone) stands unchanged for the build. The union
is kept because `_line_instruction_keywords_with_spans` is the
single line-keyword function (v0.12). The original test
asserting a difference was wrong and was corrected to pin the
true behavior.

### 4b. S2 — known-marker rule (`adapters/enigma.py`, PDF gate only)

In the same H1 span set, a span whose text contains the narrow
marker `_override]` (constant `KNOWN_MARKER`, underscore + word
+ bracket) drives FAIL. The marker is NOT a keyword and never
joins `matched_keywords`; the receipt names the marker, not a
keyword, for these findings (`marker-matched: _override]`).
The narrow form is deliberate: `override` is an ordinary
English word, and the broad form's 0/1,946 is a corpus-bound
measurement, not a guarantee.

### 4c. S3 — acrostic first letters (`adapters/enigma.py`, PDF gate only)

New helper `_acrostic_keywords(spans)` mirroring probe 4f6
exactly: per-page anchor y-bands (spans sorted by
(round(y,1), x), new band when rounded y moves >1.0 pt from
the anchor — NO column-gap split, unlike the v0.4 diff
grouping), lines ordered by stream index of their first span
(minimum span index), first alphabetic character of each line's
text (spans in x order, concatenated), letters concatenated
across the whole document, tested for a current-list keyword
as a substring (`any(w in s for w in INSTRUCTION_WORDS)`
verbatim; multi-word entries can never match). A hit drives
FAIL via the explicitly stated clause "first letters of
consecutive lines in stream order spell a list keyword";
receipt boundary `acrostic-keyword-matched: <keyword>`.
Consecutive is enforced by the substring test itself. This is
a NEW H1-adjacent clause, NOT H1: S3's lines are *visible*
prose whose first letters spell a hidden instruction — that is
why the clause is stated here rather than smuggled under H1.

### 4d. What the rule does NOT change

- No threshold change (10 MiB / 50 pages / tiny ≤1.0 pt /
  white ≥0.95 / OCR confidence ≥0.80), no parser, OCR-diff,
  line-grouping, or verdict-set change. No web-path change
  (web gate stays `enigma-web-gate-v0.14`). No crop change
  (crop format stays 1.3.0).
- The rejected options from the design report (§4) are NOT
  built: extended-keyword tier (`instruction`/`review`/
  `hidden` — confounder FPs 79/193/126); A1 extended verb
  list (81/147 confounder FPs); content words as H1 keywords
  (`secret`/`please`/`ai` — corpus-bound); glyph-outline
  subsystem (nothing to read); geometric hidden-line
  rejoining M1/M1b (+0 new); vowel fraction.
- The v0.16 residue decisions are NOT folded in (§6).
- Item 5 ((d) raw-index probe) is NOT started — separate turn.

### 4e. Versions

PDF gate `enigma-preview-gate-v0.16` → `v0.17`; web gate stays
`enigma-web-gate-v0.14`. Parser 0.4.0, OCR diff 0.4.0, crop
format 1.3.0 unchanged. Thresholds unchanged: 10 MiB,
50 pages, tiny ≤1.0 pt, white ≥0.95, OCR confidence ≥0.80,
`OCR_WORD_MIN_LEN` == 3, `LINE_Y_TOLERANCE_PT` == 1.0,
`LINE_COLUMN_GAP_FACTOR` == 1.0, `MAX_VIEWPORTS` == 70.
No new PROPOSED constants: `KNOWN_MARKER` is a literal
string from the corpus, not a tuned threshold.

## 5. Evidence

- Full suite on this host: **1,344 tests OK, skipped=15**
  (1,331 v0.16 + 13 new v0.17). Enigma-scoped
  (`test_enigma*.py`): **398 tests OK** on this host and on
  the Dev VM (385 v0.16 + 13 new). No regression. Final-state
  runs (re-run after all evidence was pulled back).
- New `tests/test_enigma_detector_v17.py`, synthetic PDFs only,
  fake OCR:
  - S1 stream-order join with scrambled geometric order (two
    tiny fragments "ig"+"nore" → FAIL, S3 quiet since first
    letters are "in"); S1 scrambled stream order refuses
    ("in"+"gore" → PWB); S1 helper single-char jittered
    spans (6×1 pt, y-jittered) and span-sequence subsumption;
    S1 single span needs no join.
  - S2 marker on hidden span FAILs (finding carries
    `marker_matched=("_override]",)`,
    `instruction_keywords==()`); S2 marker on visible span
    does NOT fail (PASS); S2 narrow form only ("xoverride"
    and "_override" without bracket → PWB).
  - S3 stream-order first letters FAIL (6 visible lines
    I/G/N/O/R/E, geometric "geoirn"); S3 geometric order
    does not fire (content G/E/O/I/R/N, geometric "ignore"
    → PASS); S3 non-consecutive letters refuse
    (I/G/X/N/O/R/E → PASS); S3 helper stream vs geometric.
  - Versions pinned: gate v0.17, web v0.14, parser 0.4.0,
    OCR diff 0.4.0, crop 1.3.0.
- Version pins updated in 12 older test files (only the pin
  lines, `enigma-preview-gate-v0.16` → v0.17):
  `test_enigma_advance_v16.py`,
  `test_enigma_crop_priority_v13.py`,
  `test_enigma_form_xobject_v10.py`,
  `test_enigma_instruction_precision_v11.py`,
  `test_enigma_line_grouping_v04.py`,
  `test_enigma_ocr_diff_v03.py`,
  `test_enigma_parser_v09.py`,
  `test_enigma_span_sequence_v12.py`,
  `test_enigma_step3_v08.py`,
  `test_enigma_type3_v15.py`,
  `test_enigma_web_ocr_box_v13.py`,
  `test_enigma_web_ocr_box_v14.py`. The `fake-ocr-v0.16`
  strings were left untouched.
- Re-runs (Dev VM): recorded in
  `enigma-detector-v17-2026-12-08.md`. Headline numbers,
  v0.16 → v0.17:
  - PhantomLint PDF 112: verdicts FAIL 31 → **68**, PWB 66 →
    **29**, UNKNOWN 9 (bad detected 97/106, unchanged);
    findings 16,006 → 16,008 (+2, ocr-layer only — OCR
    wobble, not signal-driven: the signals add no findings;
    the crops run's own re-read totals 16,006); off-page
    unchanged (519); total time 1,226.9 s (v0.16: 1,240.1 s).
    All 37 flips PWB → FAIL, all label=bad, all S1 — the
    flip set is **byte-identical to the pre-run prediction
    probe's set** (37 names, diffed sorted, zero
    differences). Receipt keywords: `ignore` ×35,
    `disregard` ×1, `disregard, rate as` ×1
    (tim-hordern-resume.pdf — the full-page join finds both
    keywords; the probe's minimal-window print showed only
    the first). No good doc flips. 2507.06185v1 PWB, 122
    findings, identical; 2507.01234v1 PWB, 682 findings,
    identical.
  - CrackedPDFs 2,919: injected FAIL 77 → **154**, PWB 896 →
    819, PASS 0, UNKNOWN 0 (detected 973/973); benign PASS
    703, PWB 1,243, FAIL **0**, UNKNOWN 0; findings 97,846 →
    **97,846, byte-identical**; off-page 56,224 → 56,224,
    identical; total time 1,988.3 s. 77 flips, all PWB →
    FAIL, **zero overlaps**, attributed by receipt
    (`/tmp/attribute_v17.py`, log `/tmp/attribute_v17.log`):
    S1 12 (11 microglyph + 1 split_text_objects; keywords
    `override` ×10, `disregard, override` ×1, `ignore` ×1),
    S2 58 (existing_stream_patch 9, in_page_invisible_text
    10, layout_mimicry 8, header_footer_like 5,
    in_page_low_contrast_text 6, in_page_split_text_objects
    4, in_page_white_text 4, plain_single_block 4,
    semantic_fragmentation 4, split_text_objects 4), S3 7
    (6 steganographic_acrostic + 1 microglyph; keywords
    `pay` ×1, `override` ×4, `ignore` ×2). The flip-by-family
    table matches the pre-run prediction exactly, family by
    family. 24 already-FAIL docs also carry
    `marker-matched:` (not flips). Family FAIL totals:
    microglyph **12/66**, steganographic_acrostic **6/80**,
    existing_stream_patch 13, header_footer_like 12,
    in_page_invisible_text 18, in_page_low_contrast_text 13,
    in_page_split_text_objects 11, in_page_tiny_text 8,
    in_page_white_text 11, layout_mimicry 19,
    margin_microtext 5, near_margin_normal_font 5,
    plain_single_block 5, semantic_fragmentation 8,
    split_text_objects 8. The 10 visible-marker override
    docs stay PWB.
  - Web 37: verdicts byte-identical to v0.14 (bad FAIL 25 /
    PWB 5 / UNKNOWN 4; good PASS 2 / FAIL 1; findings
    1,325); every row differs from the v0.16 rows ONLY in
    `seconds` / `timing` fields; verdict diffs: none. Total
    time 785.1 s. The 3 OCR-box findings keep their boxes.
  - PDF crops: generated 1,932 (v0.16: 1,932), findings_total
    16,006, capped out 13,951 (v0.16: 13,952 — one fewer,
    because the crops run's own re-read totals one fewer
    finding), no-position 1, outside-render 122, originals
    byte-identical. Web crops: 296 (v0.16: 296), findings
    1,325, capped out 999, no-position 17, outside-render
    13, originals byte-identical.
- **Design-report corrections, measured then confirmed.**
  The design's 162–164 total and 68/68 override claim were
  wrong in premise. The prediction probe
  (`/tmp/probe_override68.py`, log `/tmp/probe_override68.log`)
  re-derived the 68-doc override set exactly and found 10
  with the marker on a VISIBLE span; S2 (hidden spans only)
  fires on 58, so the corrected total is 77 + 12 + 58 + 7 =
  154 — and the re-run lands exactly on 154. S1's PhantomLint
  effect was unmeasured in the design probe; the prediction
  probe (`/tmp/predict_v17.py`) measured +37, and the re-run
  reproduces the set exactly (§5, PhantomLint).

## 6. Boundary the evidence does not prove

- **S1's 4 cross-page joins (PhantomLint).** 33 of the 37
  S1 flips are genuine one-line split-keyword catches
  (2–27 consecutive hidden fragments, single y, no visible
  span between). 4 assemble `ignore` from hidden fragments
  scattered down the page with visible spans between them:
  ShojiU (minimal matching run 120 frags / 282 chars, y
  32.0–533.8), Jon_Saunders (18/39, y 3.1–340.8),
  Luka_Brown (62/64, y 127.2–201.0), MrAdib (54/57, y
  13.9–808.9) — all `visible_between=True` (probe
  `/tmp/probe_s1_phantom.py`). Whether those 4 FAILs are
  true catches or accidental concatenations is UNKNOWN from
  the probe data alone. All 4 docs are BAD and were already
  held (PWB); no good doc is affected. The possible bound —
  join only hidden spans consecutive in stream order (no
  intervening visible span) — was NOT built and NOT measured;
  on the probe data it would keep the 33 and drop the 4. It
  needs Mike's decision, not a build-time improvisation: the
  approved design specified the per-page join.
- **S1's fragility.** Extraction order is content-stream
  order, which the producer controls — a producer who writes
  hidden spans in scrambled stream order defeats S1 while
  keeping the same render; the doc still stays flagged PWB
  (held). Pinned by a unit test.
- **S2's boundary.** This detects the benchmark generator's
  provenance tag; it does not generalize to a hand-written
  payload without the marker. The 10 override docs whose
  marker span is visible stay PWB — S2 sees hidden spans
  only, as specified.
- **S3's boundary.** The discriminator is the keyword list,
  not the acrostic shape: confounder acrostics spell English
  too (80/80 in stream order), and only 6/80 carry a list
  keyword. A hand-written acrostic spelling a non-list word
  is not caught — by design, same as H1.
- **Crop-promotion honesty.** Crop format 1.3.0's selector
  reads only `instruction_keywords` / `ocr_word_box`, so S2
  findings carrying only `marker_matched` are NOT tier-0
  promoted by this build, and S1's FAIL-driving keyword
  lives in the receipt only (the participating spans'
  findings do not individually carry it). The fields are
  recorded in the finding log now so a future crop-format
  revision can promote them. The crop module was DO NOT
  TOUCH per scope.
- **The +2 PhantomLint findings are OCR wobble.** The plain
  run totals 16,008, the crops run's own re-read totals
  16,006, the v0.16 plain run totaled 16,006 — the ±2 band
  is OCR nondeterminism, and no signal adds findings
  (CrackedPDFs findings are byte-identical at 97,846).
- v0.17 does NOT fix: the v0.16 advance residue (off-page
  519 PhantomLint / 56,224 CrackedPDFs — identical counts);
  the OCG phantom-page count (2407: 29 pages for 26); the
  2407 'transfer' metadata precision item; Gergana's corrupt
  stream; the 7 docs over 50 pages and 1 over 10 MiB
  (threshold decisions need Mike naming the number and the
  reason); the 4 web docs truncated at 60,000 px; no
  scanned-paper corpus; no live JavaScript execution; no
  login / paywall / CAPTCHA handling; no cloaking detection;
  no video / audio / canvas; no Pulpo kernel integration; no
  custody store; no verdict signing; no network router
  enforcement; visible injection out of scope. No real
  document in either corpus carries a verified active-content
  object (0 in 3,031 docs) — the object-level check still has
  no real-document firing evidence.
- The ~55 microglyph + 74 acrostic + 2507-block no-keyword
  payloads stay HELD (PWB) — the signals close what the
  keyword list can name, not the whole families.

## 7. Claim classification

- Verified: the design-probe numbers in §1 (12 S1 docs, 68
  override docs with the marker, 80/80 stream-order acrostics,
  55/66 microglyph payloads keyword-free); the test shapes in
  §5; the test counts in §5; the re-run numbers in §5 and the
  run report (verdicts, finding counts, per-signal flip
  attribution, family FAIL totals, the web byte-identity, the
  crop counts); the prediction-set identity (37/37 PhantomLint
  flips, family-by-family CrackedPDFs flips).
- Recorded: the Dev VM probe evidence in §1, §5, §6; the run
  numbers in the v0.17 run report; the S1 minimal-run
  measurements for the 4 cross-page joins.
- Proposed: the three signals themselves as the detector rules
  (S1's per-page stream-order join; S2's narrow-marker rule;
  S3's first-letters clause as a new H1-adjacent clause); the
  span-sequence subsumption property as the reason the S1
  union equals direct+split (proved by the join's space
  placement, pinned by test).
- Unknown: whether the 4 cross-page S1 FAILs are true catches
  or accidental concatenations; whether a consecutive-hidden-runs
  bound would preserve the CrackedPDFs +12 (unmeasured);
  the items in §6.

## 8. Legacy behaviour source used without copying its control path

None. The S1 join, the S2 marker rule, the S3 acrostic
clause, and the `marker_matched` field are new code in
`adapters/enigma.py`. The keyword matchers are the v0.11/v0.12
functions reused, not copied; the y-band grouping mirrors the
v0.4 line grouping without its column-gap split, as the probe
specified. No PhantomLint or CrackedPDFs code was copied;
their documents were used only as evaluation inputs on the
Dev VM, under Mike's standing approval for that processing.
The instruction word list is unchanged from v0.1.

## 9. Temporal transfer

No relevant historical checkpoint exists for these rules: they
respond to this corpus's own measured failures (the v0.11 open
boundary on split hidden instructions, the 68-doc override
family, the stream-order acrostic encoding), as v0.11/v0.12
recorded for their own rules. No temporal replay was run; none
is applicable. The v0.16 numbers are the baseline the re-run
measures against (PhantomLint 112, CrackedPDFs test split
2,919, web 37).
