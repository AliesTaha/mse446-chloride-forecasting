"""Describe weather missingness without changing the fixed pilot or fitted models."""

import gzip
import json
from collections import Counter
from pathlib import Path

from chloride.download import sha256_file
from chloride.provenance import code_provenance
from chloride.verify import compare_values
from chloride.weather_data import decode_daily
from chloride.weather_experiment import replay_inputs


def audit():
    # Replays and validates pinned inputs using the same documented acceptance
    # rules as the experiment. This is a diagnostic, not an independent parser.
    cohort, acquisition = replay_inputs()
    rows = []
    for source in acquisition["sources"]:
        content = gzip.decompress(
            (Path("docs/source-snapshots/weather") / source["file"]).read_bytes()
        )
        raw = json.loads(content)["features"]
        daily = decode_daily(content, source["climate_id"])
        fields = {}
        for raw_name, column in [
            ("TOTAL_PRECIPITATION", "precipitation"),
            ("MEAN_TEMPERATURE", "temperature"),
        ]:
            missing = sum(feature["properties"].get(raw_name) is None for feature in raw)
            flagged = Counter(
                str(feature["properties"][raw_name + "_FLAG"])
                for feature in raw
                if feature["properties"].get(raw_name) is not None
                and feature["properties"].get(raw_name + "_FLAG") not in (None, "")
            )
            accepted = int(daily[column].notna().sum())
            fields[column] = {
                "missing": missing,
                "flagged_nonmissing": dict(sorted(flagged.items())),
                "accepted": accepted,
                "invalid_unflagged": len(raw) - missing - sum(flagged.values()) - accepted,
            }
        daily["both_accepted"] = daily[["precipitation", "temperature"]].notna().all(axis=1)
        daily["weekday"] = daily.date.dt.day_name()
        weekday = (
            daily.groupby("weekday")
            .both_accepted.agg(["size", "sum"])
            .reindex(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
        )
        matched = cohort.loc[cohort.climate_id.eq(source["climate_id"])]
        rows.append(
            {
                "climate_id": source["climate_id"],
                "station_names_in_source": sorted({f["properties"]["STATION_NAME"] for f in raw}),
                "daily_records": len(daily),
                "fields": fields,
                "weekday_coverage": [
                    {"weekday": name, "dates": int(row["size"]), "both_accepted": int(row["sum"])}
                    for name, row in weekday.iterrows()
                ],
                "matched_pwqmn_stations": sorted(matched.station.unique()),
                "matched_visits": len(matched),
                "complete_weather_windows": int(matched.weather_complete.sum()),
            }
        )
    return {
        "status": "descriptive source-quality audit; no model changes",
        "climate_sources": rows,
        "provenance": {
            **code_provenance(),
            "acquisition_sha256": sha256_file(Path("docs/receipts/weather-acquisition.json")),
        },
        "limits": "Uses the existing decoded acceptance rules and regenerated windows. Counts describe missingness patterns, not their causes. No station substitution, relaxed window rule or new model fit.",
    }


if __name__ == "__main__":
    receipt = audit()
    expected = json.loads(Path("docs/receipts/weather-source-quality.json").read_text())
    expected.pop("provenance", None)
    differences = compare_values(
        {key: value for key, value in receipt.items() if key != "provenance"}, expected
    )
    if differences:
        raise ValueError("Weather source-quality counts changed: " + str(differences))
    output = Path("results/weather/source-quality.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(receipt, indent=2) + "\n")
    print("\nWeather source quality (accepted daily values under the fixed rules)")
    print(
        f"{'Climate ID':<12} {'Daily rows':>10} {'Precip OK':>10} {'Temp OK':>9} {'Visits':>8} {'Complete windows':>17}"
    )
    for source in receipt["climate_sources"]:
        print(
            f"{source['climate_id']:<12} {source['daily_records']:>10,} "
            f"{source['fields']['precipitation']['accepted']:>10,} "
            f"{source['fields']['temperature']['accepted']:>9,} "
            f"{source['matched_visits']:>8,} {source['complete_weather_windows']:>17,}"
        )
    print("Complete windows need both variables; missing weather is not zero rain.")
    print(f"All flags, weekday coverage and provenance: {output}", flush=True)
