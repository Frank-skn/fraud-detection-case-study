# GeoTech Fraud Detection — Intern Case Study

## Overview

This repository contains an evidence-based analysis of the fictional GeoTech Account Takeover case study. The work is organized into three parts:

- **Part 1 — Evidence analysis:** data-quality validation, geospatial/travel analysis, shared-device and shared-IP analysis, transaction-pattern review, transaction-level assessments, and a SQL query for cross-customer devices.
- **Part 2 — Detection design:** comparison of two candidate rules under a fixed analyst-review capacity and a Python signal for cross-account shared devices.
- **Part 3 — AI investigation agent:** a design-only proposal for an evidence-grounded dispute-triage agent. No LLM, API key, or running agent is required.

All names and transaction records are fictional and are used only for this case study.

## Repository structure

```text
geotech-fraud-detection/
├── data/
│   ├── customers.csv
│   └── transactions.csv
├── docs/
├── outputs/
│   ├── data_quality_report.csv
│   ├── data_quality_results.csv
│   ├── shared_devices.csv
│   ├── shared_entities.csv
│   ├── shared_ips.csv
│   ├── transaction_analysis.csv
│   ├── transaction_patterns.csv
│   └── travel_metrics.csv
├── src/
│   ├── part1_evidence/
│   │   ├── analysis.py
│   │   └── part1_evidence_analysis.ipynb
│   └── part2_detection/
│       └── part2_detection.py
├── tests/
│   └── test_part2_detection.py
├── analysis.md
├── part2_analysis.md
├── part3_agent_design.md
├── README.md
└── requirements.txt
```

`outputs/` contains generated analysis files. If the notebook is rerun, these files may be regenerated.

## Requirements

- Python 3.10 or later
- pandas
- Jupyter Notebook
- pytest

Install dependencies from the repository root:

```bash
python -m venv .venv
```

Activate the environment:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Install packages:

```bash
python -m pip install -r requirements.txt
```

If `requirements.txt` is not present yet, create it with:

```text
pandas>=2.0
jupyter>=1.0
pytest>=7.0
```

## Run Part 1 — Evidence analysis

From the repository root:

```bash
jupyter notebook
```

Open:

```text
src/part1_evidence/part1_evidence_analysis.ipynb
```

Run all cells from top to bottom. The notebook reads the source CSV files from `data/` and writes analytical outputs to `outputs/`.

The notebook expects the project-root layout shown above. In the setup cell, the data and output paths should be:

```python
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
```

## Run Part 2 — Shared-device detection

The detection function is:

```python
from src.part2_detection.part2_detection import (
    flag_cross_account_shared_devices,
)
```

It accepts a pandas DataFrame containing `transaction_id`, `customer`, and `device_id`, and returns a copy with:

- `device_customer_count`: number of distinct customers associated with the device;
- `shared_device_flag`: `True` when a valid device is associated with more than one distinct customer.

Run the unit tests from the repository root:

```bash
python -m pytest -q
```

The tests cover cross-account device sharing, repeated use by one customer, missing/blank values, whitespace normalization, missing required columns, and input immutability.

## SQL — Devices used by multiple customers

The following query is compatible with DuckDB and SQLite:

```sql
SELECT
    device_id,
    COUNT(DISTINCT customer) AS customer_count,
    COUNT(*) AS transaction_count
FROM transactions
WHERE device_id IS NOT NULL
  AND TRIM(device_id) <> ''
  AND customer IS NOT NULL
  AND TRIM(customer) <> ''
GROUP BY device_id
HAVING COUNT(DISTINCT customer) > 1
ORDER BY customer_count DESC, transaction_count DESC;
```

## Key analytical outputs

- `data_quality_report.csv`: summary of data-quality checks.
- `transaction_analysis.csv`: transaction-level travel and pattern indicators.
- `shared_entities.csv`: shared device/IP evidence.
- Other CSV files in `outputs/` provide focused intermediate results.

## Important interpretation notes

- A suspicious indicator is not proof of fraud.
- Invalid latitude or IP values are data-quality issues and should not be treated as fraud evidence by themselves.
- Implied travel speed is a heuristic based on consecutive recorded locations and timestamps; it does not establish the customer's physical movement.
- Shared devices and IP addresses may have legitimate explanations.
- The `can't tell` verdict is retained when the available evidence does not justify a fraud or legitimate classification.

## AI-use statement

AI assistance was used to support code review, clarify analytical concepts, and improve the organization and wording of the written analysis. The transaction data, calculations, and outputs were checked against the supplied CSV files and executable code. I did not accept the assumption that unusual travel speed or a shared device proves fraud; these are investigation signals only, and the final assessments remain `can't tell` where direct evidence is insufficient.
