# 최종 결과: official FlyWire + unchanged DTOX engine

추가 [보류 후보·수치·불확실성 검증](VALIDATION_RESULTS.md)을 완료했다. 원래 탐색과 아래 12-step 결과는 보존한다. 최고 후보는 원본 API의 48단계에서 PGM13.5433V/ERS9.9011V/retention86.7832%/window23.4443V였으며 모든 목표가 유지됐다. 24→48단계 PGM 변화0.0593V는 사전 정밀 기준0.05V를 넘었다. 새 후보768개와 857회 별도 검증에서 원래 앙상블의 과소 불확실성도 확인했으며 독립 데이터로 구간을 보정했다.

공식 Zenodo DOI10.5281/zenodo.10676866의 v783 connections를 checksum 검증했다. 원본 ONOA v6 engine Git blob SHA를 보존했고 수식을 바꾸지 않았다. 원격 Linux4vCPU/RAM16GiB/CPU-only에서 실행했다. 이후 [Windows/Ubuntu CI](https://github.com/eljja/fly/actions/runs/37390679365)의 Python 테스트23개/원본 엔진/CPU smoke가 모두 통과했다. 전체 공식 데이터의 Windows 탐색과 CUDA/GPU 실행은 검증하지 않았다. 설치/재개 명령은 README에 있다.

최종 run은 `physics_unique64`다. 공식 connected256-neuron graph 두 개, 학습 seed7/19/31, 6종, arm별64개 **서로 다른 계산기 입력**이다. 총2,304회 논리 예산/1,776회 탐색 API 호출, 해석25회 별도. 실패0회, 검증에 이미 학습한 물리 입력이 포함된 사례0회. 17개 회귀 검사와 원본 ERS/EOT·extreme tests를 통과했다. 첫64회 run의 zero-height N profile alias64개는 [감사](PHYSICS_PILOT64_AUDIT.md)에 기록했으며 이 최종 run에는 없다.

| 선택기 | HV 평균 | 재료 준비 HV | 목표 만족 평균 | 재료 준비 목표 만족 평균 |
|---|---:|---:|---:|---:|
| FlyWire | 1.997396 | 1.009184 | 14.83 | 14.50 |
| 재배선 | 1.705437 | 1.024341 | 15.00 | 14.67 |
| MLP | 4.090058 | 0.879576 | 14.33 | 1.00 |
| 일반 coarse-refine | 2.538316 | 1.514423 | 0.33 | 0.00 |
| Sobol | 1.550753 | 0.740418 | 0.67 | 0.00 |
| TPE | 4.036021 | 2.658243 | 6.33 | 0.33 |

전체 HV는 원본과 같은 soft EBD 개발 요구를 유지하고, 재료 준비 HV는 해당 위반이 없는 후보만 포함한다. 독립 정공 retention을 제공하지 않아 PGM/ERS/전자 retention/window 네 지표를 사전 고정한 scale/reference로 사용했다. required-voltage 기반 원본 score도 raw native output에 보존한다.

FlyWire−재배선 전체 HV는 +0.291958, 6개 조합 중5개에서 이겼으나 재료 준비 HV는 −0.015157이다. MLP/TPE 대비 전체 HV는 낮다. **이 조건에서 초파리 배선이 더 좋은 flash 후보 선택기라는 개선을 입증하지 못했다.** 목표 조건 만족 수는 특정 좋은 영역 주변에서 많아질 수 있으며 독립적인 새 설계군 수가 아니다. graph-independent 대조군은 같은 seed에서 두 번 반복되므로 independent seed는3개다. 24회/64회는 initial 수도 달라 성능 증가 곡선으로 해석하지 않는다.

재료 준비와 모든 목표를 충족한 점 중 평균 고정 utility가 가장 높은 것은 FlyWire seed31/graph11/index36이다. DTOX2nm, trap10nm, 전자 density60×10¹⁸cm⁻³, SiO₂ BOX10nm, Al₂O₃ BOX3nm, radius500nm다. PGM13.6706V, ERS9.9011V, 10년 전자 retention86.7832%, window23.5717V. N profile은 channel0→trap10at.% 선형이며 additive bump=0이다. 이것은 **기존 compact model 계산값**이며 독립 TCAD/실측 검증이 아니다. 최고 feasible scalar point와 Pareto HV는 다른 기준이다.

## 해석과 반례

원본 위치별 명목 전계/untilted CBO·VBO/전압 shares/PGM occupancy/전하 중심/12-step traces를 모든 평가 JSON에 저장했다. 없는 retention spatial states/current decomposition/hole retention은 available:false 또는 null이다. 누락 값을 계산식으로 채우지 않았다.

최고 후보의 287경로를 차단했고213개가 사전 모델 효과 임계값을 넘었다. 이는 모델 내부의 중요도이며 원본 뉴런 ID를 flash 물리량에 대응시키지 않는다. 물리 변수 개입75phase 비교에서 방향 불일치21개, oracle null effect17개 및 그17개 모두에서 모델의 허위 nonzero 효과를 기록했다. Null effect를 물리적 변화로 주장하지 않는다. 280개의 같은 단위/축 intermediate 비교를 저장했고, 축이 바뀐 배열을 같은 인덱스로 빼지 않는다.

공통 probe의 top3 변수군 Jaccard는 FlyWire0.4956, 재배선0.5044, MLP0.5200이다. 서로 다른 seed/subgraph에서 설명이 충분히 안정적이라고 주장할 수 없다. 개별 뉴런 ID보다 변수군과 재현되는 관계를 우선 검토해야 한다.

학습 모델의 모든 **모델–후보1152쌍**에 IG55,296행, 주요 변수 변경/상호작용, graph activation·node/edge/path deletion·random deletion controls를 저장했다. 이는 최종 모델이 학습한 점의 설명이며 검증 데이터가 아니다. 전체 경로24,352개를 차단해20,271개가 모델 효과 임계값을 넘었다. 이 전체 설명은 새로운 oracle 호출0회다.

## 제공 한계

원본 API에 독립 정공 retention과 완전한 FN/DT/PF/TAT 전류 분해가 없다. 정확한 원본 coarse/refine은 다른 변수군/범위/내부 평가 API를 사용해 동일 budget에 연결하지 못했다. 본 비교의 coarse_refine은 명시적인 새 일반 대조군이다. 함수 위치와 필요한 proposal iterator/evaluation callback은 [ONOA_ADAPTER.md](ONOA_ADAPTER.md)에 기록한다. TCAD/실측은 수행하지 않았다.

[상세 비교](physics_unique64/report.md), [최고 feasible 점](physics_unique64/best_ready_candidate.json), [입력 유일성 감사](physics_unique64/input_uniqueness_audit.csv), [반례](physics_unique64/counterexamples.csv), [출처](FLYWIRE_SOURCE.json). raw run과 model checkpoint는 실행 workspace 및 결과 archive에 보존한다.
