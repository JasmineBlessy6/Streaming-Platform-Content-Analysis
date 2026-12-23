"""Central configuration: file names, colours and paths. Edit here to rebrand."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def get_data_dir() -> Path:
    """Folder that holds the three CSV files (override with STREAMING_EDA_DATA_DIR)."""
    return Path(os.environ.get("STREAMING_EDA_DATA_DIR", BASE_DIR / "data"))


# platform display name -> expected CSV file name inside data/
PLATFORMS = {
    "Netflix": "netflix.csv",
    "Disney+": "disney_plus.csv",
    "Amazon Prime": "amazon_prime.csv",
}

# One colour per platform, used by every chart.
PLATFORM_COLORS = {
    "Netflix": "#F2546B",
    "Disney+": "#8B5CF6",
    "Amazon Prime": "#22D3EE",
}

APP_TITLE = "STREAMING INSIGHTS"
APP_SUBTITLE = "Exploratory Data Analysis of Netflix, Disney+ and Amazon Prime Video"
