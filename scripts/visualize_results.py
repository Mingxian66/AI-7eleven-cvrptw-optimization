"""Create benchmark figures, scenario comparison figures and interactive visit-order maps."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analyze_results import METHODS, read_csv
from run_experiments import ALGORITHMS


LABELS = {"PJ30_base":"Base", "PJ30_high_demand":"Higher demand",
          "PJ30_lower_capacity":"Lower capacity", "PJ30_tighter_windows":"Tighter windows",
          "PJ30_wider_windows":"Wider windows"}
COLORS = {"Cluster-first":"#657580","SA":"#147D74","TSA":"#6549A5",
          "GA":"#AB4E2C","OR-Tools":"#226DA5"}
ROUTE_COLORS = ("#087981","#ae394d","#5945a0","#8f650d","#1868af","#46772e",
                "#994677","#55483e","#d45722","#495b91","#2d8074","#70543c")


def maps(rows, nodes, output):
    template = Path(__file__).with_name("route_viewer.html").read_text(encoding="utf-8")
    points = [
        {"name": row["name"], "lat": float(row["latitude"]), "lon": float(row["longitude"])}
        for row in nodes
    ]
    groups = defaultdict(list)
    for row in rows:
        groups[row["instance"], row["algorithm"]].append(row)

    for case, caption in LABELS.items():
        methods = []
        for method in METHODS:
            by_vehicle = defaultdict(list)
            for row in groups[case, method]:
                by_vehicle[int(row["vehicle"])].append(row)
            routes = []
            for vehicle, ordered_rows in sorted(by_vehicle.items()):
                stops = []
                for row in sorted(ordered_rows, key=lambda item: int(item["stop"])):
                    hour, minute = divmod(round(float(row["service_start_min"])) + 360, 60)
                    stops.append({
                        "node": int(row["to_node"]), "order": int(row["stop"]),
                        "time": f"{hour:02d}:{minute:02d}",
                    })
                distance = sum(float(row["distance_km"]) for row in ordered_rows)
                color = ROUTE_COLORS[(vehicle - 1) % len(ROUTE_COLORS)]
                routes.append({"vehicle": vehicle, "color": color, "distance": distance, "stops": stops})
            methods.append({"name": method, "distance": sum(r["distance"] for r in routes), "routes": routes})
        payload = {"scenario": caption, "nodes": points, "methods": methods}
        content = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
        page = template.replace("__ROUTE_DATA__", content)
        (output / f"{case}_routes.html").write_text(page, encoding="utf-8")


def solution_table(rows, output):
    group={(r["instance"],r["algorithm"]):r for r in rows}
    instances=list(dict.fromkeys(r["instance"] for r in rows))
    cells=[]
    fills=[]
    for instance in instances:
        values=[(int(group[instance,a]["best_vehicles"]), float(group[instance,a]["best_distance"]))
                for a in ALGORITHMS]
        smallest=min((v,round(d,8)) for v,d in values)
        cells.append([f"{v} / {d:,.2f}" for v,d in values])
        fills.append(["#c1e8da" if (v,round(d,8))==smallest else "#f0f4f6" for v,d in values])
    fig,ax=plt.subplots(figsize=(9.7,4.6),layout="constrained")
    ax.axis("off")
    table=ax.table(cellText=cells,rowLabels=instances,colLabels=ALGORITHMS,cellColours=fills,
                   cellLoc="center",bbox=(.09,.08,.89,.78))
    table.set_fontsize(11)
    for (i,j),cell in table.get_celld().items():
        cell.set_edgecolor("white")
        if i==0 or j==-1:
            cell.set_text_props(fontweight="bold",color="#234051")
    ax.set_title("Solomon · best vehicles / distance",loc="left",fontweight="bold",fontsize=16)
    ax.text(.09,.015,"Vehicle count takes priority. Green cells show the best observed pairs.",fontsize=9,color="#385567")
    fig.savefig(output/"solomon_best.png",dpi=225)
    plt.close(fig)


def plot_pj(rows, output):
    index={(row["instance"],row["algorithm"]):row for row in rows}
    fig,axes=plt.subplots(1,2,figsize=(12,4.8),layout="constrained")
    for ax,metric,title in zip(axes,("best_distance","best_duration"),("Distance (km)","Total route time (min)")):
        for i,method in enumerate(METHODS):
            ax.bar([j+(i-2)*.16 for j in range(5)],[float(index[k,method][metric]) for k in LABELS],
                   width=.15,label=method,color=COLORS[method])
        ax.set_ylabel(title)
        ax.set_xticks(range(5),LABELS.values(),rotation=17,ha="right")
        ax.grid(axis="y",alpha=.18)
        ax.set_axisbelow(True)
        ax.spines[["top","right"]].set_visible(False)
    fig.legend(*axes[0].get_legend_handles_labels(),loc="outside upper center",ncol=5,frameon=False)
    fig.supxlabel("Each optimized route is selected by vehicle count, then distance.",fontsize=10)
    fig.savefig(output/"pj_operational_comparison.png",dpi=225)
    plt.close(fig)


def plot_sensitivity(rows, output):
    group={(row["instance"],row["algorithm"]):row for row in rows}
    fig,axes=plt.subplots(1,2,figsize=(12,4.5),layout="constrained")
    positions=range(len(LABELS))
    for i,method in enumerate(ALGORITHMS):
        xs=[j+(i-1.5)*.12 for j in positions]
        axes[0].scatter(xs,[int(group[key,method]["best_vehicles"]) for key in LABELS],
                        label=method,color=COLORS[method],s=38)
        axes[1].scatter(xs,[float(group[key,method]["distance_reduction_pct"]) for key in LABELS],
                        label=method,color=COLORS[method],s=38)
    axes[0].set_yticks([5,6])
    axes[0].set_ylim(4.65,6.35)
    for ax,label in zip(axes,("Vehicles used","Distance reduction vs. baseline (%)")):
        ax.set_xticks(range(5),LABELS.values(),rotation=17,ha="right")
        ax.set_ylabel(label)
        ax.grid(axis="y",alpha=.18)
        ax.spines[["top","right"]].set_visible(False)
    fig.legend(*axes[0].get_legend_handles_labels(),loc="outside upper center",ncol=4,frameon=False)
    fig.savefig(output/"pj_scenario_sensitivity.png",dpi=225)
    plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary",type=Path,default=Path("results/summary"))
    parser.add_argument("--output-dir",type=Path,default=Path("results/visualization"))
    args=parser.parse_args()
    args.output_dir.mkdir(exist_ok=True,parents=True)
    nodes=read_csv("data/pj/nodes.csv")
    pj=read_csv(args.summary/"pj_summary.csv")
    maps(read_csv(args.summary/"pj_stop_schedules.csv"),nodes,args.output_dir)
    solution_table(read_csv(args.summary/"solomon_best.csv"),args.output_dir)
    plot_pj(pj,args.output_dir)
    plot_sensitivity(pj,args.output_dir)


if __name__=="__main__":
    main()
