"""Candidate explanations, falsifiable ablations, and separately budgeted oracle probes."""
from __future__ import annotations

import itertools
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.stats import spearmanr

from .models import Ensemble
from .oracle import Oracle
from .search import read_records, successful
from .util import digest, fingerprint, read_json, write_json

PHASES = ["pgm", "ers", "retention_e", "retention_h"]


def integrated_gradients(model, x, baseline, output, steps):
    alphas = np.linspace(0, 1, steps + 1)
    gradients = model.gradient(baseline + alphas[:, None] * (x - baseline), output)
    average = np.sum((gradients[:-1] + gradients[1:]) / 2, axis=0) / steps
    ig = (x - baseline) * average
    mean, _ = model.predict(np.array([x, baseline]))
    residual = float(mean[0, output] - mean[1, output] - ig.sum())
    return ig, residual


def perturb(oracle, candidate, index, delta):
    u = oracle.space.encode(candidate)
    u[index] = np.clip(u[index] + delta, 0, 1)
    decoded = oracle.space.decode(u)
    c = dict(candidate)
    c[oracle.space.names[index]] = decoded[oracle.space.names[index]]
    _, violations = oracle.validate(c)
    return c, oracle.space.encode(c), violations


def intervention(model, oracle, candidate, output, indices, delta):
    x = oracle.space.encode(candidate)
    base = model.predict(x[None])[0][0, output]
    rows = []
    for j in indices:
        for sign in [-1, 1]:
            c, u, violations = perturb(oracle, candidate, j, sign * delta)
            rows.append({"variable": oracle.space.names[j], "sign": sign,
                         "valid": not bool(violations), "candidate": c,
                         "normalized_actual_step": float(u[j] - x[j]),
                         "prediction_delta": float(model.predict(u[None])[0][0, output] - base) if not violations else None})
    return rows


def interactions(model, oracle, candidate, output, indices, delta):
    x = oracle.space.encode(candidate)
    base = model.predict(x[None])[0][0, output]
    rows = []
    for i, j in itertools.combinations(indices, 2):
        ci, ui, vi = perturb(oracle, candidate, i, delta)
        cj, uj, vj = perturb(oracle, candidate, j, delta)
        both = x.copy(); both[i], both[j] = ui[i], uj[j]
        decoded = oracle.space.decode(both)
        cb = dict(candidate)
        for jx in [i, j]:
            cb[oracle.space.names[jx]] = decoded[oracle.space.names[jx]]
        _, vb = oracle.validate(cb)
        valid = not (vi or vj or vb)
        effect = None
        if valid:
            yi, yj, yb = model.predict(np.array([ui, uj, oracle.space.encode(cb)]))[0][:, output]
            effect = float(yb - yi - yj + base)
        rows.append({"variable_a": oracle.space.names[i], "variable_b": oracle.space.names[j],
                     "valid": valid, "interaction_delta": effect,
                     "definition": "f(a+,b+) - f(a+,b) - f(a,b+) + f(a,b)"})
    return rows


def blocked_adjacency(a, edges):
    b = a.tolil(copy=True)
    for src, dst in edges:
        b[dst, src] = 0
    return b.tocsr()


def path_candidates(model, x, baseline, output, variable, max_paths=4):
    net = model.nets[0]
    sal = net.saliency(x[None], output)
    if sal is None:
        return [], None
    a = net.adjacency.tocsc()
    wi = net.params["wi"][variable].reshape(net.n, net.width)
    starts = np.argsort(np.sum(np.abs(wi * (x[variable] - baseline[variable])), axis=1))[-4:]
    beam = [([int(n)], 1.0) for n in starts]
    # Full directed message paths have precisely the actual propagation depth.
    for _ in range(net.steps):
        extended = []
        for nodes, score in beam:
            current = nodes[-1]
            dest = a.indices[a.indptr[current]:a.indptr[current + 1]]
            weight = a.data[a.indptr[current]:a.indptr[current + 1]]
            for pos in np.argsort(weight)[-4:]:
                nxt = int(dest[pos])
                if nxt not in nodes:
                    extended.append((nodes + [nxt], score * float(weight[pos]) * .65))
        beam = sorted(extended, key=lambda p: p[1], reverse=True)[:64]
    ranked = sorted(beam, key=lambda p: p[1] * float(sal["node_scores"][-1, p[0][-1]]), reverse=True)
    return ranked[:max_paths], sal


def graph_explanation(model, oracle, candidate, baseline, output, ids, directory, tolerance, seed):
    x = oracle.space.encode(candidate)
    base = float(model.predict(x[None])[0][0, output])
    ig, _ = integrated_gradients(model, x, baseline, output, 32)
    top_variables = np.argsort(np.abs(ig))[-2:][::-1]
    rows, seen = [], set()
    sal = None
    rng = np.random.default_rng(seed)
    net = model.nets[0]
    a = net.adjacency
    coo = a.tocoo()
    all_edges = list(zip(coo.col.tolist(), coo.row.tolist()))
    for variable in top_variables:
        paths, sal = path_candidates(model, x, baseline, output, int(variable))
        for nodes, score in paths:
            edges = list(zip(nodes[:-1], nodes[1:]))
            if tuple(edges) in seen:
                continue
            seen.add(tuple(edges))
            altered = blocked_adjacency(a, edges)
            delta = float(model.predict(x[None], adjacency=altered)[0][0, output] - base)
            controls = []
            for _ in range(8):
                chosen = rng.choice(len(all_edges), len(edges), replace=False)
                control = blocked_adjacency(a, [all_edges[i] for i in chosen])
                controls.append(float(model.predict(x[None], adjacency=control)[0][0, output] - base))
            # Report causal importance inside the model only after intervention.
            # Removal of multiple edges can affect other routes; record this limitation.
            important = abs(delta) > tolerance
            rows.append({"input_variable": oracle.space.names[int(variable)], "node_indices": nodes,
                         "neuron_ids": [ids[n] for n in nodes], "edges": edges,
                         "heuristic_path_score": float(score), "ablation_prediction_delta": delta,
                         "important_in_model": important,
                         "above_random_control_p95": abs(delta) > float(np.quantile(np.abs(controls), .95)),
                         "random_control_deltas": controls, "effect_threshold": tolerance,
                         "claim_level": "MODEL_ASSOCIATION_ONLY",
                         "limitation": "Edges may belong to other paths; ablation is not unique path attribution"})
    # Individual important edges also receive direct deletion tests.
    edge_rows, node_rows = [], []
    if sal is not None:
        for pos in np.argsort(np.abs(sal["edge_scores"]))[-8:][::-1]:
            src, dst = int(sal["source"][pos]), int(sal["target"][pos])
            delta = float(model.predict(x[None], adjacency=blocked_adjacency(a, [(src, dst)]))[0][0, output] - base)
            edge_rows.append({"source_id": ids[src], "target_id": ids[dst],
                              "activation_sensitivity": float(sal["edge_scores"][pos]),
                              "ablation_delta": delta, "important_in_model": abs(delta) > tolerance})
        for pos in np.argsort(sal["node_scores"].sum(axis=0))[-8:][::-1]:
            mask = np.ones(net.n); mask[pos] = 0
            delta = float(model.predict(x[None], node_mask=mask)[0][0, output] - base)
            node_rows.append({"neuron_id": ids[pos], "activation_sensitivity": float(sal["node_scores"][:, pos].sum()),
                              "ablation_delta": delta, "important_in_model": abs(delta) > tolerance})
        write_json(directory / "activations.json", {"neuron_ids": ids,
                    "states_first_ensemble_member": sal["states"],
                    "node_sensitivity_first_member": sal["node_scores"],
                    "edge_source_indices": sal["source"], "edge_target_indices": sal["target"],
                    "edge_activation_sensitivity": sal["edge_scores"],
                    "interpretation": "abstract model activations; not biological neural activity"})
    write_json(directory / "paths.json", rows)
    pd.DataFrame(edge_rows).to_csv(directory / "edge_ablation.csv", index=False)
    pd.DataFrame(node_rows).to_csv(directory / "node_ablation.csv", index=False)
    return rows


def intermediate_changes(before, after, phase):
    rows = []
    a = before.get("intermediates", {}).get(phase, {})
    b = after.get("intermediates", {}).get(phase, {})
    for key in sorted(set(a) | set(b)):
        av, bv = a.get(key, {}), b.get(key, {})
        available = av.get("available", False) and bv.get("available", False)
        row = {"intermediate": key, "available": available, "unit": av.get("unit"),
               "max_abs_delta": None, "reason": None}
        if available:
            if av.get("unit") != bv.get("unit"):
                row["reason"] = "units changed; values not compared"
            elif any(fingerprint(av.get(axis)) != fingerprint(bv.get(axis)) for axis in ["z_angstrom", "position", "time_s", "axes"]):
                row["reason"] = "position/time axes changed; raw values retained without subtracting different locations"
            else:
                aa = av.get("value", av.get("values"))
                bb = bv.get("value", bv.get("values"))
                try:
                    aa, bb = np.asarray(aa, dtype=float), np.asarray(bb, dtype=float)
                    if aa.shape != bb.shape or not np.all(np.isfinite(aa)) or not np.all(np.isfinite(bb)):
                        raise ValueError("incompatible/nonfinite arrays")
                    row["max_abs_delta"] = float(np.max(np.abs(bb - aa)))
                except (ValueError, TypeError):
                    row["reason"] = "raw intermediate available but incompatible representation; see records"
        else:
            row["reason"] = "not provided by engine; no substitute formula"
        rows.append(row)
    return rows


def explain(root, ig_steps=64, physical_budget=None):
    root = Path(root)
    config = read_json(root / "config.json")
    oracle = Oracle(config["oracle"])
    manifest = read_json(root / "manifest.json")
    if manifest["oracle"] != oracle.identity:
        raise RuntimeError("Oracle changed since search; explanations would not match")
    hashes = {p.name: digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))}
    if manifest.get("experiment_code_sha256") != hashes:
        raise RuntimeError("Experiment source changed since search; use the original code snapshot")
    out = root / "interpretation"
    out.mkdir(parents=True, exist_ok=True)
    budget = config.get("interpretation_budget", 0) if physical_budget is None else physical_budget
    previous_config = out / "explain_config.json"
    explain_config = {"ig_steps": ig_steps, "physical_budget": budget}
    if previous_config.exists() and read_json(previous_config) != explain_config:
        raise RuntimeError("Explanation settings changed; use a new experiment folder")
    write_json(previous_config, explain_config)
    # A fixed candidate and fixed baseline are shared across models for stability.
    common = successful(read_records(root / "initial" / f"seed_{config['seeds'][0]}"))
    probe = common[0]
    baseline = np.mean([oracle.space.encode(r["candidate"]) for r in common], axis=0)
    write_json(out / "baseline_and_probe.json", {"baseline_normalized": baseline,
               "probe_candidate": probe["candidate"], "probe_sha256": probe["candidate_sha256"],
               "IG_limitation": "Interpolation may leave the feasible set; IG is a model attribution, not a physically validated path"})
    existing = {r["candidate_sha256"]: r for seed in config["seeds"]
                for r in read_records(root / "initial" / f"seed_{seed}")}
    for adir in (root / "arms").glob("graph_*/seed_*/*"):
        existing.update({r["candidate_sha256"]: r for r in read_records(adir)})
    for p in (out / "oracle_evaluations").glob("*.json"):
        r = read_json(p); existing[r["candidate_sha256"]] = r
    used = len(list((out / "oracle_evaluations").glob("*.json")))

    def physics(candidate):
        nonlocal used
        key = fingerprint(candidate)
        if key in existing:
            return existing[key], "reused_search_or_intervention"
        if used >= budget:
            return None, "interpretation_budget_exhausted"
        result = oracle.evaluate(candidate)
        result.update(candidate_sha256=key, source="interpretation_only", index=used)
        write_json(out / "oracle_evaluations" / f"{key}.json", result)
        used += 1
        existing[key] = result
        return result, "new_interpretation_oracle_call"

    variable_rows, path_rows, mechanism_rows, counter_rows, stability = [], [], [], [], []
    for adir in sorted((root / "arms").glob("graph_*/seed_*/*")):
        method = adir.name
        if method not in ["flywire", "rewired", "mlp"]:
            continue
        if not (adir / "final_model" / "model.npz").exists():
            print(f"Skipping paused arm without final checkpoint: {adir}", flush=True)
            continue
        gs, seed = int(adir.parent.parent.name.split("_")[1]), int(adir.parent.name.split("_")[1])
        graph_dir = root / "graphs" / f"{'rewired' if method == 'rewired' else 'graph'}_{gs}"
        provenance = read_json(graph_dir / "provenance.json")
        a = sparse.load_npz(graph_dir / "adjacency.npz")
        model_info = read_json(adir / "final_model" / "model.json")
        model = Ensemble(len(oracle.space.names), len(oracle.metric_names), a,
                         config["model"], model_info["seed"], method == "mlp").load(adir / "final_model")
        records = read_records(adir)
        best = max(successful(records), key=lambda r: oracle.utility(r["metrics"]).mean())
        output_dir = out / f"graph_{gs}" / f"seed_{seed}" / method
        output_dir.mkdir(parents=True, exist_ok=True)
        write_json(output_dir / "candidate.json", best)
        x = oracle.space.encode(best["candidate"])
        phase_reports = {p: {"available": False, "reason": oracle.schema["metrics"][p].get("reason", "not supplied by engine")} for p in PHASES if p not in oracle.metric_names}
        for phase in [p for p in PHASES if p in oracle.metric_names]:
            k = oracle.metric_names.index(phase)
            spec = oracle.schema["metrics"][phase]
            ig, residual = integrated_gradients(model, x, baseline, k, ig_steps)
            pig, pres = integrated_gradients(model, oracle.space.encode(probe["candidate"]), baseline, k, ig_steps)
            stability.append({"method": method, "seed": seed, "graph_seed": gs, "phase": phase,
                              "ig": pig.tolist(), "completeness_residual": pres})
            idx = np.argsort(np.abs(ig))[-3:][::-1]
            changes = intervention(model, oracle, best["candidate"], k, idx, .05)
            pairs = interactions(model, oracle, best["candidate"], k, idx, .05)
            for j, name in enumerate(oracle.space.names):
                variable_rows.append({"method": method, "seed": seed, "graph_seed": gs,
                                      "candidate_sha256": best["candidate_sha256"], "phase": phase,
                                      "variable": name, "input_value": best["candidate"][name],
                                      "input_unit": oracle.space.variables[j]["unit"], "IG": float(ig[j]),
                                      "output_unit": spec["unit"], "completeness_residual": residual,
                                      "claim_level": "MODEL_ASSOCIATION_ONLY"})
            phase_dir = output_dir / phase
            phase_dir.mkdir(parents=True, exist_ok=True)
            paths = []
            if method != "mlp":
                paths = graph_explanation(model, oracle, best["candidate"], baseline, k,
                                           provenance["neuron_ids"], phase_dir,
                                           spec["scale"] * config.get("ablation_tolerance", .0001), seed + gs + k)
                for r in paths:
                    path_rows.append({"method": method, "seed": seed, "graph_seed": gs, "phase": phase,
                                      "input_variable": r["input_variable"], "path": " -> ".join(r["neuron_ids"]),
                                      "ablation_prediction_delta": r["ablation_prediction_delta"],
                                      "important_in_model": r["important_in_model"],
                                      "above_random_control_p95": r["above_random_control_p95"]})
            phase_reports[phase] = {"IG": dict(zip(oracle.space.names, ig)), "IG_residual": residual,
                                    "variable_changes": changes, "interactions": pairs,
                                    "paths_tested": len(paths),
                                    "independent_TCAD_or_measurement": "NOT_PERFORMED"}
            for r in changes:
                counter_rows.append({"method": method, "seed": seed, "graph_seed": gs, "phase": phase,
                                     "kind": "surrogate_variable_intervention", "variable": r["variable"],
                                     "valid": r["valid"], "predicted_delta": r["prediction_delta"],
                                     "actual_delta": None, "counterexample": None,
                                     "claim_level": "MODEL_ASSOCIATION_ONLY"})
        # Physics interventions are allocated first to the FlyWire arm. Other
        # model explanations remain explicitly surrogate-only without new calls.
        if method == "flywire":
            aggregate = np.zeros(len(x))
            for phase in [p for p in PHASES if p in oracle.metric_names]:
                k = oracle.metric_names.index(phase)
                ig, _ = integrated_gradients(model, x, baseline, k, ig_steps)
                aggregate += np.abs(ig) / oracle.schema["metrics"][phase]["scale"]
            top = np.argsort(aggregate)[-2:][::-1]
            # Always probe N peak movement as the requested example, even if IG
            # does not rank it highly. Keep its significance determined by effects.
            peak = oracle.schema.get("profile", {}).get("peak_position")
            indices = list(top)
            if peak in oracle.space.names and oracle.space.names.index(peak) not in indices:
                indices.append(oracle.space.names.index(peak))
            for j in indices:
                for sign in [-1, 1]:
                    c, u, violations = perturb(oracle, best["candidate"], int(j), sign * .05)
                    if violations or fingerprint(c) == best["candidate_sha256"]:
                        continue
                    actual, source = physics(c)
                    predicted = model.predict(np.array([x, u]))[0]
                    for phase in [p for p in PHASES if p in oracle.metric_names]:
                        k = oracle.metric_names.index(phase)
                        pdiff = float(predicted[1, k] - predicted[0, k])
                        actual_delta = float(actual["metrics"][phase] - best["metrics"][phase]) if actual and actual["status"] == "ok" else None
                        evidence = "NONPHYSICAL_TEST_ONLY" if oracle.schema["evidence_level"] == "NONPHYSICAL_TEST_ONLY" else "ORACLE_VERIFIED_CHANGE" if actual_delta is not None else "MODEL_ASSOCIATION_ONLY"
                        deadband = oracle.schema["metrics"][phase]["scale"] * 1e-6
                        counter = bool(pdiff * actual_delta < 0) if actual_delta is not None and abs(actual_delta) > deadband and abs(pdiff) > deadband else None
                        null_effect = actual_delta is not None and abs(actual_delta) <= deadband
                        if evidence == "ORACLE_VERIFIED_CHANGE" and null_effect:
                            evidence = "ORACLE_VERIFIED_NULL_EFFECT"
                        counter_rows.append({"method": method, "seed": seed, "graph_seed": gs, "phase": phase,
                                             "kind": "oracle_variable_intervention", "variable": oracle.space.names[int(j)],
                                             "sign": sign, "valid": True, "predicted_delta": pdiff,
                                             "actual_delta": actual_delta, "counterexample": counter,
                                             "oracle_null_effect": null_effect,
                                             "spurious_predicted_effect": bool(null_effect and abs(pdiff) > oracle.schema["metrics"][phase]["scale"] * config.get("ablation_tolerance", .0001)),
                                             "claim_level": evidence, "oracle_source": source,
                                             "independent_verification": "NOT_PERFORMED"})
                        if actual is not None and actual["status"] == "ok":
                            for change in intermediate_changes(best, actual, phase):
                                mechanism_rows.append({"method": method, "seed": seed, "graph_seed": gs,
                                    "phase": phase, "variable": oracle.space.names[int(j)], "sign": sign,
                                    "metric_delta": actual_delta, "claim_level": evidence, **change})
                        else:
                            mechanism_rows.append({"method": method, "seed": seed, "graph_seed": gs,
                                "phase": phase, "variable": oracle.space.names[int(j)], "sign": sign,
                                "metric_delta": None, "available": False, "reason": source,
                                "claim_level": "NOT_VERIFIED"})
        write_json(output_dir / "explanations.json", phase_reports)
        print(f"Explained {method} seed={seed} graph={gs}; interpretation calls {used}/{budget}", flush=True)
    stable_rows = []
    for method in ["flywire", "rewired", "mlp"]:
        for phase in [p for p in PHASES if p in oracle.metric_names]:
            entries = [r for r in stability if r["method"] == method and r["phase"] == phase]
            for left, right in itertools.combinations(entries, 2):
                aa, bb = np.abs(left["ig"]), np.abs(right["ig"])
                coef = spearmanr(aa, bb).statistic if np.std(aa) and np.std(bb) else None
                atop, btop = set(np.argsort(aa)[-3:]), set(np.argsort(bb)[-3:])
                stable_rows.append({"method": method, "phase": phase,
                                    "left_seed": left["seed"], "right_seed": right["seed"],
                                    "left_graph_seed": left["graph_seed"], "right_graph_seed": right["graph_seed"],
                                    "abs_IG_spearman": coef, "top3_jaccard": len(atop & btop) / len(atop | btop),
                                    "same_probe_candidate": True,
                                    "limitation": "No individual-neuron correspondence is assumed across subgraphs"})
    for name, rows in [("variable_performance_map", variable_rows), ("network_path_map", path_rows),
                       ("physical_mechanism_map", mechanism_rows), ("counterexamples", counter_rows),
                       ("explanation_stability", stable_rows)]:
        pd.DataFrame(rows).to_csv(out / f"{name}.csv", index=False)
    write_json(out / "stability_attributions.json", stability)
    write_json(out / "budget.json", {"interpretation_budget": budget, "new_oracle_calls": used,
                                    "charged_to_search": False,
                                    "independent_TCAD_or_measurement": "NOT_PERFORMED"})
    return out
