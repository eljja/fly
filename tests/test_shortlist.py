"""Meaningful guards against false attribution, duplicate designs and bad ranks."""
import unittest
import numpy as np
from flyflash.space import Space
from flyflash.util import read_json
from shortlist.selection import (actual_flywire_proposal,eligible,gains,
    improvement_score,design_separation,diverse_top)


class ShortlistChecks(unittest.TestCase):
    def test_common_initial_and_model_free_candidates_are_not_flywire_proposals(self):
        r=dict(source='shared_initial',status='ok',physical_input_sha256='x',prediction_before_evaluation={})
        self.assertFalse(actual_flywire_proposal(r,set()))
        r.update(source='flywire',prediction_before_evaluation={k:1 for k in ['pgm','ers','retention_e','memory_window']})
        self.assertTrue(actual_flywire_proposal(r,set()))
        self.assertFalse(actual_flywire_proposal(r,{'x'}))

    def test_gains_units_and_no_window_double_count(self):
        baseline=dict(pgm=4.,ers=2.,retention_e=80.,memory_window=6.)
        metrics=dict(pgm=8.,ers=4.,retention_e=88.,memory_window=12.)
        self.assertAlmostEqual(gains(metrics,baseline)['retention_e'],10)
        self.assertAlmostEqual(improvement_score(metrics,baseline),70.)
        self.assertEqual(improvement_score(dict(metrics,memory_window=1000.),baseline),70.)

    def test_constraint_and_regression_are_rejected(self):
        baseline=dict(pgm=5.,ers=4.,retention_e=82.,memory_window=9.)
        targets=dict(pgm=4.,ers=2.,retention_e=85.,memory_window=6.)
        r=dict(metrics=dict(pgm=6.,ers=5.,retention_e=86.,memory_window=11.),native={'metrics':{'currentMaterialReady':True}})
        self.assertTrue(eligible(r,baseline,targets))
        r['native']['metrics']['currentMaterialReady']=False;self.assertFalse(eligible(r,baseline,targets))
        r['native']['metrics']['currentMaterialReady']=True;r['metrics']['pgm']=4.5
        self.assertFalse(eligible(r,baseline,targets))

    def test_inactive_peak_parameters_do_not_create_design_diversity(self):
        space=Space(read_json('docs/physics_unique64/oracle_schema.json'));c=space.decode(np.full(len(space.names),.5));c['n_height']=0.
        alias=dict(c,n_peak_pos=.8,n_width=.25,n_skew=-.7)
        self.assertEqual(design_separation(space,c,alias),(0.,0.))
        rows=[dict(candidate=c,improvement_score_pct=2.,physical_input_sha256='a'),
              dict(candidate=alias,improvement_score_pct=1.,physical_input_sha256='b')]
        self.assertEqual(len(diverse_top(rows,space,2,.02,.5)),1)


if __name__=='__main__':unittest.main()
