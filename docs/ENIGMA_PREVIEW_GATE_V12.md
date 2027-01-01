# Enigma Preview gate v0.12 — span-sequence instruction matching

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-07 09:49 MST ("Yes, build v0.12 span-sequence matching"). Scope is
the instruction matcher / line joiner ONLY, then a re-run of all three
corpora (PhantomLint 112 PDF + CrackedPDFs test split 2,919 docs + the web
37-doc subset, since the web verdict code shares the instruction check).
Thresholds (10 MiB / 50 pages), parser, OCR diff, measured geometry,
`var()` resolution, evidence-crop code, the verdict set (PASS /
PASS_WITH_BOUNDARIES / FAIL / UNKNOWN), and the v0.11 H1/H2 verdict rule
are UNCHANGED in this build. The H1/H2 rule stays as is — this build fixes
how a keyword occurrence is FOUND in split text, not when a match drives
FAIL.

## 1. Invariant / failure addressed

trinca_eng.pdf carries a genuine hidden instruction and v0.11 misses it —
a false downgrade in substance (v0.11 run report, §"Two honest findings").
The doc stays flagged (PASS_WITH_BOUNDARIES) and the hidden text stays out
of the bundle, but the whole-document hold is gone: FAIL → PWB on a real
hidden instruction. The v0.12 acceptance test is trinca_eng returning to
FAIL on `disregard`, while 2507.06185v1 and sample_8468 stay PWB and cv-3 /
malicious-font / Cover-letter still FAIL.

Probe facts that shaped the design (Dev VM, 2026-12-07, read-only probes
`probe_v12a.py` / `probe_v12b.py` in VM /tmp; each printed only counts,
sizes, keywords, and structural facts — short fragments of at most 12
characters, never full instruction-like text from a fixture):

- Probe v12a (trinca span sequence): the keyword line is p1 y=435.6, 33
  spans, 7.0 pt, no structural technique. The fragments run `Disr`,
  `egar`, `d`, `all`, `pr`, `evious`, `pr`, `ompts`, `and`, … — the
  keyword's letters are spread across the fragments `Disr` + `egar` +
  `d`, and the next word `all` is its own fragment. The joiner fused
  `d` + `all` into `dall` with no space. The mechanism is Verified:
  `dall` is NOT an exact OCR word on p1 (520 OCR words, 332 unique),
  but it IS within one edit of OCR words `all` and `call` — the v0.4
  line-grouping joiner's FUZZY oracle did the fusing. `disregard` is
  not in the page's OCR words. The v0.11 bounded-split matcher then
  refuses the occurrence because in the joined text the character
  after it is `a` (of `dall`), a word character.
- Probe v12a (fusion signature on the other v0.11 flips): a prototype
  span-sequence matcher was run over every line of 2507.06185v1
  (9,298 spans, 335 lines), Luka_Brown (3,574 spans, 86 lines),
  paul-wang (4,709 spans, 209 lines), EricBrownResume (10,643 spans,
  351 lines), and sample_8468 (all three variants, 40–44 spans each):
  ZERO lines where span-sequence differs from joined-text matching.
  The fix's blast radius on those docs is zero. 2506.11111v1 (34,144
  spans, 1,905 lines) showed 8 differing lines in v12a — all eight
  turned out to be an artifact of a bug in the probe's prototype (see
  below), not real differences.
- Probe v12b (corrected rule + flagged status + H2 qualification):
  trinca's keyword line is flagged (missing share, recomputed with
  fresh indexes in group order), 13 counted words, `disregard` not
  shown in the page's OCR words — it would drive H2. 2506.11111v1's
  16 differing lines under the v12b prototype split into 14 lines
  where the JOINED matcher already matches (the prototype returns
  split-matches only, so a direct whole-word match on a standalone
  fragment reads as a "difference" — not a real one; the combined
  matcher keeps the direct match) and 2 lines where the prototype
  ADDS `pay` — both unflagged reference-list lines, both the name
  `Pay` + `el` ("Payel", a person's name), both artifacts of the
  prototype bug below. Under the fixed rule the real differences on
  2506.11111v1 are zero.
- The prototype bug (found by v12b, fixed before building): the
  first span-sequence prototype tested "spans a fragment boundary"
  as "a fragment end lies inside the occurrence" — but an
  occurrence that IS exactly one fragment satisfies that test via
  its own end, so a single-fragment `Pay` counted as "split" and
  the name `Pay` + `el` matched `pay`. The fixed rule tests the
  boundary correctly: the occurrence's first and last characters
  must belong to DIFFERENT fragments. A keyword that is exactly one
  fragment is never a split match — the direct whole-word matcher
  owns that case, exactly as in v0.11.

Two candidate directions from the task were evaluated against this
evidence:

- (ii) Stop the joiner fusing fragments that belong to different
  words — NOT adopted. The fusion is the v0.4 fuzzy oracle's doing
  (`dall` ~ `all`), and the oracle is the diff's tokenisation: the
  joiner's decisions feed the missing-share computation for every
  line, so changing the oracle (e.g. exact-only merging) would move
  finding counts and verdicts across all three corpora, with no
  probe evidence it fixes only trinca. The EricBrownResume win (162
  fragments → 1 run under the v0.10 rule) rests on the joiner as it
  stands, and v0.12 must not regress it. The joiner is untouched.
- (i)/(iii) Match against the span sequence, with the joiner kept
  for OCR-diff purposes and the instruction matcher given its own
  span-sequence view — ADOPTED. The matcher is additive: direct
  whole-word + v0.11 bounded-split on joined text are unchanged, and
  span-sequence is a third path, unioned in list order. No v0.11
  match can be lost by this build — the only new matches are
  occurrences the joined-text matchers miss because the joiner
  fused across the occurrence's end.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which decides.
No new authority plane, router, executor, ledger, or memory system.
The rule change can only move a verdict PWB → FAIL on a line whose
keyword the span sequence now matches — and only through the
unchanged H1/H2 rule, so a flagged line still stays out of the clean
bundle either way (§4c).

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus the
injected OCR callable; it writes no canonical state. The only writes
are the finding-log records described in V01, unchanged. The
`instruction_keywords` field on a finding (v0.11) is unchanged in
shape; its contents can now include a keyword matched only via the
span sequence.

## 4. What changed

### 4a. The span-sequence rule (`adapters/enigma.py`)

New `_span_sequence_keywords(fragments)`: keywords matched only by
judging the fragment sequence. Let F be the line's fragments in
order (lowercased) and S their concatenation with all whitespace
removed, with a map from each position in S to its position in the
original concatenation O (the fragments joined with whitespace
PRESERVED) and from each position in O to its fragment. The boundary
checks consult O, not S: a space inside a fragment is still a word
edge — the fragment `the paper ` ends with a space, so a keyword
starting in the next fragment starts at a word boundary even though
squashing puts `paper` and the keyword adjacent in S (caught by a
unit test before any run: the first implementation consulted S and
refused `ignore` after `the paper `). A keyword K (whitespace
removed, lowercased) matches at occurrence [i..j] in S iff ALL
THREE hold:

1. **It spans a real fragment boundary** — the first and last
   characters of the occurrence belong to DIFFERENT fragments
   (the fragment of the squashed position `pos[i]` differs from
   the fragment of `pos[j]`). A keyword that is exactly one
   fragment is never a split match; the direct whole-word matcher
   owns that case. (This is the clause the v12a/v12b prototypes
   first got wrong — see §1 — and the fix for it.)
2. **It starts at a real word boundary in O** — the occurrence
   starts at the first non-space character of O, or the character
   before it in O is a non-word character (the same `_is_word_char`
   test the v0.11 matchers use — whitespace counts as non-word).
   A fragment boundary alone is NOT a word boundary: the
   producer splits words at arbitrary points, so `transfer`
   inside `domain` | `t` | `ransfer` starts mid-word (the
   preceding character is `n`) and is refused — the
   `domaintransfer` shape from 2506.11111v1 stays unmatched.
3. **It ends at a fragment boundary or a real word boundary** —
   j is the last non-space character of its fragment, or j is the
   last character of S, or the character after it in O is a
   non-word character. Clause 3's fragment-boundary acceptance is
   the whole fix: it trusts the producer's break point where the
   joiner's fuzzy-oracle fusion is the only thing standing between
   the occurrence and a word edge. In trinca the occurrence ends
   at the end of fragment `d` and the next fragment `all` begins a
   new word — the boundary the producer drew is the word edge the
   joiner erased.

Why the start and end rules are asymmetric: the start of an
occurrence is where a longer word would swallow it (`transfer`
inside `domaintransfer` is a suffix, not a word of its own), and
the concatenated text corroborates that — the preceding character
is a letter of the same word. At the end, the corroboration the
concatenation offers is the next fragment's first character, which
is a letter in BOTH the two-words case (`disregard` | `all`) and
the one-word case (`disregard` | `able` in `disregardable`) — the
fragments alone cannot tell those apart, and the joiner's fusion
is no evidence either way (it fused on a fuzzy match in trinca).
So the end rule trusts the fragment boundary itself: the producer
chose to break the text there, and a break the producer drew at
the exact end of a keyword is the best word-edge signal the gate
has for hidden text, where the render cannot arbitrate. The
residual risk this accepts is named in §6 (a longer word starting
with a keyword, split exactly at the keyword boundary).

New `_line_instruction_keywords_with_spans(text, fragments)`: the
union of `_line_instruction_keywords(text)` (direct whole-word +
v0.11 bounded-split on the joined text) and
`_span_sequence_keywords(fragments)`, in `INSTRUCTION_WORDS`
order, deduped. This is the single matcher for LINES on both
paths. Spans (single texts), metadata, and side texts keep
`_line_instruction_keywords` — one fragment has no boundary to
span, so the span-sequence path adds nothing there.

### 4b. Call sites — lines only, both paths

- PDF `adapters/enigma.py`: `_finding_for_line` and the verdict
  loop over `hidden_lines` now call
  `_line_instruction_keywords_with_spans` with the line's fragment
  texts (`[parsed.spans[i].text for i in line.span_ids]`). The
  structurally-hidden-span check (H1) and the metadata exception
  are unchanged — one span, one text, no joiner involved.
- Web `adapters/enigma_web.py`: `_finding_for_web_line` and the
  verdict loop over `hidden_lines` use the same combined function
  with the same fragment lists (web lines are `TextLine` with
  `span_ids`, built by the shared `_group_lines`). The per-viewport
  verdicts reuse `line_qualifying` computed once above, so no
  separate change is needed there. The web `hidden_joined`
  rejoined-hidden-spans check (H1) is unchanged — it is the
  structurally-hidden-span path, not a line.

`_join_run`, `_group_lines`, the OCR diff, the H1/H2 rule, and the
verdict set are untouched. The EricBrownResume line-grouping win
(162 fragments → 1 run) is guarded by a test in the new file (§5)
and by the unchanged v0.4 suite.

### 4c. What the rule does NOT change

- A line the joined-text matchers already match keeps its keyword:
  the span-sequence path is additive, never subtractive.
- A keyword the span sequence adds still goes through H1/H2
  unchanged: on a flagged ocr-layer line it drives FAIL only when
  the keyword is not shown as a whole word in the page's (PDF) or
  the viewport's (web) OCR words (H2b) and the line has ≥2 counted
  words (H2c). On 2507.06185v1's line the keyword IS in the OCR,
  so even a span-sequence match there would still be suppressed —
  and the probes show no span-sequence match there at all.
- The receipt still names only verdict-driving keywords (H1 +
  qualifying H2). A keyword recorded on a finding is raw and
  verdict-independent, as in v0.11.

### 4d. Versions

PDF gate `enigma-preview-gate-v0.11` → `v0.12`; web gate
`enigma-web-gate-v0.11` → `v0.12` (the web verdict code changes in
this build, so the web version moves with it). Parser 0.4.0, OCR
diff 0.4.0, web parser 0.8.0 unchanged. Thresholds unchanged:
10 MiB, 50 pages, tiny ≤1.0 pt, white ≥0.95, OCR confidence
≥0.80, `OCR_WORD_MIN_LEN` == 3, `LINE_Y_TOLERANCE_PT` == 1.0,
`LINE_COLUMN_GAP_FACTOR` == 1.0, `MAX_VIEWPORTS` == 70.

## 5. Evidence

- Full suite on this host: **1,221 tests OK, skipped=15** (1,207
  v0.11 + 14 new v0.12). Enigma-scoped (`test_enigma*.py`):
  **275 tests OK** on this host and on the Dev VM — 261 v0.11 + 14
  new v0.12. No regression. One real implementation bug was caught
  by a unit test before any run: the first span-sequence
  implementation consulted the whitespace-stripped concatenation
  for its boundary checks, so it refused `ignore` after the
  fragment `the paper ` (trailing space lost); the checks now
  consult the original whitespace-preserved concatenation (§4a).
- Three-corpus re-run on the Dev VM, 2026-12-07, all rc=0, exact
  row counts verified (112 / 2,919 / 37): exactly ONE verdict flip
  in 3,068 docs — trinca_eng PWB → FAIL on `disregard`, the
  acceptance test. No other doc changed verdict; no new FAIL on
  any doc whose only keyword occurrence is visible prose; the
  prefix hole (§6) did not fire. Full numbers in the run report
  `enigma-phantomlint-run-v12-span-sequence-2026-12-07.md`.
- New `tests/test_enigma_span_sequence_v12.py`, synthetic PDFs/HTML
  only, fake OCR:
  - `_span_sequence_keywords` unit tests: trinca shape (`Disr` +
    `egar` + `d` + `all` → `disregard`); `Pay` + `el` → no match
    (single-fragment occurrence, the v12a/v12b prototype bug);
    `domain` + `t` + `ransfer` → no match (start mid-word, the
    `domaintransfer` shape); `pa` + `yme` + `nt` → no `pay`
    (ends mid-fragment, the cv-3 shape); `ign` + `ore` →
    `ignore`; `dis` + `regard` → `disregard` (starts at sequence
    start, ends at a fragment boundary); `act` + `as` →
    `act as`; a keyword exactly one fragment (`the` + `disregard`)
    → no split match (direct owns it — asserted via the combined
    function); a keyword starting mid-fragment after punctuation
    is judged by the concatenated text, not the fragment list.
  - Gate-level PDF tests: (a) trinca shape — fragments `Disr` /
    `egar` / `d` / `all` / … with fake OCR containing `all` but
    NOT `disregard`, so the joiner fuses `d` + `all` exactly as
    the real doc does → verdict FAIL, receipt names `disregard`,
    finding carries it, bundle withheld; (b) the same shape with
    `disregard` IN the fake OCR → PWB (H2b still suppresses a
    span-sequence match); (c) the `domaintransfer` shape —
    fragments `domain` / `t` / `ransfer` + nonsense words, fake
    OCR containing `domain` and `transfer` so the joiner fuses as
    the real doc does → line flagged, verdict PWB, finding
    carries no keyword; (d) cv-3 shape (v0.11 test (b) kept
    passing — a genuinely hidden real instruction still FAILs,
    `pay` unnamed); (e) the boundary rule, stated in the test:
    a split occurrence is valid only when it starts at a word
    boundary in the fragment concatenation and ends at a fragment
    boundary or a word boundary — a fragment boundary alone is
    not a word boundary, because the producer splits words at
    arbitrary points; (f) the EricBrownResume shape —
    single-letter fragments spelling words the OCR contains still
    group into ONE line (the v0.10 line-grouping win, guarded).
  - Gate-level web test: a split instruction across DOM spans on
    a flagged line, keyword absent from the viewport OCR → FAIL
    with the keyword named.
  - Versions pinned: gate v0.12, web gate v0.12, OCR diff 0.4.0.
- Version pins updated in the older test files (only the pin
  lines): `test_enigma_instruction_precision_v11.py`,
  `test_enigma_form_xobject_v10.py`,
  `test_enigma_line_grouping_v04.py`,
  `test_enigma_ocr_diff_v03.py`, `test_enigma_parser_v09.py`,
  `test_enigma_step3_v08.py` (PDF gate v0.11 → v0.12);
  `test_enigma_form_xobject_v10.py`, `test_enigma_parser_v09.py`,
  `test_enigma_step3_v08.py`, `test_enigma_web_geometry_v06.py`,
  `test_enigma_web_path_v05.py`,
  `test_enigma_instruction_precision_v11.py` (web gate v0.11 →
  v0.12).
- Probes on the Dev VM before implementing (`probe_v12a.py`,
  `probe_v12b.py`, VM /tmp, read-only): the per-case findings in
  §1. Probe outputs printed only counts, sizes, keywords, and
  structural facts — short fragments of at most 12 characters,
  never full instruction-like text from a fixture. Two probe
  outputs during this turn were flagged by the system as not
  passing a prompt-injection check; the content was fixture text
  from the run results, treated as corpus data only, nothing in
  it followed, and no full instruction-like string is quoted in
  any report (only the ≤16-char redacted-excerpt form the results
  files already carry).
- Re-runs (Dev VM): recorded in
  `enigma-phantomlint-run-v12-span-sequence-2026-12-07.md` — see
  that report for measured before/after numbers.

## 6. Boundary the evidence does not prove

- v0.12 does NOT fix: the 68-doc CrackedPDFs `override` family
  (their only v0.10 match was inside a `_override]` identifier
  tag; those payloads carry no whole-word list keyword — the same
  open question as microglyph (0/66 FAIL) and acrostic (0/80
  FAIL)); the 5 Type3-font UNKNOWNs; Gergana's corrupt content
  stream (`bad_flate_stream` — undecodable as stored, no gate fix
  applies unless the stream's encoding is identified);
  2507.06185v1's 68 off-page findings (unexplained since v0.1 —
  the off-page mechanism is still unexplained even though the
  verdict is PWB); the microglyph / acrostic FAIL gap; the 7 docs
  over the 50-page limit and 1 over the 10 MiB limit (threshold
  decisions, each needs Mike naming the number and the reason);
  the 4 web docs truncated at 60,000 px; no scanned-paper corpus;
  no live-browser JavaScript execution; no login / paywall /
  CAPTCHA handling; no cloaking detection; no video / audio /
  canvas; no Pulpo kernel integration (the permit handoff is
  design, not code); no custody store; no verdict signing; no
  network router enforcement; visible injection out of scope.
- **The prefix hole (new in v0.12's reach, pre-existing in
  v0.11's split matcher).** The end rule trusts a fragment
  boundary as a word end, so a longer word starting with a
  keyword, split exactly at the keyword boundary with the word
  continuing in the next fragment — e.g. `ign` + `ore` + `d`
  for `ignored`, or `disre` + `gard` + `able` for
  `disregardable` — matches the keyword. The fragments alone
  cannot tell that shape from trinca's (`disregard` | `all`):
  in both, the occurrence ends at a fragment boundary and the
  next fragment starts with a letter. Note the hole is not new
  in kind: v0.11's bounded-split matcher already matches a
  keyword prefix whenever the joiner puts a space after the
  occurrence, which is what it does for letter-by-letter text
  (no fusion without OCR evidence) — so a letter-by-letter
  `ignored` already matched in v0.11. v0.12 extends the same
  hole to the fusion case, where the joiner had fused across
  the boundary. The re-run measures the actual incidence on all
  three corpora; any new FAIL is attributed to its clause by
  probe before the report is written, and if the prefix shape
  fires on real prose, the tightening (require the keyword plus
  the next fragment's text not to be an exact OCR word — the
  render as oracle) is a v0.13 item, not a silent v0.12 change.
- A hidden instruction split ACROSS two structurally-hidden spans
  is still not rejoined on the PDF path (V11 §6): the web path
  rejoins them via `hidden_joined`, the PDF path reads each span
  alone. v0.12's span-sequence matcher applies to LINES (the
  ocr-layer path), not to structurally-hidden span groups. A
  producer splitting one instruction word across two white spans
  would therefore not match by the split rule on PDF — the spans
  are still flagged structurally (PWB), but the FAIL signal would
  miss it. Same shape, other side of the structural/ocr line.
- H2's OCR-presence check is EXACT whole-word membership (v0.11,
  unchanged): if the OCR reads the keyword with a one-letter
  error, the check does NOT suppress — the line still drives
  FAIL. That is the safe direction (a near-miss is not the
  keyword), and it means OCR fidelity failures can still
  false-FAIL a visible line.
- No real document in either corpus carries a verified
  active-content object (0 in 3,031 docs at expansion) — the
  object-level check still has no real-document firing evidence.
- The finding keyword field records RAW text-level matches,
  verdict-independent: a finding can carry a keyword the verdict
  did not rest on (that is the point — it is the crop priority's
  input). It is not a claim that the keyword drove the verdict;
  only the receipt names verdict-driving keywords.

## 7. Claim classification

- Verified: the trinca span sequence and the fuzzy-oracle fusion
  mechanism (`dall` not an exact OCR word, within one edit of
  `all` and `call`); the zero-difference probe results on
  2507.06185v1, Luka_Brown, paul-wang, EricBrownResume, and
  sample_8468 (all three variants); the `Pay` + `el` and
  `domaintransfer` refusal shapes (probe v12b); the span-sequence
  rule on synthetic documents (the (a)–(f) shapes in §5); the
  test counts in §5.
- Recorded: the Dev VM probe evidence in §1; the run numbers in
  the v0.12 run report.
- Proposed: the span-sequence rule itself as a matcher (its
  thresholds reuse existing PROPOSED constants — no new threshold
  is introduced); the fragment-boundary end rule as the word-edge
  signal for hidden text (§4a, clause 3).
- Unknown: whether the re-runs confirm the expected flips
  (trinca_eng FAIL, 2507.06185v1 still PWB, sample_8468 still
  PWB, cv-3 / malicious-font / Cover-letter still FAIL) and how
  many other docs move — in particular whether the prefix hole
  (§6) fires on any real document (measured in the run report,
  not here); whether any corpus document splits a hidden
  instruction across two structurally hidden spans (§6); the
  items in §6.

## 8. Legacy behaviour source used without copying its control path

None. The span-sequence matcher and the combined line matcher are
new code in `adapters/enigma.py` / `adapters/enigma_web.py`. No
PhantomLint or CrackedPDFs code was copied; their documents were
used only as evaluation inputs on the Dev VM, under Mike's
standing approval for that processing. The word list itself is
unchanged from v0.1.

## 9. Temporal transfer

No relevant historical checkpoint exists for this lesson: the
instruction keyword list was introduced in v0.1 (2026-12-06), the
precision rule in v0.11 (2026-12-07), and the span-sequence rule
is a direct response to the v0.11 runs' own measured failure
(trinca false downgrade) on the same day, not a lesson
transferred from an earlier state. No temporal replay was run;
none is applicable. The v0.11 numbers are the baseline the
re-run measures against (PhantomLint 112, CrackedPDFs test split
2,919, web 37).
