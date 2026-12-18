"""A deterministic stand-in for a flaky test: it fails on every second call.

Real flakiness (timing, randomness, network) is not reproducible, so this demo keeps a
call counter in a file instead. Set FLAKEFINDER_DEMO_STATE to choose where it lives.
"""
import os
import tempfile
from pathlib import Path

STATE = Path(os.environ.get("FLAKEFINDER_DEMO_STATE",
                            Path(tempfile.gettempdir()) / "flakefinder_demo_counter.txt"))


def test_sometimes_fails():
    calls = int(STATE.read_text()) if STATE.exists() else 0
    STATE.write_text(str(calls + 1))
    assert calls % 2 == 0, "simulated flaky failure"
