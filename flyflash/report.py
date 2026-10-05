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
        hv_std=("hypervolume", "std"), ready_hv=("hypervolume_material_ready", "mean"), ready_targets=("target_count_material_ready", "mean"), targets_mean=("target_count", "mean"),
        elapsed_mean_s=("wall_elapsed_s", "mean"), budget_each=("budget_used", "min"))
    config = manifest["config"]
    synthetic = config.get("synthetic_graph", False)
    oracle_test = read_json(root / "oracle_schema.json")["evidence_level"] == "NONPHYSICAL_TEST_ONLY"
    header = ("OFFICIAL FLYWIRE GRAPH / NONPHYSICAL ORACLE TEST" if oracle_test and not synthetic
              else "NONPHYSICAL / SYNTHETIC PIPELINE TEST" if test else "External oracle experiment")
    lines = ["# " + header, "", "| Method | Arms | HV mean | HV SD | Ready HV | Targets mean | Ready targets | Mean seconds | Budget per arm |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, r in grouped.iterrows():
        lines.append(f"| {name} | {int(r.arms)} | {r.hv_mean:.6f} | {r.hv_std:.6f} | {r.ready_hv:.6f} | {r.targets_mean:.2f} | {r.ready_targets:.2f} | {r.elapsed_mean_s:.2f} | {int(r.budget_each)} |")
    if "flywire" in grouped.index:
        lines.extend(["", "Paired differences use identical search seed and graph seed:", ""])
        baseline = frame[frame.method == "flywire"].set_index(["seed", "graph_seed"])
        for method in grouped.index:
            if method == "flywire":
                continue
            control = frame[frame.method == method].set_index(["seed", "graph_seed"])
            pairs = baseline.hypervolume - control.hypervolume
            lines.append(f"- flywire minus {method}: mean HV difference {pairs.mean():.6f}; wins {int((pairs > 0).sum())}/{len(pairs)}.")
    lines.extend(["", "Hypervolume uses available metrics with schema-fixed references and scales; unavailable metrics remain null and are excluded.",
                  "Ready HV and ready targets additionally require no soft material-development constraint violations.",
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
                      "The graph is synthetic." if synthetic else "The graph uses the official connections file; provenance and checksums are saved separately.",
                      "The oracle is nonphysical. Numerical wins only test candidate selection on that fixture." if oracle_test else "This experiment still uses a synthetic graph control.",
                      "A real comparison requires the official graph, a documented/calibrated physical oracle, larger budgets, and multiple seeds."])
    else:
        lines.extend(["Small experiments are exploratory; positive hypervolume differences alone do not establish improvement.",
                      "Verify oracle calibration, graph provenance, uncertainty, and seed stability before making a claim."])
    path = root / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
