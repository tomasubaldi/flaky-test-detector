# flaky-test-detector

A small Python CLI (`flakefinder`) that runs a pytest suite many times, some of them in a
**shuffled order**, and tells you which tests are flaky or depend on the order they run in.

Flaky and order-dependent tests are one of the main reasons CI turns untrustworthy, and
the same problem makes a grader unreliable when it is used to score agent output. I wanted a
tool that separates the two causes instead of just saying "it failed once".

> **Honest scope.** A learning project, drafted with AI assistance (Claude) and reviewed by me.
> It is small on purpose and has only been tried on the example suite in `examples/` and on
> its own tests. It does not replace `pytest-randomly` or `pytest-rerunfailures`; it is a
> way to explore the idea.

## How it works

1. Collect the test ids with `pytest --collect-only`.
2. Run the suite `--runs` times in the **original order**, each in a fresh process.
3. Run it `--shuffles` times in **random orders** (reproducible with `--seed`).
4. Classify each test from its outcomes:

| Verdict | Meaning |
| --- | --- |
| `stable` | never fails |
| `failing` | fails in every run and every order: a plain broken test |
| `flaky` | fails only in some runs even though the order did not change |
| `order-dependent` | result changes when the order changes (shared state between tests) |

For order-dependent tests it also prints a hint, such as "fails when it runs first".

## Usage

```bash
pip install pytest
python -m flakefinder examples/suite
python -m flakefinder tests --runs 10 --shuffles 10 --seed 42
python -m flakefinder tests --json
python -m flakefinder tests -- -k "not slow"      # everything after -- goes to pytest
```

Exit code: `0` nothing flaky, `1` flaky or order-dependent tests found, `2` error
(for example, nothing collected).

## Example

`examples/suite` has one test of each kind. The flaky one is a deterministic stand-in
(it fails on every second call, using a counter file), because real flakiness is not
reproducible enough for a demo.

```
$ python -m flakefinder examples/suite
flakefinder: 5 runs in original order + 5 shuffled (seed 1234), 6 tests
VERDICT          TEST                                                            FAILS (original / shuffled)
failing          examples/suite/test_broken.py::test_always_fails                5/5  5/5
flaky            examples/suite/test_flaky.py::test_sometimes_fails              2/5  3/5
stable           examples/suite/test_order.py::test_a_registers_a_user           0/5  0/5
order-dependent  examples/suite/test_order.py::test_b_expects_a_registered_user  0/5  2/5
stable           examples/suite/test_stable.py::test_addition                    0/5  0/5
stable           examples/suite/test_stable.py::test_string_methods              0/5  0/5

Hints:
  examples/suite/test_order.py::test_b_expects_a_registered_user: fails when it runs first

2 flaky or order-dependent test(s) found
```

## Tests

```bash
python -m pytest
```

## Known limits

- Detection is statistical: a test that fails 1 time in 100 will usually be missed with 5 runs.
- It reorders whole tests, not setup and fixtures, and it does not support `pytest-xdist`.
- Each run is a new pytest process, so it cannot find state that only leaks inside one process
  across a different set of tests.
- A test that fails in every original run but passes in some shuffled order is reported as
  `order-dependent`, which is a heuristic.
