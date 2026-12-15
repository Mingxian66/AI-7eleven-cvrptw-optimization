# AI-7Eleven P2 | PJ-30 60-second formal experiment

This package contains the fixed 31-node Petaling Jaya case, directional OSRM matrices, four semi-synthetic scenarios, a cluster-first route-second baseline, and Core4 for SA-Ref, enhanced TSA-VE-AT, GA, and OR-Tools GLS. The objective remains fleet size first, distance second. Both road matrices come from the same frozen response. See evidence/PARAMETERS_AND_SOURCES.md for provenance, caveats and fuel parameters.

## Files

- data/pj: node table, saved OSRM response, directional distance/time matrices in two units, road snaps, and four scenario files.
- evidence: latest handover node list, store verification workbook, source links and assumptions, coordinate audit with directed links to/from the depot, snapshot integrity checks and four live route spot checks.
- results/core4_formal_60s_10seeds: archived 240-run Solomon result. This was not re-run.
- results/pj_formal_60s: 60-second experiment manifest, independent optimizer and baseline route records, logs and re-audited CSV summaries.
- scripts/analyze_pj.py: independent route re-audit, baseline comparison, paired sensitivity, and post-processed fuel and CO₂ model.

## Reproduce on Windows and PyCharm

Open the extracted AI-7eleven directory as the project root. Select a project virtual environment based on Python 3.14.4. The results shipped here were generated on Linux Python 3.14.4 with one affinity-pinned process per logical CPU. Use a fresh output directory for results generated on Windows. The Windows replication runs one worker. The official per-run limit stays at 60 seconds, and wall-clock timing may vary with platform and worker settings.

In the PyCharm terminal, run the following from the project root.

```text
python -m pip install -r requirements-pj-py314.txt
python -m unittest discover -s tests -v
python -m src.cvrptw.experiments.run_pj_formal --workers 1 --output-dir results/pj_formal_60s_windows
python scripts/analyze_pj.py --results results/pj_formal_60s_windows
```

For a PyCharm module run configuration use module name `src.cvrptw.experiments.run_pj_formal` and put only the command-line flags in Parameters. A complete sequential run has up to 124 × 60 seconds of configured solver time, plus overhead. Run again with the same flags to resume results for an interrupted run. Large differences in solver runtime across machines should be reported separately.

The saved scenarios can be rebuilt from the frozen road response with `python -m src.cvrptw.io.pj`. Preserve the included scenarios when verifying the published hashes or re-auditing completed results. Rebuild a copy if you need to check deterministic input generation on another machine.

## Archived five-second pilot

See results/pj_pilot_5s/PILOT_SUMMARY.md for the three pilot scenarios, 120 original runs, and links by folder to the original inputs and outputs. The formal experimental dataset remains under results/pj_formal_60s.
