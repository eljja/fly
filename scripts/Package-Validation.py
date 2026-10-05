"""Archive full compressed validation evidence without rewriting earlier results."""
import argparse
import hashlib
from pathlib import Path
import zipfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from flyflash.util import read_json,write_json

p=argparse.ArgumentParser();p.add_argument('--validation',default='runs/validation_unique64')
p.add_argument('--calibration',default='runs/calibration_unique64');p.add_argument('--destination',default='..');a=p.parse_args()
repo=Path(__file__).resolve().parents[1];roots=[repo/a.validation,repo/a.calibration]
if not all(read_json(root/'status.json')['complete'] for root in roots):raise RuntimeError('Incomplete validation')
files=[f for root in roots for f in root.rglob('*') if f.is_file() and f.suffix!='.tmp' and '__pycache__' not in f.parts]
dest=Path(a.destination);dest.mkdir(parents=True,exist_ok=True);target=dest/'flyflash-validation-results.zip'
with zipfile.ZipFile(target,'w',allowZip64=True) as z:
    for f in sorted(files):
        z.write(f,f.relative_to(repo),compress_type=zipfile.ZIP_STORED if f.suffix in ['.gz','.png','.parquet'] else zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(target) as z:
    bad=z.testzip()
    if bad:raise RuntimeError('Archive CRC failed: '+bad)
    if len(z.namelist())!=len(set(z.namelist())):raise RuntimeError('Duplicate archive entry')
h=hashlib.sha256()
with open(target,'rb') as f:
    for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
metadata=dict(path=str(target.resolve()),files=len(files),bytes=target.stat().st_size,sha256=h.hexdigest(),crc_checked=True)
write_json(dest/'flyflash-validation-artifact.json',metadata);print(metadata,flush=True)
