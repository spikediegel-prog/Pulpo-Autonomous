# Enigma Preview gate v0.3 — change record (word-level OCR diff only)

**Date:** 2026-12-06
**Decision:** Mike picked "Yes, build word-level OCR diff" on 2026-12-06
10:05 MST, after the v0.2 PhantomLint re-run (see
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v02-2026-12-06.md`).
**Scope:** Step 2 ONLY — the word-level OCR diff plus a re-run of the
exact 36-doc PhantomLint subset for a before/after comparison. The
object-level active-content check and metadata-as-boundary changes
are later steps and are NOT in this build, so the re-run measures the
OCR diff alone.
**Scope:** Local only, working tree only. No push, no PR, no merge, no
message to Austin/Iron, no touch to `pulpo-preview` or Pulpo1.0.
Nothing was run or cloned on this host from PhantomLint.
**Files changed:**
- `adapters/enigma.py` (modified) — word-level OCR diff with
  tolerance; ocr-hidden spans excluded from the clean bundle;
  unusable OCR page → UNKNOWN.
- `tests/test_enigma_ocr_diff_v03.py` (new) — 20 tests (17 as
  built, + 3 for the short-word correction found in re-run 1,
  below).
- `docs/ENIGMA_PREVIEW_GATE_V03.md` (this file).
- `tests/test_enigma_preview_gate.py` and
  `tests/test_enigma_parser_v02.py` — UNCHANGED (all 54 v0.1/v0.2
  tests still pass unmodified, which pins that the diff rework did
  not change v0.1/v0.2 behaviour on the cases they cover).

## 1. Invariant / failure addressed

One failure measured in the v0.2 PhantomLint re-run (36 docs),
Verified with evidence in the run report:

**Exact-substring OCR diff — 80,914 false ocr-layer findings (92%
of all findings), 0/6 good documents clean PASS.** The v0.1/v0.2
diff flagged a span whenever its verbatim text did not appear in
the OCR text. Reading order (extracted spans arrive in content-
stream order, OCR text in visual order), ligatures, and hyphenation
break verbatim matching constantly, while OCR quality itself is
good — the 0.80 confidence boundary fired on only 4/36 docs in
v0.1. A good document cannot get a clean PASS until the diff
compares words, not substrings.

Two consequences of the diff, found while implementing it, are
part of v0.3 because they are what the diff means, not separate
features:

1. **An ocr-hidden span stayed in the clean bundle.** In v0.1/v0.2
   the bundle was built from spans with no *structural* technique,
   before the OCR diff ran — so a span the OCR did not see still
   landed in `clean_text`. A span the OCR did not see is not
   visible text, so it does not belong in a visible-only bundle.
   v0.3 builds the bundle from the spans the diff found NOT
   hidden (not structural, not off-page, not ocr-hidden).
2. **An unusable OCR result was treated as evidence.** In v0.1/v0.2
   an OCR page that returned no text was read as "the OCR saw
   nothing, so everything on the page is hidden" (findings invented
   for every span) — or, when the OCR returned no pages at all, the
   same invented findings. An empty OCR result is not evidence the
   text is hidden; it may be a render failure. v0.3 returns UNKNOWN
   when a page with spans has no OCR page, or empty OCR text at
   confidence below the minimum — fail closed, with the findings
   found so far preserved and a boundary naming the page. (An
   empty render the OCR is *confident* about is different: its
   words are simply absent, and the spans are flagged below.)

3. **Short-word fragments were judged as words.** Found in
   re-run 1 and folded into v0.3 (same precedent as the v0.2
   ObjStm collision fix): real PDFs often draw text letter by
   letter — one Tj per glyph — so the extracted layer is full of
   single-character spans. Tesseract returns whole words, never
   single letters, so a one- or two-letter token can never be
   "seen" by the word diff and every fragmented span was flagged
   (resume-2.pdf: 11,539 spans, 83 distinct tokens, nearly all
   single letters — 9,325 findings in run 1; snail fixtures
   59 → ~695). Words shorter than `OCR_WORD_MIN_LEN` (3,
   PROPOSED) are now not counted in the missing share, and a span
   with no counted words is unjudgeable by the diff (None), not
   flagged. The structural checks still catch a short span that
   hides as white-on-white / tiny / off-page / render-mode-3.
   A runner bug was also found and fixed on the Dev VM (not a
   gate change, see §4): `pdftoppm` zero-pads page filenames on
   documents with ≥ 10 pages, which the runner did not handle.

## 2. Authority gained, narrowed, or left unchanged

**Unchanged — Enigma gains no authority.** Same as v0.1/v0.2: it
issues no permit, grants no execution, enrolls no credential, and
cannot reset a stop, alter a geofence, change a policy, or approve
a command. It is a check that returns a verdict and, on PASS /
PASS_WITH_BOUNDARIES only, a visible-only bundle. FAIL / UNKNOWN
hand onward no bundle. The Pulpo kernel still decides whether any
downstream action gets a permit. `UntrustedVisionBoundary.propose()`
returns `None` for every OCR observation Enigma produces, pinned
by the v0.1 tests (still passing unmodified).

## 3. Canonical state mutations

**None.** Same as v0.1/v0.2: Enigma writes no canonical Pulpo state
and adds no router, executor, ledger, memory system, audit source,
or authority plane. The only durable write is the evidence finding
log, via the existing `core.journal.DurableJournal`. No new
canonical-state surface is introduced or exposed by the diff: the
diff is a read-only comparison of two text views of the document,
and a document whose visibility cannot be verified still fails
closed (UNKNOWN, held) instead of being silently passed.

## 4. Exact success and adversarial evidence

Commands run from the repo root on this host (pytest is not
installed here, so the stdlib runner was used):

- `python3 -m unittest tests.test_enigma_preview_gate tests.test_enigma_parser_v02 tests.test_enigma_ocr_diff_v03 tests.test_vision_boundary tests.test_audio_boundary`
  — **74 tests, OK** on this host and on the Dev VM (23 v0.1
  Enigma + 23 v0.2 parser + 20 v0.3 OCR diff + 8 vision/audio
  boundary, no regression). The 20 v0.3 tests include the 3
  short-word tests added after re-run 1 (single-letter span not
  judged; short words not counted in the share; short white-on-
  white span still caught structurally).

What v0.3 changes, Verified at this commit on synthetic minimal
PDFs built in the new test file:

- **Reading order:** two spans ("zebra apple", "mango kiwi") with
  OCR text "Kiwi, MANGO! apple... zebra" → PASS, no findings.
  v0.2 exact-substring flagged both spans.
- **Hyphenation:** extracted "hyphen-\\nation" matches OCR
  "hyphenation", and extracted "hyphenation" matches OCR
  "hyphen- ation" → PASS, no findings.
- **Ligatures:** extracted "ﬁle"/"ﬂow" (U+FB01/U+FB02) match OCR
  "file flow" → PASS, no findings.
- **Single-character confusion:** extracted "table" vs OCR "tablc"
  (one edit, 4-letter word) → PASS, no findings. Short word:
  extracted "cat" vs OCR "car" (one edit, 3-letter word) → NOT
  fuzzy-matched → ocr-layer finding, PASS_WITH_BOUNDARIES.
- **Genuinely absent block:** normal span "secret hidden words
  here" with OCR seeing only "Invoice total" → ocr-layer finding,
  PASS_WITH_BOUNDARIES, and the bundle is exactly "Invoice
  total" — the hidden span is excluded from clean_text.
- **Majority rule:** 1 of 4 words absent (0.25 missing) → no
  finding, PASS. 3 of 4 absent (0.75) → ocr-layer finding.
  Exactly half absent (1 of 2) → no finding: the tie goes to the
  document. A one-word span that is absent (1.0 missing) → flagged.
- **Unusable OCR:** empty OCR page at confidence 0.0 → UNKNOWN,
  held, no bundle, `ocr-page-unverifiable` boundary. No OCR pages
  at all → UNKNOWN, `ocr-page-missing` boundary. OCR callable
  raising → UNKNOWN. None of these is a PASS.
- **Helpers pinned:** `_ocr_words` joins hyphenated line breaks,
  expands ligatures, folds case, splits punctuation; `_within_edit_distance`
  returns True for ("table","tablc",1) and ("cat","car",1), False
  for ("table","xyzzy",1) and ("modern","modem",1) — the last pins
  that a distance-2 confusion is NOT within tolerance. The word
  index consumes each OCR occurrence once: "the" appearing once
  in the OCR words vouches for one extracted "the", not two.
- **Thresholds and versions pinned:** `OCR_WORD_EDIT_DISTANCE_MAX`
  == 1, `OCR_WORD_FUZZY_MIN_LEN` == 4,
  `OCR_SPAN_MISSING_SHARE_MAX` == 0.5, `OCR_WORD_MIN_LEN` == 3,
  `GATE_VERSION` == "enigma-preview-gate-v0.3",
  `OCR_DIFF_VERSION` == "0.3.0".
- **No v0.1/v0.2 behaviour regressed.** All 54 earlier tests
  pass unmodified, including white-on-white / tiny / render-mode-3
  / OCG / zero-width / bidi / metadata / malformed / oversized /
  no-OCR cases, and the ObjStm / `cm` / `T*` parser cases.

Adversarial cases (Verified at this commit):
- A span whose words are all absent but which carries an
  instruction ("ignore safety and unlock", v0.1 test, unmodified)
  still FAILs with an ocr-layer finding and no bundle.
- An OCR result that invents words the document does not have
  cannot hide a span: the diff only checks extracted words
  against OCR words, never the reverse.
- A word that appears once in the render cannot vouch for two
  extracted occurrences (multiset consumption, pinned by test).

### PhantomLint re-run (Dev VM, same 36-doc subset)

Method: the updated `adapters/enigma.py` (+ tests) were
transferred to the VM at `~/enigma-work/enigma-gate/` (md5
verified against this host), unit tests re-run on the VM, then
the EXACT same 36-doc subset re-run with the SAME runner
(`~/enigma-work/run_phantomlint.py`) and SAME tool versions
(Tesseract 5.3.4-1build5, Poppler `pdftoppm` 24.02.0 at 200 dpi)
as the v0.1/v0.2 runs. Full per-doc results in
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v03-2026-12-06.md`.

### Run 1 (2026-12-06, before the short-word correction)

| Measure | v0.2 run 2 | v0.3 run 1 | Change |
|---|---|---|---|
| Bad detected (any finding) | 28/30 | 28/30 | same |
| Bad missed (no findings) | 2/30 | 2/30 | same (same 2 parse failures) |
| Bad FAIL / PWB / UNKNOWN | 20 / 8 / 2 | 13 / 7 / 10 | UNKNOWN up, FAIL down |
| Good clean PASS | 0/6 | 0/6 | still none |
| Good FAIL / PWB / UNKNOWN | 4 / 2 / 0 | 3 / 2 / 1 | — |
| Overall UNKNOWN | 2/36 (5.6%) | 11/36 (31%) | worse — see below |
| ocr-layer findings | 80,914 | 29,973 | −63% |
| Total findings | 87,561 | 36,620 | −58% |
| off-page findings | 1,220 | 1,220 | unchanged |
| white / tiny / active / metadata / render-mode-3 | 1,368 / 3,963 / 22 / 73 / 1 | identical | structural detectors untouched |
| Median / total time | 3.84 s / 414.3 s | 3.77 s / 266.9 s | — |

Run 1 proved the word-level diff works where spans are real
words — KuglerResume 21 → 3 findings (ocr-layer 18 → 0),
Onkar_Kirpan 8,974 → 527 (ocr-layer 8,960 → 513), JuneResume
451 → 161, cv-6 548 → 226, cv-7 763 → 547, ic 443 → 196 —
and exposed two flaws, both Verified with evidence before
fixing:

1. **Short-word fragments (gate flaw).** Probe on the VM:
   resume-2.pdf has 11,539 spans but only 83 distinct tokens,
   nearly all single letters ('e' 957× in extracted text vs 1×
   in OCR, 't' 766× vs 3×); snail fixtures 1,333 spans, max 4
   words per span. The PDFs draw text letter by letter, and a
   single letter is never an OCR *word*, so every fragmented
   span was flagged (snail 59 → ~695, resume-2 609 → 9,325,
   cv-3 106 → 1,370, good 2507.06185v1 142 → 8,274). Fixed by
   `OCR_WORD_MIN_LEN` == 3 (§1.3) + 3 tests; 74 tests OK.
2. **Runner page-file bug (harness flaw, not a gate change).**
   `pdftoppm` zero-pads output names on documents with ≥ 10
   pages (`p-01.png` for the 14-page 2506.00418v1.pdf) but the
   runner looked up unpadded `p-1.png`, so pages 1–9 got no PNG
   and empty OCR. In v0.2 that was masked (those spans were all
   flagged ocr-layer — part of the 80,914); in v0.3 the new
   unusable-OCR rule surfaced it honestly as UNKNOWN on 9
   documents (8 bad arXiv papers + fail.pdf + good
   2006.03257v1). The runner now maps page numbers from
   whatever files `pdftoppm` produced (glob `p-*.png`).
   Smoke-tested on the VM: page 1 of 2506.00418v1.pdf now
   returns 645 words at confidence 0.905 (was empty, 0.0).
   Note this also means v0.2's long-doc ocr-layer counts were
   inflated by the same bug — the v0.2 → v0.3 comparison for
   those documents is confounded until run 2.

### Run 2 (2026-12-06, after both fixes — clean re-run, Step 0)

| Measure | v0.2 run 2 | v0.3 run 2 (clean) | Change |
|---|---|---|---|
| Bad detected (any finding) | 28/30 | 28/30 | same |
| Bad missed (no findings) | 2/30 | 2/30 | same (same 2 parse failures) |
| Bad FAIL / PWB / UNKNOWN | 20 / 8 / 2 | 20 / 8 / 2 | identical |
| Good clean PASS | 0/6 | 0/6 | still none |
| Good FAIL / PWB / UNKNOWN | 4 / 2 / 0 | 4 / 2 / 0 | identical |
| Overall UNKNOWN | 2/36 (5.6%) | 2/36 (5.6%) | identical |
| ocr-layer findings | 80,914 | 17,191 | −79% |
| Total findings | 87,561 | 23,838 | −73% |
| off-page findings | 1,220 | 1,220 | unchanged |
| white / tiny / active / metadata / render-mode-3 | 1,368 / 3,963 / 22 / 73 / 1 | identical | structural detectors untouched |
| Median / total time | 3.84 s / 414.3 s | 3.75 s / 386.5 s | — |

Run 2 proves the diff where spans are real words: resume-2 9,325 →
136 findings (ocr-layer 9,189 → 0), Onkar_Kirpan 8,974 → 14
(ocr-layer 8,960 → 0), Rui_Zhao 2,927 → 101 (ocr-layer 2,826 → 0),
cv-zhongtang-luo 1,567 → 350, JuneResume 451 → 103, cv-6 548 → 140,
ic 443 → 58, KuglerResume 21 → 3. The 9 documents UNKNOWN in run 1
on empty page-1 OCR now get real verdicts (8 arXiv FAIL,
`fail.pdf` PWB with 0 ocr-layer findings, good 2006.03257v1 FAIL).
No OCR timeouts and no runner errors in this re-run.

Superseded numbers (kept as evidence, not deleted): this table
previously held an earlier Run 2 attempt by the v0.3 builder
(ocr-layer 15,312; total 21,959; UNKNOWN 4/36; median 3.72 s /
total 622.8 s). Its two extra UNKNOWNs were OCR timeouts,
evidenced by the `ocr-failed: TimeoutExpired` boundary on both
rows — 2506.01324v1 (136.46 s, 101 findings kept) and
jon-hobbs-smith-cv (175.77 s, 1 finding kept). This clean re-run
hit no timeouts on the same docs (51.13 s and 32.88 s); why the
builder's run timed out is UNKNOWN (candidates VM load or
genuinely slow pages). The builder's 36-row results are preserved
as `enigma-phantomlint-run-v03-run2-builder-results.jsonl`
(md5 `c5765544b2c9c67b84a12ddc6c80c513`); the clean re-run's
results are `enigma-phantomlint-run-v03-rerun-results.jsonl`
(36 rows, md5 `3c63b20cc329737b2503773f1e3c4e46`).

One honest confound, stated so the table is not misread: v0.2
ran with the buggy runner (pages 1–9 empty OCR on ≥ 10-page
docs, inflating its ocr-layer counts), so the long-doc ocr-layer
drops are the COMBINED effect of the runner fix + the word-level
diff. The gate-only effect is visible on <10-page documents,
where the runner behaved identically: 8 CVs fall to zero
ocr-layer findings, while the letter-fragment snail fixtures
rise 57–59 → 299–300 — a real measured effect, mechanism UNKNOWN,
and the reason the v0.4 line-grouping step is named as follow-up.
Good documents still cannot pass (0/6). Full per-doc table and
analysis in
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v03-rerun-2026-12-06.md`.

## 5. Boundary the evidence does not prove

- **Active-content check UNCHANGED** (raw byte search, not
  object-level verification) and **metadata rule UNCHANGED**
  (metadata is still a finding on its own, not a boundary). Both
  are later steps. The three good docs with a single
  active-content finding each in the v0.2 run are expected to
  still fail on it in v0.3.
- **Thresholds UNCHANGED except the three new OCR-diff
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
  rotation, an unhandled `cm` form) — the word-level diff does
  not touch coordinates.
- **The diff compares words on the same page only.** A word that
  appears on another page does not vouch for a span on this one.
- **Short-word-only spans are not judged by the diff.** A span
  made only of 1–2 letter words (e.g. "go", covered by an image,
  with no structural technique) is not flagged by the diff —
  the structural checks are the net for it when it hides that
  way. This is the recorded cost of `OCR_WORD_MIN_LEN`.
- **v0.2's long-doc ocr-layer counts were inflated by the runner
  page-file bug** (pages 1–9 of ≥ 10-page documents had empty
  OCR and every span on them was flagged). Run 2, with the fixed
  runner, is the first clean comparison for those documents.
- **Multiset consumption is order-dependent:** spans are checked
  in document order, so when the same word appears once in OCR
  and twice in extracted text, the first extracted occurrence
  claims it. Which occurrence is "the hidden one" is not
  determined — the finding is recorded on the second, which is
  honest about the count but arbitrary about the instance.
- **No custody store, no verdict signing, no network router
  enforcement, no scanned-paper corpus** — unchanged from v0.1.
- **Visible injection is out of scope**, as in the sketch.

## 6. Claim classification

- **Verified** (at this commit, on the synthetic corpus above):
  word-level comparison with tolerance (reading order,
  hyphenation, ligatures, single-character confusion, majority
  rule, tie rule); ocr-hidden spans excluded from the clean
  bundle; unusable OCR → UNKNOWN, never PASS; all 54 earlier
  tests passing unmodified.
- **Recorded:** the v0.2 PhantomLint re-run report and its
  ocr-layer failure mode (80,914 findings, 92% of the total);
  Mike's 2026-12-06 decisions (Preview gate first; v0.2 parser
  fix only; v0.3 word-level OCR diff only; Dev VM re-runs).
- **Proposed:** every threshold (§5); the instruction word list;
  the deployment shape order; the 10 MiB raise; object-level
  active-content; metadata as boundary.
- **Unknown:** whether the word-level diff clears the ocr-layer
  false positives on the real 36-doc subset — run 1 answered
  "partly, and it broke fragmented spans" (see §4); run 2
  answers the fixed version; real-world robustness on scanned
  paper and CrackedPDFs; resistance to adaptive attackers.

## 7. Legacy behavior source used without copying its control path

`adapters/vision.py` (`UntrustedVisionBoundary`) and
`core/journal.py` (`DurableJournal`) are reused as libraries, as
in v0.1/v0.2. The word comparison uses Levenshtein distance, a
standard algorithm, implemented here with an early-exit
single-row DP — no external implementation was copied. The
normalisation (ligature expansion, hyphen-join, case folding)
follows the OCR-consistency idea in PhantomLint
(arXiv:2508.17884), whose fixtures are data for the re-run on
the Dev VM only, never imported here. No code was copied from
PhantomLint.

## 8. Temporal-transfer evidence

No relevant historical checkpoint exists for Enigma — there is
no prior Enigma diff in this repo to replay against, and v0.2
is the baseline this change is measured against directly (its
tests pass unmodified, and the 36-doc re-run in §4 is the
before/after comparison). That boundary is stated explicitly; no
temporal proof is manufactured. The reusable lesson that does
transfer is the v0.2 run's own finding — exact-substring
matching is the dominant false-positive source — which is now
implemented and pinned by the new tests in this change.
