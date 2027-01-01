# Enigma Preview gate v0.16 — real-width text advance

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-08 15:12 MST ("Yes, build the v0.16 real-width advance fix") —
this is the fix the item-2 probe of the ordered run recommended (the
ordered run itself was approved 2026-12-08 12:06 MST: "Lets do this
lets do all on the list in the order you think they should go").
Scope is the PDF text-advance model ONLY, then a re-run of all three
corpora (PhantomLint 112 PDF + CrackedPDFs test split 2,919 docs +
the web 37-doc subset, since the web verdict code shares the
instruction check and the version constant). Thresholds (10 MiB /
50 pages), verdict rules, OCR diff (except the line-grouping column
split, which now measures the real span end instead of the v0.1
estimate — §4d), measured geometry, `var()` resolution, evidence-crop
code, and the verdict set (PASS / PASS_WITH_BOUNDARIES / FAIL /
UNKNOWN) are UNCHANGED in this build. `OFF_PAGE_TOLERANCE_PT`
stays 0.5 pt. The H1/H2 rule stays as is — this build fixes where
the gate thinks text IS, not when a match drives FAIL.

**Headline, stated first because it decides what this build is:
the re-run does NOT meet the acceptance the probe set. Mechanism-A
off-page findings collapse 667 → 156, not ~0. The residue is
measured and named per doc in §5 — a no-widths fallback class
(ShojiU, 105), a whitespace-tail class (Luka, 48), and a
fallback-plus-narrow-page class (ic, 3) — and the build is
reported as a partial fix, not shipped as the collapse. §6
records what the next step has to answer.**

## 1. Invariant / failure addressed

The gate advanced the text matrix by `len(text) × font_size × 0.5`
per emitted span (6.0 pt/char at 12 pt) and ignored TJ kerning
numbers and real glyph widths. The item-2 probe (2026-12-08,
`enigma-2507-offpage-probe-2026-12-08.md`) proved the mechanism:
real advance on the probed line is 4.68 pt/char (Times AvgWidth
401 → 4.81 pt/char), the error accumulates ~1.3 pt/char inside
each long TJ array and resets at each Tm, so only line tails cross
the 612.5 flag line — and simulating the gate's own model on the
raw streams reproduces 68/68 findings on 2507.06185v1 exactly.
Blast radius measured by the probe: 1,033 off-page findings on
23 docs — A. advance drift 667 / 19 docs (false positives);
B. 2407.16803v3, 124 (genuine figure labels outside a Form's
/BBox); C. 242 genuine (Amanda+Ross 220 bottom-edge block,
eng_CV 2 page numbers below the page, fake_snail 20 synthetic
true positive). The acceptance was A 667 → ~0 with B and C
byte-identical. §5 measures what actually happened.

Probe facts that shaped the design (Dev VM, 2026-12-08, pre-build
probe `/tmp/probe_widths_v16.py`, log `/tmp/probe_widths_v16.log`
on the VM — this probe decided the Tc/Tw question the task left
open):

- Tc: 574 total, **522 non-zero, across 18 docs** (GeorgexWang
  191, Amanda 43, Daniel_Mascali 36, EricWeger 36,
  2507.06185v1 22, others). Tc IS used non-zero — it must be
  applied, not recorded as a boundary.
- Tw: 114 total, **59 non-zero, across 5 docs**. Applied
  (space only).
- Tz: 0 total, never used in the corpus. Applied anyway (the
  formula requires it); its re-run validation is synthetic
  only (§5).
- TJ: 188,960 total, **70,391 with numbers**. Applied.
- `'` and `"` operators: 0 in the corpus. Handled anyway (§4a).
- Fonts: **7,911 total, 7,791 with widths, 120 without, 52
  docs** (per-page counting inflates the totals; the point
  stands — ~98.5% of fonts carry widths; a minority need the
  fallback, recorded as a boundary). 2507.06185v1 has 7 fonts
  without widths out of 22; its body font (Times) HAS widths.
- 1 stream parse error (Gergana's corrupt stream — expected).
- The first probe run died on the ~5-minute SSH limit (Broken
  pipe, exit 255, no output — Python buffers stdout when
  piped); re-run with `nohup python3 -u` writing to a log file
  worked.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which
decides. No new authority plane, router, executor, ledger, or
memory system. The rule change can only move span positions —
and through them, which spans are structurally flagged and how
lines group for the OCR diff — never a verdict directly: every
verdict still comes from the unchanged H1/H2 rule and the
unchanged OCR diff on the re-measured geometry. A font with
widths that lie is bounded the same way a lying /ToUnicode or
Differences name is (§4c).

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus
the injected OCR callable; it writes no canonical state. The
only writes are the finding-log records described in V01,
unchanged. New state is diagnostic only: `TextSpan.end_x`
(the span's user-space end, computed at emit) and the
`width_fallback_codes` count on `ParsedPdf`, surfaced as one
boundary string, in the same shape as the v0.9
`cmap_fallback_codes` and v0.15 `differences_fallback_codes`
fields.

## 4. What changed

### 4a. The advance model (`adapters/enigma.py`, PDF gate only)

1. **Width resolution.** `_FontInfo` gains `widths:
   dict[int, float] | None` and `default_width: float | None`.
   `_attach_widths` resolves them when a font is set (Tf) and is
   wired into all four non-undecodable creation sites in
   `_font_infos_for_resources` (tounicode-empty standard, cmap,
   differences, final standard):
   - Simple fonts: `/Widths` indexed by `/FirstChar`, inline or
     indirect (`_resolve_number_array`).
   - Composite (Type0) fonts: the first `/DescendantFonts`
     entry's `/W` array (`_parse_cid_widths`, both the
     `c [w1 w2 ...]` and `lo hi w` forms; a range wider than
     10,000 CIDs is skipped, not expanded — the same precedent
     as CMap ranges), with `/DW` as the default for codes `/W`
     does not list.
   - A font with no usable widths keeps `widths` None.
   `_FontInfo` is frozen, so `_attach_widths` returns a new
   instance (`dataclasses.replace`) instead of mutating —
   the first version of this build assigned in place and the
   tests caught it (`FrozenInstanceError`, §5).
2. **Advance.** `_text_advance` implements ISO 32000-1 §9.4.4:
   per glyph, `((width/1000 × font size) + Tc + (Tw if code 32))
   × (Tz/100)`. `_emit` advances by that sum instead of
   `len(text) × font_size × 0.5`, and stores the span end as
   `end_x` on the `TextSpan`. The TJ branch iterates operands
   in order: strings → `_emit`, numbers → text-matrix shift of
   `−number/1000 × font size` (Tz-scaled). New `Tc`/`Tw`/`Tz`
   operators track spacing state; `q`/`Q` save and restore it;
   `_invoke_form` copies it to the child parser. The `"`
   handler sets word/char spacing from its operands (aw, ac)
   before `T*` + `Tj`, as the spec requires. Tw applies only
   when the raw code == 32 (the spec-literal reading,
   documented as such in the code).
3. **Fallback.** A code with no width entry falls back to 500
   (0.5 em, the old model for that glyph) — or to the CID
   font's `/DW` — and counts once in `width_fallback_codes`.
   A `/DW` default is a usable width, NOT a fallback: the
   first version of this build counted it, and a test caught
   it (§5). A string whose font has no usable widths at all,
   whose font is unknown, or whose raw bytes are a BOM-marked
   UTF-16BE string advances by the whole-string v0.1
   approximation (`len(text) × font size × 0.5`, spacing not
   applied — it IS the old model) and counts every code.
   `extract_text_layer` accumulates the count from page
   parsers and appends one boundary:
   `advance-width-fallback: N code(s) used 0.5x font-size
   advance (no usable glyph widths)`.
   `_codes_for_advance` mirrors `_map_codes_via_cmap`
   consumption (longest-first per codespace lengths, same
   mapping-membership test, same longest-bytes fallback);
   simple fonts are 1 byte per code; BOM raw returns None.
4. **Line grouping.** `_spans_to_lines` (v0.4) measures the
   column gap from the previous span's `end_x` when present,
   else the v0.1 estimate (`x + len(text) × font size × 0.5`).
   Web spans are built directly with `end_x` None, so the web
   path is unchanged — pinned by the v0.16 web re-run (§5).
   This is the one deliberate second-order effect: real span
   ends change which spans share a line, which changes OCR
   claiming and the H2 keyword line (§5, §6).

### 4b. The Tc/Tw decision, with reason

Applied, not recorded as a boundary. The task left the choice
to the build; the pre-build probe (§1) measured Tc non-zero
522 times across 18 docs and Tw non-zero 59 times across 5
docs, so ignoring them would have left a second drift term in
place on exactly the docs the fix is for (2507.06185v1 alone
has 22 non-zero Tc ops). Tz is never used in the corpus but
is applied because the §9.4.4 formula requires it and the
cost is one multiplication; its validation is synthetic-only
(§5). `'`/`"` never occur in the corpus but are handled for
the same reason.

### 4c. Adversarial analysis — why the widths can be trusted this far

Glyph widths are untrusted input: a hostile font can declare
widths that do not match its drawn glyphs. The analysis states
what bounds the lie:

- The render-vs-OCR diff is the bound, exactly as for the
  v0.15 Differences rule. A font whose widths lie moves spans
  to wrong x positions; the decoded lines then disagree with
  the render (wrong grouping, wrong claiming) and produce
  OCR-layer findings — the doc is PWB (held), never a clean
  PASS. The worst case is a FAIL degrading to PWB, never a
  PASS. Pinned by a test (§5): decoded text absent from the
  render is flagged, verdict PWB — the same lie bound the
  v0.15 record states for glyph names.
- The fallback is fail-closed in the other direction: a font
  with no widths keeps the v0.1 model and is RECORDED
  (boundary + count), not silently approximated. The residue
  in §5 shows the cost of that honesty — ShojiU's 105
  off-page findings survive because its font carries no
  widths, and the gate says so on the receipt instead of
  guessing.
- A lying width can also move a span ONTO the page that the
  old model flagged off-page, or move a genuinely-hidden span
  into the visible set. The first is the fix working as
  designed (the span was never hidden; only the measurement
  was wrong). The second is bounded by the diff: a span whose
  words the render does not show is still flagged ocr-layer
  and excluded from the clean bundle either way.
- The fix strictly improves over v0.15 where widths exist:
  every span position is now a measured quantity from the
  font's own table, and every position the gate cannot
  measure is counted and named. Where widths do not exist,
  v0.16 == v0.15 by construction.

### 4d. What the rule does NOT change

- No verdict-rule change, no threshold change
  (10 MiB / 50 pages), no `OFF_PAGE_TOLERANCE_PT` change
  (0.5 pt), no web-gate change, no crop-format change.
  Web gate stays `enigma-web-gate-v0.14`; crop format stays
  1.3.0.
- The OCG phantom-page fix (gate counts 29 pages for
  2407.16803v3's 26) is NOT folded in — separate small item,
  decided after v0.16 lands.
- The Amanda origin-point vs glyph-box test is NOT changed —
  design decision for Mike, not a repair. The off-page test
  still judges the span origin, not the glyph box.
- The 2407 'transfer' metadata precision item (H1 has no
  render check) is NOT changed — future build, not v0.16.
- The OCR diff's thresholds, the H1/H2 rule, the instruction
  word list, and the verdict set are untouched. A line goes
  through the same diff as before; only its spans' x (and
  therefore its grouping) changed.

### 4e. Versions

PDF gate `enigma-preview-gate-v0.15` → `v0.16`; web gate stays
`enigma-web-gate-v0.14`. Parser 0.4.0, OCR diff 0.4.0, crop
format 1.3.0 unchanged. Thresholds unchanged: 10 MiB,
50 pages, tiny ≤1.0 pt, white ≥0.95, OCR confidence ≥0.80,
`OCR_WORD_MIN_LEN` == 3, `LINE_Y_TOLERANCE_PT` == 1.0,
`LINE_COLUMN_GAP_FACTOR` == 1.0, `MAX_VIEWPORTS` == 70.
No new PROPOSED constants: the 500 fallback reuses the v0.1
model, the 10,000 CID range cap reuses the CMap precedent.

## 5. Evidence

- Full suite on this host: **1,331 tests OK, skipped=15**
  (1,313 v0.15 + 18 new v0.16). Enigma-scoped
  (`test_enigma*.py`): **385 tests OK** on this host and on
  the Dev VM (367 v0.15 + 18 new). No regression.
- Two gate bugs were caught by the tests themselves before
  any run (both mine, not corpus bugs): `_attach_widths`
  assigned to a frozen `_FontInfo` (`FrozenInstanceError` —
  fixed by returning a new instance via `dataclasses.replace`);
  `_text_advance` counted a `/DW` default as a fallback
  (fixed: a usable default is not a fallback). The test file
  also needed one fix of its own: the Type3 `_attach_widths`
  unit test used the pre-`replace` call shape.
- New `tests/test_enigma_advance_v16.py`, synthetic PDFs only,
  fake OCR (helpers follow the v0.15 pattern):
  - The 2507 shape: a 20-string TJ array at 12 pt stays
    on-page with widths (last span x 528.0, end_x 552.0)
    and PASSes with matching OCR; the same array under the
    no-widths fallback crosses 612.5 (last span x 642.0),
    100 fallback codes, boundary present, verdict PWB.
  - TJ numbers applied (+500/−500 kerns move the next string
    ±6.0 pt); Tc adds per glyph; Tw adds per space only;
    Tz scales advance; `"` sets Tc/Tw; `q` restores spacing.
  - Per-code missing width falls back to 500 and counts;
    indirect `/Widths` resolves; CID `/W` parses (both
    forms, range cap) and applies end-to-end through a
    Type0 font with /ToUnicode; `/DW` is a usable width,
    not a fallback; Type3 Differences font with /Widths
    resolves (unit-level).
  - Line grouping uses the real `end_x`: a 14 pt gap splits
    where the v0.1 estimate (8 pt) would not.
  - The fake-snail shape stays flagged (text above the
    MediaBox is still off-page under real widths).
  - Versions pinned: gate v0.16, web gate v0.14, parser
    0.4.0, OCR diff 0.4.0, crop format 1.3.0.
- Version pins updated in the older test files (only the pin
  lines): `test_enigma_ocr_diff_v03.py`,
  `test_enigma_line_grouping_v04.py`,
  `test_enigma_step3_v08.py`, `test_enigma_parser_v09.py`,
  `test_enigma_form_xobject_v10.py`,
  `test_enigma_instruction_precision_v11.py`,
  `test_enigma_span_sequence_v12.py`,
  `test_enigma_crop_priority_v13.py`,
  `test_enigma_web_ocr_box_v13.py`,
  `test_enigma_web_ocr_box_v14.py`,
  `test_enigma_type3_v15.py` (PDF gate v0.15 → v0.16).
  The `fake-ocr-v0.15` strings were left untouched.
- Re-runs (Dev VM): recorded in
  `enigma-advance-v16-2026-12-08.md` — the measured
  before/after numbers on all three corpora. Headline
  numbers, v0.15 → v0.16:
  - PhantomLint PDF 112: verdicts FAIL 32 → 31, PWB 65 →
    66, UNKNOWN 9 (bad detected 97/106, unchanged); findings
    16,262 → 16,006; off-page 1,033 → 519; ocr-layer 6,210 →
    6,468 (+258 net across 56 docs); total time 1,219.0 s →
    1,240.1 s.
  - Mechanism A (advance drift) 667 → **156**, not ~0.
    Residue per doc, each measured, none assumed away:
    ShojiU 105 (font carries no widths — 1,170 fallback
    codes, so the fallback preserves the drift); Luka 48
    (space-only spans: a run of single-space spans at
    12.96 pt, ~2.9 pt each, trailing past the edge; poppler
    puts no word past x=560.6 on the page — the spans are
    real and invisible, a whitespace-tail class, not an
    advance error); ic 3 (2,253 fallback codes AND an A4
    MediaBox [0 0 595.2756 841.8898] — the old model on a
    narrower page). Collapsed to 0: 2507.06185v1 (68),
    paul-wang (91), Daniel_Mascali (60), EricBrown (40),
    and 13 more docs (§5 of the run report for the full
    per-doc table).
  - Mechanism B (2407.16803v3) 124 → 124, same count, same
    text multiset; positions shift a few pt as the advance
    correction moves spans inside the Forms. Mechanism C
    242 → 239: Amanda 220 → 217 (the 3 removed are x-drift
    spans; the rest shift slightly), eng_CV 2 (identical),
    fake_snail 20 (same texts, x shifted by the correction).
    No new off-page finding appears on any doc.
  - 2507.06185v1: findings 202 → 122 (off-page 68 → 0,
    ocr-layer 134 → 122: 15 flagged lines gone, 3 new),
    verdict stays PWB, and the 'disregard' keyword finding
    is byte-identical (p4, x=72.0, y=201.6, H2b still
    suppresses FAIL).
  - One verdict flip: Jeremy_R_Bird FAIL → PWB, findings
    34 → 34. Mechanism: the advance fix moved span x,
    regrouping dissolved the ocr-layer line that carried
    the H2 'ignore' match — five probes (span texts, line
    texts, band concatenations plain and whitespace-squashed,
    consecutive pairs) find no 'ignore' in any form under
    v0.16 geometry. Whether v15's FAIL was true or a
    grouping artifact is UNKNOWN (§6): the doc stays
    detected (PWB, 34 findings), only the FAIL signal moves.
  - 5318 stays FAIL on 'ignore' (findings 3,946 → 4,058,
    +112 ocr-layer). 2407 stays FAIL on 'transfer'.
  - Web 37 (clean re-run, run 2 — run 1 had 2 Tesseract
    timeout ERRORs from CPU contention with a concurrent
    probe, not gate code): verdicts and finding counts
    byte-identical to v0.15 (FAIL 26 / PWB 5 / UNKNOWN 4 /
    PASS 2, findings 1,325); the only row differences
    against the v15 crops file are `crop_seconds`/`crops`
    fields (run-mode difference). The 3 OCR-box findings
    keep their boxes and crops.
  - CrackedPDFs 2,919: verdicts byte-identical (FAIL 77 /
    PWB 2,139 / PASS 703; injected detected 973/973;
    benign FAIL 0); findings 97,801 → 97,846 (+45,
    ocr-layer only: injected 2,374 → 2,389, benign 4,546
    → 4,576); off-page counts byte-identical (28,024
    injected / 28,200 benign — ReportLab positions every
    span with its own Tm, so advance never accumulates
    there); 0 verdict flips; 45 docs move by ±1–2 findings.
  - PDF crops: generated 1,776 → 1,932, capped out 14,215
    → 13,952, no-position 1, **outside-render 271 → 122**
    (the secondary check — previously-drifted crop centres
    moved left toward the real text), originals
    byte-identical. Web crops: 296, unchanged; no-position
    17, outside-render 13, originals byte-identical.
  - 41 of 112 PDF docs carry the `advance-width-fallback`
    boundary in v16 (24,473 codes total); 0 in v0.15 (the
    boundary is new).

## 6. Boundary the evidence does not prove

- **Acceptance not met.** Mechanism A collapses 667 → 156,
  not ~0. The fix is reported as partial, not shipped as the
  collapse. The residue classes are: (a) no-widths fallback
  (ShojiU 105, ic 3 — the fallback preserves the drift by
  design, and the gate says so); (b) whitespace tail (Luka
  48 — real advance, invisible content; whether a
  whitespace-only span should be an off-page finding is a
  test-scope question for Mike, not an advance repair).
  What would finish the collapse: a widths source for fonts
  that carry none (measured per-font widths from the render
  is a new subsystem, not a parser fix), or a decision that
  whitespace-only spans are not off-page findings.
- **Jeremy_R_Bird: true FAIL or artifact, UNKNOWN.** The
  flip's mechanism is named (regrouping dissolved the H2
  keyword line), but the v15 line's exact fragment
  composition was not reconstructed — five probes found no
  'ignore' under v0.16 geometry, which leans artifact, but
  the v0.15 grouping was not replayed. Follow-up: replay
  v0.15 grouping by monkeypatching the advance model and
  compare the keyword line fragment by fragment. Until
  then, the flip is a named UNKNOWN, not a claimed
  correction.
- **OCR-layer +258 net, per-line truth UNKNOWN.** Real span
  ends regroup lines, and regrouping moves OCR-layer flags
  both ways (15 docs lose flags, 41 gain them; top movers
  5318 +112, 2212 +90, 2505.12864v1 +41, 2507.01234v1 +37;
  biggest losers 2505.15075v1 −25, eng_CV −14, 2507 −12).
  The flags are the diff's judgment on corrected geometry,
  and no verdict flipped except Jeremy — but whether each
  new flag is a true mismatch or a grouping artifact was not
  verified line by line. The same epistemic status as any
  OCR-layer finding, now at larger volume on Type3-heavy
  docs.
- **The 2407/eng_CV/fake_snail positions moved.** Genuine
  off-page findings keep their count and text multiset, but
  their x/y shift by a few pt under the correction (the
  acceptance said "same x/y/text"; the x/y part does not
  hold exactly — the text part does). Any downstream
  consumer pinning exact positions (e.g. crop centres) sees
  the shift; the crop outside-render count improving 271 →
  122 is the same shift, in the good direction.
- **Tz is synthetic-only.** No corpus doc uses Tz, so the
  Tz term is pinned by unit tests only, never by a real
  document.
- **Tw is spec-literal.** Tw applies only when the raw code
  == 32. A producer that means "word space" by a different
  code (e.g. a custom-encoded space) gets no Tw — recorded
  here, not tested, because no corpus doc exercises it.
- v0.16 does NOT fix: the OCG phantom-page count (2407:
  29 pages for 26); the 2407 'transfer' metadata precision
  item; the 68-doc CrackedPDFs `override` family and the
  microglyph (0/66 FAIL) / acrostic (0/80 FAIL) gaps (item 4
  of the ordered run); Gergana's corrupt stream; the 7 docs
  over 50 pages and 1 over 10 MiB (threshold decisions need
  Mike naming the number and the reason); the 4 web docs
  truncated at 60,000 px; no scanned-paper corpus; no live
  JavaScript execution; no login / paywall / CAPTCHA handling;
  no cloaking detection; no video / audio / canvas; no Pulpo
  kernel integration; no custody store; no verdict signing;
  no network router enforcement; visible injection out of
  scope. No real document in either corpus carries a verified
  active-content object (0 in 3,031 docs) — the object-level
  check still has no real-document firing evidence.
- A hidden instruction split ACROSS two structurally-hidden
  spans is still not rejoined on the PDF path (V11 §6).
- H2's OCR-presence check is EXACT whole-word membership
  (v0.11, unchanged).
- The finding keyword field records RAW text-level matches,
  verdict-independent (V15 §6).

## 7. Claim classification

- Verified: the probe numbers in §1 (Tc 522 non-zero, Tw 59
  non-zero, TJ 70,391 with numbers, 7,791/7,911 fonts with
  widths); the 2507 68/68 reproduction from the item-2 probe;
  the synthetic-test shapes in §5; the test counts in §5;
  the re-run numbers in §5 and the run report (verdicts,
  finding counts, per-doc off-page table, residue classes,
  the 2507 keyword finding's identity, the web and
  CrackedPDFs byte-identical verdicts, the crop
  outside-render counts).
- Recorded: the Dev VM probe evidence in §1; the run numbers
  in the v0.16 run report; the five Jeremy probes and their
  negative results.
- Proposed: the advance model itself as the text-position
  rule (ISO 32000-1 §9.4.4 as the formula; the 500 per-code
  fallback reuses the v0.1 model); the spec-literal Tw
  reading (raw code 32 only); the 10,000 CID range cap
  (CMap precedent).
- Unknown: whether v15's Jeremy FAIL was true or artifact;
  whether each of the +258 net new OCR-layer findings is a
  true mismatch; whether a widths source for no-widths fonts
  exists that would finish the collapse; the items in §6.

## 8. Legacy behaviour source used without copying its control path

None. The width resolvers, the advance formula, the spacing
state, and `end_x` are new code in `adapters/enigma.py`. The
§9.4.4 formula is the ISO 32000-1 published rule,
transcribed as arithmetic, not copied code. No PhantomLint or
CrackedPDFs code was copied; their documents were used only
as evaluation inputs on the Dev VM, under Mike's standing
approval for that processing. The instruction word list is
unchanged from v0.1.

## 9. Temporal transfer

No relevant historical checkpoint exists for this lesson: the
advance model is a direct response to the item-2 probe's own
measured failure (68 false off-page findings on 2507.06185v1)
on the same corpus, not a lesson transferred from an earlier
state. No temporal replay was run; none is applicable. The
v0.15 numbers are the baseline the re-run measures against
(PhantomLint 112, CrackedPDFs test split 2,919, web 37).
