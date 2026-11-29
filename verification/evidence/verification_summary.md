# Month-1 verification — synthetic only

Source commit: `de07753bddfc96616de3e0da8ccc7054d27b38e2`

- Clean Python 3.13.7 virtual environment; exact package pins verified against `pip freeze --all`; `pip check` passed; PM4Py 2.7.23.11.
- Full pytest suite: 28 passed, zero failures/errors/skips (see `pytest.log` and `pytest.xml`).
- Seed 42, 200 artificial cases, 1300 clean events, 12 DFG edges, 6 variants.
- Point-in-time eligible prediction prefixes: {'P1': 140, 'P2': 180, 'P3': 160}. Counts may differ from historical occurrence-only counts because reporting delay is now enforced.
- Two independent executions: all non-PNML artifacts byte-identical. Both PNML files parsed; raw PNML hashes recorded independently, byte-equal = False. No claim of canonical PNML equivalence if bytes differ.
- Explicit predictor allowlist and adversarial P1/P2/P3 tests; no outcome or final deadline input; as-of deadline snapshots and observed dwell only.
- No trained predictive model, empirical FedEx results, authorized real-data processing, or Month-2 feasibility determination.

Technical checks passed for this source snapshot. Scientific gate closure remains the professor's decision. Budget/data-request decisions unchanged.
