"""Hold-out construction, read-only native checks, and frozen prediction scores."""
from __future__ import annotations
import gzip
import json
import os
from pathlib import Path
import re
import numpy as np
from scipy.stats import spearmanr
from flyflash.util import fingerprint


def read_candidate_tail(path):
    """Exact JSON floats, without loading megabytes of native intermediate data."""
    with open(path, 'rb') as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell()-65536))
        tail=f.read().decode('utf-8')
    marker='"candidate": '
    at=tail.rfind(marker)
    if at<0:
        raise ValueError(f'Cannot read exact candidate from {path}')
    return json.JSONDecoder().raw_decode(tail[at+len(marker):])[0]


def excluded_inputs(oracle, roots):
    keys=set(); files=[]
    for root in roots:
        root=Path(root)
        files.extend(root.glob('**/evaluations/*.json'))
        files.extend(root.glob('**/oracle_evaluations/*.json'))
    for path in sorted(set(files)):
        keys.add(oracle.input_key(read_candidate_tail(path)))
    return keys,len(set(files))


def generate_holdout(oracle, config, excluded, best):
    rows=[]; seen=set(excluded); space=oracle.space
    strata=[('global',space.sobol(max(4096,config['global_candidates']*16),config['seed']),config['global_candidates'])]
    rng=np.random.default_rng(config['seed']+1)
    local=np.clip(space.encode(best)+rng.normal(0,config['local_sigma'],
        (max(4096,config['local_candidates']*16),len(space.names))),0,1)
    strata.append(('local',local,config['local_candidates']))
    for name, pool, count in strata:
        accepted=0
        for u in pool:
            c=space.decode(u); profile=space.profile(c)
            if space.local_violations(c,profile):continue
            key=oracle.input_key(c,profile)
            if key in seen:continue
            seen.add(key)
            rows.append(dict(index=len(rows),stratum=name,candidate=c,
                             physical_input_sha256=key,candidate_sha256=fingerprint(c)))
            accepted+=1
            if accepted==count:break
        if accepted!=count:raise RuntimeError('Not enough novel valid '+name+' candidates')
    return rows


def save_compressed(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    # mtime=0 ensures repeatable archive bytes; atomic save survives interruption.
    with open(tmp,'wb') as f:
        with gzip.GzipFile(filename='',mode='wb',fileobj=f,mtime=0) as z:
            z.write(json.dumps(value,allow_nan=False,separators=(',',':')).encode())
    os.replace(tmp,path)


def load_compressed(path):
    with gzip.open(path,'rt',encoding='utf-8') as f:return json.load(f)


def native_invariants(result):
    """Algebraic identities/bounds on quantities the native engine actually exports.

    These are internal consistency checks, not independent physical validation.
    Threshold-voltage contributions are never described as carrier counts.
    """
    n=result['native'];p=n['physics']['program'];e=n['physics']['erase'];m=n['metrics']
    r=n['physics']['retention'];rows=n['physics']['material']['rows']
    cap_e=sum(b['electronCapacityCm2'] for b in rows)
    cap_h=sum(b['holeCapacityCm2'] for b in rows)
    d=e['diagnostics']
    checks={
        'finite_metrics':all(np.isfinite(result['metrics'][k]) for k in ['pgm','ers','retention_e','memory_window']),
        'positive_capacitance':p['state']['capacitanceFcm2']>0,
        'pgm_voltage_shares_sum_one':abs(sum(p['state']['shares'].values())-1)<1e-10,
        'ers_voltage_shares_sum_one':abs(sum(e['state']['shares'].values())-1)<1e-10,
        'pgm_occupied_sum_V':abs(sum(p['occupied'])-p['responseV'])<1e-9,
        'pgm_nonnegative_occupied_V':min(p['occupied'],default=0)>=-1e-10,
        'pgm_capacity_bound_V':-1e-10<=p['responseV']<=p['cap']['electronV']+1e-8,
        'ers_positive_signed_sum_V':abs(sum(max(0,x) for x in e['signedOccupied'])-e['electronV'])<1e-9,
        'ers_negative_signed_sum_V':abs(sum(max(0,-x) for x in e['signedOccupied'])-e['holeV'])<1e-9,
        'ers_net_delta_identity_V':abs(e['electronV']-e['holeV']-e['deltaVthV'])<1e-9,
        'ers_electron_sheet_capacity_cm2':-1e-3<=d['electronSheetCm2']<=cap_e*(1+1e-10)+1e-3,
        'ers_hole_sheet_capacity_cm2':-1e-3<=d['holeSheetCm2']<=cap_h*(1+1e-10)+1e-3,
        'memory_window_rounding_identity_V':abs(m['memoryWindowV']-(m['fixedPgmDeltaVthV']-m['fixedErsDeltaVthV']))<=0.000100001,
        'retention_percent_bounds':0<=m['retention10yPct']<=m['retention10sPct']<=100,
        'retention_window_bounds_V':-1e-8<=r['mw10yV']<=r['mw10sV']<=p['responseV']+1e-8,
        'actual_program_trace_length':len(p['trace'])==p['steps']==m['programTransientSteps'],
        'actual_erase_trace_length':len(e['trace'])==e['steps']==m['eraseTransientSteps'],
        'unavailable_hole_retention_is_null':result['metrics']['retention_h'] is None,
    }
    for name in ['electron','hole']:
        c=d[name+'CentroidNm']
        checks[name+'_centroid_in_native_bin_extent']=c is None or min(b['zNm'] for b in rows)-1e-10<=c<=max(b['zNm'] for b in rows)+1e-10
    return {k:bool(v) for k,v in checks.items()}


def prediction_scores(actual,mean,std,scale,z=1.96):
    error=np.asarray(mean)-actual
    rank=spearmanr(actual,mean).statistic if np.ptp(actual)>0 and np.ptp(mean)>0 else None
    return dict(n=len(actual),mae=float(np.abs(error).mean()),rmse=float(np.sqrt(np.mean(error**2))),
        normalized_rmse=float(np.sqrt(np.mean(error**2))/scale),
        bias=float(error.mean()),spearman=None if rank is None or not np.isfinite(rank) else float(rank),
        ensemble_95_coverage=float(np.mean(np.abs(error)<=z*np.asarray(std))),
        mean_ensemble_std=float(np.mean(std)),
        interval_claim='Uncalibrated bootstrap ensemble spread; coverage is measured, not assumed')
