"""Build a Korean DOCX, Markdown manuscript, editable PPTX, and speaker notes."""
from pathlib import Path
import json, sys, html, hashlib
import pandas as pd
from PIL import Image
from docx import Document
from docx.shared import Inches as DI, Pt as DP, RGBColor as DC
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from pptx import Presentation
from pptx.util import Inches as PI, Pt as PP
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from content import TITLE, SUBTITLE, DATE, REFS, PAGES

HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]; ASSETS=HERE/'assets'
FONT='Noto Sans CJK KR'; NAVY='142636';TEAL='148B85';CORAL='DC765E';GREY='657785';IVORY='F6F3EC';PALE='EDF4F3';WHITE='FFFFFF'
cons=json.loads((ROOT/'docs/gate_stack_shortlist/conservative_operation.json').read_text())['results']
cands=json.loads((ROOT/'docs/gate_stack_shortlist/candidates.json').read_text())
means=pd.read_csv(HERE/'sources/method_means.csv').set_index('method')
order=['flywire','rewired','mlp','coarse_refine','sobol','tpe']
names=['FlyWire','재배선','MLP','coarse-refine','Sobol','TPE']
TABLES={
 'glossary_main':(['용어','쉬운 뜻','이 연구에서 읽는 값'],[
 ['PGM / ERS','쓰기 / 지우기','정해진 펄스 뒤 문턱전압 변화 (V)'],['Retention','오래 보존하기','전자 보존 지표 (%, 85°C·10년)'],['Memory window','읽어 구분할 수 있는 폭','PGM·ERS 상태의 문턱전압 차이 (V)'],['EBD / 제약','절연막 전계 한도','엔진이 정한 명목 한도 충족 여부']]),
 'controls':(['방법','무엇을 비교하는가'],[['FlyWire','공식 초파리 고정 배선'],['재배선','노드별 입·출력 차수·총 연결 수를 보존하고 배선 변경'],['MLP','비슷한 학습 파라미터 수의 그래프 없는 신경망'],['Sobol / TPE','공간을 고르게 살피는 표본 / 확률 기반 순차 탐색'],['일반 coarse-refine','넓게 살핀 뒤 좋은 점 주변을 세밀히 탐색']]),
 'experiments':(['단계','데이터·계산','해석 범위'],[['원래 비교','6방법 × 3seed × 2graph × 64회\n+21/−20 V · 12단계','방법 간 동등 예산 비교'],['독립 입력 검증','새 입력 768개 / 총 857회 추가 호출','같은 계산기 안의 예측·수치 검증'],['후속 후보 추리기','FlyWire만 새 탐색 / 실제 입력 280개\n선정 10개에 +19/−19 V 재검산','설계 목록 구축; 새 방법 비교 아님']]),
 'comparison':(['방법','전체 HV','제약 충족 HV','목표+제약 (개)','시간 (초)'],[[name,f'{means.loc[m,"hypervolume"]:.3f}',f'{means.loc[m,"hypervolume_material_ready"]:.3f}',f'{means.loc[m,"target_count_material_ready"]:.2f}',f'{means.loc[m,"wall_elapsed_s"]:.2f}'] for m,name in zip(order,names)]),
 'designs':(['ID','trap','SiO₂','Al₂O₃','Nt','R','N: 채널→trap'],[[r['id'],f'{r["candidate"]["trap_nm"]:.1f}',f'{r["candidate"]["sio_box_nm"]:.1f}',f'{r["candidate"]["alo_box_nm"]:.1f}',f'{r["candidate"]["trap_e18"]:.2f}',f'{r["candidate"]["radius_nm"]:.2f}',f'{r["candidate"]["n_left"]:.3f}→{r["candidate"]["n_right"]:.3f}'] for r in cands]),
 'candidate_metrics':(['ID','PGM (V)','ERS (V)','Ret. (%)','Window (V)'],[[r['id']]+[f'{r["metrics"][k]:.4f}' for k in ['pgm','ers','retention_e','memory_window']] for r in cons]),
 'validation':(['검증 질문','확인한 결과','뜻하지 않는 것'],[['코드는 재현되는가?','27개 테스트·10개 두 조건 재실행 통과','소자 물리의 외부 정확도'],['시간 분할을 늘려도 비슷한가?','원래 31/41; 후속 낮춘 전압 10/10 통과','무한 해상도에 대한 수학적 수렴 증명'],['불확실성은 적절한가?','원래 과소평가; 보정 후 구간이 넓음','정확하고 효율적인 탐색 보장'],['실제 소자와 일치하는가?','독립 논문 수치·TCAD·실측 대조 미완료','제조 가능성·수율·신뢰성 인증']]),
 'roadmap':(['우선순위','실행할 검증','진행 판단'],[['1. 물리 평가기','조건 일치 논문·TCAD 자료 확보\n보정/외부 검증 자료 분리','허용 오차를 사전에 정하고 외부 검증'],['2. 현실 설계 공간','반경·EOT·제조 범위 고정\n공정 변동과 EBD 여유 검사','제조 가능한 후보만 다음 단계로'],['3. 선택기 비교','같은 데이터의 구조 비교 + 실제 탐색 비교\n더 많은 seed·그래프·TPE 대조','제약 충족 HV·호출 수·시간을 함께 판단'],['4. 실용 전환','새 조건·새 소자에서 재시험\n필요하면 전문가 제한 예산 비교','재현 이점이 없으면 초파리 확대 중단']]),
 'ranges':(['입력','탐색 범위 / 정의'],[['DTOX / trap 두께','2–6 nm / 4–10 nm'],['SiO₂ / Al₂O₃ BOX 두께','4–10 nm / 3–9 nm'],['전자 trap 밀도 / 반경','10–60 ×10¹⁸ cm⁻³ / 10–500 nm'],['N 피크 위치 / 폭','정규화 위치 0.15–0.85 / 폭 0.05–0.30'],['N 피크 계수 / 경계 / 비대칭','0–40 at.% / 양 끝 0–10 at.% / −0.7–0.7'],['전체 N / 원래 펄스','N 0–50 at.% / +21 V·10 µs, −20 V·100 µs']])
}

def setfont(run,size=None,bold=None,color=None):
    run.font.name=FONT
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),FONT)
    if size:run.font.size=DP(size)
    if bold is not None:run.bold=bold
    if color:run.font.color.rgb=DC.from_string(color)

doc=Document();sec=doc.sections[0]
sec.page_width=DI(8.2677);sec.page_height=DI(11.6929)
sec.top_margin=DI(.62);sec.bottom_margin=DI(.62);sec.left_margin=DI(.7);sec.right_margin=DI(.7)
sec.header_distance=DI(.25);sec.footer_distance=DI(.25)
for st in ['Normal','Body Text','Caption']:
 s=doc.styles[st];s.font.name=FONT;s._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),FONT)
 s.font.size=DP(10.5 if st!='Caption' else 8.5);s.font.color.rgb=DC.from_string(NAVY)
 s.paragraph_format.line_spacing=1.22;s.paragraph_format.space_after=DP(7)
for st,sz in [('Title',24),('Heading 1',19),('Heading 2',13)]:
 s=doc.styles[st];s.font.name=FONT;s.font.size=DP(sz);s.font.color.rgb=DC.from_string(NAVY)
 s._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),FONT)
 s.paragraph_format.space_after=DP(11)
h=sec.header.paragraphs[0];r=h.add_run('FLYFLASH   |   탐색적 연구 보고서 · 논문 초안');setfont(r,8,color=GREY)
f=sec.footer.paragraphs[0];f.alignment=WD_ALIGN_PARAGRAPH.RIGHT
setfont(f.add_run('2026.10.19   ·   '),8,color=GREY)
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');f._p.append(fld)

def p(text,style=None):
 x=doc.add_paragraph(style=style);setfont(x.add_run(text));return x
def dt(key):
 headers,rows=TABLES[key];table=doc.add_table(rows=1,cols=len(headers));table.style='Light Shading Accent 1'
 for i,t in enumerate(headers):table.rows[0].cells[i].text=t
 for row in rows:
  cells=table.add_row().cells
  for i,t in enumerate(row):cells[i].text=str(t)
 for ri,row in enumerate(table.rows):
  for cell in row.cells:
   for para in cell.paragraphs:
    pad=.55 if key in ['designs','candidate_metrics'] else 3
    para.paragraph_format.space_after=DP(pad);para.paragraph_format.space_before=DP(pad);para.paragraph_format.line_spacing=1.05
    for r in para.runs:setfont(r,8.7 if key in ['designs','candidate_metrics'] else 9,bold=(ri==0),color=WHITE if ri==0 else NAVY)
   if ri==0:
    shd=OxmlElement('w:shd');shd.set(qn('w:fill'),TEAL);cell._tc.get_or_add_tcPr().append(shd)
  trpr=row._tr.get_or_add_trPr();trpr.append(OxmlElement('w:cantSplit'))
 repeat=OxmlElement('w:tblHeader');table.rows[0]._tr.get_or_add_trPr().append(repeat)
 spacer=doc.add_paragraph()
 spacer.paragraph_format.space_after=DP(3)
 spacer.paragraph_format.space_before=DP(0)
 spacer.paragraph_format.line_spacing=DP(1)
 setfont(spacer.add_run(''),1)

def callout(t):
 q=p(t);q.paragraph_format.space_before=DP(5);q.paragraph_format.space_after=DP(7)
 for r in q.runs:setfont(r,10.5,True,TEAL)
 shade=OxmlElement('w:shd');shade.set(qn('w:fill'),PALE);q._p.get_or_add_pPr().append(shade)

for idx,page in enumerate(PAGES):
 heading=doc.add_heading(page['title'],0 if page.get('kind')=='cover' else 1)
 if idx:heading.paragraph_format.page_break_before=True
 if page.get('kind')=='cover':
  p(SUBTITLE);p(DATE+' | 프로젝트 기록: eljja/fly | 비전공자 해설을 포함한 탐색적 연구 보고',style='Caption')
 for t in page.get('p',[]):p(t)
 if 'figure' in page:
  width=page.get('figure_width',6.4)
  if page.get('kind')=='cover':width=3.4
  par=doc.add_paragraph();par.alignment=WD_ALIGN_PARAGRAPH.CENTER
  par.add_run().add_picture(str(ASSETS/page['figure']),width=DI(width))
  p(page['caption'],'Caption')
 if 'table' in page:dt(page['table'])
 if 'table2' in page:dt(page['table2'])
 for t in page.get('p_after',[]):p(t)
 if page.get('kind')=='references':
  for label,url in REFS:
   p(label);q=p(url,'Caption')
 if 'callout' in page:callout(page['callout'])
 if 'keywords' in page:p('주요어: '+page['keywords'],'Caption')
doc.core_properties.title=TITLE.replace('\n',' ');doc.core_properties.subject=SUBTITLE
doc.core_properties.author='FlyFlash project';doc.core_properties.comments='Exploratory report; not peer reviewed. Existing results only.'
doc.save(HERE/'FlyFlash_Paper_KO.docx')

# GitHub-readable manuscript; retains the same evidence distinctions as the printable version.
md=['# '+TITLE.replace('\n',' '),'',SUBTITLE,'',DATE+' · 탐색적 연구 보고서 / 논문 초안 (미심사)','']
for page in PAGES:
 if page.get('kind')!='cover':md+=['## '+page['title'],'']
 md+=sum(([t,''] for t in page.get('p',[])),[])
 if 'figure' in page:md += [f'![{page["caption"]}](assets/{page["figure"]})','',page['caption'],'']
 for key in ['table','table2']:
  if key in page:
   headers,rows=TABLES[page[key]];md+=['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']
   md+=['| '+' | '.join(str(t).replace('\n','<br>') for t in row)+' |' for row in rows];md+=['']
 md+=sum(([t,''] for t in page.get('p_after',[])),[])
 if page.get('kind')=='references':md+=sum(([f'{label} [원문]({url})',''] for label,url in REFS),[])
 if 'callout' in page:md+=['> '+page['callout'],'']
(HERE/'PAPER_KO.md').write_text('\n'.join(md),encoding='utf-8')

# Keep the revised talk as the single source for slides and speaker notes.
import runpy
runpy.run_path(str(HERE / 'build_talk.py'), run_name='__main__')
meta=json.loads((HERE/'talk_build_metadata.json').read_text())
meta['planned_paper_pages']=len(PAGES)
(HERE/'build_metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(meta,ensure_ascii=False))
