"""Produce figures and an evidence-backed PDF report from saved experiment results."""

import hashlib
import json
from html import escape
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from chloride.provenance import code_provenance

LABELS = {
    "persistence": "Last observation",
    "seasonal_median": "Station-season median",
    "ridge": "Ridge",
    "boosting": "Gradient boosting",
}


def exploratory_sections(receipts: Path) -> list[tuple[str, list[str]]]:
    """Narrate committed extension receipts without implying a fresh rerun."""
    earlier = json.loads((receipts / "earlier-year-summary.json").read_text())
    diagnostic = json.loads((receipts / "diagnostics-summary.json").read_text())
    physical = json.loads((receipts / "physical-source-summary.json").read_text())
    coverage = json.loads((receipts / "sampling-coverage.json").read_text())
    annual_coverage = {row["year"]: row for row in coverage["earlier_backtest_cohort"]}
    pooled = earlier["pooled_descriptive_regression"]
    decisions = earlier["pooled_event_comparison"]
    classifier = decisions["classifier"]
    regression = decisions["boosting"]
    baseline = decisions["seasonal_median"]
    folds = earlier["folds"]
    wins = sum(
        f["regression"]["seasonal_median"]["mae"] < f["regression"]["boosting"]["mae"]
        and f["regression"]["seasonal_median"]["mae"] < f["regression"]["boosting_absolute"]["mae"]
        for f in folds
    )
    fold_detail = "; ".join(
        f"{f['forecast_year']}: {f['forecast_rows']:,} visits at {f['forecast_stations']} stations"
        for f in folds
    )
    pilot = physical["pilot"]
    historical = json.loads((receipts / "historical-selection-summary.json").read_text())
    traced = json.loads((receipts / "prediction-source-audit.json").read_text())
    weather = json.loads((receipts / "weather-summary.json").read_text())
    weather_quality = json.loads((receipts / "weather-source-quality.json").read_text())
    absent_temperature = [
        row
        for row in weather_quality["climate_sources"]
        if row["fields"]["temperature"]["missing"] == row["daily_records"]
    ]
    no_window = [
        row for row in weather_quality["climate_sources"] if row["complete_weather_windows"] == 0
    ]
    weather_metrics = weather["pooled"]["metrics"]
    weather_folds = [fold for fold in weather["folds"] if fold["status"] == "evaluated"]
    weather_improved = sum(fold["weather_minus_history_mae"] < 0 for fold in weather_folds)
    weather_worsened = sum(fold["weather_minus_history_mae"] > 0 for fold in weather_folds)
    median_wins = sum(
        fold["metrics"]["seasonal_median"]["mae"]
        < min(fold["metrics"][name]["mae"] for name in ("boosting_history", "boosting_weather"))
        for fold in weather_folds
    )
    historical_scores = historical["pooled_comparison"]
    historical_wins = sum(
        fold["regression"]["seasonal_median"]["mae"] < fold["regression"]["boosting"]["mae"]
        for fold in historical["folds"]
    )
    station_models = json.loads((receipts / "station-model-summary.json").read_text())
    station_metrics = station_models["pooled_descriptive"]["metrics"]
    local_wins = sum(
        fold["metrics"]["ridge_station"]["mae"] < fold["metrics"]["ridge_pooled"]["mae"]
        for fold in station_models["folds"]
    )
    median_local_wins = sum(
        fold["metrics"]["seasonal_median"]["mae"] < fold["metrics"]["ridge_station"]["mae"]
        for fold in station_models["folds"]
    )
    station_groups = station_models["station_year_comparison"]
    gap_coverage = json.loads((receipts / "station-gap-coverage.json").read_text())
    above_gap = next(
        group for group in gap_coverage["pooled"]["groups"] if group["gap_group"] == "above"
    )
    gap_2020 = next(fold for fold in gap_coverage["folds"] if fold["forecast_year"] == 2020)
    above_2020 = next(group for group in gap_2020["groups"] if group["gap_group"] == "above")
    return [
        (
            "Appendix A: exploratory temporal comparisons",
            [
                (
                    "These analyses were specified after the original test outcomes had been inspected. "
                    "They preserve the original frozen result. Settings selected on 2021-2022 validation "
                    "are reused in earlier years, so this is a descriptive stability analysis, not a "
                    "nested historical model-selection simulation or independent confirmation."
                ),
                (
                    f"Expanding fitting windows ending 2015-2019 forecast the following year. Each fold "
                    f"derives its own station eligibility from the fitting history and uses past-only "
                    f"features. The cohorts are {fold_detail}. Stations recur across folds; pooled "
                    f"scores are visit-weighted summaries, not averages of independent trials. "
                    f"Seasonal coverage also changes: 2020 contains "
                    f"{annual_coverage[2020]['season_visits']['JJA']} summer visits and "
                    f"{annual_coverage[2020]['winter_fraction']:.1%} winter visits, versus "
                    f"{annual_coverage[2019]['winter_fraction']:.1%} winter visits in 2019. "
                    f"Annual errors therefore reflect changing observed cohorts as well as model behavior; "
                    f"these counts do not identify the cause of sampling changes."
                ),
                (
                    f"Across {classifier['visits']:,} visits, seasonal-median MAE was "
                    f"{pooled['seasonal_median']['mae']:.2f} mg/L; squared-error boosting "
                    f"{pooled['boosting']['mae']:.2f}; absolute-error boosting "
                    f"{pooled['boosting_absolute']['mae']:.2f}. The median had lower MAE than both "
                    f"boosting variants in {wins} of {len(folds)} folds. Changing the loss improved "
                    f"boosting's pooled MAE but did not establish an advantage over this baseline."
                ),
                (
                    f"Fixed squared-error feature ablations gave MAE "
                    f"{pooled['history_only']['mae']:.2f} for history only, "
                    f"{pooled['history_month']['mae']:.2f} for history plus month, and "
                    f"{pooled['history_location']['mae']:.2f} for history plus location. "
                    f"These are descriptive comparisons with unchanged structural settings. "
                    f"Using every valid fitting visit for the median, including initial visits without "
                    f"three lags, gave MAE {pooled['median_all_history']['mae']:.2f}. The original "
                    f"baseline definition and reported result are retained."
                ),
                (
                    "Reproduce with python -m chloride.backtest after primary data preparation. "
                    "This appendix reads the committed earlier-year and sampling-coverage receipts; the default "
                    "primary reproduction does not silently rerun or reselect exploratory models."
                ),
            ],
        ),
        (
            "Appendix B: classifier and station diagnostics",
            [
                (
                    f"On the same {classifier['visits']:,} earlier-year visits with "
                    f"{classifier['events']:,} events, the dedicated classifier at probability >=0.5 "
                    f"detected {classifier['true_positive']:,} exceedances, missed "
                    f"{classifier['false_negative']:,}, and raised {classifier['false_positive']:,} "
                    f"false alarms. Precision was {classifier['precision']:.1%}; recall "
                    f"{classifier['recall']:.1%}. The threshold was fixed, not selected on these outcomes."
                ),
                (
                    f"Thresholding squared-error regression above 120 mg/L detected "
                    f"{regression['true_positive']:,}, missed {regression['false_negative']:,}, and "
                    f"raised {regression['false_positive']:,} false alarms. Relative to regression, "
                    f"the classifier changed detections by "
                    f"{classifier['true_positive'] - regression['true_positive']:+,} and false alarms "
                    f"by {classifier['false_positive'] - regression['false_positive']:+,}. The median "
                    f"baseline detected {baseline['true_positive']:,} with "
                    f"{baseline['false_positive']:,} false alarms. No method dominates every cost tradeoff."
                ),
                (
                    "These same-cohort comparisons address the TA's classifier suggestion. Comparing "
                    "their raw precision or recall directly with the primary 2023-2025 values would "
                    "confound model choice with the observation period and event prevalence."
                ),
                (
                    f"Separate descriptive diagnostics on the original test set found lower "
                    f"station-level boosting MAE at "
                    f"{diagnostic['stations_boosting_lower_mae_than_median']} stations and lower "
                    f"median-baseline MAE at {diagnostic['stations_median_lower_mae_than_boosting']}, "
                    f"with {diagnostic['stations_tied']} ties. The largest "
                    f"{diagnostic['top_one_percent_visits']} boosting absolute errors accounted for "
                    f"{diagnostic['share_of_boosting_absolute_error_in_top_one_percent']:.2%} of its "
                    f"total absolute error. This concentration is not a justification for deleting "
                    f"extreme outcomes after seeing their errors."
                ),
                (
                    "Station traces are selected by training coverage, not attractive test performance. "
                    "Diagnostics also export error by year, month, season and time since the prior "
                    "reading. Reproduce with python -m chloride.diagnostics. The committed diagnostic "
                    "receipt supplies the figures in this paragraph."
                ),
            ],
        ),
        (
            "Appendix C: physical-driver feasibility",
            [
                (
                    "Official ECCC GeoMet inventories and daily observations were queried separately "
                    "from the prediction experiment. Geographic proximity is an inventory check; it "
                    "does not prove that a flow gauge represents the same connected river reach."
                ),
                (
                    f"The inventory contained {physical['ontario_flow_inventory']:,} Ontario flow "
                    f"stations, including discontinued stations. Of "
                    f"{physical['stations_with_coordinates']} eligible PWQMN sites with coordinates, "
                    f"{physical['flow_proximity_only']['within_10_km']} had a gauge within 10 km. "
                    f"Among {physical['ontario_climate_inventory']:,} climate stations, "
                    f"{physical['climate_daily_span_overlaps_2010_2025']} had daily date spans "
                    f"overlapping some of 2010-2025. Date-span overlap is not continuous coverage."
                ),
                (
                    f"The training-coverage-selected pilot was PWQMN {pilot['pwqmn_station']}. Its "
                    f"nearest inventory flow candidate ({pilot['flow_candidate']}) had "
                    f"{pilot['nonnull_discharge']} non-null daily discharge values in {pilot['year']}. "
                    f"Its nearest overlapping climate candidate ({pilot['climate_candidate']}) "
                    f"had total precipitation on only {pilot['nonnull_total_precipitation']} of "
                    f"{pilot['climate_daily_rows']} daily rows. Missing values must not become dry days."
                ),
                (
                    "A defensible extension needs reviewed river connectivity, drainage-area context, "
                    "quality-flag handling, minimum daily coverage, and antecedent aggregation windows "
                    "ending before the forecast date. Final revised archives do not establish historical "
                    "publication time. This inventory audit fits no models; the separate weather pilot "
                    "in Appendix E evaluates two atmospheric proxies. No streamflow model is claimed."
                ),
                (
                    "Source: https://api.weather.gc.ca/collections and official documentation at "
                    "https://eccc-msc.github.io/open-data/msc-geomet/ogc_api_en/ . Exact query URLs, "
                    "response checksums and retrieval times are recorded in physical-source-summary.json. "
                    "See docs/physical-driver-feasibility.md and scripts/audit_physical_sources.py. "
                    "Pinned response snapshots permit offline replay; fresh live inventories may differ."
                ),
            ],
        ),
        (
            "Appendix D: selection timing and source verification",
            [
                (
                    "A later exploratory audit selects hyperparameters separately before each "
                    "2016-2020 forecast year. For example, the 2016 fold fits candidates through "
                    "2014, validates in 2015, then refits the selected settings through 2015. "
                    "Inner and outer eligibility are derived from their respective fitting histories. "
                    "The original grid contributes 70 inner candidate fits across five folds."
                ),
                (
                    f"On the same {historical['forecast_rows']:,} visits, earlier-only selection "
                    f"gave boosting MAE {historical_scores['boosting']['historical_selection']['mae']:.2f} mg/L "
                    f"versus {historical_scores['boosting']['later_selected_fixed_settings']['mae']:.2f} "
                    f"with later-selected fixed settings. The median's MAE was "
                    f"{historical_scores['seasonal_median']['historical_selection']['mae']:.2f}; it remained "
                    f"lower in {historical_wins} of {len(historical['folds'])} years. Selection timing "
                    f"matters, but this comparison does not overturn the baseline advantage."
                ),
                (
                    "This fixes the parameter-selection timing within each fold. The data, features "
                    "and candidate grid were designed with later knowledge, and all outcomes were "
                    "already inspected. It is still retrospective exploration, not untouched "
                    "confirmation. The original 2023-2025 hypothesis and result are unchanged."
                ),
                (
                    f"Separately, an independent CSV reader reconciled all {traced['targets_reconciled']:,} "
                    f"primary test targets with raw source records and reconstructed history for "
                    f"the {traced['extreme_cases_traced']} largest boosting errors. Those visits contain "
                    f"{traced['largest_twelve_share_of_absolute_error']:.2%} of absolute loss and "
                    f"{traced['largest_twelve_share_of_squared_error']:.2%} of squared loss. No parsing "
                    f"discrepancy was found; laboratory accuracy remains unverified. No rows were removed."
                ),
                (
                    "Reproduce after the primary and exploratory pipelines with "
                    "bash scripts/reproduce_historical_selection.sh. The raw-record audit is "
                    "scripts/audit_prediction_sources.py. This page reads their committed receipts; "
                    "report generation does not refit models or rerun the audit."
                ),
            ],
        ),
        (
            "Appendix E: exploratory weather-feature pilot",
            [
                "This later extension asks whether nearby precipitation and temperature summaries help the same boosting model. It forecasts 2016-2020 with expanding fitting histories. Fixed settings selected on later validation years make this retrospective exploration, not independent confirmation. All three methods use identical weather-complete fitting and forecast rows.",
                f"Training-coverage ranking selected {weather['selected_pwqmn_stations']} water-quality sites; {weather['within_distance_stations']} had qualifying weather stations within 25 km. Only {weather['weather_complete_rows']} of {weather['available_primary_rows']:,} matched rows ({weather['weather_complete_rows'] / weather['available_primary_rows']:.1%}) had complete windows. The evaluated subset contains {weather['pooled']['visits']} forecasts at {weather['pooled']['stations']} sites. No site was replaced because of poor coverage. {len(absent_temperature)} weather series had no mean-temperature values; {len(no_window)} series supplied no complete windows for their {sum(row['matched_visits'] for row in no_window):,} matched visits. Source-quality counts are recorded separately.",
                "Two extra predictors summarize seven dates, d-8 through d-2: total precipitation in mm and mean temperature in degrees Celsius. All seven dates need finite, unflagged values; missing weather is never zero-filled. Leaving a date unused accommodates climatological-day timing but does not prove historical publication availability. The nearest weather station is a geographic proxy, not a catchment measurement.",
                f"Pooled MAE was {weather_metrics['seasonal_median']['mae']:.2f} mg/L for the median, {weather_metrics['boosting_history']['mae']:.2f} for original-feature boosting and {weather_metrics['boosting_weather']['mae']:.2f} with weather. Weather helped in {weather_improved} years and hurt in {weather_worsened}; the median had lower MAE in {median_wins} of {len(weather_folds)} folds. The 2020 fold has only {weather_folds[-1]['forecast_rows']} visits. This supplies no consistent gain for these proxies and settings, not evidence that physical drivers are unimportant.",
                "Severe complete-case selection, four represented sites, revised archives and fixed model settings limit generalization. These subset scores must not be compared with full-cohort scores as if only the predictors changed. Reproduce with bash scripts/reproduce_weather.sh; see docs/weather-results.md and the pinned ECCC response receipts. Definitions: https://climate.weather.gc.ca/glossary_e.html .",
            ],
        ),
        (
            "Appendix F: station-specific versus pooled Ridge",
            [
                "This retrospective extension addresses whether separate station models help relative to pooling. Both Ridge variants use the same eight history/calendar features, without coordinates. Each fits its own imputer and standard scaler. Alpha remains fixed at 0.1, selected in the original later validation period; no additional search is conducted.",
                f"Five expanding 2016-2020 forecast folds require at least 24 feature-eligible fitting rows per station. That extra gate removes {sum(fold['forecast_rows_before_gate'] for fold in station_models['folds']) - station_models['pooled_descriptive']['rows']} visits from the earlier-year cohort. All methods use the same eligible station histories and forecast rows; each local estimator is fitted only to its own station's history. There are {station_models['pooled_descriptive']['rows']:,} forecasts at {station_models['pooled_descriptive']['stations']} stations. Earlier forecast observations may become later history, but models are not refitted during a forecast year.",
                f"Pooled descriptive MAE is {station_metrics['ridge_pooled']['mae']:.2f} mg/L for pooled Ridge, versus local Ridge {station_metrics['ridge_station']['mae']:.2f} and the median {station_metrics['seasonal_median']['mae']:.2f}. Local Ridge improves on pooled Ridge in {local_wins} of five years; the median beats local Ridge in {median_local_wins}. Local Ridge RMSE is {station_metrics['ridge_station']['rmse']:.2f}, versus {station_metrics['ridge_pooled']['rmse']:.2f} pooled and {station_metrics['seasonal_median']['rmse']:.2f} for the median. The MAE gain therefore does not imply improvement on every metric.",
                f"Local Ridge has lower MAE in {station_groups['local_lower_mae']:,} of {station_groups['groups']:,} station/year groups and higher MAE in {station_groups['local_higher_mae']}. These overlapping groups are not independent significance trials. Local/global scaling and effective regularization per observation differ. The comparison supports considering station-specific predictive structure, but does not identify a causal pooling effect or model contaminant-transport physics.",
                f"A post-inspection diagnostic finds {above_gap['rows']} forecasts ({above_gap['rows'] / gap_coverage['pooled']['rows']:.1%}) with elapsed days above their station's fitting maximum. These contribute {above_gap['metrics']['ridge_station']['squared_error_share']:.1%} of local Ridge squared error; {above_2020['rows']} occur in 2020. Every forecast is retained. The pattern varies by year and does not identify a causal gap effect: stations and targets differ across groups. See station-gap-coverage.json for all groups and reconciled error totals.",
                "The extra fitting-history gate and omitted coordinates also prevent treating a difference from the older full-cohort Ridge table as a pure pooling effect. Results remain exploratory after outcome inspection. Reproduce with bash scripts/reproduce_station_models.sh; see docs/station-model-results.md and station-model-summary.json. The verifier reconstructs shared cohorts, features, baselines and metrics, but does not independently refit Ridge.",
            ],
        ),
    ]


def build(root: Path = Path("results"), receipts: Path = Path("docs/receipts")):
    """Render current primary results and explicitly identified extension receipts."""
    result = json.loads((root / "evaluation.json").read_text())
    frozen = json.loads((root / "frozen-config.json").read_text())
    audit = json.loads((root / "data-audit.json").read_text())["primary"]
    spatial = json.loads((receipts / "spatial-uncertainty.json").read_text())
    crossing = sum(row["ci95_low"] <= 0 <= row["ci95_high"] for row in spatial["partitions"])
    primary = result["primary"]
    metrics = primary["metrics"]
    out = root / "figures"
    out.mkdir(exist_ok=True)
    plt.rcParams.update(
        {
            "font.size": 11,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "axes.titleweight": "bold",
        }
    )
    names = list(LABELS)
    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.barh(
        [LABELS[n] for n in names],
        [metrics[n]["mae"] for n in names],
        color=["#829A97", "#173D3B", "#829A97", "#CC743D"],
    )
    ax.bar_label(bars, fmt="%.2f", padding=5)
    ax.set(
        xlabel="Test MAE (mg/L); lower is better",
        xlim=(0, max(metrics[n]["mae"] for n in names) * 1.2),
    )
    ax.invert_yaxis()
    fig.tight_layout()
    fig.savefig(out / "mae.png", dpi=180)
    plt.close(fig)
    seasonal = pd.read_csv(root / "seasonal-errors.csv")
    fig, ax = plt.subplots(figsize=(8, 4))
    for model, color in [("seasonal_median", "#173D3B"), ("boosting", "#CC743D")]:
        d = seasonal[seasonal.model.eq(model)].set_index("season").loc[["DJF", "MAM", "JJA", "SON"]]
        ax.plot(d.index, d.mae, marker="o", label=LABELS[model], color=color)
    ax.set(ylabel="Test MAE (mg/L)", xlabel="Season")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "seasonal.png", dpi=180)
    plt.close(fig)
    imp = pd.read_csv(root / "validation-importance.csv").head(6).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(imp.feature, imp.mae_increase, xerr=imp["std"], color="#173D3B")
    ax.set(xlabel="Validation MAE increase after permutation (mg/L)")
    fig.tight_layout()
    fig.savefig(out / "importance.png", dpi=180)
    plt.close(fig)
    pred = pd.read_csv(root / "predictions_primary.csv")
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.scatter(pred.target, pred.boosting, s=5, alpha=0.15, color="#173D3B", rasterized=True)
    maximum = max(pred.target.max(), pred.boosting.max())
    ax.plot([0, maximum], [0, maximum], color="#CC743D", linestyle="--")
    ax.set(
        xlabel="Observed chloride (mg/L)",
        ylabel="Boosting prediction (mg/L)",
        xscale="symlog",
        yscale="symlog",
        title="All test visits; symmetric-log axes",
    )
    fig.tight_layout()
    fig.savefig(out / "predictions.png", dpi=180)
    plt.close(fig)
    earlier = json.loads((receipts / "earlier-year-summary.json").read_text())
    fig, ax = plt.subplots(figsize=(8, 4))
    for model, label, color in [
        ("seasonal_median", "Station-season median", "#173D3B"),
        ("boosting", "Squared-error boosting", "#CC743D"),
        ("boosting_absolute", "Absolute-error boosting", "#829A97"),
    ]:
        ax.plot(
            [f["forecast_year"] for f in earlier["folds"]],
            [f["regression"][model]["mae"] for f in earlier["folds"]],
            label=label,
            color=color,
            marker="o",
        )
    ax.set(
        xlabel="Forecast year (exploratory)",
        ylabel="MAE (mg/L)",
        xticks=[f["forecast_year"] for f in earlier["folds"]],
    )
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "earlier-years.png", dpi=180)
    plt.close(fig)
    weather = json.loads((receipts / "weather-summary.json").read_text())
    weather_folds = [fold for fold in weather["folds"] if fold["status"] == "evaluated"]
    fig, ax = plt.subplots(figsize=(8, 4))
    for name, label, color in [
        ("seasonal_median", "Station-season median", "#173D3B"),
        ("boosting_history", "Original-feature boosting", "#829A97"),
        ("boosting_weather", "Boosting with weather", "#CC743D"),
    ]:
        ax.plot(
            [fold["forecast_year"] for fold in weather_folds],
            [fold["metrics"][name]["mae"] for fold in weather_folds],
            marker="o",
            label=label,
            color=color,
        )
    ax.set(
        ylabel="MAE (mg/L)",
        xlabel="Forecast year; weather-complete pilot only",
        xticks=[fold["forecast_year"] for fold in weather_folds],
        xticklabels=[
            f"{fold['forecast_year']}\nn={fold['forecast_rows']}" for fold in weather_folds
        ],
    )
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "weather.png", dpi=180)
    plt.close(fig)
    decisions = earlier["pooled_event_comparison"]
    event_models = ["seasonal_median", "boosting", "classifier"]
    fig, ax = plt.subplots(figsize=(8, 4))
    positions = range(len(event_models))
    ax.barh(
        [p - 0.18 for p in positions],
        [decisions[m]["false_negative"] for m in event_models],
        height=0.34,
        label="Missed exceedances",
        color="#CC743D",
    )
    ax.barh(
        [p + 0.18 for p in positions],
        [decisions[m]["false_positive"] for m in event_models],
        height=0.34,
        label="False alarms",
        color="#173D3B",
    )
    ax.set(
        yticks=list(positions),
        yticklabels=["Seasonal median", "Squared-error regression", "Dedicated classifier"],
        xlabel="Count on identical 2016-2020 visits (exploratory)",
    )
    ax.invert_yaxis()
    ax.legend(fontsize=9, loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "event-tradeoff.png", dpi=180)
    plt.close(fig)
    historical = json.loads((receipts / "historical-selection-summary.json").read_text())
    fig, ax = plt.subplots(figsize=(8, 4))
    years = [fold["forecast_year"] for fold in historical["folds"]]
    for values, label, color in [
        (
            [fold["regression"]["seasonal_median"]["mae"] for fold in historical["folds"]],
            "Station-season median",
            "#173D3B",
        ),
        (
            [
                fold["comparison"]["boosting"]["later_selected_fixed_settings"]["mae"]
                for fold in historical["folds"]
            ],
            "Boosting: later-selected settings",
            "#829A97",
        ),
        (
            [fold["regression"]["boosting"]["mae"] for fold in historical["folds"]],
            "Boosting: earlier-only selection",
            "#CC743D",
        ),
    ]:
        ax.plot(years, values, label=label, color=color, marker="o")
    ax.set(
        xlabel="Forecast year (retrospective exploration)",
        ylabel="MAE (mg/L)",
        xticks=years,
        ylim=(0, None),
    )
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(out / "historical-selection.png", dpi=180)
    plt.close(fig)
    interval = primary["paired_station_intervals"]["seasonal_median"]
    common = result["censor_half_common"]["sensitivity"]["metrics"]["boosting"]["mae"]
    boost = metrics["boosting"]
    median = metrics["seasonal_median"]
    seasonal_index = seasonal.set_index(["season", "model"])
    winter_boost = seasonal_index.loc[("DJF", "boosting")]
    winter_median = seasonal_index.loc[("DJF", "seasonal_median")]
    summer_boost = seasonal_index.loc[("JJA", "boosting")]
    sections = [
        (
            "Question and main finding",
            [
                "Can recent measurements, location, and season predict chloride at the next monitoring visit? The predeclared hypothesis required gradient boosting to reduce test mean absolute error (MAE) by at least 5% relative to the strongest historical or linear comparator, with a paired station-bootstrap confidence interval excluding zero.",
                f"The hypothesis was not supported. On {primary['rows']:,} test visits at {primary['stations']} stations, the station-season median achieved MAE {metrics['seasonal_median']['mae']:.2f} mg/L, versus {metrics['boosting']['mae']:.2f} for boosting. Boosting MAE was {100 * (-primary['boosting_relative_mae_improvement']):.2f}% higher. The paired difference (median minus boosting) was {interval['difference_comparator_minus_boosting']:.2f} mg/L, with 95% interval [{interval['ci95_low']:.2f}, {interval['ci95_high']:.2f}].",
                "A historical query supplies previous values, but cannot supply a future laboratory result. These models estimate the next concentration conditional on the visit date. This retrospective study does not establish operational readiness or ecological causation.",
            ],
        ),
        (
            "Data and quality controls",
            [
                f"Official Ontario PWQMN files for 2010-2025 supplied {audit['input_chloride_rows']:,} chloride records. The primary pipeline excluded {audit['excluded_rows']} records and resolved same-station, same-day duplicates, retaining {audit['retained_visits']:,} visits across {audit['retained_stations']} stations. Eligibility required at least 24 valid training-period readings; {audit['eligible_stations']} stations qualified, of which {primary['stations']} contributed test forecasts.",
                "Legacy CLIDUR and modern Chloride records were normalized to mg/L. The March 2021 schema change required separate adapters. Blank quality remarks and repeat-verified RRV were accepted; approximate, unreliable, and unknown quality codes were excluded. Below-limit and trace measurements were excluded from the primary analysis, never silently replaced with zero.",
                "Duplicate resolution preferred uncensored observations and verified repeats, then took the median of equally ranked observations. All measurements on a date were treated as one visit. One ambiguous station coordinate entry was left missing; imputation was fit on training data only. Current coordinate metadata cannot rule out historical relocation. Full input checksums, exclusion counts, and station/year coverage are exported.",
            ],
        ),
        (
            "Forecast design and implementation",
            [
                f"Train: 2010-2020 ({frozen['train_rows']:,} eligible forecast rows). Validation: 2021-2022 ({frozen['validation_rows']:,} rows). After validation selection, models were refit through 2022 and evaluated on 2023-2025. Every model within a scenario predicts identical rows. Station eligibility is based only on the original training period.",
                "Ten shared predictors were used for the ML models: three previous valid chloride values, their mean, sample standard deviation (ddof=1), elapsed days since the latest available measurement, latitude, longitude, and sine/cosine month encodings. A single pooled model was fit across stations. Station ID is not an ML feature; the historical median baseline is explicitly station-specific.",
                "The feature builder uses sorted station dates and searchsorted to find strictly earlier observations. Previous test-period measurements can become features for later predictions, but models remain fixed. Current-visit chemistry and future observations are unavailable. Unit tests poison future targets to verify this separation.",
                "The two baselines are last observation and a station-season median with station-median fallback. Medians are computed from eligible fitting rows, so the initial visits that lack three lags are not included in those baseline estimates. Ridge uses median imputation and standardization fitted only on training data. Boosting uses training-only median imputation and no scaling.",
                f"Validation MAE selected Ridge alpha={frozen['configs']['ridge']['alpha']} and boosting settings {frozen['configs']['boosting']}. Boosting uses 200 iterations, learning rate 0.08, squared-error loss, seed 446, and disabled internal early stopping. Both ML estimators optimize squared-error objectives; tuning is by validation MAE. Negative predictions are clipped to zero. The original frozen comparison is retained. Absolute-error training is examined separately in the exploratory appendix; it does not replace the primary result.",
                "Code map: download.py verifies official sources and checksums; data.py normalizes schemas and builds past-only predictors; experiment.py separates validation selection from frozen evaluation; report.py builds this report and figures. scripts/reproduce.sh rebuilds the analysis from the committed configuration.",
            ],
        ),
        (
            "Uncertainty and error analysis",
            [
                "The primary bootstrap resamples whole stations, preserving paired observations within stations, and recomputes visit-weighted error differences (2,000 draws; seed 446). Its intervals condition on the fitted models; they do not capture between-station dependence or uncertainty across model-selection procedures.",
                f"Exploratory geographic resampling used 1- and 2-degree cells with shifted boundaries: {crossing} of {len(spatial['partitions'])} intervals included zero. The MAE difference is unchanged, but interval evidence depends on grouping. Angular cells are not hydrological regions or estimated dependence ranges. All partitions appear in docs/experiment-plan.md; the primary interval is retained.",
                f"Boosting had lower RMSE ({metrics['boosting']['rmse']:.2f} mg/L) than the station-season median ({metrics['seasonal_median']['rmse']:.2f}), despite higher MAE. Equal-station macro MAE also favored the median ({metrics['seasonal_median']['macro_station_mae']:.2f} versus {metrics['boosting']['macro_station_mae']:.2f}). Different metrics therefore support different priorities.",
                f"Winter boosting MAE was {winter_boost['mae']:.2f} mg/L versus {winter_median['mae']:.2f} for the median. There were {int(winter_boost['n']):,} test visits in winter, compared with {int(summer_boost['n']):,} in summer. Errors are conditional on observed visits; irregular sampling can miss short-lived peaks. Seasonal comparisons are descriptive, not causal evidence about road salt.",
                "Permutation importance was computed on validation data, with eight shuffles per feature. The recent-history mean and latest value were the largest associations. Correlated lag variables make individual rankings hard to interpret; importance does not identify causes.",
            ],
        ),
        (
            "High-concentration detection and sensitivity",
            [
                "The secondary analysis thresholds regression predictions strictly above 120 mg/L, the CCME long-term freshwater chloride guideline. A single exceedance does not establish prolonged exposure or ecological harm. The original test comparison uses regression only; a dedicated classifier is evaluated separately on earlier years in the exploratory appendix.",
                f"There were {boost['actual_exceedances']:,} test exceedances. Boosting detected {boost['true_positive']:,} (recall {boost['recall_above_120']:.1%}) and raised {boost['false_positive']:,} false alarms (precision {boost['precision_above_120']:.1%}). The median detected {median['true_positive']:,} (recall {median['recall_above_120']:.1%}) with {median['false_positive']:,} false alarms (precision {median['precision_above_120']:.1%}). The difference is {boost['true_positive'] - median['true_positive']:+,} detections and {boost['false_positive'] - median['false_positive']:+,} false alarms for boosting; a monitoring decision requires an explicit cost tradeoff.",
                f"With a 30-day delay before measurements become available, boosting MAE was {result['lag30']['metrics']['boosting']['mae']:.2f} mg/L on {result['lag30']['rows']:,} test visits. Training labels were also restricted to those available at the start-of-2023 refit cutoff. The primary assumption of immediate availability is therefore material.",
                f"The half-limit substitution scenario included {result['censor_half']['rows']:,} test visits. Boosting MAE was {result['censor_half']['metrics']['boosting']['mae']:.2f}; on the shared uncensored primary visits it was {common:.2f}. This scenario uses half the explicit detection limit, or half a legacy reported bound, for below-limit/trace records. These are hypothetical substituted labels, not recovered concentrations. The main conclusion did not reverse.",
            ],
        ),
        (
            "Limitations, feedback, and conclusions",
            [
                "The TA asked about variability, pooled versus per-station models, omitted physical drivers, and a separate exceedance classifier. Variability is now explicitly sample standard deviation; ML models are pooled; the baseline uses station-specific medians. The primary models omit physical drivers. Exploratory appendices address a dedicated classifier, source feasibility and a restricted precipitation/temperature pilot. Streamflow, upstream connectivity and transport physics remain unmodeled; the weather pilot does not establish a general improvement.",
                "Other limitations include missing laboratory-release timestamps, possible changes in methods or station location, quality-based exclusion, sparse winter observations, and restriction to established stations. The study cannot estimate performance at previously unmonitored sites. Public availability does not by itself settle course dataset-policy eligibility; the group should retain any instructor clarification.",
                "For minimizing average absolute concentration error in this cohort, the station-season median is the strongest tested choice. Boosting offers a different tradeoff: smaller squared-error loss and higher exceedance recall, with more false alarms. The main lesson is to compare against domain-relevant historical baselines and align the metric with the monitoring decision.",
                "This document and its code were prepared with AI assistance. The group must review the work, supply its truthful contribution breakdown and complete AI-use disclosure/reflection, and record the required video with every member visible. No individual student contributions are asserted here.",
            ],
        ),
        (
            "Sources and reproducibility",
            [
                "Government of Ontario, Provincial (Stream) Water Quality Monitoring Network: https://data.ontario.ca/dataset/provincial-stream-water-quality-monitoring-network . Source resources include the four 2010-2025 files, station coordinates, parameter lookup, and remark/value-qualifier dictionary. Attribution: Contains information licensed under the Open Government Licence - Ontario.",
                "Canadian Council of Ministers of the Environment, Chloride guidelines: https://ccme.ca/en/chemical/28 . Long-term freshwater concentration: 120 mg/L; accessed November 26, 2026.",
                "Related work: Zhang et al. (2021), doi:10.1016/j.envpol.2021.118116, predicts Grand River chloride using sensor and hydrological inputs and identifies PWQMN data. Elsayed et al. (2025), doi:10.3389/fenvs.2025.1543852, models chloride in a nine-site Ontario agricultural study with physical and field covariates. Our contribution is a reproducible, past-measurement baseline comparison under a chronological holdout, not the first use of ML for Ontario chloride. Their reported scores are not comparable benchmarks for our different targets, inputs and evaluation cohort. Prior use also means official downloading alone cannot establish course dataset eligibility.",
                "Repository: https://github.com/AliesTaha/mse446-chloride-forecasting (private). Run bash scripts/reproduce_all.sh from a clone with uv installed. Dependencies are pinned in uv.lock. The committed source manifest verifies file SHA-256 values; a source revision stops reproduction rather than silently changing the dataset.",
                f"Source revision: {result['provenance']['git_commit'] or 'unavailable'} (provenance: {result['provenance'].get('revision_source', 'historical Git receipt')}). Frozen configuration SHA-256: {result['provenance']['frozen_config_sha256']}. Source hashes record the actual code run; an archive marker alone does not prove files were unmodified. The delayed-label correction preserved the original primary result and settings. No test-driven parameter search was performed.",
            ],
        ),
    ]
    sections.extend(exploratory_sections(receipts))
    source_paths = [
        root / name
        for name in [
            "evaluation.json",
            "frozen-config.json",
            "data-audit.json",
            "seasonal-errors.csv",
            "validation-importance.csv",
            "predictions_primary.csv",
        ]
    ] + [
        receipts / name
        for name in [
            "earlier-year-summary.json",
            "diagnostics-summary.json",
            "physical-source-summary.json",
            "historical-selection-summary.json",
            "sampling-coverage.json",
            "spatial-uncertainty.json",
            "weather-summary.json",
            "weather-source-quality.json",
            "prediction-source-audit.json",
            "station-model-summary.json",
            "station-gap-coverage.json",
        ]
    ]
    source_manifest = {
        "primary": "current generated results",
        "extensions": "committed exploratory receipts, not rerun by report generation",
        "inputs": [
            {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in source_paths
        ],
    }
    # Keep prose alongside numeric receipts for audit and editing.
    (root / "report-content.json").write_text(json.dumps(sections, indent=2))
    styles = getSampleStyleSheet()
    styles["BodyText"].fontSize = 10
    styles["BodyText"].leading = 15
    styles["Heading1"].textColor = colors.HexColor("#173D3B")
    story = [
        Paragraph("Forecasting chloride in Ontario streams", styles["Title"]),
        Paragraph("MSE 446 - Group 7 | Technical report | November 26, 2026", styles["BodyText"]),
        Spacer(1, 18),
    ]
    for i, (heading, paras) in enumerate(sections):
        if i in (3, 4, 6, 7, 8, 9, 10, 11, 12):
            story.append(PageBreak())
        story.append(Paragraph(heading, styles["Heading1"]))
        for para in paras:
            story.extend([Paragraph(escape(para), styles["BodyText"]), Spacer(1, 8)])
        if i == 12:
            station_models = json.loads((receipts / "station-model-summary.json").read_text())
            rows = [["Year", "Visits", "Median MAE", "Pooled Ridge", "Local Ridge"]]
            for fold in station_models["folds"]:
                rows.append(
                    [str(fold["forecast_year"]), f"{fold['forecast_rows']:,}"]
                    + [
                        f"{fold['metrics'][name]['mae']:.2f}"
                        for name in ["seasonal_median", "ridge_pooled", "ridge_station"]
                    ]
                )
            table = Table(rows, colWidths=[55, 70, 120, 120, 120])
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173D3B")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                        ("TOPPADDING", (0, 0), (-1, -1), 7),
                        ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.lightgrey),
                    ]
                )
            )
            story.extend(
                [
                    table,
                    Spacer(1, 8),
                    Paragraph(
                        "All three error columns show MAE (mg/L); visits are matched within each year.",
                        styles["BodyText"],
                    ),
                ]
            )
        if i == 0:
            rows = [["Model", "MAE", "RMSE", "Macro MAE"]] + [
                [LABELS[n]] + [f"{metrics[n][k]:.2f}" for k in ["mae", "rmse", "macro_station_mae"]]
                for n in names
            ]
            table = Table(rows, colWidths=[210, 85, 85, 85])
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173D3B")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                        ("TOPPADDING", (0, 0), (-1, -1), 9),
                        ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.lightgrey),
                    ]
                )
            )
            story.extend(
                [
                    table,
                    Spacer(1, 12),
                    Image(str(out / "mae.png"), width=5.4 * inch, height=2.7 * inch),
                    PageBreak(),
                ]
            )
        if i == 3:
            story.extend(
                [
                    Image(str(out / "seasonal.png"), width=5.4 * inch, height=2.7 * inch),
                    Image(str(out / "importance.png"), width=5.4 * inch, height=2.7 * inch),
                ]
            )
        if i == 6:
            story.append(Image(str(out / "predictions.png"), width=5.4 * inch, height=4.5 * inch))
        if i == 11:
            story.append(Image(str(out / "weather.png"), width=5.4 * inch, height=2.7 * inch))
        if i == 10:
            story.append(
                Image(str(out / "historical-selection.png"), width=5.4 * inch, height=2.7 * inch)
            )
        if i in (7, 8):
            name = "earlier-years.png" if i == 7 else "event-tradeoff.png"
            story.append(Image(str(out / name), width=5.4 * inch, height=2.7 * inch))

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 8)
        canvas.drawString(
            45, 25, "MSE 446 | Reproducible chloride forecasting | Draft for team review"
        )
        canvas.drawRightString(565, 25, str(doc.page))

    SimpleDocTemplate(
        str(root / "technical-report.pdf"),
        rightMargin=45,
        leftMargin=45,
        topMargin=42,
        bottomMargin=42,
        title="Forecasting chloride in Ontario streams",
        author="MSE 446 Group 7 - AI-assisted draft for team review",
    ).build(story, onFirstPage=footer, onLaterPages=footer)
    artifacts = [root / "technical-report.pdf", root / "report-content.json"] + [
        out / f"{name}.png"
        for name in [
            "mae",
            "seasonal",
            "importance",
            "predictions",
            "earlier-years",
            "weather",
            "event-tradeoff",
            "historical-selection",
        ]
    ]
    source_manifest.update(
        status="built successfully; layout review is separate",
        builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        builder_provenance=code_provenance(),
        output_sha256={
            str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in artifacts
        },
    )
    (root / "report-sources.json").write_text(json.dumps(source_manifest, indent=2) + "\n")
    print("Generated technical-report.pdf, report-content.json, and figures")


if __name__ == "__main__":
    build()
