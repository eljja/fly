"""All evaluated candidates: final-model attribution and falsifiable path deletion.
No new oracle calls. Physical interventions are the separately budgeted `explain` run.
"""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from scipy import sparse
from flyflash.explain import integrated_gradients, intervention, interactions, graph_explanation
from flyflash.models import Ensemble
from flyflash.oracle import Oracle
from flyflash.search import successful, read_records
from flyflash.util import read_json,write_json,digest

p=argparse.ArgumentParser()
p.add_argument('--run',required=True)
p.add_argument('--ig-steps',type=int,default=32)
p.add_argument('--paths',action='store_true',help='Also save node/edge activations and actual deletion experiments for every graph-model candidate')
a=p.parse_args()
root=Path(a.run); config=read_json(root/'config.json'); manifest=read_json(root/'manifest.json')
oracle=Oracle(config['oracle'])
if manifest['oracle']!=oracle.identity:raise RuntimeError('Original oracle changed')
if manifest['experiment_code_sha256']!={p.name:digest(p) for p in sorted((Path(__file__).resolve().parents[1]/'flyflash').glob('*.py'))}:raise RuntimeError('Experiment source changed')
out=root/'candidate_explanations';out.mkdir(exist_ok=True)
settings=dict(ig_steps=a.ig_steps,paths=a.paths,script_sha256=digest(__file__),evidence='MODEL_ASSOCIATION_ONLY',
  limitation='Final model has trained on these candidates; explanations are not held-out validation',
  physical_interventions=str(root/'interpretation'),additional_oracle_calls=0)
if (out/'settings.json').exists() and read_json(out/'settings.json')!=settings:raise RuntimeError('Explanation configuration changed')
write_json(out/'settings.json',settings)
base=read_json(root/'interpretation/baseline_and_probe.json')['baseline_normalized'];baseline=np.array(base)
count=0
for arm in sorted((root/'arms').glob('graph_*/seed_*/*')):
    method=arm.name
    if method not in ['flywire','rewired','mlp']:continue
    seed=int(arm.parent.name.split('_')[1]);gs=int(arm.parent.parent.name.split('_')[1])
    gd=root/'graphs'/f"{'rewired' if method=='rewired' else 'graph'}_{gs}"
    matrix=sparse.load_npz(gd/'adjacency.npz');ids=read_json(gd/'provenance.json')['neuron_ids']
    info=read_json(arm/'final_model/model.json')
    model=Ensemble(len(oracle.space.names),len(oracle.metric_names),matrix,config['model'],info['seed'],method=='mlp').load(arm/'final_model')
    for r in successful(read_records(arm)):
        dest=out/arm.relative_to(root/'arms')/f"candidate_{r['index']:06d}"
        if (dest/'explanations.json').exists():count+=1;continue
        x=oracle.space.encode(r['candidate']);blocks={}
        for k,phase in enumerate(oracle.metric_names):
            ig,res=integrated_gradients(model,x,baseline,k,a.ig_steps);top=np.argsort(abs(ig))[-3:][::-1]
            paths=[]
            if a.paths and method!='mlp':
                paths=graph_explanation(model,oracle,r['candidate'],baseline,k,ids,dest/phase,
                    oracle.schema['metrics'][phase]['scale']*config.get('ablation_tolerance',.0001),seed+gs+k+r['index'])
            blocks[phase]=dict(IG=dict(zip(oracle.space.names,ig)),IG_residual=res,
                variable_changes=intervention(model,oracle,r['candidate'],k,top,.05),
                interactions=interactions(model,oracle,r['candidate'],k,top,.05),
                tested_paths=len(paths),important_paths=sum(p['important_in_model'] for p in paths))
        for phase,spec in oracle.schema['metrics'].items():
            if phase not in oracle.metric_names:blocks[phase]=dict(available=False,reason=spec.get('reason'))
        write_json(dest/'explanations.json',dict(method=method,seed=seed,graph_seed=gs,index=r['index'],
            candidate_sha256=r['candidate_sha256'],candidate=r['candidate'],actual_metrics=r['metrics'],
            claim_level='MODEL_ASSOCIATION_ONLY',phases=blocks))
        count+=1
    print(f'Candidate explanations: {method} seed={seed} graph={gs}; cumulative {count}',flush=True)
rows=[]
for f in out.glob('graph_*/seed_*/*/candidate_*/explanations.json'):
    r=read_json(f)
    for phase,block in r['phases'].items():
        for name,value in block.get('IG',{}).items():
            rows.append({**{k:r[k] for k in ['method','seed','graph_seed','index','candidate_sha256']},'phase':phase,
                'variable':name,'input_value':r['candidate'][name],'IG':value,'actual_metric':r['actual_metrics'][phase],
                'completeness_residual':block['IG_residual'],'claim_level':'MODEL_ASSOCIATION_ONLY'})
pd.DataFrame(rows).to_csv(out/'all_candidate_attribution.csv',index=False)
write_json(out/'status.json',dict(complete=True,candidates=count,rows=len(rows),oracle_calls=0,
    unsupported_phases=[k for k in oracle.schema['metrics'] if k not in oracle.metric_names]))
