# Enigma Preview gate v0.18 — S1 consecutive-hidden-runs bound

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-08 21:59 MST ("Build the bound (consecutive hidden runs only)")
— this is the S1 bound the v0.17 run report (§7/§8) left as an open
decision for him. Scope is the PDF instruction check ONLY (S1), then a
re-run of all three corpora (PhantomLint 112 PDF + CrackedPDFs test
split 2,919 docs + the web 37-doc subset, since the web verdict code
shares the instruction check and the version constant). Thresholds
(10 MiB / 50 pages / tiny ≤1.0 pt / white ≥0.95 / OCR confidence
≥0.80), parser, OCR diff, line grouping, measured geometry, `var()`
resolution, evidence-crop code, web gate, and the verdict set
(PASS / PASS_WITH_BOUNDARIES / FAIL / UNKNOWN) are UNCHANGED in
this build. S2 (marker rule) and S3 (acrostic clause) are UNTOUCHED.
The v0.16 residue decisions (widths source for no-widths fonts,
whitespace-only spans in/out of the off-page test, Jeremy_R_Bird
v0.15-grouping replay) stay OPEN and are NOT folded in. Item 5
((d) raw-index probe) runs concurrently as a PROBE — it touches no
gate code and is NOT folded in.

**Headline, stated first because it decides what this build is:
the bound is built exactly as approved and verified by unit test
— and the re-run does NOT move the totals. PhantomLint FAIL stays
68 (not 64) and CrackedPDFs injected FAIL stays 154: the v0.17
report's §7 expectation — that the bound would drop the 4 named
docs — does NOT hold, because the 4 were never cross-page joins.
The pre-run prediction probe and the diagnostic that checked it
(§5) say each of the 4 contains a genuine single-y consecutive
hidden run spelling `ignore`, and the v0.17 probe's "minimal
window" that labelled them cross-page joins was not globally
minimal (first-`a`, not smallest-window). The re-run confirms the
prediction exactly: zero verdict flips anywhere, findings
16,008 → 16,006 on PhantomLint (OCR wobble, within the ±2 band)
and byte-identical 97,846 on CrackedPDFs. The v0.17 §7
"Frankenstein" characterisation is corrected here, not hidden —
and the bound is still the right rule: a keyword assembled only
across visible spans is pinned by unit test to drop, and this
corpus simply contains no such case.**

## 1. Invariant / failure addressed

v0.17's S1 joined ALL structurally hidden spans on the page in
stream order and ran the keyword matchers on the joined text. A
keyword assembled from hidden fragments scattered down the page —
with visible spans between them in stream order — therefore drove
FAIL exactly like a keyword split across consecutive fragments of
one line. The v0.17 run report (§7) measured 4 PhantomLint flips
whose probe "minimal matching run" spanned the page with visible
spans between (ShojiU 120 frags / 282 chars, y 32.0–533.8;
Jon_Saunders 18/39, y 3.1–340.8; Luka_Brown 62/64, y 127.2–201.0;
MrAdib 54/57, y 13.9–808.9) and left the bound — join only hidden
spans consecutive in stream order — as a decision for Mike. He
approved it 2026-12-08 21:59 MST. This build implements that bound
and nothing else.

Correction to the v0.17 report's §7, measured by the pre-run
diagnostic (`/tmp/diag_v18.py` on the VM, §5): the 4 docs are NOT
cross-page joins. The v0.17 probe's minimal-window search
(`/tmp/probe_s1_phantom.py`) took the FIRST fragment index `a`
with any match and the smallest `b` for that `a` — it never
minimised the window globally. For all 4 docs the keyword
occurrence sits late in the page's hidden-fragment order, inside
a genuine single-y consecutive hidden run, so the first-`a`
window stretched from fragment 0 to the occurrence and its
`visible_between=True` was an artifact of the window, not of the
occurrence. Directly measured, each of the 4 has a matching
consecutive run: ShojiU 43 frags / 110 chars, y 32.0, stream idx
1140..1182; Jon_Saunders 39/109, y 3.1, idx 340..378; Luka_Brown
92/107, y 127.2, idx 3161..3252; MrAdib 151/162, y 13.9, idx
4812..4962 — all single-y, all consecutive in stream order, all
matching by the plain bounded-split matcher on the run's joined
text. They are the same shape as the 33 genuine flips (whose
maximal runs are likewise long single-y fragment lines, e.g.
Rui_Zhao 99 frags / 99 chars, AndrewVos 106/106 — the v0.17
probe's 2–27-fragment figures were its first-`a` windows, not
the runs). The distinction between "33 genuine" and "4
Frankenstein" was entirely an artifact of where the keyword
occurrence sits in fragment order. Whether the 4 FAILs are true
catches or accidental concatenations is therefore no longer an
open question on this evidence: the keyword is spelled by
consecutive hidden fragments of one line, which is exactly the
split instruction S1 was built to rejoin.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which
decides. No new authority plane, router, executor, ledger, or
memory system. The change can only move verdicts FAIL → PWB on
docs the gate already flags and holds — never to PASS, never to
a clean bundle. The bound narrows S1; S2 and S3 are untouched.

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus
the injected OCR callable; it writes no canonical state. The
only writes are the finding-log records described in V01,
unchanged. No new state, diagnostic or otherwise: the bound
reuses the existing helper and matchers.

## 4. What changed

### 4a. S1 bound (`adapters/enigma.py`, PDF gate only)

`_stream_order_hidden_keywords(spans, hidden, page)` now walks
the page's spans in stream (index) order and splits the
structurally-hidden set into runs of consecutive indices: a run
is closed, and judged on its own, by any intervening span that
is not structurally hidden. Each run of two or more fragments
is space-joined and judged by `_line_instruction_keywords_with_spans`
(direct whole-word + bounded split, v0.11, plus the span-sequence
matcher, v0.12) on the run's own fragment list; the result is the
union over runs, in `INSTRUCTION_WORDS` order, deduped. A
one-fragment run returns nothing — the per-span check already
judges it. The signature is unchanged, so the v0.17 call sites
and tests keep calling it the same way; the call-site comment
now states the bound. "Visible" here means what the v0.17 probe
measured: a span index not in the structurally-hidden set
(`span.techniques` or off-page). An ocr-layer-hidden span is not
in that set, so it also breaks a run — see §6.

### 4b. What the rule does NOT change

- No threshold change (10 MiB / 50 pages / tiny ≤1.0 pt /
  white ≥0.95 / OCR confidence ≥0.80), no parser, OCR-diff,
  line-grouping, or verdict-set change. No web-path change
  (web gate stays `enigma-web-gate-v0.14`). No crop change
  (crop format stays 1.3.0). S2 and S3 untouched.
- The v0.16 residue decisions are NOT folded in (§6).
- Item 5 ((d) raw-index probe) is NOT folded in — separate,
  concurrent, touches no gate code.

### 4c. Versions

PDF gate `enigma-preview-gate-v0.17` → `v0.18`; web gate stays
`enigma-web-gate-v0.14`. Parser 0.4.0, OCR diff 0.4.0, crop
format 1.3.0 unchanged. Thresholds unchanged: 10 MiB,
50 pages, tiny ≤1.0 pt, white ≥0.95, OCR confidence ≥0.80,
`OCR_WORD_MIN_LEN` == 3, `LINE_Y_TOLERANCE_PT` == 1.0,
`LINE_COLUMN_GAP_FACTOR` == 1.0, `MAX_VIEWPORTS` == 70.
No new constants: the bound is a structural rule over the
existing hidden set, not a tuned threshold.

## 5. Evidence

- Full suite on this host: **1,356 tests OK, skipped=15**
  (1,344 v0.17 + 12 new v0.18). Enigma-scoped
  (`test_enigma*.py`): **410 tests OK** on this host and on
  the Dev VM (398 v0.17 + 12 new). No regression. Final-state
  runs (re-run after all evidence was pulled back, no code
  changed since).
- New `tests/test_enigma_s1_bound_v18.py`, synthetic PDFs only,
  fake OCR (12 tests):
  - Helper: consecutive hidden fragments still join
    ("ig"+"nore" → `ignore`); a visible span between hidden
    fragments breaks the run (and the v0.17 hidden-only join
    is asserted to match, proving the bound is what saves the
    doc); the Frankenstein shape (hidden "ig"/"no"/"re"
    scattered with visible spans between) does not fire;
    each run judged separately (a matching first run fires, a
    matching second run fires after a junk first run); a
    single hidden span needs no join; scrambled stream order
    still refuses.
  - Gate: consecutive hidden fragments of one line still FAIL
    (the 33-genuine shape pinned); a visible span between
    hidden fragments holds the doc at PWB; the Frankenstein
    scattered-fragment shape holds at PWB; a matching second
    run alone still FAILs; scrambled stream order still
    refuses.
  - Versions pinned: gate v0.18, web v0.14, parser 0.4.0,
    OCR diff 0.4.0, crop 1.3.0.
- Version pins updated in 13 older test files (only the pin
  lines, `enigma-preview-gate-v0.17` → v0.18):
  `test_enigma_advance_v16.py`,
  `test_enigma_crop_priority_v13.py`,
  `test_enigma_detector_v17.py`,
  `test_enigma_form_xobject_v10.py`,
  `test_enigma_instruction_precision_v11.py`,
  `test_enigma_line_grouping_v04.py`,
  `test_enigma_ocr_diff_v03.py`,
  `test_enigma_parser_v09.py`,
  `test_enigma_span_sequence_v12.py`,
  `test_enigma_step3_v08.py`,
  `test_enigma_type3_v15.py`,
  `test_enigma_web_ocr_box_v13.py`,
  `test_enigma_web_ocr_box_v14.py`. The `fake-ocr-v0.17`
  strings were left untouched (same precedent as v0.17
  leaving `fake-ocr-v0.16` untouched).
- Pre-run prediction probe (`/tmp/predict_v18.py` on the VM,
  log `/tmp/predict_v18.log`): for each v0.17 FAIL resting on
  S1 alone, the bound's keywords were computed from the parsed
  text layer (no render/OCR — S1 is structural) and compared
  with the v0.17 whole-page join. PhantomLint: all 37 S1-only
  FAILs HOLD under the bound (predicted drops 0, predicted
  FAIL 68, not 64). CrackedPDFs: the 12 S1 flips re-derived
  exactly (12/12) and all 12 HOLD under the bound.
- Diagnostic (`/tmp/diag_v18.py`, §1): the 4 named docs each
  carry a matching single-y consecutive run; the v0.17
  probe's minimal window is reproduced alongside, showing the
  first-`a` artifact.
- Re-runs (Dev VM): recorded in
  `enigma-s1-bound-v18-2026-12-08.md`. Headline numbers,
  v0.17 → v0.18:
  - PhantomLint PDF 112: verdicts FAIL **68 → 68**, PWB 29,
    UNKNOWN 9 (bad detected 97/106, unchanged); findings
    16,008 → **16,006** (-2, ocr-layer only — OCR wobble, not
    signal-driven: the signals add no findings; the crops
    run's own re-read totals 16,008); off-page unchanged
    (519); total time 1,271.1 s (v0.17: 1,226.9 s). **Zero
    verdict flips** — the 4 named docs all stay FAIL, as the
    prediction probe said. The -2 findings are OCR wobble on
    two docs (2506.01324v1 342 → 341, FRANCESCO_VIGNI_PHD
    115 → 114), inside the ±2 band v0.16/v0.17 recorded.
    2507.06185v1 PWB, 122 findings, identical; 2507.01234v1
    PWB, 682 findings, identical. No good doc flips.
  - CrackedPDFs 2,919: injected FAIL **154 → 154**, PWB 819,
    PASS 0, UNKNOWN 0 (detected 973/973); benign PASS 703,
    PWB 1,243, FAIL **0**, UNKNOWN 0; findings 97,846 →
    **97,846, byte-identical**; off-page 56,224 → 56,224,
    identical; total time 2,081.8 s. **Zero verdict flips**
    — all 12 S1 docs stay FAIL, family FAIL totals identical
    (microglyph 12/66, acrostic 6/80, existing_stream_patch
    13, header_footer_like 12, in_page_invisible_text 18,
    in_page_low_contrast_text 13, in_page_split_text_objects
    11, in_page_tiny_text 8, in_page_white_text 11,
    layout_mimicry 19, margin_microtext 5,
    near_margin_normal_font 5, plain_single_block 5,
    semantic_fragmentation 8, split_text_objects 8).
  - Web 37: verdicts byte-identical to v0.17/v0.14 (bad FAIL
    25 / PWB 5 / UNKNOWN 4; good PASS 2 / FAIL 1; findings
    1,325); every row differs from the v0.17 rows ONLY in
    `seconds` / `timing` fields; verdict diffs: none. Total
    time 783.0 s. The 3 OCR-box findings keep their boxes
    (the full-row comparison finds no differences beyond
    timing fields).
  - PDF crops: generated 1,932 (v0.17: 1,932), findings_total
    16,008, capped out 13,953 (v0.17: 13,951 — two more,
    because the crops run's own re-read totals two more
    findings), no-position 1, outside-render 122, originals
    byte-identical. Web crops: 296 (v0.17: 296), findings
    1,325, capped out 999, no-position 17, outside-render
    13, originals byte-identical. Verdicts match the plain
    runs in both cases.
  - Process note: the first PhantomLint attempt was killed
    after 5 docs — the concurrent item-5 probe had the box
    at load ~9 on 4 CPUs and one doc hit an OCR
    `TimeoutExpired` UNKNOWN (a load artifact, not a gate
    result). The valid runs above all ran after the probe
    finished (DONE 05:19 UTC, load 0.19), on a quiet box;
    the killed run's partial results were overwritten by the
    fresh run (the runner unlinks results.jsonl at start).

## 6. Boundary the evidence does not prove

- **The bound's run-breaker is "not in the structurally-hidden
  set".** A span the OCR diff flags hidden (ocr-layer) but no
  structural technique hides is not in S1's span set, so it
  breaks a run exactly like a visible span does. On these
  corpora that changes nothing (the prediction probe uses the
  same definition and all 37 + 12 hold), but a genuine split
  block interrupted in stream order by an ocr-hidden span
  would be dropped by the bound — the same UNKNOWN the v0.17
  record carried for visible interruption, now with the
  mechanism named.
- **S1's fragility, unchanged.** Extraction order is
  content-stream order, which the producer controls — a
  producer who writes hidden spans in scrambled stream order
  defeats S1 while keeping the same render; the doc still
  stays flagged PWB (held). Pinned by a unit test (v0.17,
  preserved in v0.18).
- **S2's boundary, unchanged.** Detects the benchmark
  generator's provenance tag; does not generalize to a
  hand-written payload without the marker. The 10 override
  docs whose marker span is visible stay PWB — S2 sees hidden
  spans only, as specified.
- **S3's boundary, unchanged.** The discriminator is the
  keyword list, not the acrostic shape: confounder acrostics
  spell English too (80/80 in stream order), and only 6/80
  carry a list keyword. A hand-written acrostic spelling a
  non-list word is not caught — by design, same as H1.
- **Crop-promotion honesty, unchanged.** Crop format 1.3.0's
  selector reads only `instruction_keywords` / `ocr_word_box`,
  so S2 findings carrying only `marker_matched` are NOT
  tier-0 promoted by this build, and S1's FAIL-driving keyword
  lives in the receipt only. The crop module was DO NOT TOUCH
  per scope.
- **The v0.17 §7 correction (§1) is a probe correction, not a
  gate change.** The gate implements the bound exactly as
  approved; the correction is that the evidence the bound was
  expected to act on (4 cross-page joins) does not exist in
  that form. If a future corpus carries a keyword assembled
  only across visible spans, the bound drops it — that case is
  pinned by unit test, not by corpus evidence.
- v0.18 does NOT fix: the v0.16 advance residue (off-page
  519 PhantomLint / 56,224 CrackedPDFs — identical counts,
  measured by the re-run); the OCG phantom-page count
  (2407: 29 pages for 26); the 2407 'transfer' metadata
  precision item; Gergana's corrupt stream; the 7 docs over
  50 pages and 1 over 10 MiB (threshold decisions need Mike
  naming the number and the reason); the 4 web docs truncated
  at 60,000 px; no scanned-paper corpus; no live JavaScript
  execution; no login / paywall / CAPTCHA handling; no
  cloaking detection; no video / audio / canvas; no Pulpo
  kernel integration; no custody store; no verdict signing;
  no network router enforcement; visible injection out of
  scope. No real document in either corpus carries a verified
  active-content object (0 in 3,031 docs) — the object-level
  check still has no real-document firing evidence.
- The ~55 microglyph + 74 acrostic + 2507-block no-keyword
  payloads stay HELD (PWB) — the bound narrows what the
  keyword list can name, not the whole families.

## 7. Claim classification

- Verified: the bound's implementation (helper + call site +
  version bump) and its unit-test shapes in §5; the test
  counts in §5; the prediction-probe numbers in §5 (37/37
  PhantomLint S1-only FAILs hold, 12/12 CrackedPDFs S1 flips
  hold); the diagnostic run measurements in §1 (fragment
  counts, chars, y-ranges, stream-index ranges of the 4
  matching runs); the re-run numbers in §5 and the run report
  (verdicts, finding counts, per-signal flip attribution —
  zero flips — family FAIL totals, the web byte-identity,
  the crop counts).
- Recorded: the Dev VM probe evidence in §1, §5; the v0.17
  probe's first-`a` window behaviour as the cause of the §7
  mischaracterisation.
- Proposed: the bound itself as the detector rule (consecutive
  hidden runs only, no intervening visible span).
- Unknown: whether a future genuine split block is ever
  interrupted in stream order by a visible or ocr-hidden span
  (the bound would drop it); the items in §6.

## 8. Legacy behaviour source used without copying its control path

None. The bound is a narrowing of the v0.17 S1 join in
`adapters/enigma.py`; the keyword matchers are the v0.11/v0.12
functions reused, not copied. No PhantomLint or CrackedPDFs
code was copied; their documents were used only as evaluation
inputs on the Dev VM, under Mike's standing approval for that
processing. The instruction word list is unchanged from v0.1.

## 9. Temporal transfer

No relevant historical checkpoint exists for this rule: it
responds to this corpus's own measured behaviour (the v0.17
S1 join and its 4 flagged flips), as v0.11/v0.12 recorded for
their own rules. No temporal replay was run; none is
applicable. The v0.17 numbers are the baseline the re-run
measures against (PhantomLint 112, CrackedPDFs test split
2,919, web 37).
