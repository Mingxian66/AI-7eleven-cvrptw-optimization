# PJ-30 experimental input and reference sources

## Fixed case and operating assumptions

The same 31 nodes are used in all four scenarios. The depot is 7-Eleven omega at the researcher-provided entrance coordinates 3.077438, 101.468491. The latest handover node IDs, order, coordinates and zones were matched programmatically. The source workbook's 7 corroborated and 23 approximate storefront positions retain their verification status. All points map to a road in the car profile. Spot checks do not verify delivery access or establish that Omega serves these exact stores.

Demand, service times, windows, and fleet parameters are study assumptions. The base case draws 8–22 cases per store and 8–15 service minutes per store, both discrete uniform, using Python random seed 20261215 and the fixed node ordering. Each nominal truck carries 100 cases under a 15-vehicle ceiling. Depot hours are 06:00–16:00 and the service-start windows cycle across 07:00–11:00, 09:00–13:00 and 11:00–15:00. The delivery bands represent staggered assumed delivery slots. The three stress scenarios individually increase demand by 25% (ceiling each integer demand), reduce vehicle capacity from 100 to 80 cases, or cut 30 minutes from both ends of each customer window. All other inputs stay fixed. The depot service time is zero.

The baseline uses the pre-existing geographic zones, chooses the nearest feasible next stop in the same zone by directed distance, breaks ties by integer node order, returns to the depot when no feasible stop can be appended, and opens another route. It represents a cluster-first, route-second dispatch policy. It cannot combine zones as the optimizers can, which affects the scale of the measured improvements. The same vehicle capacity, fleet ceiling, depot hours, time windows and independent validator apply to all routes. For more background on cluster-first route-second CVRPTW, see [Putri et al., 2021](https://doi.org/10.9744/jti.23.1.75-82).

## Road evidence

We used the frozen 2026-12-15 FOSSGIS OSRM car Table response. The graph version was not returned. The two matrices retain directionality, and the distance is along the selected road route. They are retained in metres/seconds and exported as kilometres/minutes for the models. Source/destination snaps and four separate directed route checks are recorded. The estimates use a static passenger-car profile. Store loading bays, truck restrictions, live congestion and vehicle-specific travel times remain unverified. Source: [FOSSGIS routing service](https://routing.openstreetmap.de/about.html), [OSRM Table API](https://project-osrm.org/docs/v5.24.0/api/#table-service). Data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). [Correct the map](https://www.openstreetmap.org/fixthemap).

## Fuel and tailpipe CO₂

- **Consumption proxy.** Lammert et al. report 7.2–11.4 US mpg for a conventional diesel parcel-delivery van over the referenced cycle comparisons. We choose the midpoint in mpg (9.3) as a scenario assumption and convert via 235.214583 / US mpg, resulting in about 25.29 L/100 km. Sensitivity uses both reported endpoints, about 20.63–32.67 L/100 km. This is a US comparison-vehicle proxy with no calibration to 7-Eleven Malaysia. [NREL/CP-5400-62408, Table 4 and discussion](https://www.nrel.gov/docs/fy15osti/62408.pdf).
- **Diesel price.** RM 4.37/L is the unsubsidized price for Peninsular Malaysia for 10–16 December 2026. The previous official RM 4.42/L is the alternate. No actual operator subsidy or discount is assumed. [Malaysia Ministry of Finance release, 9 December 2026](https://www.mof.gov.my/portal/images/2026/12/09/Siaran-Media-Harga-Petroleum-09122026.pdf).
- **Combustion factor.** Central 10.21 kg CO₂/US gallon ÷ 3.785411784 L/US gallon (about 2.697 kg CO₂/L) is from US EPA Mobile Combustion CO₂ Table 2. Alternate 2.628 kg CO₂/L is the UK DUKES 2026 Annex A diesel factor. Both are published scenario proxies for fuel combustion, not Malaysia fleet or fuel blend measurements. [US EPA 2025 Table 2](https://www.epa.gov/system/files/documents/2025-01/ghg-emission-factors-hub-2025.pdf#page=2), [UK DESNZ DUKES 2026, Annex A](https://assets.publishing.service.gov.uk/media/6a6a3b710c36759b5ccaa1e5/DUKES_2026_Annexes_A-J.pdf#page=12).

Estimated litres = distance in km × L/100 km ÷ 100. Fuel cost = litres × RM/L. Tailpipe CO₂ = litres × kg CO₂/L. Fuel sensitivity crosses three consumption values, two prices and two CO₂ factors. It is post-processing of audited routes. Under common positive coefficients, proportional savings in litres, fuel cost and CO₂ equal the distance reduction. Electricity, upstream emissions, refrigerated loads, idling, gradient, and load-dependent fuel burn are outside the model.

## Run and analysis rules

SA, TSA and GA use seeds 101–110. OR-Tools uses fixed settings and its invocation labels are bookkeeping. The original four PJ scenarios use one primary OR-Tools invocation each and have three further validation repeats. The wider-window scenario uses three fixed-configuration invocations. A run can finish early due to iteration or solver limits.

Best solutions are ranked by vehicles, then distance. Mean and sample SD describe the observed runs. Same-seed scenario effects for SA, TSA and GA are descriptive. The capacity lower bound is ceil(total demand / capacity). Matching it establishes the minimum fleet size under the model assumptions. The reported route distance is the best observed distance.

The wider-window scenario expands the base store windows by 30 minutes on each side, bounded by depot hours. The lower-capacity scenario reduces capacity to 80 cases. Archived and new execution cohorts are documented in the experiment provenance.
