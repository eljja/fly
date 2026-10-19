"""Artifact integrity and numerical checks, without calling the physical engine."""
from pathlib import Path
import hashlib,json,re
import fitz
import pandas as pd
from pptx import Presentation
from content import SLIDES,PAGES

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
paper=fitz.open(HERE/'FlyFlash_Paper_KO.pdf')
slides=fitz.open(HERE/'FlyFlash_Talk_KO.pdf')
notes=fitz.open(HERE/'FlyFlash_Speaker_Notes_KO.pdf')
deck=Presentation(HERE/'FlyFlash_Talk_KO.pptx')
assert len(paper)==len(PAGES)==14
assert len(slides)==len(deck.slides)==len(SLIDES)==22
assert all(s.notes_slide.notes_text_frame.text.strip() for s in deck.slides)
assert all(len(p.get_text())>150 for p in paper)
assert all(len(p.get_text())>100 for p in slides)
for s,d in zip(deck.slides,SLIDES):assert d['notes'] in s.notes_slide.notes_text_frame.text

outside=[];unembedded=[]
for name,pdf in [('paper',paper),('slides',slides),('notes',notes)]:
 for i,page in enumerate(pdf):
  for b in page.get_text('blocks'):
   if len(b)>6 and b[6]==0 and not (page.rect+(-1,-1,1,1)).contains(fitz.Rect(b[:4])):outside.append([name,i+1,b[:4]])
  for f in page.get_fonts():
   if f[0] and not pdf.extract_font(f[0])[3]:unembedded.append([name,f[3]])
assert not outside,outside
assert not unembedded,unembedded
combined='\n'.join(p.get_text() for p in paper)
for value in ['1.997','1.024','4.036','43.42','10.25','20.6376','6.6254','86.7832','82.1824']:
 assert value in combined,value
assert all(r['convergence_pass'] and r['material_ready'] for r in json.loads((ROOT/'docs/gate_stack_shortlist/conservative_operation.json').read_text())['results'] if r['id']!='B0')
f=pd.read_csv(HERE/'sources/comparison.csv')
g=f.groupby('method').mean(numeric_only=True)
assert round(g.loc['flywire','hypervolume'],6)==1.997396
assert round(g.loc['rewired','hypervolume_material_ready'],6)==1.024341
best=json.loads((ROOT/'docs/physics_unique64/best_candidates.json').read_text())
p=[r for r in best if r['seed']==31 and r['graph_seed']==11 and r['method'] in ['flywire','rewired']]
assert len(p)==2 and p[0]['best_candidate']==p[1]['best_candidate']

qa={'paper_pages':len(paper),'slides':len(slides),'speaker_notes_pages':len(notes),
    'all_22_slides_have_matching_notes':True,'all_pdf_fonts_embedded':True,
    'pdf_text_outside_page':outside,'numeric_checks_passed':True,
    'identical_best_design_control_verified':True,'new_physics_calls':0,
    'rendering':'LibreOffice headless in Linux; PDF previews visually inspected',
    'native_Windows_PowerPoint_rendering_performed':False,
    'independent_TCAD_measurement_validation':False}
(HERE/'document_validation.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2)+'\n')
entries=[]
for p in sorted(HERE.iterdir()):
 if p.is_file() and p.suffix in ['.pdf','.docx','.pptx','.md']:
  entries.append({'path':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
(HERE/'ARTIFACTS.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(qa,ensure_ascii=False))
