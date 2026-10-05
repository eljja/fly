# ONOA Layer Engineering Workbench

TOX · Trap · SiO₂ BOX · HK BOX의 조성 profile을 비교하고, 후보를 결합해
PGM/ERS·retention·전계·재료 개발 요구조건을 빠르게 screening하는 compact-model 도구입니다.

- [실행 사이트](https://ctf-dtox-profile-lab.angstromdevice.chatgpt.site/)
- [GitHub 소스](https://github.com/eljja/dtox_engineering)
- 모델은 TCAD나 실측 보증값이 아닙니다. 후보 간 상대 비교와 다음 실험의 우선순위 설정이 목적입니다.

## 현재 버전과 범위

2026-09-29 기준 **ONOA Layer Engineering**용 문서입니다. Stack Atlas는 이 저장소의 안내 범위에서 제외합니다.

- 모델 `onoa-workbench/2.3.0` / 공통 엔진 `ctf-shared-local-bin-transient-wkb/v6`.
- 네 Lab·Project·Library·Fine Tuner는 같은 full-stack compact 물리 엔진을 사용합니다.
- 완료된 검색 결과는 후보 적용·저장·메뉴 이동으로 지워지지 않습니다. 조건을 바꾸면 재평가가 필요합니다.
- TOX best 연결은 명시적 버튼으로 수행하고, 저장된 ONOA 후보는 Fine Tuner의 시작점으로 재사용할 수 있습니다.
- 목표 미달과 전압 절감값을 구분하고, 실제 Pareto 판정과 profile 다양성을 함께 사용합니다.
- 시간 의존 방출과 HK 에너지 기준을 개선했습니다. **이전 결과는 profile을 유지한 채 새 엔진으로 재평가하세요.**

최신 EOT·공간 ERS·게이트 재주입·MW 평가 변경은
[공통 엔진 v6 개선 기록](docs/eot-ers-window-2026-09-25.md)에 있습니다.
이전 장시간 pulse·온도 retention·에너지 기준·후보 중복 개선과 채택/보류 이유는
[극한 조건 리뷰 반영 기록](docs/extreme-condition-review-2026-09-24.md)에 있습니다.
데이터 보호·Fine Tuner 계면 보강은 [이전 선택적 리뷰 기록](docs/selective-review-2026-09-23.md)에 있습니다.
기존 물리식·경험계수·검증 범위는 [물리 및 workflow 개선 기록](docs/audit-fixes-2026-09-17.md)을 참고하세요.
독립 실행본 파일명의 `v1.0`과 `package.json`의 패키지 버전은 물리 엔진 버전이 아닙니다.

### 최신 반영 사항 — 2026-09-25

- **EOT 비교**: 기존 Planar EOT와 channel-area 기준 Effective EOT를 네 Lab에서 함께 표시합니다.
- **공간 ERS**: 채널 정공·게이트 전자의 주입 방향을 분리하고, 1 Å 위치별 전하 중화·방출과 centroid를 계산합니다.
- **게이트 재주입**: HK/SiO₂ BOX의 조성별 WKB와 FN형 공급을 소거에 결합합니다. Project에서 barrier offset·유효질량·scale을 수정할 수 있습니다. 기본값은 실측 보정값이 아닙니다.
- **선택형 목적함수**: Project에서 기존 PGM ΔVth 또는 실제 Memory Window(PGM−ERS)를 선택합니다. score·Pareto·screening·Fine Tuner가 함께 따르며 retention의 PGM 기준은 유지합니다.
- **숨긴 곡선 지연 계산**: 비활성 Lab의 전체 ISPP/ISPE sweep은 탭을 열 때 계산하고, 조건이 같으면 재사용합니다. 물리 해상도를 낮추지 않고 Project 입력 응답을 개선합니다.
- **물성 캐시 상한**: 보관 후보의 결과는 유지하고 재계산용 1 Å 물성 캐시만 최근 4개로 제한합니다.
- 이전 후보는 profile을 유지한 채 **재평가·재순위**하세요. PGM 모델과 Lab 공통 layout/graph 스타일은 유지합니다.

### 이전 반영 사항 — 2026-09-24

- **긴 PGM pulse 안정화**: 주입·방출을 동일 시간 구간에서 함께 풀고, 큰 변화 구간만
  bounded implicit feedback으로 보정합니다. 순차 주입/방출 때문에 장시간 pulse의 전하가
  0으로 붕괴하던 수치 오류를 수정했습니다. 기본 12-step 구조는 유지합니다.
- **Retention 온도 반영**: 초기 손실과 장기 손실 모두 기존 경험적 온도 계수를 적용합니다.
  저온에서 10초/10년 값이 같이 99.95%로 고정되던 상한을 제거했습니다.
- **기준·다양성 보정**: TOX의 같은 trap level을 VB 기준으로 변환하고, 원통 adapter에
  네 층의 경계 반경을 모두 전달합니다. Beam은 동일 물리 후보를 층별 top-N 선정 전에 제거합니다.
- **지원 범위 안내**: 상단 radius·temperature·pulse 입력에 범위와 범위 밖 값의 보정 알림을 추가했습니다.

PGM/ERS·retention·score는 이전 결과와 달라질 수 있습니다. 기존 profile/Package는 호환되지만
**이전 후보를 현재 엔진으로 재평가·재순위**한 뒤 비교하세요. ISPP slope를 임의로 1 이하로
자르거나, 검증되지 않은 ps pulse·10 nm 미만 반경으로 모델 범위를 확장하지는 않았습니다.
실측 calibration·동적 retention centroid·계면 전하 모델은 여전히 향후 과제입니다.

### 이전 데이터 보호 개선 — 2026-09-23

- **Fine Tuner 계면 보호**: 네 층 모두 두께 리샘플링 직후 강제 계면을 다시 적용하고,
  채택한 후보의 정규화된 stack을 다음 탐색에 사용합니다. 강제 구간은 절대 nm 기준입니다.
- **자동저장 개선**: Project·Library·선택 후보·theme을 IndexedDB에 비동기 저장합니다.
  기존 localStorage 데이터는 보존하며, 저장 실패는 지속 알림과 Package 백업 버튼으로 안내합니다.
- **미저장 편집 보호**: Trap/SiO₂ BOX/HK BOX에서 Library 후보를 바꿔도 작업 중 profile은 유지합니다.
  편집을 버리고 선택 후보를 불러오는 것은 사용자가 명시적으로 결정합니다.

이 변경은 [기능 개선 커밋 `4751990`](https://github.com/eljja/dtox_engineering/commit/47519904de03e532336a08e60f310a24004282c5)에 포함됩니다.
이 9월 23일 변경에서는 물리식·기본 재료 anchors·평가 횟수를 바꾸지 않았습니다. 계면 dipole/fixed charge,
Trap 비선형 물성, BOX 누설 보정, retention 중 동적 전하 재분포는 보정 데이터와 별도 검증이
필요하므로 추가하지 않았습니다. [채택/보류 판단과 적용 조건](docs/selective-review-2026-09-23.md)을 참고하세요.

## 시작하기

**프로그램을 사용하기만 한다면 설치가 필요 없습니다.**

| 목적 | 실행 방법 | 설치 필요 |
| --- | --- | --- |
| 항상 배포된 버전 사용 | 위 실행 사이트 접속. 비공개 사이트 접근 계정 필요 | 브라우저만 |
| 다른 PC에서 파일 하나로 실행 | [독립 실행 HTML](public/downloads/ONOA_Layer_Engineering_Workbench_v1.0.html)을 다운로드해 브라우저로 열기 | 브라우저만 |
| 다른 웹서버/호스팅에 배포 | 독립 HTML을 `index.html`로 복사하거나 `npm run build:static` | 호스팅 서버에는 Node.js/DB 불필요 |
| 소스 수정·개발 | 저장소 복제 → 아래 명령 실행 | Node.js/npm, Git 또는 ZIP 다운로드 |

처음 사용하는 PC의 다운로드·설치·재실행·업데이트·데이터 이동·오류 해결 절차는
**[다른 컴퓨터에서 실행하기](docs/run-on-another-computer.md)**에 있습니다.

### A. 설치 없이 실행 — 사용만 할 때

1. 위 실행 사이트에 접속하거나 GitHub의 [독립 HTML 파일 페이지](public/downloads/ONOA_Layer_Engineering_Workbench_v1.0.html)에서 **Download raw file**로 저장합니다.
2. 저장한 `.html`을 브라우저로 엽니다. ZIP을 받았다면 `public/downloads/` 안의 같은 파일을 엽니다.
3. Project에서 조건을 확인하고 각 Lab을 사용합니다. 독립 HTML은 다운로드 후 오프라인 계산이 가능합니다.

Node.js·Git·Python·Codex·API 키가 필요하지 않습니다. GitHub 파일 소개 화면을 ‘웹 페이지 저장’한 것은 실행본이 아닙니다.
HTML에는 개인 작업이 저장되지 않으므로 중요한 결과는 **Candidate Library → 전체 Package 내보내기**로 백업하세요.

### 다른 곳에 배포 — HTML 한 파일이면 됩니다

현재 네 Lab·Project·Fine Tuner·Library·재료 기준·JSON·Model basis의 계산/UI는 독립 HTML에
포함됩니다. **기존 [독립 HTML](public/downloads/ONOA_Layer_Engineering_Workbench_v1.0.html)을
`index.html`로 이름만 바꾸어 정적 웹서버에 올려도 됩니다.** Node.js·npm·DB·ChatGPT/Sites 키는
배포 서버와 사용자 PC에 필요 없습니다. 단순 복사는 새 빌드를 만들지 않고 받아 둔 버전을 배포합니다.

수정한 최신 소스로 배포 파일을 만들려면 Node.js/npm 설치 후 저장소 폴더에서:

```sh
npm ci --include=dev --include=optional
npm run build:static
```

생성된 **`release/onoa-static/index.html` 한 파일만** 호스팅에 복사합니다.
하위 경로(`/onoa/`)에 놓는 방식도 가능합니다. `dist/client`는 일반 정적 사이트의 완성본이
아니므로 대신 올리지 마세요. 원래 `npm run build`의 `dist/server`는 Sites용 Worker를 포함합니다.

**중요:** 기존 Sites의 로그인/비공개 보호는 따라가지 않습니다. 외부에 올리기 전에 호스팅의
접근 제한을 정하세요. Project·후보·편집 상태는 브라우저 저장소에 있으므로 도메인/PC 변경 시
Package/TOX JSON으로 옮겨야 합니다. 서버에 사용자 간 공동 저장·자동 동기화 기능은 없습니다.
리포지터리 전체, `.git`, `.env`, 개인 연구 JSON, `node_modules`는 웹 공개 폴더에 올리지 않습니다.

[외부 배포 상세 안내](docs/deploy-anywhere.md): 사내 정적 서버, GitHub Pages, Cloudflare Pages,
보안·데이터 이전·업데이트·첫 실행 확인 절차를 설명합니다. 이번 추가는 배포 준비 도구이며,
새 외부 사이트를 생성하거나 공개 설정을 변경하지 않습니다.

### Windows: 설치·실행 BAT

GitHub ZIP을 **압축 해제**하고 Node.js 24 LTS/npm 설치 후 저장소 최상위 폴더에서:

| 파일 | 역할 |
| --- | --- |
| [SETUP-WINDOWS.bat](SETUP-WINDOWS.bat) | 최초 1회 의존성 설치와 최신 정적 배포본 생성. 인터넷 필요 |
| [RUN-WINDOWS.bat](RUN-WINDOWS.bat) | 소스 개발용 로컬 서버 실행. `127.0.0.1`에만 바인딩 |
| [BUILD-STATIC-WINDOWS.bat](BUILD-STATIC-WINDOWS.bat) | 소스 변경 후 `release/onoa-static/index.html` 다시 생성 |

BAT는 자기 폴더로 이동하므로 폴더명에 공백이 있어도 됩니다. 관리자 실행·PowerShell 정책 변경·
자동 Node 설치·자동 업로드는 하지 않습니다. Node가 없으면 공식 설치 주소를 안내하고 중단합니다.
더블클릭하면 결과를 볼 수 있도록 창을 유지합니다. 자동화에서는 마지막 인자로 `--no-pause`를 붙입니다.
**사용만 할 때는 이 BAT도 필요 없습니다. 독립 HTML을 복사하고 브라우저로 열면 됩니다.**

### B. 새 PC에서 소스를 받아 실행 — 수정·개발할 때

1. [Node.js 공식 다운로드](https://nodejs.org/en/download)에서 **Node.js 24 LTS와 npm**을 설치합니다.
   저장소의 최소 요구 버전은 Node.js 22.13.0입니다.
2. [Git 공식 다운로드](https://git-scm.com/downloads/)에서 Git을 설치합니다. ZIP으로 받을 경우 Git은 생략합니다.
3. 설치 후 터미널을 새로 열고 `node --version`, `npm --version`, `git --version`을 확인합니다.
4. 원하는 작업 폴더에서 실행합니다.

```sh
git clone https://github.com/eljja/dtox_engineering.git
cd dtox_engineering
npm ci
npm run dev
```

Windows PowerShell에서 `npm.ps1`이 차단되면 마지막 두 줄을 다음처럼 실행합니다. 실행 정책을 바꾸지 않아도 됩니다.

```powershell
npm.cmd ci
npm.cmd run dev
```

ZIP으로 받았다면 압축을 푼 뒤 **`package.json`이 있는 폴더**에서 `npm ci`, `npm run dev`만 실행합니다.
다른 PC의 `node_modules`를 복사하지 마세요. 새 PC에서 `npm ci`로 설치해야 합니다.

서버가 출력하는 Local URL을 열고 **사용하는 동안 터미널을 닫지 마세요**.
`localhost`는 해당 컴퓨터에서 서버가 켜져 있을 때만 연결됩니다.
개발·빌드·검증 명령은 Windows PowerShell, macOS, Linux에서 같은 형태로 실행합니다.
Windows에서 `npm.ps1` 실행이 차단되면 `npm` 대신 `npm.cmd`를 사용합니다.

다음 실행부터는 저장소 폴더에서 `npm run dev`만 실행하면 됩니다. 중지는 `Ctrl+C`입니다.
처음 실행했을 때의 화면 확인과 데이터 이전은 [첫 실행 확인 / 데이터 이동 안내](docs/run-on-another-computer.md)를 따르세요.
GitHub에서 소스를 받았다고 다른 PC의 Project·Library가 자동으로 들어오는 것은 아닙니다.

### C. 기존 PC에서 최신 버전으로 업데이트

먼저 미저장 profile을 후보로 저장하고 **전체 Package 내보내기**로 백업합니다.
TOX 상세 편집·screening 상태가 필요하면 TOX JSON도 별도 보관한 뒤 실행 중인 서버를 종료합니다.

```sh
git pull --ff-only
npm ci
npm run dev
```

위 명령은 복제한 저장소 폴더에서 실행합니다. 로컬 수정 때문에 pull이 거부되면
강제로 덮어쓰지 말고 변경분을 보존한 뒤 병합하세요. 빌드 버전으로 실행하려면 마지막 줄 대신
`npm run build`, `npm run start`를 사용합니다. 단, 현재 의존성의 Windows `vinext start`는
하위 정적 파일 경로가 404가 되는 문제가 확인되어 **Windows 로컬 실행은 `npm run dev`를 권장**합니다.
이 Node 미리보기 문제와 Sites Worker 배포는 별도 경로입니다.
사이트 사용자는 백업 후 새로고침하고, 독립 HTML 사용자는 최신 파일을 다시 다운로드합니다.
이전 저장소의 자동 이전은 **같은 주소·브라우저·프로필**에서만 가능합니다.

### 개발 변경 검증

개발 변경 검증(일반 사용자는 실행할 필요 없음):

```sh
npm run typecheck
npm test
```

`npm test`는 독립 실행본 생성, production build, Worker 검증, 전체 테스트를 실행합니다.
10,000 random seeds × 3 Lab과 refinement 회귀검사가 포함되어 수십 분 걸릴 수 있습니다.
소규모 확인은 `node --test tests/lab-consistency.test.mjs`로 실행합니다.

2026-09-25 v6 변경에서 **111개 회귀 항목**을 점검했습니다. 전체 실행 후 새 ERS 입력칸의
화면 구조 기대값을 갱신하고 관련 18개 검사를 다시 실행해 모두 통과했습니다.
TypeScript 검사, production build와 Worker 산출물 검증도 통과했습니다.
검사 범위·실행 기록은 [v6 검증 기록](docs/eot-ers-window-2026-09-25.md#검증-범위)에 있습니다.
자동 검사는 수치 일관성·회귀 방지 목적이며, 모든 브라우저의 실제 저장 용량이나
실측 소자의 정량적 정확도를 보증하는 것은 아닙니다.

```sh
npm run build
npm run validate:artifact
npm run start
```

독립 실행본은 `public/downloads/ONOA_Layer_Engineering_Workbench_v1.0.html`입니다.
HTML 하나에 React, TOX, 공통 물리 엔진과 CSS/Canvas가 포함됩니다. 직접 열어 실행할 수 있고,
웹 UI에는 다운로드 버튼을 표시하지 않습니다. 수정은 생성물이 아닌 원본에서 하고
`npm run build`로 다시 생성합니다. Bash 기반 기존 CI 보조 스크립트도 유지합니다.

## 문서 안내

| 문서 | 용도 |
| --- | --- |
| [다른 컴퓨터에서 실행하기](docs/run-on-another-computer.md) | 설치 없는 실행, 개발 환경 설치, 업데이트, 데이터 이동, 연결 오류 |
| [다른 곳에 배포하기](docs/deploy-anywhere.md) | 한 파일 배포, Windows BAT, 정적 호스팅, 보안과 데이터 이전 |
| 이 README | 현재 기능·모델·소스 구조·유지관리 개요 |
| [공통 엔진 v6 개선 기록](docs/eot-ers-window-2026-09-25.md) | EOT 비교, 공간 ERS, gate injection, 선택형 MW 평가, 검증 및 한계 |
| [극한 조건 리뷰 반영 기록](docs/extreme-condition-review-2026-09-24.md) | 긴 pulse 수치 안정성, retention 온도 의존성, 지원 범위, ISPP 기울기 판단 |
| [선택적 리뷰 반영 기록](docs/selective-review-2026-09-23.md) | 저장 용량·실패 알림, 미저장 편집 보호, 계면 마스크, 물리 제안 보류 근거 |
| [검증 후 개선 기록](docs/audit-fixes-2026-09-17.md) | 결과 보존, 경계 선택, 시간 의존 방출, HK anchors, 후보 결합 개선 |
| [엔진 통합 기록](docs/engine-unification-2026-09-09.md) | 공통 물리 엔진 통합의 근거·한계·개발 방향 |
| [Lab 점검 기록](docs/lab-audit-2026-09-08.md) | 통합 전 과거 점검 이력 |
| [Sweep / boundary 기록](docs/sweep-boundary-2026-09-09.md) | 통합 전 과거 변경 이력 |

날짜가 있는 점검 기록은 당시 상태를 설명합니다. 현재 동작은 이 README와 가장 최근 개선 기록을 우선합니다.

## 작업 흐름과 메뉴

| 메뉴 | 역할 / 입력의 소유권 |
| --- | --- |
| 상단 조건 | geometry, radius, temperature, PGM/ERS bias·pulse·target ΔVth |
| Project | Reference-layer 두께·k·trap 기준, pulse sweep, screening 설정·score 목적함수/weights, ERS gate injection 조건 |
| TOX Lab | N 0–50 at.% profile; 기본 정밀 화면 0–10 at.%; 강제 계면은 SiO₂ |
| Trap Lab | O 0–66.7 at.%; 0은 SiN, 66.7은 SiO₂; 강제 계면은 산화된 SiO₂ |
| SiO₂ BOX Lab | SiN endmember 0–100%; 0은 SiO₂, 100은 SiN |
| HK BOX Lab | HfO₂ endmember 0–100%; Al₂O₃–HfAlO–HfO₂ |
| ONOA Fine Tuner | Library 층 후보를 beam으로 결합하고 unlocked 층을 교대로 개선 |
| Candidate Library | 후보 저장·선택·삭제, 현재 Project 조건으로 평가, package 가져오기/내보내기 |
| Materials Constant | editable EBD, Trap/BOX/HK endpoint anchors, 문헌 근거 |
| N→Band / Trap 기준값 | SiO₂–SiON–SiN N 기준점 2–51개. 위치 editor와 분리 |
| JSON 붙여넣기 | TOX v1.0 상세 상태·profile·anchors·screening 결과 복원 |
| Model basis | 네 Lab의 모델 설명. 별도 물리 iframe을 새로 로드하지 않음 |

1. 상단과 Project에서 공통 조건을 설정합니다.
2. 각 Lab에서 profile을 편집하거나 coarse screening을 실행합니다.
3. Profile을 저장하면 Library에 후보가 생깁니다.
4. **Full-stack boundary condition**에서 다른 층의 후보를 선택합니다. 선택하지 않으면
   Project Reference layer를 사용합니다. TOX에서도 Trap/BOX/HK를 선택할 수 있습니다.
   Trap 진입만으로 경계를 자동 변경하지 않습니다. `TOX best 가져와 적용`을 눌러
   TOX screening 최상위 후보를 명시적으로 연결할 수 있습니다.
5. Fine Tuner에서 후보를 결합하고 최종 stack을 다시 계산합니다.
   Library에 저장된 ONOA 후보는 `Fine Tuner warm start`로 재사용합니다.
6. 중요한 작업은 Package와 TOX JSON으로 별도 보관합니다.

SiN/HfO₂ endmember %는 원자 농도 at.%와 다릅니다. 네 Lab의 축 숫자를 직접 같은
원자비로 해석하지 마세요. N-band 표의 SiN 환산은 TOX의 정의를 따릅니다.

## 네 Lab의 공통 화면

- 왼쪽: Performance, Electrostatics & Reliability, profile controls, boundary selection.
- 오른쪽: Profile editor, ISPP/ISPE, Retention, Profile screening.
- Profile 초기화는 **조성만 기본 endpoint로** 되돌립니다. 두께·강제 계면·Project·anchors·Library는 유지합니다.
- Band 아래: Avg Eg, Min CBO, Avg k.
- Charge 아래: PGM trapped, layer ΔVth, 평균 occupancy, charge-weighted W, charge centroid.
  네 Lab의 centroid는 PGM 시점입니다. Retention의 시간별 local centroid 이동은
  현재 공통 compact envelope에서 분리 예측하지 않습니다.
- ISPP/ISPE와 Retention은 그래프를 위에, 해석을 아래에 둡니다.
- ISPP/ISPE 높이 390 px, Retention 300 px, Screening 260 px.
  축·폰트·legend·선 두께는 `public/lab-canvas.js`를 함께 사용합니다.
- 레이아웃과 breakpoint는 `public/lab-shared.css`가 담당합니다. Lab별로 복사한
  override를 추가하지 말고 공통 class를 변경하세요.

The profile preview updates immediately; full physics is
debounced until editor input has been idle for 300 ms.
이 동작 설명은 사용자 화면에 별도 안내 배너로 넣지 않습니다.

## 상태 유지와 재현

네 Lab과 Fine Tuner는 메뉴 이동 시 unmount하지 않아 draft와 진행 결과가 유지됩니다.
Trap/BOX/HK의 screening 후보 적용·저장은 완료 목록을 지우지 않습니다.
Project·경계·물성 변경 시 이전 결과를 보존하고 조건 변경 상태를 표시합니다.
`완료 결과 재평가·재순위`는 후보 조성을 유지한 채 현재 경계·물성을 적용합니다.
탐색 범위 변경에 따른 새로운 후보 생성은 coarse를 다시 실행해야 합니다.
Library에서 자기 층 후보를 바꿀 때 Trap/BOX/HK의 미저장 편집은 자동으로 덮어쓰지 않습니다.
Lab의 안내에서 현재 편집을 유지하거나, 명시적으로 버리고 선택 후보를 불러올 수 있습니다.
전역 stack은 선택 후보를 사용하고, draft를 유지한 Lab은 편집 중인 자기 층을 사용합니다.

Project, Library, 선택 후보, theme은 같은 브라우저의 **IndexedDB**에 비동기 저장됩니다.
이전 `onoa-workbench-v1` localStorage 데이터는 최초 복원 후 IndexedDB로 옮겨 저장하며,
기존 항목은 삭제하지 않습니다. 이후 복원에는 IndexedDB가 우선입니다.
IndexedDB API가 없는 환경만 localStorage 호환 모드를 사용합니다.
저장 실패는 화면 상단에 지속적으로 알리고 Package 백업 버튼을 제공합니다.
복원 실패 시에는 기존 데이터를 덮어쓰지 않도록 자동저장을 중지합니다.
저장하지 않은 profile draft나 모든 진행 중 작업의 **새로고침 후 복원**까지
보장하는 프로젝트 저장 시스템은 아닙니다. 브라우저 데이터 삭제·다른 기기·다른 origin으로
이동하면 저장소가 공유되지 않습니다. IndexedDB도 무제한/영구 백업이 아니므로,
중요한 profile을 먼저 후보로 저장하고 전체 Package JSON을 별도 보관하세요.

- ONOA package schema: `onoa-candidate-package/v1.0`
- TOX snapshot schema: `ctf-dtox-profile-lab/v1.0`
- 기존 JSON 호환을 위해 내부 이름 `dtox`, `aloBox`와 다운로드 파일명은 유지합니다.
- 후보에는 profile, 경계 stack, anchors, provenance가 들어갑니다. 계산된 score만
  독립적으로 신뢰하지 말고 현재 Project에서 다시 계산하세요.
- N-band 표 변경값은 TOX snapshot과 가져온 TOX 후보의 band/k 계산에 보존됩니다.
- 저장 후보의 anchors는 당시 재료 모델의 snapshot입니다. 재료를 바꾼 새 후보를
  저장·선택해야 기존 후보가 의도치 않게 다른 재료로 바뀌지 않습니다.

## Screening / score 읽기

Deep coarse는 수만 개 조합을 생성합니다. 생성 수는 Lab·두께·마스크·중복 제거에 따라
달라지므로 특정 개수 자체를 최적화 기준으로 삼지 않습니다.
매 클릭의 random batch는 네 Lab 모두 **10,000개**입니다.

Seed 보존은 score 단순 상위 N개가 아닙니다. Performance 68%, full-profile RMS
novelty 22%, morphology novelty 10%를 사용하며 다양한 peak 위치·폭·개수,
양 계면·중앙·비대칭 profile을 유지합니다. 이후 독립 seed별 refinement를 수행합니다.
진행 count와 live rank는 batch마다 갱신되며, 서로 다른 update 주기를 가질 수 있습니다.

PGM/ERS weight의 의미는 동일 경계조건의 reference 대비 **target 달성 전압 절감**입니다.
상단 +4 V / −2 V는 gate bias가 아니라 signed target ΔVth입니다.
ISPP/ISPE의 max slope 단위는 ΔVth/ΔVgate = V/V입니다.
목표 미도달과 전압 상한에 걸린 결과를 달성값으로 해석하지 마세요.
미달 시 `미달 (≤… V)`로 표시하며 비교 대상 중 하나라도 미달이면 절감량 대신 `—`를 표시합니다.
Pareto 배지는 현재 물리 KPI의 비지배 판정입니다. Library에서는 같은 종류의 후보끼리 비교합니다.
Beam 중복 판정은 전체 물리 입력을 사용하므로 평균 N이 같아도 TOX 두께/형태가 다르면 유지합니다.
층별 상위 후보를 자르기 전에 완전히 같은 물리 입력을 제거하므로 복제 후보가 슬롯을 독점하지 않습니다.
이는 유사 profile까지 강제로 분리하는 새로운 diversity quota를 뜻하지는 않습니다.
Fine Tuner·Beam·local refinement는 작은 계산 묶음 사이에 화면 갱신과 중단을 허용합니다.

EBD와 공정 조성 한계는 hard rejection이 아닙니다. 필요한 EBD 또는 공정 개선량을
재료 개발 목표로 표시합니다. 기본 EBD 강화 계수는 1.2이며 수정할 수 있습니다.
WL-side escape/TAT는 retention과 네 Lab 공통 screening score에 비용으로 반영됩니다.

## 물리 모델과 한계

네 Lab, Project, Library, Fine Tuner와 screening은 **한 소스**인
`lib/onoa-core.js`의 `evaluateStackHighFidelity`를 사용합니다.
`evaluateStack`도 같은 고정밀 경로의 alias입니다. TOX HTML의 별도 물리 함수는
삭제했고 `lib/tox-legacy-adapter.js`는 화면 데이터 형식만 변환합니다.
브라우저용 `public/ctf-engine.js`는 build 시 자동 생성됩니다.

- Engine: `ctf-shared-local-bin-transient-wkb/v6`, model: `onoa-workbench/2.3.0`.
- Local CBO/VBO WKB 적분은 TOX profile 순서·위치·k·전압강하를 반영합니다.
- TOX를 포함한 네 층의 trap capacity, cylinder shell volume, 전하 위치별 electrical coupling을
  PGM transient와 그래프에 함께 사용합니다. 12-step capture/feedback/BOX escape는 compact 보정 모델입니다.
- PGM은 `dQ/dt = a(C−Q)−bQ`의 구간별 해로 주입·방출을 동시에 계산합니다.
  큰 변화 구간은 charge feedback을 implicit하게 풀어 장시간 수치 진동을 방지합니다.
  ERS 방출은 `1−exp(−rate × Δt)`로 적분하며 field-assisted 항은
  0 V에서 연속적으로 0이 되며, 저전압 최대 slope가 시간과 무관한 손실로 부풀려지지 않습니다.
- 포획의 안정화 가중치와 escape/retention binding은 HK를 포함한 저장전하의 trap depth를 반영합니다.
- HK의 transport Eg는 `1.12 + CBO + VBO`입니다. Eg 편집 시 VBO가 연동되고,
  구버전의 모순된 Eg는 `legacyReportedBandgapEV`로 보관하며 기존 CBO/VBO를 유지합니다.
- PGM은 neutral 기준 ΔVth, ERS는 그 PGM 상태에서 소거한 후 signed ΔVth입니다.
  Target을 변경해도 물리 trap 용량과 fixed-pulse 결과는 달라지지 않습니다.
- Retention t0는 **PGM ΔVth**입니다. 예전 내부명 `mw0V`는 JSON 호환을 위해 유지합니다.
  실제 PGM−ERS 차이는 별도 `memoryWindowV`입니다.
- Retention은 local binding·BOX barrier·defect·전하 centroid 기반 **semi-empirical envelope**입니다.
  초기·장기 positive hazard 모두 온도로 가속하고 10 s/10년 KPI 사이를 보간합니다.
  온도 계수는 보정이 필요한 경험식이며 전극별 절대 수명, TAT 전류,
  시간별 local centroid를 독립적으로 예측하는 TCAD 모델이 아닙니다.
- 기존 TOX 전용 emission/fast-trap 보정 입력은 실행 경로에서 제외했습니다.
  미계산 rate/current는 0을 만들지 않고 JSON의 null로 구분합니다.
- N-band 변경값은 Project reference와 새 평가에 전달되고, 저장 후보는 자기 anchor snapshot을 유지합니다.
- 네 Lab의 screening score 규칙도 공통입니다. 전압 절감·retention·PGM ΔVth와
  WL retention 비용을 같은 규칙으로 평가한 뒤 기존 RMS/형태 다양성을 적용합니다.

이번 통합은 **solver 일치와 compact 모델의 일관성 검증**이지 실험적 정확도 보증이 아닙니다.
기존 KPI와 순위는 달라질 수 있으므로 profile을 보존한 채 재평가하세요.
TOX의 이전 JSON screening 결과에는 재평가 필요 상태를 표시합니다.
수식·보정계수·한계는 [엔진 통합 기록](docs/engine-unification-2026-09-09.md)과
[검증 후 개선 기록](docs/audit-fixes-2026-09-17.md),
[극한 조건 개선 기록](docs/extreme-condition-review-2026-09-24.md)에 있습니다.

## ISPP / ISPE 전압 범위

네 Lab의 기본 sweep은 ISPP 0→+30 V, ISPE 0→−30 V입니다.
Project의 `Common ISPP / ISPE & retention`에서 시작·최대 전압과 간격을 직접 바꿀 수 있습니다.
Project의 Score weights는 Target conditions 바로 아래에 있고,
Common profile screening은 같은 너비의 별도 열에 배치됩니다.
기존 로컬 저장값 중 이전 기본 설정(±12→±30 V, 0.1 V step)만 최초 1회
0 V 시작으로 변경합니다. 다른 사용자 범위와 JSON으로 가져온 범위는 유지합니다.

0 V는 펄스 전 상태입니다. ISPP는 비점유 상태, ISPE는 ISPP 종료 전하에서
시작하므로 ISPE의 0 V ΔVth는 일반적으로 0이 아닙니다. 나머지 점은 누적
펄스 계산이며, step으로 나누어지지 않는 마지막 구간은 짧게 계산합니다.
TOX도 EBD 초과에서 곡선을 자르지 않습니다. 경고 이후 값은 높은 EBD를 갖는
소재를 가정한 설계 예측이며 **파괴된 소자가 계속 동작한다는 뜻은 아닙니다**.

네 Lab은 공통 엔진을 사용합니다. 전체 stack·재료 anchors·Project 조건이 같으면
KPI가 일치해야 합니다. 선택한 boundary 후보나 저장 당시 anchors가 다르면 입력이 다른 것입니다.
Performance의 0–10 s LOSS는 full-stack 유지율 감소(pt)이며,
layer별 charge 그래프의 전압 기여(V/mV)와는 구분합니다.

### 입력 범위와 해석

- PGM/ERS pulse: **0.001–10,000,000 µs (1 ns–10 s)**. 1 ps 계산은 지원하지 않습니다.
- Temperature: **−40–250°C**. 고온으로 갈수록 실측 calibration의 중요성이 커집니다.
- Cylinder channel radius: **10–500 nm**. 더 작은 반경의 양자·계면 효과를 검증한 모델이 아닙니다.
- ISPP/ISPE sweep: **0–30 V 크기 범위**. 상단 단일 pulse bias의 상한(40 V)과 구분합니다.

상단 radius·temperature·pulse 입력은 범위를 벗어나면 지원값으로 보정하고 알립니다.
JSON 입력도 같은 정규화를 적용하므로 가져온 뒤 실제 표시 조건을 확인하세요.
ISPP max slope는 실제 곡선의 유한차분입니다. 이상적인 정상 구간의 1 V/V와
최대 국소 기울기는 다릅니다. 1 초과 자체를 무조건 오류로 보거나 임의로 잘라 숨기지 않습니다.
관측 사례와 이 compact 모델의 검증 한계는 [판단 근거](docs/extreme-condition-review-2026-09-24.md#수정하지-않은-판정)에 구분했습니다.

## 소스 구조

| 파일 | 책임 |
| --- | --- |
| app/onoa-workbench.tsx | Project, 전역 상태, Lab 연결, Tuner, Library |
| app/profile-layer-lab.tsx | Trap/BOX/HK 공통 UI·screening 흐름 |
| lib/onoa-core.js | 정규화, 공통 물리, screening, refinement, package |
| lib/onoa-workflow.js | 검색 context·후보 재평가, 목표 미달 표시, Library 평가·중복 처리 |
| lib/workspace-storage.js | IndexedDB 자동저장, 이전 캐시 복원, 저장 실패 처리 |
| public/ctf-dtox-simulator.html | TOX UI·기존 JSON 호환, 공통 엔진 호출 |
| lib/tox-legacy-adapter.js | TOX 입력·결과 형식 변환; 독립 물리 엔진 아님 |
| lib/browser-engine-entry.js / scripts/build-physics.mjs | 공통 엔진의 브라우저 bundle 생성 |
| public/dtox-workbench-bridge.js | TOX iframe 초기화와 메시지 전달 |
| public/lab-shared.css | 네 Lab의 공통 시각 규칙 |
| public/lab-canvas.js | 공통 chart renderer |
| scripts/build-standalone.mjs | 단일 HTML 생성 |
| scripts/project.mjs | cross-platform 개발·빌드·검증 |
| tests/ | 물리·연동·화면 계약·JSON·배포 산출물 회귀검사 |

사이트는 브라우저에서 계산하며 현재 D1/R2 데이터 저장을 사용하지 않습니다.
`.openai/hosting.json`의 기존 project_id를 보존하세요. 실행에 비밀키는 필요 없습니다.
Sites 접근권한과 GitHub 저장소 접근권한은 별개입니다.

## 기여·배포·GitHub 동기화

`AGENTS.md`가 배포 규칙의 기준입니다.
아래 `origin`/`github`는 관리용 checkout의 remote 이름입니다. GitHub에서 새로 clone하면
`origin`은 GitHub를 가리킵니다. 일반 로컬 실행에 Sites remote나 배포 자격증명은 필요 없습니다.

1. 원본을 수정하고 관련 테스트, typecheck, production build를 통과시킵니다.
2. 생성된 독립 실행본까지 포함한 검증 상태를 main에 commit합니다.
3. `origin/main`(Sites)과 `github/main`(GitHub mirror)에 같은 소스 상태를 push합니다.
4. 두 remote의 tree가 일치하는지 확인합니다. main을 force-push하지 않습니다.
5. Sites에는 검증한 dist만 패키징하고 push한 전체 commit SHA로 version을 저장·배포합니다.
6. 기존 접근 범위를 유지하고 배포 성공 여부를 확인합니다.

토큰·자격증명·.env·node_modules·dist·임시 패키지는 commit하지 않습니다.
배포 실패는 소스 동기화 성공과 구분해서 기록합니다.
