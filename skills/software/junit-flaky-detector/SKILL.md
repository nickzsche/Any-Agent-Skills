---
name: junit-flaky-detector
description: Use when repeated CI runs produce different JUnit results and you need to identify flaky tests from the XML.
---

# JUnit Flaky Test Detector

Compares JUnit XML reports from several runs of the same suite and classifies
each test as flaky (both passed and failed), always failing, or stable. It reads
existing reports; it does not run tests or retry them.

## When to use

- A pipeline failed on a branch but passed on re-run and nobody knows which test
  is responsible.
- After a dependency upgrade or test-isolation change, to see which tests are
  nondeterministic across saved CI artifacts.
- Building a quarantine list: tests that passed at least once and failed at
  least once are the flake set.
- Distinguishing "one broken test" from "flaky test" when triaging red builds.

Not for: diagnosing why a test is flaky (no logs or diffs are read), xUnit
formats other than JUnit XML, or single-run reports — one report can never
prove flakiness.

## Inputs

- Two or more JUnit XML files from separate runs of the same test suite
  (pytest `--junitxml`, Jest `--reporters=jest-junit`, Maven/Gradle Surefire,
  GitHub Actions artifacts, etc.).
- Optional `--fail-on-flaky` to turn the exit code into a CI gate.

## Steps

1. Collect at least three report files; store them under stable names
   (`run-1.xml`, `run-2.xml`, ...) so failures are reproducible.
2. Run the script over all reports:
   `python3 scripts/flaky_tests.py reports/*.xml`.
3. Read the three sections:
   - `flaky`: passed in some runs and failed in others — these are the merge
     blockers to quarantine or investigate first.
   - `always failing`: failed in every run; treat as a normal broken test, not a
     flake.
   - `stable`: never failed (passes and skips are both listed here with their
     counts).
4. Re-run only the flagged tests repeatedly (e.g. `pytest --count=20`) to
   confirm, and fix the shared state, clock, port or ordering assumption.
5. For CI, add `--fail-on-flaky` once the flake list is empty.

## Expected output

A header with the report count, then one section per class with the count and a
line for each test: `suite::name [F fail / P pass / S skip in R runs]`. With
`--json`, the same data as `{"flaky": [...], "always_failing": [...],
"stable": [...]}`.

## Worked example

`examples/run-1.xml`, `run-2.xml` and `run-3.xml` are three runs where
`test_checkout_timeout` failed only in run 2:

```bash
$ python3 scripts/flaky_tests.py examples/run-*.xml
JUnit reports scanned: 3
flaky (1)
  tests.test_api::test_checkout_timeout  [1 fail / 2 pass / 0 skip in 3 runs]
always failing (1)
  tests.test_api::test_legacy_endpoint  [3 fail / 0 pass / 0 skip in 3 runs]
stable (1)
  tests.test_api::test_ok  [0 fail / 3 pass / 0 skip in 3 runs]
```

`test_checkout_timeout` is the flake to quarantine; `test_legacy_endpoint` is
plain broken. With `--fail-on-flaky`, this run exits 1.

## Failure cases

- **Same suite, different test sets**: a test that only appears in one report
  counts as `runs = 1`; it cannot be classified flaky and is reported in
  `stable`. Make sure the reports are the same suite.
- **Parametrized tests**: grouping is by `classname` plus `name` exactly as
  written in the XML. If your runner embeds random seeds or timestamps in
  names, the same test appears as separate stable entries.
- **Skips are not failures**: a test skipped in one run and passed in others is
  stable, not flaky. Investigate skip reasons separately.
- **Setup/teardown errors** are reported as `<error>` and count as failures.
- Malformed XML or missing files exit 2 with an error on stderr.
- **One run only**: always reports zero flaky tests; flakiness needs at least
  two runs.

## Verify

```bash
python3 scripts/flaky_tests.py --self-test
```

The self-test builds three temporary reports with one flaky, one always-failing,
one stable and one skipped test, asserts the classification and counts, and
checks that `--fail-on-flaky` exits 1 while `--json` still emits valid JSON.
