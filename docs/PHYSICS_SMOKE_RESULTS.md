# 공식 FlyWire + 보존한 DTOX 물리 엔진: 24회 smoke

공식 Zenodo v783 connections와 기존 ONOA v6 engine을 사용했다. 예전 fixture 결과와 구분되는 실제 compact calculator 출력이다. 256노드 부분 그래프 두 개(5,821/4,280연결), seed 7/19/31, 6종, 실행별 24회 예산이다. 공통 초기 8점을 모든 arm에 동일하게 청구했고 총 864회 논리 평가/600회 실제 탐색 호출을 완료했다. 오류 호출 0회다. 실제 초기 호출은 평균 약 0.15–0.20초였다. 이후 원시 JSON 저장·학습·후보 생성 시간이 추가된다.

| 선택기 | 전체 HV 평균 | 재료 준비 HV 평균 | 목표 만족 수 평균 |
|---|---:|---:|---:|
| FlyWire | 2.287218 | 0.702042 | 3.67 |
| 재배선 | 2.514607 | 0.797339 | 4.00 |
| MLP | 1.783978 | 0.991297 | 0.33 |
| 일반 coarse-refine | 1.822410 | 0.479845 | 2.00 |
| Sobol | 0.936998 | 0.673202 | 0.00 |
| TPE | 1.813787 | 1.152748 | 0.67 |

전체 HV는 EBD를 원본과 같이 물질 개발 요구로 보존한 값이고, 재료 준비 HV는 해당 위반이 없는 후보만 포함한다. 정공 retention은 null로 제외해 네 지표를 사용한다. 목표 만족은 사용 가능한 모든 물리 목표를 만족하는 평가점 수다. window는 PGM/ERS와 상관된다.

FlyWire−재배선 HV는 평균 −0.227389이고 6조합 중 1조합에서만 이겼다. FlyWire가 생물학적 배선 덕분에 성능을 향상했다고 말할 근거가 없다. TPE의 재료 준비 HV가 더 높았으며, 높은 전체 HV가 제작 가능성을 보장하지 않는다. 그래프와 무관한 대조군의 반복 두 개는 같은 seed에서 동일하므로 독립 표본 6개로 해석하지 않는다.

FlyWire seed31/graph29의 목표 충족·재료 준비 후보 하나는 DTOX2 nm/trap9.7 nm/전자 trap60×10¹⁸ cm⁻³/SiO₂ BOX10 nm/Al₂O₃ BOX3 nm/radius491.785 nm에서 PGM13.5468 V, ERS9.5380 V, 10년 전자 retention86.8475%, window23.0847 V였다. 이는 원본 compact engine의 수치이며 실측/독립 TCAD 검증 값이 아니다. 전체 best는 다른 trade-off 후보일 수 있으므로 각 arm의 개별 결과를 함께 보존한다.

별도 해석 호출 19회, 변수 개입×phase 비교57개에서 방향 반례30개를 기록했다. 288개 경로를 실제로 차단했고 196개가 사전 효과 임계값을 넘었다. 이는 surrogate 내부의 효과다. 공통 probe의 top3 변수군 Jaccard 평균은 FlyWire0.5667, 재배선0.5689, MLP0.5022였다. 뉴런 ID를 trap/장벽에 대응시키지 않는다. 원시 중간값과 N 피크 이동 예시는 `docs/physics_smoke`와 원본 run에 보존했다. 독립 정공 retention/전류 전체 분해/TCAD는 제공 또는 수행되지 않았다.

smoke 후 단일 변수 개입이 다른 변수의 부동소수점 표현을 바꾸지 않도록 수정하고 별도의 64회 실험에서 재검증한다. 당시의 코드 스냅샷을 `runs/physics_smoke/source_snapshot`에 보존했다. 과거 run을 새 코드로 이어하면 SHA 검사에서 거부되므로 확장 실험은 새 폴더를 사용한다. 최신 재개 검증은 최신 64회 폴더에서 수행한다.

[상세 결과표](physics_smoke/report.md), [개별 최고 후보](physics_smoke/best_candidates.json), [지도와 반례](physics_smoke/counterexamples.csv), [엔진 입력/제공 한계](ONOA_ADAPTER.md).
