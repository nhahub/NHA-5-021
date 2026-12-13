"""Load compact checked JSON model parameters and score new user inputs."""
import json
import hashlib
import math
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent / "models"
POLICY = json.loads((ROOT / "priority_policy.json").read_text(encoding="utf-8"))


class Classifier:
    def __init__(self, name):
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        path = ROOT / f"{name}.json"
        model_bytes = path.read_bytes()
        if hashlib.sha256(model_bytes).hexdigest() != manifest["models"][name]["sha256"]:
            raise ValueError("Invalid model artifact checksum.")
        self.model = json.loads(model_bytes)
        self.mean = np.asarray(self.model["mean"])
        self.scale = np.asarray(self.model["scale"])
        if self.model["kind"] == "logistic":
            self.coef = np.asarray(self.model["coef"])
        else:
            self.support = np.asarray(self.model["support"])
            self.coef = np.asarray(self.model["dual_coef"])

    def score(self, features):
        x = (np.asarray(features) - self.mean) / self.scale
        if self.model["kind"] == "logistic":
            return float(x @ self.coef + self.model["intercept"])
        kernel = np.exp(-self.model["gamma"] * np.square(self.support - x).sum(axis=1))
        return float(kernel @ self.coef + self.model["intercept"])

    def predict(self, features):
        margin = self.score(features)
        return {"classification": "planet-like transit" if margin >= 0 else "likely false positive",
                "decision_score": round(margin, 4), "model": self.model["kind"],
                "score_type": "uncalibrated decision margin"}


def clip(value):
    return min(1, max(0, value))


def positive(value):
    if value is None or value == "":
        return None
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Physical values must be positive and finite.")
    return value


def research_priority(mission, planet_radius, insolation, depth_ppm, magnitude):
    """Versioned rubric for follow-up prioritization using catalog measurements."""
    if mission not in ("Kepler", "TESS"):
        raise ValueError("Mission must be Kepler or TESS.")
    radius, flux, depth = map(positive, (planet_radius, insolation, depth_ppm))
    mag = None if magnitude in ("", None) else float(magnitude)
    if mag is not None and not math.isfinite(mag):
        raise ValueError("Magnitude must be finite.")
    # A small-radius and moderate-irradiation proxy, plus detectability for follow-up.
    # Both missions use their own native broadband magnitude and native depth.
    scores = {
        "small_radius": None if radius is None else clip(1 - abs(math.log2(radius / 1.2))/2),
        "moderate_irradiation": None if flux is None else clip(1 - abs(math.log2(flux))/2),
        "transit_depth": None if depth is None else clip(math.log10(max(depth, 50)/50)/2),
        "host_brightness": None if mag is None else clip((16-mag)/8),
    }
    weights = POLICY["weights"]
    coverage = sum(weights[k] for k,v in scores.items() if v is not None)
    value = 100*sum(weights[k]*v for k,v in scores.items() if v is not None)
    label = "insufficient evidence" if radius is None or flux is None or coverage < POLICY["minimum_evidence_coverage"] else (
        "high priority" if value >= POLICY["high_priority_threshold"] else "low priority")
    return {"method": POLICY["version"], "score": round(value, 2), "priority": label,
            "evidence_coverage": round(coverage, 2), "components": {k:None if v is None else round(v*100, 2) for k,v in scores.items()},
            "objective": "Prioritize candidates for follow-up observation to confirm their planetary nature.",
            "weights": dict(weights),
            "missing_evidence": [key for key, component in scores.items() if component is None],
            "reasons": [{"measurement": key, "points": round(100 * weights[key] * score, 2)}
                        for key, score in scores.items() if score is not None],
            "interpretation": "Follow-up heuristic using radius, irradiation and observability; no measured habitability or confirmed life."}
