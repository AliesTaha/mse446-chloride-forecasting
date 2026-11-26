"""Reload trusted, locally generated estimators and replay every held-out prediction.

Run after reproduce.sh/evaluate creates the models. Joblib uses pickle; a matching
receipt is an integrity check, not a reason to load models from an untrusted party.
The normal scientific verifier remains a non-unpickling check.
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from chloride.data import FEATURES
from chloride.download import sha256_file
from chloride.provenance import code_provenance
from chloride.verify import verify_artifacts


def align_test_features(features, predictions):
    test = features.loc[features.year.between(2023, 2025)]
    joined = predictions.merge(
        test[["station", "date", "target", *FEATURES]],
        on=["station", "date"],
        how="outer",
        validate="one_to_one",
        indicator=True,
        suffixes=("", "_feature"),
    )
    if not joined["_merge"].eq("both").all():
        raise ValueError("Saved-model replay requires identical feature/prediction cohorts")
    if not np.allclose(joined.target, joined.target_feature, rtol=0, atol=1e-12):
        raise ValueError("Saved-model replay target mismatch")
    return joined


def replay_model(model, aligned, name):
    if list(model.feature_names_in_) != FEATURES or model.n_features_in_ != len(FEATURES):
        raise ValueError("Saved estimator feature names/order differ from the documented contract")
    with threadpool_limits(limits=2):
        raw = np.asarray(model.predict(aligned[FEATURES]))
    if raw.shape != (len(aligned),) or not np.isfinite(raw).all():
        raise ValueError("Reloaded estimator produced invalid predictions")
    replayed = np.maximum(0, raw)
    saved = aligned[name].to_numpy()
    if not np.allclose(replayed, saved, rtol=1e-10, atol=1e-12):
        raise ValueError(f"Reloaded {name} predictions differ from saved values")
    return {
        "rows": len(aligned),
        "negative_raw_predictions_clipped": int((raw < 0).sum()),
        "maximum_absolute_difference": float(np.max(np.abs(replayed - saved))),
    }


def main():
    root = Path("results")
    evaluation = json.loads((root / "evaluation.json").read_text())
    verify_artifacts(root, evaluation)  # verifies all model/data hashes before any load
    if evaluation["provenance"]["feature_order"] != FEATURES:
        raise ValueError("Evaluation feature-order receipt differs from current contract")
    records = {}
    for scenario in ["primary", "lag30", "censor_half"]:
        features = pd.read_parquet(root / f"features_{scenario}.parquet")
        pred = pd.read_csv(
            root / f"predictions_{scenario}.csv", dtype={"station": str}, parse_dates=["date"]
        )
        aligned = align_test_features(features, pred)
        for name in ["ridge", "boosting"]:
            path = root / f"{scenario}_{name}.joblib"
            model = joblib.load(path)
            records[f"{scenario}/{name}"] = replay_model(model, aligned, name) | {
                "model_sha256": sha256_file(path)
            }
    receipt = {
        "status": "passed",
        "models": records,
        "relative_tolerance": 1e-10,
        "absolute_tolerance": 1e-12,
        "provenance": {
            **code_provenance(),
            "evaluation_sha256": sha256_file(root / "evaluation.json"),
        },
        "scope": "Six trusted locally generated estimator files reloaded after artifact verification; all holdout rows, feature names/order and zero clipping checked. This tests serialization/prediction consistency, not retraining independence or operational readiness.",
    }
    (root / "saved-model-replay.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
