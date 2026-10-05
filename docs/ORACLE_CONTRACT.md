# 기존 정답 엔진 연결 계약

현재 `vendor/dtox_engineering`에 원본 ONOA/DTOX 엔진의 변경 없는 스냅샷이 있습니다. 기본 연결은 `flyflash/onoa_oracle.py`이며 [엔진별 단위와 한계](ONOA_ADAPTER.md)를 참고하세요. 다른 계산기의 `user_flash_adapter.example.py:FlashAdapter.describe/validate/evaluate`가 연결 지점입니다. 내부 GUI 상태를 직접 조작하기보다 계산 함수 또는 명시적인 CLI를 호출하세요. 외부 실행 파일은 입력/출력 JSON 파일을 사용하는 subprocess 어댑터로 연결할 수 있습니다.

## describe() -> dict

필수 필드: `engine_id`, `engine_version`, `evidence_level`, `variables`, `metrics`, `fixed_conditions`. 권장 `source_files`: 실제 계산기·물성 테이블·설정 파일 경로 목록. 파일 SHA-256을 manifest에 포함하므로 재개 시 바뀐 엔진을 거부합니다.

`variables`는 엔진이 허용하는 값만 포함합니다. 각 항목은 `name`, `bounds: [min,max]`, `unit`, `meaning`, 선택적 양자화 `step`입니다. trap이 농도인지 에너지인지 점유율인지 반드시 구별합니다. 원통형 반경은 channel 표면 반경 등 기준 면을 명시합니다. 두께 단위와 층 순서, 적층 방향도 고정합니다. 테스트 fixture의 범위/단위를 실제 물성으로 가져오지 마세요.

`metrics`에는 정확히 별도 `pgm`, `ers`, `retention_e`, `retention_h`, `memory_window`를 포함합니다. 제공하지 않는 지표는 `available:false`, `reason`을 선언하고 결과에서 null로 남기며 학습/HV/목표에서 제외합니다. 각각 `unit`, `meaning`, `direction: max|min`, `reference`, `scale > 0`, `target`을 설정합니다. 어떤 pulse 후의 ΔVt인지, 어떤 retention 시간의 잔류 전하율인지, leakage 전류인지 등을 구체적으로 정의합니다. 부호만 보고 PGM/ERS의 유리한 방향을 추정하지 않습니다. 엔진의 원시 값을 필요하면 명시적인 변환 이름·단위와 함께 어댑터에서 반환합니다.

`fixed_conditions`에는 PGM/ERS voltage 및 pulse 길이, retention 시간 및 온도, 초기 전하/점유율, 재료·전극 work function, 엔진 solver tolerance 등 실제 평가 조건을 저장합니다. 입력단에도 이 조건을 그대로 전달하므로 run마다 바뀌지 않아야 합니다. 물성/조건 근거와 검증 범위를 schema의 추가 필드로 기록하세요.

## DTOX profile (선택 필드)

`profile`의 필드는 `thickness_variable`, `thickness_unit: nm|angstrom`, `peak_position`, `peak_width`, `peak_height`, `left_boundary`, `right_boundary`, `asymmetry`, `N_unit`, `N_bounds`입니다. 두께 변수는 1 Å 격자에 맞게 `step: 0.1` nm 또는 `step: 1` Å를 갖습니다. 실제 엔진이 층 내부 격자 중심값을 요구하면 어댑터에서 기존 규칙대로 전달하고 이 모듈의 경계 노드와의 차이를 설명하세요.

이 모듈은 z=0부터 DTOX 두께까지 1 Å **경계 포함 노드**를 반환합니다. `u=z/t`, 중심 `p`, 폭 `w`, 비대칭 `s`에 대해 좌/우 폭은 각각 `w(1-s)`, `w(1+s)`입니다. 경계 농도를 선형 연결한 값에 `height * exp(-0.5*((u-p)/width_side)^2) * taper`를 더합니다. taper는 좌측 `u/p`, 우측 `(1-u)/(1-p)`이므로 양 끝 농도를 정확히 보존합니다. height는 농도의 추가 피크 계수이며 전체 피크 농도와 다릅니다. 비대칭이 없을 때 s=0입니다.

이것은 **탐색용 N 프로파일 표현**이며 물리 transport 식이 아닙니다. N을 전계·장벽·유전율·trap과 연결하는 식은 반드시 기존 엔진에 있어야 합니다. 농도가 범위를 넘으면 거부하며 clipping으로 몰래 변형하지 않습니다. 좌표 방향은 엔진의 channel→gate 또는 반대 방향에 맞춰 문서화해야 합니다.

## validate(candidate, profile, conditions) -> list

기존 N 상한, 층 두께, 층 조합, trap/radius 및 pulse 검사를 호출하세요. 유효하면 `[]`, 위반이면 `[{"name":"...", "magnitude":..., "unit":"...", "detail":"..."}]`입니다. magnitude의 물리 단위 또는 정규화 규칙을 남기세요. 모듈은 범위·격자·프로파일 검사를 먼저 적용하고 엔진 검사를 재사용합니다. validation에는 실제 비싼 transport 계산이 없어야 합니다.

## evaluate(candidate, profile, conditions) -> dict

변경하지 않은 물리 엔진을 호출하고 `metrics`, `violations`, `intermediates`를 반환합니다. metrics 키 집합은 describe의 집합과 동일하며 사용 가능한 값은 유한한 실수이고 제공되지 않는 값은 null입니다. 계산 실패는 오류 결과로 남고 탐색 예산을 소모합니다. hard 위반은 최고 후보/Pareto에서 제외합니다. 명시적으로 `hard:false`인 개발 요구는 보존하며 readiness 조건 결과를 별도로 보고합니다.

`intermediates`는 `pgm`, `ers`, `retention_e`, `retention_h`별 dictionary입니다. 지원 키는 위치별 `position_field`, `position_barrier`, `voltage_partition`, `trap_occupancy`, `charge_centroid`, `FN`, `DT`, `PF`, `TAT`입니다. 예:

```json
{"available": true, "unit": "V/m", "z_angstrom": [0,1,2], "values": [100,101,102], "definition": "local signed radial electric field at specified pulse time"}
```

값을 제공하지 않으면 `{"available":false,"reason":"engine does not expose this quantity"}`로 구분합니다. FN/DT/PF/TAT는 전류밀도, 누적 전하, 비율 중 무엇인지 단위/정의를 명시하세요. 시간·위치별 출력이면 축과 시간 snapshot도 저장합니다. 모델이 제공하지 않는 기여도를 합계에서 임의로 분해하지 않습니다. 위치별 grid가 바뀌면 같은 배열 인덱스끼리 비교하지 말고 어댑터에 비교 규칙을 넣으세요.

## 점수와 hypervolume

지표별 utility는 max의 경우 `(value-reference)/scale`, min의 경우 `(reference-value)/scale`입니다. reference와 scale은 **실험 전 고정**합니다. 단순 평균 utility는 최고 후보의 선정 규칙이며 각 지표 원시값도 보존합니다. 후보 선택은 Dirichlet 가중 utility와 ensemble 표준편차 보너스를 합합니다. 불확실성 calibration을 보장하지 않습니다.

Pareto hypervolume은 utility 공간의 고정 원점에서 계산한 정확한 합집합 부피입니다. 모든 차원에서 reference보다 좋아진 점만 양의 부피를 갖습니다. 결과에 따라 reference를 바꾸지 않습니다. PGM/ERS와 window는 상관될 수 있으므로 HV만으로 독립된 다섯 효과라고 해석하지 마세요. target_count는 hard 위반 없이 사용 가능한 모든 목표를 동시에 만족한 실제 평가점 수입니다. `target_count_material_ready`는 soft 개발 요구도 없는 목표 만족 점 수입니다.

이 모듈에서 중간값 변화는 가능한 동일 단위·동일 위치 배열에만 계산합니다. 모델의 IG/경로는 모델 내부 연관이고, 변수를 바꿔 실제 엔진 출력이 변한 것은 엔진에서 확인한 관계입니다. 별도 TCAD/실측을 수행하지 않았다면 독립 검증으로 표현하지 않습니다.

어댑터는 선택적으로 `canonical_input(candidate, profile, conditions)`를 제공해 실제 전달되는 입력을 반환할 수 있다. ONOA는 실제 변화하는 두께/밀도/반경과 N 배열을 사용한다. N height=0에서 peak/width/skew만 다른 후보도 같은 물리 입력으로 제거한다. 후보 JSON의 hash와 물리 입력 hash를 분리 기록하며, 이미 학습한 물리 입력의 예측은 prequential 검증에서 제외한다. 다른 외부 엔진은 이 메서드가 없으면 원래 candidate hash를 사용하므로 엔진의 중복 의미를 직접 정의해야 한다.
