"""Compact evidence from raw preserved-engine output, not an inferred transport model."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

p=argparse.ArgumentParser();p.add_argument('--run',required=True);a=p.parse_args();root=Path(a.run)
f=pd.read_csv(root/'comparison.csv');out=root/'interpretation'
mech=pd.read_csv(out/'physical_mechanism_map.csv');counter=pd.read_csv(out/'counterexamples.csv')
summary=f.groupby('method').agg(hv_mean=('hypervolume','mean'),hv_sd=('hypervolume','std'),
 ready_hv_mean=('hypervolume_material_ready','mean'),targets_mean=('target_count','mean'),
 ready_targets_mean=('target_count_material_ready','mean'),ready_mean=('material_ready_count','mean'),seconds_mean=('wall_elapsed_s','mean'))
summary.to_csv(root/'physical_comparison.csv')
# Keep actual intermediate definitions visible; max_abs_delta is a magnitude,
# not the sign of an electric-field or barrier shift.
valid=mech[mech.get('max_abs_delta',pd.Series(index=mech.index,dtype=float)).notna()].copy()
if len(valid):
    matrix=valid.pivot_table(index=['phase','variable'],columns='intermediate',values='max_abs_delta',aggfunc='mean')
    # Each column has its native units; normalize only for color visibility.
    color=matrix / matrix.max(axis=0).replace(0,1)
    fig,ax=plt.subplots(figsize=(max(10,len(matrix.columns)*1.25),max(5,len(matrix)*.4)))
    cmap=plt.get_cmap('YlGnBu').copy();cmap.set_bad('#bbbbbb')
    im=ax.imshow(np.ma.masked_invalid(color.to_numpy()),aspect='auto',cmap=cmap,vmin=0,vmax=1)
    ax.set_yticks(range(len(matrix)),[f'{i[0]} / {i[1]}' for i in matrix.index]);ax.set_xticks(range(len(matrix.columns)),matrix.columns,rotation=40,ha='right')
    ax.set_title('Preserved compact-engine intervention map\nMean absolute intermediate change; mixed native units; gray = unavailable / incomparable')
    fig.colorbar(im,ax=ax,label='Relative to max in each column');fig.tight_layout();fig.savefig(out/'physical_intervention_map.png',dpi=160);plt.close(fig)
# Find a fully recorded N-peak move with unchanged geometry, then show exactly
# the native nominal field/CBO profiles before and after; do not reconstruct.
examples=[]
for adir in sorted((root/'arms').glob('graph_*/seed_*/flywire')):
    s=json.loads((adir/'summary.json').read_text());best=json.loads((adir/'evaluations'/f"{s['best_index']:06d}.json").read_text())
    for path in sorted((out/'oracle_evaluations').glob('*.json')):
        other=json.loads(path.read_text());diff=[k for k,v in best['candidate'].items() if other['candidate'][k]!=v]
        if diff==['n_peak_pos']:
            examples.append(dict(arm=str(adir.relative_to(root)),before=best['candidate'],after=other['candidate'],
                metrics_before=best['metrics'],metrics_after=other['metrics'],
                metric_delta={k:other['metrics'][k]-best['metrics'][k] for k in best['metrics'] if best['metrics'][k] is not None},
                evidence='OUTPUT_CHANGE_VERIFIED_IN_PRESERVED_COMPACT_ENGINE' if any(abs(other['metrics'][k]-best['metrics'][k])>1e-4 for k in best['metrics'] if best['metrics'][k] is not None) else 'ORACLE_NULL_EFFECT_AT_REPORTED_PRECISION',independent_TCAD_measurement='NOT_PERFORMED'))
            if len(examples)==1:
                b=best['native']['profile_bins'];c=other['native']['profile_bins'];b=[r for r in b if r['kind']=='dtox'];c=[r for r in c if r['kind']=='dtox']
                fig,axes=plt.subplots(1,3,figsize=(12,4))
                for ax,field,label in zip(axes,['compositionPercent','cboEV','pgmFieldMVcm'],['N (at.%)','Untilted CBO (eV)','Native nominal PGM field (MV/cm)']):
                    ax.plot([r['zNm'] for r in b],[r[field] for r in b],label='before');ax.plot([r['zNm'] for r in c],[r[field] for r in c],label='peak moved');ax.set_xlabel('Channel-side position (nm)');ax.set_ylabel(label)
                axes[0].legend();fig.suptitle('N peak intervention: original engine outputs, no independent TCAD validation');fig.tight_layout();fig.savefig(out/'n_peak_mechanism_example.png',dpi=160);plt.close(fig)
(root/'n_peak_interventions.json').write_text(json.dumps(examples,indent=2)+'\n')
print(summary.to_string());print('Native intermediate comparisons:',len(valid),'N peak examples:',len(examples))
