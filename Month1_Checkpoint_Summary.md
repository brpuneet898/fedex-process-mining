# FedEx Process Mining Extension — Month-1 scientific verification checkpoint

## Submission scope and status
This checkpoint responds to the professor's targeted scientific corrections at reviewed commit `2d0fc508d2beb3e5f5766cd42885e391015b43dc`. The six preparatory deliverables remain provisional. The Scenario B budget preference and conditional data-request approval remain unchanged; neither is an authorization to access operational data. This revision does not reopen those decisions or assert that written access, corridor selection, secure environment, confidentiality, or reporting/publication permission has been established.

**Scientific gate: OPEN pending successful execution, committed evidence and professor review.** The historical run was synthetic. Updated results must be regenerated from the corrected source; do not cite historical prefix counts as current.

## Scope to preserve
One selected origin hub → one principal line-haul corridor → one selected destination hub; one pseudonymous individual shipment trace (multi-piece interpretation pending); later evidence-based Month-2 Go / Conditional Go / No-Go. The independent Transportation Science research track remains separate.

## Six preparatory deliverables (actual repository filenames)
1. [`Data_Readiness_Authorization_Matrix.md`](Data_Readiness_Authorization_Matrix.md): authorization/readiness matrix and Centre-mediated request checklist.
2. [`Event_Schema_v0.1.csv`](Event_Schema_v0.1.csv): provisional machine-readable schema; not an approved FedEx schema v1.0.
3. [`FedEx_Scan_Code_Mapping_Questions.md`](FedEx_Scan_Code_Mapping_Questions.md): Centre-routed operational mapping and semantics questions.
4. [`Data_Quality_Audit_Plan.md`](Data_Quality_Audit_Plan.md): planned quality audit, denominators, thresholds, censoring safeguards and decision rules; no empirical measurements.
5. [`Month1_Checkpoint_Summary.md`](Month1_Checkpoint_Summary.md): this submission note.
6. [`Synthetic_PM4Py_Smoke_Test_Plan.md`](Synthetic_PM4Py_Smoke_Test_Plan.md): artificial-only design and executable verification specification.

## Scientific corrections and evidence
| Professor's requirement | Implementation / evidence |
|---|---|
| P1/P2/P3 leakage | `synthetic_smoke_test/prediction_prefixes.py` projects to permitted raw fields, filters event occurrence AND ingestion before deduplication, uses versioned deadline availability, and exports exact conventional/process-aware predictor allowlists. The actual predictor interface is tested under truncation, future perturbations, delayed reporting, unknown availability, and deadline revisions. |
| Reproducibility | `.python-version`, `requirements.txt`, `verification/verify_month1.py` and `verification/README.md` specify the clean run. Successful execution produces `verification/evidence/` with actual logs, package freeze, JUnit results, SHA-256 and a run manifest. |
| Traceability | The six filenames above match the repository. `verification/build_evidence_index.py` creates `Month1_Evidence_Index.md` after the output commit, with immutable source/output links and verified committed artifact hashes. |
| Synthetic/empirical separation | Full-trace outputs are retrospective synthetic descriptions only. Predictors are isolated from retrospective dwell, outcomes and final deadline. No model trained, no FedEx data accessed or evaluated. |

## Current status and dependencies
| Topic | Status |
|---|---|
| Preparatory documents | Present; subject to professor/authorized domain review |
| Synthetic discovery and quality checks | Historical evidence exists; corrected clean run required |
| Updated prediction eligibility | Receipt-time convention; late stage anchors rejected when downstream/terminal state already observable; synthetic P1 is an origin-sort proxy, not validation of a real scheduled departure rule |
| Actual corridor, scan codes, shipment unit, commitment history, outcome semantics | Not verified; await authorized domain confirmation |
| Empirical completeness, failures, conformance, predictive performance | Not measured; not inferred from synthetic results |
| Real data access and Month-2 feasibility | Not authorized by this package; written authorization and approved secure environment required |

After the successful run, commit the regenerated files, generate and commit the pinned evidence index, and send the final commit hash plus the generated verification summary. No gate closure is claimed before professor review.
