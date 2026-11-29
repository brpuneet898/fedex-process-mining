# Month-1 clean verification and evidence publication

**Synthetic only.** No real operational data, real SOP or protected identifiers may be accessed or processed without written authorization and an approved secure environment. Scenario B budget preference and conditional data-request approval are unchanged. Internal/public reporting permission is separate.

## Prerequisites
- Git and CPython **3.13.7**, x86-64 Windows/Linux; use `py -3.13 --version` on Windows or `python3.13 --version` on Linux. If another patch version is installed, use the exact 3.13.7 executable (available from python.org); the runner rejects mismatches. No Graphviz executable is required for PNML/CSV output (no rendering).
- Network access to an approved Python package index. Exact candidate pins include PM4Py 2.7.23.11 (the historical repository's recorded version), numpy, pandas, pytest and transitive packages. The clean run must actually confirm wheel resolution, exact freeze and `pip check`. If any pin fails, do not silently relax it; revise the pin with evidence, commit it, rerun all checks.
- Start from the professor-reviewed repository snapshot; overlay the supplied patch, commit source first. Keep real data out of the repository. Obtain internal permission before pushing to the currently public repository.

## Windows PowerShell (repository root)

```powershell
# Confirm clean baseline and review the patch after copying it in.
git status --short
git diff --stat
py -3.13 --version
# Stage exactly the supplied replacements/additions (not arbitrary local data).
git add -- .gitattributes .python-version requirements.txt Month1_Checkpoint_Summary.md Synthetic_PM4Py_Smoke_Test_Plan.md synthetic_smoke_test/generate_synthetic_log.py synthetic_smoke_test/validate_and_build_log.py synthetic_smoke_test/run_pm4py_smoke_test.py synthetic_smoke_test/useful_commands.md synthetic_smoke_test/prediction_prefixes.py synthetic_smoke_test/tests/test_synthetic_pipeline.py synthetic_smoke_test/tests/test_prediction_leakage.py verification/README.md verification/verify_month1.py verification/build_evidence_index.py
git diff --cached --stat
git commit -m "Correct Month-1 point-in-time leakage and verification protocol"
# Must be clean; runner checks this itself.
py -3.13 verification/verify_month1.py
if ($LASTEXITCODE -ne 0) { throw "Verification failed. Do not commit stale evidence." }
# Review actual logs and hashes before committing generated artifacts.
Get-Content verification/evidence/verification_summary.md
Get-Content verification/evidence/pytest.log
Get-Content verification/evidence/SHA256SUMS.txt
git add -- synthetic_smoke_test/data synthetic_smoke_test/outputs verification/evidence
git diff --cached --stat
git commit -m "Record clean synthetic Month-1 test and smoke-run evidence"
# Commit-pinned links cannot point to their own future commit. Build after evidence commit.
py -3.13 verification/build_evidence_index.py
if ($LASTEXITCODE -ne 0) { throw "Evidence index failed. Do not claim completion." }
git add -- Month1_Evidence_Index.md
git commit -m "Index immutable Month-1 scientific evidence"
git status --short
git log -3 --oneline
# Only push if repository publication is permitted.
git push origin HEAD:main
git rev-parse HEAD
```

On Linux use `python3.13` instead of `py -3.13`, `cat` instead of `Get-Content`, and stop on errors (e.g. `set -e`). Do not force-push or override a failed command. If the remote branch has moved, reconcile changes before applying this patch. If run from a branch other than main, use the appropriate approved push/PR workflow instead.

## What the runner does
The runner checks the exact Python patch version and clean Git status, extracts the committed allowlisted source files into a fresh temporary directory, then creates a brand-new virtual environment. It records the exact source commit, installs pinned packages with `--no-deps --only-binary=:all:`, validates the complete environment, executes full pytest (including mandatory PM4Py discovery), runs two independent synthetic generations and smoke tests, verifies expected historical descriptive counts (200 cases, 1300 valid events, 12 DFG edges, six variants), compares non-PNML bytes and records all SHA-256 values. It does not load any pre-existing dataset. A failure aborts before successful evidence is copied and prints the retained temporary diagnostics path. Historical outputs can remain in the repo after a failed run; never present them as corrected results.

The corrected prediction-prefix counts may be smaller than occurrence-only historical counts because late-ingested anchors are excluded when later states have already been observed. `prediction_prefix_index.csv` (metadata) and `prediction_features.csv` (allowlisted inputs) align by row order. No outcome, ground truth, full-case dwell or final deadline is in the feature matrix. No model performance is measured.

PM4Py PNML serialization may assign nondeterministic internal identifiers; both independent files are checked for parseability and each raw hash recorded. A hash difference alone is not a failure for this artifact; no structural equivalence claim is made from parsing alone. All other data/output bytes must match exactly in the two runs. Exact raw output hashes are preserved by `.gitattributes`.

## Evidence and submission
Three commits prevent the self-referential-hash problem: source, actual generated evidence, then index. The index script checks source ancestry, equality of source blobs, existence of evidence files and checksums of committed generated bytes before it writes immutable links. Send the final hash, index URL and contents of `verification/evidence/verification_summary.md`. The manifest distinguishes the source and evidence snapshot. Technical PASS is not an empirical FedEx finding or professor approval; the scientific gate remains open pending review.
