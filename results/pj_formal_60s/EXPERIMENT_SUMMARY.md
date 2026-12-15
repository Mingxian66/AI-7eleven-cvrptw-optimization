# PJ-30 formal experiment and sensitivity summary

Python 3.14.4. Four scenarios, 124 optimizer invocations at a 60-second search limit, and four deterministic baselines. All 128 saved route sets passed a fresh check for capacity, hard time windows, depot return, fleet limit and exactly-once service. The nine experiment processes were pinned to separate logical CPUs on the Linux execution host. The original Solomon results were not rerun.

| Scenario | Cluster-first vehicles / km | Best optimized vehicles / km | Method(s) | Distance reduction |
|---|---:|---:|---|---:|
| Base | 12 / 637.44 | 5 / 297.37 | SA-Ref and GA | 53.35% |
| 25% more demand, rounded up per store | 12 / 635.22 | 6 / 345.77 | SA-Ref | 45.57% |
| Capacity reduced to 80 cases | 12 / 635.22 | 6 / 345.01 | SA-Ref and enhanced TSA | 45.69% |
| Store windows shortened by one hour | 12 / 635.22 | 5 / 297.61 | SA-Ref and enhanced TSA | 53.15% |

Vehicle counts reached the demand/capacity lower bound on every optimization invocation in all four scenarios. Higher demand and lower capacity increased the minimum fleet from five to six. Tighter service windows retained a five-vehicle solution. At the method mean level, all stress scenarios retained 100% feasibility on this dataset. Smaller mean distance in the tighter-window scenario for TSA reflects the observed search performance across nominal seeds. It does not establish that imposing a tighter constraint improves the optimal distance.

In the base case the best GA and SA-Ref solutions had identical distance to the displayed precision and equivalent timing metrics. Total route time shifted from 3,318.36 to 1,722.70 minutes, and used-vehicle capacity utilization rose from 36.50% to 87.60%. Under the central fuel settings, the baseline's estimated fuel cost and combustion CO₂ were RM 704.54 and 434.85 kg. The tied best routes were RM 328.67 and 202.86 kg. The proportional fuel and CO₂ improvements track distance exactly under uniform coefficients. Fuel input sensitivity is based on the 12 combinations recorded in fuel_sensitivity.csv and does not include uncertainty in load-dependent consumption or refrigerating equipment.

The comparison measures the effect of the optimization methods relative to a rule that preserves the original zone boundaries. The synthetic inputs are documented in evidence/PARAMETERS_AND_SOURCES.md. The road profile supports modelled car routing and does not certify truck access or actual store loading points.
