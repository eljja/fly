"""Verify a common native lower-bias operating condition, with no equation edits."""
from __future__ import annotations
import argparse
import importlib.util
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from flyflash.oracle import Oracle
from flyflash.util import read_json,write_json,digest,fingerprint
from validation.protocol import load_compressed,save_compressed,native_invariants
from shortlist.selection import METRICS,gains,improvement_score

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('native_shortlist',ROOT/'scripts/Shortlist-Gate-Stacks.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


def main():
    p=argparse.ArgumentParser();p.add_argument('--config',default='configs/gate_stack_conservative.json');a=p.parse_args()
    config=read_json(a.config);out=Path(config['shortlist']);cache=Path(config['run'])/'conservative_verification'
    selected=read_json(out/'candidates.json');baseline=read_json(out/'baseline.json');patch=config['project_patch']
    frozen=dict(config=config,source_sha256=digest(__file__),candidate_inputs_sha256=digest(out/'replay_inputs.json'),
        original_rank_unchanged=True,independent_validation=False)
    manifest=out/'conservative_manifest.json'
    if manifest.exists() and read_json(manifest)!=frozen:raise RuntimeError('Conservative protocol changed')
    if not manifest.exists():write_json(manifest,frozen)
    oracle=Oracle('flyflash.onoa_oracle:create');worker=module.Native();calls=0;results=[];checks=[]
    print(f'Common +19/-19 V pulse check at EBD factor 1.0: {(len(selected)+1)*2} native calls, ~{(len(selected)+1)*.4:.1f}s oracle estimate.',flush=True)
    try:
        designs=[dict(id='B0',candidate=baseline['candidate'])]+selected
        for item in designs:
            values={}
            for steps in config['steps']:
                candidate=item['candidate'];key=oracle.input_key(candidate)
                context=fingerprint(dict(physical_input_sha256=key,steps=steps,project_patch=patch))
                path=cache/(context+'.json.gz')
                if path.exists():r=load_compressed(path)
                else:
                    profile,errors=oracle.validate(candidate)
                    if errors:raise RuntimeError(str(errors))
                    inputs=oracle.engine.request(dict(op='validate',candidate=candidate,profile=profile));inputs['project'].update(patch)
                    r=worker.evaluate(inputs,steps)
                    if any(r['native']['project'][k]!=v for k,v in patch.items()):raise RuntimeError('Ignored pulse condition')
                    r.update(candidate=candidate,physical_input_sha256=key,context_sha256=context,project_patch=patch)
                    save_compressed(path,r);calls+=1
                assertions=native_invariants(r)
                checks.extend(dict(id=item['id'],steps=steps,check=k,passed=v) for k,v in assertions.items())
                if not all(assertions.values()):raise RuntimeError('Native invariant failure')
                values[str(steps)]=r
            r=values['48'];delta={k:abs(r['metrics'][k]-values['24']['metrics'][k]) for k in METRICS}
            m=r['native']['metrics'];util=max(x['utilizationPct'] for phase in m['breakdownChecks'].values() for x in phase['rows'])
            results.append(dict(id=item['id'],candidate=item['candidate'],metrics=r['metrics'],
                metrics_24step=values['24']['metrics'],material_ready=m['currentMaterialReady'],
                all_targets_met=oracle.meets_targets(r['metrics']),convergence_pass=all(delta[k]<=config['convergence_tolerance'][k] for k in METRICS),
                delta_24_to_48=delta,worst_EBD_utilization_pct=util,native_metrics=m))
        base=results[0]['metrics'];rows=[]
        for r in results:
            g=gains(r['metrics'],base);r.update(relative_gains_pct=g,
                retention_delta_pp=r['metrics']['retention_e']-base['retention_e'],improvement_score_pct=improvement_score(r['metrics'],base))
            rows.append(dict(id=r['id'],**{k:r['metrics'][k] for k in METRICS},**{'gain_'+k+'_pct':g[k] for k in METRICS},
                retention_delta_pp=r['retention_delta_pp'],material_ready=r['material_ready'],all_targets_met=r['all_targets_met'],
                convergence_pass=r['convergence_pass'],worst_EBD_utilization_pct=r['worst_EBD_utilization_pct'],
                pgm_delta_24_to_48=r['delta_24_to_48']['pgm']))
        pd.DataFrame(rows).to_csv(out/'conservative_operation.csv',index=False)
        pd.DataFrame(checks).to_csv(out/'conservative_invariants.csv',index=False)
        write_json(out/'conservative_operation.json',dict(project_patch=patch,results=results))
        write_json(out/'conservative_audit.json',dict(complete=True,new_calls_this_invocation=calls,
            saved_physical_contexts=len(list(cache.glob('*.gz'))),selected=10,
            selected_material_ready=sum(r['material_ready'] for r in results[1:]),
            selected_targets_met=sum(r['all_targets_met'] for r in results[1:]),
            selected_converged=sum(r['convergence_pass'] for r in results[1:]),invariant_failures=0,
            original_shortlist_ranking_unchanged=True,independent_TCAD_measurement=False))
        print(pd.DataFrame(rows).to_string(index=False),flush=True)
    finally:worker.close();oracle.engine.close();oracle.engine.process.stdout.close()


if __name__=='__main__':main()
