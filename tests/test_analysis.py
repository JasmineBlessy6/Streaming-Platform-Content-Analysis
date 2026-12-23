import pandas as pd

from src import analysis as an
from src import charts as ch
from src import report as rp
from src.cleaning import clean_and_merge


def test_genre_split_counts(merged):
    gc = an.multi_value_counts(merged, "genres")
    n = gc[(gc.platform == "Netflix") & (gc.value == "Dramas")]["count"].iloc[0]
    assert n == 2
    assert set(gc["platform"]) == {"Netflix", "Disney+"}


def test_filters(merged):
    assert set(an.apply_filters(merged, platforms=["Netflix"])["platform"]) == {"Netflix"}
    assert len(an.apply_filters(merged, genres=["Action"])) == 2
    assert an.apply_filters(merged, types=["Movie"], year_range=(2019, 2025))["title"].tolist() == ["A", "X"]
    assert an.apply_filters(merged, countries=["Japan"])["title"].tolist() == ["B"]
    assert len(an.apply_filters(merged)) == len(merged)


def test_filter_empty_result(merged):
    assert an.apply_filters(merged, platforms=["Netflix"], genres=["Action"]).empty


def test_yearly_and_growth(merged):
    assert not an.yearly_counts(merged).empty
    assert not an.yearly_counts(merged, "date_added_year").empty
    assert an.growth_periods(an.yearly_counts(merged)).empty    # not enough titles per year


def test_time_series_unavailable_without_dates(other_raw):
    m, _ = clean_and_merge({"Disney+": other_raw})
    assert an.yearly_counts(m, "date_added_year").empty
    assert an.monthly_added_counts(m).empty
    assert ch.monthly_trend(m) is None


def test_insights_and_profiles(merged):
    ins = an.generate_insights(merged)
    assert any("largest catalogue" in t for _, t in ins)
    assert set(an.platform_profiles(merged)) == {"Netflix", "Disney+"}
    assert an.overview_metrics(merged)["total"] == len(merged)


def test_duration_and_seasons(merged):
    assert not an.duration_data(merged).empty and not an.seasons_data(merged).empty


def test_charts_handle_empty_and_data(merged):
    empty = merged.iloc[0:0]
    for fn in (ch.platform_counts, ch.type_by_platform, ch.rating_by_platform, ch.release_hist,
               ch.duration_hist, ch.seasons_bar, ch.monthly_trend, ch.missing_bar):
        assert fn(empty) is None
    assert ch.platform_counts(merged) is not None
    gc = an.multi_value_counts(merged, "genres")
    for fig in (ch.bar_counts(gc), ch.treemap(gc), ch.share_heatmap(gc), ch.single_platform_bar(gc, "Netflix"),
                ch.choropleth(an.multi_value_counts(merged, "country")), ch.year_trend(merged), ch.duration_hist(merged)):
        assert fig is not None
    assert ch.bar_counts(an.multi_value_counts(empty, "genres")) is None


def test_report(merged):
    _, stats = clean_and_merge({"Netflix": merged[merged.platform == "Netflix"].iloc[:0].pipe(lambda d: pd.DataFrame({"title": ["a"]}))})
    secs = rp.build_sections(merged, stats)
    md, html = rp.to_markdown(secs), rp.to_html(secs)
    assert "Key findings" in md and "<table" in html
