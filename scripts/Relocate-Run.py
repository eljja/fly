"""Relocate saved run paths only after exact code/engine/schema parity checks.
Original provenance is backed up. No evaluations, metrics, or weights are changed.
"""
import argparse
import copy
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from flyflash.oracle import Oracle
from flyflash.util import digest, fingerprint, read_json,write_json,runtime


def relocate(root):
    root=Path(root);manifest=read_json(root/'manifest.json');config=read_json(root/'config.json')
    current=Oracle(config['oracle'])
    code={p.name:digest(p) for p in sorted((Path(__file__).resolve().parents[1]/'flyflash').glob('*.py'))}
    if code!=manifest['experiment_code_sha256']:raise RuntimeError('Experiment code changed; relocation refused')
    schema=read_json(root/'oracle_schema.json');old_schema=copy.deepcopy(schema);new_schema=copy.deepcopy(current.schema)
    old_schema.pop('source_files',None);new_schema.pop('source_files',None)
    if old_schema!=new_schema:raise RuntimeError('Physics schema/conditions changed; relocation refused')
    old=manifest['oracle'];new=current.identity
    if old['factory']!=new['factory'] or old['source_sha256']!=new['source_sha256']:
        raise RuntimeError('Oracle implementation changed; relocation refused')
    def files_by_name(files):
        result={}
        for name,value in files.items():
            basename=name.replace('\\','/').rsplit('/',1)[-1]
            if basename in result:raise RuntimeError('Ambiguous engine filename; relocation refused')
            result[basename]=value
        return result
    if files_by_name(old['declared_engine_files'])!=files_by_name(new['declared_engine_files']):
        raise RuntimeError('Native engine/worker changed; relocation refused')
    if old==new:
        current.engine.close() if hasattr(current.engine,'close') else None
        return {'changed':False,'reason':'Paths already match'}
    backups=root/'relocation_history';backups.mkdir(exist_ok=True)
    number=len(list(backups.glob('*_manifest.json')))
    write_json(backups/f'{number:03d}_manifest.json',manifest)
    write_json(backups/f'{number:03d}_oracle_schema.json',schema)
    manifest['oracle']=new
    frozen={k:manifest[k] for k in ['config','oracle','code_version','experiment_code_sha256']}
    manifest['experiment_sha256']=fingerprint(frozen)
    event={'code_sha_verified':True,'engine_sha_verified':True,'schema_except_paths_identical':True,
           'previous_manifest_sha256':fingerprint(read_json(backups/f'{number:03d}_manifest.json')),
           'new_runtime':runtime(),'script_sha256':digest(__file__),'no_oracle_evaluations':True}
    manifest.setdefault('relocations',[]).append(event)
    write_json(root/'oracle_schema.json',current.schema);write_json(root/'manifest.json',manifest)
    current.engine.close() if hasattr(current.engine,'close') else None
    return {'changed':True,'event':event}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);a=p.parse_args()
    print(relocate(a.run))
