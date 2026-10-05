# EOT·ERS 공간 분포·MW 목적함수·게이트 재주입 — 2026-09-25

대상: ONOA Layer Engineering. Stack Atlas 제외.
기준 커밋: `afdcad39494954360819ce747cd9a96748748fe0`.
변경 후: `onoa-workbench/2.3.0`, 공통 엔진 `ctf-shared-local-bin-transient-wkb/v6`.

## 적용 범위

네 Lab, Project, Candidate Library, ONOA Composer/Fine Tuner, TOX adapter와 독립 HTML은
같은 엔진을 사용한다. Lab layout/graph/CSS를 따로 만들지 않았다. Project/Library의
공통 KPI 카드에는 실제 Memory Window를 추가했다.

## 1. EOT 두 값의 의미

- **Planar EOT**: 기존 `equivalentSiO2Nm = 3.9 Σ(t/k)`. profile layer의 k는
  harmonic effective k이므로 조성이 다른 bin도 반영한다. 기존 데이터 필드의 의미를 유지한다.
- **Effective EOT**: 새 `effectiveEotNm = ε₀ × 3.9 / Cchannel` (nm 변환 포함).
  cylinder에서는 `3.9 Rchannel Σ[ln(rout/rin)/k]`이다.
- Planar에서는 두 값이 같다. Cylinder에서는 같은 stack이라도 반경이 작아질수록
  채널 면적당 C가 커지고 effective EOT가 작아진다.
- 이는 **채널 표면 면적 기준의 평판 환산 전기적 두께**다. 같은 반경의 실제 SiO₂
  shell 두께나 물리적인 막 두께와 같다고 해석하면 안 된다.

기본 Reference stack의 계산 예(설정/선택 후보가 다르면 값도 달라진다):

| Geometry / Rchannel | Planar EOT | Effective EOT |
| --- | ---: | ---: |
| Planar | 16.6750 nm | 16.6750 nm |
| Cylinder / 10 nm | 16.6750 nm | 9.2603 nm |
| Cylinder / 55 nm | 16.6750 nm | 14.2416 nm |

네 Lab의 Effective C 보조 정보와 ONOA 후보 설명에서 둘을 함께 표시하며 JSON 메트릭에 보존한다.

## 2. ERS: 소스 방향과 국소 전하

이전 코드의 `distributeTransientCharge(..., 'hole')` 분기는 실제 ERS 경로에서 호출되지
않았다. 그 한 줄만 뒤집지 않고 scalar ERS를 공통 1 Å bin의 signed 전하로 바꾸었다.

- 채널 정공은 channel 방향, 게이트 전자는 gate 방향의 capture kernel을 사용한다.
- 물성·trap capacity·capture weight도 반영한다. 소스 방향만으로 최종 charge centroid가
  항상 특정 계면에 있어야 한다고 강제하지 않는다.
- 전하는 channel-area sheet charge와 local coupling으로 환산한 ΔVth 기여량을 사용한다.
- 같은 bin에서 e/h가 만나면 즉시 국소 재결합한다고 근사한다. 서로 다른 위치의 양·음
  전하는 유지된다. 전자 하나가 방출되는 것을 정공 하나 생성으로 처리하지 않는다.
- ISPE는 bin별 signed 전하를 다음 pulse로 넘긴다. 합계만으로 매번 공간 분포를 초기화하지 않는다.
- 전자/정공 sheet charge와 centroid를 diagnostics에 출력한다. 좌표 원점은 channel/TOX 계면.
  해당 carrier가 없을 때 centroid는 0이 아닌 null/—이다.

고정 rates에서 각 bin의 signed 상태 q(전자 +, 정공 −):

```text
dq/dt = Ge (1 − max(q,0)/Ce)
      − Gh (1 − max(−q,0)/Ch)
      − be max(q,0)
q ∈ [−Ch, Ce]
```

Ge/Gh는 같은 단위의 공급률이며 Ce/Ch는 각각의 국소 전하 용량이다.
q의 부호별 선형 ODE를 지수함수로 정확히 풀고 0을 통과하면 남은 시간을 반대 branch에서
푼다. 긴 pulse에서도 수만 개의 시간 step을 추가하지 않는다. 외부 12 step을 유지하며
예측 전하 변화가 전체 용량의 3%를 넘는 구간만 최대 18회 bounded implicit endpoint-field
보정을 수행한다. PGM solver는 변경하지 않았다.

## 3. ERS 게이트 전자 재주입

HK BOX → SiO₂ BOX → Trap 방향 WKB barrier를 실제 조성별 CBO와 국소 전압강하로 적분한다.
전압분배는 planar/cylinder의 동일 electrical length를 사용한다.

```text
φ(z) = max(0.05 eV, local CBO(z) + gateElectronBarrierOffsetEV)
Sgate = 10.246 ∫ sqrt(mrel × max(φ(z) − potential(z), 0)) dz[nm]
Jgate = scale × areaRatio × 1.54e−6 Fgate² / (mrel × φgate) × exp(−Sgate)
```

Fgate는 V/cm, Jgate는 채널 면적 기준 A/cm²다. Cylinder의 gate/channel 면적비를 반영한다.
WKB exponent 위에 별도 FN exponent를 중복 곱하지 않는다. 단일 삼각 장벽에서 FN action으로
환원되는 것을 테스트한다. Jgate/Q를 µs 단위로 변환한 뒤 gate-side capture weights로 배분한다.

Project의 **ERS gate injection · compact model**:

| 설정 | 기본값 | 의미 |
| --- | ---: | --- |
| Gate barrier offset (ΦM−χSi) | 0.65 eV | Si 기준 CBO에 더하는 effective gate offset |
| Gate electron effective mass | 0.5 m₀ | gate-side WKB와 FN형 prefactor에 사용 |
| Gate injection scale | 1 | 공급 강도. 0은 재주입을 끈 비교 실험 |

이 값들은 특정 gate 공정의 실측 calibration 값이 아니다. 임의 계면 dipole을 자동으로
생성하거나 모든 stack의 ERS에 일률적인 penalty를 주지 않는다. 막 장벽이 높으면 gate
유입은 거의 없고, 낮고 얇은 blocking stack에서는 정공과 경쟁하며 소거를 억제할 수 있다.
기존 channel-hole 주입률과 BOX electron escape는 경험적 compact 식을 유지하므로
표시된 supply를 검증된 실제 terminal leakage로 읽으면 안 된다. PF/TAT, carrier energy
distribution, 공간 Poisson/continuity, lateral/inter-cell inversion은 구현하지 않았다.

**Retention은 여전히 PGM 직후 상태 기준**이다. ERS centroid를 계산한다고 시간 의존
retention 재분포까지 구현한 것은 아니다. Gate 재주입은 PGM/retention 결과를 직접 변경하지 않는다.

## 4. 평가 목적함수 선택

Project → Target conditions → Charge score objective:

- 기본 `pgm`: 기존 PGM ΔVth 목표(기본 +5 V) 유지.
- 선택 `window`: `memoryWindowV = fixedPgmDeltaVthV − fixedErsDeltaVthV`,
  기본 MW 목표 6 V.
- PGM/ERS target 도달 전압, retention이라는 다른 평가 축은 그대로다.
- 네 번째 weight의 호환 필드명 `weights.mw`는 유지하지만 UI는 현재 선택된 실제 의미를 표시한다.
- `mw0V`는 PGM 직후 ΔVth이며 retention의 기준이다. 이를 실제 MW로 덮어쓰지 않는다.
- 공통 score, screening normalization, diversity 후보의 성능 축, Pareto, Fine Tuner,
  Library 재평가에 같은 선택을 적용한다. 형상 다양성 선택 비율은 변경하지 않았다.
- TOX도 full MW와 PGM 값을 별도로 보존한다. 기존 JSON의
  `dtoxInitialMemoryWindowV` 호환 필드는 PGM 값을 유지한다.
- Project 조건을 바꾸면 완료 TOX 결과는 보존하고 재평가 필요로 표시한다.
  재평가 전에는 옛 조건 후보와 새 조건 random/refinement 후보를 혼합하지 않는다.
  재평가 후에는 새로 평가한 retained seeds에서 이어가며, stale raw 평가 cache는 버린다.

## 검증 범위

최종 검증 기록(2026-09-25): 전체 111개 항목 실행에는 약 34분이 소요되었다.
110개가 통과했고, 기존 Project 구조 검사의 4개 카드/30개 입력 기대값만 새 ERS 카드와
3개 입력칸을 반영하지 못했다. 이를 5개 카드/33개 입력으로 갱신하면서 gate 설정의
기본값과 실제 변경 handler 검사도 추가했다. 이후 관련 18개 물리·UI·render 검사가
모두 통과했다(실패/skip 0). 이 마지막 변경은 카드 식별 클래스와 테스트 기대값뿐이며,
대규모 탐색에 사용하는 물리 코드는 전체 실행 때와 같다.

전체 실행에는 3개 Lab 각각 10,000 random 후보(합계 30,000개), 각각 3개 seed ×
2,000 refinement, 통합 engine/adapter, tuner, Library, 저장·복구와 standalone 검사가
포함된다. TypeScript 검사와 최종 production build/Worker 검증도 통과했다.

추가 회귀 검사: 두 EOT의 일관성, 원통/graded profile, 국소 bipolar 해의 시간 분할과
전하 중화, 명시적 주입 방향, FN 극한, 낮은 gate 장벽의 소거 억제, 1 ns–10 s ERS
국소 용량/유한성, 12/48 step 비교, ISPE 상태 누적, MW score/Pareto/screening,
TOX adapter 및 Project/Package/snapshot 보존.

```sh
node --test tests/ers-eot-objective.test.mjs
npm run typecheck
npm test
```

수학적·소프트웨어 회귀 검사이지 TCAD/실측과의 정량 검증은 아니다.
50개의 uniform TOX 평가를 같은 Node 프로세스에서 비교한 소규모 측정은
v5 약 954 ms, v6 약 1,969 ms였다. 실행 환경·후보에 따라 달라지며 전체 탐색 시간의
보장값은 아니다. 시간 step 폭발 대신 1 Å 공간 ERS 비용이 추가된다.

응답성 보완: 3개 React Lab의 전체 ISPP/ISPE는 보이는 sweep 탭에서만 계산하고,
동일 stack/Project 결과를 재사용한다. 재평가 물성 grid 캐시는 최근 4개로 제한한다.
이전 WeakMap은 보관 후보의 stack이 살아 있는 동안 모든 후보의 bin grid도 유지했다.
캐시 제거 전후 동일 후보의 전체 metrics가 일치하는 회귀 검사를 추가했다.

실제 localhost 화면에서 Project의 MW 카드/게이트 입력란과 네 Lab의 공통 EOT 표시를
확인했다. Planar에서는 16.68 / 16.68 nm, Cylinder 55 nm에서는 16.68 / 14.24 nm로 표시된다.
숨겨진 Lab이 매번 전체 sweep을 계산하던 비용을 제거한 뒤, MW 선택 시 목표 6 V,
weight의 Memory Window 표시와 점수 변경을 브라우저에서 확인했고 기본 PGM 모드로 복원했다.
HK BOX의 0–30 V ISPP/ISPE 그래프와 gate 공급/정공 centroid 설명도 확인했다.
추가 UI 회귀 검사는 실제 React handler의 목표 변경·저장 및 숨긴 sweep의 지연 계산,
동일 조건 재사용·조건 변경 시 무효화를 실행한다. DOM/Canvas render smoke, 공통 adapter,
standalone 생성, production build와 Worker 검사도 포함한다.

별도 발견: Windows의 `npm run start`는 현재 vinext 정적 파일 cache가 `path.relative`의
역슬래시 경로를 URL 경로로 정규화하지 않아 `/assets/...js`를 404로 반환한다.
생성된 파일 자체는 존재한다. 이번 물리 변경에서 의존성 코드를 수정하지 않았으며,
Windows에서는 `npm run dev` 또는 독립 HTML을 사용한다. Sites Worker 배포와는 별도 경로다.

## 물리 근거와 범위 구분

- [Kim et al., JJAP 49, 084301 (2010)](https://snu.elsevierpure.com/en/publications/programerase-model-of-nitride-based-nand-type-charge-trap-flash-m/)
  : ONO 전계·터널링·포획 전하를 함께 고려하는 P/E 접근의 근거. 이 구현이 해당 논문의
  무피팅 정량 일치를 재현한다고 주장하지 않는다.
- [Kim, Yoon & Choi (2018), FN 분석식](https://link.springer.com/article/10.1186/s11671-018-2645-8)
  : 유효질량/장벽을 포함한 FN형 공급 prefactor 참고. 논문의 AlN/GaN 물성값을
  ONOA gate 재료의 calibration 값으로 사용하지 않았다.

고차원 TCAD나 calibration mode 확장은 이번 범위가 아니다. 실측 gate work function,
계면 장벽, 양방향 주입 데이터가 확보되면 위 세 파라미터와 channel-hole 경험 계수를
함께 검증하는 것이 다음 개발 단계다.
