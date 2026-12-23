"""Loading, cleaning and merging of the streaming catalogue CSV files."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd


class DataLoadError(Exception):
    """Raised with a human-friendly message when a dataset cannot be used."""


CANONICAL_COLUMNS = [
    "show_id", "type", "title", "director", "cast", "country",
    "date_added", "release_year", "rating", "duration", "genres", "description",
]
DERIVED_COLUMNS = ["duration_minutes", "seasons", "date_added_year", "date_added_month", "rating_group"]
CORRECTION_KEYS = [
    "type_standardized", "type_inferred", "rating_moved_from_duration",
    "ratings_standardized", "dates_parsed", "invalid_years_removed",
    "countries_normalized", "genres_normalized",
]

COLUMN_ALIASES = {
    "listed_in": "genres", "genre": "genres", "genres": "genres", "category": "genres", "categories": "genres",
    "type": "type", "kind": "type", "title": "title", "name": "title",
    "director": "director", "directors": "director", "cast": "cast", "actors": "cast",
    "country": "country", "countries": "country",
    "date_added": "date_added", "dateadded": "date_added",
    "release_year": "release_year", "releaseyear": "release_year", "year": "release_year",
    "rating": "rating", "maturity_rating": "rating",
    "duration": "duration", "runtime": "duration",
    "description": "description", "summary": "description",
    "show_id": "show_id", "id": "show_id",
}
TYPE_MAP = {
    "movie": "Movie", "movies": "Movie", "film": "Movie", "films": "Movie",
    "tv show": "TV Show", "tv shows": "TV Show", "tvshow": "TV Show",
    "tv series": "TV Show", "series": "TV Show", "show": "TV Show", "tv": "TV Show",
}
RATING_FIXES = {
    "NOT RATED": "NR", "UNRATED": "NR", "UR": "NR", "NOT_RATE": "NR", "NOT RATE": "NR",
    "TVMA": "TV-MA", "TV14": "TV-14", "TVPG": "TV-PG", "TVY7": "TV-Y7", "TVG": "TV-G", "TVY": "TV-Y",
    "AGES_18_": "18+", "AGES_16_": "16+", "AGES_13_": "13+", "AGES_7_": "7+", "ALL_AGES": "ALL",
}
RATING_GROUPS = {
    "Kids": ["G", "TV-Y", "TV-Y7", "TV-Y7-FV", "TV-G", "PG", "TV-PG", "ALL", "7+"],
    "Teens": ["PG-13", "TV-14", "13+", "16+"],
    "Adults": ["R", "NC-17", "TV-MA", "18+"],
    "Not rated": ["NR"],
}
_RATING_TO_GROUP = {r: g for g, rs in RATING_GROUPS.items() for r in rs}
COUNTRY_ALIASES = {
    "usa": "United States", "us": "United States", "u.s.": "United States",
    "united states of america": "United States", "uk": "United Kingdom", "u.k.": "United Kingdom",
    "korea": "South Korea",
}


# ----------------------------------------------------------------------------- loading
def load_csv(source) -> pd.DataFrame:
    """Read a CSV from a path or an uploaded file object. Everything is read as text."""
    if isinstance(source, (str, Path)):
        if not Path(source).exists():
            raise DataLoadError(f"File not found: {source}")
    last_error: Exception | None = None
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            if hasattr(source, "seek"):
                source.seek(0)
            df = pd.read_csv(source, encoding=encoding, dtype=str)
            break
        except UnicodeDecodeError as exc:
            last_error = exc
        except pd.errors.EmptyDataError:
            raise DataLoadError("The file is empty.")
        except (pd.errors.ParserError, ValueError) as exc:
            raise DataLoadError(f"The file is not a valid CSV: {exc}")
    else:
        raise DataLoadError(f"Could not decode the file: {last_error}")
    if df.empty or df.shape[1] == 0:
        raise DataLoadError("The file contains no data rows.")
    return df


# ----------------------------------------------------------------------------- helpers
def standardize_column_name(name) -> str:
    return re.sub(r"[^0-9a-z]+", "_", str(name).strip().lower()).strip("_")


def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """snake_case the headers and map known aliases (e.g. listed_in -> genres)."""
    used: set[str] = set()
    new_cols = []
    for col in df.columns:
        std = standardize_column_name(col)
        target = COLUMN_ALIASES.get(std, std)
        while target in used:
            target = f"{std}_dup"
            std = target
        used.add(target)
        new_cols.append(target)
    out = df.copy()
    out.columns = new_cols
    return out


def _blank_to_nan(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in out.columns:
        s = out[c].astype("string").str.strip().replace("", pd.NA).astype(object)
        out[c] = s.where(s.notna(), np.nan)
    return out


def split_list(value) -> list[str]:
    """'A, B,C' -> ['A', 'B', 'C']. Missing values give an empty list."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return []
    return [p.strip() for p in str(value).split(",") if p.strip()]


def _normalize_list_field(series: pd.Series, aliases: dict | None = None) -> pd.Series:
    def fix(v):
        parts = split_list(v)
        if not parts:
            return np.nan
        seen, out = set(), []
        for p in parts:
            p = re.sub(r"\s+", " ", p)
            if aliases:
                p = aliases.get(p.lower(), p)
            if p.lower() not in seen:
                seen.add(p.lower())
                out.append(p)
        return ", ".join(out)
    return series.map(fix)


def parse_duration(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Return (minutes, seasons) parsed from strings such as '90 min' or '2 Seasons'."""
    s = series.astype("string").str.lower()
    mins = pd.to_numeric(s.str.extract(r"(\d+)\s*m(?:in(?:ute)?s?)?\b")[0], errors="coerce")
    hrs = pd.to_numeric(s.str.extract(r"(\d+)\s*h")[0], errors="coerce")
    minutes = (mins.fillna(0) + hrs.fillna(0) * 60).where(mins.notna() | hrs.notna())
    minutes = minutes.where((minutes > 0) & (minutes <= 1000)).astype(float)
    seasons = pd.to_numeric(s.str.extract(r"(\d+)\s*season")[0], errors="coerce").astype(float)
    return minutes, seasons


def _parse_dates(s: pd.Series) -> pd.Series:
    try:
        return pd.to_datetime(s, errors="coerce", format="mixed")
    except (TypeError, ValueError):
        return pd.to_datetime(s, errors="coerce")


# ----------------------------------------------------------------------------- cleaning
def clean_platform(raw: pd.DataFrame, platform: str) -> tuple[pd.DataFrame, dict]:
    """Clean one platform's catalogue. Returns (clean_df, statistics)."""
    if raw is None or raw.empty:
        raise DataLoadError(f"{platform}: the dataset is empty.")
    df = _blank_to_nan(standardize_columns(raw))
    if "title" not in df.columns:
        raise DataLoadError(
            f"{platform}: no 'title' column found. Columns present: {', '.join(map(str, df.columns))}"
        )
    corrections = {k: 0 for k in CORRECTION_KEYS}
    rows_loaded = len(df)
    found = [c for c in CANONICAL_COLUMNS if c in df.columns]
    ignored = [c for c in df.columns if c not in CANONICAL_COLUMNS]
    missing_cols = [c for c in CANONICAL_COLUMNS if c not in df.columns]
    missing_before = df.reindex(columns=CANONICAL_COLUMNS).isna().sum().to_dict()

    # exact duplicates (every column identical) are removed; near-duplicates are only reported
    dup_mask = df.duplicated(keep="first")
    duplicates_removed = int(dup_mask.sum())
    df = df.loc[~dup_mask].reset_index(drop=True)
    df = df.reindex(columns=CANONICAL_COLUMNS)

    # rating column sometimes holds a runtime (known Netflix issue)
    rating_is_runtime = df["rating"].astype("string").str.match(r"^\s*\d+\s*min\s*$", case=False, na=False)
    move = rating_is_runtime & df["duration"].isna()
    df.loc[move, "duration"] = df.loc[move, "rating"]
    df.loc[rating_is_runtime, "rating"] = np.nan
    corrections["rating_moved_from_duration"] = int(rating_is_runtime.sum())

    # type
    before = df["type"].copy()
    df["type"] = df["type"].astype("string").str.lower().str.replace(r"\s+", " ", regex=True).map(TYPE_MAP).astype(object)
    df["type"] = df["type"].where(df["type"].notna(), before)
    corrections["type_standardized"] = int((df["type"].notna() & (df["type"] != before)).sum())
    dur_l = df["duration"].astype("string").str.lower()
    miss = df["type"].isna()
    is_tv, is_mv = dur_l.str.contains("season", na=False), dur_l.str.contains("min", na=False)
    df.loc[miss & is_tv, "type"] = "TV Show"
    df.loc[miss & is_mv & ~is_tv, "type"] = "Movie"
    corrections["type_inferred"] = int((miss & df["type"].notna()).sum())

    # duration -> numeric helper columns
    df["duration_minutes"], df["seasons"] = parse_duration(df["duration"])

    # rating
    before = df["rating"].copy()
    r = df["rating"].astype("string").str.upper().str.strip()
    df["rating"] = r.replace(RATING_FIXES).astype(object)
    df["rating"] = df["rating"].where(df["rating"].notna(), np.nan)
    corrections["ratings_standardized"] = int((df["rating"].notna() & (df["rating"] != before)).sum())
    df["rating_group"] = df["rating"].map(lambda v: np.nan if pd.isna(v) else _RATING_TO_GROUP.get(v, "Other"))

    # dates and years
    parsed = _parse_dates(df["date_added"])
    corrections["dates_parsed"] = int(parsed.notna().sum())
    df["date_added"] = parsed
    df["date_added_year"] = parsed.dt.year.astype("Int64")
    df["date_added_month"] = parsed.dt.month.astype("Int64")
    yr = pd.to_numeric(df["release_year"], errors="coerce")
    bad = df["release_year"].notna() & (yr.isna() | (yr < 1870) | (yr > date.today().year + 2))
    corrections["invalid_years_removed"] = int(bad.sum())
    df["release_year"] = yr.where(~bad).round().astype("Int64")

    # multi-valued text fields
    for col, aliases, key in (("country", COUNTRY_ALIASES, "countries_normalized"), ("genres", None, "genres_normalized")):
        before = df[col].copy()
        df[col] = _normalize_list_field(df[col], aliases)
        corrections[key] = int((df[col].notna() & (df[col] != before)).sum())
    for col in ("title", "director", "cast", "description"):
        df[col] = df[col].astype(object)

    df.insert(0, "platform", platform)
    df = df[["platform"] + CANONICAL_COLUMNS + DERIVED_COLUMNS]
    key_dups = int(df.duplicated(subset=["title", "type", "release_year"], keep="first").sum())
    stats = {
        "platform": platform,
        "rows_loaded": rows_loaded,
        "exact_duplicates_removed": duplicates_removed,
        "rows_retained": len(df),
        "rows_missing_title": int(df["title"].isna().sum()),
        "potential_duplicate_titles": key_dups,
        "columns_found": found,
        "columns_missing": missing_cols,
        "columns_ignored": ignored,
        "missing_before": missing_before,
        "missing_after": df[CANONICAL_COLUMNS].isna().sum().to_dict(),
        "corrections": corrections,
        "corrected_total": int(sum(corrections.values()) - corrections["dates_parsed"]),
    }
    return df, stats


def merge_datasets(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Stack cleaned platform frames (they already share the same columns)."""
    if not frames:
        raise DataLoadError("No datasets to merge.")
    return pd.concat(list(frames.values()), ignore_index=True)


def clean_and_merge(raw_frames: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict]:
    """Clean every raw platform frame and merge them. Returns (merged_df, stats)."""
    if not raw_frames:
        raise DataLoadError("No datasets loaded.")
    cleaned, per_platform = {}, {}
    for platform, raw in raw_frames.items():
        cleaned[platform], per_platform[platform] = clean_platform(raw, platform)
    merged = merge_datasets(cleaned)
    totals = {
        "rows_loaded": sum(s["rows_loaded"] for s in per_platform.values()),
        "exact_duplicates_removed": sum(s["exact_duplicates_removed"] for s in per_platform.values()),
        "corrected_total": sum(s["corrected_total"] for s in per_platform.values()),
        "rows_retained": len(merged),
    }
    return merged, {"platforms": per_platform, "totals": totals}
