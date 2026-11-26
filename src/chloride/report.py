"""Produce figures and an evidence-backed PDF report from saved experiment results."""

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

OUT = Path("results")
LABELS = {
    "persistence": "Last observation",
    "seasonal_median": "Station-season median",
    "ridge": "Ridge",
    "boosting": "Gradient boosting",
}


def build():
    result = json.loads((OUT / "evaluation.json").read_text())
    frozen = json.loads((OUT / "frozen-config.json").read_text())
    audit = json.loads((OUT / "data-audit.json").read_text())["primary"]
    primary = result["primary"]
    metrics = primary["metrics"]
    out = OUT / "figures"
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
    ax.set(xlabel="Test MAE (mg/L); lower is better", xlim=(0, 38))
    ax.invert_yaxis()
    fig.tight_layout()
    fig.savefig(out / "mae.png", dpi=180)
    plt.close(fig)
    seasonal = pd.read_csv(OUT / "seasonal-errors.csv")
    fig, ax = plt.subplots(figsize=(8, 4))
    for model, color in [("seasonal_median", "#173D3B"), ("boosting", "#CC743D")]:
        d = seasonal[seasonal.model.eq(model)].set_index("season").loc[["DJF", "MAM", "JJA", "SON"]]
        ax.plot(d.index, d.mae, marker="o", label=LABELS[model], color=color)
    ax.set(ylabel="Test MAE (mg/L)", xlabel="Season")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "seasonal.png", dpi=180)
    plt.close(fig)
    imp = pd.read_csv(OUT / "validation-importance.csv").head(6).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(imp.feature, imp.mae_increase, xerr=imp["std"], color="#173D3B")
    ax.set(xlabel="Validation MAE increase after permutation (mg/L)")
    fig.tight_layout()
    fig.savefig(out / "importance.png", dpi=180)
    plt.close(fig)
    pred = pd.read_csv(OUT / "predictions_primary.csv")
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
    interval = primary["paired_station_intervals"]["seasonal_median"]
    common = result["censor_half_common"]["sensitivity"]["metrics"]["boosting"]["mae"]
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
                f"Validation MAE selected Ridge alpha={frozen['configs']['ridge']['alpha']} and boosting settings {frozen['configs']['boosting']}. Boosting uses 200 iterations, learning rate 0.08, squared-error loss, seed 446, and disabled internal early stopping. Both ML estimators optimize squared-error objectives; tuning is by validation MAE. Negative predictions are clipped to zero. A future study could predeclare absolute-error training, but this project does not retune after inspecting test results.",
                "Code map: download.py verifies official sources and checksums; data.py normalizes schemas and builds past-only predictors; experiment.py separates validation selection from frozen evaluation; report.py builds this report and figures. scripts/reproduce.sh rebuilds the analysis from the committed configuration.",
            ],
        ),
        (
            "Uncertainty and error analysis",
            [
                "The uncertainty procedure resamples entire stations with replacement, preserving paired predictions and within-station temporal dependence. Each replicate recomputes the visit-weighted mean error difference. There are 2,000 replicates with seed 446. Spatial dependence between stations is not modeled, and these are conditional intervals for this fitted comparison rather than uncertainty over all possible model-selection procedures.",
                f"Boosting had lower RMSE ({metrics['boosting']['rmse']:.2f} mg/L) than the station-season median ({metrics['seasonal_median']['rmse']:.2f}), despite higher MAE. Equal-station macro MAE also favored the median ({metrics['seasonal_median']['macro_station_mae']:.2f} versus {metrics['boosting']['macro_station_mae']:.2f}). Different metrics therefore support different priorities.",
                "Winter is the hardest observed season: boosting winter MAE was 103.00 mg/L versus 78.61 for the median. Only 908 test visits occurred in winter, compared with 3,568 in summer. Errors are conditional on observed visits; irregular sampling can miss short-lived peaks. Seasonal comparisons are descriptive, not causal evidence about road salt.",
                "Permutation importance was computed on validation data, with eight shuffles per feature. The recent-history mean and latest value were the largest associations. Correlated lag variables make individual rankings hard to interpret; importance does not identify causes.",
            ],
        ),
        (
            "High-concentration detection and sensitivity",
            [
                "The secondary analysis thresholds regression predictions strictly above 120 mg/L, the CCME long-term freshwater chloride guideline. A single exceedance does not establish prolonged exposure or ecological harm. No separate classifier was trained.",
                f"There were 1,434 test exceedances. Boosting detected 1,174 (recall {metrics['boosting']['recall_above_120']:.1%}) and raised 313 false alarms (precision {metrics['boosting']['precision_above_120']:.1%}). The median detected 976 (recall {metrics['seasonal_median']['recall_above_120']:.1%}) with 146 false alarms (precision {metrics['seasonal_median']['precision_above_120']:.1%}). Boosting found 198 additional exceedances at the cost of 167 additional false alarms; a monitoring decision requires an explicit cost tradeoff.",
                f"With a 30-day delay before measurements become available, boosting MAE was {result['lag30']['metrics']['boosting']['mae']:.2f} mg/L on the same 10,630 test visits. Training labels were also restricted to those available at the start-of-2023 refit cutoff. The primary assumption of immediate availability is therefore material.",
                f"The half-limit substitution scenario included {result['censor_half']['rows']:,} test visits. Boosting MAE was {result['censor_half']['metrics']['boosting']['mae']:.2f}; on the shared uncensored primary visits it was {common:.2f}. This scenario uses half the explicit detection limit, or half a legacy reported bound, for below-limit/trace records. These are hypothetical substituted labels, not recovered concentrations. The main conclusion did not reverse.",
            ],
        ),
        (
            "Limitations, feedback, and conclusions",
            [
                "The TA asked about variability, pooled versus per-station models, omitted physical drivers, and a separate exceedance classifier. Variability is now explicitly sample standard deviation; ML models are pooled; the baseline uses station-specific medians. Rainfall, streamflow, upstream connectivity, and transport physics are not represented. A dedicated classifier and physical covariates remain future work, consistent with the proposal scope.",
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
                "Repository: https://github.com/AliesTaha/mse446-chloride-forecasting (private). Run bash scripts/reproduce.sh from a clone with uv installed. Dependencies are pinned in uv.lock. The committed source manifest verifies file SHA-256 values; a source revision stops reproduction rather than silently changing the dataset.",
                f"Evaluation code commit: {result['provenance']['git_commit']}. Frozen configuration SHA-256: {result['provenance']['frozen_config_sha256']}. The first test run was replayed after correcting delayed training-label availability for lag30; primary settings and results were unchanged. No test-driven parameter search was performed.",
            ],
        ),
    ]
    # Keep prose alongside numeric receipts for audit and editing.
    (OUT / "report-content.json").write_text(json.dumps(sections, indent=2))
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
        if i in (3, 4, 6):
            story.append(PageBreak())
        story.append(Paragraph(heading, styles["Heading1"]))
        for para in paras:
            story.extend([Paragraph(escape(para), styles["BodyText"]), Spacer(1, 8)])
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

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 8)
        canvas.drawString(
            45, 25, "MSE 446 | Reproducible chloride forecasting | Draft for team review"
        )
        canvas.drawRightString(565, 25, str(doc.page))

    SimpleDocTemplate(
        str(OUT / "technical-report.pdf"),
        rightMargin=45,
        leftMargin=45,
        topMargin=42,
        bottomMargin=42,
    ).build(story, onFirstPage=footer, onLaterPages=footer)
    print("Generated technical-report.pdf, report-content.json, and figures")


if __name__ == "__main__":
    build()
