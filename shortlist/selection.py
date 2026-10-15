"""Eligibility and transparent ranking; model predictions never become results."""
from __future__ import annotations
import numpy as np

METRICS=['pgm','ers','retention_e','memory_window']
INDEPENDENT=['pgm','ers','retention_e']
GEOMETRY=['dtox_nm','trap_nm','trap_e18','sio_box_nm','alo_box_nm','radius_nm']


def actual_flywire_proposal(record,initial_keys):
    return (record.get('source')=='flywire' and record.get('status')=='ok'
        and all(k in record.get('prediction_before_evaluation',{}) for k in METRICS)
        and record['physical_input_sha256'] not in initial_keys)


def ready(result):
    return bool(result['native']['metrics']['currentMaterialReady'])


def eligible(result,baseline,targets):
    return (ready(result) and all(np.isfinite(result['metrics'][k])
        and result['metrics'][k]>=targets[k] and result['metrics'][k]>=baseline[k] for k in METRICS))


def gains(metrics,baseline):
    return {k:100*(metrics[k]/baseline[k]-1) for k in METRICS}


def improvement_score(metrics,baseline):
    # Memory window is derived from PGM and ERS and is deliberately not counted.
    return float(np.mean([100*(metrics[k]/baseline[k]-1) for k in INDEPENDENT]))


def design_separation(space,candidate,other):
    bounds={v['name']:v['bounds'][1]-v['bounds'][0] for v in space.variables}
    geometry=max(abs(candidate[k]-other[k])/bounds[k] for k in GEOMETRY)
    # This is a selection distance on normalized depth, not a subtraction of
    # physical fields on different native coordinate grids.
    u=np.linspace(0,1,101)
    def profile(c):
        n=space.profile(c)['N']
        return np.interp(u,np.linspace(0,1,len(n)),n)
    concentration=float(np.sqrt(np.mean((profile(candidate)-profile(other))**2)))
    return geometry,concentration


def diverse_top(rows,space,count,geometry_threshold,profile_threshold):
    chosen=[]
    for row in sorted(rows,key=lambda r:(-r['improvement_score_pct'],r['physical_input_sha256'])):
        if all(any(x>=threshold for x,threshold in zip(design_separation(space,row['candidate'],r['candidate']),
            [geometry_threshold,profile_threshold])) for r in chosen):
            chosen.append(row)
        if len(chosen)==count:break
    return chosen


def nondominated(keys,metrics):
    p=np.array([[m[k] for k in INDEPENDENT] for m in metrics])
    return {key:bool(not np.any(np.all(p>=p[i],axis=1)&np.any(p>p[i],axis=1))) for i,key in enumerate(keys)}
