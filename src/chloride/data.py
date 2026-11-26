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
    result = series.str.strip().str.lstrip("'").str.zfill(11)
    result.loc[named] = "site-label:" + normalized.loc[named]
    return result


def read_records(root=Path("data/raw")):
    frames = []
    for filename in FILES:
        chunks = []
        for chunk in pd.read_csv(
            root / filename, encoding="cp1252", dtype=str, keep_default_na=False, chunksize=100_000
        ):
            if "PARM" in chunk:
                chunks.append(chunk.loc[chunk.PARM.eq("CLIDUR")])
            else:
                chunks.append(chunk.loc[chunk.Analyte.str.lower().eq("chloride")])
        d = pd.concat(chunks, ignore_index=True)
        legacy = "PARM" in d
        if legacy:
            x = d.rename(
                columns={
                    "STATION": "station",
                    "DATE_YYYYMMDD": "date",
                    "RESULT": "reported",
                    "UNITS": "units",
                    "ANALMETHOD": "method",
                }
            ).copy()
            remarks = d[["REMARK_CODE_1", "REMARK_CODE_2", "VALUQUALIFI"]].copy()
            x["limit"] = pd.to_numeric(d.RESULT, errors="coerce")
            x["censored"] = remarks.apply(lambda s: s.str.contains("<", regex=False)).any(axis=1)
        else:
            x = d.rename(
                columns={
                    "Collection Site": "station",
                    "Collection Date": "date",
                    "Result": "reported",
                    "Units": "units",
                    "Method": "method",
                }
            ).copy()
            remarks = d[["Value Qualifier", "Remark Code"]].copy()
            x["limit"] = pd.to_numeric(d["Detection Limit"], errors="coerce")
            x["censored"] = d["Result Call"].eq("BDL") | d["Value Qualifier"].str.contains(
                "<", regex=False
            )
        normalized = remarks.apply(lambda s: s.str.replace(" ", "", regex=False))
        # Censor symbols are handled separately; all other unapproved qualifiers are excluded.
        allowed = normalized.apply(lambda s: s.isin(["", "RRV"]) | s.str.startswith("<"))
        x["quality_ok"] = allowed.all(axis=1)
        x["verified"] = normalized.eq("RRV").any(axis=1)
        x["qualifiers"] = normalized.apply(lambda r: "|".join(v for v in r if v), axis=1)
        x["station"] = station_id(x.station, allow_site_labels=not legacy)
        x["date"] = pd.to_datetime(x.date, errors="coerce")
        x["reported"] = pd.to_numeric(x.reported, errors="coerce")
        x["source"] = filename
        if not x.units.isin(["MILLIGRAM PER LITER", "mg/L"]).all():
            raise ValueError(f"Unexpected chloride units in {filename}")
        frames.append(
            x[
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
                ]
            ]
        )
    return pd.concat(frames, ignore_index=True)


def clean_records(records, coordinates, censor_mode="exclude"):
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
    audit["excluded_rows"] = int((~valid).sum())
    excluded = d.loc[~valid].groupby("year").size().to_dict()
    audit["excluded_by_year"] = {str(k): int(v) for k, v in excluded.items()}
    d = d.loc[valid].copy()
    audit["duplicate_rows_before_resolution"] = int(
        d.duplicated(["station", "date"], keep=False).sum()
    )
    d["priority"] = (~d.censored).astype(int) * 2 + d.verified.astype(int)
    best = d.groupby(["station", "date"]).priority.transform("max")
    d = d.loc[d.priority.eq(best)]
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
        rows["month_sin"] = np.sin(2 * np.pi * (month - 1) / 12)
        rows["month_cos"] = np.cos(2 * np.pi * (month - 1) / 12)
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
        visits, audit = clean_records(records, coords, mode)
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
