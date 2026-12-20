# Evaluation formulas

The objective compares pairs of vehicles used and total distance lexicographically. The SA, TSA and GA search implementations use a fleet penalty that exceeds total possible distance savings from adding a vehicle. OR-Tools applies a dominating fixed vehicle cost to the integer-scaled routing objective. The independent validator computes the reported values on the original inputs.

| Metric | Definition |
|---|---|
| Vehicles | Number of nonempty depot-to-depot routes |
| Distance | Sum of directed arc distances. PJ in km. Solomon in benchmark distance units. |
| Route duration | Sum across routes of driving, waiting, and service from the fixed early departure. PJ uses minutes since 06:00. |
| Capacity utilization | 100 × total served quantity / (vehicles × vehicle capacity) |
| Fuel use | distance km × L per 100 km / 100 |
| Fuel cost | fuel litres × MYR per litre |
| Tailpipe CO₂ | fuel litres × kg CO₂ per litre |
| Baseline improvement | 100 × (baseline − solution) / baseline on the same case |
| Solomon vehicle gap | solution vehicles − BKS vehicles |
| Solomon distance gap | 100 × (solution distance − BKS distance) / BKS distance at equal vehicle counts. Distances are compared at two decimals. |
| Latest dispatch sensitivity | Backward time-window propagation sets the latest feasible departure per route. Recompute driving, waiting, service and return against the same route order. |

PJ estimates use a shared fuel rate, fuel price and emissions factor per scenario. Relative fuel and tailpipe CO₂ reductions therefore track relative distance reductions. See [parameters and sources](PARAMETERS_AND_SOURCES.md).

The Solomon BKS is a [SINTEF reference](https://www.sintef.no/projectweb/top/vrptw/100-customers/). Best solutions are ranked by fleet and distance. Report means and sample SD with the run count and fixed or stochastic configuration identified.
