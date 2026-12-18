# LGPS sector review, 2016-17 to 2024-25

The Local Government Pension Scheme pays the pensions of council and other public sector staff in England and Wales. It
is run as 87 separate funds, each with its own investments, and every year each fund sends the government the same set
of figures (the SF3 return). This project turns nine years of those returns into one tested dataset and a 13-page
written review of how the scheme has changed since 2016.

[Read the report (PDF)](report/LGPS_sector_review_2016-17_to_2024-25.pdf)

| | |
|---|---|
| ![Cover](report/preview-01.png) | ![Summary page](report/preview-02.png) |

It uses Python (pandas and openpyxl) for the ingest, dbt with DuckDB for the SQL models and tests, pytest, matplotlib
and ReportLab for the report, and GitHub Actions to run everything on each push.

## What it found

- The scheme grew from £214bn to £402bn between April 2016 and March 2025, almost all of it from investment returns.
  The implied return after costs works out at about 7.2% a year.
- It now pays out more to members than it collects from them. In 2024-25 benefits of £15.4bn were higher than
  contributions of £13.3bn, and 61 of the 87 funds had negative cash flow from members, up from 42 of 89 in 2016-17.
- Investment income covers that gap 3.4 times over. Funds received £7.0bn of investment income in 2024-25, so they
  can pay pensions without having to sell assets at a bad time.
- Pensioners outnumber contributing members for the first time in this data.
- Costs went up from 44 to 58 basis points of assets, and bigger funds are not noticeably cheaper (the rank correlation
  between size and cost is -0.12).
- Employer contributions jump in the first year of each three-year valuation cycle, so a single year's cash flow can
  give the wrong impression.

The report goes through each of these with charts and tables, names the funds that stand out and explains what the
figures can and can't tell you.

## How it works

```
gov.uk spreadsheets (9 years, 2 layouts)
  -> scripts/ingest.py           one tidy table: fund, year, measure, value
  -> data/processed/lgps_sf3_tidy.csv
  -> dbt (DuckDB)                staging -> intermediate -> marts, with tests
  -> scripts/build_report.py     charts and the PDF, every number read from the marts
```

The government publishes each year's returns as a spreadsheet, and the layout changed in 2023-24. The header row also
moves between years within the same layout, so `scripts/ingest.py` finds each table by searching for its "Local
Authority" header and reads everything relative to that, with no hard-coded cell positions.

dbt builds the models in three layers:

| Model | What it is |
|---|---|
| `stg_sf3__tidy` | Every value as published, one row per fund, year and measure |
| `int_fund_year_pivoted` | One row per fund per year, 23 measures as named columns |
| `fct_fund_year` | The analysis table: net member cash flow, implied net return, cost in basis points, income yield, maturity, size band |
| `fct_sector_year` | Sector totals and the spread across funds (quartiles), summed from individual funds |

Every model and column is described in the YAML file next to it. A small macro (`safe_divide`) stops ratios failing
when the denominator is zero, and a custom generic test (`within_range`) checks that values stay within sensible bounds.

`scripts/build_report.py` draws the charts and builds the PDF. None of the numbers in the text are typed in by hand;
they are read from the marts when the report is built, and `report/key_figures.json` stores the headline figures so
that the tests can check them.

## Data checks

GitHub Actions runs these on every push and pull request.

| Check | Result |
|---|---|
| Sum of individual funds against the government's published England and Wales total, for every year and measure (207 checks, 0.1% tolerance) | All pass |
| Income lines add up to total income, and expenditure lines to total expenditure, for every fund and year | All pass |
| One row per fund per year; no negative assets, contributions, benefits or members; costs between 0 and 200bps | All pass |
| Each fund's opening value equals its closing value the year before | 37 of 690 differ, which are flagged as a warning and listed in the report |
| Implied returns within -30% to +45% | Warns if not; none outside |
| The return calculation, recalculated independently in pandas (pytest) | Matches |
| The ingest script finds headers wherever they sit (pytest, on test spreadsheets) | Pass |

## Run it

You'll need Python 3.12.

```bash
pip install -r requirements.txt
export DBT_PROFILES_DIR=$(pwd)

dbt build                          # models and tests, into lgps.duckdb
python scripts/build_report.py     # charts and the PDF in report/
pytest python_tests
```

To rebuild `data/processed/lgps_sf3_tidy.csv` from the original spreadsheets, download the "Pension funds data table"
file from each year's release (listed in `scripts/ingest.py`) into `data/raw/`, then run `python scripts/ingest.py`.

## Source and limits

Data: Ministry of Housing, Communities and Local Government,
[Local government pension scheme funds for England and Wales](https://www.gov.uk/government/collections/local-government-pension-scheme),
SF3 returns for 2016-17 to 2024-25. Contains public sector information licensed under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

SF3 is a statistical return and the figures are unaudited. It has no information on liabilities, so nothing here says
how well funded a scheme is, and the returns are my own estimates from opening and closing values and cash flows
(Modified Dietz) since SF3 doesn't report them. Appendix A of the report covers the method and its limits in full.

This is my own analysis of public data and is not investment advice.

## Other projects

- [F1 budget cap](https://github.com/Adxmsk1/f1-budget-cap): whether the 2021 cost cap made Formula 1 more competitive
- [Ibiza tourism economics](https://github.com/Adxmsk1/ibiza-tourism-economics): how much of Ibiza's hotel income growth
  comes from more guests and how much from higher prices
- [The Journey of House](https://github.com/Adxmsk1/journey-of-house): seventeen years of house music releases from
  Discogs data
- [Tableau portfolio](https://github.com/Adxmsk1/tableau-portfolio): dashboards on chess, marathon running and ski
  jumping
