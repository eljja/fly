"""Equal logical budgets, prequential predictions, append-only oracle records."""
from __future__ import annotations

import importlib.util
import json
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

from . import __version__
from .graph import fixture, prepare, rewire
from .metrics import hypervolume, pareto
from .models import Ensemble
from .oracle import Oracle
from .util import digest, fingerprint, read_json, runtime, write_json

METHODS = ["flywire", "rewired", "mlp", "coarse_refine", "sobol", "tpe"]


def read_records(directory):
    return [read_json(p) for p in sorted((Path(directory) / "evaluations").glob("*.json"))]


def successful(records):
    return [r for r in records if r["status"] == "ok" and not any(v.get("hard", True) for v in r["violations"])]


def table(records):
    rows = []
    for r in records:
        row = {k: r.get(k) for k in ["index", "status", "elapsed_s", "source", "candidate_sha256"]}
        row.update(r["candidate"])
        row.update(r.get("metrics", {}))
        row["material_ready"] = r["status"] == "ok" and not r.get("violations")
        native = r.get("native", {}).get("metrics", {})
        row.update({"native_" + k: native[k] for k in ["score", "pgmRequiredV", "ersRequiredV", "retention10sPct", "operable", "mw0V"] if k in native})
        row["violations_json"] = json.dumps(r.get("violations", []))
        row["error"] = r.get("error")
        if r.get("prediction_before_evaluation"):
            row.update({"prequential_" + k: v for k, v in r["prediction_before_evaluation"].items()})
        rows.append(row)
    return pd.DataFrame(rows)


def save_tables(directory, records):
    frame = table(records)
    frame.to_csv(Path(directory) / "results.csv", index=False)
    if importlib.util.find_spec("pyarrow"):
        frame.to_parquet(Path(directory) / "results.parquet", index=False)


def evaluate_record(oracle, directory, candidate, index, source, prediction=None):
    result = oracle.evaluate(candidate)
    result.update(index=index, source=source, candidate_sha256=fingerprint(candidate),
                  physical_input_sha256=oracle.input_key(candidate))
    if prediction is not None:
        result["prediction_before_evaluation"] = prediction
    write_json(Path(directory) / "evaluations" / f"{index:06d}.json", result)
    return result


def initial_pool(oracle, directory, count, seed, initial_candidates=None):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    records = read_records(directory)
    candidates = list(oracle.space.sobol(max(4096, count * 64), seed))
    candidates = [oracle.space.encode(c) for c in (initial_candidates or [])] + candidates
    seen = set()
    attempted = 0
    for u in candidates:
        c = oracle.space.decode(u)
        key = fingerprint(c)
        profile, violations = oracle.validate(c)
        if violations:
            continue
        physical_key = oracle.input_key(c, profile)
        if physical_key in seen:
            continue
        seen.add(physical_key)
        if attempted < len(records):
            if records[attempted]["candidate_sha256"] != key:
                raise RuntimeError("Common initial pool mismatch on resume")
            attempted += 1
            continue
        if len(records) >= count:
            break
        records.append(evaluate_record(oracle, directory, c, len(records), "common_initial"))
        attempted += 1
    if len(records) != count:
        raise RuntimeError("Unable to generate enough valid initial candidates")
    if len(successful(records)) < 3:
        raise RuntimeError("Fewer than three successful initial oracle results; inspect engine errors")
    save_tables(directory, records)
    return records


def candidate_pool(oracle, records, config, seed):
    space = oracle.space
    rng = np.random.default_rng(seed)
    count = config["pool_size"]
    fresh = space.sobol(count, seed)
    good = successful(records)
    if good:
        ranked = sorted(good, key=lambda r: oracle.utility(r["metrics"]).mean(), reverse=True)
        elite = np.array([space.encode(r["candidate"]) for r in ranked[:min(5, len(ranked))]])
        parents = elite[rng.integers(0, len(elite), size=count)]
        mutated = np.clip(parents + rng.normal(0, config["mutation_sigma"], parents.shape), 0, 1)
        profile_indices = [i for i, v in enumerate(space.variables) if v["name"] in
                           [space.schema.get("profile", {}).get(k) for k in
                            ["peak_position", "peak_width", "peak_height", "left_boundary", "right_boundary", "asymmetry"]]]
        pm = parents.copy()
        if profile_indices:
            pm[:, profile_indices] = np.clip(pm[:, profile_indices] +
                rng.normal(0, config["mutation_sigma"], (count, len(profile_indices))), 0, 1)
        raw = np.vstack([fresh, mutated, pm])
    else:
        raw = fresh
    seen = {r.get("physical_input_sha256", oracle.input_key(r["candidate"], r.get("profile"))) for r in records}
    candidates, encoded = [], []
    for u in raw:
        c = space.decode(u)
        key = fingerprint(c)
        profile, violations = oracle.validate(c)
        if violations:
            continue
        physical_key = oracle.input_key(c, profile)
        if physical_key in seen:
            continue
        seen.add(physical_key)
        candidates.append(c)
        encoded.append(space.encode(c))
    if not candidates:
        raise RuntimeError("Candidate pool exhausted by constraints/duplicates")
    return candidates, np.array(encoded)


def train_model(oracle, records, adjacency, config, seed, mlp):
    good = successful(records)
    x = np.array([oracle.space.encode(r["candidate"]) for r in good])
    # Reorder explicitly against schema instead of trusting engine dict order.
    y = np.array([[r["metrics"][k] for k in oracle.metric_names] for r in good])
    return Ensemble(x.shape[1], y.shape[1], adjacency, config, seed, mlp).fit(x, y)


def summary(oracle, records, method, seed, graph_seed, elapsed):
    good = successful(records)
    utilities = np.array([oracle.utility(r["metrics"]) for r in good])
    best = max(good, key=lambda r: oracle.utility(r["metrics"]).mean()) if good else None
    prediction_errors = []
    seen_physical = set()
    repeated_validation = 0
    for r in records:
        key = r.get("physical_input_sha256", oracle.input_key(r["candidate"], r.get("profile")))
        pred = r.get("prediction_before_evaluation")
        if key in seen_physical and pred:
            repeated_validation += 1
        if pred and key not in seen_physical and r in good:
            prediction_errors.append(oracle.utility(pred) - oracle.utility(r["metrics"]))
        seen_physical.add(key)
    return {"method": method, "seed": seed, "graph_seed": graph_seed,
            "budget_used": len(records), "physical_oracle_calls_this_arm": sum(r["source"] != "shared_initial" and r.get("oracle_called", r["status"] != "invalid") for r in records),
            "shared_initial_charged": sum(r["source"] == "shared_initial" for r in records),
            "successful": len(good), "failed_calls": sum(r["status"] == "error" for r in records),
            "target_count": sum(oracle.meets_targets(r["metrics"]) for r in good),
            "target_count_material_ready": sum(oracle.meets_targets(r["metrics"]) and not r["violations"] for r in good),
            "material_ready_count": sum(not r["violations"] for r in good),
            "soft_constraint_count": sum(bool(r["violations"]) for r in good),
            "pareto_count": len(pareto(utilities)) if len(utilities) else 0,
            "hypervolume": hypervolume(utilities),
            "hypervolume_material_ready": hypervolume([oracle.utility(r["metrics"]) for r in good if not r["violations"]]), "wall_elapsed_s": elapsed,
            "charged_oracle_s": sum(r["elapsed_s"] for r in records),
            "prequential_prediction_count": len(prediction_errors),
            "duplicate_physical_inputs_excluded_from_validation": repeated_validation,
            "unique_physical_inputs": len(seen_physical),
            "prequential_utility_rmse": float(np.sqrt(np.mean(np.array(prediction_errors) ** 2))) if prediction_errors else None,
            "best_selection_rule": "unweighted mean of fixed scaled metric utilities",
            "best_metrics": best["metrics"] if best else {},
            "best_candidate": best["candidate"] if best else {},
            "best_index": best["index"] if best else None,
            "evidence_level": oracle.schema["evidence_level"]}


def run_arm(oracle, directory, initial, adjacency, config, method, seed, graph_seed, stop_after=None):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    records = read_records(directory)
    state_path = directory / "state.json"
    prior = read_json(state_path).get("elapsed_s", 0.0) if state_path.exists() else 0.0
    start = time.perf_counter()
    for i, record in enumerate(initial):
        if i < len(records):
            if records[i]["candidate_sha256"] != record["candidate_sha256"]:
                raise RuntimeError("Arm initial evaluations differ from common pool")
            continue
        copy = dict(record, source="shared_initial")
        write_json(directory / "evaluations" / f"{i:06d}.json", copy)
        records.append(copy)
    tpe = None
    if method == "tpe":
        import optuna
        optuna.logging.set_verbosity(optuna.logging.WARNING)
        tpe = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed))
        # Rebuild the exact sampler sequence after interruption, including invalid
        # candidate retries, by replaying trial params stored beside each record.
        for r in initial:
            params = dict(r["candidate"])
            distributions = {v["name"]: optuna.distributions.FloatDistribution(*v["bounds"], step=v.get("step"))
                             for v in oracle.space.variables}
            value = float(oracle.utility(r["metrics"]).mean()) if r["status"] == "ok" and not any(v.get("hard", True) for v in r["violations"]) else -1e6
            tpe.add_trial(optuna.trial.create_trial(params=params, distributions=distributions, value=value))
        replay = read_json(directory / "tpe_replay.json") if (directory / "tpe_replay.json").exists() else []
        for saved in replay:
            trial = tpe.ask()
            sampled = {v["name"]: trial.suggest_float(v["name"], *v["bounds"], step=v.get("step"))
                       for v in oracle.space.variables}
            if fingerprint(sampled) != fingerprint(saved["candidate"]):
                raise RuntimeError("TPE replay diverged; use pinned Optuna version")
            tpe.tell(trial, saved["value"])
        # Recover a completed oracle evaluation whose replay write was interrupted.
        traced = {r.get("record_index") for r in replay if "record_index" in r}
        for r in records[len(initial):]:
            if r["index"] in traced:
                continue
            trial = tpe.ask()
            sampled = {v["name"]: trial.suggest_float(v["name"], *v["bounds"], step=v.get("step"))
                       for v in oracle.space.variables}
            if fingerprint(sampled) != r["candidate_sha256"]:
                raise RuntimeError("Interrupted TPE evaluation cannot be replayed with current Optuna")
            value = float(oracle.utility(r["metrics"]).mean()) if r["status"] == "ok" and not any(v.get("hard", True) for v in r["violations"]) else -1e6
            tpe.tell(trial, value)
            replay.append({"candidate": sampled, "value": value, "record_index": r["index"]})
            write_json(directory / "tpe_replay.json", replay)
    while len(records) < config["budget"]:
        if stop_after is not None and len(records) >= stop_after:
            break
        iteration = len(records)
        iteration_seed = seed * 100003 + iteration * 7919
        model = None
        predicted = None
        if method == "tpe":
            existing = {r.get("physical_input_sha256", oracle.input_key(r["candidate"], r.get("profile"))) for r in records}
            for _ in range(10000):
                trial = tpe.ask()
                candidate = {v["name"]: trial.suggest_float(v["name"], *v["bounds"], step=v.get("step"))
                             for v in oracle.space.variables}
                _, violations = oracle.validate(candidate)
                if not violations and oracle.input_key(candidate) not in existing:
                    break
                tpe.tell(trial, -1e6)
                replay.append({"candidate": candidate, "value": -1e6})
                write_json(directory / "tpe_replay.json", replay)
            else:
                raise RuntimeError("TPE valid candidate generation exhausted")
        elif method == "sobol":
            seen = {r.get("physical_input_sha256", oracle.input_key(r["candidate"], r.get("profile"))) for r in records}
            for u in oracle.space.sobol(max(4096, config["budget"] * 64), seed):
                candidate = oracle.space.decode(u)
                _, violations = oracle.validate(candidate)
                if not violations and oracle.input_key(candidate) not in seen:
                    break
            else:
                raise RuntimeError("Sobol pool exhausted")
        else:
            candidates, x = candidate_pool(oracle, records, config, iteration_seed)
            if method in ["flywire", "rewired", "mlp"]:
                model = train_model(oracle, records, adjacency, config["model"], iteration_seed, method == "mlp")
                mean, uncertainty = model.predict(x)
                utilities = np.array([oracle.utility(dict(zip(oracle.metric_names, row))) for row in mean])
                scales = np.array([oracle.schema["metrics"][k]["scale"] for k in oracle.metric_names])
                weights = np.random.default_rng(iteration_seed).dirichlet(np.ones(mean.shape[1]))
                scores = (utilities + config["uncertainty_beta"] * uncertainty / scales) @ weights
                chosen = int(np.argmax(scores))
                predicted = dict(zip(oracle.metric_names, map(float, mean[chosen])))
                candidate = candidates[chosen]
                model.save(directory / "acquisition_model")
            else:
                # Standalone generic coarse/refine control. This is not a claim
                # that a missing legacy search algorithm has been reproduced.
                coarse_end = max(config["initial"], config["budget"] // 2)
                if iteration < coarse_end:
                    candidate = candidates[0]
                else:
                    best = max(successful(records), key=lambda r: oracle.utility(r["metrics"]).mean())
                    u = oracle.space.encode(best["candidate"])
                    rng = np.random.default_rng(iteration_seed)
                    direction = rng.normal(size=len(u))
                    step = config["mutation_sigma"] * max(.1, (config["budget"] - iteration) / config["budget"])
                    proposal = oracle.space.decode(np.clip(u + step * direction, 0, 1))
                    _, violations = oracle.validate(proposal)
                    candidate = proposal if not violations and oracle.input_key(proposal) not in {r.get("physical_input_sha256", oracle.input_key(r["candidate"], r.get("profile"))) for r in records} else candidates[0]
        record = evaluate_record(oracle, directory, candidate, iteration, method, predicted)
        records.append(record)
        if tpe is not None:
            value = float(oracle.utility(record["metrics"]).mean()) if record["status"] == "ok" and not any(v.get("hard", True) for v in record["violations"]) else -1e6
            tpe.tell(trial, value)
            replay.append({"candidate": candidate, "value": value, "record_index": iteration})
            write_json(directory / "tpe_replay.json", replay)
        save_tables(directory, records)
        write_json(state_path, {"completed": len(records), "elapsed_s": prior + time.perf_counter() - start,
                                "status": "running", "seed": seed, "method": method})
        print(f"  {method} seed={seed} graph={graph_seed} {len(records)}/{config['budget']} {record['status']}", flush=True)
    done = len(records) == config["budget"]
    if done and method in ["flywire", "rewired", "mlp"]:
        final = train_model(oracle, records, adjacency, config["model"], seed * 100003 + config["budget"] * 7919, method == "mlp")
        final.save(directory / "final_model")
    elapsed = prior + time.perf_counter() - start
    write_json(state_path, {"completed": len(records), "elapsed_s": elapsed,
                            "status": "complete" if done else "paused", "seed": seed, "method": method})
    result = summary(oracle, records, method, seed, graph_seed, elapsed)
    write_json(directory / "summary.json", result)
    save_tables(directory, records)
    return result


def run(config_path, connections=None, resume=False, stop_after=None):
    config = read_json(config_path)
    methods = config["methods"]
    if not set(methods) <= set(METHODS) or len(methods) != len(set(methods)):
        raise ValueError("Unknown or repeated methods")
    if config["initial"] < 3 or config["budget"] < config["initial"]:
        raise ValueError("Budget must cover at least three initial evaluations")
    if stop_after is not None and stop_after < config["initial"]:
        raise ValueError("--stop-after must cover the shared initial evaluations")
    if config["model"]["message_steps"] not in [2, 3] or config["model"]["ensemble"] < 2:
        raise ValueError("Use 2–3 message steps and at least two uncertainty ensemble members")
    if "tpe" in methods and not importlib.util.find_spec("optuna"):
        raise RuntimeError("Requested TPE requires Optuna; install it or explicitly remove tpe from config")
    oracle = Oracle(config["oracle"])
    test_only = oracle.schema["evidence_level"] == "NONPHYSICAL_TEST_ONLY"
    if test_only and not config.get("allow_test_fixture", False):
        raise RuntimeError("Nonphysical fixture requires explicit allow_test_fixture=true")
    if config.get("synthetic_graph", False) and not config.get("allow_test_fixture", False):
        raise RuntimeError("Synthetic graph requires explicit allow_test_fixture=true")
    root = Path(config["output"])
    code_hashes = {p.name: digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))}
    frozen = {"config": config, "oracle": oracle.identity, "code_version": __version__,
              "experiment_code_sha256": code_hashes}
    if root.exists() and (root / "manifest.json").exists():
        if not resume:
            raise RuntimeError("Experiment exists; use --resume or choose a new output")
        old = read_json(root / "manifest.json")
        if old["experiment_sha256"] != fingerprint(frozen):
            raise RuntimeError("Config/oracle changed; use a new experiment folder")
    else:
        root.mkdir(parents=True, exist_ok=True)
        write_json(root / "manifest.json", {**frozen, "experiment_sha256": fingerprint(frozen),
                                            "runtime": runtime(), "connections_argument": str(connections) if connections else None,
                                            "comparison_claim_allowed": not test_only and not config.get("synthetic_graph", False),
                                            "budget_policy": "Common initial calls computed once per search seed and charged identically to all arms; later calls unique within each arm. Errors consume budget."})
        write_json(root / "config.json", config)
        write_json(root / "oracle_schema.json", oracle.schema)
    snapshot = root / "source_snapshot"
    if not snapshot.exists():
        for src in Path(__file__).parent.glob("*.py"):
            target = snapshot / "flyflash" / src.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
        repository_root = Path(__file__).resolve().parents[1]
        for source_file in oracle.schema.get("source_files", []):
            src = Path(source_file)
            try:
                relative = src.relative_to(repository_root)
            except ValueError:
                relative = Path("external") / src.name
            target = snapshot / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
    seeds, graph_seeds = config["seeds"], config["graph_seeds"]
    if len(set(seeds)) != len(seeds) or len(set(graph_seeds)) != len(graph_seeds):
        raise ValueError("Seeds must be unique")
    logical = len(seeds) * len(graph_seeds) * len(methods) * config["budget"]
    physical = len(seeds) * config["initial"] + len(seeds) * len(graph_seeds) * len(methods) * (config["budget"] - config["initial"])
    completed_initial = sum(len(read_records(root / "initial" / f"seed_{s}")) for s in seeds)
    completed_arms = sum(len(read_records(root / "arms" / f"graph_{g}" / f"seed_{s}" / m)) -
                         min(config["initial"], len(read_records(root / "arms" / f"graph_{g}" / f"seed_{s}" / m)))
                         for s in seeds for g in graph_seeds for m in methods)
    pending_calls = max(0, physical - completed_initial - completed_arms)
    print(f"Planned search budget: {logical} charged evaluations; {physical} new oracle calls before resume/cache", flush=True)
    print(f"Remaining search calls after saved results: {pending_calls}", flush=True)
    hint = config.get("expected_evaluation_seconds")
    if hint is None:
        print("Initial oracle time estimate: unknown until common initial pool is timed; set expected_evaluation_seconds for a planning estimate", flush=True)
    else:
        print(f"Initial remaining oracle-only estimate: {pending_calls * hint:.2f} s from configured {hint} s/call; training excluded", flush=True)
    print(f"Interpretability oracle budget (separate): <= {config.get('interpretation_budget', 0)} calls", flush=True)
    print("WARNING: official FlyWire graph + NONPHYSICAL test oracle" if test_only and not config.get("synthetic_graph")
          else "WARNING: NONPHYSICAL/SYNTHETIC pipeline test" if test_only or config.get("synthetic_graph")
          else "External physics oracle + FlyWire experiment", flush=True)
    graphs = {}
    for gs in graph_seeds:
        gd = root / "graphs" / f"graph_{gs}"
        if (gd / "provenance.json").exists():
            provenance = read_json(gd / "provenance.json")
            if digest(gd / "adjacency.npz") != provenance["adjacency_sha256"]:
                raise RuntimeError("Graph checkpoint checksum mismatch")
            a = sparse.load_npz(gd / "adjacency.npz")
        elif config.get("synthetic_graph", False):
            a = fixture(gd, config["graph_nodes"], gs)
        else:
            if not connections:
                raise RuntimeError("Pass --connections path/to/proofread_connections_783.feather, or run download first")
            a = prepare(connections, gd, config["graph_nodes"], gs)
        provenance = read_json(gd / "provenance.json")
        if config.get("require_official_checksum") and not provenance.get("official_checksum_verified"):
            raise RuntimeError("Official checksum not verified. Use the download command or supply its provenance sidecar; local filename is not source verification.")
        rd = root / "graphs" / f"rewired_{gs}"
        if (rd / "adjacency.npz").exists():
            rp = read_json(rd / "provenance.json")
            if digest(rd / "adjacency.npz") != rp["adjacency_sha256"]:
                raise RuntimeError("Rewired graph checksum mismatch")
            ra = sparse.load_npz(rd / "adjacency.npz")
        else:
            ra = rewire(gd, rd, gs + 123456)
        graphs[gs] = a, ra
    saved_manifest = read_json(root / "manifest.json")
    saved_manifest["graph_provenance"] = {
        str(g): read_json(root / "graphs" / f"graph_{g}" / "provenance.json") for g in graph_seeds}
    saved_manifest["official_graph_available"] = all(
        p.get("graph_kind") == "flywire" and p.get("official_checksum_verified")
        for p in saved_manifest["graph_provenance"].values())
    saved_manifest["physical_oracle_available"] = not test_only
    saved_manifest["comparison_claim_allowed"] = not test_only and saved_manifest["official_graph_available"]
    write_json(root / "manifest.json", saved_manifest)
    rows = []
    for seed in seeds:
        initial = initial_pool(oracle, root / "initial" / f"seed_{seed}", config["initial"], seed, config.get("initial_candidates"))
        mean_seconds = np.mean([r["elapsed_s"] for r in initial])
        remaining = max(0, pending_calls - config["initial"])
        print(f"Measured initial oracle latency {mean_seconds:.6f} s/call; estimated remaining oracle-only time {remaining * mean_seconds:.2f} s (training excluded)", flush=True)
        for gs in graph_seeds:
            for method in methods:
                adir = root / "arms" / f"graph_{gs}" / f"seed_{seed}" / method
                a = graphs[gs][1] if method == "rewired" else graphs[gs][0]
                if (adir / "state.json").exists() and (adir / "summary.json").exists() and read_json(adir / "state.json")["status"] == "complete":
                    result = read_json(adir / "summary.json")
                else:
                    write_json(adir / "arm_config.json", {"method": method, "seed": seed,
                               "graph_seed": gs, "config": config, "oracle_identity": oracle.identity})
                    result = run_arm(oracle, adir, initial, a, config, method, seed, gs, stop_after)
                rows.append({k: v for k, v in result.items() if not isinstance(v, dict)})
                rows[-1].update({"best_" + k: v for k, v in result["best_metrics"].items()})
                pd.DataFrame(rows).to_csv(root / "comparison.csv", index=False)
    write_json(root / "run_status.json", {"complete": all(r["budget_used"] == config["budget"] for r in rows),
                                            "rows": len(rows), "search_logical_budget": sum(r["budget_used"] for r in rows),
                                            "search_actual_calls": sum(r["physical_oracle_calls_this_arm"] for r in rows) +
                                                sum(len(read_records(root / "initial" / f"seed_{s}")) for s in seeds)})
    return root
