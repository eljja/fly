"""Standalone research figures. Missing physics remains visibly unavailable."""
from pathlib import Path

import numpy as np
import pandas as pd

from .util import read_json


def visualize(root):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    root = Path(root)
    schema = read_json(root / "oracle_schema.json")
    manifest = read_json(root / "manifest.json")
    test = not manifest["comparison_claim_allowed"]
    prefix = ("NONPHYSICAL ORACLE TEST: " if test and not manifest["config"].get("synthetic_graph")
              else "SYNTHETIC TEST: " if test else "")
    out = root / "interpretation"
    variables = pd.read_csv(out / "variable_performance_map.csv")
    variables["normalized_IG"] = variables.apply(lambda r: r.IG / schema["metrics"][r.phase]["scale"], axis=1)
    methods = ["flywire", "rewired", "mlp"]
    matrices = [variables[variables.method == m].pivot_table(index="variable", columns="phase", values="normalized_IG", aggfunc="mean") for m in methods]
    vmax = max(float(np.max(np.abs(a.values))) for a in matrices)
    fig, axes = plt.subplots(1, 3, figsize=(14, 6), constrained_layout=True)
    for ax, method, matrix in zip(axes, methods, matrices):
        im = ax.imshow(matrix.values, cmap="RdBu_r", vmin=-vmax, vmax=vmax, aspect="auto")
        ax.set_xticks(range(len(matrix.columns)), matrix.columns, rotation=35, ha="right")
        ax.set_yticks(range(len(matrix.index)), matrix.index)
        ax.set_title(method)
    fig.colorbar(im, ax=axes, label="Mean IG / fixed metric scale")
    fig.suptitle(prefix + "Variable–performance map (model attribution)")
    fig.savefig(out / "variable_performance_map.png", dpi=160)
    plt.close(fig)
    paths = pd.read_csv(out / "network_path_map.csv")
    paths = paths[paths.important_in_model == True].copy()
    paths["strength"] = paths.ablation_prediction_delta.abs()
    paths = paths.sort_values("strength", ascending=False).head(7)
    fig, ax = plt.subplots(figsize=(14, max(4, len(paths) * .65)))
    ax.axis("off")
    for y, (_, row) in enumerate(paths.iterrows()):
        labels = [row.input_variable] + str(row.path).split(" -> ") + [row.phase]
        coords = np.linspace(0, 1, len(labels))
        for i, (xx, label) in enumerate(zip(coords, labels)):
            ax.text(xx, -y, label, ha="center", va="center", fontsize=8,
                    bbox=dict(boxstyle="round,pad=.3", fc="#f0f5ff", ec="#607090"))
            if i:
                ax.annotate("", xy=(xx - .035, -y), xytext=(coords[i - 1] + .035, -y),
                            arrowprops=dict(arrowstyle="->", color="#607090"))
        ax.text(1.04, -y, f"delta={row.ablation_prediction_delta:.5f}\n{row.method}, seed {row.seed}, graph {row.graph_seed}", fontsize=7, va="center")
    ax.set_xlim(-.1, 1.35); ax.set_ylim(-max(len(paths), 1), 1)
    ax.set_title(prefix + "Paths with measured surrogate ablation effect\nEffects are inside the model; shared edges can affect other paths", fontsize=11)
    fig.tight_layout()
    fig.savefig(out / "network_path_map.png", dpi=160)
    plt.close(fig)
    mechanisms = pd.read_csv(out / "physical_mechanism_map.csv")
    available = int(mechanisms.available.fillna(False).astype(bool).sum())
    fig, ax = plt.subplots(figsize=(12, 3))
    ax.axis("off")
    labels = ["Input changes\nN peak / other variables",
              f"Engine intermediates\n{available} available comparisons" if available else "Engine intermediates\nUNAVAILABLE: no inferred field/barrier/trap",
              "Oracle output changes\n" + " / ".join(k for k, v in schema["metrics"].items() if v.get("available", True)),
              "Independent TCAD / measurements\nNOT PERFORMED"]
    for i, label in enumerate(labels):
        ax.text(i / 3, .5, label, ha="center", va="center", fontsize=9,
                bbox=dict(boxstyle="round,pad=.6", fc="#fff4dd" if i in [1, 3] else "#e6f3ec", ec="#687080"))
        if i:
            ax.annotate("", xy=(i / 3 - .1, .5), xytext=((i - 1) / 3 + .1, .5),
                        arrowprops=dict(arrowstyle="->", linestyle="--" if i in [1, 3] else "-"))
    ax.set_xlim(-.2, 1.2); ax.set_ylim(0, 1)
    ax.set_title(prefix + "Mechanism evidence map: missing links stay missing")
    fig.tight_layout(); fig.savefig(out / "physical_mechanism_map.png", dpi=160); plt.close(fig)
    return out
