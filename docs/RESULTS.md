# Experiment results for the dissertation

The four methods are **SA, TSA, GA and OR-Tools**. The order in each cell is vehicles / distance. Bold entries mark the best observed vehicle-count and distance pair. The PJ operational baseline is Cluster-first.

## Solomon benchmark

| Case | SA | TSA | GA | OR-Tools |
|---|---:|---:|---:|---:|
| C101 | 11 / 861.70 | 11 / 927.93 | **10 / 828.94** | **10 / 828.94** |
| C102 | 10 / 1,032.05 | 10 / 1,171.48 | 10 / 859.84 | **10 / 828.94** |
| R101 | 20 / 1,703.34 | 19 / 1,660.67 | 19 / 1,710.00 | **19 / 1,653.53** |
| R102 | 19 / 1,492.36 | 18 / 1,511.26 | 18 / 1,534.52 | **18 / 1,478.63** |
| RC101 | 17 / 1,788.12 | **15 / 1,664.21** | 15 / 1,760.95 | 16 / 1,669.37 |
| RC102 | 15 / 1,569.34 | 13 / 1,651.48 | **13 / 1,637.99** | 15 / 1,509.89 |

## PJ semi-synthetic experiments

| Case | Cluster-first | SA | TSA | GA | OR-Tools |
|---|---:|---:|---:|---:|---:|
| PJ30_base | 12 / 637.44 | 5 / 302.32 | **5 / 297.37** | **5 / 297.37** | 5 / 297.72 |
| PJ30_high_demand | 12 / 635.22 | 6 / 355.51 | **6 / 345.77** | 6 / 346.05 | 6 / 347.98 |
| PJ30_lower_capacity | 12 / 635.22 | 6 / 351.82 | **6 / 345.01** | 6 / 345.44 | 6 / 348.63 |
| PJ30_tighter_windows | 12 / 635.22 | 5 / 307.88 | **5 / 297.61** | 5 / 298.40 | 5 / 298.40 |
| PJ30_wider_windows | 9 / 502.28 | 5 / 297.73 | **5 / 291.57** | 5 / 291.61 | 5 / 292.43 |

Solomon distances retain benchmark units. PJ distances are kilometres. The tables use the best feasible recorded pair per method. Mean and sample SD are available in the associated CSVs.

## Reporting conventions

- Use solomon_best.csv for vehicle and same-fleet distance gaps from BKS. The archived GA and OR-Tools Solomon records supply verified metrics. The available saved routes for the other runs use the common route validator.
- Use pj_summary.csv for operational measures and compare against Cluster-first within a scenario. PJ estimated fuel cost and tailpipe CO₂ are operating-model quantities.
- Use pj_scenario_pairs.csv, dispatch_sensitivity.csv and fuel_sensitivity.csv for the perturbation analyses. Interpret fixed-configuration OR-Tools repeats as a separate check.
- TSA was developed after examining the frozen PJ cases. These results support a within-case comparison. Generalization would require an independently selected case set.
