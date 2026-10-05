"""Adapter parity and absent-output handling; original engine is never rewritten."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from flyflash.oracle import Oracle
from flyflash.search import successful

ROOT=Path(__file__).resolve().parents[1]

@unittest.skipUnless(shutil.which('node'), 'Node.js unavailable')
class NativeAdapter(unittest.TestCase):
    def test_source_snapshot_and_parity(self):
        snap=ROOT/'vendor/dtox_engineering'
        for item in json.loads((snap/'SNAPSHOT.json').read_text())['files']:
            b=(snap/item['path']).read_bytes()
            self.assertEqual(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),item['git_blob_sha'])
        oracle=Oracle('flyflash.onoa_oracle:create')
        c=oracle.space.decode([.5]*12)
        result=oracle.evaluate(c)
        self.assertEqual(result['status'],'ok',result.get('error'))
        m=result['native']['metrics']
        self.assertEqual(result['metrics']['pgm'],m['fixedPgmDeltaVthV'])
        self.assertEqual(result['metrics']['ers'],-m['fixedErsDeltaVthV'])
        self.assertEqual(result['metrics']['memory_window'],m['memoryWindowV'])
        self.assertIsNone(result['metrics']['retention_h'])
        self.assertEqual(len(oracle.utility(result['metrics'])),4)
        self.assertNotIn('retention_h',oracle.metric_names)
        self.assertFalse(result['intermediates']['pgm']['FN']['available'])
        # Independent direct invocation of unchanged JS engine for exact parity.
        script="""import {evaluateStackHighFidelity} from './vendor/dtox_engineering/lib/onoa-core.js';
          let text='';for await(const chunk of process.stdin)text+=chunk;
          const {stack,project}=JSON.parse(text);console.log(JSON.stringify(evaluateStackHighFidelity(stack,project).metrics));"""
        original=oracle.engine.request(dict(op='validate',candidate=c,profile=oracle.space.profile(c)))
        direct=json.loads(subprocess.check_output(['node','--input-type=module','-e',script],
            input=json.dumps(original),text=True,encoding='utf-8',cwd=ROOT))
        self.assertEqual(m,direct)
        oracle.engine.close()

    def test_physical_intervention_changes_only_requested_variable(self):
        from flyflash.explain import perturb
        oracle=Oracle('flyflash.onoa_oracle:create')
        c=oracle.space.decode([.37]*12)
        c['trap_e18']=38.25348195247341
        j=oracle.space.names.index('n_peak_pos')
        changed,_,_=perturb(oracle,c,j,.05)
        self.assertNotEqual(changed['n_peak_pos'],c['n_peak_pos'])
        for k in c:
            if k!='n_peak_pos':self.assertEqual(c[k],changed[k])
        oracle.engine.close()

    def test_physically_identical_profiles_have_one_key(self):
        oracle=Oracle('flyflash.onoa_oracle:create')
        c=oracle.space.decode([.37]*12);c['n_height']=0
        other=dict(c,n_peak_pos=.7,n_width=.2,n_skew=-.6)
        self.assertNotEqual(c,other)
        self.assertEqual(oracle.input_key(c),oracle.input_key(other))
        c['n_height']=other['n_height']=10
        self.assertNotEqual(oracle.input_key(c),oracle.input_key(other))
        oracle.engine.close()

    def test_soft_constraints_retained(self):
        r=dict(status='ok',violations=[dict(name='EBD',hard=False)])
        self.assertEqual(successful([r]),[r])
        r['violations'][0]['hard']=True
        self.assertEqual(successful([r]),[])

if __name__=='__main__':unittest.main()
