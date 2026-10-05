# 기존 ONOA/DTOX 엔진 어댑터

빈 `eljja/fly` 저장소에서는 기존 엔진을 찾을 수 없었으나 연결된 사용자 저장소 `eljja/dtox_engineering`에서 찾았다. `vendor/dtox_engineering/SNAPSHOT.json`에 원격 commit `d41a75b809d712eb92b05dd1deba7d47fbd7fd16`과 원본 Git blob SHA를 기록했다. 원본 파일 13개의 SHA를 대조하는 회귀 검사를 통과했다. 원본 저장소와 Sites에는 변경을 가하지 않는다. 원본 `AGENTS.md`의 원본 프로젝트 동기화 규칙은 보존하며, 이 실험은 외부 어댑터와 독립 저장소에서 수행한다.

실행 경로: `flyflash/onoa_oracle.py:ONOA.evaluate` → 지속 실행하는 Node 프로세스 `scripts/onoa-worker.mjs` → 변경 없는 `lib/onoa-core.js:evaluateStackHighFidelity` (1267행). 버전은 `onoa-workbench/2.3.0`, 물리 엔진은 `ctf-shared-local-bin-transient-wkb/v6`다. Node >=20이 필요하고 npm 의존성 설치는 필요 없다.

## 입력과 고정 조건

순서는 channel → DTOX → trap → SiO₂ BOX → Al₂O₃ BOX → gate다. cylinder 반경은 channel/DTOX 계면이다. 온도 85 °C, PGM +21 V/10 μs, ERS −20 V/100 μs, 목표 ΔVth +4/−2 V, retention 10년/85%, memory window 6 V를 원본 기본값에서 사용한다. 프로젝트 전체와 기존 N→유전율/장벽/trap anchor를 `oracle_schema.json`에 저장한다. anchor를 문헌으로 새로 교체하거나 재보정하지 않았다.

| 탐색 변수 | 실험 범위 | 단위/의미 |
|---|---|---|
| DTOX 두께 | 2–6, 간격 0.1 | nm |
| trap 두께 | 4–10, 간격 0.1 | nm |
| 전자 trap 밀도 | 10–60 | 10¹⁸ cm⁻³, primary material |
| SiO₂ BOX 두께 | 4–10, 간격 0.1 | nm |
| Al₂O₃ BOX 두께 | 3–9, 간격 0.1 | nm |
| 반경 | 10–500 | nm |
| N 피크 위치/폭 | 0.15–0.85 / 0.05–0.3 | DTOX 두께의 비율 |
| N 추가 피크 계수 | 0–40 | at.% |
| 양쪽 N 경계 | 각각 0–10 | at.% |
| 비대칭 | −0.7–0.7 | 무차원 |

이는 원본이 허용하는 범위의 연구용 부분집합이다. N 프로파일 전체는 0–50 at.% 한도를 검사하며 clipping하지 않는다. 선택된 호출은 원본 `normalizeProject`, `projectReferenceStack`, `normalizeStack`을 재사용한다. 정규화가 요청 두께/밀도/반경을 바꾸거나 N 배열을 변경하면 오류로 보존한다. 후보군의 빠른 검사는 export된 `PROJECT_INPUT_LIMITS`와 스키마를 사용한다.

N 프로파일에서 `kOverride`를 제거하는 입력 선택은 원본 `importDtoxSnapshot` (2351행)의 방식과 동일하다. 따라서 기존 anchor로 N 의존 유전율을 계산한다. 참조 프로젝트의 고정 k=3.9를 N 프로파일에 강제로 적용하지 않는다. trap 에너지·정공 밀도·BOX 조성·강제 계면 두께·capture 파라미터는 원본 기본값으로 고정한다.

프로파일은 경계를 포함한 1 Å 표본 배열이다. 원본은 표본을 material bin으로 옮길 때 t/(n+1) 폭과 bin 중심을 사용한다. 예를 들어 4 nm, 41개 표본에서 native 폭은 약 0.09756 nm다. 이 차이를 수정하지 않는다. `profile.z_angstrom`와 `native.physics.material.rows[].zNm/dzNm`를 모두 보존한다.

## 평가 출력과 점수

| 실험 지표 | 원본 출력 | 목표 | HV reference / scale |
|---|---|---|---|
| PGM | fixedPgmDeltaVthV | ≥4 V | 0 / 10 V |
| ERS | −fixedErsDeltaVthV | ≥2 V | 0 / 10 V |
| 전자 retention | retention10yPct | ≥85% | 0 / 100% |
| 정공 retention | 제공되지 않음: null | 적용하지 않음 | 제외 |
| memory window | memoryWindowV | ≥6 V | 0 / 10 V |

`mw0V`는 PGM 전자 저장 상태이며 memory window가 아니다. 원본 `scoreMetrics` (1166행)의 required-voltage/retention/charge 점수와 score components도 `native.metrics`에 그대로 저장한다. 연구 선택기와 HV는 위에서 사전 고정한 네 지표의 scaling을 사용하므로 **원본 score와 다른 기준**이다. 실제 물리 결과가 변한 것은 아니다. window와 PGM/ERS의 상관성을 명시한다.

원본 README는 EBD를 물질 개발 요구로 취급하고 score에서 후보를 일괄 제거하지 않는다. 이 실험도 EBD를 `hard:false` 위반으로 보존하며 전체 HV와 재료 준비 완료 후보만의 HV, 목표 달성 수/재료 준비를 구분한다. EBD를 무시해 즉시 제작 가능한 후보라고 주장하면 안 된다. `materialDevelopmentTargets`에는 원본 `LAYER_META.onoa` 때문에 key가 없고 값이 null인 요약 행이 생긴다. 그 행도 raw에 보존하고 실제 층에 대한 위반으로 만들어내지 않는다.

## 중간값의 의미와 제공 한계

- `profileLayerDetails` (1444행): 위치별 PGM/ERS **명목 펄스 전계** MV/cm, 원본 CBO/VBO 장벽 offset eV, PGM 전자 occupancy %, bin별 용량·포획 sheet·전하 결합. 시간에 따른 공간 전하 전계 분포라고 해석하지 않는다.
- `electricalState`: layer voltage shares fraction, capacitance F/cm², EOT nm. 전압 분배는 shares로 저장하고 원시 state도 보존한다.
- PGM/ERS: 각각 12-step trace, occupied/signedOccupied V 기여와 charge bins. ERS 양 캐리어 per-bin 점유율 분해는 없으므로 제공되지 않음으로 표시한다.
- ERS `diagnostics`: 전자/정공 sheet cm⁻², 계면 기준 centroid nm, gate electron supply A/cm². 캐리어가 없는 centroid는 null/누락으로 표시한다.
- 전자 retention: 원본 semiempirical envelope, WKB escape actions 및 무차원 `tatDrive` proxy. 이를 절대 TAT 전류로 해석하지 않는다. PGM 저장 전하 중심은 trap 내 정규화 좌표로 별도 저장한다.
- FN/DT/PF/TAT 전체 기여 분해, retention 시간별 장벽/전계/점유율, 독립 정공 retention은 export되지 않는다. 값을 임의로 추정하지 않는다. gate supply는 FN-shaped WKB supply로 구분하며 전체 FN 성분이라고 쓰지 않는다.

`native`에 원본 metrics/stack/project/physics 및 native profile bins를 저장한다. 중간값 비교는 단위와 위치 축이 같을 때만 차이를 계산한다. 두께나 반경이 달라 좌표가 바뀌면 다른 위치의 배열을 인덱스로 빼지 않는다.

## 정확한 기존 coarse/refine 비교의 연결 한계

새 `coarse_refine` 대조군은 명시적인 일반 Sobol→국소 변이 대조군이다. 원본 optimizer를 재현했다고 주장하지 않는다. 원본 `screenLayer`/`screenLayerProgressive` (1895/1908행)는 trap/SiO₂ BOX/Al₂O₃ BOX 프로파일 screening이며 DTOX compact profile API가 아니다. `fineTuneSteps` (2184행)는 비공개 generator, `FINE_VARIABLES` (2112행)는 서로 다른 두께 범위와 capture/BOX 조성을 변화시키며 원본 score로 수락한다. 공개 `fineTuneStackProgressive`는 evaluation마다 candidate/metrics를 반환하지 않고 취소 시 `{cancelled:true}`를 반환한다. baseline/cache/export의 내부 평가 수도 공통 seed 예산에 그대로 연결하기 어렵다.

정확한 기존 알고리즘을 **같은 compact 설계 공간·같은 평가 예산**으로 비교하려면 원본에 후보 제안 iterator 또는 평가 callback을 제공하고, 변수 범위/허용 profile family/initial candidate/평가 종료 budget/점수 기준을 주입할 수 있어야 한다. 수식을 변경하거나 결과를 사후 절단해 동일 예산인 것처럼 표시하지 않았다. 이 한계는 결과 보고에도 남긴다. 외부 어댑터 계약은 향후 해당 callback을 연결할 수 있게 유지한다.

## 증거 수준

이 엔진의 수치는 기존 compact calculator 내의 결과다. FN/DT/PF/TAT를 모두 독립 검증한 TCAD/실측 정답이라는 의미가 아니다. 문헌은 원본 anchor와 계수의 보정 근거를 점검하는 데 사용하고, 반복 탐색은 보존한 compact model로 실행하며, 최종 후보는 독립 TCAD/실측으로 확인하는 전략을 권한다. 현재 독립 검증은 수행하지 않았다.
