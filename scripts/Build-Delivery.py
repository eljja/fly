"""Package reviewed source/models and full raw evidence separately."""
import argparse
import json
from pathlib import Path
import subprocess
import zipfile
import hashlib

p=argparse.ArgumentParser();p.add_argument('--run',default='runs/physics_unique64');p.add_argument('--destination',default='.');p.add_argument('--source-only',action='store_true');a=p.parse_args()
repo=Path(__file__).resolve().parents[1];root=repo/a.run;dest=Path(a.destination);dest.mkdir(parents=True,exist_ok=True)
files=[repo/x for x in subprocess.check_output(['git','ls-files'],cwd=repo,text=True).splitlines()]
for f in root.rglob('*'):
 if not f.is_file() or f.suffix=='.tmp' or '__pycache__' in f.parts:continue
 relative=f.relative_to(root)
 if 'evaluations' in relative.parts or 'oracle_evaluations' in relative.parts or relative.parts[0]=='candidate_explanations':continue
 files.append(f)
paths=sorted(set(files))
source=dest/'flyflash-deliverable.zip';full=dest/'flyflash-physics-results.zip'
packages=[(source,paths)]
if not a.source_only:packages.append((full,[f for f in root.rglob('*') if f.is_file() and f.suffix!='.tmp' and '__pycache__' not in f.parts]))
for target,selected in packages:
 with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
  for i,f in enumerate(selected):
   z.write(f,f.relative_to(repo))
   if (i+1)%2000==0:print(f'{target.name}: {i+1}/{len(selected)} files',flush=True)
 h=hashlib.sha256()
 with target.open('rb') as s:
  for chunk in iter(lambda:s.read(1<<20),b''):h.update(chunk)
 print(json.dumps(dict(path=str(target),files=len(selected),bytes=target.stat().st_size,sha256=h.hexdigest())),flush=True)
