# Celebrity Mortality Analysis (1970–2026, Exact YTD Jan 1–Dec 10)

Empirical demographic and statistical test of whether 2026 represents an anomaly in celebrity mortality or an expected artifact of cohort aging and denominator growth, using live Wikidata records (`≥ 25` Wikipedia sitelinks, birth cohorts 1880–2009).

## Key Results

- **Full Report:** [`report.md`](report.md)
- **2026 Verdict:** **Not a statistical anomaly ($H_0$ retained).**
  - **2026 YTD Deaths (Jan 1–Dec 10):** `304` observed vs. `318.6` age-standardized expected (`SMR = 0.954`, `Fame-Weighted SMR = 0.953`).
  - **Quadratic NB2 Inference (1970–2025, AIC `467.2`, Durbin–Watson `1.47`):** 2026 sits slightly below predicted trend (`1.052`) and inside the 95% PI (`[0.898, 1.215]`, $p = 0.231$, BH-FDR $q = 0.991$).
  - **Positive Control (2020 COVID-19):** Detected cleanly (`SMR = 1.146`, $p = 0.0206$).
  - **Stratified SMRs:** Under-65 `SMR = 0.900` (`40` deaths, $p = 0.264$); 65+ `SMR = 0.963` (`264` deaths, `86.8%` of total, $p = 0.371$).

## Repository Structure

- [`fetch_wikidata.py`](fetch_wikidata.py) — Wikidata SPARQL decade puller with exponential backoff, automatic recursive splitting on timeouts/truncation, and CSV caching.
- [`analyze_mortality.py`](analyze_mortality.py) — Exact Jan 1–Dec 10 cohort reconstruction, indirect age standardization, Negative Binomial (NB2) & Gamma-log GLM modeling, multiple-testing corrections, sensitivity checks, and plotting.
- [`fetch_top2026_labels.py`](fetch_top2026_labels.py) — Wikidata entity label lookup for the top 50 highest-sitelink 2026 YTD deaths.
- [`data/`](data/) — Cached birth-decade CSVs (`data/raw/`) and merged deduplicated dataset (`data/wikidata_combined_sl25.csv`, `41,297` records).
- [`outputs/`](outputs/) — Publication charts (`chart1_*.png`, `chart2_*.png`, `chart3_*.png`), annual/stratum CSVs, and `analysis_summary.json`.

## Reproducing Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Optional: re-pull from Wikidata (uses cached data/raw/*.csv unless --force is passed)
python fetch_wikidata.py --start-decade 1880 --end-decade 2000 --min-sitelinks 25

# Run statistical analysis and regenerate outputs/
python analyze_mortality.py
```
