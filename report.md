# Did 2026 Witness Excess Celebrity Mortality?
**Empirical v2 Analysis of the Frozen 10 December 2026 Wikidata Cohort (1 January–10 December, Ages 18–99)**

- **Accepted Protocol:** [`V2_ANALYSIS_PLAN.md`](https://github.com/Seymo98/dead-celebrity/blob/dc4283c87c4250764d8d65c15485b34e221f8853/V2_ANALYSIS_PLAN.md) (commit `dc4283c87c4250764d8d65c15485b34e221f8853`, [`#2`](https://github.com/Seymo98/dead-celebrity/pull/2)) · **Issue:** [`#1`](https://github.com/Seymo98/dead-celebrity/issues/1)
- **Frozen Primary Input:** [`data/wikidata_combined_sl25.csv`](data/wikidata_combined_sl25.csv) (`SHA-256: 59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff`, snapshot `2026-12-10T23:31Z`)
- **v1 Frozen Reference:** `main` commit `bced57c14a1b4ec25ee506200e9627e70d68abb0` · **Referee Audit Archive:** [`RESPONSE_TO_REFEREES.md`](RESPONSE_TO_REFEREES.md) and [`peer review/`](peer%20review/)

> **Retrospective Specification & Scope Disclosure:** The 2026 outcome (`1 Jan–10 Dec 2026`) and model sensitivity spreads were known when [`V2_ANALYSIS_PLAN.md`](https://github.com/Seymo98/dead-celebrity/blob/dc4283c87c4250764d8d65c15485b34e221f8853/V2_ANALYSIS_PLAN.md) was finalized, so this v2 design is documented as a **dated retrospective specification fixed prior to implementation**, not a pre-registered forecast. All primary estimates test for excess **recorded mortality within this archived 10 December 2026 Wikidata extract** (born `1880–2009`, $\ge 25$ Wikimedia sitelinks at snapshot, attained ages `18–99`) conditional on **realized 1 January–10 December person-time at risk**.

---

## 1. Executive Summary & Primary Hypothesis Tests

Across **`41,290`** eligible individuals (`41,297` archived records minus `6` Wikidata `"unknown value"` `genid` death-date nodes and `1` death-before-birth error), the cohort contributed **`26,453.90`** realized person-years between **1 January and 10 December 2026** at attained ages **`18–99`**, experiencing **`298` recorded deaths** (`6` additional deaths occurred at attained ages `100–104` and are excluded from the primary pool and tested in sensitivity).

Under the primary **WHO July COVID-19 PHEIC** reference rule—pooling age-specific rates across the ten most recent prior calendar years during which the WHO COVID-19 emergency was inactive on 1 July (`2013–2019 + 2023–2025`, `df = 9`)—**2026 exhibits no statistically detectable excess mortality** across any of the four prespecified Holm-adjusted primary hypotheses:

| Primary Test (`18–99`, `2013–19 + 2023–25`) | Observed 2026 | Expected 2026 | SMR (`Obs/Exp`) | 95% CI (SMR) | 90% CI (SMR) | 95% Student-$t$ PI (Outcome) | Two-Sided $p$ | Holm $p_{\text{adj}}$ | Nominal 80% MDE | Holm Step-1 80% MDE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **1. Overall count (`18–99`)** | 298 | 301.26 | **0.989** | 0.861–1.136 | 0.884–1.106 | 259.8–342.7 | 0.863 | **1.000** | +19.1% | +24.3% |
| **2. Fame-weighted count (raw sitelinks)** | 12,236 | 12,499.41 | **0.979** | 0.868–1.104 | 0.888–1.079 | 11,010.8–13,988.0 | 0.698 | **1.000** | +16.6% | +21.0% |
| **3. Premature stratum (`18–64`)** | 42 | 45.34 | **0.926** | 0.642–1.336 | 0.688–1.246 | 29.3–61.4 | 0.648 | **1.000** | +49.2% | +62.5% |
| **4. Older cohort stratum (`65–99`)** | 256 | 255.92 | **1.000** | 0.862–1.161 | 0.886–1.129 | 217.7–294.1 | 0.996 | **1.000** | +20.8% | +26.4% |

Key corroborating findings:
- **Denominator growth & aging cohort drive rising raw counts:** Realized person-years (`18–99`, 1 Jan–10 Dec) grew from `12,828.2` (`1970`) and `15,378.0` (`1980`) to a plateau near `28,080.7` (`2016`), standing at `26,453.9` in `2026`, while recorded `65–99` deaths rose from `99` (`1980`) to **`256`** (`2026`, `85.9%` of the `18–99` toll).
- **2020 COVID-19 positive control still separates cleanly:** Under the identically specified pre-pandemic `2010–2019` baseline, `2020` yields `326` observed vs. `276.26` expected (`SMR = 1.180`, `p = 0.020`; ages `65–99`: `285` vs. `232.52`, `SMR = 1.226`, `p = 0.010`), confirming calibration to a known mortality shock while noting specification sensitivity under `15-year` log-linear trends (`p = 0.101` overall, `p = 0.034` at `65–99`).
- **Decedent fame is indistinguishable from age-matched peers:** Conditional on exact death-date attained-age risk sets (`50,000` permutations, `seed = 20261211`), 2026 decedents had slightly lower `log1p(sitelinks)` than living same-age peers (`z = -0.85`, two-sided `p_MC = 0.401`), closely matching the historical `2000–2025` exact death-date baseline (`mean z = -0.76`, `SD = 1.16`).

![Chart 1: Recorded Celebrity Deaths vs Living At-Risk Pool (1970-2026)](outputs/chart1_deaths_vs_population.png)

---

## 2. Study Design, Data Hygiene & Three Approval Checks

### 2.1 Frozen Input Hygiene & Attained-Age Person-Time
1. **Input integrity:** [`analyze_mortality.py`](analyze_mortality.py) asserts the exact SHA-256 digest of [`data/wikidata_combined_sl25.csv`](data/wikidata_combined_sl25.csv) (`59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff`, `41,297` rows, `0` residual duplicate IDs).
2. **Hygiene exclusions (`7` records):**
   - `6` records with non-ISO Wikidata `"unknown value"` death-date nodes (`http://www.wikidata.org/.well-known/genid/...`: `Q152850`, `Q2155577`, `Q2314003`, `Q264924`, `Q3138196`, `Q367196`), eliminating v1's spurious `240` living person-entries across `1980–2025`.
   - `1` record with death date preceding birth date (`Q2313992`).
3. **Cutoff censoring & birthday-split Lexis engine:** Deaths dated after `10 December` in any year are censored as alive on `10 December` (`344` days in non-leap years; `345` days in leap years) rather than discarding pre-cutoff exposure. Follow-up is split exactly at each person's calendar birthday (mapping `29 Feb` to `1 Mar` in non-leap years) across **`15` attained-age bands**: the pooled 12-year starter band `18–29` followed by 14 five-year bands `30–34` through `95–99`. Ages `100+` (`6` deaths in 2026 at ages `100, 100, 100, 102, 102, 104`, plus `22` undated records aged `100+` at snapshot) are excluded from the primary pool and reported in sensitivity.
4. **Statistical model:** Within each reference window $R(y)$, observed counts $D_{r,b}$ and person-years $\text{PY}_{r,b}$ are fitted in a one-stage unscaled Poisson GLM $\log \mathbb{E}[D_{r,b}] = \log \text{PY}_{r,b} + \alpha_b$, preventing outcome recycling into external offsets. Year-level Pearson overdispersion $\hat{\phi} = \max\!\left(1,\; \frac{1}{df}\sum_{r \in R(y)} \frac{(O_r - \hat{E}_r)^2}{\hat{E}_r}\right)$ scales predictive uncertainty and intervals use a Student-$t$ distribution with `df = |R(y)| - p_trend` degrees of freedom (`9` for the 10-year flat rule).

### 2.2 Explicit Verification of Three Maintainer Approval Checks
Per the PR #2 review approval (`#2`), three explicit verification checks are embedded in [`analyze_mortality.py`](analyze_mortality.py) and logged in [`outputs/v2_analysis_summary.json`](outputs/v2_analysis_summary.json):

1. **Check 1 — Sparse Age-Band Pooling on Reference Deaths Only:** Adjacent bands are merged iteratively whenever cumulative reference-period deaths $D_{\text{ref},g} < 5$ (without inspecting target-year deaths). Out of all subgroup/threshold runs in [`outputs/v2_2026_primary_and_strata.csv`](outputs/v2_2026_primary_and_strata.csv), pooling occurred strictly on the high-notability tiers where young deaths are rare:
   - `Sitelinks 50–99` and `Threshold >= 50`: `15 -> 14` bands (`30-34` merged with `35-39` -> `30-39`).
   - `Threshold >= 75`: `15 -> 11` bands (`18-44;45-54;55-59;...;95-99`).
   - `Sitelinks 100+` and `Threshold >= 100`: `15 -> 7` bands (`18-59;60-69;70-79;80-84;85-89;90-94;95-99`).
2. **Check 2 — `pygam` Exposure Passing & Explicit Departure Note:** In the pinned environment (`pygam==0.12.0`, `scipy==1.16.3`), calling `PoissonGAM.gridsearch(X, y, exposure=exp)` triggers a positional-argument bug inside `GAM.gridsearch` that binds `weights=exposure` and divides `y` by `exposure^2`. As an **explicitly documented departure** from calling `.gridsearch()` directly, [`fit_pygam_rolling`](analyze_mortality.py) performs the exact same UBRE minimization loop calling `PoissonGAM(f(0, lam=1e-6) + s(1, n_splines=10, spline_order=3, lam=lam_s)).fit(X, y, exposure=exp)` by keyword (`best lam = 26.83`, `edof = 20.02` in `2026`). Automated verification asserts that training-sum predictions equal observed training deaths (`< 1` tolerance) and that doubling `exposure` at fixed `X_2026` multiplies every band's predicted count by exactly **`2.0`** (`doubling_exposure_ratio_verified: true`).
3. **Check 3 — Analytic Intervals & Seeded Simulation Cross-Checks:**
   - *Raw-sitelink fame-weighted:* Applying annual dispersion $\hat{\phi}_w = 31.08$ once to the sampling term and once to the unscaled GLM parameter covariance (`sd = sqrt(phi * E + phi * v_log * E**2)`, `df = 9`) reproduces the benchmark raw-sitelink forecast (**`12,236` observed vs. `12,499.41` expected**, `95% PI = 11,010.8–13,988.0`, `p = 0.698`) and achieves **`23/23`** (`100%`) `23`-year and **`26/26`** (`100%`) `26`-year historical 95% PI coverage. The seeded (`seed = 20261211`, `100,000` draws) individual-weight compound-Poisson simulation carrying each person's exact weight $w_i$ gives `sim_mean = 12,496.0`, `sim_sd = 847.2`, **`95% PI = 10,882–14,188`**, and **`p_sim = 0.773`**, reflecting exact individual shot-noise dispersion (`phi_shot = sum(w_i^2 h_i)/E_w = 53.87`) above the empirical 9-df sample dispersion (`31.08`).
   - *Unweighted count (`18–99`):* The matching seeded (`seed = 20261211`, `100,000` draws) Poisson/Gamma–Poisson cross-check (`phi = 1.0`, `se_logE = 0.0195`) yields `sim_mean = 301.3`, `sim_sd = 18.3`, **`95% PI = 266–338`**, and **`p_sim = 0.888`**, corroborating the Student-$t$ predictive test (`298` vs. `301.26`, `p = 0.863`).

---

## 3. Historical Evaluation (2000–2025) & Rolling Model Comparison

Rolling one-step-ahead models were evaluated identically across **`26`** historical targets (`2000–2025`), scored on the **`23`-year non-emergency benchmark** (`2000–2025` excluding `2020, 2021, 2022`), the `24`-year set (excluding `2020–2021`), and the full `26`-year set ([`outputs/v2_common_year_scores.csv`](outputs/v2_common_year_scores.csv)). *(Caveat: conditioning the 23-year score on excluding `2020–2022` uses post-2020 emergency status.)*

### 3.1 Rolling Models (`23`-Year Non-Emergency Benchmark + `2026` Target)

| Rolling Rule / Smoother | `23y` Bias (%) | `23y` MAE | `23y` CRPS | `23y` 95% Cov. | `2026` Ref. Years | `2026` Exp | `2026` SMR | `2026` 95% PI | `2026` $p$ |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| **WHO July COVID-19 (primary)** | -1.7% | 14.52 | **10.77** | **22/23** | `2013–19 + 2023–25` | **301.26** | **0.989** | 259.8–342.7 | **0.863** |
| **Omit 2020–2021 (10y)** | -1.7% | 14.43 | **10.73** | **22/23** | `2014–19 + 2022–25` | 298.42 | 0.999 | 257.2–339.6 | 0.982 |
| **Ten consecutive years** | -2.1% | 14.94 | **11.16** | **22/23** | `2016–25` | 310.10 | 0.961 | 251.6–368.5 | 0.651 |
| **Omit 2020 only (10y)** | -1.9% | 14.71 | 10.89 | 22/23 | `2015–19 + 2021–25` | 303.26 | 0.983 | 256.1–350.4 | 0.806 |
| **UN WPP vintage rule (Rule E)** | -1.8% | 14.40 | 10.71 | 22/23 | `2014–19 + 2022–25` | 298.42 | 0.999 | 257.2–339.6 | 0.982 |
| **Real-time COVID+H1N1 (Rule F)** | -2.3% | 13.53 | 10.20 | 22/23 | `2013–19 + 2023–25` | 301.26 | 0.989 | 259.8–342.7 | 0.863 |
| **15y log-linear** | +2.2% | 15.78 | 11.46 | 23/23 | `2011–25` | 309.96 | 0.961 | 255.4–364.5 | 0.644 |
| **15y log-linear (ex 2020–21)** | +2.9% | 14.13 | 10.38 | 23/23 | `2009–19 + 2022–25` | 304.34 | 0.979 | 258.3–350.3 | 0.771 |
| **5y flat (ex 2020–21)** | +0.1% | 13.11 | 9.70 | 23/23 | `2019 + 2022–25` | 295.84 | 1.007 | 243.3–348.4 | 0.915 |
| **Natural spline $K=2$ [`1980`]** | +2.6% | 19.49 | 13.33 | 23/23 | `1980–25` | 321.12 | 0.928 | 269.8–372.4 | 0.368 |
| **Natural spline $K=4$ [`1980`]** | +0.9% | 18.61 | 12.76 | 22/23 | `1980–25` | 294.83 | 1.011 | 245.5–344.2 | 0.898 |
| **Natural spline $K=6$ [`1980`]** | +0.1% | 21.39 | 14.16 | 22/23 | `1980–25` | 287.24 | 1.037 | 237.1–337.4 | 0.666 |
| **PoissonGAM (`pygam`) [`1980`]** | +2.1% | 17.77 | 12.44 | 21/23 | `1980–25` | 296.09 | 1.006 | 247.7–344.5 | 0.937 |
| **Global NB2 Linear [`1980`]** | +10.5% | 24.79 | 17.38 | 19/23 | `1980–25` | 275.21 | 1.083 | 210.4–340.1 | 0.483 |
| **Global NB2 Quad [`1980`]** | +0.2% | 17.47 | 12.08 | 23/23 | `1980–25` | 334.03 | 0.892 | 280.6–387.4 | 0.181 |
| **Global NB2 Linear [`1970` v1-cont.]** | +13.5% | 30.11 | 21.95 | 17/23 | `1970–25` | 258.50 | 1.153 | 191.3–325.7 | 0.244 |
| **Global NB2 Quad [`1970` v1-cont.]** | +2.8% | 17.04 | 11.86 | 21/23 | `1970–25` | 326.47 | 0.913 | 277.4–375.6 | 0.250 |

*(Note: Full 17-model historical scores over `23`-, `24`-, and `26`-year sets are exported in [`outputs/v2_common_year_scores.csv`](outputs/v2_common_year_scores.csv). For the primary WHO July standardized errors `z` over `2000–2025`, lag-1 autocorrelation is `r1 = 0.351` and Durbin–Watson is `1.246`.)*

Five **`2026`-only fixed/truncated window sensitivities** (not scored as rolling baselines over `2000–2025`):
- Omit every calendar year touched by PHEIC (`2012–19 + 2024–25`): `300.20` exp, `SMR = 0.993`, `95% PI = 258.8–341.6`, `p = 0.907`.
- `8-year` ex-`2020–21` (`2016–19 + 2022–25`): `299.87` exp, `SMR = 0.994`, `p = 0.922`.
- Pre-pandemic `2010–2019` (flat): `299.89` exp, `SMR = 0.994`, `p = 0.920`.
- Post-emergency `2023–2025` (flat, `df = 2`): `299.31` exp, `SMR = 0.996`, `95% PI = 213.0–385.7`, `p = 0.954`.
- Pre-pandemic `2005–2019` log-linear extrapolated 7 years: `323.67` exp, `SMR = 0.921`, `95% PI = 257.1–390.2`, `p = 0.420`.

*Operational UN WPP Vintage Archive (Rule E):* WPP 2010 (`May 2011`, no global $e_0$ drop in `2009–10`, first usable at origin `2012`); WPP 2022 (`July 2022`, global both-sexes $e_0$ dropped from `72.61` in `2019` to `70.87` in `2021`, first usable at origin `2023`); WPP 2024 (`July 2024`, global $e_0$ recovered to `72.6398` vs. `72.6093` in `2019`, lifting `2022` starting at origin `2025`). *(Note: different global sources disagree on `2022` vs. `2023` recovery; these global averages cannot establish the exact date our Wikimedia cohort's mortality recovered.)*

![Chart 2: Annual SMR Series and 2026 Specification Sensitivity](outputs/chart2_smr_and_rolling_forecasts.png)

### 3.2 `2000–2026` Annual Scan & Positive Controls
- Across the `27` years (`2000–2026`) under the primary WHO July COVID-19 rule ([`outputs/v2_annual_scan_2000_2026_who_july.csv`](outputs/v2_annual_scan_2000_2026_who_july.csv)), `25/27` (`92.6%`) fall inside the 95% Student-$t$ PI, with only `2020` (`326` vs. `276.26`, `SMR = 1.180`, `p = 0.0195`, `p_Bonferroni = 0.528`, `q_BH = 0.447`) and `2017` (`295` vs. `246.82`, `SMR = 1.195`, `p = 0.0368`, `p_Bonferroni = 0.994`, `q_BH = 0.447`) nominally below `0.05`. No year clears family-wise Bonferroni (`0.05/27`) or BH-FDR (`q < 0.05`) in the multi-decade scan.
- **Held-out 2020 positive control:** Against `2010–2019` flat rates, `2020` is detected at `p = 0.0195` (`18–99`) and `p = 0.0099` (`65–99`: `285` vs. `232.52`, `SMR = 1.226`); against `2005–2019` log-linear trend, `p = 0.101` (`18–99`: `284.81` exp) and `p = 0.0338` (`65–99`).
- **WWII control (`1939–1947`, ages `15–44`, full calendar years vs. `1925–1938`):** Dedicated 9-year Bonferroni column (`p_bonferroni_wwii_9y`) confirms `1943` (`SMR = 2.281`, nominal `p = 0.0034`, `p_Bonf = 0.030`), `1944` (`SMR = 3.188`, `p = 3.4e-5`, `p_Bonf = 0.00031`), and `1945` (`SMR = 3.360`, `p = 1.6e-5`, `p_Bonf = 0.00014`), whereas `1942` (`SMR = 1.961`, nominal `p = 0.019`, `p_Bonf = 0.175`) does not clear 9-year Bonferroni; `1946–1947` return to baseline (`SMR = 1.100, 0.666`).

---

## 4. Age Strata, Fame Tests, Reporting Lag & Structural Sensitivities

### 4.1 Secondary Age Strata & Sitelink Tiers
All `20` non-duplicate secondary strata and unique sitelink threshold contrasts remain well within `95%` intervals (**`BH q = 0.981`**, computed exclusively across secondary/unique threshold tests while leaving the 4 Holm primary rows and duplicate threshold aliases blank; [`outputs/v2_2026_primary_and_strata.csv`](outputs/v2_2026_primary_and_strata.csv)):
- **Bridge strata:** `18–74` (`81` vs. `81.70`, `SMR = 0.991`, `p = 0.943`), `75–99` (`217` vs. `219.56`, `SMR = 0.988`, `p = 0.874`).
- **5 finer bands:** `18–49` (`18` vs. `19.81`, `SMR = 0.909`, `p = 0.707`), `50–64` (`24` vs. `25.53`, `SMR = 0.940`, `p = 0.780`), `65–74` (`39` vs. `36.35`, `SMR = 1.073`, `p = 0.783`), `75–84` (`81` vs. `83.87`, `SMR = 0.966`, `p = 0.818`), `85–99` (`136` vs. `135.70`, `SMR = 1.002`, `p = 0.981`).
- **Unweighted sitelink tiers:** `25–34` (`145` vs. `156.39`, `SMR = 0.927`, `p = 0.411`), `35–49` (`87` vs. `80.02`, `SMR = 1.087`, `p = 0.479`), `50–99` (`59` vs. `56.13`, `SMR = 1.051`, `p = 0.751`), `100+` (`7` vs. `8.57`, `SMR = 0.816`, `p = 0.714`; `7` merged bands).
- **Sensitivity weight scales (WHO July rule):** `log1p(sitelinks)` (`1,092.16` vs. `1,103.54`, `SMR = 0.990`, `p = 0.840`, `phi = 2.43`, `21/23` cov., seeded sim `p = 0.872`), `log2(sitelinks)` (`1,563.84` vs. `1,580.03`, `SMR = 0.990`, `p = 0.840`), and `sitelinks - 24` (`5,084` vs. `5,270.48`, `SMR = 0.965`, `p = 0.696`).

![Chart 3: Age-Stratified SMRs and Separate Raw-Sitelink Fame-Weighted SMR](outputs/chart3_stratified_and_fame_smr.png)

### 4.2 Data Edge-Case & Estimand Sensitivities
- **Disputed birth-date union (`73` QIDs: `66` cross-decade + `7` disjoint subchunk conflicts, `0` overlapping QIDs):** Using [`outputs/qid_conflict_audit.csv`](outputs/qid_conflict_audit.csv) (`12` deaths in `2000–2025`, `0` in `2026`), all three treatments yield `298` observed deaths in `2026` with expected counts `301.26` (*frozen canonical earlier-dob*, `p = 0.863`), `301.29` (*latest-dob*, `p = 0.862`), and `300.80` (*exclude all 73*, `p = 0.882`). Across the full `2000–2025` historical series ([`outputs/v2_73qid_conflict_history_2000_2026.csv`](outputs/v2_73qid_conflict_history_2000_2026.csv)), excluding all `73` reduces annual exposure by `22.60–31.17` person-years and expected deaths by `0.282–0.739` (`latest_dob` shifts exposure by `-4.51` to `+0.25` PY and expected deaths by `-0.072` to `+0.317`).
- **Realized vs. 1 January projected exposure:** Conditioning on 1 January living headcounts and forward survival yields `301.58` expected in `2026` (`+0.11%` above realized `301.26`, exported as a point-estimate comparison without recycling realized-exposure intervals); full `2000–2026` annual differences (`-0.42%` to `+0.84%`) appear in [`outputs/v2_jan1_projected_history_2000_2026.csv`](outputs/v2_jan1_projected_history_2000_2026.csv).
- **Cohort & window checks:** True common-support `18–89` (complete `1970–2026`) yields `217` vs. `222.37` (`SMR = 0.976`, `p = 0.741`), while true **`18–90`** (complete `1971–2026`, adding single attained age `90` with `7` deaths and `73.70` PY in `2026`) yields **`224` vs. `230.97`** (`SMR = 0.970`, `p = 0.674`); both full historical series (`1970+` and `1971+`) are exported in [`outputs/v2_common_support_history.csv`](outputs/v2_common_support_history.csv). Including `100+` gives `304` vs. `306.76` (`SMR = 0.991`, `p = 0.885`); strict `344`-day leap normalization gives `301.34` (`SMR = 0.989`, `p = 0.860`); full-year rates scaled to `2026` PY give `301.42` (`SMR = 0.989`, `p = 0.856`); excluding all persons with 1-January birth or death dates (`444` birth, `60` death all years, `0` in `2026`) gives `293` vs. `296.42` (`SMR = 0.988`, `p = 0.855`).

### 4.3 Reporting-Lag & Snapshot Limitations
- **Matched trailing-window benchmarks ([`outputs/v2_2026_fame_and_lag_checks.csv`](outputs/v2_2026_fame_and_lag_checks.csv)):**
  - *Primary v2 comparator (`18–99`, `2010–2025`):* **`23.39`** deaths per Jan–Nov month and **`8.06`** deaths in Dec 1–10.
  - *Legacy v1 comparator (`all-ages`, `2015–2025`):* **`25.59`** deaths per Jan–Nov month and **`9.27`** deaths in Dec 1–10.
  - Against `Jan 1–Oct 31` ratios (`18–99`, `2010–2025`), `2026` shows `10` vs. `8.98` expected (`Dec 1–10`, `p = 0.744`), `15` vs. `18.56` (`21 Nov–10 Dec`, `p = 0.415`), `19` vs. `25.98` (`11 Nov–10 Dec`, `p = 0.222`), and `30` vs. `33.63` (`1 Nov–10 Dec`, `p = 0.643`).
- **Early cutoffs (sensitivity among recorded deaths):** Cutting all years identically at `30 Nov` (`288` vs. `292.27`, `SMR = 0.985`, `p = 0.818`), `10 Nov` (`279` vs. `276.24`, `SMR = 1.010`, `p = 0.878`), and `31 Oct` (`268` vs. `267.97`, `SMR = 1.000`, `p = 0.999`) shows stability among *already-recorded* deaths inside the frozen snapshot; **however, early cutoffs cannot measure deaths from earlier or late 2026 that were still awaiting Wikidata entry on 10 December 2026.**
- **Sitelink recency, pre-web survivorship & snapshot caveats:** `2026` deaths at `25–29` sitelinks (`88/298 = 29.5%`) lie slightly below the `2016–2025` share (`33.5%`, binomial `p = 0.158`, implied deficit ~`17.7` deaths if `30+` sitelinks were completely captured); an exploratory post-unblinding check finds `21/30` (`70.0%`) of `1 Nov–10 Dec` deaths below `35` sitelinks vs. `124/268` (`46.3%`) in `1 Jan–31 Oct` (`Fisher p = 0.020`), while within-year Spearman correlation between death date and sitelinks is `-0.015` (`p = 0.796`). Combined hypothetical shortfall of `17.7 + 7 = 24.7` missing deaths (or `+25` deaths) would lift `2026 SMR` from `0.989` to **`1.071`** (shifted 95% upper CI **`1.230`**). Moreover, retrospective snapshot eligibility (`sitelinks >= 25` on 10 Dec 2026) selectively over-represents **pre-web historical individuals** whose fame endured into the Wikimedia era relative to transiently famous historical contemporaries, leaves unmeasured immortal person-time before reaching `25` sitelinks, counts Wikimedia sister-project sitelinks, and does not stratify by country, sex, or cause of death.

---

## 5. Power and Precision

With ~`300` deaths per year across `10` reference years (`df = 9`), this archive is powered to detect only substantial annual mortality shocks—**not** subtle few-percent shifts—and no formal equivalence claim is made. Full results across all **4 primary endpoints × 4 rolling baselines** appear in [`outputs/v2_precision_matrix_4x4.csv`](outputs/v2_precision_matrix_4x4.csv) (smallest nominal $p = 0.538$ across all 16 combinations):

| Endpoint (`18–99`) | Baseline | Obs | Exp | SMR (`95% CI`) | `90% CI` | $p$ | Nominal 80% MDE ($\alpha=0.05$) | Holm Step-1 80% MDE ($\alpha=0.0125$) |
|---|---|---:|---:|---|---|---:|---:|---:|
| **Overall count** | WHO July (`2013–19 + 23–25`) | 298 | 301.26 | `0.989` (`0.861–1.136`) | `0.884–1.106` | 0.863 | **+19.1%** | **+24.3%** |
| **Overall count** | Ten consecutive (`2016–25`) | 298 | 310.10 | `0.961` (`0.793–1.164`) | `0.823–1.123` | 0.651 | +26.2% | +33.3% |
| **Overall count** | Omit `2020–21` (`2014–19 + 22–25`) | 298 | 298.42 | `0.999` (`0.870–1.147`) | `0.893–1.117` | 0.982 | +19.2% | +24.4% |
| **Overall count** | `15y` log-linear (`2011–25`) | 298 | 309.96 | `0.961` (`0.804–1.149`) | `0.831–1.113` | 0.644 | +24.7% | +30.7% |
| **Raw sitelinks** | WHO July (`2013–19 + 23–25`) | 12,236 | 12,499.41 | `0.979` (`0.868–1.104`) | `0.888–1.079` | 0.698 | **+16.6%** | **+21.0%** |
| **Premature `18–64`** | WHO July (`2013–19 + 23–25`) | 42 | 45.34 | `0.926` (`0.642–1.336`) | `0.688–1.246` | 0.648 | **+49.2%** | **+62.5%** |
| **Older `65–99`** | WHO July (`2013–19 + 23–25`) | 256 | 255.92 | `1.000` (`0.862–1.161`) | `0.886–1.129` | 0.996 | **+20.8%** | **+26.4%** |
| **Older `65–99`** | Ten consecutive (`2016–25`) | 256 | 264.59 | `0.968` (`0.768–1.219`) | `0.802–1.167` | 0.754 | **+31.6%** | **+40.2%** |

---

## 6. Top 15 Highest-Sitelink 2026 YTD Recorded Deaths (`18–99`) & Backfill Plan

Sorted deterministically by `["sitelinks", "id"]` from [`outputs/top50_deaths_2026_ytd_labeled.csv`](outputs/top50_deaths_2026_ytd_labeled.csv):

| Rank | QID | Name | Birth Year | Attained Age | Death Date | Sitelinks | Description |
|---:|---|---|---:|---:|---|---:|---|
| 1 | `Q57336` | Ali Khamenei | 1939 | 86 | 2026-02-28 | 162 | Supreme Leader of Iran from 1989 to 2026 |
| 2 | `Q47213` | Warren Buffett | 1930 | 96 | 2026-12-01 | 150 | American businessman and investor (1930–2026) |
| 3 | `Q180453` | Dolly Parton | 1946 | 80 | 2026-08-25 | 126 | American singer-songwriter (1946–2026) |
| 4 | `Q123351` | Michael Caine | 1933 | 93 | 2026-12-01 | 112 | English actor (1933–2026) |
| 5 | `Q2673` | Chuck Norris | 1940 | 86 | 2026-03-19 | 110 | American martial artist and action actor (1940–2026) |
| 6 | `Q57287` | Harald V of Norway | 1937 | 89 | 2026-08-28 | 108 | King of Norway from 1991 to 2026 (1937–2026) |
| 7 | `Q76357` | Jürgen Habermas | 1929 | 96 | 2026-03-14 | 104 | German sociologist and philosopher (1929–2026) |
| 8 | `Q16296` | Patrick Stewart | 1940 | 86 | 2026-10-28 | 94 | English actor (1940–2026) |
| 9 | `Q171736` | Robert Duvall | 1931 | 95 | 2026-02-15 | 94 | American actor and director (1931–2026) |
| 10 | `Q7426` | Ada Yonath | 1939 | 87 | 2026-08-31 | 91 | Israeli structural biologist and Nobel laureate (1939–2026) |
| 11 | `Q231178` | Gloria Steinem | 1934 | 92 | 2026-09-02 | 88 | American feminist activist and journalist (1934–2026) |
| 12 | `Q93167` | Ratko Mladić | 1943 | 83 | 2026-08-27 | 80 | convicted war criminal and general of the Bosnian Serb military (1942–2026) |
| 13 | `Q101137` | Yasuo Fukuda | 1936 | 90 | 2026-10-22 | 79 | Prime Minister of Japan from 2007 to 2008 (1936–2026) |
| 14 | `Q151746` | François Englert | 1932 | 93 | 2026-06-18 | 76 | Belgian theoretical physicist (1932–2026) |
| 15 | `Q193368` | Ted Turner | 1938 | 87 | 2026-05-06 | 74 | American media mogul (1938–2026) |

**Planned Backfill Follow-Up (`March 2027` +3 mo & `December 2027` +12 mo):** [`outputs/backfill_qid_manifest.csv`](outputs/backfill_qid_manifest.csv) indexes all `41,297` frozen QIDs (`41,290` cohort + `7` excluded records) for direct batch re-querying (`python fetch_wikidata.py --backfill-qids --execute-backfill`). Each wave writes raw statements and deterministically adjudicated outcomes into `outputs/backfill_waves/` without overwriting the frozen manifest, alongside a fresh decade pull to enumerate new cohort entries. *(Note: distinguishing a newly appearing item caused by a post-mortem sitelink threshold crossing from a delayed birth/notability edit requires dated revision history rather than a later snapshot alone.)*
