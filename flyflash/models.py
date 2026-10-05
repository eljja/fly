"""Trainable projection, fixed directed propagation, pooling, and deep ensembles.

NumPy implements backpropagation through the same topology on CPU. PyTorch is
optional and uses CUDA when available. Topology and message weights stay fixed.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
from scipy import sparse

from .util import write_json


class Net:
    def __init__(self, d, k, adjacency, width, steps, seed, mlp=False):
        rng = np.random.default_rng(seed)
        self.mlp, self.steps = mlp, steps
        self.n, self.width = adjacency.shape[0], width
        self.adjacency = adjacency.tocsr()
        graph_params = d * self.n * width + self.n * width + width * k + k
        self.hidden = max(width, int((graph_params - k) / (d + k + 1))) if mlp else self.n * width
        output_width = self.hidden if mlp else width
        self.params = {"wi": rng.normal(0, 1 / np.sqrt(d), (d, self.hidden)),
                       "bi": rng.normal(0, 0.03, self.hidden),
                       "wo": rng.normal(0, 1 / np.sqrt(output_width), (output_width, k)),
                       "bo": np.zeros(k)}

    def propagate(self, h, adjacency=None, transpose=False):
        a = self.adjacency if adjacency is None else adjacency
        if transpose:
            a = a.T
        b, n, w = h.shape
        v = h.transpose(1, 0, 2).reshape(n, b * w)
        return (a @ v).reshape(n, b, w).transpose(1, 0, 2)

    def forward(self, x, adjacency=None, keep=False, node_mask=None):
        p = self.params
        h = np.tanh(x @ p["wi"] + p["bi"])
        states = [h]
        if not self.mlp:
            h = h.reshape(len(x), self.n, self.width)
            states = [h]
            if node_mask is not None:
                h = h * node_mask[None, :, None]
                states = [h]
            for _ in range(self.steps):
                h = np.tanh(.35 * h + .65 * self.propagate(h, adjacency))
                if node_mask is not None:
                    h = h * node_mask[None, :, None]
                states.append(h)
            pool = h.mean(axis=1)
        else:
            pool = h
        y = pool @ p["wo"] + p["bo"]
        return (y, states, pool) if keep else y

    def backward(self, x, states, pool, dy):
        p = self.params
        grads = {"wo": pool.T @ dy, "bo": dy.sum(axis=0)}
        dh = dy @ p["wo"].T
        if not self.mlp:
            dh = np.repeat(dh[:, None, :] / self.n, self.n, axis=1)
            for i in range(self.steps, 0, -1):
                dz = dh * (1 - states[i] ** 2)
                dh = .35 * dz + .65 * self.propagate(dz, transpose=True)
            dh = dh.reshape(len(x), -1)
        dz = dh * (1 - states[0].reshape(len(x), -1) ** 2)
        grads.update(wi=x.T @ dz, bi=dz.sum(axis=0))
        return grads, dz @ p["wi"].T

    def input_gradient(self, x, output):
        y, states, pool = self.forward(x, keep=True)
        dy = np.zeros_like(y)
        dy[:, output] = 1
        return self.backward(x, states, pool, dy)[1]

    def saliency(self, x, output):
        """Signed edge activation times sensitivity, summed over message steps."""
        _, states, _ = self.forward(x, keep=True)
        if self.mlp:
            return None
        coo = self.adjacency.tocoo()
        dh = np.repeat(self.params["wo"][:, output][None, None, :] / self.n,
                       self.n, axis=1)
        edge_scores = np.zeros(len(coo.data))
        node_scores = []
        for i in range(self.steps, 0, -1):
            node_scores.append(np.sum(np.abs(dh * states[i]), axis=(0, 2)))
            dz = dh * (1 - states[i] ** 2)
            edge_scores += .65 * coo.data * np.sum(
                dz[:, coo.row, :] * states[i - 1][:, coo.col, :], axis=(0, 2))
            dh = .35 * dz + .65 * self.propagate(dz, transpose=True)
        node_scores.append(np.sum(np.abs(dh * states[0]), axis=(0, 2)))
        return {"source": coo.col, "target": coo.row, "edge_scores": edge_scores,
                "node_scores": np.array(node_scores[::-1]),
                "states": np.array(states)[:, 0]}

    def train_numpy(self, x, y, epochs, batch, lr, seed):
        rng = np.random.default_rng(seed)
        moment = {k: np.zeros_like(v) for k, v in self.params.items()}
        velocity = {k: np.zeros_like(v) for k, v in self.params.items()}
        iteration = 0
        for _ in range(epochs):
            order = rng.permutation(len(x))
            for start in range(0, len(x), batch):
                idx = order[start:start + batch]
                prediction, states, pool = self.forward(x[idx], keep=True)
                grads, _ = self.backward(x[idx], states, pool,
                                         2 * (prediction - y[idx]) / prediction.size)
                norm = np.sqrt(sum(np.sum(g * g) for g in grads.values()))
                iteration += 1
                for key in self.params:
                    g = grads[key] * min(1.0, 5.0 / max(norm, 1e-12))
                    moment[key] = .9 * moment[key] + .1 * g
                    velocity[key] = .999 * velocity[key] + .001 * g * g
                    self.params[key] -= lr * (moment[key] / (1 - .9 ** iteration)) / (
                        np.sqrt(velocity[key] / (1 - .999 ** iteration)) + 1e-8)

    def train_torch(self, x, y, epochs, batch, lr, seed, device):
        import torch
        torch.manual_seed(seed)
        torch.set_num_threads(max(1, min(4, torch.get_num_threads())))
        params = {k: torch.nn.Parameter(torch.as_tensor(v, dtype=torch.float64, device=device))
                  for k, v in self.params.items()}
        coo = self.adjacency.tocoo()
        a = torch.sparse_coo_tensor(np.array([coo.row, coo.col]), coo.data,
                                   coo.shape, device=device, dtype=torch.float64,
                                   check_invariants=True).coalesce()
        tx, ty = torch.tensor(x, dtype=torch.float64, device=device), torch.tensor(y, dtype=torch.float64, device=device)
        optimizer = torch.optim.Adam(list(params.values()), lr=lr)
        rng = np.random.default_rng(seed)
        for _ in range(epochs):
            order = rng.permutation(len(x))
            for start in range(0, len(x), batch):
                idx = order[start:start + batch]
                h = torch.tanh(tx[idx] @ params["wi"] + params["bi"])
                if not self.mlp:
                    h = h.reshape(len(idx), self.n, self.width)
                    for _ in range(self.steps):
                        message = torch.sparse.mm(a, h.permute(1, 0, 2).reshape(self.n, -1))
                        message = message.reshape(self.n, len(idx), self.width).permute(1, 0, 2)
                        h = torch.tanh(.35 * h + .65 * message)
                    h = h.mean(dim=1)
                prediction = h @ params["wo"] + params["bo"]
                loss = torch.mean((prediction - ty[idx]) ** 2)
                optimizer.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(list(params.values()), 5.0)
                optimizer.step()
        self.params = {k: v.detach().cpu().numpy().copy() for k, v in params.items()}


class Ensemble:
    def __init__(self, d, k, adjacency, config, seed, mlp=False):
        self.config, self.seed = config, seed
        self.nets = [Net(d, k, adjacency, config["width"], config["message_steps"],
                         seed + 997 * i, mlp) for i in range(config["ensemble"])]
        self.backend = "numpy_cpu"
        self.events = []

    def fit(self, x, y):
        self.mean, self.std = y.mean(axis=0), np.maximum(y.std(axis=0), 1e-6)
        yn = (y - self.mean) / self.std
        torch_ok = self.config.get("backend", "auto") != "numpy" and importlib.util.find_spec("torch")
        device = "cpu"
        if torch_ok:
            import torch
            if self.config.get("device", "auto") != "cpu" and torch.cuda.is_available():
                device = "cuda"
        for i, net in enumerate(self.nets):
            rng = np.random.default_rng(self.seed + 997 * i)
            bootstrap = rng.integers(0, len(x), size=len(x)) if i else np.arange(len(x))
            params = dict(epochs=self.config["epochs"], batch=self.config["batch_size"],
                          lr=self.config["learning_rate"], seed=self.seed + 997 * i)
            if torch_ok:
                initial = {k: v.copy() for k, v in net.params.items()}
                try:
                    net.train_torch(x[bootstrap], yn[bootstrap], device=device, **params)
                    self.backend = "torch_" + device
                except RuntimeError as e:
                    if "out of memory" not in str(e).lower() or device != "cuda":
                        raise
                    import torch
                    torch.cuda.empty_cache()
                    net.params = initial
                    params["batch"] = max(1, params["batch"] // 2)
                    self.events.append("CUDA OOM: retry with halved batch on CPU; topology preserved")
                    net.train_torch(x[bootstrap], yn[bootstrap], device="cpu", **params)
                    self.backend = "torch_cpu_after_oom"
                    device = "cpu"
            else:
                net.train_numpy(x[bootstrap], yn[bootstrap], **params)
        return self

    def predict(self, x, adjacency=None, node_mask=None):
        ys = np.stack([net.forward(x, adjacency=adjacency, node_mask=node_mask) * self.std + self.mean
                       for net in self.nets])
        return ys.mean(axis=0), ys.std(axis=0)

    def gradient(self, x, output):
        return np.mean([net.input_gradient(x, output) * self.std[output] for net in self.nets], axis=0)

    def save(self, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        values = {"mean": self.mean, "std": self.std}
        for i, net in enumerate(self.nets):
            values.update({f"{i}_{k}": v for k, v in net.params.items()})
        np.savez_compressed(directory / "model.npz", **values)
        write_json(directory / "model.json", {"seed": self.seed, "config": self.config,
                                              "backend": self.backend, "events": self.events,
                                              "mlp": self.nets[0].mlp,
                                              "parameter_count": sum(v.size for v in self.nets[0].params.values())})

    def load(self, directory):
        with np.load(Path(directory) / "model.npz", allow_pickle=False) as f:
            self.mean, self.std = f["mean"], f["std"]
            for i, net in enumerate(self.nets):
                net.params = {k: f[f"{i}_{k}"].copy() for k in net.params}
        return self
