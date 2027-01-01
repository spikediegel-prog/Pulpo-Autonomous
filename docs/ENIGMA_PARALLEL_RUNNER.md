# Enigma parallel OCR runner — bounded document-level parallelism

Change record per `AGENTS.md` (required change record). Approved by
Mike 2026-12-31 17:53 MST ("Build the parallel OCR runner") as an
explicit carve-out from the polish-first sequence. Scope is the
harness/runner ONLY: `scripts/enigma_parallel_runner.py` plus its
tests. Gate code (`adapters/enigma.py` v0.21,
`adapters/enigma_web.py` v0.14, `adapters/enigma_crops.py` 1.3.0),
thresholds, and verdict rules are UNCHANGED; there is no gate
version bump. No push, PR, merge, or message to Austin/Iron.

**Headline: same receipts, measured faster — or it does not ship.
Probe Part B (2026-12-31) measured naive parallel as a defect
(4 workers, default env: peak load 15.6 on 4 cores, 18/20 docs
flipped UNKNOWN by oversubscription timeouts) and bounded
parallel with `OMP_THREAD_LIMIT=1` as the win (187.1 s vs 596.4 s
sequential, 3.19×, 20/20 docs byte-identical). This build turns
that measurement into a runner that enforces the bound itself:
workers default to core count and more-than-cores is refused,
`OMP_THREAD_LIMIT=1` is set and verified in every worker before
any document runs, results are emitted in corpus order, and a
single-document worker failure or timeout becomes that document's
UNKNOWN row instead of killing the run. Acceptance (build report
`enigma-parallel-runner-2026-12-31.md` in the goal files):
zero verdict flips on all 3,068 docs; CrackedPDFs 2,919/2,919
byte-identical in substance, web 36/37 (sole diff the known
2212 wobble doc, sequential control reproduces the parallel
result exactly), PDF 111/112 in each of two parallel runs (one
borderline doc +1 ocr-layer finding per run, a different doc
each run — run-to-run OCR wobble shape, stated plainly, not
identity). Wall-clock vs v0.21 sequential totals: PDF
478.0 s / 363.4 s (rerun) vs 1,252.5 s, web 260.3 s vs 806.0 s,
CrackedPDFs 570.1 s vs 2,018.9 s.**

## 1. Invariant / failure addressed

OCR is the dominant per-document cost (expansion timing:
~61% OCR, ~30% render, ~8% gate), and Tesseract has no batch API.
The failure addressed is twofold: sequential wall-clock, and the
oversubscription failure mode where parallelism itself changes
verdicts (contention timeouts read as UNKNOWN — the v0.16 web
run 1 / v0.18 first-attempt shape, reproduced deliberately in
probe Part B). Parallelism that changes results is not a speedup;
the runner's invariant is **identical receipts, bounded workers,
enforced thread limit**, fail-closed on both bounds.

## 2. Authority gained, narrowed, or unchanged

Unchanged. The runner is harness tooling subordinate to the gate;
it grants no authority, issues no permits, and cannot widen any
scope. It drives the gate exactly as the sequential runners do
and records the same rows. Scheduling heuristics (order, worker
count) never change what counts as a finding.

## 3. Canonical state mutations

None. The runner writes only its own results/summary files in a
caller-named output directory. It introduces no router, executor,
ledger, memory system, audit source, or authority plane. Corpus
documents remain untrusted data: no JavaScript from fixtures is
executed (web render profile disables it and dead-proxies remote
fetches, per-worker profile copies included), no live website is
fetched, PhantomLint/CrackedPDFs processing stays on the Dev VM.

## 4. Exact success and adversarial evidence

- Unit tests (`tests/test_enigma_parallel_runner.py`, 15 tests):
  worker bound (default = cores, > cores refused, hard cap),
  env enforcement (set, override, unsettable env fails closed,
  silently-dropped value fails closed), env verified inside
  workers, corpus-order output under reversed completion,
  single-doc failure isolated as UNKNOWN, per-doc timeout
  isolated as UNKNOWN without hanging shutdown, fatal harness
  error aborts, oversubscribed run refused before work.
- Oversubscription guard demonstrated on the VM:
  `--workers 99` refused with a clear error, exit 1, no document
  run.
- Acceptance re-runs vs the v0.21 sequential results
  (identity = verdict + boundaries + findings + held +
  technique_counts + sha256, timing fields excluded and named):
  PhantomLint PDF 112: 111/112 identical in each of two runs,
  zero flips, wall 478.0 s then 363.4 s vs 1,252.5 s sequential
  total (2.62× / 3.45×), peak load1 5.08 / 4.35. Web 37:
  36/37 identical, zero flips, 260.3 s vs 806.0 s (3.10×),
  peak load1 5.36. CrackedPDFs 2,919: 2,919/2,919 identical,
  zero flips, 570.1 s vs 2,018.9 s (3.54×), peak load1 4.16.
  Sequential controls: 2212.08983v2.html sequential (both envs)
  reproduces the parallel row exactly (282 findings, scale
  1.333) — the v0.21 sequential 288/1.337 was the wobble.
  FRANCESCO_VIGNI_PHD.pdf sequential (both envs) 114 findings;
  parallel run 1 gave 115, parallel rerun 114, rerun's sole diff
  was EricBrownResume 107→108 (a doc that also wobbled ±1
  between the v0.20 and v0.21 sequential runs).
- Full suite host 1,397 OK (skipped=15; 1,382 + 15 new);
  Enigma-scoped VM 451 OK (436 + 15 new). Gate file md5s
  unchanged host and VM.

## 5. Boundary the evidence does not prove

Scaling beyond 4 cores / this VM is unmeasured. Production
traffic shape (document mix, arrival pattern, forms-server cache
behaviour) is unmeasured. Beta (Public Beta) was not used and is
untouched. Identity on these corpora does not prove identity on
every document; the bound that protects receipts is the enforced
thread limit plus bounded workers, and any future worker count
above cores remains refused, not merely untested. Web OCR wobble
(2212.08983v2.html is the known wobble doc) is distinguished from
parallelism effects by sequential control where it appears —
done for both diff docs (see §4). Residual bound, stated
plainly: two parallel PDF runs each wobbled one borderline doc
by +1 ocr-layer finding; sequential runs wobble the same way
historically, and controls exonerate a systematic effect, but
whether parallel load raises the wobble rate is UNKNOWN at
n=2 runs. Verdicts were identical on every document in every
run.

## 6. Claim classification

Verified: probe Part B numbers; unit-test behaviour; acceptance
identity/speedup as measured in the build report. Recorded:
sequential v0.21 baselines. Unknown: beyond-4-core scaling,
production shape. No production-readiness claim is made.

## 7. Legacy behavior source

The sequential runners (`run_phantomlint.py`,
`run_phantomlint_web.py`, `run_crackedpdfs.py` on the Dev VM) are
the behavior source: the parallel runner imports their OCR/render
primitives and corpus definitions rather than reimplementing the
read, and replicates their row shape. Harness-fatal semantics are
preserved: missing render image / Firefox render failure abort
loudly instead of becoming UNKNOWN rows. Per-document internal
timeouts (90 s/page Tesseract, 120 s pdftoppm, 150 s Firefox) are
unchanged; `--doc-timeout` is an additional outer bound only.

## 8. Temporal-transfer evidence

No relevant historical checkpoint exists for this harness
component; the measured basis is the 2026-12-31 probe on the
current gate (v0.21) and current VM. No lesson is claimed to
transfer beyond the stated bounds.
