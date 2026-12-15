"""Run the four retained CVRPTW solvers under a common time budget."""
from __future__ import annotations
import argparse,csv,hashlib,json,platform,statistics
from datetime import datetime,timezone
from pathlib import Path
from ..io.solomon import load_solomon_instance
from ..io.pj import load_pj_instance
from ..solvers.sa_solver import SaSolver
from ..solvers.tsa_solver import TsaSolver
from ..solvers.ga_solver import GaSolver
from ..solvers.ortools_solver import OrtoolsSolver
from ..evaluation.independent_validator import validate_result,validate_routes

ALGORITHMS=('ortools','ga','tsa','sa')
FIELDS=('instance','algorithm','repeat','seed','seed_policy','vehicles','distance','duration','runtime_seconds','time_limit_seconds','feasible','route_verified','validation_errors','iterations')

def make_solver(name):
    if name=='ortools':return OrtoolsSolver(objective_mode='lexicographic')
    if name=='ga':return GaSolver(objective_mode='lexicographic')
    if name=='tsa':return TsaSolver()
    if name=='sa':return SaSolver()
    raise ValueError(name)

def write_csv(path,rows,fields):
    tmp=path.with_suffix('.tmp')
    with tmp.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    tmp.replace(path)

def summarize(rows,out):
    summary=[]
    for instance in sorted(set(r['instance'] for r in rows)):
        for algorithm in ALGORITHMS:
            group=[r for r in rows if r['instance']==instance and r['algorithm']==algorithm]
            valid=[r for r in group if str(r['feasible']).lower()=='true' and str(r['route_verified']).lower()=='true']
            best=min(valid,key=lambda r:(int(r['vehicles']),float(r['distance']))) if valid else None
            vs=[int(r['vehicles']) for r in valid];ds=[float(r['distance']) for r in valid]
            summary.append(dict(instance=instance,algorithm=algorithm,runs=len(group),verified_runs=len(valid),
                best_vehicles=best['vehicles'] if best else '',best_distance=best['distance'] if best else '',
                mean_vehicles=statistics.mean(vs) if vs else '',sd_vehicles=statistics.stdev(vs) if len(vs)>1 else '',
                mean_distance=statistics.mean(ds) if ds else '',sd_distance=statistics.stdev(ds) if len(ds)>1 else ''))
    write_csv(out/'comparison_summary.csv',summary,list(summary[0]))

def run(args):
    out=Path(args.output_dir).resolve();out.mkdir(parents=True,exist_ok=True)
    instances={};checksums={}
    for name in args.instances:
        path=Path(name).resolve()
        ins=load_pj_instance(path) if path.suffix.lower()=='.json' else load_solomon_instance(path)
        if ins.name in instances:raise ValueError('Duplicate instance: '+ins.name)
        instances[ins.name]=ins;checksums[ins.name]=hashlib.sha256(path.read_bytes()).hexdigest()
    manifest=dict(instances=checksums,algorithms=list(ALGORITHMS),seeds=args.seeds,
        time_limit_seconds=args.time_limit,python=platform.python_version(),platform=platform.platform(),
        objective='lexicographic: vehicles then distance',
        ortools_seed_policy='fixed_config: seed argument does not vary OR-Tools internal search',
        tsa_origin='TSA-VE-AT (vehicle elimination and adaptive temperature; no restart)',
        sa_origin='SA-Ref (not original SA)',route_json_saved=args.save_routes)
    manifest_path=out/'experiment_manifest.json'
    if manifest_path.exists():
        existing=json.loads(manifest_path.read_text(encoding='utf-8'))
        for k in ('instances','algorithms','seeds','time_limit_seconds','route_json_saved'):
            if existing[k]!=manifest[k]:raise ValueError('Resume mismatch '+k+'; use a new output directory')
    else:
        manifest['created_utc']=datetime.now(timezone.utc).isoformat()
        manifest_path.write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    detail=out/'comparison_detailed.csv'
    if detail.exists():
        with detail.open(newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    else:rows=[]
    completed={(r['instance'],r['algorithm'],int(r['repeat'])) for r in rows}
    for name,instance in instances.items():
        for algorithm in ALGORITHMS:
            for rep,seed in enumerate(args.seeds,1):
                key=(name,algorithm,rep)
                if key in completed:continue
                print('RUN',name,algorithm,rep,seed,flush=True)
                try:
                    result=make_solver(algorithm).solve(instance,time_limit=args.time_limit,random_seed=seed)
                    audit=validate_result(instance,result)
                    if not audit['feasible']:raise ValueError('Independent validation: '+str(audit['errors']))
                    if args.save_routes:
                        folder=out/'routes';folder.mkdir(exist_ok=True)
                        file=folder/f'{name}_{algorithm}_repeat{rep:02d}.json'
                        payload={'instance':name,'algorithm':algorithm,'seed':seed,'routes':result.routes,'instance_sha256':checksums[name]}
                        file.write_text(json.dumps(payload,indent=2),encoding='utf-8')
                        recheck=validate_routes(instance,json.loads(file.read_text(encoding='utf-8'))['routes'])
                        if not recheck['feasible'] or recheck['vehicles']!=result.vehicles_used or abs(recheck['distance']-result.total_distance)>1e-6:
                            raise ValueError('Saved route recheck failed')
                    row=dict(instance=name,algorithm=algorithm,repeat=rep,seed=seed,
                        seed_policy='fixed_config' if algorithm=='ortools' else 'varied',
                        vehicles=result.vehicles_used,distance=result.total_distance,duration=result.total_duration,
                        runtime_seconds=result.runtime_seconds,time_limit_seconds=args.time_limit,feasible=True,
                        route_verified=True,validation_errors='',iterations=result.iterations)
                except Exception as exc:
                    row=dict(instance=name,algorithm=algorithm,repeat=rep,seed=seed,
                        seed_policy='fixed_config' if algorithm=='ortools' else 'varied',
                        vehicles='',distance='',duration='',runtime_seconds='',time_limit_seconds=args.time_limit,
                        feasible=False,route_verified=False,validation_errors=type(exc).__name__+': '+str(exc),iterations='')
                rows.append(row);completed.add(key)
                write_csv(detail,rows,FIELDS)
                print('  verified',row['route_verified'],'vehicles',row['vehicles'],'error',row['validation_errors'],flush=True)
    summarize(rows,out)
    print('DONE:',out,flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--instances',nargs='+',required=True)
    p.add_argument('--seeds',nargs='+',type=int,default=[101,102,103,104,105])
    p.add_argument('--time-limit',type=float,default=60.0)
    p.add_argument('--output-dir',default='results/core4_formal')
    p.add_argument('--save-routes',action='store_true',help='Optional: save route JSON for external audit')
    args=p.parse_args()
    if args.time_limit<=0 or len(set(args.seeds))!=len(args.seeds):p.error('Positive time limit and unique seeds required')
    run(args)
if __name__=='__main__':main()
