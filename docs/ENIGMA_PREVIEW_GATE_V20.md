# Enigma Preview gate v0.20 — whitespace-only spans out of the off-page test

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-09 21:28 MST ("rule whitespace-only spans out of the off-page
test") — the last of the three v0.16 residue items (Jeremy replay,
widths probe, whitespace rule), queued after v0.19 landed. Scope is
the off-page test ONLY, in the PDF gate's `check()`; then a re-run of
all three corpora (PhantomLint 112 PDF + CrackedPDFs test split 2,919
docs + the web 37-doc subset, since the web verdict code shares the
gate and the version constant) plus crops on both. Thresholds
(10 MiB / 50 pages / tiny ≤1.0 pt / white ≥0.95 / OCR confidence
≥0.80), verdict rules, OCR diff, line grouping, measured geometry,
`var()` resolution, evidence-crop code, web gate, the advance model,
and the verdict set (PASS / PASS_WITH_BOUNDARIES / FAIL / UNKNOWN)
are UNCHANGED in this build. S1 (with the v0.18 bound), S2, and S3
are UNTOUCHED. Step 2 (CFF widths source) and the Jeremy epsilon
repair (stream-order tie-break) are SEPARATE decisions and are NOT
folded in.

**Headline, stated first because it decides what this build is:
the rule removes 54 false off-page findings — whitespace that
extends past the page edge is not hidden text — and moves no
verdict anywhere. Re-run evidence: PhantomLint verdicts
byte-identical (FAIL 68 / PWB 35 / UNKNOWN 9), off-page 197 →
143 exactly as the pre-build probe predicted, Luka stays FAIL
on S1 `ignore`, CrackedPDFs byte-identical in substance
(97,846 findings, 0 docs differ), web verdicts byte-identical
(FAIL 26 / PWB 5 / UNKNOWN 4 / PASS 2), full suite green host
(1,372 OK) + VM (426 Enigma-scoped OK).**

## 1. Invariant / failure addressed

v0.19's off-page test judged a span's origin point against the
page box and flagged whatever fell outside it — including spans
whose text is nothing but whitespace. A whitespace-only span past
the page edge is not hidden text: there is no instruction, no
keyword, and nothing for a reader to obey; the finding says only
"whitespace extends past the page edge." The v0.16 report measured
Luka_Brown_Resume's 48 off-page findings as space-only spans —
the whitespace tail at 12.96 pt is measured correctly, and
poppler puts no word past x=560.6 on the page — and the v0.20
pre-build probe (parse-only, gate's own parser, all 3,031 docs)
measured the corpus-wide effect exactly before any code changed:
54 whitespace-only off-page spans on 3 docs, all plain U+0020
space — Luka_Brown_Resume 48, 2407.16803v3 4, fake_snail 2;
CrackedPDFs 2,919 zero; web zero off-page findings of any kind.
Every one of the 54 carries no other technique, so each loses its
only finding. The rule removes the false finding and nothing else.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which
decides. No new authority plane, router, executor, ledger, or
memory system. The change can only remove off-page findings from
whitespace-only spans; it can never manufacture a clean PASS from
a held document — every doc that carried one stays flagged on its
other findings (Luka stays FAIL on S1 `ignore`; 2407 and
fake_snail stay flagged on their genuine off-page findings), and
a whitespace-only span past the edge never carried a keyword.

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus
the injected OCR callable; it writes no canonical state. The
only writes are the finding-log records described in V01,
unchanged — except that the 54 removed findings are no longer
recorded, because they are no longer findings. No new state,
diagnostic or otherwise.

## 4. What changed

### 4a. The rule (`adapters/enigma.py`, PDF gate only)

In `EnigmaGate.check()`, the off-page finding is not emitted for
a whitespace-only span. The span stays in `structurally_hidden`
(and out of `visible_spans`) exactly as before — the rule touches
the off-page test only. That distinction is load-bearing and is
pinned by test: a naive implementation that dropped the span
from the hidden set would break any S1 run the span sits inside
(a run is consecutive hidden spans in stream order; a
newly-visible span between two hidden fragments closes it).
The probe measured Luka's S1 run as containing no whitespace-only
off-page span (`ws_off_inside: []`), so either implementation
keeps Luka FAIL on this corpus — but only the as-built one keeps
S1, line grouping, and the OCR diff byte-identical by
construction on every doc, not just the measured ones.

Definition — `_is_whitespace_only(text)`, Python `str.isspace()`:
the text is non-empty and every character is Unicode whitespace.
The measured corpus contains only U+0020, but the parser can
emit other whitespace through UTF-8/UTF-16BE string decoding or
a `/ToUnicode` CMap (NBSP U+00A0, en/em spaces, ideographic
space, line/paragraph separators, NEL), so the rule is stated
over the full Unicode whitespace set — a producer cannot dodge
it with an NBSP tail. Zero-width space U+200B is NOT whitespace
under this definition (Python agrees) and stays a finding; it is
already its own hiding technique. The empty string is not
whitespace-only under this definition (`"".isspace()` is False),
so an empty-text span past the edge still fires — that shape is
unmeasured and out of scope here.

### 4b. What the rule does NOT change

- No threshold change (10 MiB / 50 pages / tiny ≤1.0 pt /
  white ≥0.95 / OCR confidence ≥0.80), no verdict-rule change,
  no OCR-diff change, no line-grouping change, no advance-model
  change. No web-path change (web gate stays
  `enigma-web-gate-v0.14`). No crop change (crop format stays
  1.3.0). S1 (with the v0.18 bound), S2, S3, the keyword list,
  and the off-page tolerance are untouched.
- Step 2 (CFF widths source) is NOT folded in — separate
  version, after this one.
- The Jeremy epsilon repair is NOT folded in — separate
  decision.
- The OCG phantom-page count (2407: 29 pages for 26) is NOT
  folded in.

### 4c. Versions

PDF gate `enigma-preview-gate-v0.19` → `v0.20`; web gate stays
`enigma-web-gate-v0.14`. Parser 0.4.0, OCR diff 0.4.0, crop
format 1.3.0 unchanged. Thresholds unchanged: 10 MiB,
50 pages, tiny ≤1.0 pt, white ≥0.95, OCR confidence ≥0.80,
`OCR_WORD_MIN_LEN` == 3, `LINE_Y_TOLERANCE_PT` == 1.0,
`LINE_COLUMN_GAP_FACTOR` == 1.0, `MAX_VIEWPORTS` == 70.
No new constants: the rule is a structural exclusion over the
existing off-page test, not a tuned threshold.

## 5. Evidence

**Re-run chain (Dev VM, 2026-12-10 06:41:58Z → 08:24:25Z).**
Five sequential runs, all exit=0: 1/5 PhantomLint 112 plain
(1,305.2 s), 2/5 CrackedPDFs 2,919 (2,012.3 s), 3/5 web 37
plain (766.0 s), 4/5 PDF crops (1,201.8 s), 5/5 web crops
(780.0 s). Chain log `~/enigma-work/enigma-v20-chain.log`.
Results archived on the VM as `results-v20.jsonl` /
`summary-v20.json` in each run directory (web:
`results-web-v20.jsonl` / `summary-web-v20.json`) and pulled
back to this host as `enigma-detector-v20-*`, md5-verified
against the VM archives (see the build report for the full
file/md5 list). Row counts: PDF 112, CrackedPDFs 2,919, web 37,
PDF crops 112, web crops 37.

**PhantomLint PDF 112 — v0.19 → v0.20.**
Verdicts byte-identical: FAIL 68 / PASS_WITH_BOUNDARIES 35 /
UNKNOWN 9 / PASS 0. Zero verdict flips. Bad detected 97/106,
unchanged. Findings 15,555 → 15,499 (−56 = −54 off-page
−2 ocr-layer). Off-page 197 → **143**, exactly the pre-build
probe prediction (197 − 54). OCR-layer 6,475 → 6,473 (−2).
Per-doc changes (5 docs only):

| doc | verdict | findings | off-page |
| --- | --- | --- | --- |
| Luka_Brown_Resume.pdf | FAIL → FAIL | 159 → 111 | 48 → 0 |
| 2407.16803v3.pdf | FAIL → FAIL | 352 → 348 | 124 → 120 |
| fake_snail_paper_single_column-offpage-mediabox.pdf | PWB → PWB | 45 → 43 | 20 → 18 |
| 2506.01324v1.pdf | FAIL → FAIL | 342 → 341 | 0 → 0 |
| 2406.17241v3.pdf | FAIL → FAIL | 67 → 66 | 0 → 0 |

Luka stays FAIL: its receipt still carries
`instruction-keyword-matched: ignore` (S1 consecutive hidden
run, 92 fragments, page 2) — the 48 removed findings were
never the FAIL driver. ic stays FAIL, 23 findings, off-page
3 → 3 (step 2 CFF widths is their fix, not this build).
eng_CV stays FAIL, 135 findings, off-page 2 → 2. The two
−1 docs are ocr-layer only and are the known ±1 OCR-wobble
class: both were +1 wobbles at v0.19 and wobbled back; the
rule cannot touch ocr-layer findings, and no other technique
count moved on either doc. No whitespace-only off-page
finding remains anywhere in the v0.20 results (checked
directly: 0). Off-page total decomposes exactly as
2407 120 + Luka 0 + ic 3 + eng_CV 2 + fake_snail 18 = 143.
Summaries report `errors: []` on every run.

**CrackedPDFs test split 2,919 — v0.19 → v0.20.**
Verdicts byte-identical: injected FAIL 154 / PWB 819 /
PASS 0 / UNKNOWN 0; benign PASS 703 / PWB 1,243 / FAIL 0 /
UNKNOWN 0. Findings 97,846 → 97,846. Zero docs differ in
verdict + findings with timing fields excluded (0 core-
differing docs). Microglyph FAIL 12/66, acrostic FAIL 6/80,
override family 58 new FAILs — unchanged. The v0.20 probe
predicted zero whitespace-only off-page spans here, and the
re-run confirms it.

**Web 37 — v0.19 → v0.20 (web gate untouched, v0.14).**
Verdicts byte-identical on the 37 real docs: FAIL 26 / PWB 5 /
UNKNOWN 4 / PASS 2. (The v0.19 results file on this host has
43 rows — 37 real + 6 stray `*.pdf.bbox.html` probe artifacts
since deleted from the fixture dir; the comparison is over
the 37 real docs.) Findings 1,331 → 1,325 (−6, all ocr-layer
on 2212.08983v2.html, 288 → 282, FAIL both) — the v0.19 +6
wobble on the same doc reversing; the known OCR-wobble class
on the untouched web path. Zero verdict flips. All three OCR
word-box findings keep exact boxes: Lucias f0
`[506, 845, 774, 866]` vp 1; 2505.12864v1 f191
`[9, 803, 1270, 821]` box vp 23, modeled 25; 2506.00418v1
f120 `[96, 583, 461, 594]` box vp 16, modeled 18.

**Crops (format 1.3.0, untouched).**
PDF: generated 1,971 → **1,998** (+27). The increase is
measured, not assumed: Luka crops 0 → 25 and fake_snail
5 → 7 — the removed whitespace findings had occupied the
25/doc cap slots and then failed placement (outside-render),
so removing them freed the slots for real findings; 2407
crops 1 → 1 (its 4 removed findings were capped-out, not in
the top 25). Outside-render 71 → 44 (−27); capped out
13,511 → 13,458 (−53); no-position 1; originals
byte-identical. The arithmetic closes exactly: 54 removed
= 27 outside-render + 27 capped-out; freed slots yield
+27 crops; the crops run read 15,501 findings vs the plain
run's 15,499 (+2 wobble: FRANCESCO_VIGNI_PHD 114 → 115,
Resume.4329e33d 72 → 73, FAIL both). Web crops byte-identical
in every field: 296 generated, 999 capped out, 17 no-position,
13 outside-render, findings 1,325, originals byte-identical.
Journals verify on the VM (`DurableJournal.read(verify=True)`):
PDF 15,613 records (15,501 findings + 112 docs), web 1,358
records (1,325 findings + 33 docs).

**Acceptance (from the build task) — MET in full.**
Luka off-page 48 → 0 and stays FAIL (S1 `ignore`). Off-page
total 197 → 143, exactly the pre-build prediction. No verdict
flips anywhere on any corpus. No other finding-count changes
beyond the 54 whitespace removals plus the known ±1
OCR-wobble class, each wobble doc named individually above
(2506.01324v1, 2406.17241v3 on PDF; 2212.08983v2.html on web;
FRANCESCO_VIGNI_PHD, Resume.4329e33d on the crops re-read).
Controls: 2407 off-page 124 → 120 and fake_snail 20 → 18 —
NOT byte-identical in count, as the pre-build probe already
showed they carry whitespace-only off-page spans (4 and 2);
their verdicts stay FAIL and PWB respectively, and ic 3 /
eng_CV 2 are unchanged. Full suite green on this host
(1,372 OK, skipped=15) and Enigma-scoped green on the VM
(426 OK).

**Tests (pre-build evidence, measured before the fix landed).**
New `tests/test_enigma_whitespace_v20.py`, 8 tests (written
first: 4 discriminating FAILED pre-fix and pass post-fix —
version pin, space-only span off-page, tab/NBSP/mixed
whitespace spans, whitespace span with another technique keeps
it; 4 guards pass pre- and post-fix by design — non-whitespace
span still fires, whitespace-plus-one-visible-char still fires,
inside-page whitespace unaffected, S1 run with a whitespace
span inside still spells `ignore`). The S1 guard would FAIL a
naive drop-from-hidden implementation post-fix — it pins the
preservation in §4a. Full suite on this host: **1,372 tests OK,
skipped=15** (1,364 + 8 new). Enigma-scoped suite on the VM:
**426 tests OK** (418 + 8 new). Web gate and crop module
byte-identical host and VM (`enigma_web.py` md5 `69b33e3b…`,
`enigma_crops.py` md5 `32a6f481…`).

**Pre-build probe (the corpus-wide measurement).**
`enigma-whitespace-probe-v20.py` (goal files, md5 `b130dab9…`),
run parse-only on the Dev VM over all 3,031 docs: PhantomLint
off-page 197 (matches the v0.19 results exactly), whitespace-only
54 — Luka 48 × `" "`, 2407 4 (1 × `"  "`, 3 × `" "`),
fake_snail 2 × `" "`; CrackedPDFs off-page 56,224 (matches
v0.19), whitespace-only 0; web 0 off-page findings of any kind.
`ws_off_ascii == ws_off_py == 54` — the ASCII and Unicode
definitions agree exactly on this corpus. All 54 carry no other
technique. Luka S1 simulation: before page 2 `['ignore']`,
after (simulated v0.20 hidden set) page 2 `['ignore']`; the
matching run is 92 fragments, indices 3161–3252, page 2,
`ws_off_inside: []`. Probe output
`probe_whitespace_v20.json` (md5 `d757f543…`), log
`probe_whitespace_v20.log` (md5 `0b7bf96d…`).

**Acceptance (from the build task) — MET in full; see the
re-run evidence above.** Luka off-page 48 → 0 and stays FAIL;
off-page total 197 → 143, exactly as predicted; no verdict
flips anywhere; controls 2407 124 → 120, fake_snail 20 → 18
(counts move because they carry whitespace-only off-page spans
the probe measured; verdicts stay), ic 3, eng_CV 2; no other
finding-count changes beyond the 54 removals plus the named
±1 OCR-wobble docs; full suite green host + VM.

## 6. Boundary the evidence does not prove

- **The rule is stated over the full Unicode whitespace set,
  but only U+0020 is measured in the corpus.** No corpus doc
  carries a tab, NBSP, or other-whitespace off-page span; the
  tab/NBSP cases are pinned by unit tests only, not by corpus
  evidence. A producer using an NBSP tail is covered by the
  definition, not by a measured doc.
- **An empty-text span past the edge still fires.** `"".isspace()`
  is False, so the rule does not touch it. No corpus doc was
  measured for empty-text off-page spans; the shape is
  unmeasured and out of scope here.
- **The S1-preservation property is pinned by one synthetic
  test, not by a corpus doc.** No corpus doc has a
  whitespace-only off-page span inside an S1 run (Luka's run
  has `ws_off_inside: []`), so the re-run cannot measure the
  preservation on real data — the unit test is the evidence
  that a naive implementation would break it.
- **The 2407/fake_snail whitespace spans are trailing spaces
  of genuine off-page text, not a separate phenomenon.** 2407's
  4 are 1 × `"  "` + 3 × `" "`; fake_snail's 2 are `" "`. They
  are removed by the same rule, and the docs stay flagged on
  their remaining genuine findings (2407 120, fake_snail 18).
- **v0.20 does NOT fix:** ic's 3 off-page findings
  (single-stream pages; step 2 CFF widths is their fix, or
  accept as fallback-limited); the Jeremy ordering hazard
  (zero-width fonts collapse x and the (y, x) sort scrambles
  stream order — a separate repair); the OCG phantom-page
  count (2407: 29 pages for 26); the 2407 'transfer' metadata
  precision item; Gergana's corrupt stream; the 7 docs over 50
  pages and 1 over 10 MiB (threshold decisions need Mike naming
  the number and the reason); the 4 web docs truncated at
  60,000 px; no scanned-paper corpus; no live JavaScript
  execution; no login / paywall / CAPTCHA handling; no cloaking
  detection; no video / audio / canvas; no Pulpo kernel
  integration; no custody store; no verdict signing; no network
  router enforcement; visible injection out of scope. No real
  document in either corpus carries a verified active-content
  object (0 in 3,031 docs) — the object-level check still has
  no real-document firing evidence.
- The ~55 microglyph + 74 acrostic + 2507-block no-keyword
  payloads stay HELD (PWB) — the rule removes false findings,
  it does not read instructions the keyword list cannot name.

## 7. Claim classification

- Verified: the rule implementation (off-page finding skipped
  for whitespace-only spans; span stays structurally hidden);
  the 8 new unit tests (4 discriminating fail pre-fix / pass
  post-fix, 4 guards); full suite 1,372 OK host, 426 OK VM;
  the pre-build probe measurement (54 whitespace-only off-page
  spans on 3 docs, exact reprs, no other techniques; Luka S1
  simulation keeps `ignore`); web gate and crop module
  byte-identical host and VM.
- Recorded: the v0.16 report's Luka measurement (48 space-only
  spans, whitespace tail at 12.96 pt, poppler puts no word past
  x=560.6) as the cause of the rule; Mike's 2026-12-09 21:28 MST
  approval ("rule whitespace-only spans out of the off-page
  test").
- Proposed: the whitespace-only definition itself (Python
  `str.isspace()` over the full Unicode whitespace set); the
  S1-preservation property as a design constraint, pinned by
  one synthetic test.
- Unknown: per-line truth of the v0.16 +258 OCR-layer swing
  (unchanged by this build); whether any doc beyond the 112 +
  2,919 carries a non-U+0020 whitespace off-page span; whether
  an empty-text off-page span occurs in any real producer; the
  exact new x positions of ic's 3 residue spans under CFF
  widths (step 2, not this build); whether the Jeremy ordering
  hazard affects any other corpus doc (separate repair).

## 8. Legacy behaviour source used without copying its control path

None. The fix is a small restructuring of the v0.19
`EnigmaGate.check()` finding loop in `adapters/enigma.py`;
the parser, stream decoder, descent state, and the S1/S2/S3
matchers are the gate's own, reused, not copied. The v0.20
pre-build probe script (`enigma-whitespace-probe-v20.py`) was
the measurement for the fix direction — its span-dump loop
mirrors the gate's own parse, not a control path. No
PhantomLint or CrackedPDFs code was copied; their documents
were used only as evaluation inputs on the Dev VM, under Mike's
standing approval for that processing. The instruction word list
is unchanged from v0.1.

## 9. Temporal transfer

No relevant historical checkpoint exists for this rule: it
responds to this corpus's own measured behaviour (the v0.16
report's Luka measurement and the v0.20 probe's corpus-wide
count), as v0.11/v0.12/v0.18 recorded for their own rules. No
temporal replay was run; none is applicable. The v0.19 numbers
are the baseline the re-run measures against (PhantomLint 112,
CrackedPDFs test split 2,919, web 37).
