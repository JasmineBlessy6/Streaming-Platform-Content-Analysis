"""Builds the downloadable EDA summary report (Markdown and standalone HTML)."""
from __future__ import annotations

import html
from datetime import datetime

import pandas as pd

from . import analysis as an


def _md_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No data._"
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |")
    return "\n".join(lines)


def quality_table(stats: dict) -> pd.DataFrame:
    rows = []
    for p, s in stats["platforms"].items():
        rows.append({"Platform": p, "Loaded": s["rows_loaded"], "Duplicates removed": s["exact_duplicates_removed"],
                     "Values corrected": s["corrected_total"], "Retained": s["rows_retained"],
                     "Possible duplicate titles (kept)": s["potential_duplicate_titles"]})
    return pd.DataFrame(rows)


def build_sections(df: pd.DataFrame, stats: dict | None, scope: str = "") -> list[tuple[str, list, list]]:
    """Return [(heading, paragraphs, tables)]."""
    secs = []
    secs.append(("Scope", [f"{len(df):,} titles across {df['platform'].nunique()} platform(s). {scope}".strip()], []))
    if stats:
        t = stats["totals"]
        secs.append(("Data quality", [f"Loaded {t['rows_loaded']:,} rows, removed {t['exact_duplicates_removed']:,} exact duplicates, "
                                      f"corrected {t['corrected_total']:,} values, retained {t['rows_retained']:,} rows."],
                     [quality_table(stats)]))
    secs.append(("Platform summary", [], [an.platform_summary(df)]))
    ins = an.generate_insights(df)
    secs.append(("Key findings", [f"{c}: {t}" for c, t in ins] or ["Not enough data for findings."], []))
    gc = an.multi_value_counts(df, "genres")
    tg = an.top_n(gc, 5)
    cc = an.top_n(an.multi_value_counts(df, "country"), 5)
    tables = []
    if not tg.empty:
        tables.append(tg.assign(share_pct=tg["share_pct"].round(1)).rename(columns={"value": "genre"}))
    if not cc.empty:
        tables.append(cc.assign(share_pct=cc["share_pct"].round(1)).rename(columns={"value": "country"}))
    secs.append(("Top genres and countries", [], tables))
    secs.append(("Chart summaries", an.chart_summaries(df) or ["No chart data available."], []))
    return secs


def to_markdown(sections, title="Streaming Insights: EDA summary report") -> str:
    out = [f"# {title}", f"_Generated {datetime.now():%Y-%m-%d %H:%M}_", ""]
    for h, paras, tables in sections:
        out += [f"## {h}", ""]
        out += [f"- {p}" if len(paras) > 1 else p for p in paras]
        for t in tables:
            out += ["", _md_table(t)]
        out.append("")
    return "\n".join(out)


def to_html(sections, title="Streaming Insights: EDA summary report") -> str:
    css = ("body{font-family:Segoe UI,Arial,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#1b2038}"
           "h1{color:#4b2fb5}h2{border-bottom:2px solid #8b5cf6;padding-bottom:4px}"
           "table{border-collapse:collapse;margin:1rem 0;width:100%}th,td{border:1px solid #ccd;padding:6px 10px;text-align:left}"
           "th{background:#efeaff}")
    body = [f"<h1>{html.escape(title)}</h1><p><em>Generated {datetime.now():%Y-%m-%d %H:%M}</em></p>"]
    for h, paras, tables in sections:
        body.append(f"<h2>{html.escape(h)}</h2>")
        if len(paras) > 1:
            body.append("<ul>" + "".join(f"<li>{html.escape(p)}</li>" for p in paras) + "</ul>")
        else:
            body += [f"<p>{html.escape(p)}</p>" for p in paras]
        for t in tables:
            body.append(t.to_html(index=False, border=0) if not t.empty else "<p><em>No data.</em></p>")
    return f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title><style>{css}</style></head><body>{''.join(body)}</body></html>"
