"""Empirical interval calibration with fresh, disjoint calibration/verification.

Does not change original model parameters, graph wiring, physics, or search.
The first holdout revealed undercoverage. It is not reused to fit or score the
correction. New calibration labels set residual quantiles; additional untouched
verification labels measure coverage. Sobol samples are not iid: no formal
coverage guarantee is claimed. Marginal intervals are not joint target guarantees.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from scipy import sparse
from flyflash.models import Ensemble
from flyflash.oracle import Oracle
from flyflash.util import read_json,write_json,digest,fingerprint
from validation.protocol import excluded_inputs,generate_holdout,save_compressed,load_compressed,native_invariants

ROOT=Path(__file__).resolve().parents[1]


def residual_quantile(residuals,coverage):
    residuals=np.asarray(residuals,dtype=float)
    if len(residuals)==0 or not 0<coverage<1 or not np.all(np.isfinite(residuals)):
        raise ValueError('Finite nonempty residuals and coverage in (0,1) required')
    order=int(np.ceil((len(residuals)+1)*coverage))
    if order>len(residuals):raise ValueError('Too few calibration points for requested coverage')
    return float(np.sort(np.abs(residuals))[order-1])


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--config',default='configs/calibration_unique64.json')
    parser.add_argument('--stop-after',type=int);a=parser.parse_args();config=read_json(a.config)
    start=time.perf_counter();run=Path(config['run']);prior=Path(config['prior_validation']);out=Path(config['output'])
    out.mkdir(parents=True,exist_ok=True);oracle=Oracle(read_json(run/'config.json')['oracle'])
    try:
        original=read_json(run/'manifest.json')
        if original['oracle']!=oracle.identity:raise RuntimeError('Original oracle changed')
        if original['experiment_code_sha256']!={p.name:digest(p) for p in sorted((ROOT/'flyflash').glob('*.py'))}:raise RuntimeError('Original experiment code changed')
        if not read_json(prior/'status.json')['complete']:raise RuntimeError('Complete discovery validation first')
        modelpaths=sorted((run/'arms').glob('graph_*/seed_*/*/final_model/model.npz'))
        paths=[Path(__file__),ROOT/'validation/protocol.py',prior/'holdout_candidates.json',prior/'prediction_lock.json',
            run/'manifest.json',run/'best_ready_candidate.json',*modelpaths]
        paths.extend(p.with_name('model.json') for p in modelpaths);paths.extend((run/'graphs').glob('*/adjacency.npz'))
        frozen=dict(config=config,source_sha256={str(p):digest(p) for p in paths},oracle=oracle.identity,
            labels_used_to_retrain_models=False,discovery_validation_reused_for_calibration_or_verification=False,
            formal_iid_coverage_guarantee=False,claim_level='EMPIRICAL_SAME_COMPACT_ENGINE_INTERVAL_CALIBRATION')
        manifest=out/'frozen_manifest.json'
        if manifest.exists() and read_json(manifest)!=frozen:raise RuntimeError('Calibration source/model/config changed; use a new output')
        if not manifest.exists():write_json(manifest,frozen)
        excluded,nfiles=excluded_inputs(oracle,config['exclude_runs'])
        prior_keys={r['physical_input_sha256'] for r in read_json(prior/'holdout_candidates.json')};excluded|=prior_keys
        best=read_json(run/'best_ready_candidate.json')['candidate'];rows=[];cohort_keys={}
        for i,cohort in enumerate(['calibration','verification']):
            settings=dict(config,seed=config['seed']+i*10000)
            points=generate_holdout(oracle,settings,excluded,best)
            cohort_keys[cohort]={r['physical_input_sha256'] for r in points}
            for r in points:r.update(index=len(rows),cohort=cohort);rows.append(r)
            excluded|=cohort_keys[cohort]
        candidatefile=out/'candidates.json'
        if candidatefile.exists() and read_json(candidatefile)!=rows:raise RuntimeError('Calibration candidates changed')
        if not candidatefile.exists():write_json(candidatefile,rows)
        write_json(out/'cohort_audit.json',dict(total_candidates=len(rows),
            calibration_candidates=len(cohort_keys['calibration']),verification_candidates=len(cohort_keys['verification']),
            calibration_verification_overlap=len(cohort_keys['calibration'] & cohort_keys['verification']),
            prior_validation_overlap=len((cohort_keys['calibration'] | cohort_keys['verification']) & prior_keys),
            candidate_sha256=digest(candidatefile)))
        predfile=out/'frozen_predictions.csv'
        if not predfile.exists():
            if any((out/'evaluations').glob('*.gz')):raise RuntimeError('Predictions must precede labels')
            x=np.array([oracle.space.encode(r['candidate']) for r in rows]);predictions=[]
            for path in modelpaths:
                arm=path.parent.parent;method=arm.name;seed=int(arm.parent.name.split('_')[1]);gs=int(arm.parent.parent.name.split('_')[1])
                info=read_json(path.with_name('model.json'));gd=run/'graphs'/f"{'rewired' if method=='rewired' else 'graph'}_{gs}"
                model=Ensemble(len(oracle.space.names),len(oracle.metric_names),sparse.load_npz(gd/'adjacency.npz'),
                    info['config'],info['seed'],info['mlp']).load(path.parent)
                mean,std=model.predict(x)
                for j,r in enumerate(rows):
                    for k,name in enumerate(oracle.metric_names):
                        predictions.append(dict(index=j,cohort=r['cohort'],stratum=r['stratum'],method=method,seed=seed,graph_seed=gs,
                            metric=name,prediction=mean[j,k],ensemble_std=std[j,k]))
            pd.DataFrame(predictions).to_csv(predfile,index=False)
            write_json(out/'prediction_lock.json',dict(sha256=digest(predfile),before_any_labels=True,models=len(modelpaths)))
        if digest(predfile)!=read_json(out/'prediction_lock.json')['sha256']:raise RuntimeError('Predictions changed')
        print(f'Independent interval calibration: {len(cohort_keys["calibration"])} new calibration + '
            f'{len(cohort_keys["verification"])} untouched verification inputs; <= '
            f'{len(rows)*config["expected_evaluation_seconds"]:.1f}s expected physical time; no model retraining.',flush=True)
        calls=0;labels=[];invariants=[]
        prediction=pd.read_csv(predfile)
        parametersfile=out/'calibration_parameters.csv'
        for row in rows:
            # Lock calibration parameters before the first verification label.
            if row['cohort']=='verification' and not parametersfile.exists():
                calibration=pd.DataFrame(labels).melt(id_vars=['index','cohort','stratum'],value_vars=oracle.metric_names,
                    var_name='metric',value_name='actual')
                fitting=prediction[prediction.cohort=='calibration'].merge(calibration,on=['index','cohort','stratum','metric'],validate='many_to_one')
                parameters=[]
                for keys,group in fitting.groupby(['method','seed','graph_seed','stratum','metric']):
                    method,seed,gs,stratum,metric=keys
                    parameters.append(dict(method=method,seed=seed,graph_seed=gs,stratum=stratum,metric=metric,n_calibration=len(group),
                        absolute_residual_margin=residual_quantile(group.actual-group.prediction,config['coverage'])))
                pd.DataFrame(parameters).to_csv(parametersfile,index=False)
                write_json(out/'calibration_lock.json',dict(sha256=digest(parametersfile),before_verification_labels=True,
                    calibration_calls=len(cohort_keys['calibration']),target_marginal_coverage=config['coverage']))
            path=out/'evaluations'/f'{row["index"]:06d}.json.gz'
            if path.exists():r=load_compressed(path)
            else:
                r=oracle.evaluate(row['candidate'])
                if r['status']!='ok':raise RuntimeError('Physical call failed '+str(r.get('error')))
                r.update(index=row['index'],cohort=row['cohort'],stratum=row['stratum'],physical_input_sha256=row['physical_input_sha256'])
                save_compressed(path,r);calls+=1
                if a.stop_after is not None and calls>=a.stop_after:
                    print('Stopped after atomic saves; same command resumes.',flush=True);return
            if oracle.input_key(r['candidate'])!=row['physical_input_sha256']:raise RuntimeError('Saved input mismatch')
            labels.append(dict(index=row['index'],cohort=row['cohort'],stratum=row['stratum'],physical_input_sha256=row['physical_input_sha256'],
                material_ready=not r['violations'],**r['metrics']))
            invariants.extend(dict(index=row['index'],check=k,passed=v) for k,v in native_invariants(r).items())
            if (row['index']+1)%32==0:print(f'Calibration/verification physics {row["index"]+1}/{len(rows)}',flush=True)
        if digest(parametersfile)!=read_json(out/'calibration_lock.json')['sha256']:raise RuntimeError('Calibration parameters changed')
        labels=pd.DataFrame(labels);labels.to_csv(out/'labels.csv',index=False)
        long=labels.melt(id_vars=['index','cohort','stratum'],value_vars=oracle.metric_names,var_name='metric',value_name='actual')
        test=prediction[prediction.cohort=='verification'].merge(long,on=['index','cohort','stratum','metric'],validate='many_to_one')
        test=test.merge(pd.read_csv(parametersfile),on=['method','seed','graph_seed','stratum','metric'],validate='many_to_one')
        test['absolute_error']=abs(test.actual-test.prediction)
        test['raw_covered']=test.absolute_error<=1.96*test.ensemble_std
        test['calibrated_covered']=test.absolute_error<=test.absolute_residual_margin
        test['calibrated_interval_width']=2*test.absolute_residual_margin
        test.to_csv(out/'verification_predictions.csv',index=False);test.to_parquet(out/'verification_predictions.parquet',index=False)
        arm=test.groupby(['method','seed','graph_seed','stratum','metric'])[['raw_covered','calibrated_covered','calibrated_interval_width','absolute_error']].mean().reset_index()
        arm.to_csv(out/'verification_scores.csv',index=False)
        summary=arm.groupby(['method','stratum','metric'])[['raw_covered','calibrated_covered','calibrated_interval_width','absolute_error']].mean().reset_index()
        summary.to_csv(out/'verification_summary.csv',index=False)
        inv=pd.DataFrame(invariants);inv.to_csv(out/'native_invariants.csv',index=False)
        status=dict(complete=True,total_saved_physical_calls=len(rows),new_calls_this_invocation=calls,
            calibration_calls=len(cohort_keys['calibration']),verification_calls=len(cohort_keys['verification']),
            invariant_checks=len(inv),invariant_failures=int((~inv.passed).sum()),elapsed_s_this_invocation=time.perf_counter()-start,
            original_search_models_unchanged=True,original_search_uses_calibrated_intervals=False,
            independent_tcad_or_measurement=False,formal_coverage_guarantee=False)
        write_json(out/'status.json',status);print(json.dumps(status,indent=2),flush=True)
        if status['invariant_failures']:raise RuntimeError('Native invariant failed')
    finally:oracle.engine.close()


if __name__=='__main__':main()
