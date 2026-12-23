"""EDA calculations. Every function works on the merged, cleaned DataFrame."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .cleaning import split_list


def has_data(df: pd.DataFrame, col: str) -> bool:
    return df is not None and col in df.columns and df[col].notna().any()


def platforms_with(df: pd.DataFrame, col: str) -> list[str]:
    if df is None or df.empty or col not in df.columns:
        return []
    return sorted(df.loc[df[col].notna(), "platform"].unique())


def _has_any(series: pd.Series, selected) -> pd.Series:
    sel = set(selected)
    return series.map(lambda s: bool(sel.intersection(split_list(s)))).astype(bool)


def apply_filters(df, platforms=None, types=None, year_range=None, genres=None, ratings=None, countries=None):
    """Return the rows matching every filter that is set (empty/None = no filter)."""
    mask = pd.Series(True, index=df.index)
    if platforms:
        mask &= df["platform"].isin(platforms)
    if types:
        mask &= df["type"].isin(types)
    if year_range:
        lo, hi = year_range
        mask &= df["release_year"].between(lo, hi).fillna(False).astype(bool)
    if genres:
        mask &= _has_any(df["genres"], genres)
    if ratings:
        mask &= df["rating"].isin(ratings)
    if countries:
        mask &= _has_any(df["country"], countries)
    return df.loc[mask]


def explode_column(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """One row per (title, value) for comma-separated columns such as genres or country."""
    if not has_data(df, col):
        return pd.DataFrame(columns=list(df.columns) + ["value"])
    out = df.assign(value=df[col].map(split_list)).explode("value")
    return out.dropna(subset=["value"])


def multi_value_counts(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """Counts per platform and value, with share of that platform's titles that have the field."""
    ex = explode_column(df, col)
    if ex.empty:
        return pd.DataFrame(columns=["platform", "value", "count", "share_pct"])
    c = ex.groupby(["platform", "value"]).size().reset_index(name="count")
    base = df[df[col].notna()].groupby("platform").size().rename("base")
    c = c.join(base, on="platform")
    c["share_pct"] = c["count"] / c["base"] * 100
    return c.drop(columns="base")


def top_n(counts: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    return (counts.sort_values(["platform", "count"], ascending=[True, False])
            .groupby("platform").head(n).reset_index(drop=True))


def overall_top(counts: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if counts.empty:
        return counts
    return counts.groupby("value", as_index=False)["count"].sum().nlargest(n, "count")


def genre_dominance(counts: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    """Genres where a platform's share most exceeds the average of the other platforms."""
    if counts.empty or counts["platform"].nunique() < 2:
        return pd.DataFrame(columns=["platform", "genre", "share_pct", "others_avg_pct", "difference_pts"])
    pv = counts.pivot_table(index="value", columns="platform", values="share_pct", fill_value=0)
    rows = []
    for p in pv.columns:
        diff = pv[p] - pv.drop(columns=p).mean(axis=1)
        for g in diff.nlargest(n).index:
            rows.append({"platform": p, "genre": g, "share_pct": round(pv.loc[g, p], 1),
                         "others_avg_pct": round(pv.loc[g].drop(p).mean(), 1),
                         "difference_pts": round(diff[g], 1)})
    return pd.DataFrame(rows)


def yearly_counts(df: pd.DataFrame, col: str = "release_year") -> pd.DataFrame:
    if not has_data(df, col):
        return pd.DataFrame(columns=[col, "platform", "count"])
    return df.dropna(subset=[col]).groupby([col, "platform"]).size().reset_index(name="count")


def monthly_added_counts(df: pd.DataFrame) -> pd.DataFrame:
    if not has_data(df, "date_added"):
        return pd.DataFrame(columns=["month", "platform", "count"])
    d = df.dropna(subset=["date_added"]).copy()
    d["month"] = d["date_added"].dt.to_period("M").dt.to_timestamp()
    return d.groupby(["month", "platform"]).size().reset_index(name="count")


def growth_periods(counts: pd.DataFrame, col: str = "release_year", min_base: int = 10) -> pd.DataFrame:
    """Largest year-over-year jumps and drops per platform (ignores years with fewer than min_base titles)."""
    if counts.empty:
        return pd.DataFrame(columns=["platform", "kind", "year", "previous", "count", "change_pct"])
    rows = []
    col = counts.columns[0]  # the year column of yearly_counts()
    for p, g in counts.groupby("platform"):
        s = g.set_index(col)["count"].astype(float)
        s = s.reindex(range(int(s.index.min()), int(s.index.max()) + 1), fill_value=0)
        prev = s.shift(1)
        pct = ((s - prev) / prev * 100).where(prev >= min_base).dropna()
        if pct.empty:
            continue
        for kind, y in (("Largest growth", pct.idxmax()), ("Largest decline", pct.idxmin())):
            rows.append({"platform": p, "kind": kind, "year": int(y), "previous": int(prev[y]),
                         "count": int(s[y]), "change_pct": round(pct[y], 1)})
    return pd.DataFrame(rows)


def duration_data(df: pd.DataFrame) -> pd.DataFrame:
    if not has_data(df, "duration_minutes"):
        return df.iloc[0:0]
    m = df[df["duration_minutes"].notna()]
    return m[m["type"] != "TV Show"]


def seasons_data(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["seasons"].notna()] if has_data(df, "seasons") else df.iloc[0:0]


def platform_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for p, g in df.groupby("platform"):
        n = len(g)
        rows.append({
            "Platform": p, "Titles": n,
            "Movies": int((g["type"] == "Movie").sum()), "TV shows": int((g["type"] == "TV Show").sum()),
            "Movie share %": round((g["type"] == "Movie").sum() / n * 100, 1) if has_data(g, "type") else np.nan,
            "Unique genres": explode_column(g, "genres")["value"].nunique(),
            "Earliest release": g["release_year"].min() if has_data(g, "release_year") else pd.NA,
            "Median release": g["release_year"].median() if has_data(g, "release_year") else np.nan,
            "Latest release": g["release_year"].max() if has_data(g, "release_year") else pd.NA,
            "Unique countries": explode_column(g, "country")["value"].nunique(),
        })
    return pd.DataFrame(rows)


def overview_metrics(df: pd.DataFrame) -> dict:
    yrs = df["release_year"].dropna() if "release_year" in df else pd.Series(dtype=float)
    cells = df.shape[0] * len(["type", "title", "country", "date_added", "release_year", "rating", "duration", "genres"])
    miss = int(df[["type", "title", "country", "date_added", "release_year", "rating", "duration", "genres"]].isna().sum().sum())
    return {
        "total": len(df), "movies": int((df["type"] == "Movie").sum()), "tv_shows": int((df["type"] == "TV Show").sum()),
        "platforms": df["platform"].nunique(), "genres": explode_column(df, "genres")["value"].nunique(),
        "countries": explode_column(df, "country")["value"].nunique(),
        "year_min": int(yrs.min()) if len(yrs) else None, "year_max": int(yrs.max()) if len(yrs) else None,
        "missing_pct": round(miss / cells * 100, 1) if cells else 0.0,
        "potential_dups": int(df.duplicated(subset=["platform", "title", "type", "release_year"]).sum()),
    }


def missing_by_platform(df: pd.DataFrame, cols=None) -> pd.DataFrame:
    cols = cols or ["type", "title", "director", "cast", "country", "date_added", "release_year", "rating", "duration", "genres"]
    cols = [c for c in cols if c in df.columns]
    return (df.groupby("platform")[cols].apply(lambda g: g.isna().mean() * 100).round(1)
            .reset_index().melt(id_vars="platform", var_name="column", value_name="missing_pct"))


def _pct(a, b):
    return f"{a / b * 100:.1f}%" if b else "n/a"


def platform_profiles(df: pd.DataFrame) -> dict[str, list[str]]:
    """Evidence bullets per platform, computed only from available columns."""
    out: dict[str, list[str]] = {}
    gc, cc = multi_value_counts(df, "genres"), multi_value_counts(df, "country")
    for p, g in df.groupby("platform"):
        b = [f"{len(g):,} titles in the current selection."]
        if has_data(g, "type"):
            mv = int((g["type"] == "Movie").sum())
            b.append(f"{_pct(mv, g['type'].notna().sum())} movies, {_pct(int((g['type'] == 'TV Show').sum()), g['type'].notna().sum())} TV shows.")
        if has_data(g, "release_year"):
            b.append(f"Median release year {int(g['release_year'].median())}; {_pct(int((g['release_year'] >= 2015).sum()), g['release_year'].notna().sum())} released since 2015.")
        t = gc[gc["platform"] == p].copy()
        t["count"] = pd.to_numeric(t["count"], errors="coerce")
        t = t.dropna(subset=["count"])
        t = t.nlargest(3, "count")
        if len(t):
            b.append("Top genres: " + ", ".join(f"{r.value} ({r.share_pct:.1f}%)" for r in t.itertuples()) + ".")
        platform_counts = cc[cc["platform"] == p].copy()
        platform_counts["count"] = pd.to_numeric(
        platform_counts["count"], errors="coerce"
        )

        platform_counts = platform_counts.dropna(subset=["count"])

        t = platform_counts.nlargest(1, "count")
        if len(t):
            b.append(f"Most common country: {t.iloc[0]['value']} ({t.iloc[0]['share_pct']:.1f}% of titles with a country).")
        if has_data(g, "rating"):
            vc = g["rating"].value_counts()
            b.append(f"Most common rating: {vc.index[0]} ({_pct(vc.iloc[0], vc.sum())}).")
        out[p] = b
    return out


def generate_insights(df: pd.DataFrame) -> list[tuple[str, str]]:
    """(category, sentence) findings computed from the data in view."""
    if df is None or df.empty:
        return []
    ins: list[tuple[str, str]] = []
    sizes = df.groupby("platform").size().sort_values(ascending=False)
    if len(sizes) > 1:
        ins.append(("Catalogue size", f"{sizes.index[0]} has the largest catalogue with {sizes.iloc[0]:,} titles "
                    f"({_pct(sizes.iloc[0], sizes.sum())} of all titles); {sizes.index[-1]} has the smallest with {sizes.iloc[-1]:,}."))
    if has_data(df, "type"):
        share = df[df["type"].notna()].groupby("platform")["type"].apply(lambda s: (s == "Movie").mean() * 100)
        if len(share) > 1:
            ins.append(("Content mix", f"{share.idxmax()} is the most movie-heavy ({share.max():.1f}% movies); "
                        f"{share.idxmin()} leans most towards TV ({100 - share.min():.1f}% TV shows)."))
    gc = multi_value_counts(df, "genres")
    if not gc.empty:
        for p, g in gc.groupby("platform"):
            r = g.nlargest(1, "count").iloc[0]
            ins.append(("Genres", f"{p}: the leading genre is {r['value']}, tagged on {r['share_pct']:.1f}% of its titles."))
        dom = genre_dominance(gc, 1)
        for r in dom.itertuples():
            ins.append(("Genre focus", f"{r.platform} over-indexes on {r.genre}: {r.share_pct}% of titles vs {r.others_avg_pct}% on the other platforms."))
    if has_data(df, "release_year"):
        med = df.groupby("platform")["release_year"].median().dropna()
        if len(med) > 1:
            ins.append(("Catalogue age", f"{med.idxmax()} has the newest catalogue (median release year {int(med.max())}); "
                        f"{med.idxmin()} the oldest ({int(med.min())})."))
    if has_data(df, "date_added"):
        yc = yearly_counts(df, "date_added_year")
        for p, g in yc.groupby("platform"):
            r = g.loc[g["count"].idxmax()]
            ins.append(("Additions", f"{p} added the most titles in {int(r['date_added_year'])} ({int(r['count']):,} titles with a recorded add date)."))
    cc = multi_value_counts(df, "country")
    if not cc.empty:
        for p, g in cc.groupby("platform"):
            others = g[g["value"] != "United States"]
            r = g.nlargest(1, "count").iloc[0]
            txt = f"{p}: top country is {r['value']} ({r['share_pct']:.1f}% of titles with a country)"
            if len(others) and r["value"] == "United States":
                o = others.nlargest(1, "count").iloc[0]
                txt += f"; the leading non-US country is {o['value']} ({o['share_pct']:.1f}%)"
            ins.append(("Geography", txt + "."))
    dd = duration_data(df)
    if not dd.empty:
        med = dd.groupby("platform")["duration_minutes"].median().round()
        ins.append(("Runtime", "Median movie runtime: " + ", ".join(f"{p} {int(v)} min" for p, v in med.items()) + "."))
    sd = seasons_data(df)
    if not sd.empty:
        one = sd.groupby("platform")["seasons"].apply(lambda s: (s == 1).mean() * 100)
        ins.append(("Seasons", "Share of TV shows with a single season: " + ", ".join(f"{p} {v:.1f}%" for p, v in one.items()) + "."))
    if has_data(df, "rating_group"):
        rg = df.groupby("platform")["rating_group"].apply(lambda s: (s == "Adults").sum() / s.notna().sum() * 100 if s.notna().sum() else np.nan).dropna()
        if len(rg) > 1:
            ins.append(("Audience", f"{rg.idxmax()} has the highest share of adult-rated titles ({rg.max():.1f}%); {rg.idxmin()} the lowest ({rg.min():.1f}%)."))
    return ins


def chart_summaries(df: pd.DataFrame) -> list[str]:
    """Plain-text descriptions of what the main charts show (used in the report)."""
    out = []
    if has_data(df, "release_year"):
        yc = yearly_counts(df).groupby("release_year")["count"].sum()
        out.append(f"Release-year chart: titles peak in {int(yc.idxmax())} ({int(yc.max()):,} titles).")
    if has_data(df, "date_added"):
        yc = yearly_counts(df, "date_added_year").groupby("date_added_year")["count"].sum()
        out.append(f"Date-added chart: the busiest year for additions is {int(yc.idxmax())} ({int(yc.max()):,} titles).")
    if has_data(df, "type"):
        v = df["type"].value_counts()
        out.append("Content-type chart: " + ", ".join(f"{k} {n:,}" for k, n in v.items()) + ".")
    if has_data(df, "rating"):
        v = df["rating"].value_counts().head(3)
        out.append("Rating chart: top ratings are " + ", ".join(f"{k} ({n:,})" for k, n in v.items()) + ".")
    return out
