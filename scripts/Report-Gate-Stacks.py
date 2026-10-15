"""Export exact designs, qualified improvement tables, geometry controls and archive."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from flyflash.oracle import Oracle
from flyflash.util import read_json,write_json,digest,fingerprint
from validation.protocol import load_compressed
from shortlist.selection import improvement_score


def main():
    p=argparse.ArgumentParser();p.add_argument('--config',default='configs/gate_stack_shortlist.json');a=p.parse_args()
    settings=read_json(a.config);out=Path(settings['output']);run=Path(settings['run']);cfg=read_json(run/'config.json')
    chosen=read_json(out/'candidates.json');baseline=read_json(out/'baseline.json');audit=read_json(out/'audit.json')
    oracle=Oracle(cfg['oracle']);cache=run/'shortlist_verification';archive_files={};controls=[]
    try:
        def cached(c,steps=48,patch=None):
            key=oracle.input_key(c);context=fingerprint(dict(physical_input_sha256=key,steps=steps,project_patch=patch or {}))
            path=cache/(context+'.json.gz');r=load_compressed(path);archive_files['native/'+path.name]=path
            return r
        b=baseline['metrics_by_steps']['48'];basec=baseline['candidate'];cached(basec,24);cached(basec)
        for row in chosen:
            c=row['candidate'];r=cached(c);cached(c,24)
            strict=cached(c,patch={'breakdownStrengthFactor':settings['strict_strength_factor']})
            fixed=cached(dict(c,radius_nm=float(settings['matched_radius_nm'])))
            ref=cached(dict(basec,radius_nm=c['radius_nm']))
            for phase in ['pgm','ers']:
                for layer in r['native']['metrics']['breakdownChecks'][phase]['rows']:
                    controls.append(dict(id=row['id'],kind='selected_factor_1_2',phase=phase,layer=layer['key'],
                        field_MV_cm=layer['fieldMVcm'],allowed_MV_cm=layer['limitMVcm'],utilization_pct=layer['utilizationPct'],passed=not layer['failed']))
            row['geometry_controls']=dict(candidate_at_R55=fixed['metrics'],candidate_at_R55_material_ready=fixed['native']['metrics']['currentMaterialReady'],
                reference_at_candidate_R=ref['metrics'],reference_at_candidate_R_material_ready=ref['native']['metrics']['currentMaterialReady'])
            row['score_24_step_pct']=improvement_score(row['values']['24'],baseline['metrics_by_steps']['24'])
            row['score_resolution_change_pct']=abs(row['improvement_score_pct']-row['score_24_step_pct'])
        pd.DataFrame(controls).to_csv(out/'fields_and_limits.csv',index=False)
        pd.DataFrame([dict(id=r['id'],radius_nm=r['candidate']['radius_nm'],
            candidate_R55_material_ready=r['geometry_controls']['candidate_at_R55_material_ready'],
            **{'candidate_R55_'+k:r['geometry_controls']['candidate_at_R55'][k] for k in oracle.metric_names},
            **{'reference_same_R_'+k:r['geometry_controls']['reference_at_candidate_R'][k] for k in oracle.metric_names}) for r in chosen]).to_csv(out/'geometry_controls.csv',index=False)
        registry=[]
        for r in read_json(out/'all_flywire_proposals.json'):
            record=r['record'];registry.append(dict(physical_input_sha256=r['physical_input_sha256'],candidate=record['candidate'],
                metrics_12step=record['metrics'],material_ready_12step=record['native']['metrics']['currentMaterialReady'],
                sources=r['sources'],violations=record['violations']))
        write_json(out/'proposal_registry.json',registry)
        write_json(out/'selected_controls.json',chosen)
        shutil.copy2(run/'config.json',out/'search_config.json');shutil.copy2(run/'manifest.json',out/'search_manifest.json')
        # Small durable evidence bundle: actual native outputs, all input records,
        # official graph provenance and final models. The 852 MB source is excluded.
        for r in chosen:
            for source in r['sources']:
                arm=run/source['arm'];path=arm/'evaluations'/f"{source['index']:06d}.json"
                # Already verified 12-step records are stored compressed in the
                # archive; zip compresses their otherwise large JSON natively.
                archive_files[str(path.relative_to(run))]=path
        for path in (run/'arms').glob('graph_*/seed_*/flywire/final_model/*'):
            archive_files[str(path.relative_to(run))]=path
        for path in (run/'graphs').glob('graph_*/*'):
            if path.name in ['adjacency.npz','provenance.json']:archive_files[str(path.relative_to(run))]=path
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from matplotlib.patches import Rectangle
        best=chosen[0];fig,ax=plt.subplots(figsize=(12,3.3),layout='constrained')
        positions=np.cumsum([0,best['candidate']['dtox_nm'],best['candidate']['trap_nm'],best['candidate']['sio_box_nm'],best['candidate']['alo_box_nm']])
        labels=['DTOX\nN: 0 -> 10 at.%','SiN trap\nNt: 6e19 cm^-3','SiO2 BOX','Al2O3 BOX'];colors=['#d9effc','#f1b87a','#bfd7ee','#cbbbea']
        for i,(left,right) in enumerate(zip(positions[:-1],positions[1:])):
            ax.add_patch(Rectangle((left,0),right-left,1,color=colors[i],ec='black'))
            ax.annotate(labels[i],xy=((left+right)/2,.5),xytext=((left+right)/2,1.35 if i in [0,3] else .5),
                ha='center',va='center',fontsize=10,arrowprops={'arrowstyle':'-'} if i in [0,3] else None)
            ax.text((left+right)/2,-.15,f'{right-left:g} nm',ha='center')
        ax.text(-1,.5,'Si\nchannel',ha='right',va='center');ax.text(26,.5,'Gate',ha='left',va='center')
        ax.set_xlim(-4,28);ax.set_ylim(-.4,1.8);ax.set_xticks(positions);ax.set_xlabel('Distance from channel/DTOX interface (nm)')
        ax.set_yticks([]);ax.set_title('F01 geometry: cylindrical channel-side radius R = 500 nm; geometry only')
        for side in ['top','left','right']:ax.spines[side].set_visible(False)
        fig.savefig(out/'F01_stack.png',dpi=170);plt.close(fig)
        fig,ax=plt.subplots(figsize=(9,4.5),layout='constrained')
        x=[r['relative_gains_pct']['memory_window'] for r in chosen];y=[r['retention_delta_pp'] for r in chosen]
        ax.scatter(x,y,s=65,c='#2369a4')
        for r,xx,yy in zip(chosen,x,y):ax.annotate(r['id'],(xx,yy),xytext=(4,5),textcoords='offset points',fontsize=9)
        ax.set_xlabel('Memory-window gain vs R55 reference (%)');ax.set_ylabel('Electron retention gain (percentage points)')
        ax.set_title('Native 48-step results; development EBD factor = 1.2');fig.savefig(out/'improvements.png',dpi=170);plt.close(fig)
        report=f'''# 초파리 선택기가 제안한 gate stack 후보 10개

**초파리가 제안한 것은 `얇은 graded DTOX + 두껍고 trap 밀도가 높은 SiN + 두꺼운 SiO₂ BOX + 얇은 Al₂O₃ BOX` 설계군입니다.** 상위 10개 모두 N 추가 피크 계수가 0이므로, 복잡한 N 피크가 아니라 **channel에서 trap 방향으로 증가하는 선형 N 프로파일**입니다.

이 표는 `flywire_shortlist_20261015`에서 실제 초파리 acquisition이 고른 서로 다른 입력만 추렸습니다. 원본 `physics_unique64`의 전체 평가 원자료는 이전 로컬 환경 초기화로 사용할 수 없어, GitHub의 동일 원본 코드/공식 부분 그래프를 복구하고 **새 NumPy CPU 탐색**을 실행했습니다. 과거 PyTorch 실험의 정확한 재현이나 대조군 대비 성능 개선으로 주장하지 않습니다. 기존 실험과 수식은 바꾸지 않았습니다.

후보군은 Sobol·우수점 주변 변이·N 프로파일 변이로 생성했고, 초파리 배선 신경망은 그중 다음 물리 평가 대상을 선택했습니다. 초파리의 원래 생물학적 기능이나 독자적인 물리 법칙을 gate stack에 대응시킨 것이 아닙니다.

## 비교 조건과 선별 기준

- Si channel → DTOX(SiO₂/SiON) → SiN trap → SiO₂ BOX → Al₂O₃ BOX → gate. 두께는 nm, R은 channel/DTOX 계면 반경입니다. R=500 nm이면 채널 지름이 1 µm이므로 좁은 최신 3D NAND 셀과 같은 면적/스케일 조건이 아닙니다.
- PGM +21 V/10 µs, ERS −20 V/100 µs, retention 85°C/10년. 모든 표는 원본 엔진의 **48단계** 결과입니다. 독립 정공 retention은 미제공입니다.
- 공식 FlyWire v783에서 보존한 256-node 그래프 seed11/29, 검색 seed7/19/31. 그래프 존재·방향·가중치는 고정하고 NumPy CPU로 입력/출력 투영을 학습했습니다.
- 각 실행 64회: 총 {audit['search_logical_budget']}회 논리 예산, {audit['search_actual_calls']}회 새 탐색 API 호출입니다. 공통 초기점 사본 {audit['excluded_shared_initial_copies']}개를 제외한 실제 FlyWire 제안 {audit['actual_flywire_proposal_records']}개에서 물리 입력 중복을 제거해 {audit['unique_actual_proposals']}개를 얻었습니다. 공통 초기점·수동 변이·대조군 설계로 숫자를 채우지 않았습니다.
- 12단계에서 기준보다 모든 지표가 같거나 좋고 PGM≥4 V/ERS≥2 V/retention≥85%/window≥6 V 및 원본 EBD×1.2를 만족한 {audit['eligible_at_12_steps']}개를 24/48단계로 다시 평가했습니다. 48단계에서도 {audit['eligible_at_48_steps']}개가 조건을 유지했습니다.
- **개선 점수 = [PGM 상대 증가율 + ERS 상대 증가율 + 전자 retention 상대 증가율] / 3.** Memory window는 PGM/ERS에서 파생되므로 순위에 중복 가산하지 않았습니다. 이 사용자 지정 순위는 기존 HV나 원본 score를 바꾸지 않습니다.
- 개선 점수 내림차순으로 보되, 두 후보가 6개 치수/밀도의 정규화 최대 차이 0.02 이상 또는 실제 N 프로파일 RMS 차이 0.5 at.% 이상일 때 별개 변형으로 채택했습니다. N 높이 0에서 위치/폭/비대칭도만 바뀐 입력은 새 설계로 세지 않습니다.
- 아래 반올림 표의 정확한 입력은 `designs/Fxx.json`, 기계용 표는 `candidates.csv`, 1 Å 농도 배열은 `N_profiles_1A.csv`입니다. 순위는 관측된 48-step 점수 순서이며, 가까운 후보의 확정적인 우열을 뜻하지 않습니다.

## 기준 설계 B0

`DTOX 4 / SiN trap 6.5 / SiO₂ BOX 6.5 / Al₂O₃ BOX 5 nm`, R55 nm, electron trap 밀도 30×10¹⁸ cm⁻³, DTOX N=0 at.%입니다. 이 기준은 **retention 목표와 EBD×1.2를 이미 만족하는 설계가 아닙니다.** 더 좋은 기성 소자나 상용 NAND를 이겼다는 비교가 아닙니다.

| 조건 | PGM ΔVth | ERS −ΔVth | 전자 retention | memory window |
|---|---:|---:|---:|---:|
| B0, 48단계 | {b['pgm']:.4f} V | {b['ers']:.4f} V | {b['retention_e']:.4f}% | {b['memory_window']:.4f} V |

PGM/ERS는 고정 펄스에서의 threshold shift입니다. 백분율 증가를 속도 증가·소비전력 감소로 해석하지 않습니다. Retention 증가는 아래에서 **퍼센트포인트(pp)**로 분리합니다. Memory window는 `memoryWindowV`이며 `mw0V`로 대체하지 않았습니다.

## 실제 gate stack 설계

층 순서: **DTOX / SiN trap / SiO₂ BOX / Al₂O₃ BOX**. Nt의 단위는 ×10¹⁸ cm⁻³입니다. 모든 DTOX는 2 nm, N 피크 높이는 0이며 N(z)는 두 경계 사이 선형입니다.

| ID | 층별 두께 nm | Nt | R nm | DTOX N: channel→trap at.% | 개선 점수 % |
|---|---|---:|---:|---|---:|
'''
        for r in chosen:
            c=r['candidate'];report+=f"| {r['id']} | {c['dtox_nm']:g} / {c['trap_nm']:g} / {c['sio_box_nm']:g} / {c['alo_box_nm']:g} | {c['trap_e18']:.3f} | {c['radius_nm']:.3f} | {c['n_left']:.3f}→{c['n_right']:.3f} | {r['improvement_score_pct']:.2f} |\n"
        report+='''
기타 고정값은 기존 엔진 그대로입니다. trap 전자 깊이 0.8 eV, 정공 밀도 15×10¹⁸ cm⁻³·깊이 0.7 eV이며 실제 k/장벽/trap anchors와 전체 native stack/project는 각 설계 JSON에 포함했습니다. gate 재료·전극 work function·채널 도핑 등 원본이 별도 제공하지 않은 제조 사양은 임의로 추가하지 않았습니다.

![F01 gate stack 구조](F01_stack.png)

## 실제 계산값과 기준 대비 개선

| ID | PGM V | ΔPGM % | ERS V | ΔERS % | retention % | Δretention pp | window V | Δwindow % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
'''
        for r in chosen:
            m=r['metrics'];g=r['relative_gains_pct'];report+=f"| {r['id']} | {m['pgm']:.4f} | +{g['pgm']:.1f} | {m['ers']:.4f} | +{g['ers']:.1f} | {m['retention_e']:.4f} | +{r['retention_delta_pp']:.4f} | {m['memory_window']:.4f} | +{g['memory_window']:.1f} |\n"
        report+='''
![기준 대비 memory window와 retention 변화](improvements.png)

## 재료·수치·반경 검사: 제작 확정 후보가 아닌 이유

**10개 모두 원본의 재료 강도 계수 1.2에서는 제약을 만족했지만, 계수 1.0에서는 0/10개가 통과했습니다.** 1.2는 원본 개발 조건이며 실측으로 확보된 공정 마진이 아닙니다. 아래 worst utilization은 계수1.2의 허용 전계 대비 실제 명목 전계 비율입니다. `fields_and_limits.csv`에 PGM/ERS·모든 층을 따로 저장했습니다.

또한 **24→48단계 PGM 변화가 0.05 V를 넘어, 엄격한 전체 수렴 기준은 0/10개가 통과했습니다.** 다른 세 지표는 기준을 만족했고 목표/EBD×1.2 판정은 유지했습니다. 48단계가 원본 API 상한이므로 근접 순위를 정밀하게 확정하거나 10개를 수치적으로 완전히 수렴한 설계라고 보고하지 않습니다.

| ID | worst EBD×1.2 사용률 % | EBD×1.0 충족 | PGM 24→48 차이 V | 같은 설계 R55의 EBD×1.2 충족 | 원래 제안 출처 graph/seed/index |
|---|---:|---|---:|---|---|
'''
        for r in chosen:
            source=', '.join(f"{s['graph_seed']}/{s['seed']}/{s['index']}" for s in r['sources'])
            report+=f"| {r['id']} | {r['worst_EBD_utilization_pct']:.2f} | {'예' if r['strict_EBD_factor_1_ready'] else '아니오'} | {r['delta_24_to_48']['pgm']:.4f} | {'예' if r['geometry_controls']['candidate_at_R55_material_ready'] else '아니오'} | {source} |\n"
        report+='''
모든 상위 후보가 검색 seed31에서 나왔습니다. 부분 그래프 두 개의 결과를 서로 다른 학습 seed의 재현성으로 세지 않습니다. 한 설계군 안의 변형 10개이며 독립된 10가지 발명/물리 메커니즘을 뜻하지 않습니다.

### 반경을 고정한 대조

반경/총 유전체 두께/EOT를 고정한 비교가 아닙니다. 따라서 원래 기준 R55와의 개선율만으로 공정 효율을 판단하면 안 됩니다. 같은 R의 기준 stack 및 제안 stack을 R55로 바꾼 결과를 추가 계산했습니다. 반경·층·프로파일 효과가 상호작용하므로 가산 분해하지 않습니다.

| ID | 제안 R nm | R55로 바꾼 제안 PGM V | R55로 바꾼 제안 window V | 같은 R의 기준 B0 PGM V | 같은 R의 기준 B0 window V |
|---|---:|---:|---:|---:|---:|
'''
        for r in chosen:
            g=r['geometry_controls'];fixed=g['candidate_at_R55'];ref=g['reference_at_candidate_R']
            report+=f"| {r['id']} | {r['candidate']['radius_nm']:.3f} | {fixed['pgm']:.4f} | {fixed['memory_window']:.4f} | {ref['pgm']:.4f} | {ref['memory_window']:.4f} |\n"
        report+='''
R55에서 PGM/window가 더 커질 수 있어도 EBD 제약을 함께 확인해야 합니다. 이 결과를 보고 큰 반경 자체가 모든 성능을 높였다고 설명하면 안 됩니다. `geometry_controls.csv`, `selected_controls.json`에 별도 제약/지표를 보존했습니다.

## 해석과 독립 검증의 경계

현재 관측된 선택 방향은 DTOX를 얇게, trap 두께/전자 trap 밀도를 높게, SiO₂ BOX를 두껍게 하고 N 추가 피크를 없애는 쪽입니다. SiO₂ BOX·N 농도·곡률·저장 전하가 장벽/전압 분배와 상호작용합니다. 이것은 **기존 compact 계산기 안에서 확인한 후보 선택 결과**이며 초파리 뉴런이 새로운 물리 법칙을 발견했다는 뜻이 아닙니다.

원본 비교에서는 초파리의 일반적인 대조군 우위를 입증하지 못했습니다. 이번 후보 추리기는 대조군을 다시 돌리지 않았으므로 그 결론을 바꾸지 않습니다. 독립 TCAD·실측·논문 수치와의 정량 대조는 완료하지 않았습니다. FN/DT/PF/TAT 전체 분해와 독립 정공 retention도 제공되지 않습니다. gate 재료·채널 도핑·제조 공정·capture 파라미터 보정 등이 더 필요합니다.

## 재계산과 출처

```powershell
# clone 후 기존 requirements-cpu.txt 설치, Node.js >=22.13 필요
python scripts/Replay-Gate-Stacks.py
# 새 탐색을 실행할 때는 저장된 공식 부분 그래프를 먼저 복사
New-Item -ItemType Directory -Force runs/flywire_shortlist_20261015/graphs
Copy-Item -Recurse -Force docs/physics_unique64/graphs/* runs/flywire_shortlist_20261015/graphs/
python -m flyflash run --config configs/flywire_shortlist.json
python scripts/Shortlist-Gate-Stacks.py
python scripts/Report-Gate-Stacks.py
```

실험이 이미 있으면 탐색 명령에 `--resume`을 붙입니다. 선정 검증도 같은 명령으로 원자적 cache를 재사용하며, source/config가 바뀌면 기존 결과에 이어 붙이지 않습니다. `Replay-Gate-Stacks.py`는 학습·공식 feather 다운로드 없이 10개 정확한 입력만 재검산합니다.

- `designs/F01.json`~`F10.json`: 모든 설계 변수, N 배열, 전체 native stack/project, 실제 제안 출처.
- `proposal_registry.json` 및 `all_flywire_proposals_12step.csv`: 중복 제거된 실제 제안 280개의 입력/평가/출처.
- `eligible_pool_48step.csv`: 48단계로 검증한 전체 eligible pool의 지표.
- `search_manifest.json`, `selection_manifest.json`, `audit.json`: config/seed/그래프·엔진 해시/예산·제약·수렴.
- `evidence.zip`: 선정 후보의 원본 native 출력, 기준·반경·재료 대조 출력, 6개 최종 모델, 공식 그래프 checkpoint/provenance, 위 재현 입력. 대용량 원본 feather는 포함하지 않습니다.

공식 데이터 출처: FlyWire Consortium, *FlyWire Whole-brain Connectome Connectivity Data*, Zenodo DOI [10.5281/zenodo.10676866](https://doi.org/10.5281/zenodo.10676866), v783, CC BY 4.0. 원본 connections 파일 SHA-256과 선택 뉴런 ID·전처리 규칙은 그래프 provenance에 보존했습니다. `flywire_synapses_783.feather`는 다운로드하지 않았습니다. 새 source는 GitHub commit `817373ea31f918d71b92c2ae0a64f649e85436bd`에서 원본 파일 blob SHA를 확인해 복구했습니다.
'''
        conservative=read_json(out/'conservative_operation.json');conservative_audit=read_json(out/'conservative_audit.json')
        conservative_results={r['id']:r for r in conservative['results']}
        cb=conservative_results['B0']['metrics']
        conservative_section=f'''## 공통 저전압 운전조건: +19/−19 V, 재료 강도 계수 1.0

위 +21/−20 V 조건에서 확인한 재료/수렴 한계를 점검하기 위해, 이미 선정된 동일 10개 설계에 **공통으로 PGM +19 V/10 µs, ERS −19 V/100 µs, EBD factor=1.0**을 적용했습니다. 원본 입력 파라미터만 바꿨고 수식이나 N 프로파일·설계 순서는 바꾸지 않았습니다. 다른 운전조건의 결과이므로 위 표의 개선율과 섞어 계산하지 않습니다.

이 조건에서는 **10/10개가 원본의 nominal EBD×1.0과 목표 조건, 사전 24→48단계 수렴 기준을 모두 통과했습니다.** PGM 변화는 0.0353~0.0403 V였습니다. 이는 원본 모델의 24/48 비교 통과이며 더 높은 해상도·독립 TCAD·실측에서의 확정을 뜻하지 않습니다.

명목 EBD 사용률은 94.86~97.11%여서 계산상 전계 마진도 약 2.9~5.1%입니다. 공정 변동을 포함한 신뢰성·수율이나 trap 밀도의 제조 가능성은 검증하지 않았습니다.

동일 +19/−19 V의 기준 B0는 PGM {cb['pgm']:.4f} V, ERS {cb['ers']:.4f} V, retention {cb['retention_e']:.4f}%, window {cb['memory_window']:.4f} V입니다. 이 기준 B0는 이 조건에서도 retention/EBD 목표를 만족하지 않습니다. 아래 개선율은 이 **같은 운전조건의 B0** 대비입니다.

| ID | PGM V | ERS V | retention % | window V | Δwindow % | EBD×1.0 최대 사용률 % | 24→48 수렴 |
|---|---:|---:|---:|---:|---:|---:|---|
'''
        for r in chosen:
            v=conservative_results[r['id']];m=v['metrics']
            conservative_section+=f"| {r['id']} | {m['pgm']:.4f} | {m['ers']:.4f} | {m['retention_e']:.4f} | {m['memory_window']:.4f} | +{v['relative_gains_pct']['memory_window']:.1f} | {v['worst_EBD_utilization_pct']:.2f} | {'통과' if v['convergence_pass'] else '미달'} |\n"
        conservative_section+='''
실제 전압은 원래 조건보다 낮지만, 두께·C·반경이 다르므로 소비전력/에너지 감소율을 가정해 계산하지 않았습니다. 상세 비교와 모든 native 지표는 `conservative_operation.csv`/JSON, 원본 입력은 `conservative_manifest.json`에 있습니다. 모든 지표를 같은 낮은 펄스 기준에 대해 비교했고 실제 공정 수율·독립 물리 정답은 검증하지 않았습니다.

'''
        report=report.replace('## 해석과 독립 검증의 경계',conservative_section+'## 해석과 독립 검증의 경계')
        report=report.replace('python scripts/Replay-Gate-Stacks.py\n','python scripts/Replay-Gate-Stacks.py\npython scripts/Replay-Gate-Stacks.py --conservative\n')
        report=report.replace('python scripts/Report-Gate-Stacks.py\n','python scripts/Verify-Conservative-Pulses.py\npython scripts/Report-Gate-Stacks.py\n')
        report=report.replace('`evidence.zip`','`evidence.tar.xz`')
        (out/'README.md').write_text(report,encoding='utf-8')
        # Main README presents exact designs immediately, with the independent
        # low-bias operating check clearly separated from the original ranking.
        section=f'''<!-- gate-stack-shortlist:start -->
## 초파리가 실제로 제안한 gate stack 10개

**제안 방향은 DTOX 2 nm + 두껍고 trap 밀도가 높은 SiN + 두꺼운 SiO₂ BOX + 얇은 Al₂O₃ BOX입니다.** 10개 모두 DTOX N 피크 높이는 0이며, N은 channel→trap 방향의 선형 프로파일입니다. 공식 그래프 두 개/검색 seed 세 개로 새 NumPy CPU 탐색을 실행하고 실제 초파리 제안 280개에서 중복·공통 초기점을 제외해 추렸습니다. 상세한 [설계·개선·제약·출처](docs/gate_stack_shortlist/README.md), [CSV](docs/gate_stack_shortlist/candidates.csv), [정확한 입력 JSON](docs/gate_stack_shortlist/replay_inputs.json)을 제공합니다.

후보군은 Sobol·기존 우수점 변이·N 프로파일 변이로 만들었고 초파리 배선 신경망이 그중 다음 평가 대상을 선택했습니다. 층 순서는 **DTOX / SiN trap / SiO₂ BOX / Al₂O₃ BOX**, 두께와 반경 R은 nm입니다. Nt 단위는 ×10¹⁸ cm⁻³, N은 at.%입니다. 순위는 원래 +21/−20 V 조건에서 PGM·ERS·전자 retention의 평균 상대 개선율로 정했고, 파생 memory window를 중복 가산하지 않았습니다. 같은 설계군의 변형 10개이며 모두 seed31에서 나와 독립 seed 재현성이 입증된 결과가 아닙니다.

아래 성능은 추가 검사한 **PGM +19 V/10 µs, ERS −19 V/100 µs, 85°C/10년, 원본 48단계, EBD 강도 계수 1.0** 조건입니다. 같은 조건의 기준 B0는 `4 / 6.5 / 6.5 / 5 nm`, Nt30, R55, N0이며 window **{cb['memory_window']:.4f} V**, retention **{cb['retention_e']:.4f}%**입니다. B0 자체는 retention/EBD 목표 미달이므로 상용·기성 소자를 이긴 비교가 아닙니다.

| 후보 | 층별 두께 nm | Nt | R nm | N: channel→trap | window V | Δwindow % | retention % |
|---|---|---:|---:|---|---:|---:|---:|
'''
        for r in chosen:
            c=r['candidate'];v=conservative_results[r['id']];m=v['metrics']
            section+=f"| [{r['id']}](docs/gate_stack_shortlist/designs/{r['id']}.json) | {c['dtox_nm']:g} / {c['trap_nm']:g} / {c['sio_box_nm']:g} / {c['alo_box_nm']:g} | {c['trap_e18']:.3f} | {c['radius_nm']:.3f} | {c['n_left']:.3f}→{c['n_right']:.3f} | {m['memory_window']:.4f} | +{v['relative_gains_pct']['memory_window']:.1f} | {m['retention_e']:.4f} |\n"
        section+='''
**+19/−19 V 조건에서는 10개 모두 원본 EBD×1.0·목표·24→48 수렴 기준을 통과했습니다.** 원래 +21/−20 V에서는 EBD×1.2만 충족하고 엄격한 수렴/EBD×1.0은 미달했습니다. 두 조건의 개선율을 섞지 않았습니다. R≈487~500 nm는 채널 지름 약1 µm로, 좁은 최신 NAND 셀과 같은 스케일이 아닙니다. 반경 고정 대조도 상세 보고서에 있습니다. **독립 TCAD/실측/논문 수치 대조는 미완료이며, 초파리 구조의 일반적 우위를 입증한 결과도 아닙니다.**

```powershell
python scripts/Replay-Gate-Stacks.py
python scripts/Replay-Gate-Stacks.py --conservative
```

[원본 출력·공식 그래프·6개 최종 모델 증거 묶음](docs/gate_stack_shortlist/evidence.tar.xz)을 GitHub에도 보존합니다. `python -m tarfile -e docs/gate_stack_shortlist/evidence.tar.xz runs/gate_stack_evidence`로 풀 수 있습니다. 원본 계산식은 변경하지 않았습니다.
<!-- gate-stack-shortlist:end -->

'''
        main_readme=Path('README.md');text=main_readme.read_text(encoding='utf-8')
        start_marker='<!-- gate-stack-shortlist:start -->';end_marker='<!-- gate-stack-shortlist:end -->'
        if start_marker in text:
            start=text.index(start_marker);end=text.index(end_marker)+len(end_marker)
            text=text[:start]+section+text[end:].lstrip('\n')
        else:
            at=text.index('## Windows PowerShell 설치');text=text[:at]+section+text[at:]
        main_readme.write_text(text,encoding='utf-8')
        # Archive enough durable evidence to survive execution workspace resets.
        for name in ['README.md','candidates.csv','candidates.json','replay_inputs.json','baseline.json','proposal_registry.json',
            'eligible_pool_48step.csv','audit.json','selection_manifest.json','search_config.json','search_manifest.json',
            'selected_controls.json','geometry_controls.csv','N_profiles_1A.csv','fields_and_limits.csv',
            'conservative_operation.csv','conservative_operation.json','conservative_manifest.json','conservative_audit.json']:
            archive_files['shortlist/'+name]=out/name
        for path in (run/'conservative_verification').glob('*.json.gz'):archive_files['conservative_native/'+path.name]=path
        for path in (out/'designs').glob('*.json'):archive_files['shortlist/designs/'+path.name]=path
        contents=[]
        with tarfile.open(out/'evidence.tar.xz','w:xz',preset=6) as z:
            for name,path in sorted(archive_files.items()):
                data=gzip.decompress(path.read_bytes()) if path.suffix=='.gz' else path.read_bytes()
                if path.suffix=='.gz':name=name[:-3]
                info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o644;info.mtime=0;z.addfile(info,io.BytesIO(data))
                contents.append(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
            data=json.dumps(contents,indent=2).encode();info=tarfile.TarInfo('CONTENTS.json');info.size=len(data);info.mode=0o644;z.addfile(info,io.BytesIO(data))
        with tarfile.open(out/'evidence.tar.xz','r:xz') as z:
            if len(z.getnames())!=len(set(z.getnames())):raise RuntimeError('Duplicate evidence entry')
            for r in contents:
                if hashlib.sha256(z.extractfile(r['path']).read()).hexdigest()!=r['sha256']:raise RuntimeError('Evidence content checksum failure')
        write_json(out/'evidence_manifest.json',dict(file='evidence.tar.xz',bytes=(out/'evidence.tar.xz').stat().st_size,
            sha256=digest(out/'evidence.tar.xz'),files=len(archive_files)+1,all_entry_sha256_verified=True))
        print((out/'evidence_manifest.json').read_text(),flush=True)
    finally:oracle.engine.close();oracle.engine.process.stdout.close()


if __name__=='__main__':main()
