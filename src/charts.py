"""Plotly figures. Each function returns a Figure, or None when the data cannot support the chart."""
from __future__ import annotations

import plotly.express as px

from . import analysis as an
from .config import PLATFORM_COLORS

COLORS = PLATFORM_COLORS


def style(fig, title: str | None = None, height: int = 420):
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans, sans-serif", color="#E8ECFF"), height=height,
        margin=dict(l=10, r=10, t=55 if title else 20, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, title_text=""),
    )
    if title:
        fig.update_layout(title=dict(text=title, x=0.01, font=dict(size=16)))
    fig.update_xaxes(gridcolor="rgba(120,130,200,0.12)")
    fig.update_yaxes(gridcolor="rgba(120,130,200,0.12)")
    return fig


def _ok(df, *cols):
    return df is not None and not df.empty and all(an.has_data(df, c) for c in cols)


def platform_counts(df):
    if not _ok(df, "platform"):
        return None
    c = df.groupby("platform").size().reset_index(name="titles")
    fig = px.bar(c, x="platform", y="titles", color="platform", color_discrete_map=COLORS, text="titles")
    fig.update_traces(texttemplate="%{text:,}", textposition="outside")
    fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Titles")
    return style(fig, "Titles per platform")


def type_by_platform(df, pct=False):
    if not _ok(df, "type"):
        return None
    c = df.dropna(subset=["type"]).groupby(["platform", "type"]).size().reset_index(name="titles")
    if pct:
        c["titles"] = c["titles"] / c.groupby("platform")["titles"].transform("sum") * 100
    fig = px.bar(c, x="platform", y="titles", color="type", barmode="group",
                 color_discrete_sequence=["#8B5CF6", "#22D3EE", "#4F8CFF"])
    fig.update_layout(xaxis_title="", yaxis_title="% of platform titles" if pct else "Titles")
    return style(fig, "Movies vs TV shows")


def rating_by_platform(df, top=12):
    if not _ok(df, "rating"):
        return None
    d = df.dropna(subset=["rating"])
    keep = d["rating"].value_counts().head(top).index
    c = d[d["rating"].isin(keep)].groupby(["platform", "rating"]).size().reset_index(name="titles")
    c["pct"] = c["titles"] / c.groupby("platform")["titles"].transform("sum") * 100
    fig = px.bar(c, x="rating", y="pct", color="platform", barmode="group", color_discrete_map=COLORS,
                 category_orders={"rating": list(keep)}, hover_data={"titles": True, "pct": ":.1f"})
    fig.update_layout(xaxis_title="Rating", yaxis_title="% of platform titles")
    return style(fig, "Content ratings (share within platform)")


def rating_group_by_platform(df):
    if not _ok(df, "rating_group"):
        return None
    c = df.dropna(subset=["rating_group"]).groupby(["platform", "rating_group"]).size().reset_index(name="titles")
    fig = px.bar(c, x="platform", y="titles", color="rating_group", barmode="stack",
                 color_discrete_sequence=["#22D3EE", "#4F8CFF", "#8B5CF6", "#6B7280", "#F2546B"])
    fig.update_layout(xaxis_title="", yaxis_title="Titles")
    return style(fig, "Audience groups (from ratings)")


def release_hist(df):
    if not _ok(df, "release_year"):
        return None
    fig = px.histogram(df.dropna(subset=["release_year"]), x="release_year", color="platform", nbins=60,
                       barmode="overlay", opacity=0.65, color_discrete_map=COLORS)
    fig.update_layout(xaxis_title="Release year", yaxis_title="Titles")
    return style(fig, "Release-year distribution")


def release_box(df):
    if not _ok(df, "release_year"):
        return None
    fig = px.box(df.dropna(subset=["release_year"]), x="platform", y="release_year", color="platform",
                 color_discrete_map=COLORS)
    fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Release year")
    return style(fig, "Release year spread")


def year_trend(df, col="release_year", title="Titles by release year", cumulative=False):
    c = an.yearly_counts(df, col)
    if c.empty:
        return None
    c = c.sort_values(col)
    if cumulative:
        c["count"] = c.groupby("platform")["count"].cumsum()
    fig = px.line(c, x=col, y="count", color="platform", markers=True, color_discrete_map=COLORS)
    fig.update_layout(xaxis_title="Year", yaxis_title="Cumulative titles" if cumulative else "Titles")
    return style(fig, title)


def monthly_trend(df):
    c = an.monthly_added_counts(df)
    if c.empty:
        return None
    fig = px.line(c, x="month", y="count", color="platform", color_discrete_map=COLORS)
    fig.update_layout(xaxis_title="Month added", yaxis_title="Titles added")
    return style(fig, "Titles added per month")


def month_of_year(df):
    if not _ok(df, "date_added_month"):
        return None
    c = df.dropna(subset=["date_added_month"]).groupby(["date_added_month", "platform"]).size().reset_index(name="titles")
    fig = px.bar(c, x="date_added_month", y="titles", color="platform", barmode="group", color_discrete_map=COLORS)
    fig.update_xaxes(tickmode="linear", dtick=1, title="Month of year")
    return style(fig, "Seasonality of additions")


def bar_counts(counts, n=10, title="Top values", xlabel=""):
    if counts is None or counts.empty:
        return None
    top = an.overall_top(counts, n)["value"].tolist()
    d = counts[counts["value"].isin(top)]
    fig = px.bar(d, y="value", x="count", color="platform", orientation="h", barmode="group",
                 color_discrete_map=COLORS, category_orders={"value": top[::-1]})
    fig.update_layout(xaxis_title="Titles", yaxis_title=xlabel)
    return style(fig, title, height=max(380, 28 * len(top) * 2))


def single_platform_bar(counts, platform, n=10):
    d = counts[counts["platform"] == platform].nlargest(n, "count")
    if d.empty:
        return None
    fig = px.bar(d.sort_values("count"), x="count", y="value", orientation="h", text="count")
    fig.update_traces(marker_color=COLORS.get(platform, "#8B5CF6"))
    fig.update_layout(xaxis_title="Titles", yaxis_title="")
    return style(fig, f"{platform}", height=380)


def treemap(counts, n=15):
    if counts is None or counts.empty:
        return None
    d = an.top_n(counts, n)
    fig = px.treemap(d, path=["platform", "value"], values="count", color="platform", color_discrete_map=COLORS)
    return style(fig, "Treemap (top values per platform)", height=520)


def share_heatmap(counts, n=15):
    if counts is None or counts.empty:
        return None
    top = an.overall_top(counts, n)["value"]
    pv = counts[counts["value"].isin(top)].pivot_table(index="value", columns="platform", values="share_pct", fill_value=0)
    pv = pv.loc[[v for v in top if v in pv.index]]
    fig = px.imshow(pv, text_auto=".1f", aspect="auto", color_continuous_scale=["#141B34", "#4F8CFF", "#8B5CF6"])
    fig.update_layout(coloraxis_colorbar_title="% of titles")
    return style(fig, "Share of each platform's titles (%)", height=max(380, 30 * len(pv)))


def choropleth(counts):
    if counts is None or counts.empty:
        return None
    d = counts.groupby("value", as_index=False)["count"].sum()
    fig = px.choropleth(d, locations="value", locationmode="country names", color="count",
                        color_continuous_scale=["#141B34", "#4F8CFF", "#22D3EE"], hover_name="value")
    fig.update_geos(bgcolor="rgba(0,0,0,0)", showframe=False, landcolor="#1A2347", showcountries=True,
                    countrycolor="#27315C", lakecolor="rgba(0,0,0,0)", oceancolor="rgba(0,0,0,0)")
    return style(fig, "Titles by country", height=480)


def duration_hist(df):
    d = an.duration_data(df)
    if d.empty:
        return None
    fig = px.histogram(d, x="duration_minutes", color="platform", nbins=50, barmode="overlay", opacity=0.65,
                       marginal="box", color_discrete_map=COLORS)
    fig.update_layout(xaxis_title="Minutes", yaxis_title="Movies")
    return style(fig, "Movie runtime distribution")


def seasons_bar(df, cap=8):
    d = an.seasons_data(df)
    if d.empty:
        return None
    d = d.assign(s=d["seasons"].clip(upper=cap).astype(int))
    c = d.groupby(["s", "platform"]).size().reset_index(name="shows")
    fig = px.bar(c, x="s", y="shows", color="platform", barmode="group", color_discrete_map=COLORS)
    fig.update_xaxes(tickmode="linear", dtick=1, title=f"Seasons ({cap} = {cap}+)")
    return style(fig, "TV shows by number of seasons")


def missing_bar(df):
    if df is None or df.empty:
        return None
    m = an.missing_by_platform(df)
    fig = px.bar(m, x="column", y="missing_pct", color="platform", barmode="group", color_discrete_map=COLORS)
    fig.update_layout(xaxis_title="", yaxis_title="% missing")
    return style(fig, "Missing values by column")
