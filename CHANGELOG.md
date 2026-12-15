# Consolidation log

- Retained OR-Tools solver source without modifications. GA search logic is unchanged; its single evaluator import now points to `route_search_engine.py` after the SA naming refactor.
- Public `TSA` is exactly the `tsa_ve_at` search configuration (vehicle elimination + adaptive temperature; no multi-restart), refactored into `tsa_solver.py`.
- Public `SA` is the `sa_ref` search branch refactored into `sa_solver.py`. Former original P2 SA engine is now `route_search_engine.py`, used only as a neighborhood/feasibility helper.
- Removed other annealing variants, ablation/confirmation experiment drivers, and all old route JSON files.
- Kept only selected historical CSV evidence, marked reference-only, plus six core Solomon datasets.
- Added single four-algorithm comparison driver, independent validation, and small tests.

## Petaling Jaya case
- Added the 7-Eleven omega depot and the frozen directional OSRM matrices for 30 stores.
- Added reproducible operating scenarios, a deterministic zone-based baseline, and route evidence auditing. The existing solver implementations and archived Solomon run data are retained.
- Added validated outputs from 120 five-second PJ runs and manuscript drafts.

## PJ-30 formal experiment
- Kept a fixed 31-node case and independently checked the existing road snapshot and four directed sample arcs.
- Added 80-case capacity sensitivity, official reference parameters for cost and CO₂ estimation, an independently re-audited 60-second experiment, and paired sensitivity analysis.
- Performed one guided local search invocation per scenario and ten each for SA, enhanced TSA and GA. The deterministic geographic rule is evaluated once per scenario. Outputs carry scenario and implementation hashes.

## Five-second pilot archive
- Added original five-second PJ trial outputs, exact scenario inputs, and pilot summary.
