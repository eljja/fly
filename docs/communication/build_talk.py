"""Rebuild only the presentation and speaker notes, with page-local terminology."""
from pathlib import Path
import json
import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR,PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from docx import Document
from docx.shared import Pt as DocPt
from docx.oxml.ns import qn
from talk_content import SLIDES,REVISION
from slide_glossary import entries_for,wrap_entries,visible_text

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];ASSETS=HERE/'assets'
FONT='Noto Sans CJK KR';NAVY='142636';TEAL='148B85';CORAL='C96A53';GREY='526571';PALE='EDF4F3';IVORY='F6F3EC';WHITE='FFFFFF'
prs=Presentation();prs.slide_width=Inches(13.333333);prs.slide_height=Inches(7.5)
prs.core_properties.title='계산할 설계를 더 잘 고를 수 있을까?'
prs.core_properties.subject='구현·기여 중심 발표 / 본문 20장 + 부록 4장 / 페이지별 약자 설명'
prs.core_properties.author='FlyFlash project'
prs.core_properties.comments='Revised 2026-10-26. Existing experiment results only; no new physics calls.'

def box(sl,x,y,w,h,color=PALE,line=None):
 s=sl.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h));s.fill.solid();s.fill.fore_color.rgb=RGBColor.from_string(color)
 if line:s.line.color.rgb=RGBColor.from_string(line)
 else:s.line.fill.background()
 s._element.spPr.append(OxmlElement('a:effectLst'));return s
def tx(sl,t,x,y,w,h,size=22,color=NAVY,bold=False,align=None):
 s=sl.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));f=s.text_frame;f.clear();f.word_wrap=True
 f.margin_left=f.margin_right=f.margin_top=f.margin_bottom=0
 for i,line in enumerate(t.split('\n')):
  p=f.paragraphs[0] if i==0 else f.add_paragraph();p.text=line;p.font.name=FONT;p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=RGBColor.from_string(color)
  p.space_after=Pt(4);p.line_spacing=1.12
  if align is not None:p.alignment=align
  for r in p.runs:
   ea=OxmlElement('a:ea');ea.set('typeface',FONT);r._r.get_or_add_rPr().append(ea)
 return s
def pic(sl,name,x,y,w,h):
 p=ASSETS/name
 with Image.open(p) as im:a,b=im.size
 k=min(w/a,h/b);a*=k;b*=k
 return sl.shapes.add_picture(str(p),Inches(x+(w-a)/2),Inches(y+(h-b)/2),width=Inches(a),height=Inches(b))
def bullet(sl,t,x,y,w,size=20):
 box(sl,x,y+.12,.07,.07,TEAL);return tx(sl,t,x+.18,y,w-.18,.42,size)
def card(sl,x,y,w,h,title,body,accent=TEAL,size=21):
 box(sl,x,y,w,h,PALE if accent==TEAL else IVORY)
 box(sl,x,y,.055,h,accent)
 tx(sl,title,x+.2,y+.18,w-.4,.58,23,accent,True)
 tx(sl,body,x+.2,y+.95,w-.4,h-1.05,size)
def arrow(sl,x,y):
 s=sl.shapes.add_shape(MSO_SHAPE.CHEVRON,Inches(x),Inches(y),Inches(.35),Inches(.36));s.fill.solid();s.fill.fore_color.rgb=RGBColor.from_string(TEAL);s.line.fill.background();s._element.spPr.append(OxmlElement('a:effectLst'))
def three(sl,data,y=1.95,h=3.35):
 for i,(title,body) in enumerate(data):card(sl,.55+4.16*i,y,3.94,h,title,body,TEAL if i<2 else CORAL)
def table(sl,headers,rows,x=.6,y=1.75,w=12.15,h=3.7,size=15):
 t=sl.shapes.add_table(len(rows)+1,len(headers),Inches(x),Inches(y),Inches(w),Inches(h)).table
 for i,row in enumerate([headers]+rows):
  for j,val in enumerate(row):
   c=t.cell(i,j);c.text=str(val);c.margin_left=Inches(.1);c.margin_right=Inches(.05);c.margin_top=c.margin_bottom=Inches(.015);c.vertical_anchor=MSO_ANCHOR.MIDDLE
   c.fill.solid();c.fill.fore_color.rgb=RGBColor.from_string(TEAL if i==0 else PALE if i%2 else WHITE)
   for p in c.text_frame.paragraphs:
    p.font.name=FONT;p.font.size=Pt(size);p.font.bold=(i==0);p.font.color.rgb=RGBColor.from_string(WHITE if i==0 else NAVY)
    for r in p.runs:
     ea=OxmlElement('a:ea');ea.set('typeface',FONT);r._r.get_or_add_rPr().append(ea)
 return t

cons=json.loads((ROOT/'docs/gate_stack_shortlist/conservative_operation.json').read_text())['results']
cands=json.loads((ROOT/'docs/gate_stack_shortlist/candidates.json').read_text())
means=pd.read_csv(HERE/'sources/method_means.csv').set_index('method')
TABLES={
 'designs':(['ID','trap','SiO₂','Al₂O₃','Nt','R','N: 채널→trap'],[[r['id'],f'{r["candidate"]["trap_nm"]:.1f}',f'{r["candidate"]["sio_box_nm"]:.1f}',f'{r["candidate"]["alo_box_nm"]:.1f}',f'{r["candidate"]["trap_e18"]:.2f}',f'{r["candidate"]["radius_nm"]:.2f}',f'{r["candidate"]["n_left"]:.3f}→{r["candidate"]["n_right"]:.3f}'] for r in cands]),
 'candidate_metrics':(['ID','PGM (V)','ERS (V)','Ret. (%)','Window (V)'],[[r['id']]+[f'{r["metrics"][k]:.4f}' for k in ['pgm','ers','retention_e','memory_window']] for r in cons]),
 'comparison':(['방법','전체 HV','제약 충족 HV','목표+제약 (개)','시간 (초)'],[[name,f'{means.loc[m,"hypervolume"]:.3f}',f'{means.loc[m,"hypervolume_material_ready"]:.3f}',f'{means.loc[m,"target_count_material_ready"]:.2f}',f'{means.loc[m,"wall_elapsed_s"]:.2f}'] for m,name in zip(['flywire','rewired','mlp','coarse_refine','sobol','tpe'],['FlyWire','재배선','MLP','coarse-refine','Sobol','TPE'])])}
audits=[];notes_md=['# 발표자 원고 — 구현과 기여 중심 개정','',REVISION,'','본문 20장 + 부록 4장. 페이지별 약자 설명은 슬라이드 하단 및 이 원고에 반복 수록한다.','']
nd=Document();ns=nd.styles['Normal'];ns.font.name=FONT;ns.font.size=DocPt(10.5);ns._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),FONT)
nd.add_heading('FlyFlash 발표자 원고',0);nd.add_paragraph(REVISION+' · 본문 20장 + 부록 4장')
for n,d in enumerate(SLIDES,1):
 sl=prs.slides.add_slide(prs.slide_layouts[6]);dark=d['kind']=='closing'
 sl.background.fill.solid();sl.background.fill.fore_color.rgb=RGBColor.from_string(NAVY if dark else IVORY if d['kind']=='cover' else WHITE)
 box(sl,0,0,.15,7.5,TEAL)
 tx(sl,'FLYFLASH  /  문제 → 구현 → 근거 → 다음 검증',.5,.22,11,.3,10,TEAL,True)
 if d['kind'] not in ['cover','closing']:tx(sl,d['title'],.5,.72,12.3,.85,29,NAVY,True)
 source=tx(sl,d.get('source',''),.53,7.21,11.8,.2,8.4,GREY);source.name='SOURCE_FOOTER'
 tx(sl,f'{n:02d}',12.4,7.16,.4,.26,10,TEAL,True,PP_ALIGN.RIGHT)
 kind=d['kind']
 if kind=='cover':
  pic(sl,'fruit_fly_concept.png',6.55,1.15,6.3,4.2)
  tx(sl,d['title'],.58,1.45,7.3,1.5,36,NAVY,True)
  tx(sl,d['subtitle'],.6,3.25,7.1,1.1,23,GREY)
  tx(sl,REVISION+' · 본문 20장 / 약 17분',.6,4.9,7.2,.35,13,TEAL)
  tx(sl,'그림: AI 생성 개념 일러스트',9.8,7.2,2.7,.2,8,GREY)
 elif kind=='problem':
  three(sl,[('여러 변수를 함께 결정','층 두께 4개\ntrap 밀도·반경\nN 프로파일 6개 변수'),('성능 사이의 충돌','PGM·ERS: 잘 쓰고 지우기\nRetention: 오래 보존하기\n전계: 재료 한도 지키기'),('제한된 평가 예산','가능한 모든 조합을\n같은 정밀도로 계산하기는\n비용이 커질 수 있다.')])
 elif kind=='question':
  tx(sl,'같은 초기점 + 같은 물리 계산기 + 같은 평가 예산',.7,1.8,12,.65,26,TEAL,True)
  card(sl,.6,2.65,5.9,2.65,'비교할 것','어떤 선택기가 더 좋은 절충안을 찾는가?\n재료 제약을 지키는가?\n계산 횟수와 시간이 줄어드는가?',size=20)
  card(sl,6.8,2.65,5.9,2.65,'초파리를 쓰는 이유는 “가설”','고정 연결 구조가 작은 데이터에서\n학습 방향을 제한해 도움이 될 수 있는가?\n재배선·MLP·TPE와 비교해 확인한다.',CORAL,size=20)
 elif kind=='implementation':
  rows=[['1  입력 어댑터','두께·trap·반경·N 매개변수 → 1 Å 격자 → 원본 계산기 입력'],['2  그래프·선택기','공식 연결망 전처리 + 고정 그래프 학습 + 성능·불확실성 예측'],['3  비교 실행기','6개 방법 / 동일 초기점·예산 / 물리 입력 중복 제거'],['4  검증·해석','새 입력 검증 / 수치 분할 비교 / 변수 개입 / 경로 차단'],['5  재현·내보내기','입력·중간값·seed·출처·모델 저장 / 재개 / 후보 JSON / 자동 검사']]
  t=table(sl,['구현한 기능','구체적으로 연결한 일'],rows,size=18);t.columns[0].width=Inches(2.8);t.columns[1].width=Inches(9.35)
 elif kind=='figure':
  count=len(d.get('bullets',[]));pic(sl,d['figure'],.65,1.65,12.0,2.72 if count>2 else 2.95)
  for i,t in enumerate(d.get('bullets',[])):bullet(sl,t,.76,(4.38 if count>2 else 4.65)+i*.36,12,19.5)
 elif kind=='graph':
  pic(sl,d['figure'],.55,1.65,5.7,3.85)
  for i,t in enumerate(d['bullets']):bullet(sl,t,6.65,1.9+i*.78,6.05,20)
 elif kind=='architecture':
  cards=[('12개 설계 변수','두께·밀도·반경\nN 프로파일'),('입력 투영','학습 가능한\n입력층'),('공식 고정 그래프','256개 노드\n메시지 전달 2회'),('평균 풀링·출력','학습 가능한\n출력층')]
  for i,(h,b) in enumerate(cards):
   x=.6+i*3.13;box(sl,x,2.0,2.8,1.8,PALE);tx(sl,h,x+.12,2.15,2.56,.45,20,TEAL,True);tx(sl,b,x+.12,2.78,2.56,.8,19)
   if i<3:arrow(sl,x+2.82,2.75)
  tx(sl,'예측: PGM · ERS · 전자 retention · memory window',.7,4.22,12,.55,24,NAVY,True)
  tx(sl,'두 모델의 예측 차이로 불확실성을 추정하고, 다음 후보 선택에 활용',.7,4.94,12,.4,19,GREY)
 elif kind=='controls':
  rows=[['FlyWire','공식 초파리 배선'],['재배선','노드별 입·출력 연결 수와 총 연결 수를 보존한 무작위 배선'],['MLP','비슷한 학습 파라미터 수의 그래프 없는 신경망'],['TPE / Sobol','확률 기반 순차 탐색 / 공간을 고르게 살피는 표본'],['일반 coarse-refine','넓게 탐색한 뒤 우수점 주변을 세밀하게 탐색']]
  t=table(sl,['방법','무엇을 검증하는가'],rows,size=18);t.columns[0].width=Inches(3);t.columns[1].width=Inches(9.15)
 elif kind=='verification':
  three(sl,[('모델 내부 검사','입력 변수 기여도\n뉴런·연결·경로 활성\n경로 차단과 무작위 차단 대조'),('물리 계산기 개입','주요 변수를 실제로 변경\n전계·장벽·전압 분배 확인\nPGM·ERS·보존 변화와 대조'),('증거 수준 구분','모델 내부의 연관\n계산기에서 확인한 관계\n독립 TCAD·실측의 관계')],h=3.4)
 elif kind=='funnel':
  for i,(num,head,body) in enumerate([('280','실제 입력이 다른 제안','초기점과 중복을 제외'),('84','조건을 만족한 후보','24·48단계로 재검산'),('10','검토할 설계 목록','차이 기준으로 변형 선택')]):
   x=.6+i*4.17;box(sl,x,2.0,3.9,2.8,PALE);tx(sl,num,x+.18,2.2,3.5,.85,48,TEAL,True);tx(sl,head,x+.18,3.35,3.5,.45,22,NAVY,True);tx(sl,body,x+.18,4.1,3.5,.4,18,GREY)
  tx(sl,'공통 초기점 제외: 제안 288개 → 물리 입력 중복 제거 → 280개',.72,5.05,12,.35,18)
 elif kind=='gain':
  pic(sl,d['figure'],.65,1.65,7.7,3.65)
  card(sl,8.6,1.85,4.1,3.35,'같이 바뀐 조건','반경: B0 55 → F01 500 nm\n층 두께·trap 밀도도 변경\n\nB0는 목표를 모두 만족하는\n최적화된 기준 설계가 아님',CORAL,size=19)
 elif kind=='operation':
  three(sl,[('원래 +21/−20 V','10개 모두 EBD×1.2 충족\n하지만 명목 EBD×1.0 미달\n엄격한 수치 분할 기준 미달'),('후속 +19/−19 V','10/10 성능 목표 충족\n10/10 명목 EBD×1.0 충족\n10/10 수치 분할 기준 충족'),('추천 전에 남은 확인','명목 전계 사용률 약 95–97%\n공정 변동 여유는 아직 미검증\n독립 소자 데이터와 대조 필요')],h=3.4)
 elif kind=='contrast':
  card(sl,.6,1.9,5.9,3.45,'목표 + 재료 조건을 만족한 후보','FlyWire  14.50개 / 실행\n재배선    14.67개 / 실행\n\n좋은 영역 발견은 주로 seed31에 집중',size=23)
  card(sl,6.8,1.9,5.9,3.45,'초파리만의 장점인가?','재배선도 동일한 최고 설계를 발견\n(seed31 / graph11의 전체 입력 동일)\n\n시간: FlyWire 43.42초 / TPE 10.25초',CORAL,size=20)
 elif kind=='difference':
  rows=[['연결 구조의 출처','공식 뉴런 ID·방향·체크섬으로 배선을 추적'],['비교의 공정성','같은 계산기·초기점·예산, 실제 입력 중복 제거'],['검증 가능한 설명','기여도뿐 아니라 경로 차단과 물리 변수 개입'],['결과의 재현성','정확한 입력·모델·seed·중간값 저장 및 재개'],['주장의 경계','모델 연관 / 계산기 확인 / 독립 실측을 구분']]
  t=table(sl,['관점','이번에 구현한 방식'],rows,size=18);t.columns[0].width=Inches(3);t.columns[1].width=Inches(9.15)
 elif kind=='advantages':
  card(sl,.6,1.9,5.9,3.45,'확보한 장점','후보 선택 → 계산 → 재학습을 자동 연결\n검토할 실제 설계 10개와 정확한 입력\n같은 조건으로 대조·재실행할 수 있는 기록\n실패·반례를 다음 실험 조건으로 전환',size=20)
  card(sl,6.8,1.9,5.9,3.45,'아직 주장할 수 없는 장점','초파리 고유 배선의 일반적 성능 우위\nTPE보다 빠른 실행 또는 계산 횟수 절감\n전문가보다 나은 설계 능력\n실제 공정·소자에서의 성능 향상',CORAL,size=20)
 elif kind=='validation':
  three(sl,[('코드·수치','Windows·Ubuntu: 27개 검사\n후보 입력 재실행 통과\nCI와 수치 검산 기록 보존'),('예측·설명의 한계','원래 불확실성 과소평가\n보정 후에도 예측 구간이 넓음\n변화 방향 불일치 21 / 75'),('외부 물리 검증','논문 수치·TCAD·실측\n조건 일치 정량 대조 미완료\n따라서 소자 성능 인증은 아님')],h=3.4)
 elif kind=='roadmap':
  three(sl,[('1  물리 신뢰 확보','조건이 맞는 논문·TCAD 사례\n보정 자료와 외부 검증 분리\n물리 평가기의 적용 범위 확인'),('2  현실 조건의 비교','동일 반경·공정 가능한 범위\n같은 데이터의 구조 비교\n같은 예산의 실제 탐색 비교'),('3  계속할 기준 고정','주지표: 제약 충족 HV\nTPE·재배선 대비 반복 개선\n실용적 개선 문턱을 사전 결정')],h=3.4)
 elif kind=='closing':
  tx(sl,d['title'],.65,1.15,12,1.0,34,WHITE,True)
  for i,(head,body) in enumerate([('만든 것','자동 설계 탐색·동일 조건 비교·반례 검증 체계'),('얻은 것','계산기에서 검토할 후보 10개와 고유 효과 미확인 결과'),('다음 목표','현실적인 조건에서 같은 비용으로 반복되는 설계 개선')]):
   tx(sl,head,.72,2.65+i*.83,2.2,.4,22,'8BD0C7',True);tx(sl,body,2.85,2.65+i*.83,9.7,.48,23,WHITE)
 elif kind=='table':table(sl,*TABLES[d['table']],size=14 if d['table']!='comparison' else 18)
 elif kind=='references':
  rows=[('공식 연결 데이터','FlyWire v783 · DOI 10.5281/zenodo.10676866'),('배경 논문','Dorkenwald et al. · Nature 634 (2024), 124–138'),('대조 방법','Bergstra et al. · Algorithms for Hyper-Parameter Optimization (2011)'),('실험·설계·재현 자료','github.com/eljja/fly · docs/communication'),('그림의 성격','초파리: AI 개념 그림 / 연결망·성능 도표: 실제 저장 데이터')]
  for i,(a,b) in enumerate(rows):tx(sl,a,.7,1.9+i*.67,2.5,.5,18,TEAL,True);tx(sl,b,3.25,1.9+i*.67,9.5,.5,17)
 box(sl,.5,5.65,12.3,.45,PALE);tx(sl,d['take'],.7,5.74,11.9,.3,15.5,TEAL,True)
 # Leave a metric margin for Office's Korean/Latin font fallback and spacing.
 keys,entries=entries_for(sl,d.get('figure'));lines=wrap_entries(entries,width_pt=800,size_pt=10.5)
 assert len(lines)<=5,(n,len(lines),entries)
 glossary=tx(sl,'\n'.join(lines),.53,6.23,12.15,.89,10.5,'C7DAD8' if dark else GREY);glossary.name='PAGE_GLOSSARY'
 for p in glossary.text_frame.paragraphs:p.space_after=Pt(0);p.space_before=Pt(0);p.line_spacing=Pt(12)
 sl.notes_slide.notes_text_frame.text=f'[{n:02d}] {d["title"].replace(chr(10)," ")}\n권장 시간: {d["seconds"]}초\n\n{d["notes"]}\n\n페이지 약자·기호·용어\n'+'\n'.join(entries)+'\n\n'+d.get('source','')
 audits.append({'slide':n,'title':d['title'],'terms':keys,'definitions':entries,'lines':len(lines),'font_pt':10.5,'figure_terms_checked':d.get('figure')})
 notes_md += [f'## {n:02d}. {d["title"].replace(chr(10)," ")}',f'권장 {d["seconds"]}초' if d['seconds'] else '질의응답용 부록','',d['notes'],'','**이 페이지의 약자·기호·용어**','']+['- '+x for x in entries]+['']
 nd.add_heading(f'{n:02d}. {d["title"].replace(chr(10)," ")}',2);nd.add_paragraph(d['notes']);pp=nd.add_paragraph(' / '.join(entries))
 for r in pp.runs:r.font.size=DocPt(8)

outside=[]
for i,sl in enumerate(prs.slides,1):
 for sh in sl.shapes:
  if sh.left<0 or sh.top<0 or sh.left+sh.width>prs.slide_width+100 or sh.top+sh.height>prs.slide_height+100:outside.append([i,sh.name])
assert not outside,outside
prs.save(HERE/'FlyFlash_Talk_KO.pptx');nd.save(HERE/'FlyFlash_Speaker_Notes_KO.docx')
(HERE/'SPEAKER_NOTES_KO.md').write_text('\n'.join(notes_md),encoding='utf-8')
(HERE/'slide_glossary_audit.json').write_text(json.dumps(audits,ensure_ascii=False,indent=2)+'\n')
md=['# 발표 개정: 문제·구현·기여를 중심으로','',REVISION,'','본문 20장 + 부록 4장. 새 물리 실험을 추가한 개정이 아니라 기존 증거를 설명하는 구조와 페이지별 용어 풀이를 수정한 것이다.','']
for i,d in enumerate(SLIDES,1):md += [f'## {i:02d}. {d["title"].replace(chr(10)," ")}',d['notes'],'','**핵심:** '+d['take'],'']
(HERE/'TALK_OUTLINE_KO.md').write_text('\n'.join(md))
meta={'slides':24,'main_slides':20,'appendix_slides':4,'estimated_minutes':sum(d['seconds'] for d in SLIDES)/60,'paper_pages':14,'revision':REVISION,'glossary_on_all_slides':True,'maximum_glossary_lines':max(a['lines'] for a in audits),'minimum_glossary_font_pt':10.5,'slide_bounds_violations':outside,'new_physics_calls':0,'evidence_commit':'d600b655b27c52986124fdb48f6b968144e5e9f2'}
(HERE/'talk_build_metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n');print(json.dumps(meta,ensure_ascii=False))
