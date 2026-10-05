# 공통 CTF 엔진 통합 — 2026-09-09

이 문서는 v3 / 2.0.0 통합 당시 기록입니다. 이후 v4 / 2.1.0의 시간 적분·HK binding·
band 일관성 및 workflow 수정은 [2026-09-17 개선 기록](audit-fixes-2026-09-17.md)을 함께 참조하세요.
v5 / 2.2.0의 긴 pulse 안정화·retention 온도 변경은 [2026-09-24 리뷰](extreme-condition-review-2026-09-24.md)에 있습니다.

## 결정과 범위

기존 TOX의 local-band WKB 개념과 기존 full-stack 고정밀 transient 경로를
`lib/onoa-core.js` 한 곳으로 통합했다. TOX HTML에 중복되었던 물리 함수 28개를 제거했다.
`lib/tox-legacy-adapter.js`는 입력/화면/export schema 변환 전용이며 독립 방출식이나
PGM/ERS 계산기가 아니다. `public/ctf-engine.js`는 동일 소스에서 빌드한 IIFE다.
React 및 독립 HTML도 같은 소스를 사용한다. 생성물은 직접 편집하지 않는다.

Model version `onoa-workbench/2.0.0`, engine `ctf-shared-local-bin-transient-wkb/v3`.

## 수치 정의

- 거리 nm, 전계 MV/cm, 전하량 cm⁻², Ceff F/cm², 에너지 eV, pulse µs.
- Profile은 1 Å 간격으로 저장한 평균화 조성이다. 현재 material quadrature는 해당 sample을
  균일 cell로 배분한다(dz=t/N). 원자별 물리나 정확한 nodal finite-element 해석이 아니다.
- Planar electrical length는 dz/k, cylinder는 Rchannel·ln(rout/rin)/k.
  Cylinder cell 체적은 `(rout²−rin²)/(2Rchannel)`로 channel 면적에 환산한다.
- Local charge coupling은 cell 중심부터 gate까지 남은 electrical length의 비율이다.
  `ΔVth = q/Ceff · Σ(Ni · Wi)`. TOX/Trap/SiO₂ BOX/HK BOX 전하를 모두 합산한다.
- TOX 주입 action은 `10.246 sqrt(m*/m0) ∫ sqrt(max(barrier−potential,0)) dz`.
  구간 내 선형 장벽의 해석적 적분을 사용하므로 turning point 이후 금지구간은 0이다.
  전자 CBO, 정공 VBO−0.65 eV를 사용한다. 0.65 eV 보정과 dose prefactor는 경험계수다.
- PGM/ERS는 12 substep. 전하 포획, 유한 용량, compact field feedback, BOX escape를 적용한다.
  이는 완전한 self-consistent Poisson/continuity/phonon transport solver가 아니다.
- ERS KPI는 PGM 초기 상태에서 소거 후 `electronV−holeV`이다. 과거 회복량의 음수를
  signed ΔVth처럼 사용하던 혼동을 제거했다. Hole capacity는 물리 Nt/체적/가중치로 결정하고
  사용자 target에 종속시키지 않는다.
- ISPP actual/capacity-only/no-back 곡선은 각각 별도 pulse 이력을 같은 함수로 계산한다.
  0 V는 unpulsed 상태이며 exact voltage ceiling을 포함한다.
- Retention의 t0는 programmed-state ΔVth. `mw0V`라는 과거 필드명은 호환성 목적으로 유지하며
  `memoryWindowV`는 실제 PGM−ERS 차이다.

## 무엇이 물리식이고 무엇이 보정식인가

전압분배, 면적 환산, charge weighting, local WKB integral은 구조/장벽에 기반한다.
Injection dose prefactor, occupancy 분배, charge-feedback 계수, BOX escape action scale,
WL/TAT penalty, retention index와 logistic envelope는 **semi-empirical compact 항**이다.
Trap/TOX binding은 PGM 저장전하로 가중한다. Nt/Et를 바꾸면 공통 포획/유지 특성이 바뀐다.
SiO₂ BOX trap density는 defect anchor의 electron 0.18, hole 0.12 배인 effective density다.
TOX hole density는 electron density의 0.5 배인 effective anchor다. 측정된 보편 상수가 아니다.

Local WKB 통합 후 기본 thick BOX/HK stack에서는 짧은 channel/TOX escape 경로가 더 작다.
따라서 같은 trap profile을 뒤집었을 때 channel 가까이에 저장된 charge가 더 불리할 수 있다.
WL 쪽이 항상 불리하다는 고정 가정 대신 실제 두 경로 action과 charge centroid를 비교한다.

초기 통합 검토 중 uncalibrated Poisson/WKB/방출 kernel도 시도했으나, 고전계에서 PF/direct
escape를 적용했을 때 과도한 전하 소거가 발생하여 제품 기본 엔진으로 채택하지 않았다.
검증되지 않은 방출식을 추가하는 대신 공통 compact 경로와 한계를 명확히 했다.
절대적 '최고 정확도'나 TCAD 동등성은 주장하지 않는다.

Retention 곡선은 10 s와 10년 KPI를 통과하는 monotone cumulative-hazard 보간이다.
TOX retained-density 그래프는 같은 full-stack envelope를 local PGM charge에 적용한 시각화다.
독립 local lifetime이나 시간에 따른 centroid 이동이 아니다. 전극별 rate/current 미계산값은
null로 내보낸다. 이전 TOX의 fast fraction, attempt frequency, effective mass, capture length,
occupancy ceiling, gate TAT/retention bias와 별도 screening/action scale 입력은 호환 자료에만
남기고 실행 UI에서 제외한다. capturePct는 기존 dose-scale 호환 입력으로 유지한다.

## Screening / 저장 자료

전압 절감, retention, programmed-state ΔVth를 같은 min/max 규칙으로 정규화한다.
WL retention 비용도 네 Lab에서 동일하게 적용한다. Profile RMS/형태 다양성과 seed generation,
random 10,000개 기능은 보존한다. Score는 비교 pool의 정규화 범위가 다르면 달라질 수 있다.
동일 입력/물리 metric/정규화 범위일 때 score는 일치해야 한다.

Project/Library/Tuner의 evaluateStack도 고정밀 경로를 호출하므로 빠른 별도 결과가 없다.
Library package는 이전 수치를 신뢰하지 않고 raw stack으로 재계산한다. 기존 TOX screening JSON은
profile을 보존하고 engine version이 다르면 완료 결과 재평가를 요구한다.
N-band 표는 Project reference에 반영하고 저장 후보의 자체 anchor snapshot은 보존한다.

## 검증 기준

`tests/engine-unification.test.mjs`는 planar/cylinder, uniform/nonuniform stack에 대해
TOX adapter와 공통 evaluator의 KPI·target·sweep·retention 동등성을 검사한다.
네 층 charge 합/KPI 일치, Nt/capacity 한계, target 변경의 물리 독립성,
Library/package 재계산, 0 V 무주입도 검사한다. 기존 regression suite와 build/Worker 검증을 함께 수행한다.
이는 software consistency 검사이며 물성이나 실험 결과에 대한 calibration 검증은 아니다.

## 향후 연구 방향 — 개발 문서 전용

Calibration mode는 후속 개발이다. 실제 PGM/ERS transient 및 온도별 retention을 이용해
prefactor·trap binding·BOX escape 보정값을 식별해야 한다. 필요하면 multiphonon emission,
drift/retrapping, contact supply, 에너지 분포를 단계적으로 도입하되 screening 비용과 식별 가능성을
함께 평가한다. 데이터 없이 임의의 복잡한 trap 모델을 추가하지 않는다.

아래 문헌은 기전 검토용이며 본 compact 계수의 직접 측정 근거가 아니다.

- [Modeling of gate-all-around charge trapping SONOS memory cells (2010)](https://www.sciencedirect.com/science/article/pii/S0038110110001437)
- [An analytical retention model for SONOS nonvolatile memory devices in excess electron state](https://www.sciencedirect.com/science/article/pii/S0038110104002400)

기존 `lab-audit-2026-09-08.md`, `sweep-boundary-2026-09-09.md`의 별도 엔진 설명은 당시 이력이다.
현재 동작 정의는 이 문서와 공통 소스를 우선한다.
