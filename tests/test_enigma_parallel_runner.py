"""Tests for the Enigma parallel OCR runner
(scripts/enigma_parallel_runner.py).

Approved by Mike 2026-12-31 ("Build the parallel OCR runner").
The runner is harness only: bounded document-level parallelism
with OMP_THREAD_LIMIT=1 enforced by the runner itself.  Probe
Part B measured why: naive parallel (default env) oversubscribed
4 cores (peak load 15.6) and flipped 18/20 docs to UNKNOWN;
OMP_THREAD_LIMIT=1 gave 3.19x with byte-identical receipts.
Parallelism that changes results is a defect, so these tests pin
the bound, the env enforcement, corpus-order output, and
single-doc failure isolation.  No gate code is exercised here;
corpus identity is measured by the acceptance runs on the Dev VM.
"""
import importlib.util
import os
import sys
import time
import unittest
from pathlib import Path

_RUNNER_PATH = (Path(__file__).resolve().parent.parent
                / "scripts" / "enigma_parallel_runner.py")
_spec = importlib.util.spec_from_file_location(
    "enigma_parallel_runner", _RUNNER_PATH)
runner = importlib.util.module_from_spec(_spec)
sys.modules["enigma_parallel_runner"] = runner
_spec.loader.exec_module(runner)

# Workers pickle task functions by qualified name; make this test
# module importable in worker processes under its plain name.
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.modules.setdefault("test_enigma_parallel_runner",
                       sys.modules[__name__])


def _echo(item):
    return {"file": item, "verdict": "PASS", "findings": [],
            "omp": os.environ.get("OMP_THREAD_LIMIT")}


def _sleep_reverse(item):
    # Later items finish first; output must still be corpus order.
    idx, delay = item
    time.sleep(delay)
    return {"file": f"doc-{idx}", "verdict": "PASS", "findings": []}


def _fail_one(item):
    if item == "boom":
        raise RuntimeError("worker exploded on this doc")
    return {"file": item, "verdict": "PASS", "findings": []}


def _fatal_one(item):
    if item == "fatal":
        raise runner.FatalHarnessError("missing render image")
    return {"file": item, "verdict": "PASS", "findings": []}


def _sleep_long(item):
    if item == "slow":
        time.sleep(30)
    return {"file": item, "verdict": "PASS", "findings": []}


def _failure_row(item, error):
    name = item[0] if isinstance(item, tuple) else item
    return {"file": f"doc-{name}" if isinstance(item, tuple) else name,
            "verdict": "UNKNOWN", "findings": [], "error": error}


class TestWorkerBound(unittest.TestCase):
    def test_default_is_cores(self):
        self.assertEqual(runner.resolve_workers(None, cores=4), 4)

    def test_explicit_within_bound(self):
        self.assertEqual(runner.resolve_workers(2, cores=4), 2)
        self.assertEqual(runner.resolve_workers(4, cores=4), 4)

    def test_more_workers_than_cores_refused(self):
        with self.assertRaises(runner.OversubscriptionError):
            runner.resolve_workers(5, cores=4)
        with self.assertRaises(runner.OversubscriptionError):
            runner.resolve_workers(64, cores=4)

    def test_zero_and_negative_refused(self):
        with self.assertRaises(runner.OversubscriptionError):
            runner.resolve_workers(0, cores=4)
        with self.assertRaises(runner.OversubscriptionError):
            runner.resolve_workers(-1, cores=4)

    def test_hard_cap(self):
        self.assertEqual(
            runner.resolve_workers(None, cores=256),
            runner.MAX_WORKERS)
        with self.assertRaises(runner.OversubscriptionError):
            runner.resolve_workers(runner.MAX_WORKERS + 1, cores=256)


class TestEnvEnforcement(unittest.TestCase):
    def test_sets_and_verifies(self):
        env = {}
        runner.enforce_omp_env(env)
        self.assertEqual(env["OMP_THREAD_LIMIT"], "1")

    def test_overrides_caller_value(self):
        env = {"OMP_THREAD_LIMIT": "8"}
        runner.enforce_omp_env(env)
        self.assertEqual(env["OMP_THREAD_LIMIT"], "1")

    def test_unsettable_env_fails_closed(self):
        class Frozen(dict):
            def __setitem__(self, key, value):
                raise TypeError("read-only environment")
        with self.assertRaises(runner.EnvEnforcementError):
            runner.enforce_omp_env(Frozen())

    def test_silently_dropped_value_fails_closed(self):
        class Dropping(dict):
            def __setitem__(self, key, value):
                pass  # accepts but does not store
        with self.assertRaises(runner.EnvEnforcementError):
            runner.enforce_omp_env(Dropping())


class TestRunParallel(unittest.TestCase):
    def test_env_enforced_in_workers(self):
        rows, info = runner.run_parallel(
            ["a", "b", "c"], _echo, workers=2,
            make_failure_row=_failure_row)
        self.assertEqual([r["omp"] for r in rows], ["1", "1", "1"])
        self.assertEqual(info["omp_thread_limit"], "1")
        self.assertEqual(info["workers"], 2)

    def test_output_in_corpus_order_not_completion_order(self):
        items = [(i, 0.30 - 0.05 * i) for i in range(6)]
        rows, _info = runner.run_parallel(
            items, _sleep_reverse, workers=3,
            make_failure_row=_failure_row)
        self.assertEqual([r["file"] for r in rows],
                         [f"doc-{i}" for i in range(6)])

    def test_single_doc_failure_isolated_as_unknown(self):
        rows, _info = runner.run_parallel(
            ["ok-1", "boom", "ok-2"], _fail_one, workers=2,
            make_failure_row=_failure_row)
        self.assertEqual([r["verdict"] for r in rows],
                         ["PASS", "UNKNOWN", "PASS"])
        self.assertIn("worker exploded", rows[1]["error"])

    def test_doc_timeout_isolated_as_unknown(self):
        t0 = time.perf_counter()
        rows, _info = runner.run_parallel(
            ["fast", "slow"], _sleep_long, workers=2,
            make_failure_row=_failure_row, doc_timeout=2.0)
        elapsed = time.perf_counter() - t0
        self.assertEqual(rows[0]["verdict"], "PASS")
        self.assertEqual(rows[1]["verdict"], "UNKNOWN")
        self.assertIn("TimeoutError", rows[1]["error"])
        # The stuck worker must not hang the run.
        self.assertLess(elapsed, 15)

    def test_fatal_harness_error_aborts(self):
        with self.assertRaises(runner.FatalHarnessError):
            runner.run_parallel(
                ["ok", "fatal"], _fatal_one, workers=2,
                make_failure_row=_failure_row)

    def test_oversubscribed_run_refused_before_work(self):
        with self.assertRaises(runner.OversubscriptionError):
            runner.run_parallel(
                ["a"], _echo, workers=runner.core_count() + 1,
                make_failure_row=_failure_row)


if __name__ == "__main__":
    unittest.main()
