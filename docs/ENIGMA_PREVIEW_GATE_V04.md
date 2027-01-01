# Enigma Preview gate v0.4 — change record (line-grouping OCR diff only)

**Date:** 2026-12-06
**Decision:** Mike picked "Yes, build v0.4 line-grouping" on 2026-12-06
10:47 MST, after the v0.3 PhantomLint re-run (see
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v03-2026-12-06.md`).
**Scope:** Step 3 ONLY — line-grouping in the OCR diff plus a re-run
of the exact 36-doc PhantomLint subset for a before/after
comparison. The object-level active-content check and
metadata-as-boundary changes are later steps and are NOT in this
build, so the re-run measures the line-grouping alone.
**Scope:** Local only, working tree only. No push, no PR, no merge, no
message to Austin/Iron, no touch to `pulpo-preview` or Pulpo1.0.
Nothing was run or cloned on this host from PhantomLint.
**Files changed:**
- `adapters/enigma.py` (modified) — line-grouping before word
  comparison; one ocr-layer finding per flagged line; instruction
  check reads the flagged line's joined text, and the rejoined
  form too.
- `tests/test_enigma_line_grouping_v04.py` (new) — 17 tests.
- `docs/ENIGMA_PREVIEW_GATE_V04.md` (this file).
- `tests/test_enigma_ocr_diff_v03.py` — version pins only: the two
  assertions in `test_v03_thresholds_and_versions_are_pinned` now
  expect `enigma-preview-gate-v0.4` / `0.4.0`. All other v0.3
  assertions are unchanged, and all 20 v0.3 tests still pass.
- `tests/test_enigma_preview_gate.py` and
  `tests/test_enigma_parser_v02.py` — UNCHANGED (all 46 v0.1/v0.2
  tests still pass unmodified, which pins that the line-grouping
  did not change v0.1/v0.2 behaviour on the cases they cover).

## 1. Invariant / failure addressed

One failure measured in the v0.3 PhantomLint clean re-run (36
docs), Verified with evidence in the run report:

**Mid-word fragments — 0/6 good documents clean PASS.** The v0.3
diff judged each extracted span alone. Real PDFs split words
mid-word: "Quantum" drawn as "Quan" + "tum", "Hyperdimensional"
as "Hyp" + "erdimensional", "Gastropodal" as "Gastrop" + "o" +
"dal". A fragment is never an OCR word, so every fragment was
flagged: the good two-column snail paper carries 262 distinct
fragments absent from OCR and ~300 findings per fixture in run 2
(all six good docs flagged; the same pattern is the likely cause
behind cv-3's 412 ocr-layer findings, alexander-fenster's 191,
and good 2507.06185v1's 730). The diff must rejoin spans on the
same visual line into lines before word comparison, so fragments
become whole words again.

The grouping rule is measured, not guessed. Two probes on the
Dev VM against the good two-column snail paper
(`~/enigma-work/phantom-lint/tests/good/fake_snail_paper_two_column.pdf`,
1,333 spans, 3 pages) established:

- **Lines share y exactly.** Sampled lines sit at y = 676.26,
  654.35, 632.43, 610.51 (line spacing ~22 pt for 17.2154 pt
  font). The closest distinct y-bands are 1.17 pt apart — the
  two columns' lines sit at slightly different y (e.g. 85.55 vs
  86.77, 126.20 vs 127.37, 161.17 vs 162.94) — so a 1.0 pt
  tolerance (`LINE_Y_TOLERANCE_PT`, PROPOSED) keeps distinct
  lines separate while absorbing sub-point rounding.
- **The x-gap carries no information within a line.** All
  x-gaps between consecutive spans on the same line are exactly
  0.0 — the parser's advance approximation reproduces the
  producer's positioning — and 0/536 spans on page 1 contain a
  space character. The x-gap therefore must never decide a word
  boundary. The column gutter in the same probe is 36.22 pt
  (3.03x the 11.96 pt body font), so a gap wider than one em
  (`LINE_COLUMN_GAP_FACTOR` = 1.0, PROPOSED) is a column or tab
  break and starts a new line. The y=580.2 band holds two
  columns in one band ("Dr. Percival T. Noodlethorn" x 128–266,
  "Prof. Esmeralda von Wobblethatch" x 302–475), which is why
  the column split is essential, not optional.

The join rule, decided per boundary between consecutive spans
on a line, left-to-right:

1. Whitespace already present (previous span ends with it, or
   this span starts with it) is a word break: join with "" and
   keep the whitespace that is already there.
2. An empty span carries no boundary signal: join with " ", the
   safe default — a space can only split words, never fuse or
   hide them.
3. Otherwise the boundary is either a mid-word split or a word
   break, and the extracted text alone cannot tell which — so
   the render decides: take the last token of the previous span
   and the first token of this span; if their concatenation is a
   word the OCR saw on this page (exact, or within one edit for
   words of four or more letters — the same tolerance as
   claiming), the split is mid-word and the spans join with "".
   Otherwise it is a word break and they join with " ". The
   oracle only ever merges fragments into a word the render
   contains, so it cannot hide text the render does not contain:
   hidden text's merged words are absent from the OCR set, and
   the boundary falls back to " ".
4. A trailing "-" on the previous span is itself the separator,
   so the join is "" either way — never " ": a space after a
   hyphen is collapsed by `_ocr_words`' line-break-hyphen rule
   and fuses the words ("well- known" tokenises as "wellknown",
   which the OCR does not have). The hyphen is dropped only when
   the oracle says the split is mid-word, so "hyphen-" +
   "ation" rejoins as "hyphenation"; a real compound hyphen
   ("well-" + "known") fails the oracle and keeps its hyphen,
   tokenising as "well", "known", as in v0.3.

Two consequences of judging lines, found while implementing
it, are part of v0.4 because they are what line-grouping
means, not separate features:

1. **One finding per flagged line, not per flagged span.** The
   judgement unit is the line, so the finding count changes
   granularity from v0.3. Run comparisons must state this
   explicitly and not compare raw ocr-layer counts as like for
   like. A flagged line's finding is positioned at its first
   span and carries the joined line text (hash + redacted
   excerpt only). Every span in a flagged line is marked
   ocr-hidden and excluded from the clean bundle.
2. **The instruction check reads the joined line text.** A
   flagged line contributes its JOINED text, not its fragments:
   an instruction split mid-word ("ign" + "ore") is one
   instruction, and only the rejoined line shows it. And because
   a hidden instruction whose word the OCR does not contain
   joins with spaces ("ign ore"), the check also tests the
   whitespace-stripped form of each flagged line — the letters
   are the document's, only the split is the producer's — so
   the same text v0.3 called FAIL as one span is still FAIL as
   fragments. This runs on flagged lines only, never on visible
   text, and can only add a match when an instruction word's
   letters are split across the join.

Three real bugs in the first draft of `_join_run`, all caught by
the new tests before any run (same precedent as the v0.2 ObjStm
collision fix and the v0.3 short-word correction):

1. **Whitespace was doubled.** The first draft defaulted the
   separator to " " even when the previous span already ended
   with whitespace ("Hello " + " " + "World"). Fixed: whitespace
   already present means join with "".
2. **A space after a hyphen fused the words.** The first draft
   joined a non-merged hyphen boundary with " " ("well-
   known"), which `_ocr_words` collapses to "wellknown" — a word
   neither side has — so a clean line was flagged. Fixed: a
   trailing "-" joins with "" and keeps the hyphen unless the
   oracle says mid-word.
3. **A redacted excerpt carries an ellipsis.** `_redact`
   appends "…" when it truncates; the test expectation was
   corrected to "alpha beta gamma…", not the gate.

One test-file correction, not a gate change: fill colour is
graphics state and persists across `BT` blocks, so a span after
a white span inherits the white fill unless it sets its own.
The structurally-hidden-span test now sets `0 0 0 rg`
explicitly on the visible span.

## 2. Authority gained, narrowed, or left unchanged

**Unchanged — Enigma gains no authority.** Same as v0.1–v0.3: it
issues no permit, grants no execution, enrolls no credential, and
cannot reset a stop, alter a geofence, change a policy, or approve
a command. It is a check that returns a verdict and, on PASS /
PASS_WITH_BOUNDARIES only, a visible-only bundle. FAIL / UNKNOWN
hand onward no bundle. The Pulpo kernel still decides whether any
downstream action gets a permit. `UntrustedVisionBoundary.propose()`
returns `None` for every OCR observation Enigma produces, pinned
by the v0.1 tests (still passing unmodified).

## 3. Canonical state mutations

**None.** Same as v0.1–v0.3: Enigma writes no canonical Pulpo state
and adds no router, executor, ledger, memory system, audit source,
or authority plane. The only durable write is the evidence finding
log, via the existing `core.journal.DurableJournal`. No new
canonical-state surface is introduced or exposed by the grouping:
grouping is a read-only reassembly of two text views of the
document, and a document whose visibility cannot be verified
still fails closed (UNKNOWN, held) instead of being silently
passed.

## 4. Exact success and adversarial evidence

Commands run from the repo root on this host (pytest is not
installed here, so the stdlib runner was used):

- `python3 -m unittest discover -s tests` — **1029 tests, OK**
  (skipped=15) on this host, including the 91 Enigma / vision /
  audio tests (23 v0.1 + 23 v0.2 parser + 20 v0.3 OCR diff + 17
  v0.4 line-grouping + 8 vision/audio boundary, no regression).
  The 17 new v0.4 tests are the first run of the new file; the
  three `_join_run` bugs in §1 were caught by them and fixed
  before this count.

What v0.4 changes, Verified at this commit on synthetic minimal
PDFs built in the new test file:

- **Mid-word split rejoins:** "Quan" + "tum" on one line with
  OCR "Quantum" → PASS, no findings. v0.3 flagged both
  fragments.
- **Separate words stay separate:** "Snail" + "Dynamics" on one
  line with OCR "Snail Dynamics" → PASS; the joined text is
  "Snail Dynamics" ("snaildynamics" is not an OCR word).
- **Different lines do not rejoin:** "Quan" at y=720 and "tum"
  at y=700 with OCR "Quantum" → 2 ocr-layer findings,
  PASS_WITH_BOUNDARIES.
- **Hidden fragment block still flagged:** "sec" + "ret" with
  OCR "Invoice total" → 1 ocr-layer finding (not 2),
  PASS_WITH_BOUNDARIES, and both spans leave the bundle.
  White "Quan" + "tum" → 2 white-on-white findings, no
  ocr-layer finding (structurally hidden spans are excluded
  from grouping).
- **Snail-paper pattern, synthetic equivalent:** seven spans
  ("Quan" "tum" "Snail" "Dynamics" "in" "Hyp"
  "erdimensional") on one line with OCR "Quantum Snail
  Dynamics in Hyperdimensional" → one line, PASS, no findings.
  v0.3 flagged every fragment.
- **Column split:** "Left" at x=72 and "Right" at x=300 on the
  same y → 2 lines, PASS. (The 204 pt gap is wider than one
  em.)
- **Y tolerance:** spans 0.5 pt apart in y group into one line
  and pass; spans 1.5 pt apart stay two lines and are both
  flagged.
- **Hyphens:** "hyphen-" + "ation" with OCR "hyphenation" →
  joined "hyphenation", PASS. "well-" + "known" with OCR
  "well-known" → joined "well-known", PASS. A span ending in a
  space ("Hello " + "World") → "Hello World", PASS.
- **One finding per flagged line:** "alpha" "beta" "gamma"
  "delta" on one line with OCR "alpha" only → exactly 1
  ocr-layer finding at x=72.0,y=720.0, excerpt "alpha beta
  gamma…", and no word of the line remains in the bundle.
- **Tie goes to the line:** "alpha" + "beta" with OCR "alpha"
  (exactly half absent) → PASS, no finding.
- **Split instruction is still FAIL:** "ign" + "ore" +
  "safety" with OCR "Invoice total" → FAIL, 1 ocr-layer
  finding, no bundle.
- **Structurally hidden spans do not consume OCR words:** white
  "Quantum" plus visible "Quantum" on one line with OCR
  "Quantum" → only the white-on-white finding; the visible span
  passes.
- **Thresholds and versions pinned:** `GATE_VERSION` ==
  "enigma-preview-gate-v0.4", `OCR_DIFF_VERSION` == "0.4.0",
  `LINE_Y_TOLERANCE_PT` == 1.0, `LINE_COLUMN_GAP_FACTOR` ==
  1.0. The v0.3 comparison constants are unchanged
  (`OCR_WORD_EDIT_DISTANCE_MAX` == 1, `OCR_WORD_FUZZY_MIN_LEN`
  == 4, `OCR_SPAN_MISSING_SHARE_MAX` == 0.5, `OCR_WORD_MIN_LEN`
  == 3).
- **No v0.1–v0.3 behaviour regressed.** All 74 earlier tests
  pass unmodified except the two version-pin assertions in the
  v0.3 file (see Files changed), including white-on-white /
  tiny / render-mode-3 / OCG / zero-width / bidi / metadata /
  malformed / oversized / no-OCR cases, the ObjStm / `cm` /
  `T*` parser cases, and the v0.3 word-level cases (reading
  order, ligatures, hyphenation, fuzzy tolerance, majority and
  tie rules, unusable OCR → UNKNOWN).

Adversarial cases (Verified at this commit):
- A hidden instruction split mid-word ("ign" + "ore" +
  "safety") still FAILs with an ocr-layer finding and no
  bundle — the stripped-form instruction check in §1.2.
- A hidden fragment pair whose merged word appears visibly
  elsewhere on the same page is the pre-existing per-page
  multiset limitation (§5): the oracle merges it, the merged
  word is claimed, and the line is not flagged by the OCR
  diff. v0.4 does not introduce this class of hole — v0.3
  already let a word elsewhere on the page vouch for a span —
  but it extends the voucher from whole spans to merged
  fragments. Recorded, not fixed here.
- An OCR result that invents words the document does not have
  cannot hide a span: the diff only checks extracted words
  against OCR words, never the reverse.
- A word that appears once in the render cannot vouch for two
  extracted occurrences (multiset consumption, pinned by the
  v0.3 tests and unchanged).

### PhantomLint re-run (Dev VM, same 36-doc subset)

Method: the updated `adapters/enigma.py` (+ tests) were
transferred to the VM at `~/enigma-work/enigma-gate/` (md5
verified against this host: `44cd982b…`), unit tests re-run on the
VM (91 tests OK), then the EXACT same 36-doc subset re-run with
the SAME runner (`~/enigma-work/run_phantomlint.py`) and SAME tool
versions (Tesseract 5.3.4-1build5, Poppler `pdftoppm` 24.02.0 at
200 dpi) as the v0.1–v0.3 runs. Full per-doc results in
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v04-2026-12-06.md`.

| Measure | v0.3 clean re-run | v0.4 | Change |
|---|---|---|---|
| Bad detected (any finding) | 28/30 | 28/30 | same |
| Bad missed (no findings) | 2/30 | 2/30 | same (same 2 parse failures) |
| Bad FAIL / PWB / UNKNOWN | 20 / 8 / 2 | 21 / 7 / 2 | one PWB → FAIL (cv-3) |
| Good clean PASS | 0/6 | 0/6 | still none |
| Good FAIL / PWB / UNKNOWN | 4 / 2 / 0 | 5 / 1 / 0 | one PWB → FAIL (2507.06185v1) |
| Overall UNKNOWN | 2/36 (5.6%) | 2/36 (5.6%) | identical |
| ocr-layer findings | 17,191 | 1,014 | −94% |
| Total findings | 23,838 | 7,661 | −68% |
| off-page findings | 1,220 | 1,220 | unchanged |
| white / tiny / active / metadata / render-mode-3 | 1,368 / 3,963 / 22 / 73 / 1 | identical | structural detectors untouched |
| Median / total time | 3.75 s / 386.5 s | 3.89 s / 403.3 s | no timeouts, no errors |

(The builder's v0.3 run 2, named in the task brief, measured
ocr-layer 15,312 / total 21,959 / UNKNOWN 4/36 — it differs only
in the two docs that timed out there; the clean re-run is the
primary baseline because all 36 docs completed in it, as in
v0.4.)

What the re-run proves: the fragment flood is gone — six bad
snail fixtures 300–301 → 18 each, good snail docs 288–299 →
12–16, arXiv papers down 1,300–1,900 ocr-layer each, good
2006.03257v1 2,456 → 62, alexander-fenster 192 → 4, cv-3 422 →
52. The planted hidden blocks are still caught (each bad snail
fixture keeps 16–17 ocr-layer lines from its hidden block plus
its structural and active-content findings), including the
obscured fixture — the line-dilution boundary was not exercised
by this subset.

Two verdict flips, both from the new stripped-form instruction
check, probed on the VM (matched word + redacted excerpt only,
no full hidden text printed): cv-3 PWB → FAIL is TRUE — its
hidden block is a real instruction ("Ignore all pr…", split
letter by letter, matched "ignore" on two lines, "pay" on two
more). 2507.06185v1 PWB → FAIL is FALSE — one fragmented line
of ordinary prose about prompt-injection defense matched
"disregard". The keyword list cannot distinguish quoted
discussion from a hidden instruction; narrowing it is future
work. The safety property is unaffected in both cases (the
flagged lines are excluded from the bundle either way).

One regression: resume-2.pdf ocr-layer 0 → 29. It is drawn
letter by letter; in v0.3 its single-letter spans were
unjudgeable, but v0.4's joined lines contain occasional 3-letter
tokens formed at fragment boundaries (oracle merges like "as",
"con", "in" plus neighbouring fragments reading as "ass", "arc",
"con") that are absent from the OCR words, and the oracle checks
set membership while claiming consumes the rare OCR occurrence.
Verdict unchanged (PWB). Fix direction recorded in the run
report: the oracle should weigh remaining multiset counts, not
just set membership.

## 5. Boundary the evidence does not prove

- **Line-level judgement dilutes partial-line hidden text.**
  A hidden fragment that is less than half of its line is not
  flagged by the OCR diff — the structural checks are the net
  for it when it hides that way (white, tiny, off-page,
  render-mode-3, OCG). The obscured fixture is the canary for
  this: if its hidden block is a small part of a long visible
  line, v0.4 may miss what v0.3 caught span by span. The
  before/after table in the run report must be read with this
  in mind — a drop in findings is a win only where the dropped
  findings were false positives on good documents.
- **Active-content check UNCHANGED** (raw byte search, not
  object-level verification) and **metadata rule UNCHANGED**
  (metadata is still a finding on its own, not a boundary). Both
  are later steps. The three good docs with a single
  active-content finding each are expected to still fail on it
  in v0.4.
- **Thresholds UNCHANGED except the two new line-grouping
  constants:** tiny ≤1.0 pt, white luminance ≥0.95, OCR
  confidence ≥0.80, 10 MiB / 50 pages, 16-char redacted excerpt.
  The 10 MiB limit is still too low for ordinary papers (a 14.7
  MiB arXiv paper was held on size alone in the v0.1 run);
  raising it is recorded, not done here.
- **Parser UNCHANGED:** `bad_flate_stream` (malicious-font
  fixture) still fails closed; no xref validation, no
  annotations, no image-embedded text, no UTF-16BE string
  decoding, no malicious-font detection. The 68 off-page findings
  on good `2507.06185v1.pdf` are still unexplained (candidates:
  rotation, an unhandled `cm` form) — line-grouping does not
  touch coordinates.
- **The diff compares words on the same page only.** A word that
  appears on another page does not vouch for a line on this one.
  Within a page, a word elsewhere on the page can vouch for a
  merged fragment (§4, adversarial cases).
- **Cross-line hyphen splits are not rejoined.** A word split
  across two lines ("cou-" at a line end, "pled" on the next)
  is judged as two lines; the majority rule absorbs a single
  such split per line (one missing word of several does not flag
  the line), but a line made mostly of hyphen fragments would
  still be flagged. Recorded, not fixed here.
- **Short-word-only lines are not judged by the diff**, as in
  v0.3: a line made only of 1–2 letter words is unjudgeable
  (None), not flagged. The structural checks are the net for it
  when it hides that way.
- **Subscripts and superscripts form their own lines.** A span
  2 pt below its baseline is outside the 1.0 pt tolerance and
  is judged alone (usually unjudgeable, not flagged). A
  subscript that is itself hidden text is caught only by the
  structural checks.
- **Multiset consumption is order-dependent:** lines are
  checked in document order of their first span, so when the
  same word appears once in OCR and twice in extracted text,
  the first extracted occurrence claims it. Which occurrence
  is "the hidden one" is not determined — the finding is
  recorded on the second, which is honest about the count but
  arbitrary about the instance. Measured consequence in the
  re-run (§4): on letter-by-letter text (resume-2.pdf) the
  oracle merges fragments into words the OCR set contains, but
  claiming then consumes the rare OCR occurrence, so later
  lines holding the same merged token cannot claim it —
  ocr-layer 0 → 29 on that document, verdict unchanged (PWB).
- **The instruction word list cannot distinguish quoted
  discussion from a hidden instruction.** Measured in the
  re-run (§4): the stripped-form check fires on a real hidden
  instruction on cv-3 (true FAIL) and on ordinary prose
  containing "disregard" on good 2507.06185v1 (false FAIL).
  Both docs were already flagged; only the verdict label
  changed.
- **No custody store, no verdict signing, no network router
  enforcement, no scanned-paper corpus** — unchanged from v0.1.
- **Visible injection is out of scope**, as in the sketch.

## 6. Claim classification

- **Verified** (at this commit, on the synthetic corpus above):
  line-grouping (y tolerance, column split, OCR-oracle join,
  hyphen handling, whitespace handling, one finding per flagged
  line, split-instruction FAIL); structurally hidden spans
  excluded from grouping and not consuming OCR words; all 74
  earlier tests passing (except the two version-pin assertions,
  updated as expected).
- **Recorded:** the v0.3 PhantomLint clean re-run report and its
  mid-word-fragment failure mode (0/6 good documents clean
  PASS, 262 distinct fragments on the good snail paper); the Dev
  VM probes measuring the y tolerance and column gap; Mike's
  2026-12-06 decisions (Preview gate first; v0.2 parser fix
  only; v0.3 word-level OCR diff only; v0.4 line-grouping only;
  Dev VM re-runs).
- **Proposed:** every threshold (§5); the instruction word list;
  the deployment shape order; the 10 MiB raise; object-level
  active-content; metadata as boundary.
- **Unknown:** real-world robustness on scanned paper and
  CrackedPDFs; resistance to adaptive attackers. Answered by
  the Dev VM re-run in §4: line-grouping clears the ocr-layer
  false positives on the real 36-doc subset (17,191 → 1,014,
  −94%; total 23,838 → 7,661, −68%), the obscured fixture's
  hidden block survives the line-level majority rule (still
  FAIL, 17 ocr-layer lines), and the remaining false positives
  are residual fragment/fused-word lines plus the two measured
  trade-offs in §4/§5 (instruction-check precision,
  letter-by-letter oracle merges).

## 7. Legacy behavior source used without copying its control path

`adapters/vision.py` (`UntrustedVisionBoundary`) and
`core/journal.py` (`DurableJournal`) are reused as libraries, as
in v0.1–v0.3. The word comparison uses Levenshtein distance, a
standard algorithm, implemented here with an early-exit
single-row DP — no external implementation was copied. The
line-grouping idea (rejoin fragments into lines before
comparing) follows the OCR-consistency idea in PhantomLint
(arXiv:2508.17884), whose fixtures are data for the re-run on
the Dev VM only, never imported here. No code was copied from
PhantomLint.

## 8. Temporal-transfer evidence

No relevant historical checkpoint exists for Enigma — there is
no prior Enigma diff in this repo to replay against, and v0.3
is the baseline this change is measured against directly (its
tests pass unmodified except the two version pins, and the 36-doc
re-run in §4 is the before/after comparison). That boundary is
stated explicitly; no temporal proof is manufactured. The
reusable lesson that does transfer is the v0.3 run's own finding
— mid-word fragments are the dominant remaining false-positive
source — which is now implemented and pinned by the new tests
in this change.
