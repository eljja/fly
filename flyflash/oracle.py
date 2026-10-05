"""Strict external-oracle contract. Never substitutes synthetic values for physics."""
from __future__ import annotations

import importlib
import inspect
import time
from pathlib import Path

import numpy as np

from .space import Space
from .util import digest, fingerprint

INTERMEDIATE_KEYS = ["position_field", "position_barrier", "voltage_partition",
                     "trap_occupancy", "charge_centroid", "FN", "DT", "PF", "TAT"]
REQUIRED_METRICS = ["pgm", "ers", "retention_e", "retention_h", "memory_window"]


class Oracle:
    def __init__(self, specification):
        module, factory = specification.split(":", 1)
        self.engine = getattr(importlib.import_module(module), factory)()
        self.schema = self.engine.describe()
        for key in ["engine_id", "engine_version", "evidence_level", "variables", "metrics", "fixed_conditions"]:
            if key not in self.schema:
                raise ValueError("Oracle schema missing " + key)
        if not all(k in self.schema["metrics"] for k in REQUIRED_METRICS):
            raise ValueError("Oracle must report PGM, ERS, both retentions, and memory window separately")
        for k, spec in self.schema["metrics"].items():
            for field in ["unit", "meaning", "direction", "reference", "scale", "target"]:
                if field not in spec:
                    raise ValueError(f"Metric {k} missing {field}")
            if spec["direction"] not in ["max", "min"] or spec["scale"] <= 0:
                raise ValueError("Invalid metric direction/scale")
        self.metric_names = [k for k, spec in self.schema["metrics"].items() if spec.get("available", True)]
        if not self.metric_names:
            raise ValueError("No available oracle metrics")
        self.space = Space(self.schema)
        self.specification = specification
        source = inspect.getsourcefile(type(self.engine))
        self.identity = {"factory": specification, "schema_sha256": fingerprint(self.schema),
                         "source_file": source,
                         "source_sha256": digest(source) if source and Path(source).is_file() else None}
        self.identity["declared_engine_files"] = {str(p): digest(p) for p in self.schema.get("source_files", [])}

    def validate(self, candidate):
        try:
            profile = self.space.profile(candidate)
        except ValueError as e:
            return None, [{"name": "profile", "magnitude": 1.0, "detail": str(e)}]
        violations = self.space.local_violations(candidate, profile)
        violations.extend(self.engine.validate(candidate, profile, self.schema["fixed_conditions"]))
        return profile, violations

    def input_key(self, candidate, profile=None):
        if profile is None:
            profile = self.space.profile(candidate)
        canonical = getattr(self.engine, "canonical_input", None)
        return fingerprint(canonical(candidate, profile, self.schema["fixed_conditions"]) if canonical else candidate)

    def evaluate(self, candidate):
        profile, violations = self.validate(candidate)
        start = time.perf_counter()
        if violations:
            return {"status": "invalid", "candidate": candidate, "profile": profile,
                    "metrics": {}, "violations": violations, "elapsed_s": 0.0,
                    "oracle_called": False}
        try:
            result = self.engine.evaluate(candidate, profile, self.schema["fixed_conditions"])
            if set(result["metrics"]) != set(self.schema["metrics"]):
                raise ValueError("Returned metric names differ from schema")
            if not all(np.isfinite(float(result["metrics"][k])) for k in self.metric_names):
                raise ValueError("Oracle returned nonfinite metric")
            for k in set(self.schema["metrics"]) - set(self.metric_names):
                if result["metrics"][k] is not None:
                    raise ValueError("Unavailable metric must be null: " + k)
            result.setdefault("violations", [])
            # The engine must tag intermediate units and availability. We do not
            # reconstruct fields or infer current contributions from final outputs.
            intermediates = result.setdefault("intermediates", {})
            for phase in ["pgm", "ers", "retention_e", "retention_h"]:
                block = intermediates.setdefault(phase, {})
                for name in INTERMEDIATE_KEYS:
                    block.setdefault(name, {"available": False, "reason": "not supplied by engine"})
                    value = block[name]
                    if not isinstance(value, dict) or "available" not in value:
                        raise ValueError(f"Intermediate {phase}/{name} requires availability metadata")
                    if value["available"] and not value.get("unit"):
                        raise ValueError(f"Intermediate {phase}/{name} requires an explicit unit")
            result.update(status="ok", candidate=candidate, profile=profile,
                          elapsed_s=time.perf_counter() - start, oracle_called=True)
            return result
        except Exception as e:
            # Failed physical calls consume budget; details are retained.
            return {"status": "error", "candidate": candidate, "profile": profile,
                    "metrics": {}, "violations": [], "error": repr(e),
                    "elapsed_s": time.perf_counter() - start, "oracle_called": True}

    def utility(self, metrics):
        return np.array([(1 if s["direction"] == "max" else -1) *
                         (metrics[k] - s["reference"]) / s["scale"]
                         for k, s in self.schema["metrics"].items() if k in self.metric_names], dtype=float)

    def meets_targets(self, metrics):
        return all(metrics[k] >= s["target"] if s["direction"] == "max"
                   else metrics[k] <= s["target"] for k, s in self.schema["metrics"].items() if k in self.metric_names)
