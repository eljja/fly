# 저장소와 실행 환경 감사

작업 시작 시 `/workspace`와 `eljja/fly`는 비어 있었다. 기존 파일을 삭제하거나 덮어쓰지 않고 `/workspace/fly`에 독립 실험 모듈을 만들었다. 이후 연결된 사용자 저장소에서 `eljja/dtox_engineering`을 찾아 원본 ONOA/DTOX 엔진을 변경 없는 `vendor` 스냅샷으로 확보했다. 엔진 위치·원본 SHA·단위·입출력·어댑터 한계는 [ONOA_ADAPTER.md](ONOA_ADAPTER.md)에 기록했다. 원본 GitHub와 Sites 배포는 수정하지 않았다.

원격은 Linux Xeon Platinum 8573C, CPU quota 4 vCPU, cgroup RAM 16 GiB, NVIDIA GPU 없음이다. 사용자 Windows RAM 64 GB/GPU VRAM 8–16 GB와 다른 환경이다. PyTorch CPU, pyarrow, Optuna를 설치하여 공식 feather 파싱/TPE/CPU 학습/재개를 실제 검증했다. GPU/CUDA OOM fallback과 Windows OS에서의 실행은 직접 검증하지 않았다.

공식 Zenodo connections 파일은 852,022,274 bytes, 16,847,997행이며 공식 MD5와 SHA-256을 검증했다. synapses 파일은 받지 않았다. 출처는 [FLYWIRE_SOURCE.json](FLYWIRE_SOURCE.json)에 저장했다. connected 256-node graph 두 개와 degree-preserving rewired 대조를 사용한다.

초기 합성 그래프/비물리 평가 smoke와 공식 그래프/비물리 평가 smoke는 각각 historical 결과로 보존한다. 그 결과를 물리 성능 증거로 사용하지 않는다. 현재 공식 그래프와 원본 v6 물리 엔진의 별도 실험을 실행하며, 결과는 완료된 run의 manifest/CSV/report와 원시 중간값에 기록한다.

의존성은 `requirements-validated-cpu.txt`, 실제 runtime 버전은 각 run manifest에 저장한다. 수치 역전파·프로파일·정수 ID·차수 보존·HV·NumPy/PyTorch·TPE/중단 재개와 원본 엔진/어댑터 parity를 검사했다. 원본 ERS/EOT/extreme-condition tests도 통과했다. 정확한 기존 coarse/refine 예산 API와 독립 hole retention/전체 current decomposition의 한계는 어댑터 문서에 명시한다.
