# 논문, compact model, TCAD의 역할

권장 기본 구성은 **논문으로 근거를 정한 compact model을 반복 평가기로 사용하고, TCAD와 실측으로 상위 후보 및 반례를 독립 검증**하는 것입니다. 후보 선택기의 배선 효과를 보려면 평가기, 재료 파라미터, 조건, 예산을 모든 선택기에서 같게 유지해야 합니다.

논문의 특정 그래프/최적점은 임의 적층 구조나 N 프로파일의 평가 함수가 아닙니다. 논문은 밴드 오프셋, 유효질량, dielectric constant, trap 에너지/밀도/포획률, N 의존성, 온도/시간 조건의 근거와 허용 범위를 정하는 데 사용합니다. 서로 다른 재료·공정·측정 조건을 혼합하면 일관된 oracle이 되지 않습니다. 인용문마다 대상 구조·조건·단위·추출법·불확실성·채택 여부를 기록하세요. 근거가 없으면 임의 상수로 메우지 않습니다.

compact model은 반복 탐색의 속도와 일관성에 유리하지만, retention과 trap coupling이 검증되지 않으면 높은 점수는 그 모델 내부의 결과입니다. 특히 DTOX N 농도→장벽/유전율/trap 변화가 실제 근거 없이 가정되면 탐색기가 그 가정의 취약점을 찾을 수 있습니다. 원통형 electrostatics, PGM/ERS의 비대칭, 전자/정공 retention, self-consistent charge/trap feedback의 적용 범위를 먼저 정해야 합니다.

TCAD는 더 자세한 electrostatics/transport를 다룰 수 있으나 물성·trap·transport calibration이 없으면 자동으로 정답이 되지 않습니다. TCAD 도구 라이선스, 입력 deck, mesh·solver 수렴 기준, 동일 pulse/temperature/geometry가 필요합니다. compact model이 고른 최고점뿐 아니라 실패점, 제약 경계, N 피크 이동 반례도 검증하세요. 후보 선택 비교의 탐색 예산과 TCAD 검증 예산은 따로 기록합니다.

## 물리식의 출발점으로 참고할 고전 문헌

- Fowler & Nordheim (1928), *Electron emission in intense electric fields*, DOI [10.1098/rspa.1928.0091](https://doi.org/10.1098/rspa.1928.0091): FN 계열의 출발점. 특정 DTOX 적층에 대한 검증 근거는 별도로 필요합니다.
- Simmons (1963), *Generalized Formula for the Electric Tunnel Effect between Similar Electrodes Separated by a Thin Insulating Film*, DOI [10.1063/1.1702682](https://doi.org/10.1063/1.1702682): 터널링 근사와 적용 조건 참고.
- Frenkel (1938), *On Pre-Breakdown Phenomena in Insulators and Electronic Semi-Conductors*, DOI [10.1103/PhysRev.54.647](https://doi.org/10.1103/PhysRev.54.647): field-assisted trap emission의 출발점.

이 문헌 목록은 실제 gate stack 파라미터를 제공하는 calibration 표가 아닙니다. TAT는 선택한 재료와 엔진의 모델을 별도로 명시해야 하고, SRH recombination을 곧바로 flash TAT 식이라고 대체하면 안 됩니다. 현재는 원본 ONOA/DTOX compact engine과 기존 material anchor를 변경 없이 보존해 연결했다. 이 anchor의 독립 calibration을 새로 수행하지 않았고 TCAD deck은 없다. 연결한 engine의 제공 범위는 [ONOA_ADAPTER.md](ONOA_ADAPTER.md)에 명시한다. 이 문헌을 인용했다는 이유로 원본 엔진의 모든 수식/계수가 검증됐다고 주장하지 않는다.

## 단계별 실험

1. 엔진 계약과 단위, 프로파일 방향, 제약, pulse/retention 조건을 고정합니다.
2. 대표 적층과 경계 후보에서 계산기 출력/중간값/시간을 점검하고 가능한 측정·TCAD 기준점을 비교합니다.
3. 동일 초기점과 예산으로 FlyWire/재배선/MLP/coarse-refine/Sobol/TPE를 여러 seed에서 비교합니다.
4. fixed reference HV, target_count, 개별 실제 성능, 평가 횟수, 경과시간, prequential 예측 오차를 함께 평가합니다.
5. 동일 probe 후보에서 변수군 설명의 안정성, 변수·연결·경로 차단 반례를 검사합니다. 뉴런 ID 자체에 flash 물리 역할을 붙이지 않습니다.
6. 상위점과 반례를 독립 TCAD/실측에 확인한 뒤만 물리적 개선을 주장합니다.
