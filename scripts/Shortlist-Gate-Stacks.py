"""Select actual FlyWire proposals and verify their native 48-step performance.

Search: python -m flyflash run --config configs/flywire_shortlist.json
Select/resume: python scripts/Shortlist-Gate-Stacks.py
No original physics or search source is modified.
"""
from __future__ import annotations
import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from flyflash.oracle import Oracle
from flyflash.util import read_json,write_json,digest,fingerprint
from validation.protocol import save_compressed,load_compressed,native_invariants
from shortlist.selection import (METRICS,actual_flywire_proposal,eligible,gains,
    improvement_score,diverse_top,nondominated,ready)

ROOT=Path(__file__).resolve().parents[1]


class Native:
    def __init__(self):
        node=os.environ.get('FLYFLASH_NODE') or shutil.which('node')
        self.process=subprocess.Popen([node,str(ROOT/'validation/native-worker.mjs')],stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,text=True,encoding='utf-8',bufsize=1)

    def evaluate(self,inputs,steps):
        self.process.stdin.write(json.dumps(dict(**inputs,steps=steps),allow_nan=False)+'\n');self.process.stdin.flush()
        line=self.process.stdout.readline()
        if not line:raise RuntimeError('Native worker exited')
        r=json.loads(line)
        if not r['ok']:raise RuntimeError(r['error'])
        return r['result']

    def close(self):
        self.process.stdin.close()
        try:self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:self.process.terminate();self.process.wait(timeout=2)
        self.process.stdout.close()


def compact(r):
    fields=['index','status','source','candidate','profile','metrics','violations','elapsed_s','candidate_sha256',
        'physical_input_sha256','prediction_before_evaluation']
    return {**{k:r.get(k) for k in fields},'native':{'metrics':r['native']['metrics']}}


def main():
    p=argparse.ArgumentParser();p.add_argument('--config',default='configs/gate_stack_shortlist.json');a=p.parse_args()
    settings=read_json(a.config);run=Path(settings['run']);out=Path(settings['output']);out.mkdir(parents=True,exist_ok=True)
    cfg=read_json(run/'config.json');oracle=Oracle(cfg['oracle']);native=Native();start=time.perf_counter();calls=0
    cache=run/'shortlist_verification';invariants=[]
    try:
        original=read_json(run/'manifest.json')
        if original['oracle']!=oracle.identity:raise RuntimeError('Search oracle changed')
        code={p.name:digest(p) for p in sorted((ROOT/'flyflash').glob('*.py'))}
        if original['experiment_code_sha256']!=code:raise RuntimeError('Search code changed')
        files=[Path(__file__),ROOT/'shortlist/selection.py',ROOT/'validation/native-worker.mjs',ROOT/'validation/protocol.py',Path(a.config)]
        frozen=dict(settings=settings,oracle=oracle.identity,search_manifest_sha256=digest(run/'manifest.json'),
            source_sha256={str(p):digest(p) for p in files},fixed_search_code=code,
            claim='EXISTING_COMPACT_MODEL_ONLY; no independent literature/TCAD/measurement validation')
        path=out/'selection_manifest.json'
        if path.exists() and read_json(path)!=frozen:raise RuntimeError('Selection source/config changed; use a new output')
        if not path.exists():write_json(path,frozen)
        if not read_json(run/'run_status.json')['complete']:raise RuntimeError('Finish all search arms first')
        initial_keys=set();baseline=None
        for p in sorted((run/'initial').glob('seed_*/evaluations/*.json')):
            r=read_json(p);initial_keys.add(r['physical_input_sha256'])
            if r['index']==0 and baseline is None:baseline=compact(r)
        proposals={};proposal_records=0;initial_copies=0;invalid=0
        for arm in sorted((run/'arms').glob('graph_*/seed_*/flywire')):
            seed=int(arm.parent.name.split('_')[1]);gs=int(arm.parent.parent.name.split('_')[1])
            for p in sorted((arm/'evaluations').glob('*.json')):
                r=read_json(p)
                if not actual_flywire_proposal(r,initial_keys):
                    initial_copies+=r.get('source')=='shared_initial';invalid+=r['status']!='ok';continue
                proposal_records+=1;key=oracle.input_key(r['candidate'])
                if key!=r['physical_input_sha256']:raise RuntimeError('Wrong physical input hash')
                entry=proposals.setdefault(key,dict(record=compact(r),sources=[]))
                entry['sources'].append(dict(arm=str(arm.relative_to(run)),seed=seed,graph_seed=gs,index=r['index'],
                    candidate_sha256=r['candidate_sha256'],prediction_before_evaluation=r['prediction_before_evaluation']))
        allrows=[]
        for key,entry in proposals.items():
            r=entry['record'];allrows.append(dict(physical_input_sha256=key,**r['candidate'],**r['metrics'],
                material_ready=r['native']['metrics']['currentMaterialReady'],sources=json.dumps(entry['sources']),
                violations=json.dumps(r['violations'])))
        pd.DataFrame(allrows).to_csv(out/'all_flywire_proposals_12step.csv',index=False)
        write_json(out/'all_flywire_proposals.json',[dict(physical_input_sha256=k,**v) for k,v in proposals.items()])
        targets={k:oracle.schema['metrics'][k]['target'] for k in METRICS}
        # Baseline is an explicitly defined comparison point even if it fails
        # retention/EBD; it is not mislabeled as an already qualified device.
        base12=baseline['metrics'];candidate_keys=[k for k,v in proposals.items() if eligible(v['record'],base12,targets)]
        estimated=len(candidate_keys)*2+2+settings['count']*3
        print(f'Actual FlyWire proposals: {proposal_records} records, {len(proposals)} unique inputs; '
            f'12-step eligible: {len(candidate_keys)}. Recheck <= {estimated} native calls '
            f'(~{estimated*settings["expected_evaluation_seconds"]:.1f}s oracle estimate).',flush=True)
        def evaluate(c,steps,patch=None):
            nonlocal calls
            patch=patch or {};profile,violations=oracle.validate(c)
            if violations:raise RuntimeError(str(violations))
            key=oracle.input_key(c);context=fingerprint(dict(physical_input_sha256=key,steps=steps,project_patch=patch))
            path=cache/(context+'.json.gz')
            if path.exists():r=load_compressed(path)
            else:
                inputs=oracle.engine.request(dict(op='validate',candidate=c,profile=profile));inputs['project'].update(patch)
                r=native.evaluate(inputs,steps)
                if any(r['native']['project'].get(k)!=v for k,v in patch.items()):raise RuntimeError('Ignored project patch')
                r.update(candidate=c,profile=profile,physical_input_sha256=key,context_sha256=context,project_patch=patch)
                save_compressed(path,r);calls+=1
            if r['physical_input_sha256']!=key:raise RuntimeError('Cached candidate mismatch')
            checks=native_invariants(r)
            invariants.extend(dict(context_sha256=context,check=k,passed=v) for k,v in checks.items())
            if not all(checks.values()):raise RuntimeError('Native invariant failed')
            return r,path
        base_values={12:baseline}
        for steps in [24,48]:base_values[steps]=evaluate(baseline['candidate'],steps)[0]
        base48=base_values[48]['metrics'];verified=[];audit=[]
        for i,key in enumerate(candidate_keys):
            entry=proposals[key];record=entry['record'];values={12:record}
            for steps in [24,48]:values[steps]=evaluate(record['candidate'],steps)[0]
            keep=eligible(values[48],base48,targets)
            deltas={k:abs(values[48]['metrics'][k]-values[24]['metrics'][k]) for k in METRICS}
            convergence=all(deltas[k]<=settings['convergence_tolerance'][k] for k in METRICS)
            row=dict(physical_input_sha256=key,candidate=record['candidate'],sources=entry['sources'],
                values={str(s):v['metrics'] for s,v in values.items()},metrics=values[48]['metrics'],
                native_metrics=values[48]['native']['metrics'],profile=record['profile'],
                improvement_score_pct=improvement_score(values[48]['metrics'],base48),
                relative_gains_pct=gains(values[48]['metrics'],base48),
                retention_delta_pp=values[48]['metrics']['retention_e']-base48['retention_e'],
                delta_24_to_48=deltas,convergence_pass=convergence,eligible_48step=keep)
            audit.append(dict(physical_input_sha256=key,eligible_48step=keep,convergence_pass=convergence,
                **{k:values[48]['metrics'][k] for k in METRICS},improvement_score_pct=row['improvement_score_pct']))
            if keep:verified.append(row)
            if (i+1)%10==0:print(f'48-step candidates checked {i+1}/{len(candidate_keys)}',flush=True)
        chosen=diverse_top(verified,oracle.space,settings['count'],settings['minimum_normalized_geometry_difference'],settings['minimum_profile_rms_at_percent'])
        if len(chosen)!=settings['count']:raise RuntimeError(f'Only {len(chosen)} sufficiently different eligible proposals; do not fabricate or relax filters silently')
        pareto=nondominated([r['physical_input_sha256'] for r in verified],[r['metrics'] for r in verified])
        summary=[];profiles=[];replay=[]
        for rank,r in enumerate(chosen,1):
            identifier=f'F{rank:02d}';c=r['candidate'];r.update(id=identifier,rank=rank,pareto_among_verified=pareto[r['physical_input_sha256']])
            strict,_=evaluate(c,48,{'breakdownStrengthFactor':settings['strict_strength_factor']})
            at_fixed_r,_=evaluate(dict(c,radius_nm=float(settings['matched_radius_nm'])),48)
            ref_same_r,_=evaluate(dict(baseline['candidate'],radius_nm=c['radius_nm']),48)
            r.update(strict_EBD_factor_1_ready=ready(strict),candidate_at_reference_radius_metrics=at_fixed_r['metrics'],
                reference_at_candidate_radius_metrics=ref_same_r['metrics'],
                matched_radius_gains_pct=gains(r['metrics'],ref_same_r['metrics']),
                total_dielectric_nm=sum(c[k] for k in ['dtox_nm','trap_nm','sio_box_nm','alo_box_nm']))
            m=r['native_metrics'];checks=m['breakdownChecks'];util=max(row['utilizationPct'] for phase in checks.values() for row in phase['rows'])
            r['worst_EBD_utilization_pct']=util
            summary.append(dict(id=identifier,rank=rank,**c,total_dielectric_nm=r['total_dielectric_nm'],
                effective_EOT_nm=m['effectiveEotNm'],**{k:r['metrics'][k] for k in METRICS},
                **{'gain_'+k+'_pct':r['relative_gains_pct'][k] for k in METRICS},retention_delta_pp=r['retention_delta_pp'],
                improvement_score_pct=r['improvement_score_pct'],worst_EBD_utilization_pct=util,
                strict_EBD_factor_1_ready=r['strict_EBD_factor_1_ready'],convergence_pass=r['convergence_pass'],
                pareto_among_verified=r['pareto_among_verified'],source_count=len(r['sources']),
                source=json.dumps(r['sources']),physical_input_sha256=r['physical_input_sha256']))
            for z,n in zip(r['profile']['z_angstrom'],r['profile']['N']):profiles.append(dict(id=identifier,z_angstrom=z,N_at_percent=n))
            exact,physicalfile=evaluate(c,48)
            write_json(out/'designs'/f'{identifier}.json',dict(id=identifier,candidate=c,profile=r['profile'],
                exact_native_stack=exact['native']['stack'],exact_native_project=exact['native']['project'],
                engine_source_commit=oracle.schema['source_commit'],physical_input_sha256=r['physical_input_sha256'],
                graph_sources=r['sources'],metrics_48step=r['metrics'],evidence_level=oracle.schema['evidence_level']))
            replay.append(dict(id=identifier,candidate=c,expected_metrics_48step=r['metrics'],physical_input_sha256=r['physical_input_sha256']))
        pd.DataFrame(summary).to_csv(out/'candidates.csv',index=False)
        pd.DataFrame(profiles).to_csv(out/'N_profiles_1A.csv',index=False)
        pd.DataFrame(audit).to_csv(out/'eligible_pool_48step.csv',index=False)
        pd.DataFrame(invariants).to_csv(out/'native_invariants.csv',index=False)
        write_json(out/'candidates.json',chosen);write_json(out/'replay_inputs.json',replay)
        write_json(out/'baseline.json',dict(candidate=baseline['candidate'],profile=baseline['profile'],
            metrics_by_steps={str(s):v['metrics'] for s,v in base_values.items()},
            native_metrics_48step=base_values[48]['native']['metrics'],original_initial_reference=True))
        write_json(out/'audit.json',dict(complete=True,search_run=str(run),search_logical_budget=read_json(run/'run_status.json')['search_logical_budget'],
            search_actual_calls=read_json(run/'run_status.json')['search_actual_calls'],actual_flywire_proposal_records=proposal_records,
            unique_actual_proposals=len(proposals),excluded_shared_initial_copies=initial_copies,failed_records=invalid,
            eligible_at_12_steps=len(candidate_keys),eligible_at_48_steps=len(verified),selected=len(chosen),
            selected_unique_inputs=len({r['physical_input_sha256'] for r in chosen}),initial_overlap=0,
            native_calls_this_invocation=calls,native_saved_verification_contexts=len(list(cache.glob('*.gz'))),
            all_selected_targets_met=True,all_selected_material_ready_factor_1_2=True,
            strict_EBD_factor_1_ready_count=sum(r['strict_EBD_factor_1_ready'] for r in chosen),
            converged_24_to_48=sum(r['convergence_pass'] for r in chosen),
            native_invariant_failures=sum(not r['passed'] for r in invariants),
            elapsed_s_this_invocation=time.perf_counter()-start,independent_TCAD_measurement=False))
        print(pd.DataFrame(summary)[['id','dtox_nm','trap_nm','sio_box_nm','alo_box_nm','radius_nm','pgm','ers','retention_e','memory_window','improvement_score_pct','strict_EBD_factor_1_ready']].to_string(index=False),flush=True)
    finally:native.close();oracle.engine.close();oracle.engine.process.stdout.close()


if __name__=='__main__':main()
