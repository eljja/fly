# FlyFlash: FlyWire를 이용한 flash 후보 선택 실험

빈 저장소에서 시작한 독립 연구 모듈입니다. **기존 flash/DTOX 계산기는 이 저장소에 없습니다.** FN/DT/PF/TAT 식을 대신 만들어 정답으로 취급하지 않습니다. 실제 연구는 외부 compact model 또는 TCAD 계산기를 어댑터로 연결한 뒤 실행합니다.

현재 실행 가능한 것은 CPU/GPU 후보 선택기, 대조군, 평가 예산 관리, 중단 재개, 후보별 설명 및 반례 실험입니다. 오프라인 smoke run은 명시적인 **비물리 테스트 평가기와 합성 그래프**를 사용합니다. [실제로 실행한 결과](docs/SMOKE_RESULTS.md)를 확인하세요.

## Windows PowerShell 설치

Python 3.10 이상을 사용합니다. 코드가 GitHub에 있는 경우:

```powershell
git clone https://github.com/eljja/fly.git
Set-Location fly
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-cpu.txt
```

CPU smoke run은 NumPy/SciPy/Pandas만 있으면 됩니다. 실제 feather 읽기, TPE 비교, PyTorch를 사용하려면:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flyflash doctor
```

CUDA를 사용하려면 [PyTorch 공식 설치 선택기](https://pytorch.org/get-started/locally/)의 Windows·Pip·GPU 드라이버에 맞는 명령으로 torch를 설치하세요. torch 설치 자체가 CUDA 지원을 보장하지 않습니다. `doctor`가 GPU 이름/VRAM, PyTorch 버전, CUDA 가용성을 별도로 보고합니다. CUDA가 없으면 CPU에서 학습합니다. CUDA OOM이면 배치를 줄여 CPU로 재학습하며 사건을 checkpoint에 기록합니다. 비교 도중 그래프 크기를 바꾸지 않습니다.

기본 256노드·작은 채널 수는 제시된 Windows RAM 64 GB / GPU VRAM 8–16 GB에서 시작하기 위한 설정입니다. 실제 실행 속도와 메모리는 계산기에 따라 달라집니다. 전체 초파리 뇌 시뮬레이션을 수행하지 않습니다.

## 실제로 수행한 smoke run

```powershell
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
.\.venv\Scripts\python.exe -m flyflash run --config configs/smoke.json
.\.venv\Scripts\python.exe -m flyflash explain --run runs/smoke
.\.venv\Scripts\python.exe -m flyflash report --run runs/smoke
```

세 명령을 한 번에 실행하려면 `powershell -ExecutionPolicy Bypass -File scripts/Run-Smoke.ps1`를 사용할 수 있습니다. 지도 PNG를 만들려면 matplotlib 설치 후 `.\.venv\Scripts\python.exe -m flyflash visualize --run runs/smoke`를 추가로 실행하세요.

기존 `runs/smoke`가 있으면 덮어쓰지 않습니다. 이어하기:

```powershell
.\.venv\Scripts\python.exe -m flyflash run --config configs/smoke.json --resume
```

의도적인 중단 및 재개:

```powershell
.\.venv\Scripts\python.exe -m flyflash run --config configs/smoke.json --stop-after 8
.\.venv\Scripts\python.exe -m flyflash run --config configs/smoke.json --resume
```

`--stop-after`는 각 비교 실행의 총 평가 수입니다. 첫 명령은 아직 없는 결과 폴더에서 사용하세요. 별도 실험에는 JSON의 `output`을 새 경로로 바꾸세요. Ctrl+C 이후도 같은 config의 `--resume`로 이어갑니다. 원자적으로 저장 완료한 결과만 복구하며, 중단 당시 진행 중이던 계산 호출은 다시 필요할 수 있습니다.

## 공식 FlyWire 데이터

출처: [Zenodo DOI 10.5281/zenodo.10676866](https://doi.org/10.5281/zenodo.10676866), 버전 783의 **proofread_connections_783.feather**만 사용합니다. `flywire_synapses_783.feather`는 내려받지 않습니다.

```powershell
.\.venv\Scripts\python.exe -m flyflash download --directory data
```

공식 API 메타데이터의 크기·체크섬으로 검증하고 SHA-256 및 provenance sidecar를 저장합니다. 이미 다운로드한 파일도 검증합니다. 네트워크가 막히면 다른 환경에서 공식 파일을 확보하고 로컬 경로를 전달하세요. 다운로드 도구가 생성한 `.provenance.json`도 함께 옮기면 공식 체크섬 검증 상태를 보존합니다.

검증 sidecar가 없는 로컬 파일은 출처 미검증으로 기록합니다. `require_official_checksum: false`로 로컬 탐색을 허용할 수 있지만, 그 실행의 파일명만으로 공식 데이터임을 주장하면 안 됩니다.

## 실제 물리 엔진 연결 및 연구 run

1. `user_flash_adapter.example.py`를 `user_flash_adapter.py`로 복사합니다.
2. `describe`, `validate`, `evaluate`에서 기존 엔진을 호출합니다. [정확한 계약과 단위](docs/ORACLE_CONTRACT.md)를 따릅니다.
3. 실제 계산기의 허용 변수, N 농도 단위/상한, 프로파일 방향, trap 정의, 반경, PGM/ERS 펄스, retention 시간/온도, 평가 지표와 목표를 schema에 기입합니다.
4. 설정을 복사하고 output 및 예산을 지정합니다. 예시 연구 예산은 15개 seed/graph 조합 × 6종 × 128회 = 11,520회 논리 평가, 공통 초기점 재사용 후 9,480회 실제 호출입니다. 설명 호출은 별도입니다.

```powershell
Copy-Item user_flash_adapter.example.py user_flash_adapter.py
Copy-Item configs/research.example.json configs/research.json
# 어댑터와 설정을 실제 엔진에 맞게 편집한 뒤 실행
.\.venv\Scripts\python.exe -m flyflash run --config configs/research.json --connections "D:\datasets\proofread_connections_783.feather"
.\.venv\Scripts\python.exe -m flyflash explain --run runs/research_001
.\.venv\Scripts\python.exe -m flyflash report --run runs/research_001
.\.venv\Scripts\python.exe -m flyflash run --config configs/research.json --connections "D:\datasets\proofread_connections_783.feather" --resume
```

설정의 `expected_evaluation_seconds`가 있으면 실행 전에 예상 호출 수·시간을 출력합니다. 값이 없으면 추정 불가를 명시하고 공통 초기점에서 측정한 평가 속도로 남은 시간을 추정합니다. 이 시간은 물리 엔진 호출만 포함하며 모델 학습 시간을 포함하지 않습니다.

## 구조와 비교 기준

- `flyflash/oracle.py`: 기존 물리 엔진 계약, 유효성 검사, 단위와 개별 성능 출력.
- `flyflash/space.py`: 스키마 기반 변수 및 1 Å DTOX 프로파일 복원. 프로파일을 N 상한에 맞춰 몰래 clipping하지 않습니다.
- `flyflash/graph.py`: 방향 그래프, 연결된 256–512노드 유도 부분 그래프, `log1p(syn_count)` 정규화, 정확한 노드별 입·출력 차수 보존 대조군.
- `flyflash/models.py`: 입력 투영 → 고정 방향 배선에서 2–3회 전달 → 평균 풀링 → 다중 지표 회귀, bootstrap/학습 시드 ensemble 불확실성. NumPy 역전파 및 선택적 PyTorch/CUDA.
- `flyflash/search.py`: Sobol, 우수점 주변 변이, DTOX 프로파일 변이, 불확실성 기반 후보 선택, 평가/재학습, 동일 예산 대조군.
- `flyflash/explain.py`: PGM/ERS/전자 retention/정공 retention별 IG, 입력 변화·상호작용, 뉴런/연결 활성, 경로 차단, 무작위 차단 대조, 별도 예산의 엔진 변화 대조.
- `flyflash/metrics.py`: 고정 reference/scale의 정확한 Pareto hypervolume.

MLP는 그래프 모델과 비슷한 학습 파라미터 수로 맞춥니다. 무작위 그래프는 노드별 입·출력 차수와 연결 수, 시냅스 수의 전체 분포를 보존하지만 노드별 가중 강도는 보존하지 않습니다. 시냅스 수나 뉴런 활성은 flash 물리량으로 해석하지 않습니다.

대조군은 MLP/재배선 그래프/새로 작성한 일반 coarse-refine/Sobol/Optuna TPE입니다. 기존 coarse-refine 엔진은 제공되지 않았으므로 재현했다고 주장하지 않습니다. smoke 설정에는 Optuna가 없어 TPE가 **명시적으로 포함되지 않습니다**. 실제 연구 설정에는 TPE를 포함하며, 미설치이면 실패하고 조용히 생략하지 않습니다.

공통 초기점은 seed별로 실제 계산 한 번만 수행하고 모든 비교 실행의 예산에 동일하게 청구합니다. 이후 중복 후보는 각 실행 내에서 제거합니다. 초기점·오류 호출·실제 호출·설명 호출을 분리 기록합니다. 검증 오차는 평가 **이전** 예측으로 계산하며 학습에 쓴 결과를 새 검증 데이터라고 재평가하지 않습니다.

## 결과 파일

각 실험 폴더에 config/schema/manifest, 그래프 ID·출처·체크섬·seed, 공통 초기점, 실행별 결과 JSON/CSV, 가능하면 Parquet, 모델 NPZ checkpoint, 결과표, 설명과 지도 CSV를 저장합니다. JSON에는 후보·1 Å 프로파일·각 성능·제약 위반·사용 가능한 원시 중간값이 포함됩니다.

manifest에 실험 소스 파일의 SHA-256과 패키지 버전도 저장합니다. 설정·어댑터·선언된 엔진 파일·실험 소스가 바뀌면 재개를 거부합니다. 변경한 코드로 새 실험을 시작하려면 output을 새 폴더로 지정하세요.

설명 결과는 `interpretation/variable_performance_map.csv`, `network_path_map.csv`, `physical_mechanism_map.csv`, `counterexamples.csv`, `explanation_stability.csv`입니다. 경로를 차단해도 예측 변화가 임계값 이하면 `important_in_model=false`로 저장합니다. IG는 모델의 연관이고, 실제 엔진 변화 검증과 독립 TCAD/실측 검증은 다른 증거 수준입니다. 엔진이 제공하지 않는 전계·장벽·trap 점유율 등을 임의 계산으로 채우지 않습니다.

## 검증 및 연구 근거

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

수치 미분과 역전파의 일치, 실제 학습, 체크포인트, 방향성, 1 Å 경계, 차수 보존, 알려진 hypervolume, 중단 재개 시 후보/예측/모델의 동일성을 검사합니다. [물리 모델과 논문/TCAD 역할](docs/MODEL_STRATEGY.md), [초기 저장소 감사와 남은 연결 지점](docs/REPOSITORY_AUDIT.md)을 참고하세요.
