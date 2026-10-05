r"""Frozen held-out prediction, native convergence and controlled counterexamples.

Windows: .\.venv\Scripts\python.exe scripts/Validate-Physics.py --config configs/validation_unique64.json
Resume uses the same command; --stop-after stops new physical calls after N saves.
"""
from __future__ import annotations
import argparse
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
from scipy import sparse
from flyflash.models import Ensemble
from flyflash.oracle import Oracle
from flyflash.util import digest,fingerprint,read_json,write_json,runtime
from validation.protocol import (excluded_inputs,generate_holdout,read_candidate_tail,
    save_compressed,load_compressed,native_invariants,prediction_scores)

ROOT=Path(__file__).resolve().parents[1]


class Native:
    def __init__(self):
        node=os.environ.get('FLYFLASH_NODE') or shutil.which('node')
        self.process=subprocess.Popen([node,str(ROOT/'validation/native-worker.mjs')],stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,text=True,encoding='utf-8',bufsize=1)

    def evaluate(self,inputs,steps):
        self.process.stdin.write(json.dumps(dict(**inputs,steps=steps),allow_nan=False)+'\n')
        self.process.stdin.flush()
        line=self.process.stdout.readline()
        if not line:raise RuntimeError('Native validation worker exited')
        r=json.loads(line)
        if not r['ok']:raise RuntimeError(r['error'])
        return r['result']

    def close(self):
        self.process.stdin.close()
        try:self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:self.process.terminate();self.process.wait(timeout=2)


def setup(config):
    run=Path(config['run']);out=Path(config['output']);out.mkdir(parents=True,exist_ok=True)
    oracle=Oracle(read_json(run/'config.json')['oracle'])
    original=read_json(run/'manifest.json')
    if oracle.identity!=original['oracle']:raise RuntimeError('Original oracle changed: relocate paths with Relocate-Run.py if needed')
    if original['experiment_code_sha256']!={p.name:digest(p) for p in sorted((ROOT/'flyflash').glob('*.py'))}:
        raise RuntimeError('Original experiment code changed')
    arms=sorted((run/'arms').glob('graph_*/seed_*/*/final_model/model.npz'))
    files=[ROOT/'scripts/Validate-Physics.py',*sorted((ROOT/'validation').glob('*.py')),ROOT/'validation/native-worker.mjs',
           run/'manifest.json',run/'best_ready_candidate.json',*arms]
    files.extend(p.with_name('model.json') for p in arms)
    files.extend((run/'graphs').glob('*/adjacency.npz'))
    frozen=dict(config=config,source_and_model_sha256={str(p):digest(p) for p in files},
        oracle=oracle.identity,protocol='Labels are evaluated only after all frozen-model predictions are saved. No training or tuning on holdout.',
        validation_type='same unchanged compact engine',independent_tcad_or_measurement=False)
    path=out/'frozen_manifest.json'
    if path.exists() and read_json(path)!=frozen:raise RuntimeError('Frozen validation inputs/config/source/models changed; use a new output directory')
    if not path.exists():write_json(path,frozen);write_json(out/'runtime.json',runtime())
    excluded,nfiles=excluded_inputs(oracle,config['exclude_runs'])
    best=read_json(run/'best_ready_candidate.json')['candidate']
    rows=generate_holdout(oracle,config,excluded,best)
    pointfile=out/'holdout_candidates.json'
    if pointfile.exists() and read_json(pointfile)!=rows:raise RuntimeError('Holdout or historical exclusion set changed')
    if not pointfile.exists():write_json(pointfile,rows)
    write_json(out/'holdout_audit.json',dict(excluded_evaluation_records=nfiles,excluded_unique_inputs=len(excluded),
        holdout_points=len(rows),holdout_unique_inputs=len({r['physical_input_sha256'] for r in rows}),
        overlap_with_prior_physical_evaluations=len(excluded & {r['physical_input_sha256'] for r in rows}),
        candidates_sha256=digest(pointfile),labels_used_for_training=False,pre_registration=config))
    # Fixed predictions must exist before any labels are obtained.
    predictionfile=out/'frozen_predictions.csv'
    if not predictionfile.exists():
        if any((out/'evaluations').glob('*.gz')):raise RuntimeError('Missing pre-label predictions in nonempty validation')
        x=np.array([oracle.space.encode(r['candidate']) for r in rows]);predictions=[]
        for path in arms:
            arm=path.parent.parent;method=arm.name;seed=int(arm.parent.name.split('_')[1]);gs=int(arm.parent.parent.name.split('_')[1])
            info=read_json(path.with_name('model.json'))
            graph=run/'graphs'/f"{'rewired' if method=='rewired' else 'graph'}_{gs}"
            model=Ensemble(len(oracle.space.names),len(oracle.metric_names),sparse.load_npz(graph/'adjacency.npz'),
                info['config'],info['seed'],info['mlp']).load(path.parent)
            mean,std=model.predict(x)
            for i,row in enumerate(rows):
                for k,name in enumerate(oracle.metric_names):
                    predictions.append(dict(index=i,stratum=row['stratum'],method=method,seed=seed,graph_seed=gs,
                        metric=name,prediction=mean[i,k],ensemble_std=std[i,k],training_mean=model.mean[k]))
        pd.DataFrame(predictions).to_csv(predictionfile,index=False)
        write_json(out/'prediction_lock.json',dict(file_sha256=digest(predictionfile),before_labels=True,
            models=len(arms),rows=len(predictions),model_hashes={str(p):digest(p) for p in arms}))
    if digest(predictionfile)!=read_json(out/'prediction_lock.json')['file_sha256']:raise RuntimeError('Frozen predictions changed')
    return run,out,oracle,rows,best,arms


def report_predictions(out,oracle,rows):
    labels=[]
    for row in rows:
        r=load_compressed(out/'evaluations'/f"{row['index']:06d}.json.gz")
        labels.append(dict(index=row['index'],stratum=row['stratum'],physical_input_sha256=row['physical_input_sha256'],
            material_ready=not r['violations'],targets_met=oracle.meets_targets(r['metrics']),elapsed_s=r['elapsed_s'],
            **row['candidate'],**{k:r['metrics'][k] for k in oracle.metric_names}))
    frame=pd.DataFrame(labels);frame.to_csv(out/'holdout_labels.csv',index=False);frame.to_parquet(out/'holdout_labels.parquet',index=False)
    pred=pd.read_csv(out/'frozen_predictions.csv');long=frame.melt(id_vars=['index','stratum','material_ready','targets_met'],
        value_vars=oracle.metric_names,var_name='metric',value_name='actual')
    joint=pred.merge(long,on=['index','stratum','metric'],validate='many_to_one');joint.to_parquet(out/'prediction_comparison.parquet',index=False)
    scores=[];classification=[]
    for keys,group in joint.groupby(['method','seed','graph_seed','metric','stratum']):
        method,seed,gs,metric,stratum=keys;scale=oracle.schema['metrics'][metric]['scale']
        result=prediction_scores(group.actual.to_numpy(),group.prediction.to_numpy(),group.ensemble_std.to_numpy(),scale)
        scores.append(dict(method=method,seed=seed,graph_seed=gs,metric=metric,stratum=stratum,**result))
        # Per-arm training-mean baseline is frozen; its parameters never use labels.
        baseline=prediction_scores(group.actual.to_numpy(),group.training_mean.to_numpy(),np.zeros(len(group)),scale)
        scores.append(dict(method=method+'_training_mean',seed=seed,graph_seed=gs,metric=metric,stratum=stratum,**baseline))
    for keys,group in joint.groupby(['method','seed','graph_seed','stratum']):
        method,seed,gs,stratum=keys
        g=group.pivot(index='index',columns='metric',values='prediction')
        predicted=np.ones(len(g),dtype=bool)
        for name in oracle.metric_names:
            s=oracle.schema['metrics'][name]
            predicted&=(g[name].to_numpy()>=s['target']) if s['direction']=='max' else (g[name].to_numpy()<=s['target'])
        actual=frame.set_index('index').loc[g.index,'targets_met'].to_numpy()
        tp=int(np.sum(predicted & actual));fp=int(np.sum(predicted & ~actual));fn=int(np.sum(~predicted & actual))
        classification.append(dict(method=method,seed=seed,graph_seed=gs,stratum=stratum,n=len(actual),tp=tp,fp=fp,fn=fn,
            tn=int(np.sum(~predicted & ~actual)),precision=tp/(tp+fp) if tp+fp else None,
            recall=tp/(tp+fn) if tp+fn else None,actual_targets=int(actual.sum()),predicted_targets=int(predicted.sum()),
            material_readiness_predicted=False))
    scores=pd.DataFrame(scores);scores.to_csv(out/'holdout_scores.csv',index=False)
    summary=scores.groupby(['method','stratum','metric'])[['mae','rmse','normalized_rmse','spearman','ensemble_95_coverage']].mean().reset_index()
    summary.to_csv(out/'holdout_summary.csv',index=False)
    pd.DataFrame(classification).to_csv(out/'target_classification.csv',index=False)
    return frame,summary


def plot(out,summary,convergence):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    metrics=['pgm','ers','retention_e','memory_window'];methods=['flywire','rewired','mlp']
    fig,axes=plt.subplots(1,2,figsize=(12,4),layout='constrained')
    for ax,stratum in zip(axes,['global','local']):
        for i,method in enumerate(methods):
            block=summary[(summary.method==method)&(summary.stratum==stratum)].set_index('metric')
            ax.bar(np.arange(4)+(i-1)*.25,[block.loc[k,'normalized_rmse'] for k in metrics],width=.25,label=method)
        ax.set_xticks(range(4),['PGM','ERS','retention e','window']);ax.set_ylabel('RMSE / fixed physical scale')
        ax.set_title(f'Frozen holdout: {stratum}');ax.legend()
    fig.savefig(out/'holdout_error.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(2,2,figsize=(11,7),layout='constrained')
    for ax,metric in zip(axes.flat,metrics):
        block=convergence[convergence.metric==metric]
        for name in ['12_to_48','24_to_48']:
            values=block[block.comparison==name]['abs_difference'].to_numpy()
            ax.plot(np.sort(values),np.arange(1,len(values)+1)/len(values),label=name)
        ax.set_xlabel('Absolute difference ('+('percentage points' if metric=='retention_e' else 'V')+')')
        ax.set_ylabel('Fraction of checked candidates');ax.set_title(metric);ax.legend()
    fig.savefig(out/'numerical_convergence.png',dpi=170);plt.close(fig)


def main():
    p=argparse.ArgumentParser();p.add_argument('--config',default='configs/validation_unique64.json')
    p.add_argument('--stop-after',type=int);a=p.parse_args();config=read_json(a.config)
    start=time.perf_counter();run,out,oracle,rows,best,arms=setup(config);calls=0
    nconvergence=config['convergence_global']+config['convergence_local']+len(arms)+1
    print(f'Frozen validation: {len(rows)} NEW heldout inputs, {len(arms)} models; 0 retraining. '
        f'Convergence <= {nconvergence} inputs x 2 additional step settings plus controls. '
        f'Estimated physical time <= {(len(rows)+nconvergence*2+20)*config["expected_evaluation_seconds"]:.1f}s; I/O and prediction overhead extra.',flush=True)
    native=Native()
    def checkpoint():
        nonlocal calls
        calls+=1
        if a.stop_after is not None and calls>=a.stop_after:
            write_json(out/'progress.json',dict(complete=False,new_calls_this_invocation=calls,elapsed_s=time.perf_counter()-start))
            print('Stopped after atomic physical result saves; resume with the same command.',flush=True)
            raise SystemExit(0)
    def direct(candidate,steps,project_patch=None):
        profile,violations=oracle.validate(candidate)
        if violations:raise RuntimeError('Invalid direct control: '+str(violations))
        inputs=oracle.engine.request(dict(op='validate',candidate=candidate,profile=profile))
        if project_patch:inputs['project'].update(project_patch)
        result=native.evaluate(inputs,steps)
        if project_patch and any(result['native']['project'].get(k)!=v for k,v in project_patch.items()):
            raise RuntimeError('Engine did not apply requested control condition')
        return result
    invariant_rows=[]
    try:
        for row in rows:
            path=out/'evaluations'/f"{row['index']:06d}.json.gz"
            if path.exists():r=load_compressed(path)
            else:
                r=oracle.evaluate(row['candidate'])
                if r['status']!='ok':raise RuntimeError('Heldout physical call failed: '+str(r))
                r.update(index=row['index'],stratum=row['stratum'],physical_input_sha256=row['physical_input_sha256'])
                save_compressed(path,r);checkpoint()
            if oracle.input_key(r['candidate'])!=row['physical_input_sha256']:raise RuntimeError('Saved holdout input mismatch')
            invariant_rows.extend(dict(stage='holdout12',index=row['index'],check=k,passed=v) for k,v in native_invariants(r).items())
            if (row['index']+1)%32==0:print(f'Heldout evaluated {row["index"]+1}/{len(rows)}',flush=True)
        labels,summary=report_predictions(out,oracle,rows)
        # Predefined deterministic convergence sample: no selection by holdout error.
        points=[dict(name='original_reference',candidate=read_json(run/'config.json')['initial_candidates'][0],path=run/'initial/seed_7/evaluations/000000.json')]
        points[0]['candidate']=read_candidate_tail(points[0]['path'])
        for modelpath in arms:
            arm=modelpath.parent.parent;frame=pd.read_csv(arm/'results.csv')
            good=frame[(frame.status=='ok') & frame.material_ready]
            if good.empty:good=frame[frame.status=='ok']
            utility=sum(good[k]/oracle.schema['metrics'][k]['scale'] for k in oracle.metric_names)/len(oracle.metric_names)
            index=int(good.loc[utility.idxmax(),'index']);path=arm/'evaluations'/f'{index:06d}.json'
            points.append(dict(name=str(arm.relative_to(run/'arms')),candidate=read_candidate_tail(path),path=path))
        for stratum,count in [('global',config['convergence_global']),('local',config['convergence_local'])]:
            selected=[r for r in rows if r['stratum']==stratum][:count]
            points.extend(dict(name=f'holdout_{r["index"]}',candidate=r['candidate'],path=out/'evaluations'/f'{r["index"]:06d}.json.gz') for r in selected)
        unique={}
        for point in points:
            key=oracle.input_key(point['candidate']);unique.setdefault(key,point)
        comparisons=[];converged_candidates=[]
        for j,(key,point) in enumerate(unique.items()):
            base=load_compressed(point['path']) if point['path'].suffix=='.gz' else read_json(point['path'])
            values={12:base};ready={12:base['native']['metrics']['currentMaterialReady']}
            for steps in config['steps'][1:]:
                path=out/'convergence'/f'{key}_{steps}.json.gz'
                if path.exists():r=load_compressed(path)
                else:
                    r=direct(point['candidate'],steps);r.update(candidate=point['candidate'],physical_input_sha256=key,name=point['name'])
                    save_compressed(path,r);checkpoint()
                values[steps]=r;ready[steps]=r['native']['metrics']['currentMaterialReady']
                invariant_rows.extend(dict(stage=f'convergence{steps}',index=j,check=k,passed=v) for k,v in native_invariants(r).items())
            target_by_steps={s:oracle.meets_targets(r['metrics']) for s,r in values.items()}
            candidate_ok=True
            for metric in oracle.metric_names:
                for lower in [12,24]:
                    difference=abs(values[lower]['metrics'][metric]-values[48]['metrics'][metric]);tol=config['convergence_absolute_tolerance'][metric]
                    comparisons.append(dict(name=point['name'],physical_input_sha256=key,metric=metric,comparison=f'{lower}_to_48',
                        value_lower=values[lower]['metrics'][metric],value_48=values[48]['metrics'][metric],abs_difference=difference,
                        tolerance=tol,passed=difference<=tol))
                    if lower==24:candidate_ok&=difference<=tol
            converged_candidates.append(dict(name=point['name'],physical_input_sha256=key,all_metrics_24_to_48_pass=bool(candidate_ok),
                targets_12=target_by_steps[12],targets_24=target_by_steps[24],targets_48=target_by_steps[48],
                material_ready_12=ready[12],material_ready_48=ready[48]))
            if (j+1)%8==0:print(f'Numerical convergence {j+1}/{len(unique)}',flush=True)
        convergence=pd.DataFrame(comparisons);convergence.to_csv(out/'convergence_comparison.csv',index=False)
        pd.DataFrame(converged_candidates).to_csv(out/'convergence_candidates.csv',index=False)
        # Controls specify conditions outside the surrogate's fixed context. They
        # validate only the native engine and are never scored as model holdout.
        nonzero=dict(best,n_height=20.,n_peak_pos=.3,n_width=.15,n_skew=0.)
        controls=[('best_direct_12',best,{}),('zero_height_shifted_peak',dict(best,n_peak_pos=.85,n_width=.3,n_skew=-.7),{}),
            ('nonzero_peak_channel',nonzero,{}),('nonzero_peak_gate',dict(nonzero,n_peak_pos=.7),{}),
            ('lower_trap_density',dict(best,trap_e18=20.),{}),
            ('cool_retention_25C',best,{'temperatureC':25}),('hot_retention_125C',best,{'temperatureC':125})]
        control_values={}
        for name,c,patch in controls:
            path=out/'controls'/f'{name}.json.gz'
            if path.exists():r=load_compressed(path)
            else:
                r=direct(c,12,patch);r.update(candidate=c,name=name,project_patch=patch)
                save_compressed(path,r);checkpoint()
            control_values[name]=r
            invariant_rows.extend(dict(stage=name,index=0,check=k,passed=v) for k,v in native_invariants(r).items())
        best_record=read_json(run/'best_ready_candidate.json')
        base=control_values['best_direct_12'];alias=control_values['zero_height_shifted_peak']
        controls_audit=dict(adapter_direct_parity=all(base['metrics'][k]==best_record['metrics'][k] for k in oracle.metric_names),
            zero_height_physical_alias_key=oracle.input_key(best)==oracle.input_key(alias['candidate']),
            zero_height_null_effect=all(base['metrics'][k]==alias['metrics'][k] for k in oracle.metric_names),
            zero_height_identical_N=oracle.space.profile(best)['N']==oracle.space.profile(alias['candidate'])['N'],
            retention_temperature_monotonic=(control_values['cool_retention_25C']['metrics']['retention_e']>=base['metrics']['retention_e']>=
                control_values['hot_retention_125C']['metrics']['retention_e']),
            temperature_checks_fixed_other_project_fields=all(
                {k:v for k,v in control_values[name]['native']['project'].items() if k!='temperatureC'}==
                {k:v for k,v in base['native']['project'].items() if k!='temperatureC'}
                for name in ['cool_retention_25C','hot_retention_125C']),claim_level='NATIVE_COMPACT_ENGINE_ONLY')
        # Capture actual native intermediate deltas; retain unavailable values as null.
        mechanism=[]
        for name,r in control_values.items():
            if name=='best_direct_12':continue
            reference=control_values['nonzero_peak_channel'] if name=='nonzero_peak_gate' else base
            for metric in oracle.metric_names:
                mechanism.append(dict(control=name,kind='metric',quantity=metric,unit=oracle.schema['metrics'][metric]['unit'],
                    baseline=reference['metrics'][metric],changed=r['metrics'][metric],delta=r['metrics'][metric]-reference['metrics'][metric]))
            for layer in ['dtox','trap','sioBox','aloBox']:
                for quantity,unit in [('fields','MV/cm'),('shares','fraction')]:
                    for phase in ['program','erase']:
                        before=reference['native']['physics'][phase]['state'][quantity][layer];after=r['native']['physics'][phase]['state'][quantity][layer]
                        mechanism.append(dict(control=name,kind='native_intermediate',quantity=f'{phase}_{layer}_{quantity}',unit=unit,
                            baseline=before,changed=after,delta=after-before))
            for quantity in ['channelEscapeAction','gateChargeEscapeAction','tatDrive','storedChargeCentroid']:
                before=reference['native']['physics']['retention']['wlPath'][quantity];after=r['native']['physics']['retention']['wlPath'][quantity]
                mechanism.append(dict(control=name,kind='native_intermediate',quantity=quantity,unit='fraction' if 'Centroid' in quantity else 'dimensionless',
                    baseline=before,changed=after,delta=after-before))
        pd.DataFrame(mechanism).to_csv(out/'controlled_mechanisms.csv',index=False);write_json(out/'controls_audit.json',controls_audit)
        invariants=pd.DataFrame(invariant_rows);invariants.to_csv(out/'native_invariants.csv',index=False)
        plot(out,summary,convergence)
        eval_count=len(list((out/'evaluations').glob('*.gz')));conv_count=len(list((out/'convergence').glob('*.gz')));control_count=len(list((out/'controls').glob('*.gz')))
        status=dict(complete=True,heldout_physical_calls=eval_count,convergence_physical_calls=conv_count,control_physical_calls=control_count,
            total_saved_physical_calls=eval_count+conv_count+control_count,new_calls_this_invocation=calls,
            invariants_checked=len(invariants),invariant_failures=int((~invariants.passed).sum()),controls_audit=controls_audit,
            convergence_candidates=len(unique),converged_24_to_48=sum(r['all_metrics_24_to_48_pass'] for r in converged_candidates),
            elapsed_s_this_invocation=time.perf_counter()-start,independent_tcad_or_measurement=False,
            labels_used_for_training=False,prediction_sha256=digest(out/'frozen_predictions.csv'))
        write_json(out/'status.json',status);write_json(out/'progress.json',status)
        print(json.dumps(status,indent=2),flush=True)
        if status['invariant_failures'] or not all(v for v in controls_audit.values() if isinstance(v,bool)):
            raise RuntimeError('Native invariant or control failed; inspect saved validation results')
    finally:native.close();oracle.engine.close()


if __name__=='__main__':main()
