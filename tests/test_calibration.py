"""Residual quantiles require enough calibration data and use no test labels."""
import importlib.util
from pathlib import Path
import unittest
import numpy as np

path=Path(__file__).resolve().parents[1]/'scripts/Calibrate-Uncertainty.py'
spec=importlib.util.spec_from_file_location('calibration_test',path)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class CalibrationTests(unittest.TestCase):
    def test_finite_sample_upper_quantile_uses_absolute_residual(self):
        self.assertEqual(module.residual_quantile(np.arange(-1,-21,-1),.95),20.)
        self.assertEqual(module.residual_quantile([3.,1.,-2.],.5),2.)

    def test_small_invalid_or_nonfinite_calibration_is_rejected(self):
        for values,coverage in [([1,2],.95),([],.95),([1,float('nan')],.5),([1,2],1),([1,2],0)]:
            with self.assertRaises(ValueError):module.residual_quantile(values,coverage)


if __name__=='__main__':unittest.main()
