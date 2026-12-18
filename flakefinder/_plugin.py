"""Tiny pytest plugin: writes the outcome and execution order of every test to a JSON file."""
import json
import os

_results = {}
_order = []


def pytest_runtest_logreport(report):
    nodeid = report.nodeid
    if report.when == "call":
        if nodeid not in _order:
            _order.append(nodeid)
        _results[nodeid] = report.outcome  # passed / failed / skipped
    elif report.outcome == "failed":
        if nodeid not in _order:
            _order.append(nodeid)
        _results[nodeid] = "error"  # setup or teardown error
    elif report.when == "setup" and report.outcome == "skipped":
        _results[nodeid] = "skipped"


def pytest_sessionfinish(session):
    out = os.environ.get("FLAKEFINDER_OUT")
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            json.dump({"results": _results, "order": _order}, fh)
