"""STREAMING INSIGHTS: Streamlit dashboard. Run with:  python -m streamlit run app.py"""
import pandas as pd
import streamlit as st

from src import analysis as an
from src import charts as ch
from src import report as rp
from src.cleaning import DataLoadError, clean_and_merge, load_csv
from src.config import PLATFORMS, get_data_dir
from src.ui import empty_state, hero, insight_card, kpis, load_css, note, plot, section, table

st.set_page_config(page_title="Streaming Insights", page_icon="🎬", layout="wide")

PAGES = ["🏠 Home", "📤 Data Upload", "🧹 Cleaning & Preprocessing", "⚖️ Platform Comparison",
         "🎭 Genre Analysis", "📈 Time-Series Analysis", "🌍 Geographic Analysis", "📊 Statistical Summary",
         "💡 Key Insights", "🔎 Dataset Explorer", "📥 Reports & Downloads", "ℹ️ About the Project"]
FILTERED = set(PAGES[0:1] + PAGES[3:11])
FILTER_KEYS = ["f_platform", "f_type", "f_year", "f_genre", "f_rating", "f_country"]
ss = st.session_state


# ------------------------------------------------------------------ state
def rebuild() -> None:
    for k in FILTER_KEYS:
        ss.pop(k, None)
    ss.merged, ss.stats, ss.build_error = None, None, None
    if ss.sources:
        try:
            ss.merged, ss.stats = clean_and_merge(ss.sources)
        except DataLoadError as exc:
            ss.build_error = str(exc)


def init_state() -> None:
    if "ready" in ss:
        return
    ss.sources, ss.errors, ss.origin = {}, {}, {}
    load_from_data_folder()
    ss.ready = True


def load_from_data_folder() -> None:
    for platform, fname in PLATFORMS.items():
        path = get_data_dir() / fname
        if path.exists():
            try:
                ss.sources[platform] = load_csv(path)
                ss.origin[platform] = f"data/{fname}"
                ss.errors.pop(platform, None)
            except DataLoadError as exc:
                ss.errors[platform] = f"{fname}: {exc}"
    rebuild()


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")



def require_data():
    if st.session_state.get("merged") is None or st.session_state.merged.empty:
        hero()
        from src.ui import placeholder_kpis

        placeholder_kpis()

        st.info(
            "Your dashboard is ready. Upload your real CSV files "
            "through Data Upload to populate the statistics and charts."
        )

        if st.session_state.get("build_error"):
            st.error(st.session_state.build_error)

        st.stop()

    return st.session_state.merged


# ------------------------------------------------------------------ filters
def reset_filters() -> None:
    for k in FILTER_KEYS:
        ss.pop(k, None)


def sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    with st.sidebar.expander("🎛️ Filters", expanded=False):
        st.caption("Leave a filter empty to include everything.")
        platforms = st.multiselect("Platform", sorted(df["platform"].unique()), key="f_platform")
        types = st.multiselect("Content type", sorted(df["type"].dropna().unique()), key="f_type") if an.has_data(df, "type") else []
        year_range = None
        if an.has_data(df, "release_year"):
            lo, hi = int(df["release_year"].min()), int(df["release_year"].max())
            if lo < hi:
                sel = st.slider("Release year", lo, hi, (lo, hi), key="f_year")
                year_range = None if sel == (lo, hi) else sel
        genres = ratings = countries = []
        if an.has_data(df, "genres"):
            genres = st.multiselect("Genre", sorted(an.explode_column(df, "genres")["value"].unique()), key="f_genre")
        if an.has_data(df, "rating"):
            ratings = st.multiselect("Rating", sorted(df["rating"].dropna().unique()), key="f_rating")
        if an.has_data(df, "country"):
            countries = st.multiselect("Country", sorted(an.explode_column(df, "country")["value"].unique()), key="f_country")
        st.button("Reset filters", on_click=reset_filters)
    out = an.apply_filters(df, platforms, types, year_range, genres, ratings, countries)
    st.sidebar.caption(f"Showing {len(out):,} of {len(df):,} titles")
    return out


# ------------------------------------------------------------------ pages
def page_home(df, full):
    hero()
    st.markdown("This dashboard cleans, merges and compares the catalogues of **Netflix**, **Disney+** and **Amazon Prime Video**. "
                "Use the sidebar to move between sections and the filters to focus on a platform, genre, country or period. "
                "Every number and chart is calculated from the files you load. Nothing is sample data.")
    m = an.overview_metrics(df)
    kpis([("Titles", f"{m['total']:,}", ""), ("Movies", f"{m['movies']:,}", ""), ("TV shows", f"{m['tv_shows']:,}", ""),
          ("Platforms", m["platforms"], ""), ("Unique genres", m["genres"], ""), ("Countries", m["countries"], ""),
          ("Release years", f"{m['year_min']}–{m['year_max']}" if m["year_min"] else "n/a", ""),
          ("Missing cells", f"{m['missing_pct']}%", "in key columns"),
          ("Possible duplicate titles", m["potential_dups"], "same title, type, year")])
    c1, c2 = st.columns(2)
    with c1:
        plot(ch.platform_counts(df), "home_counts")
    with c2:
        plot(ch.type_by_platform(df), "home_type", "Content type is not available in the loaded data.")
    st.subheader("Dataset preview")
    q = st.text_input("Search titles, cast or director", key="home_q")
    prev = df
    if q:
        mask = pd.Series(False, index=df.index)
        for c in ("title", "director", "cast"):
            mask |= df[c].astype("string").str.contains(q, case=False, na=False, regex=False)
        prev = df[mask]
    table(prev.drop(columns=["description"]).head(200))
    st.caption(f"Showing up to 200 of {len(prev):,} matching rows. Use 'Dataset Explorer' for the full table.")


def page_upload():
    section("Data upload", "Add the three catalogue CSV files. Uploads replace files found in the data/ folder.")
    st.markdown("Expected files: " + ", ".join(f"`{f}`" for f in PLATFORMS.values()) +
                f". Folder in use: `{get_data_dir()}`")
    uploads = {}
    cols = st.columns(3)
    for col, (platform, fname) in zip(cols, PLATFORMS.items()):
        with col:
            st.subheader(platform)
            origin = ss.origin.get(platform)
            st.caption(f"Loaded from {origin}" if origin else "Not loaded")
            if platform in ss.errors:
                st.error(ss.errors[platform])
            uploads[platform] = st.file_uploader(f"Upload {fname}", type="csv", key=f"up_{platform}")
    c1, c2, _ = st.columns([1, 1, 2])
    if c1.button("Process uploaded files", type="primary"):
        with st.spinner("Reading and cleaning files..."):
            for platform, up in uploads.items():
                if up is None:
                    continue
                try:
                    ss.sources[platform] = load_csv(up)
                    ss.origin[platform] = f"upload: {up.name}"
                    ss.errors.pop(platform, None)
                except DataLoadError as exc:
                    ss.errors[platform] = f"{up.name}: {exc}"
            rebuild()
        st.rerun()
    if c2.button("Reload data/ folder"):
        ss.sources, ss.origin = {}, {}
        load_from_data_folder()
        st.rerun()
    if ss.get("build_error"):
        st.error(ss.build_error)
    if ss.get("merged") is not None:
        st.success(f"{len(ss.merged):,} records loaded from {len(ss.sources)} platform(s): " + ", ".join(ss.sources))
        missing = [p for p in PLATFORMS if p not in ss.sources]
        if missing:
            note("Missing: " + ", ".join(missing) + ". Comparisons will only include the loaded platforms.")
    else:
        empty_state("Upload at least one CSV and click 'Process uploaded files'.")


def page_cleaning():
    section("Cleaning & preprocessing", "What was loaded, removed, corrected and kept.")
    if ss.get("merged") is None:
        require_data()
    stats, merged = ss.stats, ss.merged
    t = stats["totals"]
    kpis([("Records loaded", f"{t['rows_loaded']:,}", ""), ("Exact duplicates removed", f"{t['exact_duplicates_removed']:,}", ""),
          ("Values corrected", f"{t['corrected_total']:,}", ""), ("Records retained", f"{t['rows_retained']:,}", "")])
    table(rp.quality_table(stats))
    for p, s in stats["platforms"].items():
        with st.expander(f"{p}: details"):
            c = s["corrections"]
            st.write({
                "Types standardised": c["type_standardized"], "Types inferred from duration": c["type_inferred"],
                "Runtimes moved from rating to duration": c["rating_moved_from_duration"],
                "Ratings standardised": c["ratings_standardized"], "Dates parsed": c["dates_parsed"],
                "Invalid release years cleared": c["invalid_years_removed"],
                "Country lists normalised": c["countries_normalized"], "Genre lists normalised": c["genres_normalized"]})
            if s["columns_missing"]:
                st.warning("Columns not in this file (related analyses are unavailable): " + ", ".join(s["columns_missing"]))
            if s["columns_ignored"]:
                st.caption("Extra columns ignored: " + ", ".join(s["columns_ignored"]))
            b, a = st.columns(2)
            b.markdown("**Missing values before**")
            b.dataframe(pd.Series(s["missing_before"], name="missing").to_frame())
            a.markdown("**Missing values after**")
            a.dataframe(pd.Series(s["missing_after"], name="missing").to_frame())
    st.subheader("Merged dataset")
    avail = merged.groupby("platform")[[c for c in ["type", "country", "date_added", "release_year", "rating", "duration_minutes", "seasons", "genres"]]].apply(
        lambda g: (g.notna().mean() * 100).round(1)).reset_index()
    st.caption("Share of records with a value, per column (0 means that analysis is unavailable for the platform).")
    table(avail)
    plot(ch.missing_bar(merged), "clean_missing")
    st.download_button("⬇️ Download cleaned merged CSV", csv_bytes(merged), "streaming_cleaned_merged.csv", "text/csv")


def page_platforms(df):
    section("Platform comparison", "Size, content mix, ratings, release years and countries side by side.")
    table(an.platform_summary(df))
    c1, c2 = st.columns(2)
    with c1:
        plot(ch.platform_counts(df), "pc_counts")
    with c2:
        plot(ch.type_by_platform(df, pct=st.toggle("Show as % of platform", key="pc_pct")), "pc_type")
    plot(ch.rating_by_platform(df), "pc_rating", "Ratings are not available.")
    plot(ch.rating_group_by_platform(df), "pc_group", "Ratings are not available.")
    c1, c2 = st.columns(2)
    with c1:
        plot(ch.release_hist(df), "pc_hist", "Release years are not available.")
    with c2:
        plot(ch.release_box(df), "pc_box", "Release years are not available.")
    plot(ch.bar_counts(an.multi_value_counts(df, "country"), 10, "Top countries", "Country"), "pc_country", "Country data is not available.")
    st.subheader("What the data says about each platform")
    cols = st.columns(max(1, df["platform"].nunique()))
    for col, (p, bullets) in zip(cols, an.platform_profiles(df).items()):
        with col:
            st.markdown(f"**{p}**")
            for b in bullets:
                st.markdown(f"- {b}")


def page_genres(df):
    section("Genre analysis", "Multi-genre titles are split so every genre is counted once per title.")
    gc = an.multi_value_counts(df, "genres")
    if gc.empty:
        empty_state("No genre information in the selected data.")
        return
    n = st.slider("Genres to show", 5, 20, 10, key="g_n")
    t1, t2, t3, t4 = st.tabs(["Overall", "Top per platform", "Treemap", "Compare platforms"])
    with t1:
        plot(ch.bar_counts(gc, n, f"Top {n} genres across platforms", "Genre"), "g_overall")
    with t2:
        plats = sorted(gc["platform"].unique())
        for col, p in zip(st.columns(len(plats)), plats):
            with col:
                plot(ch.single_platform_bar(gc, p, n), f"g_{p}")
    with t3:
        plot(ch.treemap(gc, n), "g_tree")
    with t4:
        plot(ch.share_heatmap(gc, max(n, 10)), "g_heat")
        st.markdown("**Genres that dominate each platform** (share of its titles vs. the other platforms' average)")
        dom = an.genre_dominance(gc, 5)
        if dom.empty:
            note("Select at least two platforms to compare genre preferences.")
        else:
            table(dom)
    st.download_button("⬇️ Genre counts (CSV)", csv_bytes(gc), "genre_counts.csv", "text/csv")


def page_time(df):
    section("Time-series analysis", "Release year is when a title was made. Date added is when the platform listed it. They tell different stories.")
    t1, t2 = st.tabs(["By release year", "By date added to platform"])
    with t1:
        cum = st.toggle("Cumulative", key="ts_cum1")
        plot(ch.year_trend(df, "release_year", "Titles by release year", cum), "ts_rel", "Release years are not available.")
        g = an.growth_periods(an.yearly_counts(df, "release_year"))
        if not g.empty:
            st.markdown("**Largest year-over-year changes** (years with at least 10 titles the year before)")
            table(g)
    with t2:
        missing = [p for p in df["platform"].unique() if p not in an.platforms_with(df, "date_added")]
        if not an.has_data(df, "date_added"):
            empty_state("None of the loaded files has a usable date_added column, so platform-addition trends are unavailable.")
        else:
            if missing:
                note("No date_added data for: " + ", ".join(missing) + ". They are left out of these charts.")
            cum = st.toggle("Cumulative", key="ts_cum2")
            plot(ch.year_trend(df, "date_added_year", "Titles added per year", cum), "ts_add")
            plot(ch.monthly_trend(df), "ts_month")
            plot(ch.month_of_year(df), "ts_moy")
            g = an.growth_periods(an.yearly_counts(df, "date_added_year"))
            if not g.empty:
                table(g)


def page_geo(df):
    section("Geographic analysis", "Titles with several countries count once for each country.")
    cc = an.multi_value_counts(df, "country")
    if cc.empty:
        empty_state("No country information in the selected data.")
        return
    n = st.slider("Countries to show", 5, 25, 10, key="geo_n")
    plot(ch.bar_counts(cc, n, f"Top {n} countries", "Country"), "geo_bar")
    sel = st.selectbox("Map platform", ["All"] + sorted(cc["platform"].unique()), key="geo_sel")
    plot(ch.choropleth(cc if sel == "All" else cc[cc["platform"] == sel]), "geo_map")
    st.caption("Countries are matched to the map by name; names Plotly does not recognise are not drawn but remain in the bar chart.")
    pv = cc.pivot_table(index="value", columns="platform", values="share_pct", fill_value=0).round(1)
    pv["total"] = cc.groupby("value")["count"].sum()
    st.markdown("**Share of each platform's titles by country (%)**")
    table(pv.sort_values("total", ascending=False).head(n).reset_index().rename(columns={"value": "country"}))


def page_stats(df):
    section("Statistical summary", "Descriptive statistics, data quality and runtime/season distributions.")
    num = [c for c in ["release_year", "duration_minutes", "seasons", "date_added_year"] if an.has_data(df, c)]
    if num:
        st.markdown("**Numeric columns by platform**")
        d = df.assign(**{c: df[c].astype(float) for c in num}).groupby("platform")[num].describe().T
        d.columns = [str(c) for c in d.columns]
        st.dataframe(d.round(2))
    cat = [c for c in ["type", "rating", "rating_group"] if an.has_data(df, c)]
    if cat:
        col = st.selectbox("Frequency table for", cat, key="st_cat")
        table(pd.crosstab(df[col], df["platform"]).reset_index())
    plot(ch.missing_bar(df), "st_missing")
    c1, c2 = st.columns(2)
    with c1:
        plot(ch.duration_hist(df), "st_dur", "No valid movie runtimes in the selection.")
    with c2:
        plot(ch.seasons_bar(df), "st_seasons", "No season counts in the selection.")


def page_insights(df):
    section("Key insights", "Findings are computed from the current selection. They describe the catalogues, not company intentions.")
    ins = an.generate_insights(df)
    if not ins:
        empty_state("Not enough data to generate findings.")
    for c, t in ins:
        insight_card(c, t)
    note("These patterns are associations in catalogue data. They suggest differences in content mix but do not prove strategy.")


def page_explorer(df):
    section("Dataset explorer", "Search, choose columns and download exactly what you see.")
    q = st.text_input("Search text (title, director, cast, description)", key="ex_q")
    cols = st.multiselect("Columns", list(df.columns), default=[c for c in df.columns if c != "description"], key="ex_cols")
    out = df
    if q:
        mask = pd.Series(False, index=df.index)
        for c in ("title", "director", "cast", "description"):
            mask |= df[c].astype("string").str.contains(q, case=False, na=False, regex=False)
        out = df[mask]
    if out.empty:
        empty_state("No rows match your search and filters.")
        return
    st.caption(f"{len(out):,} rows. Showing the first 2,000.")
    table(out[cols].head(2000) if cols else out.head(2000))
    st.download_button("⬇️ Download these rows (CSV)", csv_bytes(out[cols] if cols else out), "filtered_titles.csv", "text/csv")


def page_downloads(df, full):
    section("Reports & downloads", "Cleaned data, filtered data, summary tables and an EDA report.")
    c1, c2 = st.columns(2)
    c1.download_button("⬇️ Cleaned merged dataset (all rows)", csv_bytes(full), "streaming_cleaned_merged.csv", "text/csv")
    c2.download_button("⬇️ Filtered dataset (current filters)", csv_bytes(df), "streaming_filtered.csv", "text/csv")
    st.subheader("Summary tables")
    tables = {"Platform summary": an.platform_summary(df), "Genre counts": an.multi_value_counts(df, "genres"),
              "Country counts": an.multi_value_counts(df, "country"), "Titles by release year": an.yearly_counts(df),
              "Titles by year added": an.yearly_counts(df, "date_added_year")}
    for name, t in tables.items():
        if t.empty:
            st.caption(f"{name}: not available for this data.")
        else:
            st.download_button(f"⬇️ {name} (CSV)", csv_bytes(t), name.lower().replace(" ", "_") + ".csv", "text/csv", key=f"dl_{name}")
    st.subheader("EDA summary report")
    st.caption("Built from the current filters. Open the HTML file in a browser and use Print → Save as PDF if you need a PDF.")
    secs = rp.build_sections(df, ss.get("stats"), "Filters applied." if len(df) < len(full) else "")
    c1, c2 = st.columns(2)
    c1.download_button("⬇️ Report (HTML)", rp.to_html(secs), "eda_report.html", "text/html")
    c2.download_button("⬇️ Report (Markdown)", rp.to_markdown(secs), "eda_report.md", "text/markdown")


def page_about():
    section("About the project")
    st.markdown("""
**Streaming Insights** compares the catalogues of Netflix, Disney+ and Amazon Prime Video using Python, Pandas and Plotly.

**Pipeline:** load CSVs → standardise columns → fix runtimes stored in `rating` → normalise types, ratings, dates, years, countries and genres →
remove exact duplicates → add a `platform` column → merge → filter → analyse and chart.

**Limits:** catalogue data shows what is listed, not viewing, revenue or licensing. `date_added` records when a title was listed, which may differ from
its availability. Insights describe patterns in the data and are not claims about company strategy.

**Stack:** Python, Streamlit, Pandas, NumPy, Plotly, custom CSS.
""")


# ------------------------------------------------------------------ main
init_state()
load_css()
st.sidebar.markdown("<div class='brand'>🎬 Streaming Insights</div>", unsafe_allow_html=True)
page = st.sidebar.radio("Navigate", PAGES, key="nav", label_visibility="collapsed")

if page == "📤 Data Upload":
    page_upload()
elif page == "ℹ️ About the Project":
    page_about()
elif page == "🧹 Cleaning & Preprocessing":
    page_cleaning()
else:
    full = require_data()
    filtered = sidebar_filters(full)
    if filtered.empty:
        empty_state("No titles match the current filters. Use 'Reset filters' in the sidebar.")
        st.stop()
    {"🏠 Home": lambda: page_home(filtered, full),
     "⚖️ Platform Comparison": lambda: page_platforms(filtered),
     "🎭 Genre Analysis": lambda: page_genres(filtered),
     "📈 Time-Series Analysis": lambda: page_time(filtered),
     "🌍 Geographic Analysis": lambda: page_geo(filtered),
     "📊 Statistical Summary": lambda: page_stats(filtered),
     "💡 Key Insights": lambda: page_insights(filtered),
     "🔎 Dataset Explorer": lambda: page_explorer(filtered),
     "📥 Reports & Downloads": lambda: page_downloads(filtered, full)}[page]()
