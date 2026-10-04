"""Schema-driven variables and a compact DTOX profile on the oracle's 1 Å grid."""
from __future__ import annotations

import numpy as np
from scipy.stats import qmc


class Space:
    def __init__(self, schema):
        self.schema = schema
        self.variables = schema["variables"]
        self.names = [v["name"] for v in self.variables]
        self.bounds = np.array([v["bounds"] for v in self.variables], dtype=float)
        if len(set(self.names)) != len(self.names) or not np.all(np.isfinite(self.bounds)):
            raise ValueError("Variable names must be unique and bounds finite")
        if np.any(self.bounds[:, 1] <= self.bounds[:, 0]):
            raise ValueError("Variable bounds must have positive width")
        for v in self.variables:
            if not v.get("unit") or not v.get("meaning"):
                raise ValueError("Each variable requires unit and meaning: " + v["name"])

    def decode(self, u):
        values = self.bounds[:, 0] + np.asarray(u) * np.diff(self.bounds, axis=1).ravel()
        out = {}
        for v, value in zip(self.variables, values):
            step = v.get("step")
            if step:
                value = v["bounds"][0] + round((value - v["bounds"][0]) / step) * step
            out[v["name"]] = float(np.clip(value, *v["bounds"]))
        return out

    def encode(self, candidate):
        return (np.array([candidate[n] for n in self.names]) - self.bounds[:, 0]) / np.diff(self.bounds, axis=1).ravel()

    def sobol(self, count, seed):
        m = int(np.ceil(np.log2(max(count, 1))))
        return qmc.Sobol(len(self.names), scramble=True, seed=seed).random_base2(m)[:count]

    def profile(self, candidate):
        p = self.schema.get("profile")
        if not p:
            return None
        t = candidate[p["thickness_variable"]]
        scale = {"nm": 10.0, "angstrom": 1.0}.get(p["thickness_unit"])
        if scale is None:
            raise ValueError("Profile thickness unit must be nm or angstrom")
        n = t * scale
        if n <= 0 or abs(n - round(n)) > 1e-7:
            raise ValueError("DTOX thickness must be a positive multiple of 1 Å")
        z = np.arange(int(round(n)) + 1, dtype=float)
        u = z / n
        peak = candidate[p["peak_position"]]
        width = candidate[p["peak_width"]]
        height = candidate[p["peak_height"]]
        left, right = candidate[p["left_boundary"]], candidate[p["right_boundary"]]
        skew = candidate[p["asymmetry"]]
        if not 0 < peak < 1 or width <= 0 or abs(skew) >= 1:
            raise ValueError("Invalid compact profile position, width, or asymmetry")
        widths = width * np.where(u < peak, 1 - skew, 1 + skew)
        # Endpoint taper preserves exact boundary concentrations. Height is an
        # additive peak coefficient, not a claim about a chemical concentration law.
        bump = np.exp(-0.5 * ((u - peak) / widths) ** 2)
        taper = np.where(u <= peak, u / peak, (1 - u) / (1 - peak))
        concentration = left * (1 - u) + right * u + height * bump * taper
        return {"z_angstrom": z.tolist(), "N": concentration.tolist(),
                "N_unit": p["N_unit"], "grid_angstrom": 1.0,
                "representation": "asymmetric_gaussian_endpoint_taper_v1"}

    def local_violations(self, candidate, profile):
        out = []
        for v in self.variables:
            value = candidate[v["name"]]
            if not np.isfinite(value) or not v["bounds"][0] <= value <= v["bounds"][1]:
                out.append({"name": "bound:" + v["name"], "magnitude": 1.0})
        if profile:
            n = np.array(profile["N"])
            lo, hi = self.schema["profile"]["N_bounds"]
            excess = max(float(np.max(n) - hi), float(lo - np.min(n)), 0.0)
            if excess:
                out.append({"name": "N_concentration", "magnitude": excess,
                            "unit": profile["N_unit"]})
        return out
