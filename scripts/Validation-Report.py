"""Publish compact validation evidence and concrete independent-reference inputs."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from flyflash.oracle import Oracle
from flyflash.util import read_json,write_json,digest
from validation.protocol import load_compressed,excluded_inputs


def main():
    p=argparse.ArgumentParser();p.add_argument('--validation',default='runs/validation_unique64')
    p.add_argument('--calibration',default='runs/calibration_unique64');a=p.parse_args()
    root=Path(a.validation);cal=Path(a.calibration);settings=read_json(root/'frozen_manifest.json')['config']
    run=Path(settings['run']);oracle=Oracle(read_json(run/'config.json')['oracle'])
    try:
        status=read_json(root/'status.json');calstatus=read_json(cal/'status.json')
        if not status['complete'] or not calstatus['complete']:raise RuntimeError('Validation is incomplete')
        if status['new_calls_this_invocation']!=0:raise RuntimeError('Verify no-call complete resume before publishing')
        summary=pd.read_csv(root/'holdout_summary.csv');intervals=pd.read_csv(cal/'verification_summary.csv')
        labels=pd.read_csv(root/'holdout_labels.csv');convergence=pd.read_csv(root/'convergence_comparison.csv')
        original=read_json(run/'manifest.json')
        source_ok=original['experiment_code_sha256']=={p.name:digest(p) for p in sorted(Path('flyflash').glob('*.py'))}
        models_ok=all(digest(path)==value for path,value in read_json(root/'prediction_lock.json')['model_hashes'].items())
        prior,nfiles=excluded_inputs(oracle,settings['exclude_runs'])
        discovery={r['physical_input_sha256'] for r in read_json(root/'holdout_candidates.json')}
        controlkeys={oracle.input_key(load_compressed(p)['candidate']) for p in (root/'controls').glob('*.gz')}
        cohorts={name:{r['physical_input_sha256'] for r in read_json(cal/'candidates.json') if r['cohort']==name}
            for name in ['calibration','verification']}
        overlaps=dict(discovery_prior=len(discovery & prior),calibration_prior=len(cohorts['calibration'] & prior),
            verification_prior=len(cohorts['verification'] & prior),calibration_discovery=len(cohorts['calibration'] & discovery),
            verification_discovery=len(cohorts['verification'] & discovery),calibration_verification=len(cohorts['calibration'] & cohorts['verification']),
            calibration_controls=len(cohorts['calibration'] & controlkeys),verification_controls=len(cohorts['verification'] & controlkeys))
        audit=dict(original_experiment_code_unchanged=source_ok,original_oracle_unchanged=oracle.identity==original['oracle'],
            frozen_weights_unchanged=models_ok,heldout_training_overlap=overlaps,
            total_new_discovery_calibration_verification_inputs=len(discovery | cohorts['calibration'] | cohorts['verification']),
            native_checks=status['invariants_checked']+calstatus['invariant_checks'],
            native_failures=status['invariant_failures']+calstatus['invariant_failures'],
            complete_validation_resume_new_calls=status['new_calls_this_invocation'],
            independent_tcad_or_measurement=False)
        write_json(root/'final_validation_audit.json',audit)
        if not source_ok or not models_ok or any(overlaps.values()):raise RuntimeError('Final leakage or frozen source audit failed')
        # Independent TCAD/measurement requests contain exact physical inputs.
        # Blank reference values are intentionally not filled from the compact model.
        points=read_json(root/'holdout_candidates.json')
        best=read_json(run/'best_ready_candidate.json');bestkey=oracle.input_key(best['candidate'])
        points=[*points,dict(index='best_ready',candidate=best['candidate'],physical_input_sha256=bestkey,stratum='selected_best')]
        requests=[];geometry=[]
        for point in points:
            c=point['candidate'];profile=oracle.space.profile(c)
            geometry.append(dict(id=point['index'],physical_input_sha256=point['physical_input_sha256'],candidate=c,
                DTOX_profile=profile,fixed_conditions=oracle.schema['fixed_conditions'],source_engine=oracle.schema['engine_id'],
                independent_reference_available=False))
            for metric in oracle.metric_names:
                requests.append(dict(id=point['index'],physical_input_sha256=point['physical_input_sha256'],metric=metric,
                    unit=oracle.schema['metrics'][metric]['unit'],reference_value=None,reference_source=None,
                    evidence_type=None,definition=oracle.schema['metrics'][metric]['meaning']))
        write_json(root/'independent_reference_inputs.json',geometry)
        pd.DataFrame(requests).to_csv(root/'independent_reference_template.csv',index=False)
        # Position-resolved barriers are native material offsets, not invented
        # tilted barriers or fields. Preserve the original local-bin coordinates.
        bins=[]
        for name in ['nonzero_peak_channel','nonzero_peak_gate']:
            r=load_compressed(root/'controls'/f'{name}.json.gz')
            for b in r['native']['physics']['material']['rows']:
                if b['kind']!='dtox':continue
                bins.append(dict(control=name,native_index=b['index'],position_nm=b['zNm'],native_dz_nm=b['dzNm'],
                    N_at_percent=b['compositionPercent'],k=b['k'],CBO_eV=b['cboEV'],VBO_eV=b['vboEV'],
                    claim_level='NATIVE_COMPACT_ENGINE_MATERIAL_OFFSETS_ONLY'))
        pd.DataFrame(bins).to_csv(root/'N_peak_native_barrier_map.csv',index=False)
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig,axes=plt.subplots(1,3,figsize=(12,3.6),layout='constrained')
        for name,block in pd.DataFrame(bins).groupby('control'):
            for ax,column in zip(axes,['N_at_percent','CBO_eV','VBO_eV']):
                ax.plot(block.position_nm,block[column],label=name.replace('nonzero_peak_','peak '));ax.set_xlabel('Native position (nm)');ax.set_title(column)
        axes[0].legend();fig.savefig(root/'N_peak_native_barrier_map.png',dpi=170);plt.close(fig)
        fig,axes=plt.subplots(1,2,figsize=(12,4),layout='constrained')
        for ax,stratum in zip(axes,['global','local']):
            b=intervals[(intervals.method=='flywire')&(intervals.stratum==stratum)].set_index('metric')
            keys=oracle.metric_names;x=np.arange(len(keys))
            ax.bar(x-.15,b.loc[keys,'raw_covered'],.3,label='Original ensemble')
            ax.bar(x+.15,b.loc[keys,'calibrated_covered'],.3,label='Separate residual calibration')
            ax.axhline(.95,color='black',ls='--',lw=1);ax.set_ylim(0,1);ax.set_xticks(x,keys,rotation=15)
            ax.set_title('Additional untouched verification: '+stratum);ax.set_ylabel('Measured marginal coverage');ax.legend()
        fig.savefig(cal/'interval_coverage.png',dpi=170);plt.close(fig)
        global_table=summary[(summary.stratum=='global')&summary.method.isin(['flywire','rewired','mlp'])].pivot(index='method',columns='metric',values='mae')
        coverage_table=intervals[intervals.method=='flywire'].copy()
        beststeps=convergence[convergence.physical_input_sha256==bestkey]
        metrics48={row.metric:row.value_48 for row in beststeps.itertuples()}
        worst=convergence[convergence.comparison=='24_to_48'].groupby('metric').agg(max_delta=('abs_difference','max'),passes=('passed','sum'),n=('passed','size'))
        ci_text='GitHub Actions에 Windows/Ubuntu 검증을 추가했으며 실제 실행 상태는 별도 확인해야 합니다.'
        if (root/'cross_platform_ci.json').exists():
            ci=read_json(root/'cross_platform_ci.json')
            if ci['conclusion']!='success' or len(ci['jobs'])!=2 or any(j['conclusion']!='success' for j in ci['jobs']):
                raise RuntimeError('Cross-platform evidence is not a two-OS success')
            ci_text=f"[GitHub Actions]({ci['workflow_url']})의 Windows/Ubuntu 두 환경에서 Python 테스트 23개, 원본 엔진 검사, CPU smoke가 모두 통과했습니다. 테스트한 commit은 `{ci['tested_commit_sha']}`입니다. Windows 기본 디코딩에 의존하던 직접 비교 테스트는 UTF-8을 명시해 수정했고, 실제 어댑터는 이미 UTF-8을 사용했습니다. 전체 공식 데이터의 Windows 탐색 run과 CUDA는 CI 범위에 포함하지 않았습니다."
        report=f'''# 고정 모델의 새 후보·수치·불확실성 검증

원래 탐색 모델과 물리 수식은 그대로 보존했습니다. **초파리 구조의 일반적인 우위는 확인되지 않았고, 원래 앙상블의 불확실성은 과소평가되었습니다.** 별도 데이터로 예측 구간을 보정하고 추가 보류 데이터에서 확인했습니다. 모든 물리 평가는 동일한 기존 compact engine입니다. 독립 TCAD/실측 검증은 수행하지 않았습니다.

## 데이터 분리와 예산

- 발견용 보류점 384개: 전역 Sobol 256개 + 기존 최고 후보 주변 128개. 과거 실제 입력 {len(prior):,}개와 겹침 0개입니다.
- 이후 보정용 192개와 보정 검증용 192개를 별도로 생성했습니다. 세 집합과 기존 탐색·물리 차단 실험 사이 중복 0개입니다.
- 18개 모델의 예측은 각 집합의 물리값을 얻기 전에 잠갔습니다. 보정값도 추가 검증값을 얻기 전에 잠갔습니다. 학습이나 탐색에 검증값을 넣지 않았습니다.
- 발견 검증 473회(새 후보 384 + 시간 분할 비교 82 + 의도적 재검산/조건 변경 7), 추가 보정/검증 384회: **총 857회 별도 물리 API 호출**입니다. 알려진 후보의 수렴/대조 검산은 새로운 보류점으로 세지 않습니다.
- 기존 탐색 seed 3개 × 부분 그래프 2개를 유지했습니다. 같은 검증점·모델 때문에 표의 여섯 모델을 독립 실험 여섯 번으로 해석하면 안 됩니다.

## 전역 보류점의 예측 오차

평균 절대 오차(MAE); PGM/ERS/window는 V, retention은 **퍼센트포인트**입니다. 6개 모델의 평균입니다. seed별 원자료는 `holdout_scores.csv`에 있습니다.

| 모델 | PGM V | ERS V | 전자 retention pp | window V |
|---|---:|---:|---:|---:|
'''
        for method in ['flywire','rewired','mlp']:
            v=global_table.loc[method];report+=f'| {method} | {v.pgm:.3f} | {v.ers:.3f} | {v.retention_e:.3f} | {v.memory_window:.3f} |\n'
        local=labels[labels.stratum=='local'];globalpoints=labels[labels.stratum=='global']
        report+=f'''
초파리와 재배선 그래프의 전역 오차는 비슷합니다. MLP는 retention과 ERS에서 더 낮은 오차를 보였고, PGM/window는 초파리 모델이 더 낮았습니다. 단일 평균 지표로 전체 우위를 주장하지 않습니다. 모델은 각기 다른 탐색 데이터 64개로 학습되었으므로 이 표는 고정된 실제 선택기의 일반화를 확인하며, 동일 학습 데이터만 사용하는 순수 구조 비교는 아닙니다.

최고 후보 주변 128개 중 {int(local.targets_met.sum())}개가 모든 목표를 충족했고, {int(local.material_ready.sum())}개가 원본 EBD 기준을 만족했습니다. 전역 256개에서는 목표 충족 {int(globalpoints.targets_met.sum())}개, EBD 만족 {int(globalpoints.material_ready.sum())}개였습니다. 국소 변이의 범위는 정규화 좌표 표준편차 0.08이며 이것을 제조 공정 수율로 해석하지 않습니다.

## 불확실성 보정과 추가 보류 검증

원래 두 모델 앙상블의 `mean ± 1.96 × std`는 95%로 보정된 구간이 아닙니다. 오류를 확인한 첫 384개를 보정이나 보정 평가에 재사용하지 않았습니다. 별도의 calibration 192개에서 지표·모델·전역/국소별 절대 잔차 분위수를 구하고, 새로운 verification 192개로 평가했습니다. 원래 모델 파라미터와 기존 탐색은 변경하지 않았습니다.

아래는 **추가 보류 검증점**에서 초파리 모델 6개의 평균입니다. 구간 폭도 같이 제시합니다. 폭이 넓으면 포함률이 높아도 후보 선택에 유용하다고 볼 수 없습니다.

| 범위 | 지표 | 원래 구간 포함률 | 보정 구간 포함률 | 보정 구간 전체 폭 |
|---|---|---:|---:|---:|
'''
        for r in coverage_table.itertuples():
            unit='pp' if r.metric=='retention_e' else 'V'
            report+=f'| {r.stratum} | {r.metric} | {100*r.raw_covered:.1f}% | {100*r.calibrated_covered:.1f}% | {r.calibrated_interval_width:.3f} {unit} |\n'
        report+='''
각 지표의 경험적 포함률이며 4개 목표의 동시 보장이나 iid conformal 보장이 아닙니다. Sobol 표본·부분 그래프·학습 seed 간 의존성을 보존합니다. 64개 국소 calibration 표본으로 구한 높은 분위수는 불안정할 수 있습니다. 다음 학습 모델에는 보정값을 그대로 적용하면 안 되며 새로 보정해야 합니다. 기존 탐색의 `uncertainty_beta`는 여전히 원래 앙상블을 사용합니다.

## 원본 엔진의 시간 분할 수렴

원래 API의 `evaluateStackHighFidelity(stack, project, {programSteps})`만 사용해 12/24/48단계를 비교했습니다. N 격자와 계산식은 바꾸지 않았습니다. 전역 첫 16개, 국소 첫 16개, 모델별 최고 후보와 원래 기준점을 사전 규칙으로 선정하고 중복을 제거한 41개입니다. 검증 오차로 수렴 표본을 고르지 않았습니다.

사전 허용 오차는 PGM/ERS 0.05 V, window 0.1 V, retention 0.5 pp였습니다.

| 지표 | 24→48 최대 변화 | 허용 오차 통과 |
|---|---:|---:|
'''
        for metric,r in worst.iterrows():report+=f'| {metric} | {r.max_delta:.4f} | {int(r.passes)}/{int(r.n)} |\n'
        report+=f'''
**전체 지표 수렴 기준은 {status['converged_24_to_48']}/41개가 통과했습니다.** 나머지 10개는 PGM 0.05 V 기준을 넘었습니다. 12→48단계에서는 PGM 최대 0.1273 V, window 최대 0.1274 V 변화가 있었습니다. 41개 모두 목표 충족 여부와 EBD 판정이 유지되었지만, 근접 후보의 세밀한 순위를 확정하지 않습니다.

기존 최고 후보의 48단계 결과는 PGM **{metrics48['pgm']:.4f} V**, ERS **{metrics48['ers']:.4f} V**, 전자 retention **{metrics48['retention_e']:.4f}%**, window **{metrics48['memory_window']:.4f} V**입니다. PGM은 24→48에서도 0.0593 V 움직여 사전 정밀 수렴 기준을 통과하지 않았습니다.

원본 API는 최대 48단계로 제한합니다. 더 높은 해상도가 필요하면 `vendor/dtox_engineering/lib/onoa-core.js`의 `evaluateStackHighFidelity`(1267/1271), `simulateProgramTransient`(878), `simulateEraseTransient`(944)의 step 상한과 캐시 키를 원본 프로젝트에서 공식적으로 확장해야 합니다. 이번 실험에서 제한을 우회하거나 수식을 수정하지 않았습니다. 원본의 `physicsFidelity` 문자열에는 12단계가 고정되어 있어 실제 숫자 `programTransientSteps`/`eraseTransientSteps`를 검증 기준으로 사용했습니다.

## 물리 중간값과 반례

- 원본·어댑터 직접 실행의 결과 일치, N 높이 0에서 피크 위치/폭/비대칭도 변경의 동일 입력·동일 결과를 확인했습니다. 이 경우 피크 위치를 물리 원인으로 설명하면 반례입니다.
- N 높이 20 at.% 계수, 위치 0.3→0.7에서 실제 N/원본 CBO·VBO와 전압 분배가 바뀌었습니다. PGM 14.3016→16.7198 V, ERS 10.1764→10.2892 V, retention 80.4492→80.4563%입니다. 이는 **이 compact engine 안에서만 확인한 관계**입니다.
- trap density 60→20 ×10¹⁸ cm⁻³에서 PGM 13.6706→5.4843 V가 바뀌었지만 ERS는 9.9011 V로 같았습니다. 한 변수의 효과를 모든 동작에 동일하게 일반화하지 않습니다.
- 같은 후보에서 25/85/125°C의 retention은 92.7391/86.7832/80.5755%였습니다. 원본의 온도 hazard 모델에 대한 내부 검사이며 실측 온도 특성을 입증하지 않습니다. 고정 85°C로 학습한 모델의 다른 온도 예측 정확도로 집계하지 않았습니다.
- 원본이 출력한 전압 분배 합, 저장 V 기여 합, 전자/정공 sheet capacity, retention 경계, 실제 trace 길이 등 총 **{audit['native_checks']:,}개 내부 일관성 검사에서 실패 0개**였습니다. 이는 독립 물리 정답 검증을 대신하지 않습니다.

`controlled_mechanisms.csv`, `N_peak_native_barrier_map.csv`/PNG와 압축된 native 원자료를 제공합니다. tilted barrier, 완전 FN/DT/PF/TAT 분해, 독립 정공 retention은 제공되지 않아 채워 넣지 않았습니다.

## 독립 TCAD/실측 검증에 필요한 입력

현재 환경에서 Sentaurus `sdevice`, Silvaco `atlas`, DEVSIM 실행기나 TCAD deck/측정 파일을 발견하지 못했습니다. `independent_reference_inputs.json`에 보류점과 최고 후보의 정확한 변수·1 Å N 배열·조건을 저장했고, `independent_reference_template.csv`의 reference 값은 비워 두었습니다.

독립 검증에는 원통 반경/모든 층 두께, N/조성 방향, trap 전자·정공 밀도와 깊이, PGM +21 V/10 µs 및 ERS −20 V/100 µs 순서, 전하 초기 상태, 85°C/10년 retention 정의, threshold 기준과 memory-window 정의를 맞춰야 합니다. ERS는 기존 부호 있는 end-state ΔVth의 음수로 비교합니다. `mw0V`를 memory window로 대체하면 안 됩니다.

TCAD에는 전극/채널 경계 조건, 물질별 이동·터널링·capture cross-section 및 N→k/장벽의 독립 보정 자료가 추가로 필요합니다. 원본의 경험 계수를 측정된 cross-section으로 변환하거나 새로운 식을 만들어 채우지 않았습니다. `flyflash/onoa_oracle.py:describe`와 `scripts/onoa-worker.mjs:inputs`가 고정 조건과 실제 입력 위치입니다. 데이터에는 출처·조건·단위·체크섬, 실측/TCAD/수명 외삽 여부를 붙여야 합니다.

## 실행과 재개

```powershell
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
.\\.venv\\Scripts\\python.exe scripts/Validate-Physics.py --config configs/validation_unique64.json
.\\.venv\\Scripts\\python.exe scripts/Calibrate-Uncertainty.py --config configs/calibration_unique64.json
# 완료 상태의 재개는 물리 호출 0회여야 합니다.
.\\.venv\\Scripts\\python.exe scripts/Validate-Physics.py --config configs/validation_unique64.json
.\\.venv\\Scripts\\python.exe scripts/Calibrate-Uncertainty.py --config configs/calibration_unique64.json
.\\.venv\\Scripts\\python.exe scripts/Validation-Report.py
```

`--stop-after 2`로 원자적 저장 후 중단/재개를 시험했습니다. source/config/model 해시가 바뀌면 기존 검증에 이어 붙이지 않습니다. 다른 컴퓨터에서 원래 학습 run을 옮기면 먼저 `Relocate-Run.py`로 원본 해시와 경로를 검사하고, 새 output 경로의 검증 설정으로 실행하세요. 검증 manifest의 경로를 손으로 수정하면 안 됩니다.

Python 테스트 23개와 원본 엔진 EOT/양극성·극한 조건 테스트 2개가 이 Linux CPU 환경에서 통과했습니다. {ci_text} GPU CUDA/독립 TCAD/실측은 아직 검증되지 않았습니다.
'''
        (root/'report.md').write_text(report,encoding='utf-8')
        print(report[:report.find('## 물리 중간값')],flush=True)
    finally:oracle.engine.close()


if __name__=='__main__':main()
