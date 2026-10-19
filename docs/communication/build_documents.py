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
from content import TITLE, SUBTITLE, DATE, REFS, PAGES, SLIDES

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

prs=Presentation();prs.slide_width=PI(13.33333);prs.slide_height=PI(7.5)
prs.core_properties.title=TITLE.replace('\n',' ');prs.core_properties.author='FlyFlash project'
prs.core_properties.subject='18-slide introductory talk + 4 appendices; notes included'
checks=[]

def shape(sl,x,y,w,h,fill,line=None):
 s=sl.shapes.add_shape(MSO_SHAPE.RECTANGLE,PI(x),PI(y),PI(w),PI(h));s.fill.solid();s.fill.fore_color.rgb=RGBColor.from_string(fill)
 if line:s.line.color.rgb=RGBColor.from_string(line)
 else:s.line.fill.background()
 s._element.spPr.append(OxmlElement('a:effectLst'))
 return s
def tx(sl,text,x,y,w,h,size=24,color=NAVY,bold=False,align=None):
 sh=sl.shapes.add_textbox(PI(x),PI(y),PI(w),PI(h));tf=sh.text_frame;tf.clear();tf.word_wrap=True
 tf.margin_left=tf.margin_right=0;tf.margin_top=tf.margin_bottom=0
 for i,line in enumerate(text.split('\n')):
  para=tf.paragraphs[0] if i==0 else tf.add_paragraph();para.text=line
  if align is not None:para.alignment=align
  para.space_after=PP(size*.24);para.font.name=FONT;para.font.size=PP(size);para.font.bold=bold;para.font.color.rgb=RGBColor.from_string(color)
  for run in para.runs:
   rp=run._r.get_or_add_rPr();ea=OxmlElement('a:ea');ea.set('typeface',FONT);rp.append(ea)
 return sh
def pic(sl,name,x,y,w,h):
 path=ASSETS/name
 with Image.open(path) as im:iw,ih=im.size
 ratio=min(w/iw,h/ih);nw,nh=iw*ratio,ih*ratio
 return sl.shapes.add_picture(str(path),PI(x+(w-nw)/2),PI(y+(h-nh)/2),width=PI(nw),height=PI(nh))
def base(n,title,source=''):
 sl=prs.slides.add_slide(prs.slide_layouts[6]);sl.background.fill.solid();sl.background.fill.fore_color.rgb=RGBColor.from_string(WHITE)
 shape(sl,0,0,.16,7.5,TEAL)
 tx(sl,'FLYFLASH  /  EXPLORATORY RESEARCH',.48,.23,10,.3,10,TEAL,True)
 tx(sl,title,.48,.72,12.3,1.1,30,NAVY,True)
 tx(sl,source,.48,7.12,11.7,.25,9,GREY)
 tx(sl,f'{n:02d}',12.35,7.05,.5,.3,11,TEAL,True,PP_ALIGN.RIGHT)
 return sl
def takeaway(sl,t):
 shape(sl,.48,6.24,12.35,.61,PALE)
 tx(sl,t,.7,6.36,11.9,.36,17.5,TEAL,True)
def bullet_lines(sl,lines,x,y,w,size=21,step=.5):
 for i,t in enumerate(lines):
  shape(sl,x,y+i*step+.12,.07,.07,TEAL)
  tx(sl,t,x+.2,y+i*step,w-.2,.47,size,NAVY)
def stable(sl,key,x,y,w,h):
 headers,rows=TABLES[key];tbl=sl.shapes.add_table(len(rows)+1,len(headers),PI(x),PI(y),PI(w),PI(h)).table
 for ri,row in enumerate([headers]+rows):
  for ci,val in enumerate(row):
   cell=tbl.cell(ri,ci);cell.text=str(val);cell.margin_left=PI(.08);cell.margin_right=PI(.05);cell.margin_top=PI(.02);cell.margin_bottom=PI(.02)
   cell.fill.solid();cell.fill.fore_color.rgb=RGBColor.from_string(TEAL if ri==0 else (PALE if ri%2 else WHITE))
   cell.vertical_anchor=MSO_ANCHOR.MIDDLE
   for p0 in cell.text_frame.paragraphs:
    p0.font.name=FONT;p0.font.size=PP(14 if key in ['designs','candidate_metrics'] else 18);p0.font.bold=(ri==0);p0.font.color.rgb=RGBColor.from_string(WHITE if ri==0 else NAVY)
    for run in p0.runs:
     rp=run._r.get_or_add_rPr();ea=OxmlElement('a:ea');ea.set('typeface',FONT);rp.append(ea)
 return tbl

for n,d in enumerate(SLIDES,1):
 layout=d['layout'];sl=base(n,d['title'],d.get('source',''))
 if layout=='cover':
  sl.background.fill.fore_color.rgb=RGBColor.from_string(IVORY)
  # Put art behind all title/text elements, preserving the original illustration.
  art=pic(sl,'fruit_fly_concept.png',5.25,1.05,7.9,5.6)
  el=art._element;el.getparent().remove(el);sl.shapes._spTree.insert(2,el)
  # Replace base title with an intentionally generous cover area.
  for sh in list(sl.shapes):
   if sh.has_text_frame and sh.text==d['title']:sh._element.getparent().remove(sh._element)
  tx(sl,d['title'],.55,1.6,7.15,1.8,35,NAVY,True)
  tx(sl,d['subtitle'],.57,3.7,6.5,.85,22,GREY)
  tx(sl,'공식 FlyWire × 보존된 DTOX 계산기',.57,4.75,7,.5,18,TEAL,True)
  tx(sl,DATE+' · 15분 발표 / 본문 18장',.57,5.35,7,.4,14,GREY)
  tx(sl,'그림: AI 생성 개념 일러스트',9.4,6.98,3.2,.3,9,GREY)
 elif layout=='cards':
  for i,(head,body) in enumerate(d['cards']):
   x=.5+i*4.16;shape(sl,x,2.1,3.97,3.45,PALE if i!=2 else IVORY)
   tx(sl,f'0{i+1}',x+.24,2.34,3,.6,30,TEAL,True)
   tx(sl,head,x+.24,3.16,3.5,.6,25,NAVY,True)
   tx(sl,body,x+.24,4.08,3.48,1.15,21,GREY)
 elif layout=='figure':
  three=len(d.get('bullets',[]))>2
  pic(sl,d['figure'],.65,1.75,12.0,3.18 if three else 3.45)
  bullet_lines(sl,d.get('bullets',[]),.78,5.02 if three else 5.23,12,20,step=.37 if three else .41)
 elif layout=='split':
  pic(sl,d['figure'],.5,1.65,6.1,4.4)
  bullet_lines(sl,d['bullets'],7.0,2.2,5.7,22,step=.82)
 elif layout=='table':stable(sl,d['table'],.65,1.93,12,3.95)
 elif layout=='closing':
  sl.background.fill.fore_color.rgb=RGBColor.from_string(NAVY)
  for sh in list(sl.shapes):
   if sh.has_text_frame and sh.text==d['title']:sh._element.getparent().remove(sh._element)
  tx(sl,d['title'],.65,1.6,12,1.85,36,WHITE,True)
  tx(sl,d['subtitle'],.68,4.0,11.7,1.3,23,'B7DAD6')
 elif layout=='references':
  short=[('공식 데이터','FlyWire v783 · DOI 10.5281/zenodo.10676866'),('배경 논문','Dorkenwald et al., Nature 634 (2024), 124–138'),('대조 방법','Bergstra et al., Algorithms for Hyper-Parameter Optimization (2011)'),('실험 기록','github.com/eljja/fly → docs/PHYSICS_RESULTS.md'),('설계·재현·발표','docs/gate_stack_shortlist / docs/communication')]
  for i,(head,body) in enumerate(short):
   tx(sl,head,.7,1.9+i*.73,2.1,.42,20,TEAL,True)
   sh=tx(sl,body,2.9,1.9+i*.73,9.8,.46,18,NAVY)
  tx(sl,'초파리 표지: AI 개념 일러스트 / 연결망·성능 도표: 저장된 실제 데이터',.7,5.7,12,.36,13,GREY)
 takeaway(sl,d['take'])
 notes=sl.notes_slide.notes_text_frame
 notes.text=f'[{n:02d}] {d["title"].replace(chr(10)," ")}\n권장 시간: {d["seconds"]}초\n\n{d["notes"]}\n\n{d.get("source", "")}'
 for sh in sl.shapes:
  if sh.left <0 or sh.top<0 or sh.left+sh.width>prs.slide_width+100 or sh.top+sh.height>prs.slide_height+100:
   checks.append({'slide':n,'out_of_bounds':sh.name})

prs.save(HERE/'FlyFlash_Talk_KO.pptx')
notes=['# 발표자 원고','',f'본문 18장 / 부록 4장 · 권장 본문 시간 {sum(s["seconds"] for s in SLIDES)/60:.1f}분','',
       '한 문장 소개: 공식 초파리 연결 구조를 플래시 설계 후보 선택기에 사용해 보았고, 자동 탐색과 재현 가능한 후보는 얻었지만 기존 방법 대비 초파리 고유 우위는 확인하지 못했다.','']
for i,s in enumerate(SLIDES,1):notes += [f'## {i:02d}. {s["title"].replace(chr(10)," ")}',f'권장 시간: {s["seconds"]}초' if s['seconds'] else '질의응답용 부록','',s['notes'],'', '**핵심 문장:** '+s['take'],'']
notes += ['## 자주 받을 질문과 답','',
 '**초파리가 무엇을 했나?** 후보군 중 다음 물리 계산 대상을 고르는 예측 모델의 고정 배선으로 사용됐다. 후보 생성 규칙과 물리식은 별도로 정했다.','',
 '**Window +211%면 성공 아닌가?** 기준 설계보다 좋은 계산기 후보를 찾은 성공이다. 미최적화 기준과의 차이이며 초파리 대 TPE 비교 효과가 아니다. 반경도 달라졌다.','',
 '**재배선도 같은 설계를 찾았나?** 원래 seed31/graph11에서 12개 입력 변수 전체와 최고 성능값이 동일하다. best_candidates.json으로 확인했다.','',
 '**논문으로 검증했나?** 공식 연결망과 탐색 방법의 논문을 인용했다. 소자 성능의 논문 수치·독립 TCAD·실측 정량 검증은 미완료다.','',
 '**사람보다 잘하나?** 같은 정보·계산 예산의 전문가 비교를 하지 않았으므로 알 수 없다.','',
 '**왜 계속 연구하나?** 고정 연결 구조가 작은 데이터에서 유리한 조건이 있는지 시험할 수 있다. 하지만 강한 대조군 대비 실용적 이점이 반복되지 않으면 초파리 확대는 중단한다.','']
(HERE/'SPEAKER_NOTES_KO.md').write_text('\n'.join(notes),encoding='utf-8')
ndoc=Document();nst=ndoc.styles['Normal'];nst.font.name=FONT;nst.font.size=DP(11);nst._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),FONT)
ndoc.add_heading('FlyFlash 발표자 원고',0);ndoc.add_paragraph(f'본문 18장 · 부록 4장 · 약 {sum(s["seconds"] for s in SLIDES)/60:.1f}분')
for i,s in enumerate(SLIDES,1):
 ndoc.add_heading(f'{i:02d}. {s["title"].replace(chr(10)," ")}',2);ndoc.add_paragraph(s['notes']);ndoc.add_paragraph('핵심: '+s['take'])
ndoc.save(HERE/'FlyFlash_Speaker_Notes_KO.docx')

meta={'slides':len(SLIDES),'main_slides':18,'appendix_slides':4,'estimated_minutes':sum(s['seconds'] for s in SLIDES)/60,
      'planned_paper_pages':len(PAGES),'slide_bounds_violations':checks,'new_physics_calls':0,
      'source_commit':'d600b655b27c52986124fdb48f6b968144e5e9f2'}
(HERE/'build_metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
assert not checks, checks
print(json.dumps(meta,ensure_ascii=False))
