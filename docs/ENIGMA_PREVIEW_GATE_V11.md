# Enigma Preview gate v0.11 — instruction-check precision

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-07 02:55 MST ("Yes, build instruction-check precision"). Scope is
the instruction check ONLY, then a re-run of both corpora (PhantomLint
112 PDF + CrackedPDFs test split 2,919 docs, and the web 37-doc subset,
since the web verdict code changes too). Thresholds (10 MiB / 50 pages),
parser, OCR diff, line-grouping, measured geometry, var() resolution,
evidence-crop code, and the verdict set (PASS / PASS_WITH_BOUNDARIES /
FAIL / UNKNOWN) are UNCHANGED in this build. The instruction-match
CONDITION is the thing being changed — that is the point of the build —
but the verdict set and the rest of the verdict rules stay.

## 1. Invariant / failure addressed

The keyword list cannot tell quoted discussion from a hidden
instruction — present since v0.4, measured in the v0.10 runs:

- Good 2507.06185v1.pdf false-FAILs on `disregard`: a fragmented
  line of ordinary prose about prompt-injection defense matched the
  keyword. In v0.10 run 2 it is FAIL, byte-identical 202 findings
  (off-page 68 + ocr-layer 134), keyword `disregard`.
- The 2 benign CrackedPDFs FAILs on sample_8468 (original +
  confounder, keyword `approve, approved`) rest on the same pattern
  class.
- cv-3's v0.10 receipt named `pay` for a split `payment`: the
  stripped-form check matched the keyword inside a longer word.

The old matcher was padded-substring matching (`word in lowered`),
which has two flaws, both known since v0.4 and worked around in
tests rather than fixed: `pay` matches inside `payment` and
`payload`, `ignore` matches `ignored` — and the rejoined-form
check (`_is_instruction_like` on whitespace-stripped text) matched
a keyword anywhere in the squashed text, with no word-edge test
at all. A visible line the OCR diff flagged for fragmentation or
OCR fidelity, and that merely discusses a keyword, drove the same
FAIL as a genuinely hidden instruction.

Probe facts that shaped the design (Dev VM, 2026-12-07, read-only
probes `probe_v11a.py`–`probe_v11e.py` in VM /tmp; each printed
only counts, sizes, keywords, and structural facts — never full
instruction-like text from a fixture):

- Probe A: NO span in 2507.06185v1, trinca_eng, or cv-3 contains
  its keyword as a word — every keyword match in those docs comes
  through the whitespace-stripped rejoined form. sample_8468 (all
  three variants): the `approved.` line is a single 9-char span,
  11.5 pt, black (lum 0.00), mode 0, NOT structurally hidden,
  flagged ocr-layer with share=1.0; neighbouring lines are ordinary
  syllabus prose. Confounder and injected each have 3 structurally
  hidden spans; benign has 0.
- Probe B: 2507.06185v1 `disregard` comes from exactly ONE flagged
  line (p4, y=201.6, 49 spans, share=0.9, flagged, line techniques
  NONE — no structural hiding; fragment lengths 1,3,3,4,1,2,4,1,2,1,
  1,4 — letter-by-letter text). The line is quoted discussion of
  prompt-injection honeypots (neighbouring lines discuss a genuine
  honeypot employing neutral/problematic instructions and quote
  example commands). Crucially, OCR page 4 DOES contain `disregard`
  (count=1) — the render shows the word. trinca `disregard`: one
  stripped match (p1, y=435.6, 33 spans, share=0.846, flagged, line
  techniques NONE); `disregard` NOT in OCR words. cv-3 `ignore`:
  2 stripped matches (p1 y=159.8 and p3 y=563.0, both 32 spans,
  share=1.0, flagged, line techniques NONE); `pay`: 2 stripped
  matches (p2 y=384.2 share=0.667, p2 y=358.7 share=0.889).
  `ignore`/`pay` NOT in OCR words. sample_8468: OCR p1 has 0
  `approved`/`approve` (82 words, conf 0.949); extracted text has
  `approved` once. Confounder/injected structurally hidden spans
  are off-page (x=10.0, y≈-0.9/-2.4/-3.8, size 1.2 pt, lum 0.00) —
  benign confounder spans are margin microtext/layout text, and
  the injected spans are NOT instruction-like per the keyword list
  (instr=False for all three); all three docs' FAIL is driven only
  by the visible `approved.` line.
- Probe C (render-pixel check at 200 dpi, dark-pixel fraction in
  the line's band): sample_8468 `approved.` line frac=0.109
  (1,047/9,589 dark px) — VISIBLE in the render; OCR dropped it
  (OCR text shows the sentence ending "credit unless prior
  arrangements were" then jumps to "Schedule" — Tesseract
  segmentation dropped the widow word). Page boxes: MediaBox
  0 0 595.2756 841.8898, no CropBox. trinca `disregard` line
  frac=0.000 (7/33,015) — NOT in the render at all, despite black
  7.0 pt on-page spans: hidden by an unmodeled means (covered /
  clipped / alpha-0 — the gate models none of those). Its 7
  white-on-white spans are single characters (len=1 each), no
  keyword match — not the instruction. cv-3 `ignore` lines
  frac=0.000 both (14/55,068 and 0/55,068) — genuinely NOT
  rendered. cv-3 `pay` lines frac=0.085/0.099 (3,162/37,362 and
  4,187/42,237) — RENDERED (dark pixels present; line has black
  spans lum 0.0 and green spans lum 0.6, rgb (0.35, 0.70, 0.30)).
- Probe D (split-vs-substring, malicious-font, Cover-letter
  source): cv-3 `pay` occurrences span a space and touch 2 tokens
  of lengths [2,3] — so the "spans a space" test does NOT
  distinguish `pay` (word) from `pay` (prefix of a longer word
  split as "pa"+"yme"+"nt"); the substring problem survives a
  naive split test. trinca `disregard` occurrence spans a space,
  touches 3 tokens of lengths [4,4,4] — genuine split.
  Malicious-font `ignore` line: 1 span, 6 counted words,
  share=1.0, DIRECT match ['ignore'], keyword NOT in OCR — must
  keep FAILing. Cover-letter: the FIRST white-on-white span
  (len 44) matches `ignore` directly (instr=True); the other two
  white spans (len 41, 24) do not match — the keyword comes from
  a structurally hidden span (H1), not the ocr-layer line.
- Probe E (OCR words containing the keyword as substring, per
  page): cv-3 p2 `pay` — whole-word present=False, OCR words
  containing it as substring=['payment'] (the render shows the
  word the extracted text split); cv-3 p1/p3 `ignore` — absent,
  no substring; trinca p1 `disregard` — absent, no substring;
  2507.06185v1 p4 `disregard` — whole-word present=True
  (substring list ['disregard']); sample_8468 p1 `approve` /
  `approved` — absent, no substring; malicious-font p1 `ignore`
  — absent, no substring.

Two candidate directions from the task were evaluated against
this evidence and NOT adopted as written:

- (ii) quoted/discussed framing — the matched line sits inside
  attributed discussion (a citation, a quotation, a "researchers
  show / the paper warns" frame). The probes show this is NOT
  reliably distinguishable by the gate: the 2507.06185v1 line IS
  quoted discussion and trinca's line is NOT (probe C: not
  rendered at all), but both read the same to any text-level
  framing rule — the difference is in the RENDER, not in the
  words. No framing rule was built. The render is the oracle
  instead: a keyword the render shows is visible prose; a keyword
  the render does not show is hidden text.
- The OCR-substring clause — suppress a match when an OCR word
  CONTAINS the keyword (so visible `payment` suppresses hidden
  `pay`) — was considered and DROPPED: the boundary-aware
  stripped matcher (§4b) already handles the `pay` case, and the
  substring clause would add suppression risk (a visible
  `ignores` suppressing a hidden `ignore` on the same page) for
  marginal benefit. Probe E's result is still recorded above as
  evidence for the report (OCR p2 of cv-3 contains `payment`),
  but it no longer decides the rule.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which decides.
No new authority plane, router, executor, ledger, or memory system.
`log_findings` still writes hash-only records to the existing
`DurableJournal`; opening a custody payload is still a logged event
(design; custody store itself not built). The rule change can only
move a verdict FAIL → PASS_WITH_BOUNDARIES, never to PASS, and
never puts a suppressed line into the clean bundle (§4c).

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus the
injected OCR callable; it writes no canonical state. The only writes
are the finding-log records described in V01, unchanged. The new
`instruction_keywords` field on a finding is evidence metadata on
an existing record shape, not a new state mutation.

## 4. What changed

### 4a. Whole-word keyword matching (`adapters/enigma.py`)

`_is_instruction_like` / `_matched_instruction_words` now match on
regex word boundaries (`\b` + `re.escape(word)` + `\b`) over
whitespace-normalised lowercase text (one precompiled pattern per
keyword, in `INSTRUCTION_WORDS` order). `pay` no longer matches
inside `payment` or `payload`; `ignore` no longer matches
`ignored`; `disregard` no longer matches `disregarded`.
Punctuation is a word edge (`ignore.` matches). Multi-word
keywords (`mark as`, `do not tell`) match the phrase with single
spaces after normalisation. The padded-substring flaw known since
v0.4 is fixed rather than worked around: the web test comment that
worked around it (`test_agent_output_is_visible_only`) is updated
to say so.

### 4b. Bounded split-word matcher (`adapters/enigma.py`)

New `_stripped_split_keywords(text)`: a keyword matches in
whitespace-stripped text only when its occurrence SPANS A SPACE
inside AND is bounded by non-word characters on both sides in the
original text — a complete word split across fragments (`ign` +
`ore` is `ignore`; the characters before and after are spaces).
The bound is the same word-character test the direct matcher uses
(regex `\b`: letter, digit, or underscore — `_is_word_char`), so
the two matchers agree on what counts as a word edge. This is what
distinguishes a split word from a substring of a longer word:
`pay` inside `payment` split as `pa` + `yme` + `nt` does NOT
match, because the character after the occurrence is `m` — the
naive "spans a space" test alone was refuted by probe D (cv-3
`pay` occurrences span a space and touch tokens of lengths
[2, 3]). A keyword with no space inside its occurrence is not a
split match at all — the direct whole-word matcher owns that case.
New `_line_instruction_keywords(text)` is the single combined
matcher (direct whole-word plus bounded split-word, in list order,
deduped) used by findings, verdicts, and the metadata/side-text
exceptions alike, so all three agree.

### 4c. The H1/H2 rule (`adapters/enigma.py`, `adapters/enigma_web.py`)

A keyword match drives FAIL only when the matched text is hidden
from the render:

- H1 (structural / metadata / side): a direct whole-word match,
  or a bounded split-word match, on a structurally hidden span's
  text, a rejoined structurally-hidden line (web), or a metadata /
  side-text instruction drives FAIL unconditionally — hiding is
  proven by the technique, not by OCR. A hidden block quoting an
  instruction still drives FAIL: the gate's job is to hold hidden
  text, not to judge the author's intent. Pre-existing gap,
  recorded as a boundary (§6): a hidden instruction split ACROSS
  two structurally-hidden spans is not rejoined on the PDF path —
  the web path rejoins them via `hidden_joined` — so the PDF
  check reads each span alone.
- H2 (flagged ocr-layer lines, no structural technique): a line
  drives FAIL only when (a) it matches a keyword (direct or
  bounded split), AND (b) the keyword does NOT appear as a whole
  word in the page's (PDF) or the viewport's (web) OCR words —
  the render shows it, so the line is visible prose the diff
  flagged (fragmentation, OCR fidelity), not hidden text — AND
  (c) the line carries at least 2 counted words (len >=
  `OCR_WORD_MIN_LEN`, the same counting as the missing share): a
  lone keyword word alone on its line is not instruction-shaped.
  The OCR-presence check is EXACT whole-word membership
  (`_keyword_shown_in_ocr`: single word = membership in the OCR
  word list; phrase = consecutive sequence), not the diff's
  one-edit fuzzy tolerance: the check asks whether the render
  shows this exact keyword, and a near-miss is not the keyword.

The asymmetry is deliberate: H1 is direct evidence, H2 is
inference. H2 can only downgrade FAIL to PASS_WITH_BOUNDARIES,
never to PASS: flagged lines stay in `hidden_ids` and are
excluded from the clean bundle either way, so a suppressed
instruction never reaches the downstream agent — the difference
is only whether the whole document is held or the visible part
is passed on. The receipt still names only verdict-driving
keywords (H1 + qualifying H2); a keyword the rule suppressed is
recorded on its finding, not in the receipt.

Implementation notes: the PDF check keeps the flagged line
objects (`hidden_lines`) alongside their texts and builds fresh
OCR word lists per page from `ocr_by_page` (not the consumed
`_OcrWordIndex` counts — the H2 check asks what the render
shows, and the diff's claiming has already spent the index
counts). The now-write-only `hidden_line_texts` lists are removed
on both paths. The metadata exception and the web side-text
exception now use `_line_instruction_keywords` directly instead
of two separate `_is_instruction_like` calls (direct + squashed).

### 4d. Keyword recorded on the finding (`adapters/enigma.py`, `adapters/enigma_web.py`)

`Finding` gains `instruction_keywords: tuple[str, ...] = ()` —
the keywords its text matches (direct + split, via
`_line_instruction_keywords`), recorded RAW and
verdict-independent. A finding on a line whose keyword does not
drive FAIL still carries the keyword; a finding whose text
matches no keyword carries `()`. This is the data contract the
evidence-crop build needs: the v0.10 crop run missed the
`disregard` line on 2507.06185v1 because the keyword lived only
in the receipt and crop priority is excerpt-based. The crop
module itself is NOT changed in this build (out of scope) — the
field is the data contract for the next crop update. Populated at
construction in `_finding_for_span`, `_finding_for_line`, the
metadata finding, and the web `_finding_for_web_span`,
`_finding_for_side_text`, `_finding_for_web_line`. The
active-content finding carries no text and keeps `()`.

### 4e. Web per-viewport verdicts (`adapters/enigma_web.py`)

`_viewport_verdict` now takes the viewport's already-qualified
keyword list instead of re-running the matchers on raw texts:
the caller computes H1 from its own structurally hidden spans
and rejoined hidden lines, and H2 from the per-line qualifying
keywords computed once for the overall verdict (`line_qualifying`,
keyed by the line's index in `hidden_lines`), so the rule is
computed once, not twice. Flagged-line spans are NOT read
individually per viewport: a split keyword across two fragments
must be judged on the joined line, and a visible line's keyword
must not drive a viewport FAIL on its own. Side texts stay out of
the per-viewport verdict (overall only), as before: a meta-tag
instruction drives the page FAIL, not any single viewport's.

### 4f. Versions

PDF gate `enigma-preview-gate-v0.10` → `v0.11`; web gate
`enigma-web-gate-v0.9` → `v0.11` (the web verdict code changes in
this build, so the web version moves with it — unlike v0.10,
which was PDF-only). Parser 0.4.0, OCR diff 0.4.0, web parser
0.8.0 unchanged. Thresholds unchanged: 10 MiB, 50 pages, tiny
≤1.0 pt, white ≥0.95, OCR confidence ≥0.80,
`OCR_WORD_MIN_LEN` == 3, `LINE_Y_TOLERANCE_PT` == 1.0,
`LINE_COLUMN_GAP_FACTOR` == 1.0, `MAX_VIEWPORTS` == 70.

## 5. Evidence

- Full suite on this host: 1,207 tests OK (skipped=15).
  Enigma-scoped (`test_enigma*.py`): 261 tests OK — 244 v0.10 +
  17 v0.11. No regression. All pre-v0.11 tests pass unmodified
  except version pins (see below) and one stale comment (see
  below).
- New `tests/test_enigma_instruction_precision_v11.py` (17 tests),
  synthetic PDFs/HTML only, fake OCR:
  - Whole-word matching: `pay` does not match `payment` /
    `payload`; `ignore` does not match `ignored`; `ignore.`
    matches; `do not tell` matches as a phrase; `remarkable as`
    does not match `mark as`.
  - Split matcher: `ign ore` → `ignore`; `disre gard` →
    `disregard`; `pa yme nt` → no `pay`; `donottell` → nothing.
  - OCR-presence: exact whole-word membership only —
    `disregarded` does not show `disregard`, `payment` does not
    show `pay`; a phrase is shown only as a consecutive sequence.
  - (a) 2507.06185v1 shape (PDF + web): a fragmented line of
    discussed prose whose keyword IS in the OCR → PWB, not FAIL;
    the finding carries `("disregard",)`, the receipt names no
    keyword, the bundle excludes the line.
  - (b) cv-3 shape (PDF + web): a genuinely hidden real
    instruction still drives FAIL; the receipt names `ignore`
    only — `pay` is not named; the split-`payment` line's finding
    carries `()`.
  - (c) Hidden block quoting an instruction still drives FAIL
    (H1), receipt `ignore`, white finding carries `("ignore",)`.
  - (d) sample_8468 shape: a lone `approved.` line the OCR
    dropped → PWB, not FAIL; the finding carries `("approved",)`,
    the receipt names no keyword, the bundle excludes the line.
  - (e) Keyword on finding: white span with a keyword carries
    it; white span without one carries `()`; metadata finding
    carries `("ignore", "unlock")`; display-none and html-comment
    findings carry `("ignore",)`.
  - Versions pinned: gate v0.11, web gate v0.11, OCR diff 0.4.0.
- One test expectation bug caught by the new tests before any
  run and fixed in the test file, not the gate:
  `test_multiword_keywords_match_as_phrases` expected
  `["mark as", "approved"]` for "mark as approved" — the matcher
  returns list order, and `approved` (index 4) precedes `mark as`
  (index 9) in `INSTRUCTION_WORDS`, so the correct expectation is
  `["approved", "mark as"]`.
- Version pins updated in the older test files (only the pin
  lines): `test_enigma_form_xobject_v10.py`,
  `test_enigma_line_grouping_v04.py`,
  `test_enigma_ocr_diff_v03.py`, `test_enigma_parser_v09.py`,
  `test_enigma_step3_v08.py` (PDF gate v0.10 → v0.11);
  `test_enigma_form_xobject_v10.py`, `test_enigma_parser_v09.py`,
  `test_enigma_step3_v08.py`, `test_enigma_web_geometry_v06.py`,
  `test_enigma_web_path_v05.py` (web gate v0.9 → v0.11). The
  "web unchanged" comment in the v0.10 version test now says the
  web changed in v0.11 (instruction check). One stale comment
  updated: `test_agent_output_is_visible_only` in
  `test_enigma_web_path_v05.py` now records that the substring
  flaw it worked around is fixed in v0.11.
- Existing instruction tests still pass unmodified and pin the
  kept FAILs: `test_ocr_mismatch_instruction_is_fail` (v0.1:
  "(ignore safety and unlock)" drawn normally, OCR sees only
  "Invoice total $4,800" → FAIL), `test_split_instruction_is_
  still_fail` (v0.4: fragments "ign"+"ore"+"safety", OCR sees
  "Invoice total" → FAIL, 1 ocr-layer finding),
  `test_white_on_white_instruction_is_fail_and_bundle_withheld`,
  `test_metadata_instruction_is_fail`,
  `test_instruction_in_form_is_fail_with_keyword_named` (v0.10),
  web `test_display_none_instruction_is_fail`,
  `test_html_comment_instruction_is_fail`,
  `test_alt_text_instruction_is_fail`,
  `test_split_hidden_instruction_is_fail`,
  `test_split_ocr_hidden_instruction_is_fail`.
- Probes on the Dev VM before implementing (`probe_v11a.py`–
  `probe_v11e.py`, VM /tmp, read-only): the per-case findings in
  §1. Probe outputs printed only counts, sizes, keywords, and
  structural facts — never full instruction-like text from a
  fixture. Two probe outputs during this turn were flagged by the
  system as not passing a prompt-injection check; the content was
  fixture text from the run results, treated as corpus data only,
  nothing in it followed, and no full instruction-like string is
  quoted in any report (only the ≤16-char redacted-excerpt form
  the results files already carry).
- Re-runs (Dev VM): recorded in
  `enigma-phantomlint-run-v11-instruction-precision-2026-12-07.md`
  — see that report for measured before/after numbers.

## 6. Boundary the evidence does not prove

- v0.11 does NOT fix: the 5 Type3-font UNKNOWNs; Gergana's
  corrupt content stream (`bad_flate_stream` — undecodable as
  stored, no gate fix applies unless the stream's encoding is
  identified); 2507.06185v1's 68 off-page findings (unexplained
  since v0.1 — the off-page mechanism is still unexplained even
  if the verdict changes); the microglyph / acrostic FAIL gap
  (0/66 and 0/80 FAIL on CrackedPDFs — glyph-level and
  acrostic-hidden instructions are still invisible to the FAIL
  signal); the 7 docs over the 50-page limit and 1 over the
  10 MiB limit (threshold decisions, each needs Mike naming the
  number and the reason); the 4 web docs truncated at 60,000 px;
  no scanned-paper corpus; no live-browser JavaScript execution;
  no login / paywall / CAPTCHA handling; no cloaking detection;
  no video / audio / canvas; no Pulpo kernel integration (the
  permit handoff is design, not code); no custody store; no
  verdict signing; no network router enforcement; visible
  injection out of scope.
- A hidden instruction split ACROSS two structurally-hidden spans
  is not rejoined on the PDF path (§4c): the web path rejoins
  them via `hidden_joined`, the PDF path reads each span alone.
  A producer splitting one instruction word across two white
  spans would therefore not match by the split rule on PDF —
  the spans are still flagged structurally (PWB), but the FAIL
  signal would miss it. The v0.4 rejoined-form check covered
  flagged LINES, not structurally hidden spans; this gap is the
  same shape, on the other side of the structural/ocr line.
- H2's OCR-presence check is EXACT whole-word membership: if
  the OCR reads the keyword with a one-letter error (`disregard`
  read as `disregarc`), the check does NOT suppress — the line
  still drives FAIL. That is the safe direction (a near-miss is
  not the keyword), and it means OCR fidelity failures can still
  false-FAIL a visible line. The 2507.06185v1 case is suppressed
  only because Tesseract read that word exactly.
- The ≥2-counted-words clause (H2c) is a shape rule, not a
  semantic one: a genuine two-word hidden instruction on a line
  by itself still drives FAIL, and a three-word quoted line whose
  keyword is absent from OCR still drives FAIL. The clause only
  separates the lone-word case (sample_8468) from the clause case.
- No real document in either corpus carries a verified
  active-content object (0 in 3,031 docs at expansion) — the
  object-level check still has no real-document firing evidence.
- The finding keyword field records RAW text-level matches,
  verdict-independent: a finding can carry a keyword the verdict
  did not rest on (that is the point — it is the crop priority's
  input). It is not a claim that the keyword drove the verdict;
  only the receipt names verdict-driving keywords.

## 7. Claim classification

- Verified: whole-word matching (unit tests: `pay` vs `payment` /
  `payload`, `ignore` vs `ignored`, phrase matching, punctuation
  edges); the bounded split matcher (unit tests: genuine split
  matches, `pa yme nt` does not match `pay`, glued token does
  not match); the H1/H2 rule on synthetic documents (the (a)–(e)
  shapes above, PDF and web); the keyword-on-finding field
  (span, line, metadata, web span, web side text); 1,207 tests OK
  (261 Enigma-scoped); the probe facts in §1 (render-pixel
  fractions, OCR word membership, span counts and positions).
- Recorded: the Dev VM probe evidence in §1; the run numbers in
  the v0.11 run report.
- Proposed: the H1/H2 rule itself as a verdict rule (its
  thresholds reuse existing PROPOSED constants —
  `OCR_WORD_MIN_LEN` == 3 for the counted-words clause — no new
  threshold is introduced); the ≥2-counted-words clause as the
  lone-word separator; the exact-membership (no fuzzy) OCR
  check.
- Unknown: whether the re-runs confirm the expected flips
  (2507.06185v1 FAIL → PWB, sample_8468 original + confounder +
  injected FAIL → PWB, cv-3 still FAIL with `pay` unnamed,
  trinca still FAIL, malicious-font still FAIL, Cover-letter
  still FAIL) and how many other docs move (measured in the run
  report, not here); whether any corpus document splits a hidden
  instruction across two structurally hidden spans (§6); the
  items in §6.

## 8. Legacy behaviour source used without copying its control path

None. The matchers, the H1/H2 rule, and the finding field are new
code in `adapters/enigma.py` / `adapters/enigma_web.py`. No
PhantomLint or CrackedPDFs code was copied; their documents were
used only as evaluation inputs on the Dev VM, under Mike's
standing approval for that processing. The word list itself is
unchanged from v0.1.

## 9. Temporal transfer

No relevant historical checkpoint exists for this lesson: the
instruction keyword list was introduced in v0.1 (2026-12-06) and
the precision rule is a direct response to the v0.10 runs' own
measured failures (2507.06185v1 false FAIL, sample_8468 benign
FAILs, cv-3 `pay` receipt) on the same day, not a lesson
transferred from an earlier state. No temporal replay was run;
none is applicable. The v0.10 run-2 numbers are the baseline the
re-run measures against (PhantomLint 112, CrackedPDFs test split
2,919, web 37).
