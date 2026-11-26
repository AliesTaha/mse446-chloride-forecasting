"""Small source fixtures exercise adapters without network access or real data files."""

import pandas as pd
import pytest

from chloride.data import normalize_source_frame, read_records


def legacy():
    return pd.DataFrame(
        {
            "STATION": ["'03007700702"] * 4,
            "PARM": ["CLIDUR", "CLIDUR", "CLIDUR", "FWPH"],
            "DATE_YYYYMMDD": ["2020-01-01"] * 4,
            "RESULT": ["10", "2", "3", "7"],
            "UNITS": ["MILLIGRAM PER LITER"] * 4,
            "ANALMETHOD": ["E3016A"] * 4,
            "REMARK_CODE_1": ["", "< T", "<=>", ""],
            "REMARK_CODE_2": [""] * 4,
            "VALUQUALIFI": ["", "< T", "", ""],
        }
    )


def modern():
    return pd.DataFrame(
        {
            "Collection Site": ["'03007700702"] * 4,
            "Analyte": ["Chloride"] * 4,
            "Collection Date": ["2025-01-01"] * 4,
            "Result": ["10", "1.5", "3", "4"],
            "Units": ["mg/L"] * 4,
            "Method": ["E3016"] * 4,
            "Value Qualifier": [""] * 4,
            "Remark Code": ["", "", "UHT", ""],
            "Detection Limit": ["1.5"] * 4,
            "Result Call": ["Detected", "BDL", "Detected", "Unreviewed call"],
        }
    )


def test_legacy_trace_is_distinct_from_approximate_result():
    d = normalize_source_frame(legacy(), "legacy.csv")
    assert d.source_record.tolist() == [1, 2, 3]
    assert d.censored.tolist() == [False, True, False]
    assert d.quality_ok.tolist() == [True, True, False]
    assert d.limit.tolist() == [10.0, 2.0, 3.0]


def test_modern_bdl_and_unknown_result_call():
    d = normalize_source_frame(modern(), "modern.csv")
    assert d.censored.tolist() == [False, True, False, False]
    assert d.quality_ok.tolist() == [True, True, False, False]
    assert d.limit.tolist() == [1.5] * 4


def test_csv_adapter_preserves_original_record_ordinals(tmp_path):
    legacy().to_csv(tmp_path / "legacy.csv", index=False)
    modern().to_csv(tmp_path / "modern.csv", index=False)
    d = read_records(tmp_path, ["legacy.csv", "modern.csv"])
    assert len(d) == 7
    assert d.groupby("source").source_record.apply(list).to_dict() == {
        "legacy.csv": [1, 2, 3],
        "modern.csv": [1, 2, 3, 4],
    }
    assert d.station.eq("03007700702").all()


def test_missing_columns_and_unexpected_units_fail_explicitly():
    with pytest.raises(ValueError, match="missing required columns"):
        normalize_source_frame(modern().drop(columns="Detection Limit"), "bad.csv")
    d = legacy()
    d.loc[0, "UNITS"] = "MICROGRAM PER LITER"
    with pytest.raises(ValueError, match="Unexpected chloride units"):
        normalize_source_frame(d, "bad.csv")


def test_audit_ledger_explains_every_record_and_duplicate(tmp_path):
    from chloride.data import clean_records

    frame = legacy()
    frame.loc[1, "REMARK_CODE_1"] = "RRV"
    frame.loc[1, "VALUQUALIFI"] = ""
    records = normalize_source_frame(frame, "fixture.csv")
    coords = pd.DataFrame({"STATION": ["03007700702"], "LATITUDE": ["43"], "LONGITUDE": ["-80"]})
    visits, audit = clean_records(records, coords, ledger_path=tmp_path / "decisions.csv")
    ledger = pd.read_csv(tmp_path / "decisions.csv")
    assert ledger.decision.tolist() == ["duplicate_lower_priority", "selected", "excluded"]
    assert ledger.loc[2, "exclusion_reasons"] == "rejected_quality"
    assert visits.target.tolist() == [2.0]
    assert audit["excluded_rows"] == 1
    summary = pd.read_csv(tmp_path / "decisions_by_station_year.csv")
    assert summary.source_records.sum() == len(records)


def test_chunks_without_chloride_are_valid_but_empty_study_fails(tmp_path):
    frame = legacy()
    frame["PARM"] = "FWPH"
    normalized = normalize_source_frame(frame, "no-chloride.csv")
    assert normalized.empty
    assert "source_record" in normalized
    frame.to_csv(tmp_path / "no-chloride.csv", index=False)
    with pytest.raises(ValueError, match="No chloride records"):
        read_records(tmp_path, ["no-chloride.csv"])
