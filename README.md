# Celebrity Mortality Analysis (v2, Attained Ages 18–99, 1 Jan–10 Dec)

Empirical demographic and statistical analysis of whether 2026 (`1 January–10 December 2026`) exhibits excess mortality within the frozen **10 December 2026 Wikidata extract** (`41,297` records born `1880–2009` with `>= 25` Wikimedia sitelinks; `41,290` eligible after excluding `6` `"unknown value"` `genid` death-date nodes and `1` death-before-birth error).

Implemented cleanly per the dated retrospective protocol [`V2_ANALYSIS_PLAN.md`](https://github.com/Seymo98/dead-celebrity/blob/dc4283c87c4250764d8d65c15485b34e221f8853/V2_ANALYSIS_PLAN.md) (`dc4283c87c4250764d8d65c15485b34e221f8853`, [`#2`](https://github.com/Seymo98/dead-celebrity/pull/2)).

## Key v2 Results

- **Full Report:** [`report.md`](report.md)
- **Frozen Input Digest:** `SHA-256: 59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff` ([`data/wikidata_combined_sl25.csv`](data/wikidata_combined_sl25.csv))
- **2026 Verdict (Archived Cohort, Realized `1 Jan–10 Dec` Exposure):** **No statistically detectable excess mortality ($H_0$ retained across all four Holm-adjusted primary tests).**
  - **Overall (`18–99`, `26,453.90` PY):** `298` observed vs. `301.26` expected under the **WHO July COVID-19 rule** (`2013–2019 + 2023–2025`, `df = 9`), `SMR = 0.989` (`95% CI: 0.861–1.136`, `95% PI: 259.8–342.7`, `p = 0.863`, `p_Holm = 1.000`, `80% MDE = +19.1%` nominal / `+24.3%` Holm step-1).
  - **Fame-Weighted (Raw Sitelinks, `18–99`):** `12,236` observed vs. `12,499.41` expected (`SMR = 0.979`, `95% PI: 11,010.8–13,988.0`, `p = 0.698`, `p_Holm = 1.000`; seeded compound-Poisson check `95% PI: 10,882–14,188`, `p = 0.773`).
  - **Stratified SMRs:** Premature (`18–64`) `42` vs. `45.34` (`SMR = 0.926`, `p = 0.648`); Older (`65–99`) `256` vs. `255.92` (`SMR = 1.000`, `p = 0.996`).
  - **Positive Control (`2020` COVID-19 vs. `2010–2019`):** `326` vs. `276.26` (`SMR = 1.180`, `p = 0.020`; `65–99`: `285` vs. `232.52`, `SMR = 1.226`, `p = 0.010`).

## Repository Structure

- [`analyze_mortality.py`](analyze_mortality.py) — Exact birthday-split Lexis engine (`15` bands `18–29` + `30–99`), sparse-band pooling (`min_base_deaths=5` on reference deaths), WHO July COVID-19 primary model, rolling `2000–2025` evaluator (`CRPS`, `LPD`, `MAE`, coverage across `23`-, `24`-, and `26`-year targets), splines (`patsy.cr`), `PoissonGAM` (`pygam==0.12.0` keyword-gridsearch with doubling-exposure check), `Global NB2`, raw-sitelink quasi-Poisson & seeded simulation, exact death-date peer permutation (`50,000` draws), lag cutoffs, `73`-QID union conflict checks, and chart generation.
- [`fetch_wikidata.py`](fetch_wikidata.py) — Wikidata SPARQL decade puller writing each cohort-entry collection into its own isolated wave directory (`data/cohort_waves/<wave_label>/` by default, or `<output-root>/<wave_label>/` when `--output-root` is given; pre-deduplication statement archives stored at `<wave_root>/raw/statements/wikidata_statements_combined_sl<N>[_prec].csv`), with `--include-precision` (`psv:` statement IDs, value kinds, precision, calendar, raw values, and timestamp), `--resume` (verified per-decade provenance restoration across split/unsplit decades), `--audit-conflicts` (`66` cross-decade + `7` subchunk = `73` union QIDs), and `--backfill-qids` (immutable `41,297`-QID baseline manifest + dated wave exports under `outputs/backfill_waves/`).
- [`fetch_top2026_labels.py`](fetch_top2026_labels.py) — Deterministic (`["sitelinks", "id"]`) Wikidata label lookup for the top 50 highest-sitelink 2026 deaths (`18–99`).
- [`data/`](data/) — Frozen raw decade CSVs (`data/raw/`), subchunks (`data/raw/subchunks/`), and canonical snapshot [`data/wikidata_combined_sl25.csv`](data/wikidata_combined_sl25.csv).
- [`outputs/`](outputs/) — Regenerated charts (`chart1_deaths_vs_population.png`, `chart2_smr_and_rolling_forecasts.png`, `chart3_stratified_and_fame_smr.png`), v2 CSV tables (including `v2_precision_matrix_4x4.csv`, `v2_common_support_history.csv`, `v2_73qid_conflict_history_2000_2026.csv`, `v2_jan1_projected_history_2000_2026.csv`), `v2_analysis_summary.json`, `qid_conflict_audit.csv`, and `backfill_qid_manifest.csv`.
- [`peer review/`](peer%20review/) & [`RESPONSE_TO_REFEREES.md`](RESPONSE_TO_REFEREES.md) — Archived v1 blind & unblinded peer-review record.

## Reproducing Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Verify frozen snapshot integrity
shasum -a 256 data/wikidata_combined_sl25.csv
# Expected: 59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff

# Generate conflict audit & 41,297-QID backfill manifest offline (does not alter data/)
python fetch_wikidata.py --audit-conflicts --backfill-qids

# Run full v2 statistical pipeline and regenerate outputs/
python analyze_mortality.py
```
