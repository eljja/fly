"""Recheck the published ten exact inputs without retraining or downloading data."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from flyflash.oracle import Oracle
from flyflash.util import read_json,write_json

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser();p.add_argument('--input',default='docs/gate_stack_shortlist/replay_inputs.json')
    p.add_argument('--output');p.add_argument('--conservative',action='store_true');a=p.parse_args()
    if a.output is None:a.output='runs/gate_stack_replay_conservative.json' if a.conservative else 'runs/gate_stack_replay.json'
    oracle=Oracle('flyflash.onoa_oracle:create')
    snapshot=ROOT/'vendor/dtox_engineering'
    for item in read_json(snapshot/'SNAPSHOT.json')['files']:
        data=(snapshot/item['path']).read_bytes()
        if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=item['git_blob_sha']:
            raise RuntimeError('Original engine file changed: '+item['path'])
    process=subprocess.Popen([oracle.engine.process.args[0],str(ROOT/'validation/native-worker.mjs')],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf-8',bufsize=1)
    rows=[];inputs=read_json(a.input);patch={}
    if a.conservative:
        data=read_json(Path(a.input).parent/'conservative_operation.json');patch=data['project_patch']
        expected={r['id']:r['metrics'] for r in data['results']}
        inputs=[dict(r,expected_metrics_48step=expected[r['id']]) for r in inputs]
    print(f'Replay {len(inputs)} designs at 48 native steps; ~{len(inputs)*.2:.1f}s oracle planning estimate; no learning.',flush=True)
    try:
        for r in inputs:
            profile,errors=oracle.validate(r['candidate'])
            if errors or oracle.input_key(r['candidate'])!=r['physical_input_sha256']:raise RuntimeError('Invalid or changed design '+r['id'])
            native_inputs=oracle.engine.request(dict(op='validate',candidate=r['candidate'],profile=profile))
            native_inputs['project'].update(patch)
            process.stdin.write(json.dumps(dict(**native_inputs,steps=48),allow_nan=False)+'\n');process.stdin.flush()
            response=json.loads(process.stdout.readline())
            if not response['ok']:raise RuntimeError(response['error'])
            result=response['result'];errors={k:abs(result['metrics'][k]-r['expected_metrics_48step'][k]) for k in oracle.metric_names}
            condition_ok=all(result['native']['project'].get(k)==v for k,v in patch.items())
            passed=(max(errors.values())<=.000100001 and condition_ok
                and result['native']['metrics']['currentMaterialReady'] and oracle.meets_targets(result['metrics']))
            rows.append(dict(id=r['id'],actual=result['metrics'],expected=r['expected_metrics_48step'],
                absolute_error=errors,passed=passed,material_ready=result['native']['metrics']['currentMaterialReady']))
            print(r['id'],result['metrics'],'PASS' if passed else 'FAIL',flush=True)
        write_json(a.output,dict(complete=True,designs=len(rows),passed=all(r['passed'] for r in rows),results=rows,
            project_patch=patch,independent_TCAD_measurement=False,physics_equations_modified=False))
        if not all(r['passed'] for r in rows):raise RuntimeError('Native replay differs from published values')
    finally:
        process.stdin.close();process.wait(timeout=5);process.stdout.close()
        oracle.engine.close();oracle.engine.process.stdout.close()


if __name__=='__main__':main()
