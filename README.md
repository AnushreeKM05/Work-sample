# Student Job Board Application Analysis (Jul–Sep 2026)

## Contents
- `job-board-applications.csv`: Raw input dataset (1,206 rows).
- `analysis.py`: Dependency-free Python 3 script that cleans the data, prints all metrics, exports the cleaned CSV, and generates the chart.
- `cleaned-job-board-applications.csv`: Cleaned dataset (1,200 unique rows).
- `chart.svg`: Two-panel visualization answering Question 1 (overall and role-category hires per 100 applications by source).
- `manager_note.md`: ~215-word summary note for the planning meeting.

## How to Reproduce
Run with any Python 3.10+ installation (no third-party packages required):

```bash
python analysis.py
```

## Data Cleaning Performed
1. **Exact duplicates removed (6 rows):** `A100972`, `A101102`, `A100497`, `A100227`, `A101161`, and `A100274` appeared twice with identical values, reducing 1,206 rows to 1,200 unique applications.
2. **`work_mode` standardized (9 rows):** Normalized `On-site` (4), `Hybrid` (3), and `Remote` (2) to `on_site`, `hybrid`, and `remote`.
3. **Missing `source` handled (15 rows):** Filled blank `source` values with `unknown` (0 hires, 0% hire rate).
