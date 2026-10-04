import contextlib
import copy
import io
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

from flyflash.graph import fixture, normalized_adjacency, rewire
from flyflash.metrics import hypervolume
from flyflash.models import Ensemble, Net
from flyflash.oracle import Oracle
from flyflash.search import read_records, run
from flyflash.util import read_json, write_json


class ScientificInvariants(unittest.TestCase):
    def test_fixed_reference_hypervolume(self):
        self.assertAlmostEqual(hypervolume([[1, 1], [.5, 2]]), 1.5)
        self.assertAlmostEqual(hypervolume([[1, 1], [.5, .5], [1, 1], [-1, 4]]), 1.)
        self.assertAlmostEqual(hypervolume([[2, 3, 4, 5, 6]]), 720.)

    def test_directed_normalization(self):
        a = normalized_adjacency(3, np.array([0, 2]), np.array([1, 1]), np.array([1, 9]))
        self.assertEqual(a[0, 1], 0)
        self.assertAlmostEqual(a[1].sum(), 1.)
        self.assertAlmostEqual(a[1, 0], np.log(2) / (np.log(2) + np.log(10)))
        self.assertEqual(a[2].sum(), 0)

    def test_profile_boundaries_grid_and_no_clipping(self):
        oracle = Oracle("flyflash.fixture_oracle:create")
        c = oracle.space.decode(np.full(len(oracle.space.names), .5))
        p, violations = oracle.validate(c)
        self.assertFalse(violations)
        self.assertTrue(np.allclose(np.diff(p["z_angstrom"]), 1))
        self.assertAlmostEqual(p["N"][0], c["n_left"])
        self.assertAlmostEqual(p["N"][-1], c["n_right"])
        c["n_height"] = 2
        p = oracle.space.profile(c)
        self.assertGreater(max(p["N"]), 1.)
        self.assertTrue(oracle.space.local_violations(c, p))

    def test_backprop_matches_finite_difference(self):
        a = normalized_adjacency(4, np.array([0, 1, 2, 3, 0]), np.array([1, 2, 3, 0, 2]), np.ones(5))
        for mlp in [False, True]:
            net = Net(3, 2, a, 2, 3, 6, mlp)
            x = np.array([[.2, .4, .7]])
            analytic = net.input_gradient(x, 1)[0]
            numeric = []
            for j in range(3):
                lo, hi = x.copy(), x.copy()
                lo[0, j] -= 1e-6; hi[0, j] += 1e-6
                numeric.append((net.forward(hi)[0, 1] - net.forward(lo)[0, 1]) / 2e-6)
            np.testing.assert_allclose(analytic, numeric, atol=1e-7, rtol=1e-5)

    def test_learning_changes_projection_and_checkpoint(self):
        a = normalized_adjacency(4, np.arange(4), np.array([1, 2, 3, 0]), np.ones(4))
        config = dict(width=2, message_steps=2, ensemble=2, epochs=30, batch_size=8,
                      learning_rate=.01, backend="numpy")
        model = Ensemble(2, 1, a, config, 4)
        before = model.nets[0].params["wi"].copy()
        x = np.random.default_rng(9).random((12, 2)); y = x[:, :1] - x[:, 1:]
        model.fit(x, y)
        self.assertGreater(np.linalg.norm(before - model.nets[0].params["wi"]), .01)
        with tempfile.TemporaryDirectory() as t:
            model.save(t)
            recovered = Ensemble(2, 1, a, config, 4).load(t)
            np.testing.assert_array_equal(model.predict(x)[0], recovered.predict(x)[0])

    def test_exact_node_degrees_rewiring(self):
        with tempfile.TemporaryDirectory() as t:
            left, right = Path(t) / "left", Path(t) / "right"
            fixture(left, 24, 6); rewire(left, right, 7)
            a, b = pd.read_csv(left / "edges.csv"), pd.read_csv(right / "edges.csv")
            for key in ["source_index", "target_index"]:
                np.testing.assert_array_equal(np.bincount(a[key], minlength=24), np.bincount(b[key], minlength=24))
            self.assertFalse(a[["source_index", "target_index"]].equals(b[["source_index", "target_index"]]))
            self.assertEqual(sorted(a.syn_count), sorted(b.syn_count))

    def test_resume_identical_candidates_and_predictions(self):
        base = read_json(Path(__file__).resolve().parents[1] / "configs" / "smoke.json")
        base.update(graph_nodes=16, graph_seeds=[3], seeds=[5], initial=4, budget=7,
                    methods=["flywire", "rewired", "mlp", "coarse_refine", "sobol"], pool_size=16)
        base["model"].update(width=2, epochs=3)
        with tempfile.TemporaryDirectory() as t:
            config = Path(t) / "config.json"
            base["output"] = str(Path(t) / "full")
            write_json(config, base)
            with contextlib.redirect_stdout(io.StringIO()):
                run(config)
            base["output"] = str(Path(t) / "resumed")
            write_json(config, base)
            with contextlib.redirect_stdout(io.StringIO()):
                run(config, stop_after=5)
                run(config, resume=True)
            for method in base["methods"]:
                rel = Path("arms") / "graph_3" / "seed_5" / method
                a = read_records(Path(t) / "full" / rel)
                b = read_records(Path(t) / "resumed" / rel)
                for left, right in zip(a, b):
                    self.assertEqual(left["candidate"], right["candidate"])
                    self.assertEqual(left["metrics"], right["metrics"])
                    self.assertEqual(left.get("prediction_before_evaluation"), right.get("prediction_before_evaluation"))
                if method in ["flywire", "rewired", "mlp"]:
                    with np.load(Path(t) / "full" / rel / "final_model/model.npz") as aa, np.load(Path(t) / "resumed" / rel / "final_model/model.npz") as bb:
                        for key in aa.files:
                            np.testing.assert_array_equal(aa[key], bb[key])
            status = read_json(Path(t) / "resumed" / "run_status.json")
            self.assertEqual(status["search_actual_calls"], 4 + 5 * 3)
            self.assertEqual(status["search_logical_budget"], 5 * 7)
            changed = copy.deepcopy(base); changed["uncertainty_beta"] += .1
            write_json(config, changed)
            with self.assertRaisesRegex(RuntimeError, "Config/oracle changed"):
                run(config, resume=True)


if __name__ == "__main__":
    unittest.main()
