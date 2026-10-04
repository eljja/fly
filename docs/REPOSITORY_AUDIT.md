# 초기 저장소와 실행 환경 감사

작업 시작 시 원격 `/workspace`에는 flash/DTOX 프로젝트 파일이나 데이터가 없었습니다. GitHub API로 `eljja/fly`에 접근할 수 있었고 저장소 크기는 0, branch 목록은 비어 있었습니다. `AGENTS.md` 조회는 "This repository is empty"로 반환했습니다. 기존 프로그램·계산식·데이터를 수정하거나 삭제하지 않았습니다. `/workspace/fly`를 새 프로젝트로 만들고 origin을 `https://github.com/eljja/fly.git`로 설정했습니다.

## 현재 확인할 수 없는 실제 계산기 정보

기존 계산기의 파일/함수, 입력/출력, N 농도 정의/상한, 층 순서, trap 정의, radius 기준, pulse 조건, retention 평가 조건, solver, scoring 및 평가 속도는 제공되지 않았습니다. fixture의 수치/단위는 이를 대체하지 않습니다. 실제 파일이 없으므로 기존 함수의 위치를 꾸며서 보고하지 않습니다.

연결할 지점은 `user_flash_adapter.example.py`의 `FlashAdapter.describe`, `FlashAdapter.validate`, `FlashAdapter.evaluate`입니다. 필요한 입력은 [ORACLE_CONTRACT.md](ORACLE_CONTRACT.md)에 명시되어 있습니다. transport 식은 어댑터 밖의 기존 compact model/TCAD에 유지합니다.

## 이 원격 세션의 실제 환경

Linux, Intel Xeon Platinum 8573C 기반, CPU 처리 한도 4 vCPU, cgroup RAM 한도 16 GiB. NVIDIA GPU와 PyTorch CUDA는 확인되지 않았습니다. 사용자가 제시한 Windows RAM 64 GB / GPU VRAM 8–16 GB는 실행 대상 사양이며 이 원격 환경의 사양과 다릅니다.

설치되어 있던 NumPy/SciPy/Pandas를 사용해 CPU 실행했습니다. PyTorch/pyarrow/Optuna가 없어서 CUDA, 실제 feather 파싱, TPE 실행은 이 환경에서 검증하지 못했습니다. 권한이 필요한 네트워크 명령에서 대기가 발생했으므로 그 단계를 중단하고 네트워크 없는 구현/실험을 완료했습니다. 공식 FlyWire 파일은 아직 내려받지 않았습니다. 공식 파일을 사용한 비교 또는 실제 flash 계산 결과가 있는 것으로 보고하면 안 됩니다.

## 검증 범위

256노드 합성 그래프 두 개, 학습 seed 두 개, 선택기 다섯 종, 12회 예산의 20개 실행을 완료했습니다. 공통 초기점 재사용 정책을 적용한 탐색 실제 호출은 132회입니다. 설명용 호출은 별도 집계했습니다. NumPy 학습과 중단 재개는 실제 테스트했습니다. Windows PowerShell 명령은 작성했으나 Windows OS나 GPU 하드웨어에서 직접 실행하지 않았습니다.

Optuna TPE는 구현되어 있고 실제 연구 설정에서 필수 대조군으로 요청되며, 패키지가 없으면 실행을 거부합니다. 이 환경에서 TPE 자체의 재개 및 CUDA OOM 동작은 실행 검증되지 않았습니다. 공식 feather를 읽는 기능은 pyarrow와 실제 파일을 갖춘 환경에서 검증해야 합니다.
