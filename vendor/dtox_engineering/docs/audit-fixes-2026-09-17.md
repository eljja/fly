# ONOA 검증 후 개선 — 2026-09-17

범위는 ONOA Layer Engineering이며 Stack Atlas는 제외했다. 네 Lab의 공통 CSS,
Canvas와 레이아웃은 변경하지 않았다. 모델은 `onoa-workbench/2.1.0`, 공통 엔진은
`ctf-shared-local-bin-transient-wkb/v4`이다.

## 상태 / 후보 / 사용자 해석

| 검증에서 확인한 문제 | 변경 |
| --- | --- |
| 후보 적용/저장 시 coarse/refined 삭제 | editor와 검색 context를 분리. 완료 결과 유지 |
| Project/경계 변경 후 결과 의미 혼동 | stale 표시, 명시적 재평가. 조성은 보존하고 현재 경계·재료로 재계산 |
| Trap 진입 시 수동 TOX 선택 덮어쓰기 | 자동 navigation import 제거. `TOX best 가져와 적용`으로만 연결 |
| 반복 TOX import의 ID 교체/기존 후보 삭제 | 전체 물리 입력 중복 판정으로 기존 ID/후보 유지 |
| Snapshot 요청 때문에 전체 sweep 실행 | 경계 연결용 raw snapshot 경로를 별도로 제공 |
| 동일 평균 N인 TOX 3/5 nm가 Beam에서 충돌 | 정규화된 전체 stack 입력 fingerprint 사용 |
| 구버전 metric 재사용 | modelVersion와 physicsEngine도 확인 후 재계산 |
| top-N을 Pareto로 표시 | 실제 비지배 판정. 목표 미달 전압은 지배 비교에서 Infinity로 취급 |
| 목표 미달인데 ceiling/절감 표시 | 네 Lab/표/Library에서 미달 명시, 한쪽이라도 미달이면 save를 표시하지 않음 |
| ONOA 후보 재사용 경로 누락 | Library → Fine Tuner warm start |
| Beam/Fine Tuner/refine 계산 중 무응답 | 같은 solver의 generator를 4 trials 또는 약 24 ms 단위로 yield, 중단 지원 |
| TOX footer의 undefined/구버전 모델명 | 현재 공통 모델 버전 표시 |
| TOX fixed-result 재순위의 MW 기준 불일치 | 최초 평가와 동일한 full-stack PGM ΔVth 및 WL 비용 사용 |

각 후보의 metric은 당시 full-stack 입력의 결과다. 다른 후보를 editor에 적용하는 것은
검색 입력을 바꾸는 작업이 아니며, 완료 목록을 지우지 않는다. 실제 경계/물성/Project 변경 시에는
재평가 전까지 이전 결과임을 표시하고 random 추가/refinement를 잠근다.
screening 두께/조성 범위 변경은 재평가로 새 후보를 생성하지 않는다.

TOX import는 TOX 화면의 pool-normalized **원래 순위**를 보존하여 best를 연결한다.
물리 KPI와 Pareto는 현재 엔진으로 계산한다. Library는 종류별 pool을 현재 Project score로
재정렬하므로 TOX 검색 순위와 Library 순위는 목적/정규화가 달라 일치할 필요가 없다.
EBD 초과를 hard reject하는 변경은 없다.

## Pulse 손실의 시간 일관성

기존 PGM back-loss와 ERS emission은 pulse 길이가 아닌 substep 수로만 나눠졌다.
이제 한 step의 손실 비율은 `L = −expm1(−Γ Δt)`이고 Γ의 단위는 µs⁻¹이다.
고정 Γ에서 step 수를 바꿔도 전체 생존율은 `exp(−Γ t)`다.

- PGM: 기존 dimensionless BOX strength를 **10 µs 기준**으로 rate 환산한다.
- ERS: 기존 dimensionless strength를 **100 µs 기준**으로 rate 환산한다.
  방출되는 입자는 전자이므로 electron/CBO BOX action을 사용한다. 정공 주입 action은 계속 VBO를 쓴다.
- ERS field activation: `A(V)=1−exp[−(|V|/5 V)²]`.
  field-assisted 방출과 저장전하의 drive 보정에 같은 A를 적용하여 0 V 근방의 불연속을 제거한다.
  이는 측정된 보편 법칙이 아닌 **명시적 compact regularization**이다.
  0 V sweep 점은 기존과 같이 pulse 전 상태이며 thermal retention의 대체 모델이 아니다.
- Local capture stabilization: `1−exp(−Et/0.5 eV)`.
- Electron escape binding multiplier: charge-weighted `exp[−1.8 eV⁻¹(Et−0.8 eV)]`,
  exponent는 −8~2로 제한한다. 전하 가중치는 local ΔVth를 coupling으로 나눈 값이다.
  HK를 포함한 실제 점유 bin을 사용하며, ERS 중에는 compact approximation으로 PGM의 분포를 유지한다.

10/100 µs reference time, 5 V activation scale, 0.5 eV stabilization scale, 1.8 eV⁻¹는
기존 compact 경향을 유지하기 위한 **경험계수**다. SRH/PF/phonon-resolved rate를 새로 검증한 것이 아니다.
이 개선은 시간→0의 연속성, 단위, 수치 일관성을 복원한다. 절대적인 저전력 소거 성능이나 수명은
측정 데이터 calibration 전에는 보장하지 않는다. Calibration UI는 추가하지 않았다.

재현 조건: reference stack, +30 V PGM 한 번, ISPE 0→−0.1 V.
100 µs ERS에서 기존 약 6.28 V/V의 인공 첫 구간 slope는 약 0.0048 V/V가 된다.
0.001 µs에서는 표시 정밀도에서 전하 손실이 0이며, 긴 pulse에서는 손실이 증가한다.
이 값은 내부 회귀 예시이지 실험 예측값이 아니다.

## HK 에너지 정의와 호환성

transport band 기준은 Si VBM=0 eV, Si CBM=1.12 eV,
HK CBM=1.12+CBO, HK VBM=−VBO로 통일했다. 따라서 Eg=1.12+CBO+VBO다.
기본 band-offset anchors를 보존하므로 표시 Eg는 Al₂O₃ 7.52 eV, HfO₂ 5.62 eV로 정합된다.
이는 새 문헌 측정값의 도입이 아니라 기존 offsets의 **내부 에너지 간격**이다.

구형 JSON의 Eg와 offsets가 충돌하면 CBO/VBO를 우선하고 원래 Eg를
`legacyReportedBandgapEV`로 보관한다. Eg를 편집하면 CBO는 유지하고 VBO가 연동된다.
VBO 허용 범위는 0.1~7 eV다. Optical gap과 transport gap을 독립 변수로 혼용하지 않는다.

Retention binding 평균에 TOX/Trap뿐 아니라 점유된 BOX/HK bin도 포함했다.
HK 전자 trap level 변경이 charge 분포·escape·retention에 전달된다. 기본 HK Nt가 작으므로
PGM/ERS의 변화는 화면의 반올림보다 작을 수 있으나 retention과 고-Nt 민감도 검사는 구분한다.

## 검증과 남는 한계

`tests/audit-regressions.test.mjs`에 rate 적분, 저전압/시간 민감도, HK depth,
에너지 정합, fingerprint, stale metric, Pareto, 미달 표시, 후보 rebasing,
progressive cancellation 및 실제 React handler/effect의 적용→저장→메뉴 이동 경로를 추가했다.
TOX VM render/bridge 검사에는 경량 snapshot, 목표 미달, footer와 동일 재순위 물리를 포함했다.
기존 전체 suite는 random 10,000×3, coarse/refine 다양성, planar/cylinder, 독립 HTML,
동일 입력의 네 Lab engine 일치와 build/Worker 검사를 포함한다.

최종 실행에서 74개 중 73개가 통과했고 독립 HTML 검사의 구형 v3 문자열만 실패했다.
해당 assertion을 현재 공통 엔진 상수와 비교하도록 수정한 뒤 독립 HTML 검사 2개를
재실행하여 모두 통과했다. 제품 코드는 이 재실행 사이 변경하지 않았다.
따라서 74개 검사 항목의 통과를 확인했으며 TypeScript 검사와 배포용 build/Worker 검증도 통과했다.

이번 작업은 코드·실행 회귀 검사다. 모든 브라우저/화면 폭의 시각 검사나 실측/TCAD calibration이 아니다.
기존 JSON은 raw profile/anchors를 유지하고 새 엔진으로 재평가해야 한다. 따라서 KPI/순위가 바뀔 수 있다.
브라우저 저장과 Package의 범위, 다른 PC 실행 방법은 README와 실행 가이드를 따른다.
검증 당시 출처가 확인되지 않은 MutationObserver 로그는 원인을 추정해 패치하지 않았다.
