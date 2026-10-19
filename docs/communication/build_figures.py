"""Create figures only from archived project results; no new physics evaluations."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
from matplotlib.collections import LineCollection
from scipy.sparse import load_npz

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = HERE / 'assets'
ASSETS.mkdir(exist_ok=True)
font_manager.fontManager.addfont('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
plt.rcParams.update({'font.family':['Noto Sans CJK JP','DejaVu Sans'],'font.size':14,'axes.unicode_minus':False,
                     'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white'})
NAVY, TEAL, CORAL, GREY, PALE = '#142636','#148B85','#DC765E','#657785','#F4F7F7'
df = pd.read_csv(HERE/'sources/comparison.csv')
order=['flywire','rewired','mlp','coarse_refine','sobol','tpe']
names=['FlyWire','무작위 재배선','MLP','일반 coarse-refine','Sobol','TPE']
means=df.groupby('method').mean(numeric_only=True).loc[order]
means.to_csv(HERE/'sources/method_means.csv')

def save(fig,name):
    fig.savefig(ASSETS/f'{name}.png',dpi=180,bbox_inches='tight',pad_inches=.15)
    fig.savefig(ASSETS/f'{name}.svg',bbox_inches='tight',pad_inches=.15)
    plt.close(fig)

fig,axes=plt.subplots(1,2,figsize=(12,4.5))
for ax,col,title in zip(axes,['hypervolume','hypervolume_material_ready'],['전체 절충안의 품질','재료 제약을 충족한 절충안의 품질']):
    vals=means[col].to_numpy(); y=np.arange(6)
    ax.barh(y,vals,color=[TEAL,CORAL,GREY,GREY,GREY,NAVY],height=.62)
    ax.set_yticks(y,names);ax.invert_yaxis();ax.set_xlim(0,4.8)
    for yi,v in zip(y,vals):ax.text(v+.07,yi,f'{v:.3f}',va='center',fontsize=13)
    ax.set_title(title,pad=16,color=NAVY,fontsize=16); ax.set_xlabel('HV · 클수록 좋음')
    ax.grid(axis='x',alpha=.12);ax.set_axisbelow(True)
fig.tight_layout(w_pad=2)
save(fig,'comparison_hv')

fig,axes=plt.subplots(1,2,figsize=(12,4))
for ax,col,title,fmt in zip(axes,['target_count_material_ready','wall_elapsed_s'],['목표와 재료 제약을 함께 만족한 후보','실행 시간 · 이 CPU 실험의 관측값'],['.2f','.1f']):
    vals=means[col].to_numpy();y=np.arange(6)
    ax.barh(y,vals,color=[TEAL,CORAL,GREY,GREY,GREY,NAVY],height=.6)
    ax.set_yticks(y,names);ax.invert_yaxis();ax.set_xlim(0,max(vals)*1.25)
    for yi,v in zip(y,vals):ax.text(v+max(vals)*.02,yi,format(v,fmt),va='center',fontsize=13)
    ax.set_title(title,pad=16,color=NAVY,fontsize=15)
    ax.set_xlabel('개 / 실행' if col.startswith('target') else '초 / 실행')
    ax.grid(axis='x',alpha=.12);ax.set_axisbelow(True)
fig.tight_layout(w_pad=2);save(fig,'targets_time')

fig,ax=plt.subplots(figsize=(11.5,3))
mat=np.array([[df[(df.method==m)&(df.seed==seed)].target_count_material_ready.mean() for seed in [7,19,31]] for m in ['flywire','rewired']])
ax.imshow(mat,cmap='GnBu',vmin=0,vmax=45,aspect='auto')
ax.set_xticks([0,1,2],['탐색 seed 7','탐색 seed 19','탐색 seed 31'])
ax.set_yticks([0,1],['FlyWire','무작위 재배선'])
for i in range(2):
 for j in range(3):ax.text(j,i,f'{mat[i,j]:.1f}개',ha='center',va='center',fontsize=23,color='white' if mat[i,j]>20 else NAVY)
ax.tick_params(length=0,pad=12);save(fig,'seed_dependence')

graph_path=HERE/'sources/graph_11_adjacency.npz'
if not graph_path.exists():
 graph_path=ROOT/'runs/flywire_shortlist_20261015/graphs/graph_11/adjacency.npz'
if not graph_path.exists():
 graph_path=ROOT/'docs/physics_unique64/graphs/graph_11/adjacency.npz'
adj=load_npz(graph_path).toarray(); sym=(adj+adj.T)/2
deg=sym.sum(axis=1); inv=1/np.sqrt(np.maximum(deg,1e-12))
lap=np.eye(len(adj))-inv[:,None]*sym*inv[None,:]
_,vec=np.linalg.eigh(lap); xy=vec[:,1:3]
xy=(xy-xy.mean(0))/xy.std(0)
rows,cols=np.nonzero(adj); segments=np.stack([xy[cols],xy[rows]],axis=1)
fig,ax=plt.subplots(figsize=(7,6))
ax.add_collection(LineCollection(segments,colors=TEAL,linewidths=.32,alpha=.10))
ax.scatter(xy[:,0],xy[:,1],s=14+70*deg/deg.max(),c=deg,cmap='GnBu',edgecolors='white',linewidths=.25,zorder=3)
for k in np.argsort(adj[rows,cols])[-35:]:
    ax.add_patch(FancyArrowPatch(xy[cols[k]],xy[rows[k]],arrowstyle='-|>',mutation_scale=7,color=TEAL,alpha=.55,linewidth=.6))
ax.autoscale();ax.margins(.08);ax.axis('off');save(fig,'official_graph')

fig,ax=plt.subplots(figsize=(12,4.0));ax.set_xlim(0,12);ax.set_ylim(0,4);ax.axis('off')
boxes=[(.1,1.7,2.25,1.35,'1  후보 만들기','Sobol + 우수점 변이',GREY),(3.2,1.7,2.25,1.35,'2  다음 후보 선택','FlyWire 예측 모델',TEAL),(6.3,1.7,2.25,1.35,'3  물리값 계산','보존된 DTOX 엔진',NAVY),(9.4,1.7,2.25,1.35,'4  기록·검증','실제 계산값 + 제약',CORAL)]
for x,y,w,h,title,sub,c in boxes:
 ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.02,rounding_size=.12',fc=c,ec='none'))
 ax.text(x+w/2,y+.9,title,ha='center',va='center',color='white',fontsize=16)
 ax.text(x+w/2,y+.38,sub,ha='center',va='center',color='white',fontsize=12)
for a,b in [(2.4,3.15),(5.5,6.25),(8.6,9.35)]:ax.annotate('',(b,2.35),(a,2.35),arrowprops=dict(arrowstyle='->',color=GREY,lw=2))
ax.plot([10.5,10.5,4.3,4.3],[1.6,.8,.8,1.5],color=TEAL,lw=1.8)
ax.annotate('',(4.3,1.7),(4.3,1.2),arrowprops=dict(arrowstyle='->',color=TEAL,lw=1.8))
ax.text(7.2,.35,'평가 결과로 선택기를 다시 학습',ha='center',color=TEAL,fontsize=15)
save(fig,'workflow')

fig,(ax,ax2)=plt.subplots(1,2,figsize=(12,4),gridspec_kw={'width_ratios':[1.65,1]})
widths=[2,10,10,3]; labels=['DTOX','SiN trap','SiO₂ BOX','Al₂O₃ BOX'];colors=[CORAL,TEAL,'#9EC6CF',NAVY]
x=0
for w,label,c in zip(widths,labels,colors):
 ax.add_patch(Rectangle((x,.65),w,1.5,fc=c,ec='white',lw=2))
 ax.text(x+w/2,1.4,f'{w} nm',ha='center',va='center',color='white' if c!='#9EC6CF' else NAVY,fontsize=13 if w==2 else 16,rotation=90 if w==2 else 0)
 ax.text(x+w/2,2.4,label,ha='center',fontsize=11,color=NAVY)
 x+=w
for p in [4,6,8,10]:ax.scatter([p],[1.05],s=65,c='#FFF5CB',zorder=3)
ax.text(-.3,.22,'채널 →',ha='left',fontsize=13,color=GREY);ax.text(25,.22,'→ 게이트',ha='right',fontsize=13,color=GREY)
ax.set_xlim(-1,26);ax.set_ylim(-.15,3.1);ax.axis('off')
ax2.plot([0,2],[0,10],color=TEAL,lw=3);ax2.scatter([0,2],[0,10],color=TEAL,s=60)
ax2.set(xlim=(0,2),ylim=(0,12),xlabel='DTOX 위치 (nm): 채널 → trap',ylabel='N 농도 (at.%)',title='추가 피크가 없는 선형 N')
ax2.grid(alpha=.15);fig.tight_layout();save(fig,'stack_F01')

con=json.loads((ROOT/'docs/gate_stack_shortlist/conservative_operation.json').read_text())['results']
byid={r['id']:r for r in con};b=byid['B0']['metrics'];f=byid['F01']['metrics']
fig,axes=plt.subplots(1,2,figsize=(10,3.7))
for ax,key,title in zip(axes,['memory_window','retention_e'],['읽기 구분 폭 · memory window (V)','85°C·10년 전자 retention (%)']):
 vals=[b[key],f[key]]
 ax.bar(['기준 B0','후보 F01'],vals,color=[GREY,TEAL],width=.48)
 for i,v in enumerate(vals):ax.text(i,v+(.5 if key=='memory_window' else 2),f'{v:.4f}',ha='center',fontsize=17,color=NAVY)
 ax.set_title(title,fontsize=15,pad=14);ax.set_ylim(0,27 if key=='memory_window' else 105)
 ax.grid(axis='y',alpha=.12);ax.set_axisbelow(True)
fig.tight_layout(w_pad=2);save(fig,'candidate_gain')

fig,ax=plt.subplots(figsize=(12,3.3));ax.axis('off');ax.set_xlim(0,12);ax.set_ylim(0,3.3)
for i,(head,sub,c) in enumerate([('입력 변경','N 위치·trap 밀도 등',GREY),('계산기 중간값','장벽·전계·전압 분배',NAVY),('동작 성능','PGM·ERS·retention',TEAL)]):
 x=.2+4*i;ax.add_patch(FancyBboxPatch((x,.95),3.3,1.6,boxstyle='round,pad=.03',fc=PALE,ec=c,lw=1.5))
 ax.text(x+1.65,2.05,head,ha='center',color=c,fontsize=19)
 ax.text(x+1.65,1.4,sub,ha='center',color=NAVY,fontsize=14)
 if i<2:ax.annotate('',(x+3.9,1.75),(x+3.4,1.75),arrowprops=dict(arrowstyle='->',lw=2,color=GREY))
ax.text(6,.35,'현재 검증 범위: 기존 compact 계산기 내부',ha='center',color=CORAL,fontsize=16)
save(fig,'mechanism_scope')

best=json.loads((ROOT/'docs/physics_unique64/best_candidates.json').read_text())
a=next(r for r in best if r['method']=='flywire' and r['seed']==31 and r['graph_seed']==11)
b2=next(r for r in best if r['method']=='rewired' and r['seed']==31 and r['graph_seed']==11)
assert a['best_candidate']==b2['best_candidate'] and a['best_metrics']==b2['best_metrics']
assert byid['F01']['material_ready'] and all(r['convergence_pass'] for r in con)
assert len(df)==36 and set(df.budget_used)=={64}
audit={'source_commit':'d600b655b27c52986124fdb48f6b968144e5e9f2','comparison_rows':len(df),
       'same_best_design_flywire_rewired':True,'same_best_design_seed':31,'same_best_design_graph_seed':11,
       'graph_nodes':len(adj),'graph_edges':len(rows),'chart_data':'sources/comparison.csv',
       'new_physics_calls':0,'image_is_ai_generated_concept':True,
       'F01_window_gain_pct':100*(f['memory_window']/b['memory_window']-1),
       'F01_retention_delta_pp':f['retention_e']-b['retention_e']}
(HERE/'data_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(audit,ensure_ascii=False))
