"""Check batching against a direct paired-station sampling calculation."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location(
    "audit_bootstrap_monte_carlo",
    Path(__file__).resolve().parents[1] / "scripts/audit_bootstrap_monte_carlo.py",
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_batched_draws_preserve_unequal_station_weighting():
    grouped = pd.DataFrame({"sum": [30.0, -4.0], "count": [3, 1]})
    draws = np.random.default_rng(446).integers(0, 2, size=(2507, 2))
    # Four ordered draws give ratios 10, 6.5, 6.5, -4.
    values = np.array([[10.0, 6.5], [6.5, -4.0]])[draws[:, 0], draws[:, 1]]
    result = audit.interval(grouped, seed=446, replicates=2507)
    np.testing.assert_array_equal(
        [result["ci95_low"], result["ci95_high"]], np.quantile(values, [0.025, 0.975])
    )
