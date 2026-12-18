"""Run a pytest suite many times and classify every test.

Verdicts
--------
stable           never fails
failing          fails in every run, in every order (a plain broken test)
flaky            fails only sometimes even though the order is the same
order-dependent  result changes when the order changes (shared state between tests)
"""
from __future__ import annotations

import os
import random
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import json

PACKAGE_PARENT = str(Path(__file__).resolve().parent.parent)
BAD = {"failed", "error", None}  # None: the test did not report at all


def _env(out=None):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env["PYTHONPATH"] = os.pathsep.join(p for p in (PACKAGE_PARENT, env.get("PYTHONPATH")) if p)
    if out is not None:
        env["FLAKEFINDER_OUT"] = str(out)
    return env


def collect(paths, pytest_args=()):
    """Return the node ids pytest would run, in its natural order."""
    cmd = [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider",
           *pytest_args, *paths]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=_env())
    ids = [
        line.strip() for line in proc.stdout.splitlines()
        if "::" in line and not line.startswith((" ", "ERROR", "FAILED"))
    ]
    if not ids:
        detail = (proc.stdout + proc.stderr).strip().splitlines()[-1:] or ["no output"]
        raise RuntimeError(f"pytest collected no tests ({detail[0]})")
    return ids


def run_once(order, pytest_args=()):
    """Run the tests once, in the given order. Returns (outcomes, executed order)."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.json"
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
               "-p", "flakefinder._plugin", "-p", "no:randomly", *pytest_args, *order]
        subprocess.run(cmd, capture_output=True, text=True, env=_env(out))
        if not out.exists():
            return {}, []
        data = json.loads(out.read_text(encoding="utf-8"))
    return data["results"], data["order"]


def shuffled_orders(ids, count, seed):
    """``count`` reproducible random permutations of ``ids``."""
    rng = random.Random(seed)
    orders = []
    for _ in range(count):
        order = list(ids)
        rng.shuffle(order)
        orders.append(order)
    return orders


@dataclass
class TestVerdict:
    __test__ = False  # not a pytest test class

    nodeid: str
    verdict: str
    original_failures: int
    original_runs: int
    shuffled_failures: int
    shuffled_runs: int
    hint: str = ""


def classify(original, shuffled):
    """Classify one test from its outcomes in original-order and shuffled-order runs."""
    o_bad = sum(1 for outcome in original if outcome in BAD)
    s_bad = sum(1 for outcome in shuffled if outcome in BAD)
    if original and o_bad == len(original):
        return "order-dependent" if shuffled and s_bad < len(shuffled) else "failing"
    if 0 < o_bad < len(original):
        return "flaky"
    if s_bad:
        return "order-dependent"
    return "stable"


@dataclass
class Detection:
    seed: int
    runs: int
    shuffles: int
    verdicts: list = field(default_factory=list)

    @property
    def problems(self):
        return [v for v in self.verdicts if v.verdict in ("flaky", "order-dependent")]


def detect(paths, runs=5, shuffles=5, seed=1234, pytest_args=()):
    ids = collect(paths, pytest_args)
    original_runs = [run_once(ids, pytest_args) for _ in range(runs)]
    shuffled_runs = [run_once(order, pytest_args) for order in shuffled_orders(ids, shuffles, seed)]

    verdicts = []
    for nodeid in ids:
        original = [results.get(nodeid) for results, _ in original_runs]
        shuffled = [results.get(nodeid) for results, _ in shuffled_runs]
        verdict = classify(original, shuffled)
        hint = ""
        if verdict == "order-dependent":
            hint = _hint(nodeid, shuffled_runs)
        verdicts.append(TestVerdict(
            nodeid, verdict,
            sum(1 for o in original if o in BAD), len(original),
            sum(1 for o in shuffled if o in BAD), len(shuffled), hint,
        ))
    return Detection(seed, runs, shuffles, verdicts)


def _hint(nodeid, shuffled_runs):
    """Describe one order in which the test behaved differently from the original order."""
    for results, order in shuffled_runs:
        outcome = results.get(nodeid)
        if outcome in BAD and nodeid in order:
            position = order.index(nodeid)
            before = order[position - 1] if position else None
            if before:
                return f"fails when it runs right after {before}"
            return "fails when it runs first"
    return "passes only in some orders"


def render(detection):
    rows = [("VERDICT", "TEST", "FAILS (original / shuffled)")]
    for v in detection.verdicts:
        rows.append((v.verdict, v.nodeid,
                     f"{v.original_failures}/{v.original_runs}  {v.shuffled_failures}/{v.shuffled_runs}"))
    widths = [max(len(row[i]) for row in rows) for i in range(3)]
    lines = [
        f"flakefinder: {detection.runs} runs in original order + {detection.shuffles} shuffled "
        f"(seed {detection.seed}), {len(detection.verdicts)} tests"
    ]
    for row in rows:
        lines.append("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())
    hints = [v for v in detection.verdicts if v.hint]
    if hints:
        lines.append("")
        lines.append("Hints:")
        lines.extend(f"  {v.nodeid}: {v.hint}" for v in hints)
    lines.append("")
    problems = len(detection.problems)
    lines.append(f"{problems} flaky or order-dependent test(s) found" if problems
                 else "no flaky or order-dependent tests found")
    return "\n".join(lines)
