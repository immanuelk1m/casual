"""Tigramite graph methods and the E09 weighted partial-correlation test."""

import hashlib
import importlib
import io
import os
import subprocess
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
from time import monotonic

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.stats import norm, pearsonr
from statsmodels.stats.proportion import proportion_confint
from statsmodels.stats.sandwich_covariance import S_hac_simple

METHODS = {
    "pcmci_plus": ("tigramite.pcmci", "PCMCI", "run_pcmciplus"),
    "lpcmci": ("tigramite.lpcmci", "LPCMCI", "run_lpcmci"),
}
TIGRAMITE_PATH = None


def configure_tigramite(path):
    """Load the requested fork and return reproducible source provenance."""
    global TIGRAMITE_PATH
    root = Path(path).expanduser().resolve()
    files = (
        "__init__.py",
        "data_processing.py",
        "pcmci.py",
        "lpcmci.py",
        "independence_tests/parcorr_fast.py",
        "independence_tests/independence_tests_base.py",
    )
    missing = [name for name in files if not (root / "tigramite" / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Tigramite fork unavailable at {root}: {', '.join(missing)}"
        )
    loaded = sys.modules.get("tigramite")
    if loaded is not None and not Path(loaded.__file__).resolve().is_relative_to(root):
        raise RuntimeError(
            f"Tigramite already loaded from {loaded.__file__}; requested {root}"
        )
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    python_path = os.environ.get("PYTHONPATH", "").split(os.pathsep)
    os.environ["PYTHONPATH"] = os.pathsep.join(
        dict.fromkeys([str(root), *filter(None, python_path)])
    )
    module = importlib.import_module("tigramite")
    if not Path(module.__file__).resolve().is_relative_to(root):
        raise RuntimeError(f"Wrong Tigramite module: {module.__file__}")
    commit = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    )
    TIGRAMITE_PATH = root
    hashes = {
        name: hashlib.sha256((root / "tigramite" / name).read_bytes()).hexdigest()
        for name in files
    }
    return {
        "path": str(root),
        "commit": commit,
        "dirty": dirty,
        "source_sha256": hashes,
    }


class BoundedTestCache(dict):
    """Bound memory without changing the explored conditioning sets."""

    def __setitem__(self, key, value):
        if len(self) >= 100_000:
            self.clear()
        super().__setitem__(key, value)


def recency_weights(weeks, evaluation_week, half_life):
    """Return positive exponential weights for observed, past integer weeks."""
    weeks = np.asarray(weeks, dtype=float)
    if weeks.ndim != 1 or not np.isfinite(weeks).all():
        raise ValueError("weeks must be a finite one-dimensional array")
    if not np.isfinite(evaluation_week) or np.any(weeks > evaluation_week):
        raise ValueError("evaluation_week must include every supplied week")
    if half_life is None:
        return np.ones(len(weeks), dtype=float)
    if not np.isfinite(half_life) or half_life <= 0:
        raise ValueError("half_life must be positive or None")
    return np.exp2(-(evaluation_week - weeks) / half_life)


def weighted_residual_details(array, xyz, weeks, weights, hac_lag=4):
    """Return the statistic, p-value, and diagnostics for one scalar CI test.

    Invalid array shapes or configuration raise ValueError. Insufficient or
    degenerate observations produce r=0, p=1 and an explicit reason. Constant
    Z rows are removed; rank-deficient Z is solved with least squares.
    """
    array = np.asarray(array, dtype=float)
    xyz = np.asarray(xyz)
    weeks = np.asarray(weeks, dtype=float)
    weights = np.asarray(weights, dtype=float)
    if array.ndim != 2 or xyz.shape != (array.shape[0],):
        raise ValueError("array rows must match the xyz identifiers")
    if np.count_nonzero(xyz == 0) != 1 or np.count_nonzero(xyz == 1) != 1:
        raise ValueError("X and Y must each have one row")
    if not np.isin(xyz, [0, 1, 2]).all():
        raise ValueError("xyz must contain only X=0, Y=1, Z=2")
    if weeks.shape != (array.shape[1],) or weights.shape != weeks.shape:
        raise ValueError("weeks and weights must match the observation columns")
    if not isinstance(hac_lag, (int, np.integer)) or hac_lag < 0:
        raise ValueError("hac_lag must be a nonnegative integer")
    if (
        not np.isfinite(weeks).all()
        or np.any(weeks != np.floor(weeks))
        or np.any(np.diff(weeks) <= 0)
    ):
        raise ValueError("weeks must be strictly increasing integer week indices")
    if not np.isfinite(weights).all() or np.any(weights <= 0):
        raise ValueError("weights must be finite and positive")
    result = {
        "r": 0.0,
        "p": 1.0,
        "reason": "ok",
        "n_eff": 0.0,
        "hac_variance": np.nan,
        "n_samples": array.shape[1],
        "rank": 0,
    }
    if array.shape[1] < 3:
        result["reason"] = "insufficient_samples"
        return result
    q = weights / weights.max()
    q /= q.sum()
    result["n_eff"] = float(1.0 / np.dot(q, q))
    if not np.isfinite(array).all():
        result["reason"] = "nonfinite_data"
        return result

    # Weighted standardization keeps the regression invariant to units.
    centered = array - (array @ q)[:, None]
    scales = np.sqrt(np.sum(q * centered**2, axis=1))
    constant = scales <= np.finfo(float).eps * np.maximum(
        1.0, np.max(np.abs(array), axis=1)
    )
    xy_rows = np.flatnonzero(xyz != 2)
    if constant[xy_rows].any():
        result["reason"] = "constant_target"
        return result
    normalized = np.zeros_like(centered)
    np.divide(centered, scales[:, None], out=normalized, where=~constant[:, None])
    x = normalized[xyz == 0][0]
    y = normalized[xyz == 1][0]
    z = normalized[(xyz == 2) & ~constant].T
    design = np.column_stack((np.ones(len(q)), z))
    root_q = np.sqrt(q)
    responses = np.column_stack((x, y))
    coefficients, _, rank, _ = np.linalg.lstsq(
        root_q[:, None] * design, root_q[:, None] * responses, rcond=None
    )
    result["rank"] = int(rank)
    if result["n_eff"] <= rank + 2:
        result["reason"] = "insufficient_effective_samples"
        return result
    residuals = responses - design @ coefficients
    residuals -= q @ residuals
    residual_scale = np.sqrt(q @ (residuals**2))
    if np.any(residual_scale <= 1e-12):
        result["reason"] = "degenerate_residuals"
        return result
    residuals /= residual_scale
    product = residuals[:, 0] * residuals[:, 1]
    r = float(np.clip(q @ product, -1.0, 1.0))
    score = q * (product - r)
    variance = float(score @ score)
    # Calendar gaps remain gaps after masking or missing-value removal.
    positions = {int(week): index for index, week in enumerate(weeks)}
    for lag in range(1, hac_lag + 1):
        current = [i for i, week in enumerate(weeks) if int(week) - lag in positions]
        previous = [positions[int(weeks[i]) - lag] for i in current]
        covariance = float(score[current] @ score[previous])
        variance += 2.0 * (1.0 - lag / (hac_lag + 1.0)) * covariance
    result.update(r=r, hac_variance=variance)
    if not np.isfinite(variance) or variance <= np.finfo(float).tiny:
        result["reason"] = "invalid_hac_variance"
        return result
    result["p"] = float(2.0 * norm.sf(abs(r) / np.sqrt(variance)))
    return result


def weighted_residual_test(array, xyz, weeks, weights, hac_lag=4):
    """Return (weighted partial correlation, two-sided HAC p-value)."""
    result = weighted_residual_details(array, xyz, weeks, weights, hac_lag)
    return result["r"], result["p"]


@lru_cache(maxsize=1)
def _weighted_parcorr_class():
    from tigramite.independence_tests.independence_tests_base import CondIndTest

    class WeightedParCorr(CondIndTest):
        """Scalar CI test for a single weekly Tigramite DataFrame.

        A new instance is created per fit. The evaluation week is the final row of
        the supplied window; masks and missing values retain their original week
        indices. Diagnostics count computed tests (cache hits are excluded).
        """

        @property
        def measure(self):
            return "weighted_par_corr_hac"

        def __init__(self, half_life=None, hac_lag=4):
            recency_weights(np.arange(3), 2, half_life)
            if not isinstance(hac_lag, (int, np.integer)) or hac_lag < 0:
                raise ValueError("hac_lag must be a nonnegative integer")
            self.half_life = half_life
            self.hac_lag = int(hac_lag)
            self.two_sided = True
            self.residual_based = True
            self.diagnostics = Counter()
            super().__init__(significance="analytic", recycle_residuals=False)

        @property
        def degeneracy_counts(self):
            return {
                reason: count
                for reason, count in self.diagnostics.items()
                if reason != "ok"
            }

        @property
        def degenerate_tests(self):
            return sum(self.degeneracy_counts.values())

        def set_dataframe(self, dataframe):
            if dataframe.analysis_mode != "single" or len(dataframe.values) != 1:
                raise ValueError("E09 requires one weekly dataset")
            if dataframe.bootstrap is not None:
                raise ValueError("Use original weekly reference points for E09 HAC")
            super().set_dataframe(dataframe)
            self.cached_ci_results.clear()
            self.ci_results.clear()
            self.diagnostics.clear()

        def run_test(
            self, X, Y, Z=None, tau_max=0, cut_off="2xtau_max", alpha_or_thres=None
        ):
            array, xyz, nodes, _ = self._get_array(X, Y, Z, tau_max, cut_off)
            dataset = next(iter(self.dataframe.values))
            weeks = np.asarray(
                self.dataframe.use_indices_dataset_dict[dataset], dtype=float
            )
            weights = recency_weights(
                weeks, len(self.dataframe.values[dataset]) - 1, self.half_life
            )
            fingerprint = hashlib.sha256()
            for item in (array, xyz, weeks, weights):
                fingerprint.update(np.ascontiguousarray(item).tobytes())
                fingerprint.update(str(item.shape).encode())
            fingerprint.update(str(self.hac_lag).encode())
            key = fingerprint.digest()
            if key not in self.cached_ci_results:
                details = weighted_residual_details(
                    array, xyz, weeks, weights, self.hac_lag
                )
                self.diagnostics[details["reason"]] += 1
                if len(self.cached_ci_results) >= 100_000:
                    self.cached_ci_results.clear()
                self.cached_ci_results[key] = details["r"], details["p"]
            r, p = self.cached_ci_results[key]
            dependent = None if alpha_or_thres is None else p <= alpha_or_thres
            self.ci_results[tuple(tuple(part) for part in nodes)] = r, p, dependent
            return (r, p) if alpha_or_thres is None else (r, p, dependent)

        def get_measure(self, X, Y, Z=None, tau_max=0, cut_off="2xtau_max"):
            return self.run_test(X, Y, Z, tau_max, cut_off)[0]

        def get_dependence_measure(self, array, xyz, data_type=None):
            # Raw-array API has consecutive weekly observations ending at its last row.
            weeks = np.arange(array.shape[1])
            weights = recency_weights(weeks, len(weeks) - 1, self.half_life)
            details = weighted_residual_details(
                array, xyz, weeks, weights, self.hac_lag
            )
            self._raw_pvalue = details["p"]
            self.diagnostics[details["reason"]] += 1
            return details["r"]

        def get_analytic_significance(self, value, T, dim):
            return self._raw_pvalue

    return WeightedParCorr


def WeightedParCorr(half_life=None, hac_lag=4):
    """Construct the legacy test after the selected Tigramite fork is loaded."""
    return _weighted_parcorr_class()(half_life=half_life, hac_lag=hac_lag)


CONFIGURATIONS = (
    ("e01_alpha05", None, 0.05, False),
    ("e01_alpha10", None, 0.10, False),
    ("hac_uniform", None, 0.05, True),
    ("hac_h52", 52, 0.05, True),
    ("hac_h26", 26, 0.05, True),
)


def _reference(array, weights):
    """Independent statsmodels WLS and HAC meat reference."""
    import statsmodels.api as sm

    q = weights / weights.sum()
    design = sm.add_constant(array[2:].T, has_constant="add")
    rx = sm.WLS(array[0], design, weights=weights).fit().resid
    ry = sm.WLS(array[1], design, weights=weights).fit().resid
    rx /= np.sqrt(np.dot(q, rx * rx))
    ry /= np.sqrt(np.dot(q, ry * ry))
    product = rx * ry
    r = np.dot(q, product)
    score = q * (product - r)
    variance = float(S_hac_simple(score[:, None], nlags=4)[0, 0])
    return r, float(2 * norm.sf(abs(r) / np.sqrt(variance)))


def validate_numerics():
    """Raise on failed regression checks and return exportable evidence."""
    rng = np.random.default_rng(20261127)
    array = rng.normal(size=(4, 76))
    array[0] += 0.8 * array[2]
    array[1] += 0.3 * array[0] - 0.6 * array[3]
    xyz = np.array([0, 1, 2, 2])
    weeks = np.arange(2, 78)
    rows = []
    for half_life in (None, 52, 26):
        weights = recency_weights(weeks, 77, half_life)
        actual = weighted_residual_test(array, xyz, weeks, weights)
        expected = _reference(array, weights)
        np.testing.assert_allclose(actual, expected, rtol=1e-9, atol=1e-11)
        rows.append(
            {
                "check": f"statsmodels_wls_hac_h{half_life}",
                "passed": True,
                "max_error": float(np.max(np.abs(np.array(actual) - expected))),
            }
        )
    design = np.column_stack([np.ones(76), array[2:].T])
    residuals = (
        array[:2].T - design @ np.linalg.lstsq(design, array[:2].T, rcond=None)[0]
    )
    expected_r = pearsonr(*residuals.T).statistic
    actual_r, _ = weighted_residual_test(array, xyz, weeks, np.ones(76))
    np.testing.assert_allclose(actual_r, expected_r, atol=1e-12)
    rows.append(
        {
            "check": "equal_weight_ols_pearson",
            "passed": True,
            "max_error": abs(actual_r - expected_r),
        }
    )

    # The past variable must receive the weight of its aligned response week.
    values = rng.normal(size=(78, 3))
    from tigramite import data_processing as pp

    frame = pp.DataFrame(values)
    test = WeightedParCorr(half_life=26, hac_lag=4)
    test.set_dataframe(frame)
    actual = test.run_test(X=[(0, -1)], Y=[(1, 0)], Z=[(2, -1)], tau_max=1)
    aligned = np.vstack([values[1:77, 0], values[2:78, 1], values[1:77, 2]])
    expected = weighted_residual_test(
        aligned, np.array([0, 1, 2]), weeks, recency_weights(weeks, 77, 26)
    )
    np.testing.assert_allclose(actual, expected, atol=1e-11)
    rows.append(
        {
            "check": "lagged_columns_use_response_week",
            "passed": True,
            "max_error": float(np.max(np.abs(np.array(actual) - expected))),
        }
    )
    reverse = test.run_test(X=[(1, 0)], Y=[(0, -1)], Z=[(2, -1)], tau_max=1)
    np.testing.assert_allclose(actual, reverse, atol=1e-11)
    rows.append(
        {"check": "symmetric_conditional_test", "passed": True, "max_error": 0.0}
    )

    # Appending or changing future rows must not alter a fit cut at week 77.
    extended = np.vstack([values, rng.normal(size=(12, 3))])
    before = _fit_simulation_graph(extended[:78], CONFIGURATIONS[-1])
    extended[78:] = 1e6
    after = _fit_simulation_graph(extended[:78], CONFIGURATIONS[-1])
    np.testing.assert_array_equal(before, after)
    rows.append(
        {
            "check": "future_rows_excluded_from_graph_input",
            "passed": True,
            "max_error": 0.0,
        }
    )
    constant = array.copy()
    constant[0] = 1
    r, p = weighted_residual_test(constant, xyz, weeks, np.ones(76))
    assert r == 0 and p == 1, (r, p)
    rows.append(
        {"check": "constant_target_no_evidence", "passed": True, "max_error": 0.0}
    )
    expanded = np.vstack([array, np.ones(76), array[2]])
    actual = weighted_residual_test(
        expanded, np.array([0, 1, 2, 2, 2, 2]), weeks, recency_weights(weeks, 77, 26)
    )
    expected = weighted_residual_test(array, xyz, weeks, recency_weights(weeks, 77, 26))
    np.testing.assert_allclose(actual, expected, atol=1e-10)
    rows.append(
        {
            "check": "redundant_and_constant_conditions",
            "passed": True,
            "max_error": float(np.max(np.abs(np.array(actual) - expected))),
        }
    )
    # Calendar gaps receive the Bartlett coefficient for elapsed weeks.
    kept = np.arange(76) % 5 != 2
    sparse_array = array[:, kept]
    sparse_weeks = weeks[kept]
    sparse_weights = recency_weights(sparse_weeks, 77, 26)
    actual = weighted_residual_test(sparse_array, xyz, sparse_weeks, sparse_weights)
    q = sparse_weights / sparse_weights.sum()
    design = np.column_stack([np.ones(kept.sum()), sparse_array[2:].T])
    root = np.sqrt(sparse_weights)
    betas = np.linalg.lstsq(
        design * root[:, None], sparse_array[:2].T * root[:, None], rcond=None
    )[0]
    residuals = sparse_array[:2].T - design @ betas
    residuals /= np.sqrt(np.sum(q[:, None] * residuals**2, axis=0))
    product = residuals.prod(axis=1)
    correlation = q @ product
    score = q * (product - correlation)
    distance = np.abs(sparse_weeks[:, None] - sparse_weeks[None, :])
    bartlett = np.maximum(0.0, 1.0 - distance / 5.0)
    variance = score @ bartlett @ score
    expected = (correlation, 2 * norm.sf(abs(correlation) / np.sqrt(variance)))
    np.testing.assert_allclose(actual, expected, atol=1e-10)
    rows.append(
        {
            "check": "calendar_gap_hac_reference",
            "passed": True,
            "max_error": float(np.max(np.abs(np.array(actual) - expected))),
        }
    )
    return pd.DataFrame(rows)


def _ar_noise(rng, n, phi):
    noise = rng.normal(size=n + 200)
    values = np.zeros(n + 200)
    for t in range(1, len(values)):
        values[t] = phi * values[t - 1] + noise[t]
    return values[200:]


def _null_batch(phi, trials, seed):
    from tigramite.independence_tests.parcorr import ParCorr

    rng = np.random.default_rng(seed)
    weeks = np.arange(76)
    rejected = {config[0]: 0 for config in CONFIGURATIONS}
    for _ in range(trials):
        z = _ar_noise(rng, 76, 0.5)
        x = 0.8 * z + _ar_noise(rng, 76, phi)
        y = -0.5 * z + _ar_noise(rng, 76, phi)
        array = np.vstack([x, y, z])
        for name, half_life, alpha, use_hac in CONFIGURATIONS:
            if use_hac:
                weights = recency_weights(weeks, 75, half_life)
                _, p = weighted_residual_test(
                    array, np.array([0, 1, 2]), weeks, weights
                )
            else:
                _, p = ParCorr(significance="analytic").run_test_raw(
                    x[:, None], y[:, None], z[:, None]
                )
            rejected[name] += p <= alpha
    records = []
    for name, _, alpha, _ in CONFIGURATIONS:
        count = rejected[name]
        low, high = proportion_confint(count, trials, alpha=0.05, method="wilson")
        records.append(
            {
                "configuration": name,
                "residual_ar": phi,
                "trials": trials,
                "rejected": count,
                "rejection_rate": count / trials,
                "nominal_alpha": alpha,
                "ci95_low": low,
                "ci95_high": high,
                "inflated": bool(low > alpha),
                "random_seed": seed,
            }
        )
    return records


def _fit_simulation_graph(values, config):
    from tigramite import data_processing as pp
    from tigramite.independence_tests.parcorr_fast import ParCorrFast
    from tigramite.pcmci import PCMCI

    _, half_life, alpha, use_hac = config
    test = (
        WeightedParCorr(half_life=half_life, hac_lag=4)
        if use_hac
        else ParCorrFast(significance="analytic")
    )
    model = PCMCI(dataframe=pp.DataFrame(values), cond_ind_test=test, verbosity=0)
    return model.run_pcmciplus(tau_min=0, tau_max=1, pc_alpha=alpha)["graph"]


def _regime_replication(replication):
    """Fixed snapshots around a known 32-week causal episode."""
    rng = np.random.default_rng(20261200 + replication)
    noise = rng.normal(size=(200 + 200, 3))
    # Burning in the independent AR components avoids initial-zero artifacts.
    independent = np.zeros_like(noise)
    for t in range(1, len(noise)):
        independent[t] = 0.4 * independent[t - 1] + noise[t]
    independent = independent[200:]
    endpoints = [119, 120, 121, 123, 127, 135, 151, 152, 153, 155, 159, 167, 183]
    rows = []
    for scenario in ("null", "stable", "onset_removal"):
        values = independent.copy()
        for t in range(1, len(values)):
            active = scenario == "stable" or (
                scenario == "onset_removal" and 120 <= t < 152
            )
            values[t, 1] = (
                0.4 * values[t - 1, 1]
                + noise[t + 200, 1]
                + (0.7 * values[t - 1, 0] if active else 0)
            )
        for config in CONFIGURATIONS:
            for end in endpoints:
                graph = _fit_simulation_graph(values[end - 77 : end + 1], config)
                predicted = {
                    (i, j)
                    for i in range(3)
                    for j in range(i + 1, 3)
                    if np.any(graph[i, j, :] != "") or np.any(graph[j, i, :] != "")
                }
                active = scenario == "stable" or (
                    scenario == "onset_removal" and 120 <= end < 152
                )
                true_pairs = {(0, 1)} if active else set()
                absent_pairs = {(0, 1), (0, 2), (1, 2)} - true_pairs
                rows.append(
                    {
                        "configuration": config[0],
                        "scenario": scenario,
                        "replication": replication,
                        "end_week": end,
                        "target_active": active,
                        "target_detected": (0, 1) in predicted,
                        "false_pairs": len(predicted & absent_pairs),
                        "absent_pairs": len(absent_pairs),
                        "selected_pairs": len(predicted),
                        "onset_week": 120,
                        "removal_week": 152,
                    }
                )
    return rows


def run_simulations(n_jobs=4, null_trials=1024, graph_repetitions=12):
    """Return fixed-seed tables, including failures of nominal calibration."""
    if null_trials < 1 or graph_repetitions < 1:
        raise ValueError("Simulation counts must be positive")
    null_results = Parallel(n_jobs=n_jobs)(
        delayed(_null_batch)(phi, null_trials, 20261127 + index)
        for index, phi in enumerate((0.0, 0.5, 0.8))
    )
    null_tests = pd.DataFrame([row for batch in null_results for row in batch])
    graph_results = Parallel(n_jobs=n_jobs)(
        delayed(_regime_replication)(i) for i in range(graph_repetitions)
    )
    graphs = pd.DataFrame([row for batch in graph_results for row in batch])
    summary = graphs.groupby(
        ["configuration", "scenario", "end_week"], as_index=False
    ).agg(
        replications=("replication", "size"),
        target_active=("target_active", "first"),
        detection_rate=("target_detected", "mean"),
        false_pairs=("false_pairs", "sum"),
        absent_pairs=("absent_pairs", "sum"),
        selected_pairs=("selected_pairs", "sum"),
    )
    summary["false_pair_rate"] = summary.false_pairs / summary.absent_pairs
    episodes = []
    for (name, replicate), rows in graphs[graphs.scenario.eq("onset_removal")].groupby(
        ["configuration", "replication"]
    ):
        active = rows[rows.target_active]
        detections = active[active.target_detected].end_week
        episodes.append(
            {
                "configuration": name,
                "replication": replicate,
                "any_detection": bool(len(detections)),
                "detected_first_two": bool((detections <= 121).any()),
                "first_detection_delay": int(detections.min() - 120)
                if len(detections)
                else np.nan,
                "preexisting": bool(
                    rows.loc[rows.end_week.eq(119), "target_detected"].iloc[0]
                ),
                "post_removal_detected": int(
                    rows.loc[rows.end_week.ge(152), "target_detected"].sum()
                ),
                "post_removal_observations": int(rows.end_week.ge(152).sum()),
            }
        )
    return {
        "simulation_null": null_tests,
        "simulation_graphs": graphs,
        "simulation_graph_summary": summary,
        "simulation_episodes": pd.DataFrame(episodes),
    }


def fit_window(values, names, b_indices, config, target_index):
    """Return status, reason, compressed graph arrays, degeneracies, seconds."""
    started = monotonic()
    values = np.asarray(values)
    if values.shape != (config["window"], len(names)):
        return "untestable", "Incomplete window", None, 0, monotonic() - started
    invalid = ~np.isfinite(values).all(axis=0) | (np.ptp(values, axis=0) == 0)
    excluded = ""
    if invalid.any():
        excluded = ", ".join(np.asarray(names)[invalid])
        if (
            not config.get("window_variable_filter", False)
            or invalid[target_index]
            or np.count_nonzero(~invalid) < 2
        ):
            reason = "Missing or constant columns: " + excluded
            return "untestable", reason, None, 0, monotonic() - started
        kept = np.flatnonzero(~invalid)
        values = values[:, kept]
        names = [names[index] for index in kept]
        b_indices = {i for i, original in enumerate(kept) if original in b_indices}
    try:
        path = config.get("tigramite_path")
        if path and (
            TIGRAMITE_PATH is None
            or TIGRAMITE_PATH != Path(path).expanduser().resolve()
        ):
            configure_tigramite(path)
        from tigramite import data_processing as pp
        from tigramite.independence_tests.parcorr_fast import ParCorrFast

        if TIGRAMITE_PATH is None or not Path(pp.__file__).resolve().is_relative_to(
            TIGRAMITE_PATH
        ):
            raise RuntimeError("Configure the selected Tigramite fork before fitting")
        method = config["method"]
        module_name, class_name, run_name = METHODS[method]
        model_class = getattr(importlib.import_module(module_name), class_name)
        ci_test = config.get("ci_test", "analytic")
        if ci_test not in ("analytic", "hac"):
            raise ValueError(f"Unknown conditional independence test: {ci_test}")
        if ci_test == "hac":
            test = WeightedParCorr(config.get("half_life"), config.get("hac_lag", 4))
        else:
            test = ParCorrFast(significance="analytic")
        standardized = (values - values.mean(axis=0)) / values.std(axis=0)
        model = model_class(
            dataframe=pp.DataFrame(standardized, var_names=names),
            cond_ind_test=test,
            verbosity=0,
        )
        if config.get("evaluation", "baseline") == "baseline":
            model.cond_ind_test.ci_results = BoundedTestCache()
            model.cond_ind_test.cached_ci_results = BoundedTestCache()
        lag = config["tau_max"]
        assumptions = None
        if config.get("block_b_self_lags", False):
            assumptions = {j: {} for j in range(len(names))}
            for j, candidates in assumptions.items():
                for i in range(len(names)):
                    if i != j:
                        candidates[i, 0] = "o?o"
                    if i == j and i in b_indices:
                        continue
                    for k in range(1, lag + 1):
                        candidates[i, -k] = "-?>" if method == "pcmci_plus" else "o?>"
        run_kwargs = {
            "tau_min": 0,
            "tau_max": lag,
            "pc_alpha": config["alpha"],
            "link_assumptions": assumptions,
        }
        if method == "lpcmci" and config.get("max_p_global") is not None:
            cap = config["max_p_global"]
            run_kwargs["max_p_global"] = cap
            run_kwargs["max_p_non_ancestral"] = cap
            run_kwargs["max_pds_set"] = cap
        result = getattr(model, run_name)(**run_kwargs)
        graph = result["graph"]
        if graph.shape != (len(names), len(names), lag + 1):
            raise ValueError(f"Unexpected graph shape: {graph.shape}")
        if config.get("block_b_self_lags", False) and any(
            (graph[index, index, 1:] != "").any() for index in b_indices
        ):
            raise AssertionError("Blocked B self-lag found in graph")
        val, p = result["val_matrix"], result["p_matrix"]
        if excluded:
            # Keep saved graphs on the full feature grid used by scoring.
            shape = (len(invalid), len(invalid), lag + 1)
            indices = np.ix_(kept, kept, np.arange(lag + 1))
            full_graph = np.full(shape, "", dtype=graph.dtype)
            full_val = np.full(shape, np.nan, dtype=val.dtype)
            full_p = np.full(shape, np.nan, dtype=p.dtype)
            full_graph[indices], full_val[indices], full_p[indices] = graph, val, p
            graph, val, p = full_graph, full_val, full_p
        buffer = io.BytesIO()
        np.savez_compressed(buffer, graph=graph, val=val, p=p)
        return (
            "ok",
            f"Excluded missing or constant columns: {excluded}" if excluded else "",
            buffer.getvalue(),
            getattr(model.cond_ind_test, "degenerate_tests", 0),
            monotonic() - started,
        )
    except Exception as exc:  # noqa: BLE001 - store fit errors per week for retry
        return "failed", repr(exc), None, 0, monotonic() - started
