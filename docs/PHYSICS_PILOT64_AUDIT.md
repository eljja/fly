# 첫 64회 실험의 물리 입력 감사

초기 `physics_pilot64`는 candidate 매개변수 hash로 중복을 제거했다. 그러나 N height=0인 경우 peak 위치/폭/skew는 N 배열을 바꾸지 않아 동일 native stack/project가 재평가됐다. 36 arm 전체의 동일 물리 입력 중복은 64개이며 FlyWire arm 평균5.1667개, 재배선 평균5.5개였다. 전체 HV는 반복점 때문에 직접 증가하지 않지만 목표 만족 수와 prequential 검증은 과대집계될 수 있다. 따라서 이 결과를 최종 성능 증거로 사용하지 않는다.

[원시 감사](physics_pilot64/physical_input_audit.csv)와 당시 데이터/1,152후보 설명은 보존한다. `physics_unique64`는 원본 계산기에 전달되는 6개 설계변수+N 배열을 canonical 입력으로 만들고 SHA로 제거한다. 이미 학습한 물리 입력은 검증에서 제외하는 방어 검사도 추가했다. 0 높이 peak alias, nonzero peak 구별, 중복 입력의 검증 제외를 테스트한다. 같은 seed/graph/예산으로 다시 실행한다. 물리 수식은 변경하지 않는다.

동일 API invocation 예산과 unique 입력을 arm 내에서 관리한다. graph와 무관한 대조군의 두 graph 반복은 여전히 독립 표본이 아니며, 원본 4개 입력 cache의 내부 transport recomputation 수와 API invocation 수는 구분한다.
