from pathlib import Path

import pandas as pd

from .util import read_json


def report(root):
    root = Path(root)
    frame = pd.read_csv(root / "comparison.csv")
    manifest = read_json(root / "manifest.json")
    test = not manifest["comparison_claim_allowed"]
    grouped = frame.groupby("method").agg(
        arms=("hypervolume", "size"), hv_mean=("hypervolume", "mean"),
        hv_std=("hypervolume", "std"), targets_mean=("target_count", "mean"),
        elapsed_mean_s=("wall_elapsed_s", "mean"), budget_each=("budget_used", "min"))
    header = "NONPHYSICAL / SYNTHETIC PIPELINE TEST" if test else "External oracle experiment"
    lines = ["# " + header, "", "| Method | Arms | HV mean | HV SD | Targets mean | Mean seconds | Budget per arm |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for name, r in grouped.iterrows():
        lines.append(f"| {name} | {int(r.arms)} | {r.hv_mean:.6f} | {r.hv_std:.6f} | {r.targets_mean:.2f} | {r.elapsed_mean_s:.2f} | {int(r.budget_each)} |")
    if "flywire" in grouped.index:
        lines.extend(["", "Paired differences use identical search seed and graph seed:", ""])
        baseline = frame[frame.method == "flywire"].set_index(["seed", "graph_seed"])
        for method in grouped.index:
            if method == "flywire":
                continue
            control = frame[frame.method == method].set_index(["seed", "graph_seed"])
            pairs = baseline.hypervolume - control.hypervolume
            lines.append(f"- flywire minus {method}: mean HV difference {pairs.mean():.6f}; wins {int((pairs > 0).sum())}/{len(pairs)}.")
    lines.extend(["", "Hypervolume uses all five separately reported metrics with schema-fixed references and scales.",
                  "Memory window can correlate with PGM/ERS; this is not an independent objective count.",
                  "The best candidate is selected by mean scaled utility; its individual oracle values are in comparison.csv and each summary.json.",
                  "Common initial evaluations are physically computed once per seed and charged identically to every arm.",
                  "Model validation is prequential: prediction stored before each new oracle evaluation. Final-model training residuals are not validation scores.",
                  "coarse_refine is a new generic control, not a reproduction of a missing legacy optimizer.",
                  "Graph seeds also repeat graph-independent controls; these repetitions must not be counted as independent biological evidence.",
                  "Uncertainty is ensemble spread and is not guaranteed to be calibrated.",
                  "No independent TCAD or experimental measurement verification has been performed.", ""])
    if test:
        lines.extend(["**No claim about FlyWire or physical flash performance is permitted from this run.**",
                      "The graph and oracle are explicitly synthetic. Numerical wins only test the experiment pipeline.",
                      "A real comparison requires the official graph, a documented/calibrated physical oracle, larger budgets, and multiple seeds."])
    else:
        lines.extend(["Small experiments are exploratory; positive hypervolume differences alone do not establish improvement.",
                      "Verify oracle calibration, graph provenance, uncertainty, and seed stability before making a claim."])
    path = root / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
