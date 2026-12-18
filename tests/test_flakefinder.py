import json
import subprocess
import sys
from pathlib import Path

import pytest

from flakefinder.core import classify, detect, shuffled_orders

ROOT = Path(__file__).resolve().parent.parent
SUITE = str(ROOT / "examples" / "suite")


@pytest.mark.parametrize(
    "original, shuffled, expected",
    [
        (["passed"] * 3, ["passed"] * 3, "stable"),
        (["passed"] * 3, [], "stable"),
        (["failed"] * 3, ["failed"] * 3, "failing"),
        (["failed"] * 3, [], "failing"),
        (["passed", "failed", "passed"], ["passed"] * 3, "flaky"),
        (["passed"] * 3, ["passed", "failed", "passed"], "order-dependent"),
        (["failed"] * 3, ["passed", "failed"], "order-dependent"),
        (["passed", "error"], ["failed"], "flaky"),
        (["passed"] * 2, [None, "passed"], "order-dependent"),
        (["skipped"] * 2, ["skipped"], "stable"),
    ],
)
def test_classify_rules(original, shuffled, expected):
    assert classify(original, shuffled) == expected


def test_shuffled_orders_are_reproducible_and_complete():
    ids = [f"t{i}" for i in range(10)]
    first = shuffled_orders(ids, 4, seed=7)
    assert first == shuffled_orders(ids, 4, seed=7)
    assert first != shuffled_orders(ids, 4, seed=8)
    assert all(sorted(order) == sorted(ids) for order in first)


def test_example_suite_is_classified_correctly(monkeypatch, tmp_path):
    monkeypatch.setenv("FLAKEFINDER_DEMO_STATE", str(tmp_path / "counter.txt"))
    detection = detect([SUITE], runs=4, shuffles=6, seed=1234)
    verdicts = {v.nodeid.split("::")[1]: v.verdict for v in detection.verdicts}
    assert verdicts == {
        "test_always_fails": "failing",
        "test_sometimes_fails": "flaky",
        "test_a_registers_a_user": "stable",
        "test_b_expects_a_registered_user": "order-dependent",
        "test_addition": "stable",
        "test_string_methods": "stable",
    }
    order_dependent = next(v for v in detection.verdicts if v.verdict == "order-dependent")
    assert "runs first" in order_dependent.hint or "right after" in order_dependent.hint
    assert {v.verdict for v in detection.problems} == {"flaky", "order-dependent"}


def run_cli(*args, env_state, cwd=ROOT):
    import os

    env = dict(os.environ, FLAKEFINDER_DEMO_STATE=str(env_state))
    return subprocess.run(
        [sys.executable, "-m", "flakefinder", *args],
        cwd=cwd, capture_output=True, text=True, env=env,
    )


def test_cli_reports_problems_with_exit_code_1_and_json(tmp_path):
    proc = run_cli(SUITE, "--runs", "3", "--shuffles", "5", "--json",
                   env_state=tmp_path / "c.txt")
    assert proc.returncode == 1
    payload = json.loads(proc.stdout)
    assert payload["seed"] == 1234
    assert {t["verdict"] for t in payload["tests"]} >= {"flaky", "order-dependent", "stable"}


def test_cli_exit_code_0_when_the_suite_is_clean(tmp_path):
    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    proc = run_cli(str(clean), "--runs", "2", "--shuffles", "2", env_state=tmp_path / "c.txt")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "no flaky or order-dependent tests found" in proc.stdout


def test_cli_passes_extra_arguments_to_pytest(tmp_path):
    proc = run_cli(SUITE, "--runs", "2", "--shuffles", "2", "--json", "--",
                   "-k", "addition", env_state=tmp_path / "c.txt")
    assert proc.returncode == 0
    assert [t["nodeid"].split("::")[1] for t in json.loads(proc.stdout)["tests"]] == ["test_addition"]


def test_cli_exit_code_2_when_nothing_is_collected(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    proc = run_cli(str(empty), env_state=tmp_path / "c.txt")
    assert proc.returncode == 2
    assert proc.stderr.startswith("error:")
