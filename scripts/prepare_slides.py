"""Build editable-slide content from saved evidence; no model fitting occurs."""

import hashlib
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
RECEIPTS = ROOT / "docs/receipts"


def prepare():
    result = json.loads((OUT / "evaluation.json").read_text())
    audit = json.loads((OUT / "data-audit.json").read_text())["primary"]
    earlier = json.loads((RECEIPTS / "earlier-year-summary.json").read_text())
    physical = json.loads((RECEIPTS / "physical-source-summary.json").read_text())
    weather = json.loads((RECEIPTS / "weather-summary.json").read_text())
    seasonal = pd.read_csv(OUT / "seasonal-errors.csv").set_index(["season", "model"])
    primary = result["primary"]
    m = primary["metrics"]
    b, h = m["boosting"], m["seasonal_median"]
    ci = primary["paired_station_intervals"]["seasonal_median"]
    events = earlier["pooled_event_comparison"]
    pooled = earlier["pooled_descriptive_regression"]
    slides = []

    def add(title, body, source, chart=None, code=None, appendix=False, code_source=None):
        slides.append(
            {
                "title": title,
                "body": body,
                "source": source,
                "chart": chart,
                "code": code,
                "code_source": code_source,
                "appendix": appendix,
            }
        )

    def chart(categories, series, unit="MAE (mg/L)"):
        return {
            "categories": categories,
            "series": [
                {"name": n, "values": [round(float(value), 6) for value in v], "fill": c}
                for n, v, c in series
            ],
            "unit": unit,
        }

    add(
        "Forecasting chloride in Ontario streams",
        "MSE 446 · Group 7\nAli Taha · Arfan Rahman · Harini Karthik\n\nA historical seasonal median is a strong benchmark",
        "Original Group 7 proposal; results/evaluation.json. AI-assisted draft for team review.",
    )
    add(
        "Question and hypothesis",
        "Target: chloride at the next visit to an established station\n\n"
        "Known before sampling: recent history, location and visit date\n\n"
        "Hypothesis: boosting beats the strongest comparator by ≥5% MAE, with a paired 95% interval excluding zero",
        "docs/experiment-plan.md. Predict a new laboratory result, rather than retrieve an existing value. "
        "No new-station generalization or causal claim.",
    )
    add(
        "Official data and quality controls",
        f"{audit['input_chloride_rows']:,} chloride records from Ontario PWQMN, 2010–2025\n\n"
        f"{audit['retained_visits']:,} visits after exclusions and duplicate resolution\n\n"
        f"{audit['eligible_stations']} stations eligible from training history; {primary['stations']} in testing\n\n"
        "Below-limit values are excluded, then examined in sensitivity analysis",
        "results/data-audit.json; src/chloride/data.py normalize_source_frame and clean_records. "
        "https://data.ontario.ca/dataset/provincial-stream-water-quality-monitoring-network . "
        "Contains information licensed under the Open Government Licence – Ontario.",
    )
    add(
        "Temporal evaluation",
        "2010–2020     Train and establish station eligibility\n"
        "2021–2022     Select settings using validation MAE\n"
        "2023–2025     Evaluate frozen models, refit through 2022\n\n"
        f"Same {primary['rows']:,} test visits for all four methods\n"
        "Only earlier station measurements become predictors",
        "src/chloride/data.py build_features; src/chloride/experiment.py select/evaluate. "
        "Earlier test labels may inform later features; fitted models stay fixed. "
        "Main assumption is immediate release; lag30 also restricts fitting labels.",
    )
    add(
        "Features and models",
        "History: three lags, mean, sample standard deviation, elapsed days\n"
        "Location and season: coordinates and cyclic month\n\n"
        "Last reading · Station-season median · Ridge · Gradient boosting\n\n"
        "Pooled ML models; preprocessing fitted only on training data\n"
        "Squared-error training; validation selection by MAE",
        "src/chloride/data.py build_features; experiment.py make_model and median_predict. "
        "Ten predictors, ddof=1. Ridge alpha 0.1. HGB 7 leaves, min leaf 30, l2=0, "
        "200 iterations, lr=.08, seed446, no internal early stopping. "
        "Median uses eligible fitting rows with station median fallback.",
    )
    add(
        "The median has the lowest test MAE",
        f"Boosting MAE is {-100 * primary['boosting_relative_mae_improvement']:.2f}% higher\n"
        "The proposed 5% improvement hypothesis is not supported",
        "results/evaluation.json primary; experiment.py summarize. Identical 2023–2025 cohort.",
        chart(
            ["Last reading", "Season median", "Ridge", "Boosting"],
            [
                (
                    "MAE",
                    [m[k]["mae"] for k in ["persistence", "seasonal_median", "ridge", "boosting"]],
                    "#256460",
                )
            ],
        ),
    )
    add(
        "Uncertainty and the choice of metric",
        f"MAE: median {h['mae']:.2f} vs boosting {b['mae']:.2f} mg/L\n"
        f"RMSE: median {h['rmse']:.2f} vs boosting {b['rmse']:.2f} mg/L\n"
        f"Equal-station MAE: {h['macro_station_mae']:.2f} vs {b['macro_station_mae']:.2f} mg/L\n\n"
        f"Paired difference (median minus boosting): {ci['difference_comparator_minus_boosting']:.2f} mg/L\n"
        f"95% station-bootstrap interval: [{ci['ci95_low']:.2f}, {ci['ci95_high']:.2f}]",
        "results/evaluation.json; experiment.py cluster_interval. 2,000 station replicates, seed446. "
        "Resamples whole stations and preserves pairing. Does not account for between-station spatial "
        "dependence or all model-selection uncertainty.",
    )
    add(
        "More detections, more false alarms",
        f"Boosting finds {b['true_positive'] - h['true_positive']:,} additional readings above 120 mg/L\n"
        f"It also raises {b['false_positive'] - h['false_positive']:,} additional false alarms",
        "results/evaluation.json; experiment.py summarize. Thresholded regression, original test cohort. "
        "https://ccme.ca/en/chemical/28 . A single exceedance does not establish chronic exposure.",
        chart(
            ["Recall", "Precision"],
            [
                (
                    name,
                    [100 * m[key]["recall_above_120"], 100 * m[key]["precision_above_120"]],
                    color,
                )
                for name, key, color in [
                    ("Season median", "seasonal_median", "#256460"),
                    ("Boosting", "boosting", "#CC743D"),
                ]
            ],
            "Percent",
        ),
    )
    add(
        "Earlier-year comparisons are exploratory",
        "2016–2020: the median beats both losses in all five folds\n"
        "Later-selected settings: descriptive stability, not new confirmation",
        "docs/receipts/earlier-year-summary.json; src/chloride/backtest.py. Five expanding folds, "
        "2016–2020; fold-specific eligibility. Absolute-error variant isolates the loss with fixed settings. "
        f"Dedicated classifier: {events['classifier']['true_positive']} detections and "
        f"{events['classifier']['false_positive']} false alarms, versus "
        f"{events['boosting']['true_positive']} and {events['boosting']['false_positive']} for regression. "
        "The next main slide shows the same-cohort tradeoff. No test-set retuning.",
        chart(
            ["Season median", "Squared-error HGB", "Absolute-error HGB"],
            [
                (
                    "Pooled MAE",
                    [
                        pooled[k]["mae"]
                        for k in ["seasonal_median", "boosting", "boosting_absolute"]
                    ],
                    "#256460",
                )
            ],
        ),
    )
    add(
        "A classifier changes the detection tradeoff",
        f"{events['classifier']['visits']:,} earlier-year visits; {events['classifier']['events']:,} exceedances\n"
        "Classifier threshold fixed at 0.5; no threshold selection here",
        "docs/receipts/earlier-year-summary.json pooled_event_comparison; backtest.py. "
        "Regression >120 mg/L, classifier >=0.5. Same cohort; different costs imply different choices.",
        chart(
            ["Season median", "Regression HGB", "Classifier"],
            [
                (
                    label,
                    [events[k][metric] for k in ["seasonal_median", "boosting", "classifier"]],
                    color,
                )
                for label, metric, color in [
                    ("Missed events", "false_negative", "#CC743D"),
                    ("False alarms", "false_positive", "#256460"),
                ]
            ],
            "Count",
        ),
    )
    sensitivity_views = [
        primary,
        result["lag30_common"]["sensitivity"],
        result["censor_half_common"]["sensitivity"],
    ]
    if any(view["rows"] != primary["rows"] for view in sensitivity_views):
        raise ValueError("Sensitivity chart requires the complete shared primary cohort")
    add(
        "Availability and censoring sensitivity",
        f"Same {primary['rows']:,} uncensored test visits in all three comparisons\n"
        "Delay affects history and fitting labels; half-limit values are hypothetical",
        "results/evaluation.json primary, lag30_common and censor_half_common sensitivity views. "
        "data.py prepare/build_features/clean_records; experiment.py evaluate. "
        "Lagged refit cutoff 2022-12-02. Censor sensitivity uses substituted fitting/history values "
        "but measured uncensored targets on this chart. Its full cohort is separately reported.",
        chart(
            ["Primary", "30-day delay", "Half-limit history"],
            [
                (
                    label,
                    [view["metrics"][model]["mae"] for view in sensitivity_views],
                    color,
                )
                for label, model, color in [
                    ("Season median", "seasonal_median", "#256460"),
                    ("Boosting", "boosting", "#CC743D"),
                ]
            ],
        ),
    )
    add(
        "Code: find only available history",
        "Sorted dates at one station; require at least three earlier readings\n\n"
        "bash scripts/reproduce.sh\n"
        "Download → clean → evaluate frozen settings → verify → report → tests",
        "Exact excerpt from src/chloride/data.py build_features. The side selection handles "
        "strict history at zero delay and inclusive availability at positive delay. "
        "Fresh public-download reproduction documented in docs/receipts/clean-network-reproduction.json.",
        code='cutoff = dates - np.timedelta64(availability_days, "D")\n'
        'side = "left" if availability_days == 0 else "right"\n'
        "idx = np.searchsorted(dates, cutoff, side=side) - 1\n"
        "good = idx >= 2",
        code_source={"path": "src/chloride/data.py", "function": "build_features"},
    )
    add(
        "Conclusion and next research steps",
        "Choose the historical median for lower average absolute error\n"
        "Choose event thresholds with explicit sampling and missed-event costs\n\n"
        "Next: validated river matching and complete antecedent weather data\n"
        "Archived values do not prove historical publication timing\n\n"
        "Strong baselines and the right metric matter more than complexity",
        "Primary evaluation and physical-source-summary.json. Physical covariates omitted from primary models; separate retrospective weather pilot in report Appendix E. "
        "Station proximity alone does not establish hydrologic connectivity; missing rainfall is not zero. "
        "No operational readiness or causation claim. Further prospective validation needed.",
    )
    add(
        "AI reflection and actual contributions",
        "GROUP TO COMPLETE BEFORE RECORDING\n\n"
        "Which AI tools were used, and for what work?\n"
        "What did each member review, change, reproduce or explain?\n"
        "Where was the assistance useful or limited?\n\n"
        "All members must appear visibly and participate",
        "Intentionally incomplete group-owned section. Do not submit unchanged. "
        "Speaking assignments are not contribution evidence; do not invent individual work.",
    )
    add(
        "Appendix · Seasonal error and coverage",
        f"Winter: {int(seasonal.loc[('DJF', 'boosting'), 'n']):,} visits; "
        f"summer: {int(seasonal.loc[('JJA', 'boosting'), 'n']):,}\n"
        "Observed-visit errors; irregular sampling may miss short peaks",
        "results/seasonal-errors.csv; experiment.py evaluate. Seasonal association is not causation.",
        chart(
            ["Winter", "Spring", "Summer", "Autumn"],
            [
                (
                    name,
                    [float(seasonal.loc[(s, key), "mae"]) for s in ["DJF", "MAM", "JJA", "SON"]],
                    color,
                )
                for name, key, color in [
                    ("Season median", "seasonal_median", "#256460"),
                    ("Boosting", "boosting", "#CC743D"),
                ]
            ],
        ),
        appendix=True,
    )
    add(
        "Appendix · Physical-source feasibility",
        f"{physical['flow_proximity_only']['within_10_km']} of {physical['eligible_training_stations']} sites have a flow gauge within 10 km\n"
        "Distance does not establish river connectivity or historical coverage\n\n"
        f"Pilot precipitation: {physical['pilot']['nonnull_total_precipitation']} of 365 daily rows in 2019\n"
        "Missing days cannot become zero-rain days\n\n"
        "Inventory audit only; weather pilot is in report Appendix E\n"
        "No streamflow features were fitted",
        "docs/physical-driver-feasibility.md; physical-source-summary.json; "
        "scripts/audit_physical_sources.py. https://api.weather.gc.ca/collections . "
        "Pilot selected by training coverage, not test outcomes. "
        "Separate weather experiment: docs/weather-results.md; docs/receipts/weather-summary.json. "
        "It uses a different fixed pilot and complete prior-day windows; do not conflate the two cohorts.",
        appendix=True,
    )
    add(
        "Appendix · Features and baseline definitions",
        "Fixed settings across feature subsets; earlier-year cohorts\n"
        "Ablations describe this experiment, not causal feature effects",
        "docs/receipts/earlier-year-summary.json; backtest.py. All-history median includes initial "
        "fitting visits without three lags. Original baseline and primary results are retained.",
        chart(
            ["History", "+ month", "+ location", "All features", "All-history median"],
            [
                (
                    "Pooled MAE",
                    [
                        pooled[k]["mae"]
                        for k in [
                            "history_only",
                            "history_month",
                            "history_location",
                            "boosting",
                            "median_all_history",
                        ]
                    ],
                    "#256460",
                )
            ],
        ),
        appendix=True,
    )
    weather_scores = weather["pooled"]["metrics"]
    complete_pct = 100 * weather["weather_complete_rows"] / weather["available_primary_rows"]
    add(
        "Appendix · Weather pilot",
        "Same model and rows; add 7-day precipitation and temperature\n"
        f"{weather['pooled']['visits']} visits at {weather['pooled']['stations']} sites; "
        f"only {complete_pct:.1f}% of matched rows had complete weather\n"
        "Mixed annual changes; no consistent improvement on this subset",
        "docs/receipts/weather-summary.json; docs/weather-extension-protocol.md; "
        "src/chloride/weather_data.py add_weather_windows and src/chloride/weather_experiment.py run_fold. "
        "Purpose: test whether two atmospheric proxies improve the same fixed boosting model on "
        "identical complete-case cohorts. Code: use complete dates d-8 through d-2, fit only earlier "
        "years, and keep the two variants on the same rows. Illustration: pooled MAE on 179 visits "
        "at four sites. Insight: adding weather helps in three years and worsens two; the pooled "
        "difference is +0.166 mg/L, and the seasonal median remains better. Limits: post-inspection "
        "pilot, later-selected settings, sparse completeness and proximity-based matching; this "
        "does not establish that hydrology is irrelevant. No streamflow or transport-physics model.",
        chart(
            ["Season median", "Boosting: history", "Boosting: + weather"],
            [
                (
                    "Pooled MAE",
                    [
                        weather_scores[name]["mae"]
                        for name in ["seasonal_median", "boosting_history", "boosting_weather"]
                    ],
                    "#256460",
                )
            ],
        ),
        appendix=True,
    )
    narration_path = ROOT / "docs/video-script.md"
    narration_parts = re.split(r"^## Slide ", narration_path.read_text(), flags=re.MULTILINE)[1:]
    if len(narration_parts) != 14:
        raise ValueError("Expected narration for all 14 main slides")
    for expected_number, part in enumerate(narration_parts, 1):
        heading, body = part.split("\n", 1)
        if int(heading.split()[0]) != expected_number:
            raise ValueError("Narration slide order is inconsistent")
        slides[expected_number - 1]["narration"] = body.strip()
    inputs = [
        narration_path,
        ROOT / "src/chloride/data.py",
        OUT / "evaluation.json",
        OUT / "data-audit.json",
        OUT / "seasonal-errors.csv",
        RECEIPTS / "earlier-year-summary.json",
        RECEIPTS / "physical-source-summary.json",
        RECEIPTS / "weather-summary.json",
    ]
    payload = {
        "main_slide_count": 14,
        "slides": slides,
        "sources": [
            {"path": str(p.relative_to(ROOT)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in inputs
        ],
    }
    (OUT / "slides-content.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    )
    print(f"Prepared {len(slides)} slides: 14 main + 4 optional appendices")


if __name__ == "__main__":
    prepare()
