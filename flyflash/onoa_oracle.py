"""Persistent Node bridge to the preserved ONOA engine; no new transport laws."""
from __future__ import annotations
import atexit
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]

class ONOA:
    def __init__(self):
        node = os.environ.get('FLYFLASH_NODE') or shutil.which('node')
        if not node:
            raise RuntimeError('Install Node.js >=20 and add node to PATH (or set FLYFLASH_NODE)')
        self.process = subprocess.Popen([node, str(ROOT/'scripts/onoa-worker.mjs')], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=None, text=True, encoding='utf-8', bufsize=1)
        atexit.register(self.close)
        self.metadata = self.request({'op':'describe'})

    def close(self):
        if self.process.poll() is None:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                self.process.wait(timeout=2)

    def request(self, payload):
        self.process.stdin.write(json.dumps(payload, allow_nan=False)+'\n')
        self.process.stdin.flush()
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError('Node physics worker exited; check Node version and engine files')
        message = json.loads(line)
        if not message['ok']:
            raise RuntimeError(message['error'])
        return message['result']

    def describe(self):
        variables = [
          ('dtox_nm',[2,6],'nm','DTOX thickness',.1),
          ('trap_nm',[4,10],'nm','charge trap layer thickness',.1),
          ('trap_e18',[10,60],'1e18 cm^-3','primary electron trap density',None),
          ('sio_box_nm',[4,10],'nm','SiO2 blocking oxide thickness',.1),
          ('alo_box_nm',[3,9],'nm','Al2O3 blocking oxide thickness',.1),
          ('radius_nm',[10,500],'nm','channel-side cylindrical radius',None),
          ('n_peak_pos',[.15,.85],'fraction','N bump center; channel=0, trap=1',None),
          ('n_width',[.05,.3],'fraction','N bump width relative to DTOX thickness',None),
          ('n_height',[0,40],'at.%','additive N bump coefficient',None),
          ('n_left',[0,10],'at.%','channel boundary N concentration',None),
          ('n_right',[0,10],'at.%','trap boundary N concentration',None),
          ('n_skew',[-.7,.7],'dimensionless','relative right/left width asymmetry',None)]
        def metric(unit,meaning,target,scale):
            return dict(unit=unit,meaning=meaning,direction='max',reference=0.0,scale=scale,target=target,available=True)
        metrics = {
          'pgm':metric('V','fixed +21 V / 10 us PGM threshold shift',4,10),
          'ers':metric('V','magnitude of fixed -20 V / 100 us ERS threshold shift',2,10),
          'retention_e':metric('%','PGM-stored electron retention at 10 years and 85 C (native semiempirical envelope)',85,100),
          'retention_h':{**metric('%','independent hole retention unavailable',85,100),'available':False,
                         'reason':'evaluateStackHighFidelity only exports retention of the PGM electron-stored state'},
          'memory_window':metric('V','native fixed-pulse PGM/ERS threshold separation',6,10)}
        return dict(engine_id='preserved_onoa_dtox',engine_version=self.metadata['physics_version'],
            evidence_level='EXISTING_COMPACT_MODEL_NOT_INDEPENDENTLY_CALIBRATED',
            variables=[dict(name=n,bounds=b,unit=u,meaning=m,step=s) for n,b,u,m,s in variables],
            metrics=metrics,fixed_conditions=self.metadata['project'],
            source_files=[str(ROOT/p) for p in ['scripts/onoa-worker.mjs','vendor/dtox_engineering/lib/onoa-core.js',
                'vendor/dtox_engineering/lib/ers-transport.js','vendor/dtox_engineering/SNAPSHOT.json']],
            source_commit='d41a75b809d712eb92b05dd1deba7d47fbd7fd16',
            profile=dict(thickness_variable='dtox_nm',thickness_unit='nm',peak_position='n_peak_pos',
                peak_width='n_width',peak_height='n_height',left_boundary='n_left',right_boundary='n_right',
                asymmetry='n_skew',N_unit='at.%',N_bounds=[0,50]),
            limitations=['EBD preserved as soft material-development requirement; readiness reported separately',
                'FN/DT/PF/TAT decomposition and independent hole retention not supplied',
                'Exact legacy coarse/refine does not share this bounded compact parameter space or per-call budget API',
                'Nominal 1 Angstrom profile indices and native material bin-center spacing differ; both preserved'])

    def validate(self, candidate, profile, conditions):
        # Fast pool precheck uses exported PROJECT_INPUT_LIMITS; selected calls
        # additionally reuse normalizeProject/normalizeStack in the Node engine.
        errors=[]
        lo,hi=self.metadata['input_limits']['radiusNm']
        if not lo<=candidate['radius_nm']<=hi:
            errors.append(dict(name='native_radius_limit',magnitude=1))
        for name in ['pgmPulseUs','ersPulseUs']:
            lo,hi=self.metadata['input_limits'][name]
            if not lo<=conditions[name]<=hi:
                errors.append(dict(name='native_pulse_limit:'+name,magnitude=1))
        if len(profile['N']) != round(candidate['dtox_nm']*10)+1:
            errors.append(dict(name='native_profile_grid',magnitude=1))
        return errors

    def canonical_input(self, candidate, profile, conditions):
        # Exactly the varying inputs forwarded to the preserved Node engine.
        # Zero bump height makes its center/width/skew physically redundant.
        return {"design": {k:candidate[k] for k in ["dtox_nm","trap_nm","trap_e18",
            "sio_box_nm","alo_box_nm","radius_nm"]}, "N_at_percent":profile["N"]}

    def evaluate(self, candidate, profile, conditions):
        return self.request(dict(op='evaluate',candidate=candidate,profile=profile))

def create():
    return ONOA()
