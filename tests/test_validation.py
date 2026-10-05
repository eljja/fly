"""Validation checks detect leakage, ignored controls and broken native state."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import numpy as np
from flyflash.oracle import Oracle
from flyflash.util import read_json
from validation.protocol import (generate_holdout,read_candidate_tail,prediction_scores,
    save_compressed,load_compressed,native_invariants)


class ValidationTests(unittest.TestCase):
    def test_exact_candidate_tail_and_atomic_compression(self):
        candidate={'dtox_nm':4.300000000000001,'radius_nm':48.06313524954021}
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'evaluation.json'
            path.write_text(json.dumps({'native':{'large':'x'*100000},'candidate':candidate},indent=2))
            self.assertEqual(read_candidate_tail(path),candidate)
            gz=Path(folder)/'saved.json.gz';save_compressed(gz,{'candidate':candidate})
            a=gz.read_bytes();self.assertEqual(load_compressed(gz)['candidate'],candidate)
            save_compressed(gz,{'candidate':candidate});self.assertEqual(a,gz.read_bytes())

    def test_novel_holdout_and_zero_height_alias(self):
        oracle=Oracle('flyflash.onoa_oracle:create')
        try:
            best=oracle.space.decode(np.full(len(oracle.space.names),.5));best['n_height']=0.
            alias=dict(best,n_peak_pos=.7,n_width=.05,n_skew=.7)
            self.assertEqual(oracle.input_key(best),oracle.input_key(alias))
            excluded={oracle.input_key(best)}
            config=dict(seed=44,global_candidates=8,local_candidates=8,local_sigma=.08)
            rows=generate_holdout(oracle,config,excluded,best)
            keys={r['physical_input_sha256'] for r in rows}
            self.assertEqual(len(keys),16);self.assertFalse(keys & excluded)
            self.assertEqual(rows,generate_holdout(oracle,config,excluded,best))
        finally:oracle.engine.close();oracle.engine.process.stdout.close()

    def test_error_and_measured_coverage(self):
        scores=prediction_scores(np.array([1.,3.,5.]),np.array([1.,2.,6.]),np.array([0.,.1,1.]),10.)
        self.assertAlmostEqual(scores['mae'],2/3);self.assertAlmostEqual(scores['ensemble_95_coverage'],2/3)
        self.assertAlmostEqual(scores['normalized_rmse'],np.sqrt(2/3)/10)

    def test_native_direct_parity_actual_steps_and_invariant_detection(self):
        # Small genuine native call: detects wrong adapter input or ignored steps.
        import importlib.util
        path=Path(__file__).resolve().parents[1]/'scripts/Validate-Physics.py'
        spec=importlib.util.spec_from_file_location('native_validation_test',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        oracle=Oracle('flyflash.onoa_oracle:create');native=module.Native()
        try:
            c=oracle.space.decode(np.full(len(oracle.space.names),.5));profile=oracle.space.profile(c)
            inputs=oracle.engine.request(dict(op='validate',candidate=c,profile=profile))
            adapted=oracle.evaluate(c);direct=native.evaluate(inputs,12)
            self.assertEqual(adapted['metrics'],direct['metrics'])
            refined=native.evaluate(inputs,24)
            self.assertEqual(refined['native']['metrics']['programTransientSteps'],24)
            self.assertTrue(all(native_invariants(refined).values()))
            refined['native']['physics']['program']['occupied'][0]+=1
            self.assertFalse(native_invariants(refined)['pgm_occupied_sum_V'])
        finally:
            native.close();native.process.stdout.close()
            oracle.engine.close();oracle.engine.process.stdout.close()


if __name__=='__main__':unittest.main()
