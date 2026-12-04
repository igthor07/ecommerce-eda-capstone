# E-Commerce EDA Capstone

Exploratory data analysis of e-commerce transactions for 2022–2024, covering data quality, returns, delivery performance, payment methods, regional performance, product categories, customer segments, seasonality and anomalies.

## Project overview

The merged notebook contains the team’s analysis and saved outputs. Its base cleaning pipeline reports 2,030,000 input rows, 30,000 exact duplicates removed, 2,000,000 retained rows, 33 output columns and 11 of 11 listed validation checks passed. These checks do not establish that every business field is valid.

## Repository layout

| Path | Purpose |
|---|---|
| [notebooks/capstone-eda.ipynb](notebooks/capstone-eda.ipynb) | Original merged notebook, renamed to match the submission checklist |
| [data/](data/) | Local dataset instructions; large CSVs excluded |
| [scripts/data_cleaning.py](scripts/data_cleaning.py) | Modular command-line base cleaning pipeline |
| [scripts/export_visualizations.py](scripts/export_visualizations.py) | Extract saved notebook PNG charts |
| [reports/](reports/) | PDF reports and data-quality CSVs |
| [visualizations/](visualizations/) | Standalone charts grouped by analysis section |
| [tests/](tests/) | Deterministic smoke tests |

## Setup and reproduction

Use Python 3.10+ (3.12 recommended) from the repository root.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux / WSL: source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/data_cleaning.py
python -m unittest discover -s tests
python scripts/export_visualizations.py
```

Place the authorized raw CSV at `data/ecommerce-transactions-raw.csv` first. The script writes the cleaned dataset and new audit CSVs to the local data directory without replacing the checked-in historical reports. Use `--help` to set input/output paths. No random sampling is used in the cleaning script; its tests use fixed data.

The original merged notebook uses multiple contributor data sources, Colab-specific paths and a Windows-specific path in historical cells. Update those paths before executing. The cleaning script covers the base pipeline, not all contributor-specific alternatives. Default parsing reproduces the notebook's mixed/day-first behavior; `--iso-first` is an alternative requiring fresh analysis and reports. Full-dataset execution of the new script is not established.

## Reports

- [Data Cleaning Report (3 pages)](reports/01_data_cleaning_report.pdf)
- [Exploratory Data Analysis Report (6 pages)](reports/02_eda_report.pdf)
- [Executive Summary (1 page)](reports/03_executive_summary.pdf)
- [Cleaning log](reports/cleaning_log.csv), [missing values](reports/missing_value_comparison.csv), [outliers](reports/outlier_comparison.csv), [validation checks](reports/validation_summary.csv).

## Selected saved results

- Overall return rate: 15.03%; state vs return chi-square p-value 0.3084 (not significant at 5%).
- Maharashtra leads Section D gross revenue at 15.03%; Maharashtra and Delhi together account for 27.04% (not the assignment's suggested 52%).
- Estimated gross annual COD handling savings: Rs. 8.35–16.69 lakh if 20% of eligible COD transactions shift to UPI under the stated Rs. 50–100 cost assumption. Net savings are not verified.
- Annual revenue in Section G is approximately flat: -0.17% in 2023 and +0.34% in 2024.

## Limitations and submission status

The saved notebook outputs were not independently rerun for the reports. Sections B/H contain inconsistent dataset references and saved commentary; delivery and return-duration metrics require reconciliation. Section D uses separate cleaning, E excludes the fixed GST multiplier, and F uses a contributor workflow with raw-data ancestry. Do not combine their metrics into one verified KPI. Dates, tax and refunds require further checks. D6 (opportunity states) and G5 (return seasonality) are marked pending in the notebook. The cleaned CSV was reported exported at 477.92 MB but is not included here; obtain it from the authorized dataset source or recreate locally.

The project is an academic team capstone; contributor credit should be finalized by the team. No dataset license or public redistribution permission is assumed.
