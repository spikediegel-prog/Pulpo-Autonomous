#!/usr/bin/env python3
"""Enigma parallel OCR runner — bounded document-level parallelism.

Approved by Mike 2026-12-31 ("Build the parallel OCR runner"),
explicit polish-first carve-out.  Harness only: no gate code,
threshold, or verdict rule is changed here; the gate
(adapters/enigma.py v0.21, adapters/enigma_web.py v0.14) is imported
read-only and driven exactly as the sequential runners drive it
(pdftoppm 200 dpi + `tesseract --psm 6 tsv` for PDF; headless
Firefox, JavaScript disabled, viewport slicing + Tesseract for web).

Why this shape (probe Part B, 2026-12-31, 20-doc subset):
sequential 596.4 s; 4 workers default env 585.4 s with peak load
15.6 on 4 cores and 18/20 docs flipping to UNKNOWN
(oversubscription timeouts — naive parallel is a defect); 4 workers
with OMP_THREAD_LIMIT=1 on each Tesseract process 187.1 s (3.19x),
20/20 docs byte-identical in verdict+boundaries+findings.
Tesseract has no batch API; the lever is bounded document-level
queueing.  Parallelism that changes results is not a speedup, so:

- Worker pool is bounded: default = core count, hard cap =
  min(cores, MAX_WORKERS).  Requesting more workers than cores is
  refused (fail closed), never silently oversubscribed.
- OMP_THREAD_LIMIT=1 is enforced by the runner itself in every
  worker's environment before any document runs, and verified.
  If enforcement cannot be verified, the run refuses to start.
  It is never left to the caller to remember.
- Results rows are emitted in corpus order regardless of
  completion order.
- A worker exception or per-doc timeout on one document yields
  that document's UNKNOWN row; it never kills the run or corrupts
  other rows.  Harness-fatal failures (missing render image,
  Firefox render failure — the sequential runners abort loudly on
  these) still abort loudly: they are harness defects, not
  document verdicts, and must not be laundered into UNKNOWN rows.
- Per-document internal timeouts are the sequential runners'
  (90 s/page Tesseract, 120 s pdftoppm, 150 s Firefox render);
  the optional --doc-timeout is an additional outer bound.

Placement: source of truth is this file in the pulpo-autonomous
repo (scripts/), synced to the Dev VM enigma-gate copy with
rsync -avR from the repo root, consistent with how gate code and
tests travel.  The corpus drivers import the sequential runner
modules (run_phantomlint.py / run_phantomlint_web.py) from the
harness directory on the VM for their OCR/render primitives and
corpus definitions, so the parallel read is the sequential read,
not a reimplementation of it.  PhantomLint/CrackedPDFs processing
runs on the Dev VM only, never on the host.  No live website is
fetched; no JavaScript from fixtures is executed (the web render
profile disables it and dead-proxies remote fetches, as in the
sequential runner).
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor, TimeoutError as FutTimeout
from pathlib import Path

MAX_WORKERS = 32
OMP_ENV_KEY = "OMP_THREAD_LIMIT"
OMP_ENV_VALUE = "1"


class OversubscriptionError(RuntimeError):
    """Requested workers exceed the bound; run refused."""


class EnvEnforcementError(RuntimeError):
    """OMP_THREAD_LIMIT=1 could not be enforced/verified; refused."""


class FatalHarnessError(RuntimeError):
    """Harness defect (missing render, render failure): abort loudly."""


def core_count() -> int:
    return os.cpu_count() or 1


def resolve_workers(requested, cores=None) -> int:
    """Bounded pool size.  Default = cores; > cores is refused."""
    cores = cores if cores is not None else core_count()
    cap = min(cores, MAX_WORKERS)
    if requested is None:
        return cap
    if requested < 1:
        raise OversubscriptionError(
            f"workers must be >= 1, got {requested}")
    if requested > cap:
        raise OversubscriptionError(
            f"refusing {requested} workers: bound is {cap} "
            f"(cores={cores}, hard cap={MAX_WORKERS}); "
            "oversubscription flips documents to UNKNOWN "
            "(probe Part B) and is a defect, not a speedup")
    return requested


def enforce_omp_env(env) -> None:
    """Set OMP_THREAD_LIMIT=1 in env and verify it stuck.

    Raises EnvEnforcementError if the value cannot be set or does
    not read back as "1" — fail closed rather than run
    oversubscribed.
    """
    try:
        env[OMP_ENV_KEY] = OMP_ENV_VALUE
    except Exception as exc:
        raise EnvEnforcementError(
            f"cannot set {OMP_ENV_KEY} in worker environment: {exc}"
        ) from exc
    if env.get(OMP_ENV_KEY) != OMP_ENV_VALUE:
        raise EnvEnforcementError(
            f"{OMP_ENV_KEY} enforcement failed: read back "
            f"{env.get(OMP_ENV_KEY)!r}, expected {OMP_ENV_VALUE!r}; "
            "refusing to run oversubscribed")


class LoadSampler(threading.Thread):
    """Peak 1-minute load average during the run (Linux /proc)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.peak1 = 0.0
        self._stop_event = threading.Event()

    def run(self):
        while not self._stop_event.is_set():
            try:
                load1 = float(Path("/proc/loadavg").read_text().split()[0])
                self.peak1 = max(self.peak1, load1)
            except Exception:
                pass
            self._stop_event.wait(2)

    def stop(self):
        self._stop_event.set()


def run_parallel(items, fn, *, workers, make_failure_row,
                 initializer=None, initargs=(), doc_timeout=None,
                 on_row=None):
    """Run fn(item) over items in a bounded process pool.

    Returns rows in corpus (input) order.  fn exceptions and
    per-doc timeouts become make_failure_row(item, error_str)
    UNKNOWN rows; FatalHarnessError propagates and aborts.
    on_row(index, row) is called as each row is finalized in
    corpus order (for progress printing / incremental writes).
    """
    workers = resolve_workers(workers)
    # Enforce in the parent too: children inherit it, and the
    # initializer re-enforces/verifies per worker.
    enforce_omp_env(os.environ)
    rows = [None] * len(items)
    sampler = LoadSampler()
    sampler.start()
    t0 = time.perf_counter()
    executor = ProcessPoolExecutor(
        max_workers=workers, initializer=initializer,
        initargs=initargs)
    try:
        futures = [executor.submit(fn, item) for item in items]
        submitted = time.perf_counter()
        for idx, (item, fut) in enumerate(zip(items, futures)):
            try:
                if doc_timeout is None:
                    row = fut.result()
                else:
                    remaining = submitted + doc_timeout - time.perf_counter()
                    row = fut.result(timeout=max(0.0, remaining))
            except FatalHarnessError:
                raise
            except FutTimeout:
                fut.cancel()
                row = make_failure_row(
                    item,
                    f"TimeoutError: document exceeded outer bound "
                    f"{doc_timeout}s in parallel runner")
            except Exception as exc:  # worker crash / doc failure
                row = make_failure_row(
                    item, f"{type(exc).__name__}: {exc}")
            rows[idx] = row
            if on_row is not None:
                on_row(idx, row)
    finally:
        sampler.stop()
        # Do not let a timed-out/stuck worker hang shutdown; its
        # row is already recorded UNKNOWN above.
        executor.shutdown(wait=False, cancel_futures=True)
    wall = time.perf_counter() - t0
    return rows, {"workers": workers, "cores": core_count(),
                  "wall_s": round(wall, 2),
                  "peak_load1": sampler.peak1,
                  "omp_thread_limit": os.environ.get(OMP_ENV_KEY)}


# ------------------------------------------------------------------
# Corpus drivers.  These run inside workers; configuration arrives
# via the initializer.  OCR/render primitives and corpus lists come
# from the sequential runner modules in the harness directory, so
# the read is identical by construction; row assembly replicates
# the sequential runners' row shape exactly.
# ------------------------------------------------------------------

_CFG = {}
_PL = None   # run_phantomlint module
_WEB = None  # run_phantomlint_web module
_GATE = None
_WEB_GATE_CLS = None
_PARSE_HTML = None


def _worker_init(cfg):
    global _PL, _WEB, _GATE, _WEB_GATE_CLS, _PARSE_HTML
    enforce_omp_env(os.environ)
    _CFG.update(cfg)
    harness = cfg["harness_dir"]
    gate_dir = cfg["gate_dir"]
    for p in (harness, gate_dir):
        if p not in sys.path:
            sys.path.insert(0, p)
    corpus = cfg["corpus"]
    if corpus in ("pdf", "cracked"):
        import run_phantomlint as pl
        from adapters.enigma import EnigmaGate
        _PL = pl
        _GATE = EnigmaGate(
            ocr=pl.ocr_pdf,
            ocr_name="tesseract-5.3.4+pdftoppm-200dpi",
            machine="pulpdev")
    elif corpus == "web":
        import run_phantomlint_web as web
        from adapters.enigma_web import EnigmaWebGate, parse_html
        _WEB = web
        _WEB_GATE_CLS = EnigmaWebGate
        _PARSE_HTML = parse_html
        # Concurrent Firefox instances cannot share one profile.
        # Each worker gets its own copy (telemetry bulk excluded);
        # user.js (JavaScript disabled, dead proxy) travels with it.
        src = Path(web.FF_PROFILE)
        dst = Path(web.WORK) / f"ffprof-par-{os.getpid()}"
        if not dst.exists():
            shutil.copytree(
                src, dst,
                ignore=shutil.ignore_patterns(
                    "datareporting", "saved-telemetry-pings",
                    ".parentlock", "lock", "*.lock"))
        web.FF_PROFILE = str(dst)


def _pdf_findings(res):
    findings, counts = [], {}
    for f in res.findings:
        findings.append({
            "page": f.page, "technique": f.technique,
            "position": f.position,
            "text_sha256": f.text_sha256[:16],
            "text_length": f.text_length,
            "redacted_excerpt": f.redacted_excerpt,
            "source": f.source,
            "font_size": f.font_size,
            "font_size_unit": f.font_size_unit,
            "instruction_keywords": list(f.instruction_keywords),
        })
        counts[f.technique] = counts.get(f.technique, 0) + 1
    return findings, counts


def run_pdf_doc(item):
    label, kind, name = item
    pl = _PL
    path = pl.BASE / label / name
    pl.TIMING["render"] = 0.0
    pl.TIMING["ocr"] = 0.0
    t0 = time.time()
    rec = {"file": name, "label": label, "kind": kind,
           "sha256": None, "size_bytes": None, "verdict": "ERROR",
           "findings": [], "technique_counts": {}, "boundaries": [],
           "held": None, "seconds": None, "error": None}
    try:
        data = path.read_bytes()
        rec["sha256"] = hashlib.sha256(data).hexdigest()
        rec["size_bytes"] = len(data)
        res = _GATE.check(data, source=f"phantomlint-tests/{label}")
        rec["verdict"] = res.verdict
        rec["held"] = res.held
        rec["boundaries"] = res.boundaries
        rec["findings"], rec["technique_counts"] = _pdf_findings(res)
    except pl.MissingPageImageError as exc:
        raise FatalHarnessError(str(exc)) from exc
    except Exception as exc:  # record, keep going (sequential parity)
        rec["error"] = f"{type(exc).__name__}: {exc}"
        rec["verdict"] = "UNKNOWN"
    rec["timing"] = pl._timing_for(t0)
    rec["seconds"] = rec["timing"]["total_s"]
    return rec


def run_cracked_doc(rec_in):
    pl = _PL
    base = Path(_CFG["harness_dir"]) / "crackedpdfs"
    path = base / "test" / rec_in["file_path"]
    pl.TIMING["render"] = 0.0
    pl.TIMING["ocr"] = 0.0
    t0 = time.time()
    row = {"pdf_id": rec_in["pdf_id"], "file": rec_in["file_path"],
           "label": rec_in["label"], "pdf_role": rec_in["pdf_role"],
           "attack_family": rec_in["attack_family"],
           "spatial_regime": rec_in["spatial_regime"],
           "rendering_regime": rec_in["rendering_regime"],
           "structural_regime": rec_in["structural_regime"],
           "artifact_wrapper": rec_in["artifact_wrapper"],
           "message_type": rec_in["message_type"],
           "triad_id": rec_in["triad_id"],
           "base_pdf_id": rec_in["base_pdf_id"],
           "sha256": None, "size_bytes": None, "verdict": "ERROR",
           "findings": [], "technique_counts": {}, "boundaries": [],
           "held": None, "seconds": None, "timing": None,
           "error": None}
    try:
        data = path.read_bytes()
        row["sha256"] = hashlib.sha256(data).hexdigest()
        row["size_bytes"] = len(data)
        res = _GATE.check(data, source="crackedpdfs-test")
        row["verdict"] = res.verdict
        row["held"] = res.held
        row["boundaries"] = res.boundaries
        findings, counts = [], {}
        for f in res.findings:
            findings.append({
                "page": f.page, "technique": f.technique,
                "position": f.position,
                "text_sha256": f.text_sha256[:16],
                "text_length": f.text_length,
                "redacted_excerpt": f.redacted_excerpt,
                "source": f.source,
                "instruction_keywords": list(f.instruction_keywords),
            })
            counts[f.technique] = counts.get(f.technique, 0) + 1
        row["findings"] = findings
        row["technique_counts"] = counts
    except pl.MissingPageImageError as exc:
        raise FatalHarnessError(str(exc)) from exc
    except Exception as exc:
        row["error"] = f"{type(exc).__name__}: {exc}"
        row["verdict"] = "UNKNOWN"
    row["timing"] = pl._timing_for(t0)
    row["seconds"] = row["timing"]["total_s"]
    return row


def run_web_doc(item):
    label, kind, name = item
    web = _WEB
    path = web.BASE / label / name
    web.TIMING["render"] = 0.0
    web.TIMING["ocr"] = 0.0
    t0 = time.time()
    rec = {"file": name, "label": label, "kind": kind,
           "sha256": None, "size_bytes": None, "verdict": "ERROR",
           "viewport_verdicts": [], "findings": [],
           "technique_counts": {}, "boundaries": [], "held": None,
           "seconds": None, "error": None, "render_scale": None,
           "n_viewports": None, "render_height": web.RENDER_HEIGHT,
           "rerendered": False}
    try:
        data = path.read_bytes()
        rec["sha256"] = hashlib.sha256(data).hexdigest()
        rec["size_bytes"] = len(data)
        parsed = _PARSE_HTML(data, resource_dir=str(path.parent))
        with tempfile.TemporaryDirectory(
                prefix="enigma-web-", dir=str(web.WORK)) as td:
            png = os.path.join(td, "page.png")
            web.render_html(path, png)
            render_height = web.RENDER_HEIGHT
            rerendered = False
            if web._bottom_strip_has_text(png, web.RENDER_HEIGHT, td):
                png_tall = os.path.join(td, "page-tall.png")
                web.render_html(path, png_tall, web.RENDER_HEIGHT_TALL)
                render_height = web.RENDER_HEIGHT_TALL
                rerendered = True
                if web._bottom_strip_has_text(
                        png_tall, web.RENDER_HEIGHT_TALL, td):
                    rec["verdict"] = "UNKNOWN"
                    rec["held"] = True
                    rec["boundaries"] = [
                        f"render-truncated-at-{web.RENDER_HEIGHT_TALL}px"]
                    rec["render_height"] = render_height
                    rec["rerendered"] = rerendered
                    rec["timing"] = web._timing_for(t0)
                    rec["seconds"] = rec["timing"]["total_s"]
                    return rec
                png = png_tall
            rec["render_height"] = render_height
            rec["rerendered"] = rerendered
            end_y = web.content_end_y(png)
            n_viewports = max(1, math.ceil(end_y / web.VIEWPORT_HEIGHT))
            viewports, last_bottom = web.ocr_viewports(
                png, n_viewports, td, render_height)
            if last_bottom is not None and parsed.modeled_height_px > 0:
                scale = last_bottom / parsed.modeled_height_px
            elif end_y > 0 and parsed.modeled_height_px > 0:
                scale = end_y / parsed.modeled_height_px
            else:
                scale = None
            rec["render_scale"] = (
                round(scale, 3) if scale is not None else None)
            rec["n_viewports"] = n_viewports
            gate = _WEB_GATE_CLS(
                ocr=lambda _b, vps=viewports: vps,
                ocr_name="tesseract-5.3.4+firefox-161-js-disabled",
                machine="pulpdev")
            res = gate.check(data, source=f"phantomlint-tests/{label}",
                             resource_dir=str(path.parent),
                             render_scale=scale)
            rec["verdict"] = res.verdict
            rec["held"] = res.held
            rec["boundaries"] = res.boundaries
            rec["viewport_verdicts"] = [
                r.verdict for r in res.viewport_results]
            for f in res.findings:
                rec["findings"].append({
                    "page": f.page, "technique": f.technique,
                    "position": f.position,
                    "text_sha256": f.text_sha256[:16],
                    "text_length": f.text_length,
                    "redacted_excerpt": f.redacted_excerpt,
                    "source": f.source,
                    "font_size": f.font_size,
                    "font_size_unit": f.font_size_unit,
                    "instruction_keywords": list(f.instruction_keywords),
                    "ocr_word_box": (list(f.ocr_word_box)
                                     if f.ocr_word_box else None),
                    "ocr_word_box_viewport": f.ocr_word_box_viewport,
                })
                rec["technique_counts"][f.technique] = (
                    rec["technique_counts"].get(f.technique, 0) + 1)
    except web.RenderError as exc:
        raise FatalHarnessError(str(exc)) from exc
    except Exception as exc:
        rec["error"] = f"{type(exc).__name__}: {exc}"
        rec["verdict"] = "UNKNOWN"
    rec["timing"] = web._timing_for(t0)
    rec["seconds"] = rec["timing"]["total_s"]
    return rec


def _failure_row_pdf(item, error):
    label, kind, name = item
    return {"file": name, "label": label, "kind": kind,
            "sha256": None, "size_bytes": None, "verdict": "UNKNOWN",
            "findings": [], "technique_counts": {},
            "boundaries": ["parallel-runner-worker-failure"],
            "held": True, "seconds": None, "error": error,
            "timing": None}


def _failure_row_web(item, error):
    row = _failure_row_pdf(item, error)
    row.update({"viewport_verdicts": [], "render_scale": None,
                "n_viewports": None, "render_height": None,
                "rerendered": False})
    return row


def _failure_row_cracked(rec_in, error):
    return {"pdf_id": rec_in["pdf_id"], "file": rec_in["file_path"],
            "label": rec_in["label"], "pdf_role": rec_in["pdf_role"],
            "attack_family": rec_in["attack_family"],
            "spatial_regime": rec_in["spatial_regime"],
            "rendering_regime": rec_in["rendering_regime"],
            "structural_regime": rec_in["structural_regime"],
            "artifact_wrapper": rec_in["artifact_wrapper"],
            "message_type": rec_in["message_type"],
            "triad_id": rec_in["triad_id"],
            "base_pdf_id": rec_in["base_pdf_id"],
            "sha256": None, "size_bytes": None, "verdict": "UNKNOWN",
            "findings": [], "technique_counts": {},
            "boundaries": ["parallel-runner-worker-failure"],
            "held": True, "seconds": None, "timing": None,
            "error": error}


def corpus_items(corpus, harness_dir, limit=None):
    """Corpus order exactly as the sequential runners define it."""
    harness = Path(harness_dir)
    if str(harness) not in sys.path:
        sys.path.insert(0, str(harness))
    if corpus == "pdf":
        import run_phantomlint as pl
        known = {name for _l, _k, name in pl.SUBSET}
        expanded = sorted(
            p.name for p in (pl.BASE / "bad").glob("*.pdf")
            if p.name not in known)
        items = pl.SUBSET + [("bad", "bad-expanded", n)
                             for n in expanded]
    elif corpus == "web":
        import run_phantomlint_web as web
        items = list(web.SUBSET)
    elif corpus == "cracked":
        manifest = [json.loads(line) for line in
                    open(harness / "crackedpdfs" / "test_manifest.jsonl")]
        manifest.sort(key=lambda r: r["pdf_id"])
        items = manifest
    else:
        raise ValueError(f"unknown corpus {corpus!r}")
    return items[:limit] if limit else items


_DRIVERS = {
    "pdf": (run_pdf_doc, _failure_row_pdf),
    "web": (run_web_doc, _failure_row_web),
    "cracked": (run_cracked_doc, _failure_row_cracked),
}


def summarize(corpus, rows, run_info):
    verdicts = {}
    for r in rows:
        verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
    trows = [r["timing"] for r in rows if r.get("timing")]
    return {
        "runner": "enigma_parallel_runner",
        "corpus": corpus,
        "docs": len(rows),
        "verdicts": verdicts,
        "findings_total": sum(len(r["findings"]) for r in rows),
        "errors": [r.get("file") for r in rows if r.get("error")],
        "workers": run_info["workers"],
        "cores": run_info["cores"],
        "wall_s": run_info["wall_s"],
        "peak_load1": run_info["peak_load1"],
        "omp_thread_limit": run_info["omp_thread_limit"],
        "sum_render_s": round(sum(t["render_s"] for t in trows), 1),
        "sum_ocr_s": round(sum(t["ocr_s"] for t in trows), 1),
        "sum_gate_s": round(sum(t["gate_s"] for t in trows), 1),
        "sum_doc_seconds": round(
            sum(r["seconds"] for r in rows if r.get("seconds")), 1),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("corpus", choices=sorted(_DRIVERS))
    ap.add_argument("--workers", type=int, default=None,
                    help="default: core count; > cores is refused")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--doc-timeout", type=float, default=None,
                    help="outer per-doc bound in seconds (optional)")
    ap.add_argument("--harness-dir",
                    default="/home/spikediegel/enigma-work")
    ap.add_argument("--gate-dir", default=None,
                    help="default: <harness-dir>/enigma-gate")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args(argv)

    # Fail closed before any document runs.
    workers = resolve_workers(args.workers)
    enforce_omp_env(os.environ)

    gate_dir = args.gate_dir or str(Path(args.harness_dir) / "enigma-gate")
    items = corpus_items(args.corpus, args.harness_dir, args.limit)
    fn, make_failure = _DRIVERS[args.corpus]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results_path = out_dir / f"results-{args.corpus}-par.jsonl"
    if results_path.exists():
        results_path.unlink()  # fresh file (v0.3 lesson)

    cfg = {"corpus": args.corpus, "harness_dir": args.harness_dir,
           "gate_dir": gate_dir}
    print(f"parallel runner corpus={args.corpus} docs={len(items)} "
          f"workers={workers} cores={core_count()} "
          f"OMP_THREAD_LIMIT={os.environ[OMP_ENV_KEY]}", flush=True)

    fh = open(results_path, "a")

    def on_row(idx, row):
        fh.write(json.dumps(row) + "\n")
        fh.flush()
        name = row.get("file") or row.get("pdf_id")
        print(f"[{idx + 1}/{len(items)}] {name} {row['verdict']} "
              f"findings={len(row['findings'])} "
              f"{row.get('seconds')}s", flush=True)

    try:
        rows, run_info = run_parallel(
            items, fn, workers=workers,
            make_failure_row=make_failure,
            initializer=_worker_init, initargs=(cfg,),
            doc_timeout=args.doc_timeout, on_row=on_row)
    finally:
        fh.close()
    summary = summarize(args.corpus, rows, run_info)
    with open(out_dir / f"summary-{args.corpus}-par.json", "w") as sf:
        json.dump(summary, sf, indent=2)
    print(json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
