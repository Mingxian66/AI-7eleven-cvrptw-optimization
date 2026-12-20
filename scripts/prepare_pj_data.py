"""Rebuild the five PJ scenarios from the cached road network response."""
import argparse
from dataclasses import replace
import csv
from pathlib import Path
import shutil

from run_experiments import dump, load_instance, read, sha
from src.cvrptw.evaluation.independent_validator import validate_routes
from src.cvrptw.io.pj import cluster_first, prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/rebuilt_pj"))
    args = parser.parse_args()
    out = args.output_dir
    if out.exists() and any(out.iterdir()):
        parser.error("Choose an empty rebuild directory")
    out.mkdir(parents=True, exist_ok=True)
    cases = {k: v for k, v in read("data/experiment_inputs.json").items() if v["suite"] == "pj"}
    source = Path("data/pj")
    for filename in ("nodes.csv", "osrm_response.json"):
        shutil.copyfile(source / filename, out / filename)
    prepare(out)
    base = load_instance(cases["PJ30_base"])
    with (source/"nodes.csv").open(newline="", encoding="utf-8") as stream:
        zones = [row["zone"] for row in csv.DictReader(stream)]
    expanded = [(max(base.time_windows[0][0], a-30), min(base.time_windows[0][1], b+30))
                for a,b in base.time_windows[1:]]
    wider = replace(base,name="PJ30_wider_windows",time_windows=[base.time_windows[0],*expanded])
    routes = cluster_first(wider,zones)
    document = read(out/"PJ30_base.json")
    document.update(instance=vars(wider), baseline={"routes":routes,**validate_routes(wider,routes)},
                    base_sha256=sha(source/"PJ30_base.json"),
                    changed_fields={"time_windows":"Expand each store window 30 min at each end, clipped to depot horizon."})
    dump(out/"PJ30_wider_windows.json", document)
    for case, meta in cases.items():
        if read(out/f"{case}.json")!=read(meta["path"]):
            raise ValueError(f"Rebuilt case differs from frozen input: {case}")
    print("All five rebuilt PJ cases match the frozen inputs.")


if __name__ == "__main__":
    main()
