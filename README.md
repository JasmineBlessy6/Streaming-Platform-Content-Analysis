# STREAMING INSIGHTS
*Exploratory Data Analysis of Netflix, Disney+ and Amazon Prime Video*

A Python-only Streamlit dashboard that cleans, merges and compares streaming catalogues (Pandas, NumPy, Plotly, custom CSS).
No sample data is generated: if a CSV is missing the app says so and tells you how to upload it.

## Setup on Windows (VS Code, PowerShell)
1. Download and **extract** `Streaming_Platform_EDA_Project.zip` (right-click → Extract All).
2. In VS Code: **File → Open Folder** and choose the extracted `streaming_eda_project` folder.
3. Check Python (3.10+): open the terminal (**Terminal → New Terminal**, PowerShell) and run `py --version`.
   If `py` is not found, use `python --version` and replace `py` with `python` below.
4. Create a virtual environment: `py -m venv .venv`
5. Activate it: `.\.venv\Scripts\Activate.ps1` (the prompt shows `(.venv)`).
   *If PowerShell blocks scripts* ("running scripts is disabled"), skip activation and call the environment's Python directly:
   `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and
   `.\.venv\Scripts\python.exe -m streamlit run app.py`.
   (Or allow scripts for your user only: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)
6. Install packages: `python -m pip install -r requirements.txt`
7. Add the datasets: copy `netflix.csv`, `disney_plus.csv`, `amazon_prime.csv` into `data/` (see `data/README.md`), **or** upload them in the app.
8. Run: `python -m streamlit run app.py`
9. Open the URL printed in the terminal, normally **http://localhost:8501**.
10. Stop with **Ctrl+C** in the terminal. Restart later: open the folder, activate the environment (step 5), run step 8.

## Using the app
Sidebar navigation has 12 sections. The **Filters** panel (platform, type, release year, genre, rating, country) applies to every analysis page;
leave a filter empty to include everything. **Data Upload** replaces files from `data/`. **Reports & Downloads** exports cleaned CSV, filtered CSV,
summary tables and an HTML/Markdown report (for a PDF, open the HTML report in a browser and choose Print → Save as PDF; no extra dependencies needed).

## Tests
`python -m pytest -q` (from the project folder, environment active). Tests use tiny synthetic tables defined in `tests/conftest.py`; they are not app data.

## Project layout
| Path | Purpose |
|---|---|
| `app.py` | Streamlit app: state, filters, 12 pages |
| `src/config.py` | File names, platform colours, titles |
| `src/cleaning.py` | CSV loading, cleaning, merging, statistics |
| `src/analysis.py` | Filters, genre/country splitting, trends, insights |
| `src/charts.py` | Plotly figures (return `None` if data is unavailable) |
| `src/report.py` | HTML / Markdown report |
| `src/ui.py` | CSS loader, hero, KPI cards, empty states |
| `assets/style.css`, `.streamlit/config.toml` | Look and feel |
| `tests/` | pytest suite incl. headless run of every page |

## Customising
* Colours: `PLATFORM_COLORS` in `src/config.py`; page theme in `assets/style.css` and `.streamlit/config.toml`.
* Titles: `APP_TITLE`, `APP_SUBTITLE` in `src/config.py`.
* Chart type: edit the `px.bar`/`px.line` call in `src/charts.py`.
* New platform: add `"Hulu": "hulu.csv"` to `PLATFORMS` and a colour to `PLATFORM_COLORS`. Everything else adapts.

## Troubleshooting
* **`py` / `python` not recognised**: install Python from python.org and tick "Add python.exe to PATH", then reopen the terminal.
* **Activation blocked**: see step 5.
* **`No module named streamlit`**: the environment is not active or packages are not installed; repeat steps 5–6.
* **`No module named src`**: run commands from the project root (the folder containing `app.py`).
* **Port in use**: `python -m streamlit run app.py --server.port 8502`.
* **CSV rejected**: the message names the problem (empty file, not CSV, no `title` column). Re-download the file; ensure it is a real CSV.
* **Charts say data is unavailable**: that file lacks the needed column (e.g. no `date_added`). See Cleaning page → column availability.
* **Fonts look plain**: the Google Fonts import needs internet; the dashboard still works offline.
