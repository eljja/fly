import contextlib
import copy
import io
import importlib.util
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.csgraph import connected_components

from flyflash.graph import fixture, normalized_adjacency, prepare, rewire
from flyflash.metrics import hypervolume
from flyflash.models import Ensemble, Net
from flyflash.oracle import Oracle
from flyflash.search import read_records, run
from flyflash.util import read_json, write_json


class ScientificInvariants(unittest.TestCase):
    def test_repeated_physical_input_not_validation(self):
        from flyflash.search import summary
        oracle=Oracle('flyflash.fixture_oracle:create')
        c=oracle.space.decode([.5]*len(oracle.space.names))
        first=oracle.evaluate(c);first.update(source='shared_initial',index=0,physical_input_sha256='same')
        second=dict(first,source='flywire',index=1,prediction_before_evaluation=first['metrics'])
        r=summary(oracle,[first,second],'flywire',1,1,0)
        self.assertEqual(r['prequential_prediction_count'],0)
        self.assertEqual(r['duplicate_physical_inputs_excluded_from_validation'],1)
        self.assertEqual(r['unique_physical_inputs'],1)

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

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "pyarrow unavailable")
    def test_feather_ids_and_connected_subgraph(self):
        n = 512
        ids = np.uint64(72057594037927936) + np.arange(n, dtype=np.uint64)
        f = pd.DataFrame({"pre_pt_root_id": np.r_[ids, ids[:1], ids[:1]],
                          "post_pt_root_id": np.r_[np.roll(ids, -1), ids[1:2], ids[:1]],
                          "syn_count": np.r_[np.ones(n, dtype=np.int64), [3, 10]]})
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "proofread_connections_783.feather"
            f.to_feather(path)
            out = Path(t) / "graph"
            a = prepare(path, out, 256, 11)
            p = read_json(out / "provenance.json")
            self.assertEqual(connected_components(a, directed=False)[0], 1)
            self.assertEqual(len(p["neuron_ids"]), 256)
            self.assertTrue(set(map(int, p["neuron_ids"])) <= set(map(int, ids)))
            self.assertEqual(a.diagonal().sum(), 0)
            self.assertFalse(p["official_checksum_verified"])

    @unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch unavailable")
    def test_torch_cpu_matches_numpy_backprop_and_adam(self):
        a = normalized_adjacency(5, np.arange(5), np.roll(np.arange(5), -1), np.ones(5))
        x = np.random.default_rng(2).random((9, 3))
        y = np.c_[x[:, 0] - x[:, 1], x[:, 2] ** 2]
        for mlp in [False, True]:
            left, right = Net(3, 2, a, 3, 2, 5, mlp), Net(3, 2, a, 3, 2, 5, mlp)
            left.train_numpy(x, y, epochs=8, batch=4, lr=.003, seed=8)
            right.train_torch(x, y, epochs=8, batch=4, lr=.003, seed=8, device="cpu")
            np.testing.assert_allclose(left.forward(x), right.forward(x), atol=1e-7, rtol=1e-6)

    @unittest.skipUnless(importlib.util.find_spec("optuna"), "Optuna unavailable")
    def test_tpe_resume_including_interrupted_replay_write(self):
        base = read_json(Path(__file__).resolve().parents[1] / "configs" / "smoke.json")
        base.update(graph_nodes=16, graph_seeds=[3], seeds=[5], initial=4, budget=14, methods=["tpe"])
        with tempfile.TemporaryDirectory() as t:
            config = Path(t) / "config.json"
            base["output"] = str(Path(t) / "full"); write_json(config, base)
            with contextlib.redirect_stdout(io.StringIO()):
                run(config)
            base["output"] = str(Path(t) / "resumed"); write_json(config, base)
            with contextlib.redirect_stdout(io.StringIO()):
                run(config, stop_after=11)
            adir = Path(t) / "resumed/arms/graph_3/seed_5/tpe"
            replay_path = adir / "tpe_replay.json"
            replay = read_json(replay_path)
            # Simulate termination after the oracle result was committed but
            # before the last accepted trial was added to the sampler replay.
            write_json(replay_path, replay[:-1])
            with contextlib.redirect_stdout(io.StringIO()):
                run(config, resume=True)
            left = read_records(Path(t) / "full/arms/graph_3/seed_5/tpe")
            right = read_records(adir)
            self.assertEqual([r["candidate"] for r in left], [r["candidate"] for r in right])
            self.assertEqual([r["metrics"] for r in left], [r["metrics"] for r in right])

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
