"""Normalize PWQMN schemas, audit exclusions, and build strictly past-only features."""

import json
from numbers import Integral
from pathlib import Path

import numpy as np
import pandas as pd

FILES = [
    "PWQMN_2010_2018a.csv",
    "PWQMN_2019-2021Marn.csv",
    "PWQMN_March22_2021-2024.csv",
    "PWQMN_2025.csv",
]
FEATURES = [
    "lag1",
    "lag2",
    "lag3",
    "lag_mean",
    "lag_std",
    "days_since",
    "latitude",
    "longitude",
    "month_sin",
    "month_cos",
]

# Frozen values of sin/cos(2*pi*(month-1)/12) from the original feature snapshot.
# Platform libm implementations differ by an ULP for a few months. A fixed
# calendar lookup preserves the original experiment exactly on ARM and x86;
# do not round the near-zero entries or recompute these during reproduction.
MONTH_SIN = (
    0.0,
    0.49999999999999994,
    0.8660254037844386,
    1.0,
    0.8660254037844387,
    0.49999999999999994,
    1.2246467991473532e-16,
    -0.4999999999999998,
    -0.8660254037844384,
    -1.0,
    -0.8660254037844386,
    -0.5000000000000004,
)
MONTH_COS = (
    1.0,
    0.8660254037844387,
    0.5000000000000001,
    6.123233995736766e-17,
    -0.49999999999999983,
    -0.8660254037844387,
    -1.0,
    -0.8660254037844388,
    -0.5000000000000004,
    -1.8369701987210297e-16,
    0.5000000000000001,
    0.8660254037844384,
)


def station_id(series: pd.Series, *, allow_site_labels: bool = False) -> pd.Series:
    """Keep numeric IDs canonical and named collection sites in a separate namespace.

    Modern PWQMN exports include a few collection-site labels without station IDs.
    These cannot be matched to numeric coordinate IDs by guessing or zero padding.
    """
    normalized = series.astype("string").str.strip().str.lstrip("'")
    numeric = normalized.str.fullmatch(r"[0-9]{1,11}").fillna(False)
    if allow_site_labels:
        named = normalized.str.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]*").fillna(False)
    else:
        named = pd.Series(False, index=series.index)
    if not (numeric | named).all():
        raise ValueError("Station IDs must contain one to eleven digits or an allowed site label")
    # Apply padding to the normalized strings, not the original numeric input.
    # Keep string output compatible with the frozen CSV ingestion schema.
    result = normalized.astype(str).str.zfill(11)
    result.loc[named] = "site-label:" + normalized.loc[named]
    return result


# Explicit meanings from the official remark/value-qualifier dictionary.
# <=> is approximate, not a detection limit; unknown codes must never be guessed.
CENSOR_CODES = frozenset(
    {"<", "<T", "<TE", "<W", "<WE", "<=W", "<=WE", "<MD", "<MDL", "<R", "<RDL"}
)


def normalize_source_frame(frame: pd.DataFrame, source: str) -> pd.DataFrame:
    """Select chloride and normalize one source chunk, retaining CSV record provenance.

    source_record is the one-based data-record ordinal (header excluded), rather
    than a physical line number: quoted multiline CSV fields may span lines.
    """
    legacy = "PARM" in frame.columns
    mapping = (
        {
            "STATION": "station",
            "DATE_YYYYMMDD": "date",
            "RESULT": "reported",
            "UNITS": "units",
            "ANALMETHOD": "method",
        }
        if legacy
        else {
            "Collection Site": "station",
            "Collection Date": "date",
            "Result": "reported",
            "Units": "units",
            "Method": "method",
        }
    )
    remark_columns = (
        ["REMARK_CODE_1", "REMARK_CODE_2", "VALUQUALIFI"]
        if legacy
        else ["Value Qualifier", "Remark Code"]
    )
    required = (
        set(mapping)
        | set(remark_columns)
        | ({"PARM"} if legacy else {"Analyte", "Detection Limit", "Result Call"})
    )
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"{source}: missing required columns {sorted(missing)}")
    chloride = (
        frame.PARM.eq("CLIDUR")
        if legacy
        else frame.Analyte.str.strip().str.casefold().eq("chloride")
    )
    selected = frame.loc[chloride]
    if selected.empty:
        return pd.DataFrame(
            columns=[
                "station",
                "date",
                "reported",
                "limit",
                "censored",
                "quality_ok",
                "verified",
                "qualifiers",
                "method",
                "source",
                "source_record",
            ]
        )
    normalized = selected[remark_columns].apply(lambda col: col.str.replace(" ", "", regex=False))
    result = selected.rename(columns=mapping).copy()
    result["limit"] = pd.to_numeric(
        selected.RESULT if legacy else selected["Detection Limit"], errors="coerce"
    )
    result["censored"] = normalized.isin(CENSOR_CODES).any(axis=1)
    result["quality_ok"] = normalized.isin(CENSOR_CODES | {"", "RRV"}).all(axis=1)
    if not legacy:
        result["censored"] |= selected["Result Call"].eq("BDL")
        # Reject new/unknown call categories until their meanings have been reviewed.
        result["quality_ok"] &= selected["Result Call"].isin(["Detected", "BDL", ""])
    result["verified"] = normalized.eq("RRV").any(axis=1)
    result["qualifiers"] = normalized.apply(lambda row: "|".join(v for v in row if v), axis=1)
    result["station"] = station_id(result.station, allow_site_labels=not legacy)
    result["date"] = pd.to_datetime(result.date, errors="coerce")
    result["reported"] = pd.to_numeric(result.reported, errors="coerce")
    result["source"] = source
    result["source_record"] = selected.index + 1
    if not result.units.isin(["MILLIGRAM PER LITER", "mg/L"]).all():
        raise ValueError(f"Unexpected chloride units in {source}")
    return result[
        [
            "station",
            "date",
            "reported",
            "limit",
            "censored",
            "quality_ok",
            "verified",
            "qualifiers",
            "method",
            "source",
            "source_record",
        ]
    ]


def read_records(root: Path = Path("data/raw"), filenames=None) -> pd.DataFrame:
    """Read bounded-size chunks; fixtures may supply an explicit filename list."""
    frames = []
    for filename in FILES if filenames is None else filenames:
        for chunk in pd.read_csv(
            root / filename, encoding="cp1252", dtype=str, keep_default_na=False, chunksize=100_000
        ):
            normalized = normalize_source_frame(chunk, filename)
            if not normalized.empty:
                frames.append(normalized)
    if not frames:
        raise ValueError("No chloride records found in the requested source files")
    return pd.concat(frames, ignore_index=True)


def clean_records(records, coordinates, censor_mode="exclude", *, ledger_path: Path | None = None):
    d = records.copy()
    audit = {
        "input_chloride_rows": len(d),
        "censored_rows": int(d.censored.sum()),
        "quality_rejected_rows": int((~d.quality_ok).sum()),
        "qualifier_counts": d.qualifiers.value_counts().to_dict(),
    }
    d["year"] = d.date.dt.year
    valid = d.quality_ok & d.date.notna() & d.year.between(2010, 2025)
    if censor_mode == "exclude":
        valid &= ~d.censored
        d["target"] = d.reported
    elif censor_mode == "half_limit":
        d["target"] = np.where(d.censored, d.limit / 2, d.reported)
    else:
        raise ValueError(censor_mode)
    valid &= d.target.notna() & np.isfinite(d.target) & d.target.ge(0)
    reasons = pd.DataFrame(
        {
            "rejected_quality": ~d.quality_ok,
            "invalid_date": d.date.isna(),
            "outside_study_years": d.date.notna() & ~d.year.between(2010, 2025),
            "censored_excluded": d.censored & (censor_mode == "exclude"),
            "invalid_target": d.target.isna() | ~np.isfinite(d.target) | d.target.lt(0),
        },
        index=d.index,
    )
    audit["exclusion_reason_counts"] = {key: int(value) for key, value in reasons.sum().items()}
    ledger = d.copy()
    ledger["exclusion_reasons"] = reasons.apply(
        lambda row: "|".join(row.index[row].tolist()), axis=1
    )
    ledger["decision"] = np.where(valid, "selected", "excluded")
    audit["excluded_rows"] = int((~valid).sum())
    excluded = d.loc[~valid].groupby("year").size().to_dict()
    audit["excluded_by_year"] = {str(k): int(v) for k, v in excluded.items()}
    d = d.loc[valid].copy()
    audit["duplicate_rows_before_resolution"] = int(
        d.duplicated(["station", "date"], keep=False).sum()
    )
    d["priority"] = (~d.censored).astype(int) * 2 + d.verified.astype(int)
    best = d.groupby(["station", "date"]).priority.transform("max")
    lower_priority = d.index[~d.priority.eq(best)]
    ledger.loc[lower_priority, "decision"] = "duplicate_lower_priority"
    d = d.loc[d.priority.eq(best)]
    contributors = d.groupby(["station", "date"]).target.transform("size")
    ledger.loc[d.index[contributors.gt(1)], "decision"] = "duplicate_median_contributor"
    if ledger_path is not None:
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger.to_csv(ledger_path, index=False)
        station_summary = ledger.groupby(["station", "year", "decision"], dropna=False).size()
        station_summary.rename("source_records").to_csv(
            ledger_path.with_name(ledger_path.stem + "_by_station_year.csv")
        )
    d = d.groupby(["station", "date"], as_index=False).agg(
        target=("target", "median"), censored=("censored", "max")
    )
    coords = coordinates.rename(
        columns={"STATION": "station", "LATITUDE": "latitude", "LONGITUDE": "longitude"}
    ).copy()
    coords["station"] = station_id(coords.station)
    coords = coords[["station", "latitude", "longitude"]].drop_duplicates()
    if coords.station.duplicated().any():
        # Catalogue contains one ID with conflicting names and a missing-coordinate row.
        # Do not guess the location: remove every ambiguous ID, leaving missing values.
        ambiguous = coords.loc[coords.station.duplicated(False), "station"].unique()
        audit["ambiguous_coordinate_stations"] = ambiguous.tolist()
        coords = coords.loc[~coords.station.isin(ambiguous)]
    for col in ["latitude", "longitude"]:
        coords[col] = pd.to_numeric(coords[col], errors="coerce")
    d = d.merge(coords, on="station", how="left", validate="many_to_one")
    audit["missing_coordinates"] = int(d[["latitude", "longitude"]].isna().any(axis=1).sum())
    d = d.sort_values(["station", "date"]).reset_index(drop=True)
    d["year"] = d.date.dt.year
    audit["retained_visits"] = len(d)
    audit["retained_by_year"] = {str(k): int(v) for k, v in d.groupby("year").size().items()}
    audit["retained_stations"] = d.station.nunique()
    return d, audit


def eligible_stations(visits, minimum=24):
    counts = visits.loc[visits.year.le(2020)].groupby("station").size()
    return counts[counts.ge(minimum)].index.tolist()


def build_features(visits, stations, availability_days=0):
    """Use only visits strictly before target date, and at least lag days old.

    Searchsorted handles irregular sampling without using current targets or future values.
    A positive delay accepts records exactly `availability_days` old.
    """
    if isinstance(availability_days, bool) or not isinstance(availability_days, Integral):
        raise TypeError("availability_days must be a nonnegative integer")
    if availability_days < 0:
        raise ValueError("availability_days must be a nonnegative integer")
    required = {"station", "date", "target", "latitude", "longitude"}
    missing = required.difference(visits.columns)
    if missing:
        raise ValueError(f"Missing visit columns: {sorted(missing)}")
    if visits[["station", "date", "target"]].isna().any().any():
        raise ValueError("Station, date, and target must be present for every visit")
    if not pd.api.types.is_datetime64_any_dtype(visits.date):
        raise ValueError("Visit dates must use a pandas datetime dtype")
    if visits.duplicated(["station", "date"]).any():
        raise ValueError("Resolve duplicate station/date visits before building features")
    if not np.isfinite(visits.target).all() or visits.target.lt(0).any():
        raise ValueError("Targets must be finite nonnegative concentrations")
    frames = []
    for _, d in visits.loc[visits.station.isin(stations)].groupby("station", sort=True):
        d = d.sort_values("date").copy()
        dates = d.date.to_numpy(dtype="datetime64[ns]")
        cutoff = dates - np.timedelta64(availability_days, "D")
        side = "left" if availability_days == 0 else "right"
        idx = np.searchsorted(dates, cutoff, side=side) - 1
        good = idx >= 2
        if not good.any():
            continue
        rows = d.loc[good].copy()
        history = np.stack([d.target.to_numpy()[idx[good] - k] for k in range(3)], axis=1)
        for k in range(3):
            rows[f"lag{k + 1}"] = history[:, k]
        rows["lag_mean"] = history.mean(axis=1)
        rows["lag_std"] = history.std(axis=1, ddof=1)
        rows["history_date"] = pd.to_datetime(dates[idx[good]])
        rows["days_since"] = (rows.date - rows.history_date).dt.days
        month = rows.date.dt.month
        rows["month_sin"] = month.map(dict(enumerate(MONTH_SIN, start=1)))
        rows["month_cos"] = month.map(dict(enumerate(MONTH_COS, start=1)))
        rows["season"] = ((month % 12) // 3).map({0: "DJF", 1: "MAM", 2: "JJA", 3: "SON"})
        frames.append(rows)
    if not frames:
        raise ValueError("No eligible forecast rows")
    return pd.concat(frames, ignore_index=True)


def prepare():
    Path("results").mkdir(exist_ok=True)
    records = read_records()
    coords = pd.read_csv("data/raw/PWQMN-Stations.csv", dtype=str, encoding="utf-8-sig")
    audits = {}
    primary, audits["primary"] = clean_records(records, coords)
    stations = eligible_stations(primary)
    for name, mode, lag in [
        ("primary", "exclude", 0),
        ("lag30", "exclude", 30),
        ("censor_half", "half_limit", 0),
    ]:
        visits, audit = clean_records(
            records, coords, mode, ledger_path=Path(f"results/record-decisions_{name}.csv")
        )
        features = build_features(visits, stations, lag)
        features.to_parquet(f"results/features_{name}.parquet", index=False)
        visits.groupby(["station", "year"]).size().rename("visits").to_csv(
            f"results/coverage_{name}.csv"
        )
        audit["eligible_stations"] = len(stations)
        audit["forecast_rows_by_year"] = {
            str(k): int(v) for k, v in features.groupby("year").size().items()
        }
        audits[name] = audit
    Path("results/data-audit.json").write_text(json.dumps(audits, indent=2))
    print(json.dumps(audits, indent=2))


if __name__ == "__main__":
    prepare()
