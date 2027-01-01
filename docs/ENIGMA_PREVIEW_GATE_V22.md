# Enigma Preview gate v0.22 — hot-path performance (zero-copy tokenizer cursor + deletion-neighborhood fuzzy index)

Change record per `AGENTS.md` (required change record). Approved by
Mike 2026-12-31 21:50 MST ("Build both hot-path fixes") as an
explicit carve-out from the polish-first sequence, following the
hot-path profile of the same day
(`enigma-hotpath-profile-2026-12-31.md`). Scope is performance
ONLY: the PDF content-stream tokenizer and OCR fuzzy candidate
generation. Thresholds, verdict rules, joiner, S1/S2/S3, keyword
list, advance model, measured geometry, evidence-crop code, and
the verdict set (PASS / PASS_WITH_BOUNDARIES / FAIL / UNKNOWN)
are UNCHANGED. PDF gate v0.21 → v0.22; web gate v0.14 → v0.15
because it shares this module's fuzzy code (no other web change);
crops unchanged (1.3.0).

**Headline: gate time collapses on the heavy tail with zero
verdict flips across 3,068 docs.** PhantomLint PDF gate sum
234.4s → 25.5s (Jeremy 48.6s → 0.9s, 2407 41.1s → 1.1s,
samrose 33.5s → 0.8s); web gate sum 286.8s → 101.0s
(2506.11111v1 47.4s → 10.8s); CrackedPDFs gate 32.0s → 30.2s
(it was never the hotspot). Parallel wall: PDF 297.0s (v21par
rerun 363.4s), web 171.1s (260.3s), CrackedPDFs 555.7s (570.1s).
Identity vs v0.21 sequential receipts: PDF 110/112, web 36/37,
CrackedPDFs 2,919/2,919 — every diff is a previously measured
OCR-wobble document at its wobble value (EricBrownResume 108,
FRANCESCO 115, 2212.08983v2 282; each matches a v21par run
exactly), zero verdict flips anywhere.

## 1. Invariant / failure addressed

Two algorithmic hotspots from the profile:

1. `_ContentParser.parse` matched tokens with
   `re.match(pattern, stream[i:])`, copying the remaining stream
   per token — quadratic; 79–93% of gate time on heavy docs.
2. Fuzzy word matching scanned three length buckets with an
   edit-distance call per candidate — 11.0M calls on
   2506.11111v1.html, 88% of its gate time.

Fixes are the classic-computing transfers the profile named:
zero-page cursor + fixed byte-class dispatch for the tokenizer;
fixed-vector deletion-neighborhood table for fuzzy candidates.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which
decides. Performance only — no new surface, no widened scope.

## 3. Canonical state mutations

None. No state, ledger, router, executor, or memory change.
Receipts carry the new gate version strings
(`enigma-preview-gate-v0.22`, `enigma-web-gate-v0.15`).

## 4. Exact evidence

- Tests first: `tests/test_enigma_hotpath_v22.py` (17 tests) —
  token equivalence (strings/escapes/nesting, hex, name `#`
  reading pinned to v0.21, number shapes, quote/T* operators,
  comments/dicts/arrays, inline-image bytes, truncated string
  fails closed, truncated stream no-raise, 1MB stream
  not-quadratic bound), deletion-index candidate coverage vs
  brute force, claim outcomes vs deterministic reference order,
  counted choice unchanged, short words never fuzzy.
- Full suite host 1,414 OK (skipped=15); Enigma-scoped VM
  468 OK. Version-pin tests updated v0.21→v0.22 / v0.14→v0.15.
- Acceptance: parallel runner (workers=4=cores,
  OMP_THREAD_LIMIT=1 enforced), sequential corpora, quiet box,
  Dev VM 2027-01-01T04:56–05:13Z. Identity standard as v21par
  (verdict+boundaries+findings+held+technique_counts+sha256,
  timing excluded). Results above; evidence
  `enigma-detector-v22-*`, compare `enigma-v22-compare.py/.json`,
  chain `enigma-v22-run-chain.sh`, all md5 host↔VM verified.
- Deletion-index build cost measured: vocab 500 → 1.0ms,
  2k → 5.5ms, 5k → 17.2ms, 20k → 116.8ms; whole
  `_OcrWordIndex` on 20k tokens 99.9ms. Per page word-set this
  is milliseconds against seconds of bucket scanning removed.
- Candidate choice order is now deterministic (length ascending,
  sorted within length — the counted path's v0.21 order) where
  v0.21 `claim` iterated a set. Stated plainly: this is a
  behaviour change in tie-breaking among equally-valid fuzzy
  neighbours, inside v0.21's existing run-to-run nondeterminism;
  acceptance shows no verdict/finding effect beyond known OCR
  wobble.

## 5. Boundary not proved

Scaling beyond 4 cores unmeasured; production traffic shape
unmeasured; index build cost on other document shapes bounded
by the vocab curve above, not exhaustively measured; Beta
untouched; identity proven on these 3,068 docs, not all
documents. Web gate tail remains (101.0s gate sum; 2506 doc
10.8s) — the next hotspot is unprofiled.

## 6. Claim classification

Verified: test counts, identity counts, timing sums, wall times,
build-cost curve (measured, Dev VM). Recorded: profile ceilings
(~13% PDF / ~30% web corpus wall) — achieved gate-sum saving is
209s of 1,252.5s sequential PDF total (16.7%, above the top-5
bound because both fixes land on PDF) and 186s of 806.0s web
(23.1%, inside the 30% bound). Unknown: §5 items.

## 7. Legacy behavior source

v0.21 token patterns are byte-identical regexes, matched by
position; v0.21 fuzzy rule (exact, or one edit for words ≥4
letters) preserved exactly, candidates verified by the same
`_within_edit_distance`. No legacy control path copied.

## 8. Temporal transfer

No historical checkpoint replay applies: this is a performance
change with identity proven against the immediately prior
version's receipts (v0.21 sequential + v21par parallel), which
is the applicable baseline. No reusable-lesson authority claim.
