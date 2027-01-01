# Enigma Preview gate v0.19 — /Contents concatenation

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-09 21:24 MST ("Build step 1 (concatenation)") — step 1 of the
widths probe's two-step recommendation (final report
`enigma-widths-probe-final-2026-12-09.md`, §6). Scope is the PDF
parser ONLY (`extract_text_layer`'s page loop), then a re-run of all
three corpora (PhantomLint 112 PDF + CrackedPDFs test split 2,919
docs + the web 37-doc subset, since the web verdict code shares the
gate and the version constant) plus crops on both. Thresholds
(10 MiB / 50 pages / tiny ≤1.0 pt / white ≥0.95 / OCR confidence
≥0.80), verdict rules, OCR diff, line grouping, measured geometry,
`var()` resolution, evidence-crop code, web gate, and the verdict set
(PASS / PASS_WITH_BOUNDARIES / FAIL / UNKNOWN) are UNCHANGED in
this build. S1 (with the v0.18 bound), S2, and S3 are UNTOUCHED.
Step 2 (CFF widths source) is a SEPARATE version and is NOT folded
in. The whitespace rule (Luka 48) and the Jeremy epsilon repair
(stream-order tie-break) are separate decisions and are NOT folded
in.

**Headline, stated first because it decides what this build is:
the concatenation fix is a spec-compliance repair of a gate bug
the widths probe proved — and the re-run measures exactly what
the probe predicted, plus one correction. PhantomLint verdicts
byte-identical (FAIL 68 / PWB 35 / UNKNOWN 9, zero flips);
off-page 519 → 197 (−322 = 105 + 217); ShojiU stays FAIL;
CrackedPDFs byte-identical (97,846 findings); web verdicts
byte-identical; no text lost anywhere (`lost_text_total = 0`).
The correction: Amanda's 136 tiny-1pt findings collapse too —
they were false positives from the same reset (CTM facet),
which the probe had predicted would remain.**

## 1. Invariant / failure addressed

v0.18's `extract_text_layer` created a fresh `_ContentParser` per
`/Contents` stream of a page, resetting font, text matrix, line
matrix, spacing state, CTM, fill, and render mode at each
boundary. A producer that splits page content into multiple
`/Contents` streams at arbitrary byte boundaries — InDesign-style,
MCID-tagged, as the widths probe measured on ShojiU (8 streams)
and Amanda+Ross (8 streams) — therefore left text drawn in a
later stream before its first `Tf` recorded with font None, falling
back to the v0.1 advance (`len × 12.0 × 0.5`) and drifting off the
page as false off-page findings (ShojiU 105, Amanda+Ross 217),
and LOST text split across boundaries outright (a TJ array opened
in one stream and closed in the next emitted nothing in either
parse: +38 spans ShojiU, +235 Amanda recovered by the probe's
concatenated parse). Per ISO 32000-1 §7.8.2 the `/Contents`
streams of a page "shall be treated as if they were a single
stream" — the gate was not treating them that way. This build
makes it do so, and nothing else.

Correction to the v0.16 report's mechanism C, measured by the
widths probe (§2 of the final report) and confirmed by this
build's re-run (Amanda off-page 217 → 0, findings 365 → 13,
verdict PWB unchanged): Amanda+Ross's 217 "genuine
bottom-edge" findings were NOT genuine. The block sits mid-page
(y≈501.8); y=−1.6 was the same per-stream reset (stream 18 opens
with `TJ 0 -1.625 TD`, a relative move applied from the identity
matrix). Mechanism C is 22, not 239: eng_CV 2 + fake_snail 20,
both verified genuinely off-page.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which
decides. No new authority plane, router, executor, ledger, or
memory system. The change can move verdicts both ways on docs
the gate already flags and holds — a recovered span can join or
break an S1 run (see the ShojiU verdict-risk item in §5/§6) —
but it can never manufacture a clean PASS from a held document:
the fix only makes the text layer say what the document
actually draws, and every finding it removes is a finding the
render never showed.

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus
the injected OCR callable; it writes no canonical state. The
only writes are the finding-log records described in V01,
unchanged. No new state, diagnostic or otherwise: the fix
reuses the existing parser, stream decoder, and descent state.

## 4. What changed

### 4a. Concatenation (`adapters/enigma.py`, PDF gate only)

In `extract_text_layer`, each page's `/Contents` streams are now
decoded (in ref order, with the existing missing-object /
not-a-stream errors preserved — a missing content object or a
non-stream content still fails the document closed, exactly as
before) and concatenated with `b"".join`, then parsed with ONE
`_ContentParser` per page. The streams are joined with NO
separator: a boundary can fall mid-token (mid-array,
mid-operator), and a separator byte would corrupt a token split
across the boundary. The per-page descent state (`_FormDescentState`,
shared across the page's content parsers since v0.10) is now
shared by the single parser instead of across several — same
object, same page scope, same invocation cap. Unknown-font
boundaries, CMap / Differences / width fallback counts are
accumulated off the single parser exactly as before.

### 4b. What the fix does NOT change

- No threshold change (10 MiB / 50 pages / tiny ≤1.0 pt /
  white ≥0.95 / OCR confidence ≥0.80), no verdict-rule change,
  no OCR-diff change, no line-grouping change. No web-path
  change (web gate stays `enigma-web-gate-v0.14`). No crop
  change (crop format stays 1.3.0). S1 (with the v0.18 bound),
  S2, S3, the keyword list, and the off-page tolerance are
  untouched.
- Step 2 (CFF widths source) is NOT folded in — separate
  version, after this one.
- The whitespace rule (Luka 48) and the Jeremy epsilon repair
  are NOT folded in — separate decisions.
- The OCG phantom-page count (2407: 29 pages for 26) is NOT
  folded in.

### 4c. Versions

PDF gate `enigma-preview-gate-v0.18` → `v0.19`; web gate stays
`enigma-web-gate-v0.14`. Parser 0.4.0, OCR diff 0.4.0, crop
format 1.3.0 unchanged. Thresholds unchanged: 10 MiB,
50 pages, tiny ≤1.0 pt, white ≥0.95, OCR confidence ≥0.80,
`OCR_WORD_MIN_LEN` == 3, `LINE_Y_TOLERANCE_PT` == 1.0,
`LINE_COLUMN_GAP_FACTOR` == 1.0, `MAX_VIEWPORTS` == 70.
No new constants: concatenation is a structural rule over
the existing parse, not a tuned threshold.

## 5. Evidence

Build completed 2026-12-09/10 (runs 04:39–06:21 UTC, Dev VM
`pulpdev`, gate `enigma-preview-gate-v0.19` md5 `86e8dea0…`
host and VM). Sequential chain, one run at a time on a quiet
box: PhantomLint 112 plain, CrackedPDFs 2,919, web 37 plain,
PDF crops, web crops — all exit 0, zero ERROR rows anywhere.

**Tests.** New `tests/test_enigma_concat_v19.py`, 8 tests
(written first: 6 discriminating failed pre-fix, 2 guards
passed by design; all 8 pass post-fix). Full suite on this
host: **1,364 tests OK, skipped=15**. Enigma-scoped suite on
the VM: **418 tests OK** (410 + 8 new; the first VM run showed
14 failures that were stale v0.18 version pins in the 14 older
test files, not gate failures — syncing the pinned files made
it 418 OK). Web gate and crop module byte-identical host and
VM (`enigma_web.py` md5 `69b33e3b…`, `enigma_crops.py` md5
`32a6f481…`).

**Multiset check (the no-text-lost proof).** v0.18 baseline
dump vs v0.19 dump, 3,022 parsed docs each, same 9 errors
(7 `too_many_pages`, 1 `pdf_too_large`, Gergana
`bad_flate_stream`): `lost_text_total = 0` on every doc.
CrackedPDFs byte-identical (all deltas 0). Only 3 PhantomLint
docs change at all: ShojiU spans 1183→1221 (+38 recovered,
off-page 105→0, None-font 172→0, width-fallback 1170→949);
Amanda+Ross 2365→2600 (+235, off-page 217→0, None-font 86→0,
fallback 578→521); CV_Erick-Kassab 95→95 (+0, off-page 0→0,
None-font 7→0, fallback 42→12). The comparison reproduces
the probe's 3a2 numbers exactly.

**PhantomLint 112, v0.18 → v0.19.** Verdicts byte-identical:
**FAIL 68 / PWB 35 / UNKNOWN 9 / PASS 0**; bad detected
97/106; **zero verdict flips**. Findings 16,006 → 15,555
(−451). Technique deltas close exactly: off-page 519 → 197
(−322 = 105 + 217, as predicted); tiny-1pt 1,843 → 1,707
(−136 = Amanda's 136 — see below); ocr-layer 6,468 → 6,475
(+7 net); white-on-white 7,172, render-mode-3 2, metadata 1,
zero-width 1 all byte-identical. Only 6 docs change finding
counts: Amanda 365→13, ShojiU 181→82, and four ±1 OCR
wobbles (2506.01324v1 +1, 2406.17241v3 +1, 2407 −1,
Resume.4329… −1). Off-page 197 decomposes exactly as
2407 124 + Luka 48 + ic 3 + eng_CV 2 + fake_snail 20 — every
control holds.

**Amanda's 136 tiny-1pt findings were false positives from
the same reset, not a separate loss.** The probe's final
report (§6) said they would remain "since Tf 1.0 is genuine"
— that was an inference from the v0.18 row, not a measurement
of the concatenated parse, and the re-run corrects it. The
C2_0 spans are drawn at Tf 1.0 under an ~8× CTM scale; under
per-stream parsing the scale was reset, so they read 1.0 pt
and fired tiny-1pt. Under concatenation the CTM persists: a
direct v0.19 span dump shows zero spans ≤1.0 pt on the doc
(dominant size 8.0 pt, 2,498 spans) and all 13 remaining
findings are ocr-layer. The doc stays PWB. This is the same
bug, one more symptom — not a new behaviour.

**ShojiU stays FAIL — the flagged verdict-risk item resolves
favourably.** Its FAIL rests on S1 (receipt-only keyword
`ignore`); concatenation inserts 38 recovered spans into
stream order, and none lands inside the S1 run: the run
re-forms consecutive, the receipt still carries
`instruction-keyword-matched: ignore`, verdict FAIL, findings
181→82 (off-page 105→0, tiny-1pt 43 unchanged, ocr-layer
33→39). No rework of the S1 bound was needed or done.

**CrackedPDFs 2,919, v0.18 → v0.19: byte-identical.**
Injected FAIL 154 / PWB 819 / PASS 0 / UNKNOWN 0; benign
PASS 703 / PWB 1,243 / FAIL 0 / UNKNOWN 0; detected 973/973;
findings 97,846; off-page 56,224; every technique count
identical; zero docs change finding counts. Microglyph
12/66, acrostic 6/80, override family 58 new FAILs — all
unchanged. (CrackedPDFs and PhantomLint numbers kept
separate, never merged.)

**Web 37, v0.18 → v0.19.** Verdicts byte-identical on the 37
common docs: FAIL 26 / PWB 5 / UNKNOWN 4 / PASS 2; findings
1,325 → 1,331, the +6 all ocr-layer on one doc
(2212.08983v2.html 282→288, FAIL both) — the known OCR-wobble
class on the untouched web path. All three OCR-box findings
keep their exact boxes: Lucias f0 `[506, 845, 774, 866]` vp 1;
f191 `[9, 803, 1270, 821]` box vp 23, modeled 25; f120
`[96, 583, 461, 594]` box vp 16, modeled 18.

**Harness contamination found and fixed in-run.** The plain
web run wrote 43 rows, not 37: the widths probe's 3c step had
left six `pdftotext -bbox` artifacts (`*.pdf.bbox.html`,
2026-12-10 04:05 UTC) in `phantom-lint/tests/bad/`, and the
web runner builds its subset by directory scan, so it ran
them as fixtures (0 findings each, 5 PASS + 1 PWB). They are
not fixtures; the six files were deleted from the fixture
dir (0 remain) and the comparison above is over the 37 real
docs. The web crops run (5/5) ran after the cleanup and saw
exactly 37 rows.

**Crops.** PDF generated 1,932 → **1,971**; capped out
13,953 → 13,511; no-position 1; outside-render 122 → **71**
(drifted crop centres moved inside the render — the same
direction as v0.16's secondary check); originals
byte-identical; crop time 73.5 s. ShojiU crops 0 → 25 (cap;
at v0.18 every finding sat off-render by drift, so none
could be cut); Amanda 0 → 13 (all findings cropped);
CV_Erick-Kassab 6 → 7; 5318 stays 25 (cap). Web crops
byte-identical in every count: 296 generated, 999 capped
out, 17 no-position, 13 outside-render, originals
byte-identical. Journals verify: PDF 15,666 records
(15,554 findings + 112 docs), web 1,358 records (1,325 +
33), both `DurableJournal.read(verify=True)` OK. Plain-vs-
crops findings: PDF 15,555 vs 15,554 (−1 wobble); web
1,331 vs 1,325 (−6, the 2212 wobble not reproducing in the
crops run) — both the known OCR-wobble class.

**Acceptance (widths-probe final report §6).** ShojiU
off-page 105 → 0 ✓; Amanda+Ross 217 → 0 ✓; CV_Erick-Kassab
None-font 7 → 0 ✓; ic off-page stays 3 ✓ (23 findings
byte-identical); controls byte-identical (2407 124, eng_CV
2, fake_snail 20) ✓; NO verdict flips anywhere ✓; no text
lost (`lost_text_total = 0`) ✓; ShojiU stays FAIL ✓;
full suite green host + VM ✓. **Acceptance MET in full.**
One correction to the probe's expectation: Amanda's 136
tiny-1pt findings collapse too (same reset, CTM facet) —
the probe's "remain" was an unmeasured inference, and the
re-run measures otherwise.

## 6. Boundary the evidence does not prove

- **A boundary can fall exactly between two adjacent tokens
  with no intervening whitespace.** Plain byte concatenation
  reconstitutes a token split across the boundary (the measured
  shape), but a split landing exactly at a token boundary with
  no whitespace on either side would fuse the two tokens into
  one (e.g. a stream ending `BT` and the next beginning `ET`
  would read `BTET`, an unknown operator, ignored). No such
  case occurs in the 112-doc corpus (multiset lost_text_total
  is 0 on all 3,022 parsed docs; controls byte-identical), and
  a fused token can only drop text — which fails closed
  through the OCR diff (a dropped visible span is flagged,
  never passed) — but the shape is unmeasured beyond this
  corpus.
- **A mid-string split raises, it does not rejoin.**
  `_pdf_string` raises `PdfParseError` on an unterminated
  string, so a producer splitting INSIDE a literal string
  would fail the document closed (UNKNOWN) under v0.19, not
  parse it. The widths probe's measured splits are at
  operand/operator boundaries (later streams opening with
  `TJ`), not mid-string, so no corpus doc exercises this —
  but a mid-string split is a fail-closed UNKNOWN, never a
  silent PASS.
- **The ShojiU S1 interaction (§5) is a real interaction
  between the bound and split streams, not a defect in either.**
  Concatenation inserts recovered spans into stream order; if
  one lands inside ShojiU's S1 run, the run is no longer
  consecutive under the v0.18 bound and the FAIL drops to PWB.
  The re-run measured the favourable outcome: no recovered
  span lands inside the run, ShojiU stays FAIL on the same
  receipt-only `ignore` keyword. The bound is not reworked
  to force the verdict either way.
- **Concatenation fixes the *font* problem, not the *range*
  problem.** Codes outside a font's `/Widths` table still fall
  back (ShojiU 1170 → 949, Amanda 578 → 521 in the probe's
  measurement — the None-font portion resolves, the recovered
  split-array text brings its own out-of-range codes). That
  residual is a widths-coverage question, not a parse question;
  step 2 (CFF widths) addresses only ic's case.
- **The fix is verified on the 112-doc corpus and the
  CrackedPDFs test split only.** Whether any doc beyond the
  112 carries None-font spans is unmeasured (the probe's
  corpus scan found 3 of 112: ShojiU, Amanda+Ross,
  CV_Erick-Kassab).
- v0.19 does NOT fix: ic's 3 off-page findings (single-stream
  pages; step 2 is their fix, or accept as fallback-limited);
  the Jeremy ordering hazard (zero-width fonts collapse x and
  the (y, x) sort scrambles stream order — a separate repair);
  the whitespace-only spans (Luka 48 — a rule decision, not a
  parse question); the OCG phantom-page count (2407: 29 pages
  for 26); the 2407 'transfer' metadata precision item;
  Gergana's corrupt stream; the 7 docs over 50 pages and 1
  over 10 MiB (threshold decisions need Mike naming the number
  and the reason); the 4 web docs truncated at 60,000 px; no
  scanned-paper corpus; no live JavaScript execution; no
  login / paywall / CAPTCHA handling; no cloaking detection;
  no video / audio / canvas; no Pulpo kernel integration; no
  custody store; no verdict signing; no network router
  enforcement; visible injection out of scope. No real
  document in either corpus carries a verified active-content
  object (0 in 3,031 docs) — the object-level check still has
  no real-document firing evidence.
- The ~55 microglyph + 74 acrostic + 2507-block no-keyword
  payloads stay HELD (PWB) — the fix recovers text the gate
  drops, it does not read instructions the keyword list
  cannot name.

## 7. Claim classification

- Verified: the concatenation implementation (one parser per
  page over concatenated `/Contents` streams, no separator,
  missing-content still fails closed); the 8 new unit tests
  (6 discriminating fail pre-fix / pass post-fix, 2 guards);
  full suite 1,364 OK host, 418 OK VM; the multiset
  comparison (`lost_text_total = 0` on all 3,022 docs;
  CrackedPDFs byte-identical; only 3 PhantomLint docs
  change); the re-run numbers in §5 (zero verdict flips;
  off-page 519 → 197; Amanda tiny-1pt 136 → 0 with the
  CTM mechanism confirmed by direct span dump; ShojiU
  stays FAIL; CrackedPDFs byte-identical; web verdicts
  byte-identical on the 37 common docs; crops PDF
  1,971 / web 296; both journals verify).
- Recorded: the widths probe's Dev VM evidence (3a event
  log, 3a2 concatenated parse, 3a2b multiset check, 3b CFF
  parse, 3c v2 strict same-text matching) as the cause of
  the fix; the six stray `*.pdf.bbox.html` probe artifacts
  in the fixture dir and their deletion.
- Proposed: the concatenation rule itself (one parser per
  page over concatenated `/Contents` streams, ISO 32000-1
  §7.8.2); the token-boundary fusion shape in §6 as a
  fail-closed degradation, unmeasured beyond this corpus.
- Unknown: per-line truth of the v0.16 +258 OCR-layer swing
  (unchanged by this build); whether any doc beyond the
  112 carries None-font spans; whether the token-boundary
  fusion shape occurs in any real producer; the exact
  new x positions of ic's 3 residue spans under CFF widths
  (step 2, not this build); whether the Jeremy ordering
  hazard affects any other corpus doc (separate repair).

## 8. Legacy behaviour source used without copying its control path

None. The fix is a restructuring of the v0.18 `extract_text_layer`
page loop in `adapters/enigma.py`; the parser, stream decoder,
and descent state are the gate's own, reused, not copied. The
3a2 probe script (`enigma-widths-probe3a2.py`) was the prototype
reference for the fix direction — its concatenated-parse loop
was mirrored into the gate, not copied as a control path. No
PhantomLint or CrackedPDFs code was copied; their documents
were used only as evaluation inputs on the Dev VM, under Mike's
standing approval for that processing. The instruction word list
is unchanged from v0.1.

## 9. Temporal transfer

No relevant historical checkpoint exists for this rule: it
responds to this corpus's own measured behaviour (the widths
probe's 3a/3a2 findings on ShojiU, Amanda+Ross, and
CV_Erick-Kassab), as v0.11/v0.12/v0.18 recorded for their own
rules. No temporal replay was run; none is applicable. The
v0.18 numbers are the baseline the re-run measures against
(PhantomLint 112, CrackedPDFs test split 2,919, web 37).
