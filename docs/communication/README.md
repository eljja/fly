# 초파리 배선으로 플래시 설계 후보를 고른 연구 — 설명 자료

보고서는 2026년 10월 19일 작성, 발표는 **2026년 10월 26일 전면 개정**했습니다. 비전공자가 읽는 **논문 형식 연구 보고서**와 **약 17분 발표 자료**입니다. 논문은 미심사 초안이며 기존 실험 기록을 설명한 문서입니다. 새 물리 실험이나 독립 TCAD/실측 검증을 수행했다고 주장하지 않습니다.

> 좋은 설계 후보는 찾았습니다. 그러나 초파리 고유 배선이 기존 방법이나 사람보다 낫다는 근거는 아직 없습니다.

| 자료 | 읽기 / 발표 | 편집 |
|---|---|---|
| 논문형 보고서 · 14쪽 | [PDF](FlyFlash_Paper_KO.pdf) · [GitHub에서 읽기](PAPER_KO.md) | [Word DOCX](FlyFlash_Paper_KO.docx) |
| 발표 · 본문 20장 + 부록 4장 | [슬라이드 PDF](FlyFlash_Talk_KO.pdf) | [PowerPoint PPTX](FlyFlash_Talk_KO.pptx) |
| 발표자 설명 | [원고 PDF](FlyFlash_Speaker_Notes_KO.pdf) · [원고와 예상 질문](SPEAKER_NOTES_KO.md) | [원고 DOCX](FlyFlash_Speaker_Notes_KO.docx) |

PowerPoint에는 슬라이드별 발표자 노트가 들어 있습니다. PDF는 레이아웃을 고정한 공유용입니다. 편집본은 `Noto Sans CJK KR`를 사용하므로 해당 폰트가 없는 Windows에서는 [Noto CJK](https://github.com/notofonts/noto-cjk)를 설치하면 원래 배치를 유지하기 좋습니다.

## 발표 개정 내용

문제의식 → 직접 구현한 기능 → 구체적 설계 사례 → 기존 방법과의 차이 → 확인된 장점과 한계 → 다음 검증 순서로 다시 구성했습니다. 입력 어댑터, 공식 그래프 전처리, 학습형 후보 선택기, 동일 예산 비교 실행기, 수치·반례 검증 기능을 명시합니다. **구현·실험 설계상의 기여와 알고리즘 성능 우위를 구분**하며 학술적 최초를 주장하지 않습니다. [전체 발표 흐름](TALK_OUTLINE_KO.md)을 먼저 읽을 수 있습니다.

**24장 모든 페이지 하단에 해당 페이지의 약자·기호·용어 풀이를 10.5pt로 반복 표시**했습니다. MLP, TPE, HV, PGM, ERS, EBD, TCAD, CPU, CI, DOI, JSON뿐 아니라 그림 안의 BOX와 재료 기호, 단위도 포함합니다. DTOX는 보존된 원본 문서에 영문 원어가 정의되지 않아 임의로 확장하지 않고 프로젝트에서의 의미를 설명했습니다. 페이지별 목록과 검수 결과는 `slide_glossary_audit.json`에 있습니다.

## 내용

플래시의 쓰기·지우기·보존을 쉬운 말로 설명하고, 초파리의 실제 역할을 “다음 물리 평가 대상의 선택”으로 한정합니다. 공식 연결망 출처, 같은 예산의 대조 실험, 10개 후보 입력과 실제 계산값, 불확실성·수렴·반례, 현재 의미와 향후 연구 판단 기준을 담았습니다.

숫자는 세 종류로 나눴습니다.

1. **원래 알고리즘 비교:** +21/−20 V, EBD×1.2, 실행당 64회. 대조군과 초파리의 HV·시간·목표 충족 수입니다.
2. **후속 후보 추리기:** 새 NumPy CPU FlyWire 탐색에서 실제 제안 280개를 중복 제거하고 10개 선정. 새 대조군 비교가 아닙니다.
3. **낮춘 펄스의 재검산:** 동일한 선정 후보에 +19/−19 V, EBD×1.0 적용. 설계 대 기준의 개선율이며 초파리 알고리즘의 효과가 아닙니다.

원래 seed31/graph11에서는 FlyWire와 무작위 재배선이 **입력 변수와 최고 성능값이 같은 설계**를 찾았다는 반례도 포함합니다. 비교 원자료의 출처 commit은 `d600b655b27c52986124fdb48f6b968144e5e9f2`입니다.

## 그림과 출처

- `assets/fruit_fly_concept.png`: 이번 문서용 AI 생성 개념 일러스트. 현미경 사진·실제 연결망 재구성이 아닙니다.
- `assets/official_graph.png`: 보존한 공식 seed11 부분 그래프의 실제 연결. 위치는 시각화용 배치이며 해부학적 좌표가 아닙니다.
- 나머지 도표: 저장된 비교 CSV와 후보 JSON으로 작성. 개념 단면과 작업 흐름도는 설명용이며 측정 그림이 아닙니다.
- 전체 출처는 [보고서 참고문헌](PAPER_KO.md#참고문헌과-증거의-출처)에 있습니다. 공개 논문을 인용한 것과 소자 성능을 그 논문의 수치로 검증한 것은 구분했습니다.

## 문서 재생성

저장소 루트에서 실행합니다. 계산기나 탐색 코드에는 변경이 없으며 문서 생성의 새 물리 호출은 0회입니다.

```bash
python -m pip install numpy scipy pandas matplotlib python-docx python-pptx pillow pymupdf
python docs/communication/build_figures.py
python docs/communication/build_documents.py
soffice --headless --convert-to pdf --outdir docs/communication docs/communication/FlyFlash_Paper_KO.docx docs/communication/FlyFlash_Talk_KO.pptx docs/communication/FlyFlash_Speaker_Notes_KO.docx
python docs/communication/verify_documents.py
```

발표와 발표자 원고만 다시 만들려면 `python docs/communication/build_talk.py`를 실행한 뒤 해당 PPTX/DOCX를 PDF로 변환합니다. 논문 구성은 `content.py`, 발표 서사는 `talk_content.py`, 슬라이드 생성은 `build_talk.py`, 페이지별 용어는 `slide_glossary.py`에서 관리합니다.

현재 생성 스크립트의 기본 폰트 경로와 PDF 변환은 Linux/LibreOffice 기준입니다. Windows에서는 결과 DOCX/PPTX를 Word/PowerPoint에서 열어 PDF로 내보낼 수 있습니다. Windows PowerPoint 프로그램 자체에서 렌더링한 것으로 주장하지 않습니다.

`data_audit.json`은 수치·그래프·동일 후보 대조를, `document_validation.json`은 페이지 수·노트·보이는 텍스트·페이지별 용어·PDF 폰트를, `ARTIFACTS.json`은 산출물 체크섬을 기록합니다. 도표는 `build_figures.py`에서 관리합니다.
