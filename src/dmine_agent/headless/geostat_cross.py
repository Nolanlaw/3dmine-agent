"""Independent semivariograms, ordinary kriging and reporting evidence gates."""

from dataclasses import asdict, dataclass
import math

import numpy as np
from scipy.linalg import solve
from scipy.optimize import least_squares
from scipy.spatial.distance import cdist, pdist


def _coordinates(values):
    array = np.asarray(values, dtype=float)
    if array.ndim != 2 or array.shape[1] != 3 or len(array) == 0 or not np.isfinite(array).all():
        raise ValueError("a nonempty finite N×3 coordinate array is required")
    return array


def _samples(points, grades):
    points = _coordinates(points)
    grades = np.asarray(grades, dtype=float)
    if grades.shape != (len(points),) or not np.isfinite(grades).all():
        raise ValueError("one finite grade per point is required")
    if len(np.unique(points, axis=0)) != len(points):
        raise ValueError("duplicate sample locations require explicit declustering or aggregation")
    return points, grades


def experimental_variogram(points, grades, *, bins=12, max_lag=None) -> list[dict]:
    points, grades = _samples(points, grades)
    if len(points) < 2 or type(bins) is not int or not 1 <= bins <= 1000:
        raise ValueError("at least two locations and 1–1000 lags are required")
    distances = pdist(points)
    semivariances = pdist(grades[:, None], metric="sqeuclidean") / 2
    maximum = float(distances.max()) if max_lag is None else float(max_lag)
    if not math.isfinite(maximum) or maximum <= 0:
        raise ValueError("max lag must be positive")
    use = distances <= maximum
    lags = np.minimum((distances[use] / maximum * bins).astype(int), bins - 1)
    counts = np.bincount(lags, minlength=bins)
    sums = np.bincount(lags, weights=distances[use], minlength=bins)
    gamma = np.bincount(lags, weights=semivariances[use], minlength=bins)
    return [{"bin": int(i), "lag": float(sums[i] / counts[i]), "gamma": float(gamma[i] / counts[i]),
             "pairs": int(counts[i])} for i in np.flatnonzero(counts)]


@dataclass(frozen=True)
class Variogram:
    model: str
    nugget: float
    partial_sill: float
    range: float

    def __post_init__(self):
        if self.model not in {"spherical", "exponential"}:
            raise ValueError("expected a spherical or exponential model")
        if not all(math.isfinite(v) for v in (self.nugget, self.partial_sill, self.range)):
            raise ValueError("nonfinite variogram parameters")
        if self.nugget < 0 or self.partial_sill < 0 or self.sill <= 0 or self.range <= 0:
            raise ValueError("positive total sill/range and nonnegative components required")

    @property
    def sill(self):
        return self.nugget + self.partial_sill

    def semivariance(self, distances):
        distances = np.asarray(distances)
        h = distances / self.range
        if self.model == "spherical":
            x = np.minimum(h, 1)
            structure = 1.5 * x - 0.5 * x**3
        else:
            # Practical range, using the conventional 3 × e-folding distance.
            structure = -np.expm1(-3 * h)
        return np.where(distances == 0, 0, self.nugget + self.partial_sill * structure)

    def covariance(self, distances):
        return self.sill - self.semivariance(distances)


def fit_variogram(experimental, model: str) -> dict:
    lag = np.asarray([row["lag"] for row in experimental], dtype=float)
    gamma = np.asarray([row["gamma"] for row in experimental], dtype=float)
    pairs = np.asarray([row["pairs"] for row in experimental], dtype=float)
    if (len(lag) < 3 or len(np.unique(lag)) < 3 or not np.isfinite([lag, gamma, pairs]).all()
            or np.any(lag <= 0) or np.any(gamma < 0) or np.any(pairs <= 0) or gamma.max() <= 0):
        raise ValueError("fit requires three populated positive lag distances and nonzero grade variation")
    weight = np.sqrt(pairs / pairs.max())
    yscale, xscale = gamma.max(), lag.max()

    def residual(parameters):
        nugget, sill, distance = parameters
        candidate = Variogram(model, float(nugget), float(sill), float(distance))
        return (candidate.semivariance(lag / xscale) - gamma / yscale) * weight

    fit = least_squares(residual, (0.05, 0.95, 0.6), bounds=((0, 1e-12, 1e-9), np.inf))
    if not fit.success:
        raise ValueError("variogram fit did not converge")
    n, s, a = fit.x
    fitted = Variogram(model, float(n * yscale), float(s * yscale), float(a * xscale))
    return {"variogram": asdict(fitted),
            "weighted_rmse": float(np.sqrt(np.mean(np.square(fit.fun))) * yscale),
            "lag_count": len(lag)}


def idw(points, grades, targets, *, power=2.0, neighbors=None) -> list[float]:
    points, grades = _samples(points, grades)
    if not math.isfinite(power) or power <= 0:
        raise ValueError("IDW power must be positive")
    if neighbors is not None and (type(neighbors) is not int or neighbors < 1):
        raise ValueError("IDW neighbor count must be positive")
    predictions = []
    for distances in cdist(_coordinates(targets), points):
        index = np.argsort(distances, kind="stable")[:neighbors]
        nearest = distances[index]
        if nearest[0] == 0:
            predictions.append(float(grades[index[0]]))
        else:
            weights = (nearest[0] / nearest) ** power
            predictions.append(float(np.average(grades[index], weights=weights)))
    return predictions


def ordinary_kriging(points, grades, support, variogram: Variogram, *, neighbors=None) -> dict:
    """Predict a point or block support (equal-weight discretization) and compute QKNA."""
    points, grades = _samples(points, grades)
    support = _coordinates(support)
    if len(np.unique(support, axis=0)) != len(support):
        raise ValueError("block discretization points must be unique")
    if neighbors is not None and (type(neighbors) is not int or neighbors < 1):
        raise ValueError("kriging neighbor count must be positive")
    distances = cdist(points, support)
    chosen = np.argsort(distances.mean(axis=1), kind="stable")[:neighbors]
    covariance = variogram.covariance(cdist(points[chosen], points[chosen]))
    sample_target = variogram.covariance(distances[chosen]).mean(axis=1)
    target_variance = float(variogram.covariance(cdist(support, support)).mean())
    n = len(chosen)
    system = np.ones((n + 1, n + 1))
    system[:n, :n] = covariance / variogram.sill
    system[-1, -1] = 0
    solution = solve(system, np.r_[sample_target / variogram.sill, 1], assume_a="sym")
    weights = solution[:-1]
    estimated_variance = float(weights @ covariance @ weights)
    cross = float(weights @ sample_target)
    variance = target_variance - 2 * cross + estimated_variance
    if variance < -variogram.sill * 1e-8:
        raise ValueError("computed kriging variance is negative beyond numerical tolerance")
    variance = max(0.0, variance)
    negative = weights < -1e-10
    return {"estimate": float(weights @ grades[chosen]), "weights": weights.tolist(), "indices": chosen.tolist(),
            "variance": variance, "support_variance": target_variance,
            "KE": 1 - variance / target_variance if target_variance > 0 else None,
            "R": cross / estimated_variance if estimated_variance > variogram.sill * 1e-14 else None,
            "negative_weights": int(np.count_nonzero(negative)), "negative_weight_total": float(-weights[negative].sum())}


def swath_compare(observed_xyz, observed, estimated_xyz, estimated, *, bins=10) -> dict:
    """Shared X/Y/Z bin edges, with separate counts and means on each support."""
    observed_xyz, estimated_xyz = map(_coordinates, (observed_xyz, estimated_xyz))
    observed, estimated = map(lambda a: np.asarray(a, dtype=float), (observed, estimated))
    if (observed.shape != (len(observed_xyz),) or estimated.shape != (len(estimated_xyz),) or
            not np.isfinite(observed).all() or not np.isfinite(estimated).all() or
            type(bins) is not int or not 1 <= bins <= 1000):
        raise ValueError("finite aligned swath values and 1–1000 bins required")
    result = {}
    for axis, label in enumerate("XYZ"):
        a, b = observed_xyz[:, axis], estimated_xyz[:, axis]
        low, high = min(a.min(), b.min()), max(a.max(), b.max())
        edges = np.linspace(low, high, bins + 1) if high > low else np.array([low, high])
        swath = []
        n = len(edges) - 1
        ia, ib = (np.minimum(np.searchsorted(edges, v, side="right") - 1, n - 1) for v in (a, b))
        for i in range(n):
            measured, modeled = observed[ia == i], estimated[ib == i]
            left = float(measured.mean()) if measured.size else None
            right = float(modeled.mean()) if modeled.size else None
            swath.append({"lo": float(edges[i]), "hi": float(edges[i + 1]),
                          "observed_n": int(measured.size), "estimated_n": int(modeled.size),
                          "observed": left, "estimated": right,
                          "bias": right - left if left is not None and right is not None else None})
        result[label] = swath
    return result


def swath_figure(swaths, *, value_label="Grade"):
    """Render swath comparison tables as a three-panel Matplotlib Figure."""
    from matplotlib.figure import Figure

    figure = Figure(figsize=(10, 3.6), layout="constrained")
    axes = figure.subplots(1, 3, sharey=True)
    for axis, label in zip(axes, "XYZ"):
        rows = swaths[label]
        midpoints = [(row["lo"] + row["hi"]) / 2 for row in rows]
        for key, color, marker in (("observed", "#1d5973", "o"), ("estimated", "#bc5621", "s")):
            values = [row[key] if row[key] is not None else np.nan for row in rows]
            axis.plot(midpoints, values, color=color, marker=marker, markersize=4, label=key.title())
        axis.set(xlabel=label)
        axis.grid(axis="y", alpha=.22)
    axes[0].set_ylabel(value_label)
    axes[0].legend()
    return figure


REPORT_CATEGORIES = {
    "GB/T 17766-2020": {
        "resource": {"探明资源量", "控制资源量", "推断资源量"},
        "reserve": {"证实储量", "可信储量"},
    },
    "JORC 2012": {
        "resource": {"Measured", "Indicated", "Inferred"},
        "reserve": {"Proved", "Probable"},
    },
}


def _number(value):
    return type(value) in {int, float} and math.isfinite(value)


def resource_audit(blocks, *, standard, category, evidence, grade_unit="percent", cutoff=0.0) -> dict:
    """Audit computational prerequisites and declared classification evidence."""
    categories = REPORT_CATEGORIES.get(standard, {})
    kind = next((label for label, values in categories.items() if category in values), None)
    blocks = list(blocks)
    if not kind or grade_unit not in {"percent", "fraction", "g/t"} or not _number(cutoff) or cutoff < 0:
        raise ValueError("invalid reporting standard, category, grade unit or cutoff")
    if not blocks:
        raise ValueError("no blocks to audit")
    if any(not _number(block.get("volume_m3")) or block["volume_m3"] <= 0 for block in blocks):
        raise ValueError("positive m³ volumes required for all blocks")
    density_ok = [_number(block.get("SG")) and block["SG"] > 0 for block in blocks]
    total = math.fsum(block["volume_m3"] for block in blocks)
    coverage = math.fsum(block["volume_m3"] for block, ok in zip(blocks, density_ok) if ok) / total
    grade_upper = {"percent": 100.0, "fraction": 1.0, "g/t": math.inf}[grade_unit]
    missing = []
    if not all(density_ok):
        missing.append("SG")
    if any(not _number(b.get("grade")) or not 0 <= b["grade"] <= grade_upper for b in blocks):
        missing.append("grade")
    required = ["density_basis", "classification_basis", "economic_extraction_basis"]
    if kind == "reserve":
        required += ["modifying_factors", "technical_study", "source_resource_category"]
    if standard == "JORC 2012":
        required += ["competent_person"]
    missing.extend(key for key in required if not isinstance(evidence.get(key), str) or not evidence[key].strip())
    if kind == "reserve" and evidence.get("source_resource_category"):
        ineligible = {"Inferred", "推断资源量"}
        if evidence["source_resource_category"] not in categories["resource"] - ineligible:
            missing.append("eligible_source_resource_category")
        proved = {"Proved": "Measured", "证实储量": "探明资源量"}
        if category in proved and evidence["source_resource_category"] != proved[category]:
            missing.append("proved_requires_measured_resource")
    receipt = {"status": "blocked" if missing else "computed", "standard": standard, "category": category,
               "classification_kind": kind, "sg_count_coverage": sum(density_ok) / len(blocks),
               "sg_volume_coverage": coverage, "missing_evidence": missing, "cutoff": cutoff,
               "grade_unit": grade_unit, "tonnes": None, "contained_metal_tonnes": None}
    if not missing:
        selected = [(b["volume_m3"] * b["SG"], b["grade"]) for b in blocks if b["grade"] >= cutoff]
        factor = {"percent": 0.01, "fraction": 1, "g/t": 1e-6}[grade_unit]
        receipt.update(tonnes=math.fsum(t for t, _ in selected),
                       contained_metal_tonnes=math.fsum(t * grade * factor for t, grade in selected),
                       selected_blocks=len(selected))
    return receipt
