# v2 Analysis Plan: 2026 Wikidata Celebrity Mortality Study

- **Plan Date:** 11 December 2026 (retrospective v2 specification, revised after PR #2 methods review and fixed prior to v2 implementation)
- **Baseline Frozen Commit (`v1`):** `4f12840ec9e45e46721c3fda38f9d20e805f69d3` (repository frozen at `bced57c14a1b4ec25ee506200e9627e70d68abb0`)
- **Linked Issue & Draft PR:** [`Seymo98/dead-celebrity#1`](https://github.com/Seymo98/dead-celebrity/issues/1) · [`Seymo98/dead-celebrity#2`](https://github.com/Seymo98/dead-celebrity/pull/2)
- **Status:** Documentation-only draft plan awaiting final maintainer sign-off on this revision. **`v1` code, data, outputs, and `report.md` remain frozen.**

> **Retrospective Specification Disclosure:** The 2026 calendar-year outcome (`1 January–10 December 2026`) and the sensitivity comparisons across candidate models were already known when this v2 protocol was finalized. Accordingly, all primary choices below are explicitly dated and documented as a **retrospective specification fixed prior to the v2 rerun**, rather than a pre-registered prospective forecast.

---

## 1. Estimand, Frozen Input, Person-Time Rules & Primary Model

### 1.1 Scientific Question
**Primary Question:** Among individuals in the frozen 10 December 2026 Wikidata extract (born `1880–2009`, having $\ge 25$ Wikimedia sitelinks at the snapshot), did recorded mortality from **1 January through 10 December 2026** exceed recent non-pandemic background mortality—overall, stratified by age (`18–64` vs. `65–99`), or weighted by raw Wikimedia sitelinks—conditional on realized person-time at risk?

**Scope Boundary:** This estimand tests for excess recorded mortality *within the archived 10 December 2026 extract*. Because cohort membership is defined by sitelinks observed on 10 December 2026 and death dates depend on editorial completeness by that timestamp, generalizing to all notable individuals alive on 1 January 2026 requires pre-follow-up eligibility rosters and follow-up backfill checks (Section 3.3).

### 1.2 Frozen Input & Integrity Digest
- **Primary Frozen Input (Settled Canonical Source):** [`data/wikidata_combined_sl25.csv`](data/wikidata_combined_sl25.csv)
  - **Snapshot Timestamp:** `2026-12-10T23:31Z` (`41,297` rows; `41,298` lines including header)
  - **SHA-256 Digest:** `59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff`
- **Raw Decade & Subchunk Caches:** [`data/raw/wikidata_birth_*.csv`](data/raw/) (`41,363` pre-deduplication rows across 13 decade files) and [`data/raw/subchunks/`](data/raw/subchunks/) (`1950–1954` and `1955–1959`).

### 1.3 Eligibility, Data Hygiene & Exact Attained-Age Person-Time
1. **Cohort Exclusions:**
   - Exclude `1` record with death date preceding birth date.
   - Exclude `6` records whose `dod` field is a non-ISO Wikidata `"unknown value"` node (`http://www.wikidata.org/.well-known/genid/...`), representing known dead individuals with unknown death date rather than living persons (fixing `v1`'s `240` spurious living entries across `1980–2025`).
   - Retained analysis pool: **`41,290` unique individuals** (`birth_year` in `1880–2009`, `sitelinks >= 25`).
2. **Cutoff Censoring:** Any death dated after **10 December** of the target year (or after `2026-12-10` on future snapshots) is **censored as alive at the cutoff**, preserving all valid pre-cutoff person-time instead of deleting the individual's row.
3. **Like-for-Like Calendar Window:** Every calendar year $y$ is evaluated strictly over **1 January through 10 December** inclusive (`344` days in common years; `345` days in leap years). A `344`-day leap-year normalization (dropping 10 December in leap years) is included as a sensitivity check.
4. **Exact Attained-Age Person-Days & Age Bands:**
   - Each eligible person contributes exact person-days from $\max(\text{dob}, \text{Jan 1 of year } y)$ through $\min(\text{dod}, \text{Dec 10 of year } y)$, split exactly at each birthday.
   - Attained ages are grouped into **15 attained-age bands**: `18–29` (explicitly labeled as a deliberately pooled 12-year starter band), followed by 14 five-year bands: `30–34`, `35–39`, `40–44`, `45–49`, `50–54`, `55–59`, `60–64`, `65–69`, `70–74`, `75–79`, `80–84`, `85–89`, `90–94`, and `95–99`.
   - **Primary Eligible Age Range:** Attained ages **`18–99`** (fully observed without `1880` birth-cohort censoring from `1980` onward; `298` recorded 2026 deaths across `26,453.90` person-years in the existing audit). Ages **`100+`** (`6` 2026 deaths at attained ages `[100, 100, 100, 102, 102, 104]`, alongside `22` undated records aged `100+` at snapshot) are excluded from the primary analysis due to longevity-notability selection and unrecorded deaths, and reported in a sensitivity row.

### 1.4 Primary Model, Uncertainty & Scoring Rule
- **Primary Model (WHO COVID-19 PHEIC 1 July Rule):**
  - One-stage quasi-Poisson regression fitted jointly on the **ten most recent prior years in which the WHO COVID-19 Public Health Emergency of International Concern (PHEIC) was inactive on 1 July** (WHO emergency active `30 Jan 2020–5 May 2023`, excluding `2020`, `2021`, and `2022`):
    $$\log E[D_{y,a}] = \alpha_a + \log(\text{PY}_{y,a})$$
    with no calendar-trend term inside the 10-year window.
  - For target year **`2026`**, the primary reference years are **`2013–2019` and `2023–2025`**.
  - Expected 2026 deaths are computed by applying the fitted band rates $\hat{\lambda}_a = \exp(\hat{\alpha}_a)$ to realized 2026 person-years $\text{PY}_{2026, a}$, summing across eligible bands: $E_{2026} = \sum_a \hat{\lambda}_a \text{PY}_{2026, a}$.
- **Uncertainty & Predictive Distribution:**
  - Year-level Pearson overdispersion is estimated from the 10 annual reference totals (`df = 9`), floored at 1:
    $$\hat{\phi} = \max\!\left(1,\; \frac{1}{9}\sum_{r \in R_{2026}} \frac{(O_r - \hat{E}_r)^2}{\hat{E}_r}\right)$$
    where $\hat{E}_r$ are the fitted reference-window annual totals.
  - Predictive variance on the count scale combines Poisson sampling variance, overdispersion $\hat{\phi}$, and estimation variance of the age-band rates ($\hat{E}_{2026}^2 \text{Var}(\log \hat{E}_{2026})$): $\text{SD}_{\text{pred}} = \sqrt{\hat{\phi}\,\hat{E}_{2026} + \hat{E}_{2026}^2 \text{Var}(\log \hat{E}_{2026})}$. Two-sided $p$-values and 95% prediction intervals use a $t$-distribution with `df = 9` (cross-checked via seeded negative-binomial / quasi-Poisson Monte Carlo simulation).
- **Primary Scoring Rule:**
  - **Mean Continuous Ranked Probability Score (CRPS, in deaths)** across rolling out-of-sample one-year-ahead targets, paired with **95% prediction interval coverage**, **mean log predictive density (LPD)**, **mean absolute error (MAE, in deaths)**, and **$z$-score standard deviation** as calibration checks.
- **Companion Baselines & Rationale for Preference:**
  - Reported directly alongside the primary model on the identical `18–99` attained-age person-year population:
    1. **Ten consecutive prior years (`2016–2025`):** answers the complementary question of whether 2026 exceeded the cohort's *actual lived recent experience* including pandemic years (`310.10` expected in existing audit).
    2. **Ten most recent prior years omitting only `2020–2021` (`2014–2019 + 2022–2025`):** operationalizes a 2-year exclusion (`298.42` expected in existing audit).
  - **Why the WHO July Emergency Rule (`2013–2019 + 2023–2025`) is preferred:**
    1. *Zero hindsight:* WHO PHEIC status on 1 July was publicly known by 31 December of every target year (`2020–2025`), unlike UN life-expectancy revisions published 1–2 years later (which would themselves have excluded 2022 when forecasting 2023 and 2024).
    2. *External mortality alignment:* Consistent with GBD 2023, WHO Global Health Estimates, and Eurostat monthly excess series indicating continued elevation/recovery across 2022.
    3. *Avoids pandemic-distorted trends:* Including `2020–2021` inside a 15-year log-linear trend produced systematic `-11%` to `-17%` shortfalls in `2022–2024`, whereas the July rule maintains stable calibration (`80%-power nominal MDE = +19.1%`, `95% PI = 259.8–342.7` in the addendum check).
    4. *Honest disclosure of trade-offs:* The 5-year window (`2019 + 2022–2025` when omitting `2020–21`) achieved slightly lower CRPS in Claude's check (`9.8` vs. `10.6`, difference ~1 SE), but leaves only `df = 4` for dispersion; and `2020–2022` vs. `2020–2021` exclusions cannot be separated on predictive scoring alone (`23`-year CRPS `10.77` vs. `10.73`, both `22/23` coverage). Reporting all three side-by-side makes this choice fully transparent.
- **Realized Person-Time vs. 1 January Projected Exposure:**
  - The primary estimand conditions on **realized 2026 person-time** (`1 Jan–10 Dec`). A **1 January projected-exposure forecast** (projecting person-time forward from 1 January living headcounts using the reference mortality rates) will be reported as an explicit sensitivity row (`+0.15%` expected-count difference in `2026` in Claude's check; `-0.42%` to `+0.84%` across `2000–2026`).

---

## 2. Historical Evaluation, Strata, Fame Tests, Lag, Multiplicity, Power & Snapshot Limits

### 2.1 Historical One-Year Comparisons (`2000–2025`), Eligible Origins & 2020 Control
- **Eligible Forecast Origins by Rule:** Rolling rules are scored strictly on common eligible targets in `2000–2025`, while fixed post-hoc windows are explicitly restricted to `2026`-only sensitivity checks:
  - **Rolling `10`-yr rules (`WHO July COVID-19`, `Consecutive`, `Omit 2020–21`, `Real-time COVID+H1N1`), `15`-yr log-linear (with/without `2020–21`), `5`-yr ex-`2020–21` (using `2019 + 2022–2025` for `2026`), and rolling `[1980, y-1]` smoothers (natural splines, penalized GAM, Linear/Quadratic NB2):** evaluated at all **`26`** origins `2000–2025` + `2026`.
    - Under the **WHO July emergency rule**, targets `2000–2020` use `[y-10, y-1]`; `2021–2023` use `2010–2019`; `2024` uses `2011–2019 + 2023`; `2025` uses `2012–2019 + 2023–2024`; `2026` uses `2013–2019 + 2023–2025`.
  - **Fixed windows (`Pre-pandemic 2010–2019`, `Post-emergency 2023–2025` [first available for `2026`], `2005–2019` extrapolated, `Omit 2020–2023`):** explicitly marked as **`2026`-only sensitivities** (not scored over `2000–2025`).
  - **UN-based vintage rule (sensitivity):** if included in the historical table, explicitly tabulate the archived UN WPP revision, release date, event years, comparison values, and first forecast origin at which each figure was available (per `codex/baseline-review.md`, the July 2024 revision makes `2022` eligible starting at forecast `2025`).
- **Common Scoring Windows:**
  - **Primary non-emergency benchmark (`23` targets):** `2000–2025` excluding `2020, 2021, 2022`. *(Explicit caveat: this `23`-year score conditions on target years subsequently classified as outside the July COVID-19 emergency.)*
  - Report alongside the `24`-target score (omitting `2020–2021`) and full `26`-target score (`2000–2025`) so every rolling candidate is evaluated on identical target sets.
- **Pre-Specified Rolling Smoother & Trend Parameters (Training Start `1980`, Ages `18–99`, 15 Bands):**
  - *Natural cubic spline (`statsmodels` GLM + `patsy.cr`):* equidistant internal knots ($K \in \{2, 4, 6\}$) placed strictly inside `[1980, y-1]`, linear tails beyond boundary knots, categorical `C(age_band)` fixed effects (`18–29`, `30–34`, …, `95–99`), `offset(log(PY))`.
  - *Penalized Poisson GAM (`pygam.PoissonGAM`):* `f(0) + s(1, n_splines=10, spline_order=3)` (`f(0)` = categorical factor for the `15` age bands, `s(1)` = cubic B-spline on calendar year with second-derivative penalty), penalty $\lambda$ chosen via `gridsearch` minimizing UBRE/GCV on `[1980, y-1]` with `offset=log(PY)`.
  - *Global Linear & Quadratic NB2:* MLE `NegativeBinomial` on `[1980, y-1]` (uncensored `18–99`) and `[1970, y-1]` (`v1` continuity check), with Poisson fallback when $\hat{\alpha} < 10^{-6}$.
- **Positive Controls:**
  - **2020 COVID-19 Shock:** Report `2020` (`326` deaths at `18–99`) as a held-out positive control under *both* the flat `2010–2019` primary baseline (`p = 0.020` overall; `p = 0.010` at ages `65–99`) and the `15-year` log-linear trend (`p = 0.101`; `p = 0.034` at `65–99`), noting specification dependence across flexible smoothers.
  - **WWII Historical Control (`1942–1945`, ages `15–44`, full years vs. `1925–1938`):** Retain as a secondary high-magnitude shock calibration check.

### 2.2 Age Strata (Settled Decision #3)
- **Primary Stratified Tests (2 of the 4 primary 2026 tests):**
  - **Premature (`18–64`)** vs. **Older Cohort (`65–99`)**, fitted separately on the same `2013–2019 + 2023–2025` reference rule with stratum-specific dispersion $\hat{\phi}$.
- **Secondary / Bridge Strata:**
  - **`18–74`** vs. **`75–99`** (bridging Claude's blind stratification), plus 5 finer bands (`18–49`, `50–64`, `65–74`, `75–84`, `85–99`).

### 2.3 Two Separate Fame Questions & Uncertainty Definition (Settled Decision #2)
To avoid conflating total weighted mortality with relative fame among decedents, v2 separates two explicit tests (neither overlaid on unweighted count ribbons):
1. **Total Fame-Weighted Mortality Rate (1 of the 4 primary 2026 tests; Primary Weight = `raw sitelinks`):**
   - Weight both deaths ($W_y = \sum_{i \in D_y} w_i$) and realized person-years ($\text{PY}^{(w)}_{y,a} = \sum_i w_i\,\text{PY}_{i,y,a}$) by **raw Wikimedia sitelinks** ($w_i = \text{sitelinks}_i$; mean weight per 2026 decedent in existing audit = `41.06`, total `12,236`). Report `log1p(sitelinks)`, `log2(sitelinks)`, and `sitelinks - 24` as sensitivity scales, plus unweighted sitelink tiers (`25–34`, `35–49`, `50–99`, `100+`).
   - **Predictive Uncertainty & Calibration:** Estimate the quasi-Poisson age-band weighted rates on the `2013–2019 + 2023–2025` reference years (`df = 9`) with a separate year-level Pearson dispersion $\hat{\phi}_w = \max\!\left(1,\; \frac{1}{9}\sum_{r} \frac{(W_r - \hat{E}_{w,r})^2}{\hat{E}_{w,r}}\right)$ estimated **per weight scale and per baseline** (`~25.61` under 10-yr skip-`2020–21` and `~40.72` under 15-yr trend for raw sitelinks; `~2.53–5.03` for `log1p`). Construct prediction intervals and two-sided $p$-values on the Student-$t$ scale (`df = 9`) using $\text{SD}_{w,\text{pred}} = \sqrt{\hat{\phi}_w \hat{E}_{w,2026} + \hat{E}_{w,2026}^2 \text{Var}(\log \hat{E}_{w,2026})}$. Cross-check via a **seeded (`seed = 20261211`) individual-level compound simulation** carrying each person's exact weight $w_i$ and calibrated annual frailty variance, and verify historical `23`-year and `26`-year 95% PI coverage and CRPS on the weighted series.
2. **Disproportionate Fame Among Decedents (Composition Test):**
   - Conditional on each observed death date's attained-age risk set (sampling age peers **eligible on that exact death date**, holding each band's daily death count fixed), permute death labels `50,000` times (`seed = 20261211`) to test whether those who died in 2026 had higher sitelinks than living peers of the same attained age.
   - **Historical Baseline Calibration:** Because Claude's `−0.78` mean $z$-score (`2000–2025`) used `1 January` risk sets, v2 will compute and report the full `2000–2025` historical composition $z$-score distribution using the **exact death-date attained-age risk sets** alongside the 2026 $p$-value.

### 2.4 Reporting-Lag & Completeness Checks
1. **Trailing Window Diagnostics (Populations & Periods Explicitly Matched):**
   - Compare `Dec 1–10`, `Nov 21–Dec 10`, `Nov 11–Dec 10`, and `Nov 1–Dec 10` counts against `Jan 1–Oct 31` ratios across prior years.
   - Clearly label both historical benchmarks wherever cited:
     - **Attained ages `18–99`, `2010–2025` (primary v2 comparator):** **`23.39`** deaths per Jan–Nov month and **`8.06`** deaths during Dec 1–10.
     - **All-ages, `2015–2025` (`v1` legacy comparator):** **`25.59`** deaths per Jan–Nov month (`281.45/yr`) and **`9.27`** deaths during Dec 1–10.
2. **Early-Cutoff Sensitivities:** Re-run the primary model cutting every year identically at **30 November**, **10 November**, and **31 October**.
3. **Sitelink-Recency Probes:** Report `25–29` sitelink share, `25–34` vs. `35+` SMR contrast, within-year Spearman correlation of death date with sitelinks, and the exploratory `Nov 1–Dec 10` `<35`-sitelink share (`21/30` vs. `124/268`, explicitly labeled as post-unblinding exploratory).

### 2.5 Multiplicity, Power & Precision, and Snapshot Limits
- **Multiplicity:**
  - Apply **Holm–Bonferroni** across the **4 prespecified primary 2026 tests**: `(1) Overall 18–99`, `(2) Raw-sitelink Fame-weighted 18–99`, `(3) Premature 18–64`, `(4) Older 65–99`.
  - Apply **Benjamini–Hochberg FDR** across the full secondary/exploratory 2026 subgroup table and separately (**Bonferroni + BH-FDR**) across the `2000–2026` annual scan.
- **Power and Precision:**
  - Title the section **"Power and precision"** (making no formal equivalence claim).
  - Recompute and report **both** (a) **nominal ($\alpha = 0.05$, two-sided) 80%-power Minimum Detectable Excess (MDE)** (`~19.1%` for overall `18–99` count under the WHO July rule) and (b) **conservative Holm step-1 ($\alpha = 0.0125$, two-sided) 80%-power MDE** (`~24.3%` for overall `18–99` count), alongside 95% and 90% SMR confidence intervals for all 4 primary tests and each baseline sensitivity (`consecutive 10-yr`, `2020–21 omit`, `15-yr trend`). Also show how hypothetical combined late-year reporting and threshold shortfalls (e.g., `+25` deaths shifting `1.00 → 1.08`) widen the upper confidence bound.
- **Single-Snapshot Limits:** Explicitly enumerate immortal person-time before reaching 25 sitelinks, post-mortem sitelink additions, pre-web historical survivorship, inclusion of Wikimedia sister-project sitelinks, absence of cause-of-death/country/sex adjustment, and potential late-2026 editorial delay.

---

## 3. Point-by-Point Referee Response Table, Settled Decisions & Sub-Plans

### 3.1 Consolidated Audit & Response Table

| ID | Issue / Correction | Source | v2 Decision | Rationale | Implementation / Verification Check |
|---|---|---|---|---|---|
| **C1** | Global Quadratic NB2 boundary turn-up (`335.0`, `SMR=1.052`) & trend sensitivity | Grok #1 & Clarification; Codex §2; Claude §2.5 | **Accepted.** Replace global quadratic with local 10-yr WHO-emergency model; demote quadratic/splines/GAM to trend sensitivity | Quadratic overpredicted `2022–2025`; smoothers span `~300–340`, so *"below trend"* is benchmark-dependent | Report 23-yr CRPS/coverage for all rolling models; drop *"below trend (1.052)"* prose |
| **C2** | Scope overreach, retrospective snapshot eligibility, completeness & power | Codex Critical #1–#2; Grok Bullet 4; Claude §1, §3, §8 | **Accepted.** Scope strictly to archived extract through Dec 10; add **"Power and precision"** + lag cutoffs + backfill plan | Single Dec 2026 snapshot cannot measure backfill or pre-fame eligibility; `~300` deaths/yr detects only large shocks | Re-scope title/verdict; report nominal & Holm step-1 MDEs; run `Nov 30`/`Nov 10`/`Oct 31` cutoffs |
| **M1** | In-sample baseline leakage (`1980–2025` offset recycled) & realized vs. 1 Jan conditioning | Grok #2; Codex §1 & Issue #1; Claude §1 | **Accepted.** Fit one-stage model strictly on `[y-10_elig]` prior years; label estimand conditional on realized exposure + add 1 Jan projection row | Eliminates outcome recycling (`obs==exp` in baseline) and clarifies conditioning | Verify `y` never contributes to its own reference rates/dispersion; compare realized vs. 1 Jan row |
| **M2** | `age = y - birth_year`, coarse bins, `1880` truncation, `100+` missing deaths, `6` unknown `P570` (`genid`) rows, post-cutoff deletion | Codex §1, §3–4, #5; Grok #4; Claude §1–2 | **Accepted.** Exclude `6` `genid` rows; censor `> Dec 10` instead of dropping; exact birthday person-days in `15` bands (`18–29`, `30–99`), cap primary at `18–99` | Fixes `240` spurious entries, `376` misclassified `64→65`, `12` aged `17`, and `100+` bias | Assert `0` `genid` rows in risk set; reproduce `298` deaths & `26,453.90` PY from frozen CSV |
| **M3** | `Gamma-GLM` on summed weights; two distinct fame questions; off-center permutation null | Grok #5; Codex §1, #7 & Issue #1; Claude §2.7 & §2.6; PR #2 Rev. 3 | **Accepted.** Drop `Gamma-GLM`; use (a) raw-sitelink quasi-Poisson with own $\hat{\phi}_w$ + seeded simulation check and (b) exact death-date peer permutation + `2000–2025` exact death-date $z$ distribution | Summed weights are not Gamma-distributed; historical dead skew below living peers | Verify $\hat{\phi}_w$ and 23/26-yr coverage for weighted totals; recompute `2000–2025` exact death-date permutation $z$s |
| **M4** | `66` cross-decade + `7` subchunk (`73` disjoint) birth conflicts, `--force` bug, missing statement precision | Codex §1 & #6; PR #2 Rev. 1 | **Accepted.** Fix `--force` propagation & raw `psv:` archiving in `fetch_wikidata.py` for future pulls; keep frozen CSV primary & run union `73`-QID sensitivity | Prevents order-dependent QID selection on future pulls while preserving exact `59f5fca...` benchmark | Unit-test `--force` subchunk overwrite; verify `301.26` / `301.29` / `300.80` across `73` QIDs |
| **R1** | `RESPONSE_TO_REFEREES.md` typo: ten-year ratio printed as `0.997` instead of `0.957` (`304/317.503`) | Codex Issue #1 (Corr. 1); Claude §2.2 | **Accepted.** Correct to `0.957` (`304 / 317.503`) in plan and final documentation | `0.997` was `317.503 / 318.574` (multiplier vs. fixed standard), not `Obs/Exp` | Arithmetic check verified: `304 / 317.503 = 0.95747` |
| **R2** | Baseline handling of `2020–2022` (WHO July PHEIC rule vs. consecutive vs. `2020–2021` + H1N1 rule) & eligible forecast origins | Codex Issue #1 addendum; Claude v2/v3; PR #2 Rev. 2 | **Accepted.** Adopt WHO July COVID-19 rule (`2013–2019 + 2023–2025`) as primary; mark fixed windows as `2026`-only; fix spline/GAM/UN specs | Operational public rule without hindsight; fixed windows cannot score `2000–2025` | Verify exact year lists & eligible origins (`forecasts-by-year.csv` match); report `23`-yr CRPS `10.77` |
| **R3** | Common-support age range (`18–89` from `1970`, or `18–90` from `1971`) & `18–29` label | Codex Issue #1; Claude §2.7 | **Accepted.** Use **`18–89` from `1970`** (and **`18–90` from `1971`**) for common-support check; label `18–29` as 12-year band | July 1879 births could still be age `90` in Jan 1970 under `1880` floor | Verify `oldest_fully_observed_age == 89` in `1970` under attained-age person-days |
| **R4** | Recompute power for chosen v2 design; label nominal vs. Holm-adjusted power; rename **"Power and precision"** | Codex Issue #1; Claude §2.3–4; PR #2 Rev. 4 | **Accepted.** Report nominal ($\alpha=0.05$: `~19.1%`) and conservative Holm step-1 ($\alpha=0.0125$: `~24.3%`) MDEs; no equivalence claim | Distinguishes single-test precision from conservative family-wise threshold | Recompute `mde80_pct` at both $\alpha=0.05$ and $\alpha=0.0125$ for all 4 primary tests |
| **R5** | Score all rolling models on common `23`-year non-emergency set (`2000–2025` excl. `2020–22`) + publish all `26` | Codex addendum (`baseline-review.md`); PR #2 Rev. 2 | **Accepted.** Publish all `26` target rows and score rolling rules on `23`-year, `24`-year, and `26`-year sets; note `23`-yr conditioning | Isolates non-emergency predictive performance while preserving `2020` control | Match `common-year-forecast-scores.csv` across all rolling baseline rules |
| **R6** | Backfill follow-up must track all `41,297` original QIDs; lag baselines must match stated ages & years | PR #2 Rev. 5 & Rev. 6 | **Accepted.** Query all `41,297` QIDs with flags for `41,290` + `7` excluded; label both `18–99 (2010–25: 23.39 / 8.06)` and `all-ages (2015–25: 25.59 / 9.27)` lag baselines | Keeps original exclusions observable for corrected dates; removes age/period mismatch in lag table | Verify exact QID list (`41,297`) and exact lag denominators (`23.39`/`8.06` vs `25.59`/`9.27`) |
| **m1** | Charts 2–3 mixed `Fame_SMR` onto count ribbons and joined fitted history to 2026 forecast | Codex §3 & #8 | **Accepted.** Separate `Fame_SMR` into its own panel/chart; visually separate `≤2025` vs. `2026` forecast | Prevents misreading unweighted prediction ribbons as bounds for weighted ratios | Visual inspection of regenerated PNGs |
| **m2** | Terminology (*"Wikimedia sitelinks"*), `323` label, leap-year `344`-day check | Codex #8; Referee #1 §1 | **Accepted.** Fix all labels; label `323` as linear rate extrapolation; add `344`-day leap-year sensitivity | Fixes wording precision (`wikibase:sitelinks` includes sister projects) | Text audit + `344`-day sensitivity check (`~0.001` SMR shift) |
| **m3** | Autocorrelation wording (`DW = 1.470`, `r_1 = 0.264`) & Jan 1 heaping footnote (`45` death / `445` birth Jan 1s) | Grok #7; Codex §2 & §3 | **Accepted.** Qualify residual correlation accurately; footnote both birth and death Jan 1 heaping + No-Jan-1 sensitivity | Avoids overstating autocorrelation removal and documents year-only fallback | Check DW/lag-1 residual autocorrelation on v2 primary rolling residuals |
| **m4** | Deterministic tie-breaking (`["sitelinks", "id"]`) in `top50` export | Codex #9 | **Accepted.** Sort by `["sitelinks", "id"]` ascending on `id` | `3` QIDs tie at `54` sitelinks in 2026 | Verify identical `top50` CSV across repeated runs |

---

### 3.2 Settled Protocol Decisions (Confirmed 11 December 2026; Zero Unresolved Decisions)
Following maintainer and Referee #1 review of commit `576440f`, all three previously open decisions are now settled and locked into the v2 specification:

1. **Settled Decision 1 — Canonical Input & Birth-Date Conflicts:** Use the frozen merged CSV [`data/wikidata_combined_sl25.csv`](data/wikidata_combined_sl25.csv) (`SHA-256: 59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff`) as the canonical primary input. Assess the **`73` disjoint disputed birth-date QIDs** in explicit sensitivity analyses (Section 3.3).
2. **Settled Decision 2 — Primary Total Fame-Weighting Scale:** Use **raw Wikimedia sitelinks** for the primary total fame-weighted rate in the 4-test Holm family, with `log1p(sitelinks)`, `log2(sitelinks)`, and `sitelinks - 24` reported as sensitivity scales.
3. **Settled Decision 3 — Primary Age Stratification Pair:** Keep attained ages **`18–64` and `65–99`** as the two primary age strata in the 4-test Holm family, with the **`18–74` / `75–99`** split and 5 finer bands reported as secondary.

---

### 3.3 Specific Sub-Plans (Data Edge Cases, Sensitivity Suite & Future Backfill)
1. **Disputed QIDs (All `73` Disjoint Conflicts):**
   - Report both sources separately: **`66`** cross-decade birth-year conflicts across `data/raw/wikidata_birth_*.csv` and **`7`** disjoint birth-year conflicts across `data/raw/subchunks/wikidata_birth_1950_1954_sl25.csv` vs. `1955_1959` (`73` unique QIDs total; all retain the *earlier* birth date in `data/wikidata_combined_sl25.csv`, accounting for `12` Jan 1–Dec 10 deaths in `2000–2025` and `0` in `2026`).
   - Run the adjudication sensitivity on their **union (`73` QIDs)** comparing *frozen earlier-dob* (`301.26` expected) vs. *latest-dob* (`301.29` expected) vs. *exclude all 73* (`300.80` expected; `298` observed throughout).
   - For future `fetch_wikidata.py` pulls, propagate `--force` into `SUB_DIR`, query `wikibase:BestRank` / `timePrecision` / `timeCalendarModel` via `psv:`, and archive raw pre-deduplication statements.
2. **Unknown Death Dates (`6` `genid` `P570` rows):** Detect any non-empty `dod` string failing ISO date parsing (`parse_iso_date(dod) == (None, None, None)` while `pd.notna(dod)`), log the QIDs explicitly, and exclude them from primary risk sets and events (while flagging them for backfill tracking).
3. **Cutoff Censoring:** Retain individuals with `death_date > cutoff` as alive and contributing person-days up to `cutoff`, with `died_in_window = 0`.
4. **Common Age Support:** Add dedicated `common-support` sensitivities covering **attained ages `18–89` from `1970–2026`** and **attained ages `18–90` from `1971–2026`**, avoiding partial coverage of attained age `90` in `1970` under the `1880` birth-year floor.
5. **Trend & Baseline Sensitivity Suite (on identical `18–99` person-days):**
   - *Rolling baselines (scored over `2000–2025`):* WHO July COVID-19 rule (`2013–2019 + 2023–2025`, primary), ten consecutive (`2016–2025`), omit `2020–2021` (`2014–2019 + 2022–2025`), real-time emergency rule omitting COVID-19 + H1N1 (`2009–10`, `2020–22`), `15-year` log-linear (with and without `2020–21`), `5-year` ex-`2020–21` (`2019 + 2022–2025` for `2026`), natural cubic spline ($K \in \{2,4,6\}$ internal knots on `[1980, y-1]`), penalized Poisson GAM (`pygam`, `n_splines=10`), and global `[1980, y-1]` / `[1970, y-1]` Linear and Quadratic NB2.
   - *`2026`-only fixed/truncated windows (explicitly marked as non-rolling):* omit every calendar year touched by PHEIC (`2020–2023`), 8-year `2016–2025` ex `2020–21`, pre-pandemic `2010–2019`, post-emergency `2023–2025`, and `2005–2019` 7-year extrapolation.
6. **Later Backfill Check Protocol (3-Month & 12-Month Follow-Up):**
   - Scheduled re-pulls in **March 2027 (+3 months)** and **December 2027 (+12 months)**:
     1. *Frozen-ID query:* Query **all `41,297` original QIDs** directly regardless of subsequent sitelink count or death status, carrying flags separating the `41,290` analyzed cohort from the `7` original exclusions (`1` death-before-birth + `6` `genid` unknown-value `dod` rows) so living controls, newly recorded deaths, and corrected/resolved dates remain observable.
     2. *Cohort-entry query:* Re-run the full birth-decade query (`1880–2009`, `sitelinks >= 25`) to enumerate newly qualifying QIDs separately and log QID merges/redirects or newly created items.
     3. *Classification (`<= 2026-12-10` death-date cutoff):* Apply the `10 December 2026` death-date cutoff when classifying new deaths vs. living controls, and compare sitelink growth among 2026 decedents against age-matched living controls. *(Explicit caveat: attributing a newly appearing item strictly to a post-mortem sitelink threshold crossing requires dated sitelink revision history rather than a later snapshot alone.)*

---

## 4. Implementation Sequence, Planned Outputs & Verification Checks

### 4.1 Implementation Sequence (Separate Linked PR After Plan Approval)
1. **Step 1 — Fetcher Hardening (`fetch_wikidata.py`):** Fix `--force` propagation into `SUB_DIR`, add optional `psv:` rank/precision preservation for future pulls, and add a raw-conflict audit helper inspecting `data/raw/` (`66` cross-decade + `7` subchunk = `73` disjoint QIDs) without altering `data/wikidata_combined_sl25.csv`.
2. **Step 2 — Clean Person-Day Engine & Modeling (`analyze_mortality.py`):** Implement exact birthday-split person-day exposure (`18–99`, 15 bands `18–29` + `30–99`), `6` `genid` exclusions, cutoff censoring, rolling `2000–2025` evaluator (CRPS, LPD, MAE, 95% coverage), primary WHO July emergency model + all rolling/`2026`-only sensitivity suites, raw-sitelink quasi-Poisson fame model (`seed=20261211` simulation check) + exact death-date permutation (`2000–2025` exact death-date $z$ baseline), matched lag diagnostics/cutoffs, nominal (`α=0.05`) + Holm step-1 (`α=0.0125`) MDEs, `73`-QID conflict sensitivity, and deterministic `["sitelinks", "id"]` top-50 sorting.
3. **Step 3 — Visual & Report Regeneration (`outputs/`, `report.md`, `README.md`, `RESPONSE_TO_REFEREES.md`):**
   - Separate `Fame_SMR` from unweighted count ribbons; separate `≤ 2025` rolling evaluation from `2026` target; label all intervals with outcome, distribution, and reference rule.
   - Update `RESPONSE_TO_REFEREES.md` (fixing `0.957` ratio) and rewrite `report.md` / `README.md` with archived-cohort scope, Power and precision section, full 26-year + 23-year common tables, and `2020` control results.

### 4.2 Planned v2 Output Artifacts
- `outputs/v2_annual_forecasts_2000_2026.csv` (all `26` historical rows + `2026` across all rolling rules)
- `outputs/v2_common_year_scores.csv` (`23`-year non-emergency, `24`-year, and `26`-year CRPS / MAE / LPD / coverage scores)
- `outputs/v2_2026_primary_and_strata.csv` (4 Holm-adjusted primary tests + secondary strata, nominal & Holm-adjusted MDEs, `73`-QID conflict sensitivity, and trend/baseline sensitivity rows)
- `outputs/v2_2026_fame_and_lag_checks.csv` (raw & log fame-weighted rates, exact death-date permutation $z$ + `2000–2025` exact death-date distribution, matched lag windows & early cutoffs)
- `outputs/v2_analysis_summary.json` (complete structured results + input SHA-256 + `73`-QID conflict summary)
- `outputs/chart1_deaths_vs_population.png`, `outputs/chart2_smr_and_rolling_forecasts.png`, `outputs/chart3_stratified_and_fame_smr.png`

### 4.3 Clean-Reproduction Checks & Benchmark Distinction
1. **Clean Environment Check:** Build a fresh virtualenv from `requirements.txt` and verify `shasum -a 256 data/wikidata_combined_sl25.csv` matches `59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff`.
2. **Independent Benchmarks Already Available (Frozen Extract, `41,290` rows, `18–99` attained age):**
   - `2026` realized person-years: **`26,453.90`**; observed deaths: **`298`** (`42` aged `18–64`, `256` aged `65–99`; `6` excluded at `100–104`).
   - Primary WHO July rule (`2013–2019 + 2023–2025`) expected: **`301.26`** (`SMR = 0.9892`, `95% PI = 259.8–342.7`, `p = 0.8627`, `42 vs. 45.34` at `18–64`, `256 vs. 255.92` at `65–99`).
   - Ten consecutive years (`2016–2025`) expected: **`310.10`** (`SMR = 0.961`, `p = 0.651`); omit `2020–2021` (`2014–2019 + 2022–2025`) expected: **`298.42`** (`SMR = 0.999`, `p = 0.982`).
   - `23`-year common CRPS benchmarks (`codex/common-year-forecast-scores.csv`): **`10.77`** (WHO July rule), **`10.73`** (`2020–21` omit), **`11.16`** (consecutive), all covering `22/23` targets.
   - `73`-QID union conflict sensitivity benchmarks: **`301.26`** (frozen earlier-dob), **`301.29`** (latest-dob), **`300.80`** (exclude all 73), all with `298` observed in `2026`.
3. **Distinguishing Benchmark Shifts After Any Alternative Adjudication:**
   - Under the settled canonical frozen input (`wikidata_combined_sl25.csv`, `59f5fca...`), all primary `2026` and `23`-year numbers will reproduce the benchmarks above directly (reconciling any trivial `18–29` vs. `0–29` starter-band notation difference explicitly—note `0` deaths occur below age `18` in `2026`).
   - Under the `73`-QID *latest-dob* and *exclude-73* sensitivities (`12` Jan 1–Dec 10 deaths in `2000–2025`, `0` in `2026`), differences in `2000–2025` historical person-years and expected counts will be logged explicitly against the frozen-CSV benchmarks above.
