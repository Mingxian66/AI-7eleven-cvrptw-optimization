# AI‑7Eleven | CVRPTW optimization

This research project evaluates **SA, TSA, GA and OR-Tools** on the Solomon 100-customer benchmark and a semi-synthetic Petaling Jaya delivery case. Petaling Jaya uses 30 stores and the 7-Eleven omega depot. The optimization objective is lexicographic: minimize vehicles first, then total distance.

## Reproduce the project

Use Python 3.14.4. On Windows, open the extracted `AI-7eleven` directory as the PyCharm project root and choose its virtual environment.

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/prepare_pj_data.py --output-dir data/rebuilt_pj
python scripts/analyze_results.py
python scripts/visualize_results.py
```

The data preparation command reconstructs the matrices and five PJ scenarios from the cached OSRM response and checks them against the frozen inputs. The analysis CLI revalidates every available route and reproduces the CSV summaries from the packaged trial records.

Run a five-second pipeline check or reproduce the full 60-second experiment in a fresh results directory:

```powershell
python scripts/run_experiments.py --selection smoke --output-dir results/reproduced_smoke
python scripts/run_experiments.py --workers 1 --output-dir results/reproduced
python scripts/analyze_results.py --records results/reproduced --output-dir results/rebuilt_summary
python scripts/visualize_results.py --summary results/rebuilt_summary --output-dir results/rebuilt_visualization
```

The full run schedules 397 optimizer invocations and has roughly 6 h 37 min of nominal serial search budget. Some runs terminate earlier. Use the same command to resume a partial run on the same environment. On Linux, `--workers` can pin workers to distinct logical CPUs where available. Test figures use the recorded solver routes and do not query a routing endpoint.

With the dependencies installed, open [Experiment_Workflow.ipynb](notebooks/Experiment_Workflow.ipynb) in Jupyter or PyCharm.

## Experiment design

| Stage | Cases | Evidence |
|---|---|---|
| Solomon | C101, C102, R101, R102, RC101, RC102 | 10 invocations per method and case. BKS distance gaps apply at equal fleets. |
| PJ formal evaluation | Base, higher demand, lower capacity, tighter windows | SA, TSA and GA use seeds 101–110. OR-Tools uses one fixed-configuration invocation per case. |
| PJ wider-window sensitivity | The same 31 nodes, with wider store time windows | SA, TSA and GA use seeds 101–110. OR-Tools uses three fixed-configuration invocations. |
| PJ operational sensitivity | Case perturbations, fuel/rate/price factors and dispatch convention | Same-seed scenario differences for stochastic methods, fuel estimates and early versus latest feasible dispatch. |

The PJ **Cluster-first** rule supplies one deterministic reference route set per case. The main evidence combines version-matched 60-second execution batches. Twelve additional OR-Tools fixed-configuration repeats for the four primary PJ cases are supplied as a reproducibility check. Seed labels on OR-Tools records are bookkeeping.

- **SA** uses feasible relocate, swap and 2-opt moves and geometric cooling. The maximum is 200,000 iterations or 60 seconds.
- **TSA** uses two-route block changes, three-route cycles, vehicle elimination, adaptive temperature and exact ordering for affected routes of up to 10 stores. Affected route sets beyond that size are skipped by the exact ordering neighborhood. This implementation was developed against the existing PJ cases. The benchmark results describe the cases in this package.
- **GA** uses route-preserving crossover, feasible insertion and neighborhood mutation.
- **OR-Tools** uses the Routing Model with capacity and time dimensions and Guided Local Search.

## Results and maps

| Path | Contents |
|---|---|
| `results/formal_records/` | Canonical trial records for SA, TSA, GA and OR-Tools. Solomon GA and OR-Tools have archived verified metrics. Other formal records also include routes. |
| `results/ortools_fixed_repeats/` | Additional fixed-configuration PJ route records |
| `results/smoke_5s/` | Five-second PJ base-case smoke records for these four implementations |
| `results/summary/` | Solomon best/mean/SD, PJ comparison, capacity utilization, on-time rate, stop schedules, dispatch and fuel sensitivity, and within-seed scenario effects |
| `results/visualization/` | Three PNG plots and five offline interactive route views |
| `evidence/` | Input, road and fuel provenance, version-matched run metadata, and checksums |
| `docs/RESULTS.md` | Results tables and reporting conventions for the paper |

Open [the base-case map](results/visualization/PJ30_base_routes.html) in a browser from a local checkout. The route view works offline. Switch methods or select a vehicle to inspect its stops and scheduled service times. Segments connect stops in visit order. The directed road matrices supply reported distances and travel times.

The PJ demands, service durations and windows are simulated. Store coordinates include approximate public-map positions. Travel uses a static OSRM passenger-car profile. Fuel cost and tailpipe CO₂ use documented scenario coefficients. See [parameters and sources](evidence/PARAMETERS_AND_SOURCES.md) and [evaluation formulas](evidence/FORMULAS.md). Road network data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
