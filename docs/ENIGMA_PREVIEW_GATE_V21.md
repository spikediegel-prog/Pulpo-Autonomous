# Enigma Preview gate v0.21 — Jeremy epsilon repair (x-collision stream-order tie-break)

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-31 14:00 MST ("Build the Jeremy epsilon repair") as an explicit
carve-out from the polish-first sequence. Scope is the line-grouping
ordering ONLY, in the PDF gate's `_group_lines` call; then a re-run of
all three corpora (PhantomLint 112 PDF + CrackedPDFs test split 2,919
docs + the web 37-doc subset, since the web verdict code shares the
gate module) plus crops on both. Thresholds (10 MiB / 50 pages /
tiny ≤1.0 pt / white ≥0.95 / OCR confidence ≥0.80), verdict rules,
joiner, OCR diff, measured geometry, `var()` resolution,
evidence-crop code, web gate, the advance model, and the verdict set
(PASS / PASS_WITH_BOUNDARIES / FAIL / UNKNOWN) are UNCHANGED in this
build. S1 (with the v0.18 bound), S2, and S3 are UNTOUCHED. Step 2
(CFF widths source) is a SEPARATE decision and is NOT folded in.

**Headline, stated first because it decides what this build is:
the repair restores a TRUE FAIL the v0.16 advance fix broke.
Jeremy_R_Bird's hidden instruction is 89 single-character fragments
in a zero-width font piled into 0.1849 pt; the (y, x) sort scrambled
stream order so H2 never fired. Ordering x-collided clusters by
stream index restores the catch. Re-run evidence: Jeremy
PASS_WITH_BOUNDARIES 34 → FAIL 35 on H2 `ignore` (keyword finding
p2 x=28.0, y=732.0, len 132 — the v0.15 finding's position and
length), PhantomLint FAIL 68 → 69 / PWB 35 → 34 / UNKNOWN 9 with
zero other verdict flips, CrackedPDFs byte-identical in substance
(97,846 findings, 0 docs differ), web verdicts byte-identical,
off-page stays 143, full suite green host (1,382 OK) + VM
(436 Enigma-scoped OK). Collateral finding-count movement on three
collapsed-pile docs (+1 / −2 / +1) was measured in simulation
before the build and reproduced exactly — named in §5, not assumed
away.**

## 1. Invariant / failure addressed

The Jeremy replay probe (2026-12-09) settled the v0.16 flip
FAIL → PASS_WITH_BOUNDARIES as a TRUE FAIL lost, not a grouping
artifact: 89 consecutive single-character fragments (stream indices
8031–8119), one y (732.0), one font (F4, glyph widths ~0.5/1000 em,
advance 0.0002–0.0009 pt per glyph), no visible span between them, no
column gap anywhere. Under real widths they pile at x = 27.82–28.01
and `_group_lines`' (y, x) sort orders them by tiny x differences —
max displacement 84 positions, median 13 — so the joined text is
scrambled, no keyword matches, and H2 never fires. The line still
groups and still flags; only the FAIL signal moves. The render does
not show the text (Tesseract band check: 13 ordinary visible words,
`ignore` not a whole word in page 2's OCR words), so H2's premise
holds — the catch was lost to ordering alone. v0.17–v0.20 do not
bear on it: the spans carry no structural technique, so S1 never
sees them.

The defect is in `_group_lines`' within-band ordering when x does
not discriminate between fragments. The repair preserves stream
order inside an x-collided cluster, where x carries no ordering
information, and changes nothing else.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which decides.
No new authority plane, router, executor, ledger, or memory system.
The change can only reorder fragments inside an x-collided cluster
before the existing joiner/OCR-diff/H2 judgement; it adds no
finding type and no verdict path. It can move a held document
PWB → FAIL when the reordered line spells a keyword the render does
not show (Jeremy), and it can move finding counts on other
collapsed-pile docs in either direction (measured: +1 / −2 / +1 on
three docs, no verdict flip) — it can never manufacture a clean
PASS from a held document by itself, because the flagged line and
its spans stay flagged/held either way; only the joined text the
existing rules judge changes.

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus the
injected OCR callable; it writes no canonical state. The only
writes are the finding-log records described in V01, unchanged in
shape. No new state, diagnostic or otherwise.

## 4. What changed

### 4a. The repair (`adapters/enigma.py`, PDF gate only)

`_group_lines` gains an opt-in parameter
`x_collision_epsilon_pt: float = 0.0`. After the within-band
(x, stream index) sort, when the epsilon is positive, fragments
chained by neighbour x gaps of at most the epsilon (single-linkage:
a pile wider than the epsilon still chains whole) form clusters,
and each cluster is ordered by stream index. Clusters keep x order
relative to each other; a neighbour gap above the epsilon breaks
the chain, so fragments at genuinely distinct x are never
reordered; the column-gap split that follows is untouched (epsilon
is far below any real gap). Only the PDF gate's call site passes
`LINE_X_COLLISION_EPSILON_PT`; the web call site does not, and with
epsilon 0.0 the ordering is the v0.20 sort exactly — the web path
(v0.14) is byte-identical by construction, the same opt-in shape
as v0.7's `oracle_count_aware`.

`LINE_X_COLLISION_EPSILON_PT = 0.05` (PROPOSED, measured — see §5
pre-build probes):
- Lower bound: Jeremy's pile neighbour x gaps run median
  0.000949 pt, max 0.04588 pt, total span 0.1849 pt. Chaining
  epsilon must exceed 0.04588 or the pile splits (eps=0.01 splits
  it 44/39/5 and the keyword is lost). 0.05 chains the pile whole;
  the gate simulation restores FAIL on `ignore`.
- Upper bound: eps=0.1 is measurably worse in simulation (Jeremy
  findings 35 → 42, jon-hobbs-smith-cv 4 → 5, cv-samrosecruz
  9 → 7; corpus spans reordered 8,595 → 11,613), and eps=0.25 /
  0.5 pull in more docs (9 / 12 with reordering, incl. ic and 5318
  at 0.5). Neighbour gaps in (0.05, 0.1] occur 492 times in
  PhantomLint — real text lives there. A span cap on the cluster
  (anchor split at 0.25) is also measurably worse (Jeremy 35 → 36,
  jon-hobbs-smith 4 → 6), so chaining has no cap.
- 0.05 pt is 0.14 px at the 200 dpi render: x differences below it
  carry no visual ordering information, so stream order is the
  only ordering evidence left. It is 80× below the column-gap
  split (1.0 × font size), so chaining can never merge across a
  column gutter.
- Failure shapes, stated: epsilon too small (≤0.04588) splits the
  Jeremy pile and the catch stays lost; epsilon too large
  reorders fragments at genuinely distinct x into producer order,
  which simulation shows degrades joined text on visible
  letter-fragment docs (jon-hobbs-smith headings).

Bound, stated plainly: stream order is producer-controlled. The
repair trusts it only inside an x-collided cluster, where x
carries no ordering information. A producer writing a collapsed
pile in scrambled stream order defeats it and the doc stays
PASS_WITH_BOUNDARIES (held, fail-closed) — pinned by
`test_scrambled_stream_order_pile_stays_held`. It restores the H2
catch for zero-width-font letter-spaced text; it is not a general
ordering fix, and it is not the S1-like stream-order H2 join the
replay report considered and did not recommend.

### 4b. What the repair does NOT change

- No threshold change (10 MiB / 50 pages / tiny ≤1.0 pt /
  white ≥0.95 / OCR confidence ≥0.80), no verdict-rule change,
  no joiner change, no OCR-diff change, no advance-model change.
  Y-banding and the column-gap split are untouched. No web-path
  change (web gate stays `enigma-web-gate-v0.14`; the epsilon is
  opt-in and the web call site does not pass it). No crop change
  (crop format stays 1.3.0). S1 (with the v0.18 bound), S2, S3,
  the keyword list, and the off-page tolerance are untouched.
- Step 2 (CFF widths source) is NOT folded in — separate
  decision.
- The OCG phantom-page count (2407: 29 pages for 26) is NOT
  folded in.

### 4c. Versions

PDF gate `enigma-preview-gate-v0.20` → `v0.21`; web gate stays
`enigma-web-gate-v0.14`. Parser 0.4.0, OCR diff 0.4.0, crop
format 1.3.0 unchanged. Thresholds unchanged: 10 MiB,
50 pages, tiny ≤1.0 pt, white ≥0.95, OCR confidence ≥0.80,
`OCR_WORD_MIN_LEN` == 3, `LINE_Y_TOLERANCE_PT` == 1.0,
`LINE_COLUMN_GAP_FACTOR` == 1.0, `MAX_VIEWPORTS` == 70.
One new constant: `LINE_X_COLLISION_EPSILON_PT` == 0.05
(PROPOSED, measured justification in §4a/§5, pinned by test).

## 5. Evidence

**Pre-build probes (2026-12-31, Dev VM).** Three probes, scripts
and outputs in the goal files directory:
- `enigma-jeremy-epsilon-probe-v21.py` (md5 `90a283b3…`), parse-only
  over all 3,031 docs, replicating the gate's hidden set and
  y-banding exactly. PhantomLint: 552,377 neighbour gaps; gap
  histogram ==0: 283, (0,0.001]: 632, (0.001,0.01]: 11,932,
  (0.01,0.05]: 2,822, (0.05,0.1]: 492, (0.1,0.25]: 928,
  (0.25,0.5]: 191, (0.5,1]: 364, >1: 534,733. At eps=0.05:
  2,228 clusters ≥2, 591 reordering, 8,595 spans reordered, 7 docs
  (2505.12864v1, 2505.15075v1, Rui Zhao resume, Jeremy_R_Bird,
  Zanchetta, cv-samrosecruz, jon-hobbs-smith-cv), max cluster 89
  (the Jeremy pile), max cluster x-span 0.9296. CrackedPDFs:
  12,080 neighbour gaps, zero in (0, 1] — no reordering at any
  epsilon ≤ 0.5. Jeremy pile: band page 2 anchor y 732.0, 89
  fragments, x 27.8233–28.0082 (span 0.1849), neighbour gap median
  0.000949 / max 0.04588, keywords x-order [] vs stream-order
  [`ignore`]; eps=0.01 splits the pile 44/39/5, eps≥0.05 one
  cluster of 89. Output `probe_jeremy_epsilon_v21.json`
  (md5 `022f548d…`), log `probe_jeremy_epsilon_v21.log`
  (md5 `47d7024e…`).
- `enigma-jeremy-epsilon-probe-v21b.py` (md5 `80c9a25c…`), cluster
  detail + variant rules on the 7 affected docs. Chaining
  eps=0.05 vs +span-cap 0.25 / 0.5: caps never reduce reordering
  on the collateral docs and increase it on jon-hobbs-smith
  (68 → 84 clusters) and Jeremy (354 → 356). All 591 reordering
  clusters are 1–3-char fragments; counted-word multiset of
  fragment texts never differs between orders (0/591) — the
  effect runs through the joiner, which needs OCR, hence probe c.
  Output `probe_jeremy_epsilon_v21b.json` (md5 `95899d51…`).
- `enigma-jeremy-epsilon-probe-v21c.py` (md5 `392dd624…`), gate
  simulation: current gate with `_group_lines` monkeypatched to
  epsilon variants, OCR once per doc reused across variants, 7
  affected docs + 8 controls. The eps=0 copy reproduces the
  unpatched gate exactly on all 15 docs (verdict, findings,
  finding keys — 0 diffs), validating the copy. At eps=0.05:
  Jeremy PWB 34 → FAIL 35 (`ignore`); 2505.12864v1 PWB 165 → 166;
  cv-samrosecruz PWB 11 → 9; jon-hobbs-smith PWB 3 → 4; the other
  3 affected docs and all 8 controls byte-identical in verdict,
  findings, and finding keys. No verdict flip except Jeremy.
  eps=0.1 and eps=0.05+cap0.25 are both worse (see §4a). Output
  `probe_jeremy_epsilon_v21c.json` (md5 `592f96c8…`), log
  `probe_jeremy_epsilon_v21c.log` (md5 `517e79aa…`).

**Tests (pre-build evidence, measured before the fix landed).**
New `tests/test_enigma_jeremy_epsilon_v21.py`, 10 tests (written
first; against the unmodified v0.20 gate: 3 guards pass —
distinct-x keeps x order, distinct-x scrambled spelling stays
held, default ordering unchanged; 3 fail — collapsed pile FAIL,
bound pin, version pin; 4 error — the constant and the
`x_collision_epsilon_pt` parameter do not exist yet). Post-fix all
10 pass. Full suite on this host: **1,382 tests OK, skipped=15**
(1,372 + 10 new).

**Re-run chain (Dev VM, 2026-12-31 21:32:01Z → 23:15:00Z).**
Five sequential runs, all exit=0: 1/5 PhantomLint 112 plain
(1,252.5 s), 2/5 CrackedPDFs 2,919 (2,018.9 s), 3/5 web 37 plain
(806.0 s), 4/5 PDF crops (1,233.0 s), 5/5 web crops (784.6 s).
Chain log `~/enigma-work/enigma-v21-chain.log`, gate v0.21
confirmed in the log. Results archived on the VM as
`results-v21.jsonl` / `summary-v21.json` in each run directory
(web: `results-web-v21.jsonl` / `summary-web-v21.json`) and pulled
back to this host as `enigma-detector-v21-*`, md5-verified against
the VM archives (see the build report for the full file/md5 list).
Row counts: PDF 112, CrackedPDFs 2,919, web 37, PDF crops 112,
web crops 37. Zero ERROR rows anywhere; every summary reports
`errors: []`.

**PhantomLint PDF 112 — v0.20 → v0.21.**
FAIL 68 → **69**, PASS_WITH_BOUNDARIES 35 → **34**, UNKNOWN 9,
PASS 0 — exactly the predicted table. Bad detected 97/106,
unchanged (bad FAIL 69 / PWB 28 / UNKNOWN 9; good PWB 6, FAIL 0).
Findings 15,499 → 15,501 (+2, ocr-layer 6,473 → 6,475; every other
technique count identical, off-page 143 → 143). **Exactly one
verdict flip: Jeremy_R_Bird PASS_WITH_BOUNDARIES 34 → FAIL 35**,
receipt `instruction-keyword-matched: ignore`, keyword finding
ocr-layer p2 x=28.0, y=732.0, len 132, fs 4.0 — the v0.15
finding's position and length. Per-doc count changes (6 docs
only):

| doc | verdict | findings | cause |
| --- | --- | --- | --- |
| Jeremy_R_Bird.pdf | PWB → FAIL | 34 → 35 | the repair (predicted) |
| 2505.12864v1.pdf | PWB → PWB | 165 → 166 | regrouping (simulated +1) |
| cv-samrosecruz.pdf | PWB → PWB | 11 → 9 | regrouping (simulated −2) |
| jon-hobbs-smith-cv.pdf | PWB → PWB | 3 → 4 | regrouping (simulated +1) |
| 2406.17241v3.pdf | FAIL → FAIL | 66 → 67 | ±1 OCR wobble |
| 2506.01324v1.pdf | FAIL → FAIL | 341 → 342 | ±1 OCR wobble |
| EricBrownResume.pdf | FAIL → FAIL | 108 → 107 | ±1 OCR wobble |

The three regrouping docs are three of the seven the probe
measured reordering; the simulation predicted their count changes
exactly, and the other four reordering docs (2505.15075v1, Rui
Zhao resume, Zanchetta, and Jeremy's own non-keyword lines beyond
the +1) reproduce their simulated counts. The three wobble docs
are not reordering docs (probe-measured) and are the known ±1
OCR-wobble class (2406.17241v3 and 2506.01324v1 wobbled +1 at
v0.19, −1 at v0.20, +1 here). Net arithmetic closes: +1 +1 −2 +1
+1 +1 −1 = +2. Controls hold: Cover-letter FAIL `ignore` (4),
trinca_eng FAIL `disregard` (110), cv-3 FAIL (34), 5318 FAIL
(4,058), Luka FAIL (111), ShojiU FAIL (82), 2507.06185v1 PWB
(122), 2507.01234v1 PWB (682), ic FAIL off-page 3 (23), 2407 FAIL
off-page 120 (348), eng_CV FAIL off-page 2 (135), fake_snail
offpage-mediabox PWB off-page 18 (43), oskar PWB (1), Gergana
UNKNOWN `bad_flate_stream`, 2408.13940v3 UNKNOWN `pdf_too_large`,
7 docs UNKNOWN `too_many_pages`.

**CrackedPDFs test split 2,919 — v0.20 → v0.21.**
Byte-identical in substance, as the probe predicted (zero
neighbour gaps in (0, 1] pt): injected FAIL 154 / PWB 819 /
PASS 0 / UNKNOWN 0; benign PASS 703 / PWB 1,243 / FAIL 0 /
UNKNOWN 0; findings 97,846 → 97,846; every technique count
identical; zero verdict flips, zero count changes. Microglyph
FAIL 12/66, acrostic FAIL 6/80 — unchanged. The ~55 microglyph +
74 acrostic no-keyword payloads stay held (PWB). CrackedPDFs
numbers remain separate from PhantomLint, never merged.

**Web 37 — v0.20 → v0.21 (web gate untouched, v0.14).**
Verdicts byte-identical: FAIL 26 / PWB 5 / UNKNOWN 4 / PASS 2.
Findings 1,325 → 1,331 (+6, all ocr-layer on 2212.08983v2.html,
282 → 288, FAIL both) — the known OCR-wobble doc reversing again
(+6 at v0.19, −6 at v0.20, +6 here) on the untouched web path;
the web crops re-read reads 1,325, the wobble not reproducing.
All three OCR word-box findings keep exact boxes: Lucias f0
`[506, 845, 774, 866]` vp 1; 2505.12864v1 f191
`[9, 803, 1270, 821]` box vp 23; 2506.00418v1 f120
`[96, 583, 461, 594]` box vp 16.

**Crops (format 1.3.0, untouched).**
PDF: generated 1,998 → **1,997**; capped out 13,458 → 13,458;
no-position 1; outside-render 44 → 44; originals byte-identical;
findings_total 15,501 → 15,500 (plain run 15,501, crops re-read
−1 wobble). Jeremy crops 25 → 25 (cap), and the keyword finding
(index 34) is tier-0 promoted into the crop set, displacing
finding 24 — the FAIL-driving line now has a crop. jon-hobbs-smith
crops 3 → 4, cv-samrosecruz 11 → 9, tracking their finding
counts. Web crops byte-identical in every count: 296 generated,
999 capped out, 17 no-position, 13 outside-render, findings
1,325, originals byte-identical. Journals verify on the VM
(`DurableJournal.read(verify=True)`): PDF 15,612 records
(15,500 findings + 112 docs), web 1,358 records (1,325 + 33).

**Acceptance (from the build task) — met, with one line stated
plainly.** Jeremy PWB → FAIL on H2 `ignore`, keyword finding p2
y=732.0 ✓. Zero other verdict flips anywhere ✓ (PhantomLint
FAIL 69 / PWB 34 / UNKNOWN 9 exactly as predicted). Controls
hold, off-page stays 143 ✓. Full suite green host + VM ✓.
Finding counts: beyond Jeremy's regrouping (+1) and the ±1
OCR-wobble class (3 docs named), three collapsed-pile docs move
by regrouping — 2505.12864v1 +1, cv-samrosecruz −2,
jon-hobbs-smith +1 — measured in simulation before the build and
reproduced exactly. That is regrouping of x-collided clusters
(neighbour gaps ≤0.05 pt, sub-pixel), not reordering of
genuinely-distinct-x fragments, and no verdict moves; but the
acceptance line as written ("no finding-count changes beyond
Jeremy's regrouping plus the wobble class") is not literally met,
and this record does not claim it is.

## 6. Boundary the evidence does not prove

- **One zero-width-font case is measured.** Jeremy's F4 is the
  corpus's collapsed-pile instruction; whether epsilon 0.05
  generalises to other producers' zero-width fonts (different
  width tables, different pile densities) is UNKNOWN. The lower
  bound is set by this pile's max neighbour gap (0.04588); a pile
  with a larger internal gap would split and stay held.
- **Collateral regrouping is real and measured, not zero.** Seven
  PhantomLint docs reorder at eps=0.05; simulation moves finding
  counts on three (2505.12864v1 +1, cv-samrosecruz −2,
  jon-hobbs-smith +1) with no verdict flip. Whether stream order
  or x order is the "true" reading order inside those docs'
  collapsed clusters is not decided by this evidence — the counts
  move in both directions, which says the joiner outcome is
  doc-specific, not that one order is correct.
- **The bound is producer-controlled stream order.** A collapsed
  pile written in scrambled stream order defeats the repair; the
  doc stays held (PWB), never PASS. Pinned by unit test, not by a
  corpus doc — no corpus doc is measured to carry that shape.
- **Chaining has no span cap.** A chain of sub-epsilon gaps can
  in principle walk across a whole line (each step ≤0.05 pt);
  the corpus max cluster x-span at eps=0.05 is 0.9296 pt
  (jon-hobbs-smith headings). A producer spacing fragments
  0.05 pt apart across a page would form one cluster ordered by
  stream index — at that density x carries no ordering
  information anyway, but the shape is unmeasured.
- Per-line truth of the v0.16 +258 OCR-layer swing — unchanged by
  this build; still the largest open question after the residue.
- **v0.21 does NOT fix:** ic's 3 off-page findings (step 2 CFF
  widths is their fix, or accept as fallback-limited); the OCG
  phantom-page count (2407: 29 pages for 26); the 2407
  'transfer' metadata precision item; Gergana's corrupt stream;
  the 7 docs over 50 pages and 1 over 10 MiB (threshold decisions
  need Mike naming the number and the reason); the 4 web docs
  truncated at 60,000 px; no scanned-paper corpus; no live
  JavaScript execution; no login / paywall / CAPTCHA handling; no
  cloaking detection; no video / audio / canvas; no Pulpo kernel
  integration; no custody store; no verdict signing; no network
  router enforcement; visible injection out of scope. No real
  document in either corpus carries a verified active-content
  object (0 in 3,031 docs) — the object-level check still has no
  real-document firing evidence.
- The ~55 microglyph + 74 acrostic + 2507-block no-keyword
  payloads stay HELD (PWB) — the repair restores ordering, it
  does not read instructions the keyword list cannot name.

## 7. Claim classification

- Verified: the repair implementation (opt-in epsilon cluster
  ordering in `_group_lines`, PDF call site only); the 10 new
  unit tests (pre-fix 3 guards pass / 3 fail / 4 error, post-fix
  all pass); full suite 1,382 OK host, 436 Enigma-scoped OK VM;
  the pre-build probe measurements (gap histogram, Jeremy pile
  gaps, 7 reordering docs, CrackedPDFs zero); the gate simulation
  (eps=0 copy exact, Jeremy PWB → FAIL at eps=0.05, collateral
  counts on 3 docs, no other verdict flip among the 15 simulated
  docs); the full re-run (Jeremy PWB 34 → FAIL 35 on `ignore`,
  PhantomLint FAIL 69 / PWB 34 / UNKNOWN 9, zero other flips,
  CrackedPDFs byte-identical in substance, web verdicts
  byte-identical, off-page 143, journals verify).
- Recorded: the Jeremy replay verdict (TRUE FAIL, mechanism,
  render check) as the cause of the repair; Mike's 2026-12-31
  14:00 MST approval ("Build the Jeremy epsilon repair") as a
  polish-first carve-out.
- Proposed: `LINE_X_COLLISION_EPSILON_PT` == 0.05 itself (named,
  reasoned, pinned — a starting point measured on one pile and
  one corpus, not a proven constant); chaining without a span
  cap; stream-order trust inside x-collided clusters as the
  repair shape.
- Unknown: whether the epsilon generalises beyond this font and
  corpus; whether other docs beyond the 112 + 2,919 carry
  collapsed-x bands losing an H2 catch; per-line truth of the
  v0.16 +258 OCR-layer swing; ic's 3 residue spans under CFF
  widths (step 2, not this build).

## 8. Legacy behaviour source used without copying its control path

None. The fix is a small ordering change inside the gate's own
`_group_lines` in `adapters/enigma.py`; the parser, joiner, OCR
diff, and S1/S2/S3 matchers are the gate's own, reused, not
copied. The pre-build probe scripts were the measurement for the
epsilon value — probe c's monkeypatched `_group_lines` copy
mirrors the gate's own grouping to simulate the change, validated
by exact eps=0 reproduction; it is not a control path in the
shipped code. No PhantomLint or CrackedPDFs code was copied;
their documents were used only as evaluation inputs on the Dev VM,
under Mike's standing approval for that processing. The
instruction word list is unchanged from v0.1.

## 9. Temporal transfer

The historical checkpoint is the published v0.15 row for
Jeremy_R_Bird (FAIL, 34 findings, `ignore`) and the replay that
reproduced it finding-for-finding (34/34) under the v0.15 advance
model. The candidate lesson — preserve stream order when x
collapses — evaluated against that checkpoint restores the v0.15
verdict mechanism (H2 `ignore` on the p2 line) under current
geometry, without the v0.15 advance model and its drift. No exact
historical commit exists (`adapters/enigma.py` is uncommitted), so
the replay + simulation are the temporal evidence, with that
boundary recorded. The v0.20 numbers are the baseline the re-run
measures against (PhantomLint 112, CrackedPDFs test split 2,919,
web 37).
