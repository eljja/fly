"""NONPHYSICAL test fixture. Names mimic the contract, values do not model flash."""
import numpy as np


class Fixture:
    def describe(self):
        names = [
            ("dtox_nm", [2, 4], "nm", "test thickness", 0.1),
            ("trap", [0, 1], "fixture_unit", "test trap coordinate", None),
            ("radius_nm", [10, 30], "nm", "test cylindrical radius", None),
            ("n_peak_pos", [0.15, 0.85], "fraction", "peak relative position", None),
            ("n_width", [0.05, 0.3], "fraction", "peak relative width", None),
            ("n_height", [0, 0.5], "fixture_concentration", "additive peak coefficient", None),
            ("n_left", [0, 0.2], "fixture_concentration", "left boundary", None),
            ("n_right", [0, 0.2], "fixture_concentration", "right boundary", None),
            ("n_skew", [-0.7, 0.7], "dimensionless", "width asymmetry", None)]
        return {"engine_id": "nonphysical_contract_fixture", "engine_version": "1",
                "evidence_level": "NONPHYSICAL_TEST_ONLY",
                "variables": [{"name": n, "bounds": b, "unit": u, "meaning": m, "step": s}
                              for n, b, u, m, s in names],
                "metrics": {k: {"unit": "fixture_unit", "meaning": "synthetic smooth test objective",
                                "direction": "max", "reference": -2.0, "scale": 3.0, "target": 0.5}
                            for k in ["pgm", "ers", "retention_e", "retention_h", "memory_window"]},
                "fixed_conditions": {"description": "No physical pulse or temperature in fixture"},
                "profile": {"thickness_variable": "dtox_nm", "thickness_unit": "nm",
                            "peak_position": "n_peak_pos", "peak_width": "n_width",
                            "peak_height": "n_height", "left_boundary": "n_left",
                            "right_boundary": "n_right", "asymmetry": "n_skew",
                            "N_unit": "fixture_concentration", "N_bounds": [0, 1]}}

    def validate(self, candidate, profile, conditions):
        return []

    def evaluate(self, c, profile, conditions):
        schema = self.describe()
        x = np.array([(c[v["name"]] - v["bounds"][0]) / (v["bounds"][1] - v["bounds"][0])
                      for v in schema["variables"]])
        centers = np.array([[.3,.7,.4,.65,.4,.6,.4,.3,.5], [.6,.4,.5,.3,.7,.4,.3,.6,.4],
                            [.8,.6,.3,.4,.6,.3,.6,.3,.6], [.7,.3,.7,.6,.3,.5,.2,.7,.3],
                            [.45,.55,.5,.5,.5,.5,.4,.4,.5]])
        y = 1 - np.sum((x - centers) ** 2, axis=1) + .1 * np.sin(6 * x[3]) * x[5]
        return {"metrics": dict(zip(schema["metrics"], map(float, y))),
                "intermediates": {}, "violations": []}


def create():
    return Fixture()
