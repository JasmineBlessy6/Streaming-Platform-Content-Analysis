import io

import pandas as pd
import pytest

from src.cleaning import (DataLoadError, clean_and_merge, clean_platform, load_csv, parse_duration,
                          split_list, standardize_columns)


def test_standardize_columns():
    df = standardize_columns(pd.DataFrame(columns=["Listed In", "Release Year", "Title"]))
    assert list(df.columns) == ["genres", "release_year", "title"]


def test_exact_duplicates_removed_and_counts(netflix_raw):
    clean, stats = clean_platform(netflix_raw, "Netflix")
    assert stats["rows_loaded"] == 5 and stats["exact_duplicates_removed"] == 1
    assert stats["rows_retained"] == len(clean) == 4
    assert (clean["platform"] == "Netflix").all()


def test_runtime_in_rating_moved_to_duration(netflix_raw):
    clean, stats = clean_platform(netflix_raw, "Netflix")
    row = clean[clean["title"] == "C"].iloc[0]
    assert pd.isna(row["rating"]) and row["duration_minutes"] == 74
    assert stats["corrections"]["rating_moved_from_duration"] == 1


def test_type_rating_year_country_cleaning(netflix_raw):
    clean, _ = clean_platform(netflix_raw, "Netflix")
    d = clean.set_index("title")
    assert d.loc["D", "type"] == "Movie" and d.loc["D", "rating"] == "TV-MA"
    assert pd.isna(d.loc["C", "release_year"])          # 1800 is invalid
    assert d.loc["C", "country"] == "United States"       # alias
    assert d.loc["B", "country"] == "Japan"               # trailing comma
    assert d.loc["B", "seasons"] == 2
    assert pd.isna(d.loc["D", "date_added"])              # unparseable date kept as missing, row kept


def test_dates_parsed(netflix_raw):
    clean, _ = clean_platform(netflix_raw, "Netflix")
    assert clean.set_index("title").loc["A", "date_added_year"] == 2021


def test_merge_different_schemas(netflix_raw, other_raw):
    merged, stats = clean_and_merge({"Netflix": netflix_raw, "Disney+": other_raw})
    assert set(merged["platform"]) == {"Netflix", "Disney+"}
    assert merged.loc[merged.platform == "Disney+", "country"].isna().all()
    assert "country" in stats["platforms"]["Disney+"]["columns_missing"]
    assert stats["totals"]["rows_retained"] == len(merged) == 7
    assert merged[merged.title == "X"].iloc[0]["duration_minutes"] == 90   # '1h 30m'


def test_errors():
    with pytest.raises(DataLoadError):
        clean_platform(pd.DataFrame(), "Netflix")
    with pytest.raises(DataLoadError):
        clean_platform(pd.DataFrame({"foo": [1]}), "Netflix")      # no title column
    with pytest.raises(DataLoadError):
        clean_and_merge({})


def test_load_csv_errors(tmp_path):
    with pytest.raises(DataLoadError):
        load_csv(tmp_path / "missing.csv")
    empty = tmp_path / "e.csv"; empty.write_text("")
    with pytest.raises(DataLoadError):
        load_csv(empty)
    header_only = tmp_path / "h.csv"; header_only.write_text("title,type\n")
    with pytest.raises(DataLoadError):
        load_csv(header_only)


def test_load_csv_from_file_object_and_latin1():
    df = load_csv(io.BytesIO("title,type\nCafé,Movie\n".encode("latin-1")))
    assert df.loc[0, "title"] == "Café"


def test_helpers():
    assert split_list("A, B,,C") == ["A", "B", "C"] and split_list(None) == []
    m, s = parse_duration(pd.Series(["90 min", "2 Seasons", None, "abc"]))
    assert m.iloc[0] == 90 and s.iloc[1] == 2 and pd.isna(m.iloc[3])
