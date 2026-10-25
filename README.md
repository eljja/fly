# FlyFlash: FlyWire를 이용한 flash 후보 선택 실험

**비전공자용 설명 자료:** [논문형 보고서·발표·발표자 원고](docs/communication/README.md)를 제공합니다. 보고서는 14쪽, 발표는 본문 20장과 부록 4장이며 PDF와 편집 가능한 Word/PowerPoint가 있습니다. 2026-10-26 발표를 문제의식·직접 구현한 기능·구체적 성과·차별점 중심으로 개정하고 모든 페이지에 약자 풀이를 넣었습니다. 현재 결론은 “좋은 후보는 찾았지만 초파리 고유 배선의 우위는 확인하지 못했다”입니다.

빈 저장소에서 시작한 독립 연구 모듈입니다. **공식 FlyWire connections 파일을 검증했고, 기존 `eljja/dtox_engineering`의 ONOA/DTOX v6 엔진을 수식 변경 없이 연결했습니다.** [최종 실제 실험 결과](docs/PHYSICS_RESULTS.md)를 확인하세요. .gitattributes로 Windows에서도 LF를 보존해 원본 SHA 검사를 유지합니다. 원본 엔진은 `vendor/dtox_engineering`에 Git blob SHA가 검증된 스냅샷으로 보존합니다. [어댑터의 단위·조건·제약·제공 한계](docs/ONOA_ADAPTER.md)를 먼저 확인하세요.

[추가 검증 결과](docs/VALIDATION_RESULTS.md): 기존 평가와 겹치지 않는 새 입력 768개, 수렴·대조 검산 포함 857회 추가 물리 호출을 완료했습니다. 원래 앙상블은 불확실성을 과소평가했고 별도 calibration/verification으로 구간을 보정했습니다. 41개 수렴 표본 중 31개만 사전 정밀 기준을 통과했습니다. 초파리 구조의 일반적인 우위나 독립 TCAD/실측 검증을 주장하지 않습니다.

모델은 공식 초파리 배선을 고정한 방향 그래프 신경망입니다. 생물학적 발화/스파이크 시뮬레이터가 아닙니다. 같은 평가 예산에서 재배선 그래프/MLP/Sobol/TPE/일반 coarse-refine과 비교하며, 실제 compact engine을 매번 호출합니다. 독립 정공 retention과 완전한 FN/DT/PF/TAT 분해는 원본 API에 없어 null/미제공으로 표시합니다.

<!-- gate-stack-shortlist:start -->
## 초파리가 실제로 제안한 gate stack 10개

**제안 방향은 DTOX 2 nm + 두껍고 trap 밀도가 높은 SiN + 두꺼운 SiO₂ BOX + 얇은 Al₂O₃ BOX입니다.** 10개 모두 DTOX N 피크 높이는 0이며, N은 channel→trap 방향의 선형 프로파일입니다. 공식 그래프 두 개/검색 seed 세 개로 새 NumPy CPU 탐색을 실행하고 실제 초파리 제안 280개에서 중복·공통 초기점을 제외해 추렸습니다. 상세한 [설계·개선·제약·출처](docs/gate_stack_shortlist/README.md), [CSV](docs/gate_stack_shortlist/candidates.csv), [정확한 입력 JSON](docs/gate_stack_shortlist/replay_inputs.json)을 제공합니다.

후보군은 Sobol·기존 우수점 변이·N 프로파일 변이로 만들었고 초파리 배선 신경망이 그중 다음 평가 대상을 선택했습니다. 층 순서는 **DTOX / SiN trap / SiO₂ BOX / Al₂O₃ BOX**, 두께와 반경 R은 nm입니다. Nt 단위는 ×10¹⁸ cm⁻³, N은 at.%입니다. 순위는 원래 +21/−20 V 조건에서 PGM·ERS·전자 retention의 평균 상대 개선율로 정했고, 파생 memory window를 중복 가산하지 않았습니다. 같은 설계군의 변형 10개이며 모두 seed31에서 나와 독립 seed 재현성이 입증된 결과가 아닙니다.

아래 성능은 추가 검사한 **PGM +19 V/10 µs, ERS −19 V/100 µs, 85°C/10년, 원본 48단계, EBD 강도 계수 1.0** 조건입니다. 같은 조건의 기준 B0는 `4 / 6.5 / 6.5 / 5 nm`, Nt30, R55, N0이며 window **6.6254 V**, retention **82.1824%**입니다. B0 자체는 retention/EBD 목표 미달이므로 상용·기성 소자를 이긴 비교가 아닙니다.

| 후보 | 층별 두께 nm | Nt | R nm | N: channel→trap | window V | Δwindow % | retention % |
|---|---|---:|---:|---|---:|---:|---:|
| [F01](docs/gate_stack_shortlist/designs/F01.json) | 2 / 10 / 10 / 3 | 60.000 | 500.000 | 0.000→10.000 | 20.6376 | +211.5 | 86.7832 |
| [F02](docs/gate_stack_shortlist/designs/F02.json) | 2 / 10 / 10 / 3 | 60.000 | 500.000 | 0.000→9.132 | 20.4694 | +209.0 | 87.1989 |
| [F03](docs/gate_stack_shortlist/designs/F03.json) | 2 / 10 / 10 / 3 | 58.409 | 500.000 | 0.000→10.000 | 20.4076 | +208.0 | 86.7833 |
| [F04](docs/gate_stack_shortlist/designs/F04.json) | 2 / 10 / 9.7 / 3 | 60.000 | 500.000 | 0.000→10.000 | 20.4303 | +208.4 | 85.6094 |
| [F05](docs/gate_stack_shortlist/designs/F05.json) | 2 / 9.8 / 10 / 3 | 60.000 | 500.000 | 0.000→10.000 | 20.3345 | +206.9 | 86.7927 |
| [F06](docs/gate_stack_shortlist/designs/F06.json) | 2 / 10 / 9.7 / 3 | 58.801 | 494.867 | 0.000→10.000 | 20.2602 | +205.8 | 85.6099 |
| [F07](docs/gate_stack_shortlist/designs/F07.json) | 2 / 10 / 9.9 / 3 | 56.867 | 487.357 | 0.000→10.000 | 20.1192 | +203.7 | 86.4063 |
| [F08](docs/gate_stack_shortlist/designs/F08.json) | 2 / 10 / 10 / 3.2 | 55.423 | 500.000 | 0.000→10.000 | 20.0427 | +202.5 | 87.1729 |
| [F09](docs/gate_stack_shortlist/designs/F09.json) | 2 / 9.4 / 10 / 3 | 60.000 | 500.000 | 0.000→10.000 | 19.7282 | +197.8 | 86.8114 |
| [F10](docs/gate_stack_shortlist/designs/F10.json) | 2 / 9.8 / 10 / 3 | 55.639 | 500.000 | 0.466→10.000 | 19.6807 | +197.0 | 86.5629 |

**+19/−19 V 조건에서는 10개 모두 원본 EBD×1.0·목표·24→48 수렴 기준을 통과했습니다.** 원래 +21/−20 V에서는 EBD×1.2만 충족하고 엄격한 수렴/EBD×1.0은 미달했습니다. 두 조건의 개선율을 섞지 않았습니다. R≈487~500 nm는 채널 지름 약1 µm로, 좁은 최신 NAND 셀과 같은 스케일이 아닙니다. 반경 고정 대조도 상세 보고서에 있습니다. **독립 TCAD/실측/논문 수치 대조는 미완료이며, 초파리 구조의 일반적 우위를 입증한 결과도 아닙니다.**

```powershell
python scripts/Replay-Gate-Stacks.py
python scripts/Replay-Gate-Stacks.py --conservative
```

[원본 출력·공식 그래프·6개 최종 모델 증거 묶음](docs/gate_stack_shortlist/evidence.tar.xz)을 GitHub에도 보존합니다. `python -m tarfile -e docs/gate_stack_shortlist/evidence.tar.xz runs/gate_stack_evidence`로 풀 수 있습니다. 원본 계산식은 변경하지 않았습니다.
<!-- gate-stack-shortlist:end -->

후보 10개의 [Windows·Ubuntu 검증](https://github.com/eljja/fly/actions/runs/38749594575)도 완료했습니다. 두 환경에서 Python 테스트 27개, 원본 엔진 검사, CPU smoke와 두 운전조건의 후보 재계산이 모두 통과했습니다. [검증 기록](docs/gate_stack_shortlist/ci_validation.json)을 보존합니다.

## Windows PowerShell 설치

Python 3.10 이상과 **Node.js 22.13 이상**을 사용합니다. Node는 기존 JavaScript 물리 엔진 실행에 필요하며 npm install은 필요 없습니다. 코드가 GitHub에 있는 경우:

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

## 공식 그래프 + 기존 물리 엔진 실행

```powershell
node --version
.\.venv\Scripts\python.exe -m flyflash download --directory data
.\.venv\Scripts\python.exe -m flyflash run --config configs/physics_unique64.json --connections data/proofread_connections_783.feather
.\.venv\Scripts\python.exe -m flyflash explain --run runs/physics_unique64
.\.venv\Scripts\python.exe -m flyflash visualize --run runs/physics_unique64
.\.venv\Scripts\python.exe -m flyflash report --run runs/physics_unique64
```

이 설정은 공식 부분 그래프 2개 × 학습 seed 3개 × 6종 × 64회, 총 2,304회 논리 평가/1,776회 새 계산기 API 호출입니다. 설명 호출은 최대 36회 별도입니다. 최초 실행은 그래프 전처리와 엔진 기동을 포함합니다. 네트워크가 없으면 `--connections "D:\datasets\proofread_connections_783.feather"`를 사용하세요.

```powershell
# 최초 실행에서 각 arm을 32회에 중단한 뒤 재개
.\.venv\Scripts\python.exe -m flyflash run --config configs/physics_unique64.json --connections data/proofread_connections_783.feather --stop-after 32
.\.venv\Scripts\python.exe -m flyflash run --config configs/physics_unique64.json --connections data/proofread_connections_783.feather --resume
# 더 큰 연구 설정: 새 output, 5 seeds / 3 graphs / 128 calls per arm
.\.venv\Scripts\python.exe -m flyflash run --config configs/physics_research.json --connections data/proofread_connections_783.feather
.\.venv\Scripts\python.exe -m flyflash explain --run runs/physics_research
.\.venv\Scripts\python.exe -m flyflash report --run runs/physics_research
```

GPU 탐지는 `doctor`, model.device=`auto`로 실행하며 CUDA가 없으면 CPU로 동작합니다. 이 원격 세션은 4 vCPU/16 GiB RAM이고 GPU가 없어 CUDA/Windows의 실제 속도는 검증하지 않았습니다. 제시된 Windows GPU 8–16 GB/RAM 64 GB보다 작은 CPU 환경에서 실행합니다.

## 고정 모델·수치·불확실성 검증

완료된 `runs/physics_unique64`가 필요합니다. 공식 feather를 다시 다운로드하지 않습니다. 원래 계산식과 모델은 보존하고 `validation/` 및 별도 scripts에서 검증합니다. 원래 Python/Node 설치에 pyarrow와 matplotlib도 필요합니다(`requirements.txt`에 포함).

```powershell
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
.\.venv\Scripts\python.exe scripts/Validate-Physics.py --config configs/validation_unique64.json
.\.venv\Scripts\python.exe scripts/Calibrate-Uncertainty.py --config configs/calibration_unique64.json
.\.venv\Scripts\python.exe scripts/Validation-Report.py
```

첫 검증은 전역 256/국소 128개, 보정은 별도 192개와 추가 검증 192개입니다. 새 물리값을 얻기 전에 모든 고정 모델의 예측을 잠그고 학습에 재사용하지 않습니다. 시간 분할은 원본 API의 12/24/48단계만 사용합니다. `--stop-after 2`로 중단하고 같은 명령으로 이어할 수 있습니다. 완료 후 같은 명령을 실행하면 물리 호출 0회입니다. 모델/source/config가 바뀌면 기존 output에 이어하지 않습니다. 다른 머신으로 학습 run을 옮길 때는 `scripts/Relocate-Run.py --help`를 참고하고 새 output의 검증 설정으로 실행하세요.

`runs/validation_unique64`와 `runs/calibration_unique64`에 설정·해시·예측 잠금·CSV/Parquet·압축 native JSON·수렴·반례·보정 결과를 저장합니다. `independent_reference_inputs.json`과 값이 비어 있는 CSV는 실제 TCAD/실측 대조에 필요한 입력입니다. 별도 보정은 원래 검색의 uncertainty 선택 식에 자동 적용하지 않습니다. 새 학습 모델에는 새 보정이 필요합니다.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test vendor/dtox_engineering/tests/ers-eot-objective.test.mjs vendor/dtox_engineering/tests/extreme-conditions.test.mjs
.\.venv\Scripts\python.exe scripts/Package-Validation.py --destination ..
```

[GitHub Actions](https://github.com/eljja/fly/actions/runs/37390679365)는 Windows/Ubuntu 두 환경에서 Python 테스트 23개, 원본 엔진 검사와 CPU smoke를 모두 통과했습니다. Windows에서 Node 출력의 UTF-8 직접 비교 테스트도 확인했습니다. 원래 source bytes와 실제 graph/node/seed provenance를 검사하며, CI에서 대용량 공식 데이터는 내려받지 않습니다. 전체 공식 데이터의 Windows 탐색과 CUDA/GPU는 아직 실행하지 않았습니다.

## 초기 비물리 pipeline smoke (물리 결과와 구분)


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

공식 그래프에서 선택기와 TPE/PyTorch까지 먼저 확인하는 명령은 다음과 같습니다. 이 설정의 평가 함수는 비물리 함수이며 FN/DT/PF/TAT를 계산하지 않습니다. 합성 그래프 smoke보다 먼저 공식 데이터로 시작하려면 이 경로를 사용하세요.

```powershell
.\.venv\Scripts\python.exe -m flyflash download --directory data
.\.venv\Scripts\python.exe -m flyflash run --config configs/official_graph_smoke.json --connections data/proofread_connections_783.feather
.\.venv\Scripts\python.exe -m flyflash explain --run runs/official_graph_smoke
.\.venv\Scripts\python.exe -m flyflash visualize --run runs/official_graph_smoke
.\.venv\Scripts\python.exe -m flyflash report --run runs/official_graph_smoke
```

모델 없이 부분 그래프만 추출할 수도 있습니다.

```powershell
.\.venv\Scripts\python.exe -m flyflash prepare-graph --connections data/proofread_connections_783.feather --output data/graph256_seed11 --nodes 256 --seed 11
```

공식 데이터 라이선스는 CC BY 4.0이며 출처는 FlyWire Consortium, *FlyWire Whole-brain Connectome Connectivity Data*, DOI 10.5281/zenodo.10676866입니다. 파생 그래프에도 출처와 전처리 규칙을 보존합니다.

다른 compact model/TCAD를 연결할 때만 다음 과정을 사용합니다. 기본 ONOA 엔진에는 필요하지 않습니다.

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

## 64회 확장 실험 (계산기 입력 기준 중복 제거)

`configs/physics_unique64.json`은 seed 3개/graph 2개/6종/arm별 64회, initial16회로 총 2,304회 논리 평가/1,776회 새 물리 호출입니다. 최신 실행·재개·전체 후보 해석 명령은 다음과 같습니다.

```powershell
.\.venv\Scripts\python.exe -m flyflash run --config configs/physics_unique64.json --connections data/proofread_connections_783.feather
.\.venv\Scripts\python.exe -m flyflash run --config configs/physics_unique64.json --resume
.\.venv\Scripts\python.exe -m flyflash explain --run runs/physics_unique64
.\.venv\Scripts\python.exe scripts/Explain-Candidates.py --run runs/physics_unique64 --paths
.\.venv\Scripts\python.exe -m flyflash visualize --run runs/physics_unique64
.\.venv\Scripts\python.exe scripts/Physics-Report.py --run runs/physics_unique64
.\.venv\Scripts\python.exe -m flyflash report --run runs/physics_unique64
```

Linux에서 받은 결과 폴더를 Windows 등 다른 checkout 경로에서 이어할 때는 먼저 다음 명령을 실행하세요. 코드·엔진 SHA와 물리 schema가 완전히 같을 때만 경로를 바꾸며 원본 manifest/schema를 백업합니다. Windows OS 자체에서의 재개는 이 세션에서 직접 검증하지 않았습니다.

```powershell
.\.venv\Scripts\python.exe scripts/Relocate-Run.py --run runs/physics_unique64
.\.venv\Scripts\python.exe -m flyflash run --config configs/physics_unique64.json --resume
```

모든 run은 코드 SHA를 고정합니다. 과거 fixture/24회 smoke의 당시 코드는 현재 코드와 달라 재개 시 거부될 수 있습니다. 보존된 source snapshot 또는 당시 commit으로 실행하거나 새 output을 사용하세요.

## 구조와 비교 기준

- `flyflash/oracle.py`: 기존 물리 엔진 계약, 유효성 검사, 단위와 개별 성능 출력.
- `flyflash/space.py`: 스키마 기반 변수 및 1 Å DTOX 프로파일 복원. 프로파일을 N 상한에 맞춰 몰래 clipping하지 않습니다.
- `flyflash/graph.py`: 방향 그래프, 연결된 256–512노드 유도 부분 그래프, `log1p(syn_count)` 정규화, 정확한 노드별 입·출력 차수 보존 대조군.
- `flyflash/models.py`: 입력 투영 → 고정 방향 배선에서 2–3회 전달 → 평균 풀링 → 다중 지표 회귀, bootstrap/학습 시드 ensemble 불확실성. NumPy 역전파 및 선택적 PyTorch/CUDA.
- `flyflash/search.py`: Sobol, 우수점 주변 변이, DTOX 프로파일 변이, 불확실성 기반 후보 선택, 평가/재학습, 동일 예산 대조군.
- `flyflash/explain.py`: 사용 가능한 PGM/ERS/전자 retention별 IG; 미제공 정공 retention 표시, 입력 변화·상호작용, 뉴런/연결 활성, 경로 차단, 무작위 차단 대조, 별도 예산의 엔진 변화 대조.
- `flyflash/metrics.py`: 고정 reference/scale의 정확한 Pareto hypervolume.

MLP는 그래프 모델과 비슷한 학습 파라미터 수로 맞춥니다. 무작위 그래프는 노드별 입·출력 차수와 연결 수, 시냅스 수의 전체 분포를 보존하지만 노드별 가중 강도는 보존하지 않습니다. 시냅스 수나 뉴런 활성은 flash 물리량으로 해석하지 않습니다.

대조군은 MLP/재배선 그래프/새로 작성한 일반 coarse-refine/Sobol/Optuna TPE입니다. 원본 coarse/refine의 공개 API는 다른 설계 공간과 내부 평가를 사용하여 동일 budget으로 연결할 수 없습니다. 필요한 callback/iterator와 파일/함수 위치는 [ONOA_ADAPTER.md](docs/ONOA_ADAPTER.md)에 명시했습니다. 재현했다고 주장하지 않습니다. 최소 오프라인 `smoke.json`에는 TPE가 포함되지 않습니다. `official_graph_smoke.json` 및 실제 연구 설정에는 TPE를 포함하며, 미설치이면 실패하고 조용히 생략하지 않습니다.

공통 초기점은 seed별로 실제 계산 한 번만 수행하고 모든 비교 실행의 예산에 동일하게 청구합니다. 이후 중복 후보는 각 실행 내에서 제거합니다. 초기점·오류 호출·실제 호출·설명 호출을 분리 기록합니다. 검증 오차는 평가 **이전** 예측으로 계산하며 학습에 쓴 결과를 새 검증 데이터라고 재평가하지 않습니다.

## 결과 파일

각 실험 폴더에 config/schema/manifest, 그래프 ID·출처·체크섬·seed, 공통 초기점, 실행별 결과 JSON/CSV, 가능하면 Parquet, 모델 NPZ checkpoint, 결과표, 설명과 지도 CSV를 저장합니다. JSON에는 후보·1 Å 프로파일·각 성능·제약 위반·사용 가능한 원시 중간값이 포함됩니다.

manifest에 실험 소스 파일의 SHA-256과 패키지 버전도 저장합니다. 설정·어댑터·선언된 엔진 파일·실험 소스가 바뀌면 재개를 거부합니다. 변경한 코드로 새 실험을 시작하려면 output을 새 폴더로 지정하세요.

모든 평가 후보의 최종 모델 기여도·변수 변경·상호작용과 연결/경로 차단을 추가로 저장하려면:

```powershell
.\.venv\Scripts\python.exe scripts/Explain-Candidates.py --run runs/physics_unique64 --paths
.\.venv\Scripts\python.exe scripts/Physics-Report.py --run runs/physics_unique64
```

`candidate_explanations`의 전체 후보 설명은 학습 후 모델의 내부 연관이며 검증 점수가 아닙니다. 추가 계산기 호출은 0회입니다. `explain`의 별도 예산은 arm별 최고 후보 주변의 실제 물리 개입에 사용합니다. 개별 후보의 원본 중간값은 모든 evaluation JSON에 저장됩니다.

설명 결과는 `interpretation/variable_performance_map.csv`, `network_path_map.csv`, `physical_mechanism_map.csv`, `counterexamples.csv`, `explanation_stability.csv`입니다. 경로를 차단해도 예측 변화가 임계값 이하면 `important_in_model=false`로 저장합니다. IG는 모델의 연관이고, 실제 엔진 변화 검증과 독립 TCAD/실측 검증은 다른 증거 수준입니다. 엔진이 제공하지 않는 전계·장벽·trap 점유율 등을 임의 계산으로 채우지 않습니다.

## 검증 및 연구 근거

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

수치 미분과 역전파의 일치, 실제 학습, 체크포인트, 방향성, 1 Å 경계, 차수 보존, 알려진 hypervolume, feather 정수 ID 보존, NumPy/PyTorch CPU 학습의 일치, TPE 중단 재개까지 검사합니다. [물리 모델과 논문/TCAD 역할](docs/MODEL_STRATEGY.md), [초기 저장소 감사와 남은 연결 지점](docs/REPOSITORY_AUDIT.md), [물리 입력 목록](docs/PHYSICS_INPUTS_REQUIRED.json)을 참고하세요.

초기 64회 실험(`physics_pilot64`)에서 높이 0인 N 피크의 위치/폭만 다른 입력 64개가 같은 물리 입력임을 감사로 확인했다. 해당 실험의 목표 개수와 prequential 통계를 최종 검증으로 사용하지 않는다. 최신 `physics_unique64`는 전달되는 물리 설계·N 배열의 SHA로 후보를 제거하고, 학습한 물리 입력이 재등장하면 검증에서 제외한다. 과거 결과와 감사 CSV를 보존한다.
