# FedEx Process Mining Extension — Strictly Synthetic PM4Py Smoke-Test Plan

## 1. Purpose and restrictions
Demonstrate that Python/PM4Py can ingest a fully artificial shipment-event table, derive a Directly-Follows Graph (DFG), run Inductive Miner, summarize trace variants, and calculate simple dwell/rehandling measures. The exercise is **not** a FedEx reconstruction, quality audit, SOP-conformance finding or model-performance evaluation. No protected route, scan, SOP, case or operational values may be used. Public repository use remains subject to internal clearance; do not publish unauthorized material.

## 2. Artificial toy workflow
Fictitious facilities `HUB_A`, `CORRIDOR_X`, `HUB_B`; invented activities:

`origin_arrival → origin_sort → load → linehaul_departure → destination_arrival → destination_sort → onward_handoff`.

Implemented scenarios (seed 42, 200 cases, 20 of each): normal, rework, recovered exception, terminal failure, censored, duplicate, missing timestamp, late ingestion, revised deadline, unmapped code. Frequencies, durations and dates are arbitrary software-test parameters, never empirical estimates. Diversion, returns, reassignment, missing timezone and simulated drift are possible future extensions, not claimed as implemented here.

## 3. Artificial schema and observation contract
Original event fields remain; `deadline_snapshot_utc` and `deadline_snapshot_available_utc` provide explicit synthetic deadline version history. The initial deadline becomes available at origin-entry receipt; the revision becomes available at destination-sort receipt. `service_deadline_utc` is a retrospective final commitment and `completion_status` is a retrospective outcome; both are deliberately excluded from the predictor interface. Ground truth is a separate file for generator testing, never a predictor input. Event activity, location and corridor in this toy generator are assumed immutable and available on receipt. A real system would require approved field-level provenance, plan versioning, availability timestamps and scan mappings; the toy contract does not establish those properties for FedEx.

## 4. Point-in-time prediction policy
| Stage | Synthetic anchor | Cutoff |
|---|---|---|
| P1 | First valid origin-sort receipt | Receipt timestamp; reject if line-haul departure or later stage/terminal is already observable |
| P2 | First valid line-haul departure receipt | Receipt timestamp; reject if destination entry or later stage/terminal is already observable |
| P3 | First valid destination-arrival receipt | Receipt timestamp; reject if terminal is already observable |

P1 approximates the proposed origin processing point; this generator lacks a scheduled departure field, so eligibility before planned departure cannot be empirically certified. Occurrence and ingestion must both be valid and no later than the cutoff; ingestion earlier than occurrence is invalid. Simultaneously received events are observable together. A delayed earlier scan cannot create a retroactive prediction. Exact projected duplicate rows collapse only after the as-of filter; conflicting observable IDs fail closed. Missing ingestion means not observable. Select the latest explicitly published deadline version from visible records; if absent, report unknown deadline/slack rather than using a final value. Conflicting versions at the same publication time fail closed.

`prediction_prefixes.py` enforces separate conventional and added process columns. Features include current facility/corridor, deadline availability and slack, observed activity/count, elapsed time, observed adjacent dwell, time since latest event, repeated sorts, exception and recovery counts. The last event has no forward dwell value. Unknown fields, IDs, stage timestamps, outcomes, final deadline, truth scenario, extraction data, and retrospective next-event dwell are not model inputs. Prefix metadata are exported separately; no supervised model is fit. Real label maturity, censoring and train-only feature/reference estimation remain later tasks.

## 5. Execution and acceptance
Use the pinned clean procedure in [`verification/README.md`](verification/README.md). The runner regenerates the artificial data, executes the full pytest suite without skips, runs PM4Py twice, compares deterministic outputs, checks actual discovery counts and records hashes of every output. Full-trace cleaning, DFG and variants use retrospective events only; that table must never enter a prediction model.

| Check | Required evidence |
|---|---|
| Case identity and temporal split | All prefixes of a shipment share its 60/20/20 case-start split |
| Mapping and duplicates | Invented codes, missing/unmapped scans, distinct-ID rehandling, duplicate records audited |
| Censoring and recovery | Incomplete cases not fabricated as successes; recovered exception separate |
| Discovery | Actual nonempty DFG and parseable Inductive Miner PNML |
| P1/P2/P3 point-in-time features | Explicit independent expected values, truncation equivalence, future-event/outcome/final-deadline mutation invariance, late/missing ingestion, known vs unknown deadline revisions, same-time and terminal boundaries, allowlist tests |
| Reproducibility | Python and dependencies pinned; clean full pytest log; SHA-256 manifest; independent repeated runs; PNML may have unstable internal IDs and is hashed per run |

## 6. Actual repository organization
- Root: `requirements.txt`, `.python-version`, `Month1_Checkpoint_Summary.md`, this plan and the other four preparatory deliverables.
- `synthetic_smoke_test/`: generator, retrospective validation, point-in-time feature module, PM4Py runner, tests, `data/` and `outputs/`.
- `verification/`: execution and evidence-index scripts; generated `evidence/` after successful verification.
- Root `Month1_Evidence_Index.md`: generated after the evidence commit; immutable GitHub links for all six preparatory documents, source and results.

The reviewed historical files are not replaced by claims of execution. The corrected source must actually run and the new evidence must be committed before requesting scientific gate closure. Synthetic findings demonstrate software behavior under artificial assumptions only.
