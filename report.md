# Is 2026 a Statistical Anomaly in Celebrity Mortality?
**Empirical Wikidata & Negative Binomial Analysis (1970–2026, Exact YTD Jan 1–Dec 10)**

---

## Executive Verdict

**No — 2026 is not a statistical anomaly in celebrity mortality ($H_0$ is retained).**  
While 2026 ranks **4th highest** in raw year-to-date (Jan 1–Dec 10) deaths since 1970 (**304 deaths** among humans with $\ge 25$ Wikipedia sitelinks), the living at-risk pool has more than doubled since 1970 (**13,891 $\rightarrow$ 28,268**) and aged sharply (**26.5%** aged 65+ and **14.3%** aged 75+ in 2026, up from **12.1%** and **4.4%** in 1970).

After controlling for age structure and exact Jan 1–Dec 10 calendar exposure:
- **2026 Age-Standardized SMR:** **0.954** (`304` observed vs. `318.6` expected) — **4.6% below** the 1980–2025 age-specific baseline.
- **2026 Fame-Weighted SMR** ($\ln(1 + \text{sitelinks})$): **0.953** (`1,115.3` observed vs. `1,170.6` expected; Gamma-log GLM $p = 0.413$) — virtually identical to the unweighted SMR, indicating no disproportionate spike among ultra-famous icons relative to their age peers.
- **AIC-Preferred Quadratic NB2 Inference:** Compared to a linear secular trend (AIC `523.6`, Durbin–Watson `0.54`), a Quadratic NB2 trend (`1970–2025`) eliminates residual autocorrelation (**AIC `467.2`, $\Delta\text{AIC} = -56.4$, Durbin–Watson `1.47`**) and reduces residual overdispersion 8-fold ($\hat{\alpha} = 0.0020$). Under this well-specified model, 2026 (`0.954`) sits slightly **below** the predicted trend (`1.052`, `335.0` deaths) and squarely inside both the **95% (`[0.898, 1.215]`)** and **99% (`[0.854, 1.271]`)** prediction intervals ($p = 0.231$, Benjamini–Hochberg FDR $q = 0.991$, Bonferroni $p = 1.000$).
- **Positive Control Validation (2020 COVID-19 Shock):** The same Quadratic NB2 pipeline detects the 2020 pandemic excess mortality spike (`337` observed vs. `284.4` predicted; `SMR = 1.146`, $p = 0.0206$), confirming detector sensitivity to genuine systemic shocks.
- **Age Stratification:** Neither premature deaths (**Under-65 SMR = 0.900**, `40` vs. `44.4` expected, $p = 0.264$) nor older-cohort deaths (**65+ SMR = 0.963**, `264` vs. `274.1` expected, $p = 0.371$) show excess mortality. Instead, **86.8%** (`264 / 304`) of 2026 deaths occurred in the 65+ stratum, reflecting the aging 1924–1946 birth cohorts passing through peak human mortality.

---

## 1. Data Pipeline, Quality Checks & Methodological Controls

### Live Wikidata Extraction & Local Caching
- **Script:** [`fetch_wikidata.py`](fetch_wikidata.py)
- **Cohort Definition:** Wikidata humans (`wd:Q5`) born `1880–2009` with `wikibase:sitelinks >= 25` (cross-cultural notability threshold), pulled via Wikidata's public SPARQL endpoint in birth-decade chunks with `hint:Prior hint:rangeSafe true` filters, exponential backoff, and automatic recursive splitting into 5-year (or smaller) chunks on stream truncation or timeout (triggered automatically for `1950–1959`, which split cleanly into `1950–1954` and `1955–1959`).
- **Cached Raw Files:** 13 birth-decade CSVs in [`data/raw/`](data/raw/) and combined deduplicated dataset in [`data/wikidata_combined_sl25.csv`](data/wikidata_combined_sl25.csv).
- **Sample Size:** **41,297** raw unique individuals retrieved (**41,296** retained after dropping 1 invalid-date record; **0** records dated after Dec 10, 2026; **10,829** total deaths recorded during `1970–2026`).

### Data Quality & Reporting-Lag Diagnostics
1. **No Late-2026 Wikidata Reporting Lag:** To test whether late-2026 deaths suffer from Wikidata entry delay, 2026 monthly counts were benchmarked against the `2015–2025` monthly average: **December 1–10, 2026 already logs `10` deaths vs. a `2015–2025` Dec 1–10 average of `9.3`**, and Jan–Nov 2026 averages `26.7/month` (`294` deaths) vs. `25.5/month` (`280.5` historical avg). High-notability ($\ge 25$ sitelinks) Wikidata deaths are updated nearly in real time.
2. **Minimal Date-Precision Artifact:** Deaths recorded on January 1 (`1970–2026`) total `45` (`0.42%` of all deaths) vs. `36` on January 2, indicating negligible year-only fallback precision bias (confirmed by the No-Jan-1 sensitivity test).

### Analytical Controls
1. **Exact Jan 1–Dec 10 YTD Alignment:** Because 2026 data covers January 1 through December 10 (day 344 of 365), every historical year `1960–2026` in [`analyze_mortality.py`](analyze_mortality.py) is filtered to deaths occurring between **January 1 and December 10** (`death_month < 12` or `death_month == 12 & death_day <= 10`). An annualized full-year check (`304 * 365 / 344`) is also evaluated.
2. **Age-Standardized At-Risk Reconstruction:** For each year $y$, individuals alive on Jan 1 (`birth_year < y` and either still living or `death_year >= y`) and aged `18–110` are binned into 8 age brackets (`18-34`, `35-44`, `45-54`, `55-64`, `65-74`, `75-84`, `85-94`, `95+`). Expected deaths use indirect standardization against `1980–2025` age-specific YTD mortality rates.
3. **Negative Binomial (NB2) & Gamma-GLM Inference:** Count models are fit via MLE (`statsmodels.discrete.discrete_model.NegativeBinomial`, falling back cleanly to Poisson MLE when $\hat{\alpha}$ hits the 0 boundary) on `1970–2025` with `offset = log(expected_deaths)`. Prediction intervals (95% and 99%) incorporate both parameter covariance and NB2 outcome dispersion via 100,000 Monte Carlo draws. Fame-weighted totals are separately tested via a Gamma-log GLM (`offset = log(fame_expected_deaths)`). All 57 annual $p$-values (`1970–2026`) are adjusted via **Bonferroni** and **Benjamini–Hochberg (FDR)**.

---

## 2. Visual Deliverables & Key Findings

### Chart 1: Raw Celebrity Deaths vs. Living At-Risk Population (1970–2026)

![Raw Celebrity Deaths vs. Living At-Risk Population](outputs/chart1_deaths_vs_population.png)

- **Denominator Growth:** The living at-risk pool (`18–110`, $\ge 25$ sitelinks) expanded from **13,891** in 1970 to **24,110** in 2000, peaked at **30,078** in 2017, and stands at **28,268** in 2026 (the slight post-2017 dip reflects notability lag for post-1990 birth cohorts not yet accumulating 25 sitelinks, combined with attrition of pre-1945 cohorts).
- **Cohort Aging Wave (Bottom Panel):** Between 1970 and 2026, the share of living celebrities aged **65+** more than doubled (**12.1% $\rightarrow$ 26.5%**), aged **75+** more than tripled (**4.4% $\rightarrow$ 14.3%**), and aged **85+** grew nearly sixfold (**0.8% $\rightarrow$ 4.6%**).
- **Raw Deaths Context:** 2026's **304** YTD deaths rank 4th behind 2020 (`337`), 2021 (`323`), and 2025 (`316`), and just above 2017 (`300`).

---

### Chart 2: Age-Standardized & Fame-Weighted SMR with Negative Binomial Intervals

![Age-Standardized and Fame-Weighted SMR](outputs/chart2_smr_with_intervals.png)

| Year | At-Risk Pool | YTD Obs Deaths | YTD Exp Deaths | Age-Std SMR | Fame-Weighted SMR | Quad NB2 95% PI (SMR) | Quad NB2 99% PI (SMR) | Raw $p$ | BH FDR $q$ | Fame $p$ |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **1970** | 13,891 | 120 | 58.6 | 2.046 | 2.066 | [1.637, 2.507] | [1.518, 2.660] | 1.000 | 1.000 | 0.953 |
| **1980** | 16,591 | 139 | 81.9 | 1.698 | 1.712 | [1.148, 1.734] | [1.063, 1.832] | 0.097 | 0.689 | 0.058 |
| **1990** | 20,028 | 150 | 115.1 | 1.303 | 1.305 | [0.903, 1.337] | [0.842, 1.416] | 0.109 | 0.692 | 0.088 |
| **2000** | 24,110 | 143 | 163.4 | 0.875 | 0.869 | [0.789, 1.138] | [0.740, 1.199] | 0.368 | 1.000 | 0.282 |
| **2010** | 28,852 | 212 | 236.0 | 0.898 | 0.890 | [0.771, 1.068] | [0.729, 1.119] | 0.865 | 1.000 | 0.791 |
| **2016** | 30,074 | 260 | 275.1 | 0.945 | 0.953 | [0.796, 1.083] | [0.752, 1.130] | 0.886 | 1.000 | 0.766 |
| **2020** | 29,862 | 337 | 294.0 | 1.146 | 1.135 | [0.827, 1.116] | [0.786, 1.167] | **0.021** | 0.689 | 0.060 |
| **2021** | 29,625 | 323 | 295.4 | 1.093 | 1.074 | [0.833, 1.131] | [0.792, 1.182] | 0.138 | 0.789 | 0.251 |
| **2024** | 28,876 | 293 | 309.8 | 0.946 | 0.945 | [0.872, 1.178] | [0.826, 1.230] | 0.365 | 1.000 | 0.532 |
| **2025** | 28,590 | 316 | 314.3 | 1.005 | 0.999 | [0.884, 1.196] | [0.840, 1.247] | 0.743 | 1.000 | 0.858 |
| **2026** | **28,268** | **304** | **318.6** | **0.954** | **0.953** | **[0.898, 1.215]** | **[0.854, 1.271]** | **0.231** | **0.991** | **0.413** |

- **Why Quadratic Beats Linear:** From 1970 to ~2000, SMR fell rapidly (general longevity gains plus historical Wikipedia survivorship bias for pre-1990s deaths) before plateauing around `0.85–1.05`. A straight log-linear trend (`-11.2%/decade`) mis-specified this curve (Durbin–Watson `0.537`, AIC `523.6`) and absorbed the curvature into $\hat{\alpha} = 0.0160$. Adding the quadratic term fixes the curve (Durbin–Watson `1.470`, AIC `467.2`, $\hat{\alpha} = 0.0020$), cleanly flags **2020** ($p = 0.0206$) as a pandemic shock, and shows **2026** (`0.954`) sitting slightly *below* expectation (`1.052`).
- **No Fame Skew in 2026:** The 2026 Fame-Weighted SMR (**0.953**, Gamma-GLM $p = 0.413$) is virtually identical to the unweighted SMR (**0.954**).

---

### Chart 3: Stratified SMRs — Under-65 vs. 65+

![Stratified Under-65 vs 65+ SMRs](outputs/chart3_stratified_smr_u65_vs_65plus.png)

| Stratum (2026 YTD) | At-Risk Pool | Obs Deaths | Exp Deaths | Pred Obs | SMR | Fame SMR | 95% PI (SMR) | 99% PI (SMR) | Raw $p$ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Under-65 (Ages 18–64)** | 20,785 | 40 | 44.4 | 48.9 | **0.900** | 0.890 | [0.788, 1.463] | [0.698, 1.575] | **0.264** |
| **65+ (Ages 65–110)** | 7,483 | 264 | 274.1 | 286.7 | **0.963** | 0.963 | [0.875, 1.233] | [0.824, 1.295] | **0.371** |

- **Premature Deaths (Under-65):** With **40** YTD deaths against **44.4** baseline expected (**SMR = 0.900**, Quadratic Poisson `AIC = 360.0` vs. Linear `378.9`, Durbin–Watson `2.003`), premature celebrity mortality in 2026 is **10% below** baseline and well inside the 95% PI (`[0.788, 1.463]`).
- **Aging Cohort (65+):** Accounts for **86.8%** (`264 / 304`) of all 2026 YTD deaths, yet its SMR (**0.963**, Quadratic NB2 `AIC = 456.5` vs. Linear `507.9`, Durbin–Watson `1.603`) remains below `1.0` and well inside the 95% PI (`[0.875, 1.233]`).

---

## 3. Verification of High-Profile 2026 YTD Deaths (Live Wikidata)

Pulling English/multilingual labels for the top 50 highest-sitelink 2026 YTD deaths in [`outputs/top50_deaths_2026_ytd_labeled.csv`](outputs/top50_deaths_2026_ytd_labeled.csv) confirms that the highest-visibility losses in 2026 are overwhelmingly concentrated among octogenarians and nonagenarians born in the 1920s–1940s:

- **Top 80+ / 90+ Losses by Sitelinks:** Ali Khamenei (87, `162` sitelinks), Warren Buffett (96, `150`), Dolly Parton (80, `126`), Michael Caine (93, `112`), Chuck Norris (86, `110`), Harald V of Norway (89, `108`), Jürgen Habermas (97, `104`), Robert Duvall (95, `94`), Patrick Stewart (86, `94`), Ada Yonath (87, `91`), Gloria Steinem (92, `88`), Yasuo Fukuda (90, `79`), François Englert (94, `76`), Ted Turner (88, `74`), Claude Cohen-Tannoudji (93, `72`), Jesse Jackson (85, `71`), Tim Curry (80, `70`), Alan Greenspan (100, `67`), David Hockney (89, `64`), Eva Marie Saint (102, `56`).
- **Notable Under-65 Losses in Top 50:** Hayden Panettiere (37, `70` sitelinks), Marjane Satrapi (57, `68`), James Van Der Beek (49, `55`), and Eric Dane (54, `54`).

---

## 4. Model Comparison & Sensitivity Checks

All alternative specifications agree (logged in [`outputs/analysis_summary.json`](outputs/analysis_summary.json)):

| Specification | AIC | DW Stat | $\hat{\alpha}$ | 2026 Obs | 2026 SMR | 2026 Pred SMR | 2026 95% PI (SMR) | Raw $p$ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Primary: Quadratic NB2 (1970–2025, YTD)** | **467.2** | **1.470** | 0.0020 | 304 | **0.954** | 1.052 | [0.898, 1.215] | **0.231** |
| **Linear NB2 Baseline (1970–2025, YTD)** | 523.6 | 0.537 | 0.0160 | 304 | **0.954** | 0.808 | [0.593, 1.055] | 0.223 |
| **Modern-Era NB2 (1995–2025 training, YTD)** | 276.1 | 1.048 | 0.0030 | 304 | **0.954** | 0.985 | [0.829, 1.152] | 0.740 |
| **Excluding Jan 1 Deaths (Quadratic NB2)** | 467.0 | 1.448 | 0.0020 | 304 | **0.959** | 1.051 | [0.896, 1.218] | 0.265 |
| **Ultra-Famous ($\ge 50$ sitelinks, Quad Pois)** | 362.8 | 1.886 | 0.0000 | 69 | **0.942** | 0.926 | [0.696, 1.173] | 0.929 |
| **Full-Year Annualized ($304 \times 365/344$)** | 470.9 | 1.384 | 0.0020 | 323 | **0.954** | 1.050 | [0.898, 1.214] | 0.227 |

---

## 5. Known Limitations (For Peer Reviewers)

1. **Time-Invariant Fame Proxy (`wikibase:sitelinks`):** Sitelink counts are observed as of December 10, 2026 rather than at each historical year $t$. Older historical deaths have had decades to accumulate translations, while recent premature deaths may experience a post-mortem sitelink surge (which would bias recent `Fame_SMR` *upward*, making a null 2026 result conservative).
2. **Pre-1995 Historical Survivorship Bias:** Wikidata's coverage of mid-20th-century figures skews toward individuals prominent enough to retain encyclopedic articles decades later, contributing to the elevated `SMR > 1.3` observed in `1970–1990` before stabilizing post-1995.
3. **Left-Truncation at Birth Year 1880:** Cohorts born before 1880 are excluded, trimming ages `91–110` in 1970 and `101–110` in 1980 (negligible impact on the `1980–2025` baseline).
4. **Calendar-Year Age Approximation:** `age = year - birth_year` rather than exact day-of-year age is used so records with year-only birth precision are not dropped.

---

## Reproducibility & Output Files

- Data extraction: [`fetch_wikidata.py`](fetch_wikidata.py)
- Statistical modeling & charts: [`analyze_mortality.py`](analyze_mortality.py)
- 2026 label verification: [`fetch_top2026_labels.py`](fetch_top2026_labels.py)
- Annual YTD metrics (`1970–2026`): [`outputs/annual_smr_ytd_1970_2026.csv`](outputs/annual_smr_ytd_1970_2026.csv), [`outputs/annual_smr_ytd_under65.csv`](outputs/annual_smr_ytd_under65.csv), [`outputs/annual_smr_ytd_65plus.csv`](outputs/annual_smr_ytd_65plus.csv)
- Full summary JSON: [`outputs/analysis_summary.json`](outputs/analysis_summary.json)
