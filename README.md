# Q3 Earnings Insight

A research-brief-style dashboard for exploring a company's Q3 reported financial
results from the SEC's [Financial Statement Data Sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets).
Use the interactive Python dashboard or create an Excel report.

> This is an independent project and is not affiliated with or endorsed by
> FactSet or the SEC. The layout takes inspiration from financial research
> briefs; the metrics are calculated from public SEC filings.

## Contents

- [Features](#features)
- [Screenshots and images](#screenshots-and-images)
- [Requirements and installation](#requirements-and-installation)
- [Run the Python dashboard](#run-the-python-dashboard)
- [Create an Excel report](#create-an-excel-report)
- [Choosing a company, year, and SEC dataset](#choosing-a-company-year-and-sec-dataset)
- [Metrics and methodology](#metrics-and-methodology)
- [Project structure](#project-structure)
- [Troubleshooting](#troubleshooting)
- [Tests](#tests)

## Features

- Report-style overview with key metrics and year-over-year comparisons.
- Earnings overview and a quarterly reported-results scorecard.
- Revenue and earnings comparison charts.
- Excel download from the Python app, or direct workbook generation from the
  command line.
- Source, filing, and methodology details alongside the results.

### Important data limitation

The SEC datasets provide filed financial facts. They do **not** provide analyst
consensus estimates, earnings/revenue surprises, forward estimates, guidance,
or valuation multiples. This dashboard does not estimate or label those items
as SEC data.

## Screenshots and images

Put screenshots, diagrams, or other project images in [`docs/images/`](docs/images/).
Use descriptive filenames such as `python-dashboard.png` and
`excel-dashboard.png`. Then add or uncomment the corresponding Markdown below.

<!--
![Python dashboard overview](docs/images/python-dashboard.png)
*Python dashboard showing Q3 key metrics, scorecard, and growth charts.*

![Excel report overview](docs/images/excel-dashboard.png)
*Excel report showing the formatted scorecard and charts.*
-->

To add another image, copy the file into `docs/images/` and add a Markdown
image link:

```markdown
![Short description of image](docs/images/your-image-name.png)
```

Keep image files reasonably sized and avoid including private information in
screenshots (for example, personal contact details).

## Requirements and installation

Requires Python 3.10 or later.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

The SEC requests an identifying `User-Agent` that includes contact information.
The dashboard asks for a contact email when loading data. For the Excel
command-line generator, provide a user-agent with an email either as an
environment variable:

```bash
export SEC_USER_AGENT="Your Name contact=you@example.com"
```

Or pass `--user-agent` directly to the command. Use your own contact details;
the value is sent to SEC with the dataset request.

## Run the Python dashboard

From the repository root, with the virtual environment active:

```bash
streamlit run app.py
```

Open the local URL printed by Streamlit (usually
[http://localhost:8501](http://localhost:8501)).

In the **Select a filing** panel, enter:

1. **Company CIK** — the SEC Central Index Key. Leading zeroes are optional.
2. **Fiscal year** — the fiscal year shown by the issuer's Q3 filing.
3. **SEC dataset period** — the calendar quarter package in which the filing
   was submitted, formatted like `2025q3`.
4. **Contact email** — included in the SEC-identifying User-Agent.

Press **Load Q3 report**. When data is available, the dashboard displays the
company's key metrics, year-over-year scorecard, and charts. Choose **Download
Excel report** to save the same report as an `.xlsx` file.

The form starts with example values. Check that the company, fiscal year, and
dataset period match the filing you want before loading.

## Create an Excel report

The command-line generator writes `q3_earnings_dashboard.xlsx` in the current
directory by default:

```bash
python -m earnings_insight.excel \
  --cik 320193 \
  --year 2025 \
  --dataset-period 2025q3
```

Supply contact information through `SEC_USER_AGENT` as described above, or use:

```bash
python -m earnings_insight.excel \
  --cik 320193 \
  --year 2025 \
  --dataset-period 2025q3 \
  --user-agent "Your Name contact=you@example.com" \
  --output q3_earnings_dashboard.xlsx
```

The workbook contains:

- **Dashboard** — quarterly metrics, comparison columns, highlights, and a
  chart.
- **Quarterly data** — the values used to build the dashboard.
- **Notes** — the SEC filing accession and calculation notes.

## Choosing a company, year, and SEC dataset

SEC dataset periods are **calendar filing quarters**, not company fiscal
quarters. A fiscal Q3 filing might appear in an SEC Q3 or Q4 dataset, depending
on the issuer's fiscal calendar and filing date. For example, a company with a
September fiscal year-end may file its Q3 report during the calendar Q3.

Choose the SEC dataset package that contains the company's Q3 10-Q. The
dashboard then looks for a filing marked fiscal period `Q3` and the selected
fiscal year. The Excel command defaults to `{year}q4`, which is a useful
starting point for many calendar-year companies; pass `--dataset-period` when
the filing is in another package.

CIKs can be found through the SEC's [company search](https://www.sec.gov/edgar/search/).
For example, `320193` is Apple's CIK.

## Metrics and methodology

- Revenue, gross profit, operating income, and net income are sourced from
  quarterly USD facts in the selected Form 10-Q.
- The year-over-year comparison uses the same SEC tag and a prior-year
  reporting date within 45 days of the corresponding quarter-end. Some issuers
  change tags or do not report comparable quarterly facts; those values are
  shown as unavailable.
- Gross, operating, and net margins are derived from profit divided by revenue.
  Margin changes are shown in percentage points.
- The filing lookup prefers an original `10-Q` over a `10-Q/A` amendment.
- Facts with a `coreg` value are excluded to avoid including co-registrant
  figures as consolidated company values.
- SEC company concepts and reporting practices differ. Metrics are not
  available for every company or filing.
- Highlights are descriptive arithmetic, not investment advice.

The dashboard uses the SEC Financial Statement Data Sets' submission and
numeric facts files (`sub.txt` and `num.txt`). Dataset filenames are handled
case-insensitively.

## Project structure

```text
.
├── app.py                       # Streamlit dashboard
├── earnings_insight/
│   ├── analysis.py              # SEC facts to comparable metrics
│   ├── excel.py                 # Excel report generation and CLI
│   └── sec_data.py              # SEC download, ZIP, and filing readers
├── docs/
│   └── images/                  # Add README screenshots and diagrams here
├── tests/
│   └── test_analysis.py         # Analytics, ZIP-reader, and workbook tests
├── requirements.txt
└── README.md
```

## Troubleshooting

### “SEC dataset is missing SUB.txt”

The reader accepts SEC's lowercase `sub.txt` filename as well as uppercase
variants. If this message persists, make sure the selected dataset period is
valid and that the running Streamlit app is using the latest project files;
restart it with `streamlit run app.py` and submit the form again.

### “No Q3 10-Q filing found”

Check the CIK and fiscal year. Also confirm that the selected SEC dataset period
contains the filing—the SEC package quarter can differ from the fiscal quarter.

### Metrics show “N/A”

The selected filing may not report the expected tag, currency, quarterly
duration, or comparable prior-year fact. SEC tags and reporting practices vary
between issuers; unavailable comparisons are not filled with estimates.

### SEC download errors

Check the dataset period format (`YYYYqN`), internet access, and that your
contact email was supplied. SEC package downloads can be large and may take a
little time.

## Tests

Run the unit tests from the repository root:

```bash
python -m unittest discover -s tests -v
```
