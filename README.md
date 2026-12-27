# Zippto Night Owl

An end-to-end analysis of the midnight-to-4 AM launch and randomized delivery-fee waiver. The project includes a reproducible cleaning pipeline, twelve SQL answers, unit economics, experiment inference, a Streamlit dashboard, a CFO memo and an eight-page report.

## Findings

Across 29,343 launch-period night orders, contribution averaged **INR -24.36 per order** and totaled **INR -714,893**. Day contribution averaged **INR 94.88**. Free delivery increased night orders per assigned user by **14.85%** (95% CI **9.99% to 19.72%**). The weekly lift fell to approximately zero in week 8. The recommendation is a limited pilot with fee and basket tests before expansion.

## Run locally

Use Python 3.11 or newer from the repository root.

```bash
python -m pip install -r requirements.txt
python download.py
python pipeline.py
python questions.py
python experiment.py
python insights.py
python report.py
python -m pytest -q
python -m streamlit run app.py
```

The download uses the dataset URL in the brief. Published code uses a flat module layout. Raw data, the archive and the SQLite database are excluded from Git. The dashboard automatically downloads and builds the database on first start when needed. Generated aggregate outputs and PDFs are included.

## Deliverables

| File | Contents |
|---|---|
| [Report](night_owl_report.pdf) | Executive decision, cleaning, economics, experiment, AI judgment and SQL answer appendix |
| [CFO memo](cfo_memo.pdf) | One-page decision brief |
| [Answer table](answers.md) | All twelve answers and their SQL |
| [Unit economics](unit_economics.csv) | City and hour-band cost bridge |
| [Quality audit](quality.csv) | Affected rows and treatments |
| [Experiment estimates](experiment.json) | Group estimates, differences, confidence intervals and weekly lift |
| [Dashboard](app.py) | Streamlit app with filters, charts and order drill-down |
| [Forecast](forecast.csv) | Four-week baseline forecast |

## Analytical definitions

* Night covers 00:00 inclusive to 04:00 exclusive in IST. Launch begins 28 September 2026 at 00:00 IST. Weeks start on Monday.
* Z-stamped timestamps are UTC and unzoned app timestamps are IST. Duplicate IDs are checked for agreement after normalization. Exact duplicate rows are a subset of duplicate IDs.
* Test and cancelled orders are excluded. Refund rows have a `-R` suffix and are linked to their original delivered order. Net GMV is original GMV less the absolute refund amount. Order counts retain refunded deliveries.
* Net revenue is 22% of (GMV minus refunds minus discounts) plus delivery fees. Rider cost follows the IST hour, packaging is INR 7 per order, and each enabled store incurs INR 2,300 per launch night. Costs are reconciled to the full store-night ledger. Occupied store-night cost is allocated equally to its orders. Empty store-night cost is pooled across night orders in the same city and date. The pipeline stops if any cost remains unallocated.
* Dashboard repeat rate is the share of customers with at least two orders in the selected slice. The business question uses night orders since launch. AOV uses gross GMV.
* Experiment analysis uses all assigned users, including those with zero orders. Conversion means at least one night order. Frequency is night orders per assigned user. AOV and margin per order are ratios of totals. Customer-level influence values provide delta-method standard errors and Welch confidence intervals. Tests are two-sided. Weekly comparisons are exploratory and unadjusted. The trend test compares customer-level weekly slopes.
* Experiment margin includes allocated store cost. Shared capacity and accounting allocation can affect the interpretation of the margin difference. AOV is conditional on ordering. Balance checks cannot establish that randomization and logging were flawless.
* The forecast uses a trailing four-week mean. The illustrative range is +/- twice the rolling backtest MAE, with only four holdouts. Day behaviour compares self-selected night users with day-only users who ordered since launch.

## Publish

Create a new **public** GitHub repository after the brief unlocks and push this project. On Streamlit Community Cloud, select the repository and `app.py` as the entry point, then deploy. Add the resulting public app URL to this README and the submission. The app needs outbound access to the dataset URL on first startup.

The source dataset is downloaded from the URL supplied in the brief. No raw customer-level files or credentials are committed.

## Live dashboard

[Open the deployed Streamlit dashboard](https://sumedhagamare2005-lang-zippto-night-owl-app-u1fzgw.streamlit.app/)
