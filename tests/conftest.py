import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def make_raw(kind="netflix"):
    """Tiny synthetic frames used ONLY for tests (never shipped as app data)."""
    if kind == "netflix":
        return pd.DataFrame({
            "show_id": ["s1", "s2", "s3", "s4", "s4"],
            "type": ["Movie", "TV Show", "Movie", "movie", "movie"],
            "title": ["A", "B", "C", "D", "D"],
            "country": ["United States, India", "Japan,", "USA", None, None],
            "date_added": [" September 25, 2021", "January 1, 2019", None, "bad date", "bad date"],
            "release_year": ["2020", "2018", "1800", "2015", "2015"],
            "rating": ["PG-13", "TV-MA", "74 min", "TVMA", "TVMA"],
            "duration": ["90 min", "2 Seasons", None, "100 min", "100 min"],
            "listed_in": ["Dramas, Comedies", "Anime Series", "Comedies", "Dramas", "Dramas"],
        })
    return pd.DataFrame({  # different schema: no country/date_added/rating
        "Title": ["X", "Y", "Z"], "Type": ["Movie", "TV Show", "Movie"],
        "Release Year": ["2019", "2021", "2005"], "Genre": ["Drama, Action", "Drama", "Action"],
        "Runtime": ["1h 30m", "3 Seasons", "88 min"],
    })


@pytest.fixture
def netflix_raw():
    return make_raw("netflix")


@pytest.fixture
def other_raw():
    return make_raw("other")


@pytest.fixture
def merged(netflix_raw, other_raw):
    from src.cleaning import clean_and_merge
    m, _ = clean_and_merge({"Netflix": netflix_raw, "Disney+": other_raw})
    return m
