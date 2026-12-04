# Data

Place the original authorized file at:

- `data/ecommerce-transactions-raw.csv`

Run from the repository root:

```bash
python scripts/data_cleaning.py
```

Outputs:

- `data/ecommerce-transactions-cleaned.csv`
- `data/generated_reports/` (fresh audit CSVs)

The saved notebook reports 2,030,000 original rows, 2,000,000 cleaned rows and 33 cleaned columns; it recorded a 477.92 MB cleaned CSV. The actual source CSV is not stored in GitHub and these counts are not independently revalidated. Obtain the dataset from the course/team authorized source. No external download URL or license has been supplied. Do not publish raw customer-level records without permission. Contributor CSVs used in notebook sections B/H and E must also be supplied for exact reproduction.
