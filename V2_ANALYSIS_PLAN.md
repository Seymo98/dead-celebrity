# v2 Analysis Plan: 2026 Wikidata Celebrity Mortality Study

- **Plan Date:** 11 December 2026 (retrospective v2 specification, fixed prior to v2 implementation)
- **Baseline Frozen Commit (`v1`):** `4f12840ec9e45e46721c3fda38f9d20e805f69d3` (repository frozen at `bced57c14a1b4ec25ee506200e9627e70d68abb0`)
- **Linked Issue:** [`Seymo98/dead-celebrity#1`](https://github.com/Seymo98/dead-celebrity/issues/1)
- **Status:** Documentation-only draft plan for methods review. **`v1` code, data, outputs, and `report.md` remain frozen.**

> **Retrospective Specification Disclosure:** The 2026 calendar-year outcome (`1 January–10 December 2026`) and the sensitivity comparisons across candidate models were already known when this v2 protocol was selected. Accordingly, all primary choices below are explicitly dated and documented as a **retrospective specification fixed prior to the v2 rerun**, rather than a pre-registered prospective forecast.

---

## 1. Estimand, Frozen Input, Person-Time Rules & Primary Model

### 1.1 Scientific Question
**Primary Question:** Among individuals in the frozen 10 December 2026 Wikidata extract (born `1880–2009`, having $\ge 25$ Wikimedia sitelinks at the snapshot), did recorded mortality from **1 January through 10 December 2026** exceed recent non-pandemic background mortality—overall, stratified by age (`18–64` vs. `65–99`), or weighted by Wikimedia sitelinks—conditional on realized person-time at risk?

**Scope Boundary:** This estimand tests for excess recorded mortality *within the archived 10 December 2026 extract*. Because cohort membership is defined by sitelinks observed on 10 December 2026 and death dates depend on editorial completeness by that timestamp, generalizing to all notable individuals alive on 1 January 2026 requires external eligibility rosters and follow-up backfill checks (Section 3.3).

### 1.2 Frozen Input & Integrity Digest
- **Primary Frozen Input:** [`data/wikidata_combined_sl25.csv`](data/wikidata_combined_sl25.csv)
  - **Snapshot Timestamp:** `2026-12-10T23:31Z` (`41,297` rows; `41,298` lines including header)
  - **SHA-256 Digest:** `59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff`
- **Raw Decade Caches:** [`data/raw/wikidata_birth_*.csv`](data/raw/) (`41,363` pre-deduplication rows across 13 decade files + 2 subchunks in `data/raw/subchunks/`).

### 1.3 Eligibility, Data Hygiene & Exact Attained-Age Person-Time
1. **Cohort Exclusions:**
   - Exclude `1` record with death date preceding birth date.
   - Exclude `6` records whose `dod` field is a non-ISO Wikidata `"unknown value"` node (`http://www.wikidata.org/.well-known/genid/...`), which represent known dead individuals with unknown death date rather than living persons (fixing `v1`'s `240` spurious living entries across `1980–2025`).
   - Retained analysis pool: **`41,290` unique individuals** (`birth_year` in `1880–2009`, `sitelinks >= 25`).
2. **Cutoff Censoring:** Any death dated after **10 December** of the target year (or after `2026-12-10` on future snapshots) is **censored as alive at the cutoff**, preserving all valid pre-cutoff person-time instead of deleting the individual's row.
3. **Like-for-Like Calendar Window:** Every calendar year $y$ is evaluated strictly over **1 January through 10 December** inclusive (`344` days in common years; `345` days in leap years). A `344`-day leap-year normalization (dropping 10 December in leap years) is included as a sensitivity check.
4. **Exact Attained-Age Person-Days & Age Bands:**
   - Each eligible person contributes exact person-days from $\max(\text{dob}, \text{Jan 1 of year } y)$ through $\min(\text{dod}, \text{Dec 10 of year } y)$, split exactly at each birthday.
   - Attained ages are grouped into **15 attained-age bands**: `18–29` (explicitly labeled as a deliberately pooled 12-year starter band), followed by 14 five-year bands: `30–34`, `35–39`, `40–44`, `45–49`, `50–54`, `55–59`, `60–64`, `65–69`, `70–74`, `75–79`, `80–84`, `85–89`, `90–94`, and `95–99`.
   - **Primary Eligible Age Range:** Attained ages **`18–99`** (fully observed without `1880` birth-cohort censoring from `1980` onward; `298` recorded 2026 deaths across `26,453.90` person-years in the existing audit). Ages **`100+`** (`6` 2026 deaths at attained ages `[100, 100, 100, 102, 102, 104]`, alongside `22` undated records aged `100+` at snapshot) are excluded from the primary analysis due to longevity-notability selection and unrecorded deaths, and reported in a sensitivity row.

### 1.4 Primary Model, Uncertainty & Scoring Rule
- **Primary Model (WHO July Emergency Rule):**
  - One-stage quasi-Poisson regression fitted jointly on the **ten most recent prior years in which the WHO COVID-19 Public Health Emergency of International Concern (PHEIC) was inactive on 1 July** (WHO emergency active from `30 Jan 2020` to `5 May 2023`, making `2020`, `2021`, and `2022` inactive-rule exclusions):
    $$\log E[D_{y,a}] = \alpha_a + \log(\text{PY}_{y,a})$$
    with no calendar-trend term inside the 10-year window.
  - For target year **`2026`**, the primary reference years are **`2013–2019` and `2023–2025`**.
  - Expected 2026 deaths are computed by applying the fitted band rates $\hat{\lambda}_a = \exp(\hat{\alpha}_a)$ to realized 2026 person-years $\text{PY}_{2026, a}$, summing across eligible bands: $E_{2026} = \sum_a \hat{\lambda}_a \text{PY}_{2026, a}$.
- **Uncertainty & Predictive Distribution:**
  - Year-level Pearson overdispersion is estimated from the 10 annual reference totals (`df = 9`), floored at 1:
    $$\hat{\phi} = \max\!\left(1,\; \frac{1}{9}\sum_{r \in R_{2026}} \frac{(O_r - \hat{E}_r)^2}{\hat{E}_r}\right)$$
    where $\hat{E}_r$ are the fitted reference-window totals.
  - Predictive variance combines Poisson sampling variance, overdispersion $\hat{\phi}$, and estimation variance of the age-band rates ($\text{Var}(\log \hat{E}_{2026})$). Two-sided $p$-values and 95% prediction intervals use a $t$-distribution with `df = 9` (cross-checked by negative-binomial / quasi-Poisson Monte Carlo simulation).
- **Primary Scoring Rule:**
  - **Mean Continuous Ranked Probability Score (CRPS, in deaths)** across out-of-sample one-year-ahead targets, paired with **95% prediction interval coverage**, **mean log predictive density (LPD)**, **mean absolute error (MAE, in deaths)**, and **$z$-score standard deviation** as calibration checks.
- **Required Baseline Sensitivities & Rationale for Preference:**
  - Reported directly alongside the primary model on the identical `18–99` attained-age person-year population:
    1. **Ten consecutive prior years (`2016–2025`):** answers the complementary question of whether 2026 exceeded the cohort's *actual lived recent experience* including the pandemic years.
    2. **Ten most recent prior years omitting only `2020–2021` (`2014–2019 + 2022–2025`):** operationalizes the UN WPP 2024 global life-expectancy recovery benchmark.
  - **Why the WHO July Emergency Rule (`2013–2019 + 2023–2025`) is preferred over alternatives:**
    1. *Zero hindsight:* WHO PHEIC status on 1 July was publicly known by 31 December of every target year (`2020–2025`), whereas UN life-expectancy revisions lag by 1–2 years (and would themselves have excluded 2022 when forecasting 2023 and 2024).
    2. *Consistency with external mortality series:* Aligns with GBD 2023, WHO Global Health Estimates, and Eurostat monthly excess series indicating continued elevation/recovery across 2022.
    3. *Avoids pandemic-inflated trends:* Including `2020–2021` in a 15-year trend model produced systematic `-11%` to `-17%` shortfalls in `2022–2024`; excluding emergency years removes that distortion with virtually identical precision (`80%-power MDE = +19.1%`, `95% PI = 260–343` in the addendum check).
    4. *Honest disclosure of trade-offs:* The 5-year window (`2021–2025` skipping `2020–2021`) achieved slightly lower CRPS in Claude's check (`9.8` vs. `10.6`, difference ~1 SE), but leaves only `df = 4` for dispersion; and `2020–2022` vs. `2020–2021` exclusions cannot be separated on predictive scoring alone (`23`-year CRPS `10.77` vs. `10.73`, both `22/23` coverage). Keeping consecutive years and `2020–2021` omission side-by-side makes this sensitivity completely transparent.
- **Realized Person-Time vs. 1 January Projected Exposure:**
  - The primary estimand conditions on **realized 2026 person-time** (`1 Jan–10 Dec`). A **1 January projected-exposure forecast** (projecting person-time forward from 1 January living headcounts using the reference mortality rates) will be reported as an explicit sensitivity row (`+0.15%` expected-count difference in `2026` in Claude's check; `-0.42%` to `+0.84%` across `2000–2026`).

---

## 2. Historical Evaluation, Strata, Fame Tests, Lag, Multiplicity, Power & Snapshot Limits

### 2.1 Historical One-Year Comparisons (`2000–2025`), Common 23-Year Score & 2020 Control
- **Full 26-Year Out-of-Sample Evaluation (`2000–2025`):** At every historical target year $y \in [2000, 2025]$, refit age-band rates and dispersion strictly using eligible years $< y$ under each rule (zero future leakage):
  - Under the **WHO July emergency rule**, targets `2000–2020` use `[y-10, y-1]`; `2021–2023` use `2010–2019`; `2024` uses `2011–2019 + 2023`; `2025` uses `2012–2019 + 2023–2024`; `2026` uses `2013–2019 + 2023–2025`.
  - Publish all **26** annual predictions (including `2020–2022`) for every rule.
- **Common Scoring Windows:**
  - **Primary non-emergency benchmark (`23` targets):** `2000–2025` excluding `2020, 2021, 2022` (all years where the WHO COVID-19 PHEIC was inactive on 1 July).
  - Report alongside the `24`-target score (omitting `2020–2021`) and full `26`-target score (`2000–2025`) so all candidate rules (including the consecutive 10-year, 15-year log-linear, GAM, natural spline, and global quadratic/linear NB2 benchmarks) are compared on identical target sets.
- **Positive Controls:**
  - **2020 COVID-19 Shock:** Report `2020` (`326` deaths at `18–99`) as a held-out positive control under *both* the flat `2010–2019` primary baseline (`p = 0.020` overall; `p = 0.010` at ages `65–99` in the addendum/blind checks) and the `15-year` log-linear trend (`p = 0.101` overall; `p = 0.034` at `65–99`), plus note specification dependence across flexible smoothers (per Grok's clarification).
  - **WWII Historical Control (`1942–1945`, ages `15–44`, full years vs. `1925–1938`):** Retain as a secondary high-magnitude shock calibration check.

### 2.2 Age Strata
- **Primary Stratified Tests (2 of the 4 primary 2026 tests):**
  - **Premature (`18–64`)** vs. **Older Cohort (`65–99`)**, fitted separately on the same `2013–2019 + 2023–2025` reference rule with stratum-specific dispersion $\hat{\phi}$.
- **Secondary / Bridge Strata:**
  - **`18–74`** vs. **`75–99`** (bridging Claude's blind stratification), plus 5 finer bands (`18–49`, `50–64`, `65–74`, `75–84`, `85–99`).

### 2.3 Two Separate Fame Questions
To avoid conflating total weighted mortality with relative fame among decedents, v2 separates two explicit tests (neither overlaid on unweighted count ribbons):
1. **Total Fame-Weighted Mortality Rate (1 of the 4 primary 2026 tests):**
   - Weight both deaths and realized person-years by Wikimedia sitelinks.
   - Fit the identical 10-year WHO-emergency quasi-Poisson model with **its own estimated year-level dispersion $\hat{\phi}$** (`log1p(sitelinks)` vs. `raw sitelinks`—see Open Decision #2 in Section 3.2; report `raw sitelinks`, `log1p(sitelinks)`, `log2(sitelinks)`, and `sitelinks - 24` side by side, plus unweighted sitelink tiers `25–34`, `35–49`, `50–99`, `100+`).
2. **Disproportionate Fame Among Decedents (Composition Test):**
   - Conditional on each observed death date's attained-age risk set (sampling age peers **eligible on that exact death date**, holding each band's daily/annual death count fixed), permute death labels `50,000` times to test whether those who died in 2026 were more famous than living peers of the same age.
   - Report the 2026 $p$-value alongside the **historical `2000–2025` distribution of composition $z$-scores**, noting Claude's finding that the historical null is systematically negative (mean $z = -0.78$ over `2000–2025`, `0/26` years with $z > +1.96$).

### 2.4 Reporting-Lag & Completeness Checks
1. **Trailing Window Diagnostics:** Compare `Dec 1–10`, `Nov 21–Dec 10`, `Nov 11–Dec 10`, and `Nov 1–Dec 10` counts against `Jan 1–Oct 31` ratios across `2010–2025` (including both `Jan–Nov` `25.59/mo` and `Dec 1–10` `9.27` baselines, fixing `v1`'s generic December conflation).
2. **Early-Cutoff Sensitivities:** Re-run the primary model cutting every year identically at **30 November**, **10 November**, and **31 October**.
3. **Sitelink-Recency Probes:** Report `25–29` sitelink share, `25–34` vs. `35+` SMR contrast, within-year Spearman correlation of death date with sitelinks, and the exploratory `Nov 1–Dec 10` `<35`-sitelink share (`21/30` vs. `124/268`, explicitly labeled as post-unblinding exploratory).

### 2.5 Multiplicity, Model-Specific Power & Snapshot Limits
- **Multiplicity:**
  - Apply **Holm–Bonferroni** across the **4 prespecified primary 2026 tests**: `(1) Overall 18–99`, `(2) Fame-weighted 18–99`, `(3) Premature 18–64`, `(4) Older 65–99`.
  - Apply **Benjamini–Hochberg FDR** across the full secondary/exploratory 2026 subgroup table and separately (**Bonferroni + BH-FDR**) across the `2000–2026` annual scan.
- **Power and Precision:**
  - Report under the heading **"Power and precision"** (making no formal equivalence claim).
  - Recompute **80%-power Minimum Detectable Excess (MDE)** and **95% / 90% SMR confidence intervals** directly for the finalized v2 primary specification (`18–99`, `18–64`, `65–99`, and fame-weighted) and each baseline sensitivity (`consecutive 10-yr`, `2020–21 omit`, `15-yr trend`). Also show how hypothetical combined late-year reporting and threshold shortfalls (e.g., Claude's illustrative `+25` deaths shifting `1.00 → 1.08`) affect the upper confidence bound.
- **Single-Snapshot Limits:** Explicitly enumerate immortal person-time before reaching 25 sitelinks, post-mortem sitelink additions, pre-web historical survivorship, inclusion of Wikimedia sister-project sitelinks, absence of cause-of-death/country/sex adjustment, and potential late-2026 editorial delay.

---

## 3. Point-by-Point Referee Response Table, Open Decisions & Sub-Plans

### 3.1 Consolidated Audit & Response Table

| ID | Issue / Correction | Source | v2 Decision | Rationale | Implementation / Verification Check |
|---|---|---|---|---|---|
| **C1** | Global Quadratic NB2 boundary turn-up (`335.0`, `SMR=1.052`) & post-hoc trend choice | Grok #1 & Clarification; Codex §2; Claude §2.5 | **Accepted.** Replace global quadratic with local 10-yr WHO-emergency model; demote quadratic/splines/GAM to trend sensitivity | Quadratic overpredicted `2022–2025`; smoothers span `~300–340`, so *"below trend"* is benchmark-dependent | Report 23-yr CRPS/coverage for all benchmarks; drop *"below trend (1.052)"* prose |
| **C2** | Scope overreach, retrospective snapshot eligibility, completeness & power | Codex Critical #1–#2; Grok Bullet 4; Claude §1, §3, §8 | **Accepted.** Scope strictly to archived extract through Dec 10; add **"Power and precision"** + lag cutoffs + backfill plan | Single Dec 2026 snapshot cannot measure backfill or pre-fame eligibility; `~300` deaths/yr detects only `≥~19–25%` shocks | Re-scope title/verdict; recompute v2 MDEs; run `Nov 30`/`Nov 10`/`Oct 31` cutoffs |
| **M1** | In-sample baseline leakage (`1980–2025` offset recycled in `1970–2025` fit) & realized vs. 1 Jan conditioning | Grok #2; Codex §1 & Issue #1; Claude §1 | **Accepted.** Fit one-stage model strictly on `[y-10_elig]` prior years; label estimand conditional on realized exposure + add 1 Jan projection row | Eliminates outcome recycling (`obs==exp` in baseline) and clarifies conditioning | Verify `y` never contributes to its own reference rates/dispersion; compare realized vs. 1 Jan row |
| **M2** | `age = y - birth_year`, coarse bins, `1880` truncation, `100+` missing deaths, `6` unknown `P570` (`genid`) rows, post-cutoff deletion | Codex §1, §3–4, #5; Grok #4; Claude §1–2 | **Accepted.** Exclude `6` `genid` rows; censor `> Dec 10` instead of dropping; exact birthday person-days in `5-yr` bands (`18–29`, `30–34`, …, `95–99`), cap primary at `18–99` | Fixes `240` spurious entries, `376` misclassified `64→65`, `12` aged `17`, and `100+` bias | Assert `0` `genid` rows in risk set; reproduce `298` deaths & `26,453.90` PY (before any QID re-adjudication) |
| **M3** | `Gamma-GLM` on summed weights; two distinct fame questions; off-center permutation null | Grok #5; Codex §1, #7 & Issue #1; Claude §2.7 & §2.6 | **Accepted.** Drop `Gamma-GLM`; use (a) quasi-Poisson weighted rate with own $\hat{\phi}$ and (b) exact death-date peer permutation + `2000–2025` $z$ distribution | Summed weights are not Gamma-distributed; historical dead skew `-0.78` SD below living peers | Verify $\hat{\phi}$ estimated per weight/baseline; confirm permutation samples risk set on death day |
| **M4** | `66` cross-decade birth conflicts, `7` subchunk duplicates, `--force` bug, missing statement precision | Codex §1 & #6 | **Accepted.** Fix `--force` propagation & raw `psv:` archiving in `fetch_wikidata.py` for future pulls; see Open Decision #1 on frozen CSV | Prevents order-dependent QID selection and silent stale subchunks on future re-pulls | Unit-test `--force` subchunk overwrite; run conflict sensitivity on the `66` QIDs |
| **R1** | `RESPONSE_TO_REFEREES.md` typo: ten-year ratio printed as `0.997` instead of `0.957` (`304/317.503`) | Codex Issue #1 (Corr. 1); Claude §2.2 | **Accepted.** Correct to `0.957` (`304 / 317.503`) in plan and final documentation | `0.997` was `317.503 / 318.574` (multiplier vs. fixed standard), not `Obs/Exp` | Arithmetic check verified: `304 / 317.503 = 0.95747` |
| **R2** | Baseline handling of `2020–2022` (WHO July PHEIC rule vs. consecutive vs. `2020–2021` + H1N1 rule) | Codex Issue #1 addendum; Claude v2 & v3 replies | **Accepted.** Adopt WHO July COVID-19 rule (`2013–2019 + 2023–2025`) as primary; publish consecutive (`2016–2025`), `2020–2021` omit, and H1N1+COVID rule alongside | Operational public rule without hindsight; aligns with GBD/WHO/Eurostat; `23`-yr CRPS `10.77` | Verify exact year lists at all `2000–2026` origins (`forecasts-by-year.csv` match) |
| **R3** | Common-support age range (`18–89` from `1970`, or `18–90` from `1971`) & `18–29` label | Codex Issue #1; Claude §2.7 | **Accepted.** Use **`18–89` from `1970`** (and/or `18–90` from `1971`) for common-support check; label `18–29` as 12-year band | July 1879 births could still be age `90` in Jan 1970 under `1880` floor | Verify `oldest_fully_observed_age == 89` in `1970` under attained-age person-days |
| **R4** | Recompute power for chosen v2 design; rename section **"Power and precision"** | Codex Issue #1; Claude §2.3–4 | **Accepted.** Recompute 80% MDE directly for primary v2 specs; remove equivalence phrasing | Claude's `24.7%` belonged to `0–99` 15-yr trend (`19.1%` under July rule) | Recompute `mde80_pct` analytically for `18–99`, `18–64`, `65–99`, and fame-weighted |
| **R5** | Score all models on common `23`-year non-emergency set (`2000–2025` excl. `2020–22`) + publish all `26` | Codex addendum (`baseline-review.md`) | **Accepted.** Publish all `26` target rows and score on `23`-year, `24`-year, and `26`-year sets | Isolates non-emergency predictive performance while preserving `2020` control | Match `common-year-forecast-scores.csv` across all baseline rules |
| **m1** | Charts 2–3 mixed `Fame_SMR` onto count ribbons and joined fitted history to 2026 forecast | Codex §3 & #8 | **Accepted.** Separate `Fame_SMR` into its own panel/chart; visually separate `≤2025` vs. `2026` forecast | Prevents misreading unweighted prediction ribbons as bounds for weighted ratios | Visual inspection of regenerated PNGs |
| **m2** | Terminology (*"Wikimedia sitelinks"*), `Jan–Nov` `25.59/mo` (`281.45/yr`), `323` label, leap-year `344`-day check | Codex #8; Referee #1 §1 | **Accepted.** Fix all labels/averages; add `344`-day leap-year sensitivity | Fixes wording precision (`wikibase:sitelinks` includes sister projects) and Dec vs. Dec 1–10 confusion | Text audit + `344`-day sensitivity check (`~0.001` SMR shift) |
| **m3** | Autocorrelation wording (`DW = 1.470`, `r_1 = 0.264`) & Jan 1 heaping footnote (`45` death / `445` birth Jan 1s) | Grok #7; Codex §2 & §3 | **Accepted.** Qualify residual correlation accurately; footnote both birth and death Jan 1 heaping + No-Jan-1 sensitivity | Avoids overstating autocorrelation removal and documents year-only fallback | Check DW/lag-1 residual autocorrelation on v2 primary rolling residuals |
| **m4** | Deterministic tie-breaking (`["sitelinks", "id"]`) in `top50` export | Codex #9 | **Accepted.** Sort by `["sitelinks", "id"]` ascending on `id` | `3` QIDs tie at `54` sitelinks in 2026 | Verify identical `top50` CSV across repeated runs |

---

### 3.2 Genuine Open Decisions for Methods Review
Before locking the v2 implementation PR, we flag **three genuine open decisions** for maintainer/referee sign-off:

1. **Open Decision 1 — Frozen Merged CSV (`59f5fca...`) vs. Re-Adjudicating the `66` Conflicted QIDs from `data/raw/*.csv`:**
   - *Context:* Across `data/raw/*.csv` (`41,363` rows), `66` QIDs appear in two decades with conflicting `birth_year` (`1–22` years apart; `0` died in `2026`, `11` died in `2000–2025`, all retaining identical death dates). Because `fetch_wikidata.py` kept the first row sorted by `["id", "_dod_is_jan1", "death_year", "dob"]`, `data/wikidata_combined_sl25.csv` systematically kept the *earlier* `dob` for those 66 QIDs.
   - *Options:*
     - **(Recommended) Option A:** Keep `data/wikidata_combined_sl25.csv` (`SHA-256: 59f5fca...`) unchanged as the canonical frozen v2 input so every baseline benchmark (`298` deaths, `26,453.90` PY, `301.26` expected) reproduces across all reviewer pipelines—and run an explicit **adjudication sensitivity** comparing *earliest-dob* vs. *latest-dob* vs. *exclude all 66 conflicted QIDs* (using `data/raw/*.csv` + `data/raw/subchunks/*.csv`).
     - **Option B:** Query Wikidata `p:P569/psv:P569` (`wikibase:BestRank`) for only those 66 QIDs and regenerate a cleaned v2 CSV before modeling. *(Downside: breaks exact comparability with the frozen 10 December extract SHA-256 and introduces post-10-Dec revision drift.)*

2. **Open Decision 2 — Primary Fame-Weighting Scale (`raw sitelinks` vs. `log1p(sitelinks)`):**
   - *Context:* `raw sitelinks` (`phi = 25.6–40.7`, mean `41.1`) directly measures total encyclopedic presence across Wikimedia projects, whereas `log1p(sitelinks)` (`phi = 2.5–5.0`) compresses extreme outliers (`162` vs. `25`, range `3.26–5.09` in 2026 top-50).
   - *Options:*
     - **(Recommended) Option A:** Use **`raw sitelinks`** as the primary fame-weighted rate in the 4-test Holm family (matching Claude's primary and preserving linear interpretability per sitelink), with `log1p(sitelinks)`, `log2(sitelinks)`, and `sitelinks - 24` reported in the sensitivity table.
     - **Option B:** Retain **`log1p(sitelinks)`** as primary (for continuity with `v1`) and report `raw sitelinks` alongside it.

3. **Open Decision 3 — Primary Age Stratification Pair in the 4-Test Holm Family (`18–64 / 65–99` vs. `18–74 / 75–99`):**
   - *Context:* `v1` tested premature celebrity mortality as **Under-65 (`18–64`) vs. 65+**, whereas Claude's blind report used **Under-75 vs. 75–99** (because 2026's 65–74 deaths are relatively small: `39` observed vs. `32.1` expected).
   - *Recommendation:* Keep **`18–64` and `65–99`** as the two age strata in the 4-test Holm family (preserving `v1`'s exact question, with `42` deaths vs. `45.34` expected and `256` vs. `255.92` in the addendum check) and report **`18–74` / `75–99`** plus 5 finer bands in the secondary table.

---

### 3.3 Specific Sub-Plans (Data Edge Cases, Sensitivity Suite & Future Backfill)
1. **Disputed QIDs (`66` cross-decade + `7` subchunk duplicates):** Document exact counts and run an explicit sensitivity toggling *frozen earliest-dob* vs. *latest-dob* vs. *drop all 66 conflicted QIDs* across `2000–2026`. For future `fetch_wikidata.py` pulls, propagate `--force` into `SUB_DIR`, pull `wikibase:BestRank` / `timePrecision` / `timeCalendarModel` via `psv:`, and archive raw pre-deduplication statements.
2. **Unknown Death Dates (`6` `genid` `P570` rows):** Detect any non-empty `dod` string failing ISO date parsing (`parse_iso_date(dod) == (None, None, None)` while `pd.notna(dod)`), log the QIDs explicitly, and exclude them from both risk sets and events.
3. **Cutoff Censoring:** Retain individuals with `death_date > cutoff` as alive and contributing person-days up to `cutoff`, with `died_in_window = 0`.
4. **Common Age Support:** Add a dedicated `common-support` sensitivity covering **attained ages `18–89` from `1970–2026`** (and **`18–90` from `1971–2026`**), avoiding partial coverage of attained age `90` in `1970` under the `1880` birth-year floor.
5. **Trend & Baseline Sensitivity Suite (on identical `18–99` person-days):**
   - Baseline window variants: WHO July COVID-19 rule (`2013–2019 + 2023–2025`, primary), ten consecutive (`2016–2025`), omit `2020–2021` (`2014–2019 + 2022–2025`), real-time emergency rule omitting COVID-19 + H1N1 (`2009–10`, `2020–22`), omit every year touched by PHEIC (`2020–2023`), 8-year `2016–2025` ex `2020–21`, pre-pandemic `2010–2019`, post-emergency `2023–2025`, and 5-year ex `2020–21`.
   - Trend/smoother variants: `15-year` log-linear (with and without `2020–21`), penalized Poisson GAM (`pygam` / `statsmodels`), natural cubic spline (knot-count sweep), global `1970–2025` (or `1980–2025` uncensored) Linear and Quadratic NB2.
6. **Later Backfill Check Protocol (3-Month & 12-Month Follow-Up):**
   - Scheduled re-pulls in **March 2027 (+3 months)** and **December 2027 (+12 months)** using the exact same SPARQL schema, filtered to `death_date <= 2026-12-10`, decomposing changes into:
     1. *Reporting backfill:* newly recorded `≤ 2026-12-10` deaths among the **frozen `41,290` QIDs** (matched by QID).
     2. *Post-mortem notability entrants:* new QIDs with `death_date <= 2026-12-10` that crossed `≥ 25` Wikimedia sitelinks after 10 December 2026.
     3. *Sitelink drift:* sitelink growth among 2026 decedents vs. age-matched living controls from the frozen extract.

---

## 4. Implementation Sequence, Planned Outputs & Verification Checks

### 4.1 Implementation Sequence (Separate Linked PR After Plan Approval)
1. **Step 1 — Fetcher Hardening (`fetch_wikidata.py`):** Fix `--force` propagation into `SUB_DIR`, add optional `psv:` rank/precision preservation for future pulls, and add a raw-conflict audit helper inspecting `data/raw/*.csv` (without altering `data/wikidata_combined_sl25.csv`).
2. **Step 2 — Clean Person-Day Engine & Modeling (`analyze_mortality.py`):** Implement exact birthday-split person-day exposure (`18–99`, 15 bands `18–29` + `30–99`), `6` `genid` exclusions, cutoff censoring, rolling `2000–2025` evaluator (CRPS, LPD, MAE, 95% coverage), primary WHO July emergency model + all sensitivity suites, exact death-date fame permutation + quasi-Poisson fame rates, reporting-lag diagnostics/cutoffs, MDE power calculation, and deterministic `["sitelinks", "id"]` top-50 sorting.
3. **Step 3 — Visual & Report Regeneration (`outputs/`, `report.md`, `README.md`, `RESPONSE_TO_REFEREES.md`):**
   - Separate `Fame_SMR` from unweighted count ribbons; separate `≤ 2025` rolling evaluation from `2026` target; label all intervals with outcome, distribution, and reference rule.
   - Update `RESPONSE_TO_REFEREES.md` (fixing `0.957` ratio) and rewrite `report.md` / `README.md` with archived-cohort scope, Power and precision section, full 26-year + 23-year common tables, and `2020` control results.

### 4.2 Planned v2 Output Artifacts
- `outputs/v2_annual_forecasts_2000_2026.csv` (all `26` historical rows + `2026` across primary and comparison baseline rules)
- `outputs/v2_common_year_scores.csv` (`23`-year non-emergency, `24`-year, and `26`-year CRPS / MAE / LPD / coverage scores)
- `outputs/v2_2026_primary_and_strata.csv` (4 Holm-adjusted primary tests + secondary strata, MDEs, and sensitivity rows)
- `outputs/v2_2026_fame_and_lag_checks.csv` (fame-weighted rates, exact death-date permutation $z$ + `2000–2025` distribution, lag windows & early cutoffs)
- `outputs/v2_analysis_summary.json` (complete structured results + input SHA-256 + `66`-QID conflict sensitivity)
- `outputs/chart1_deaths_vs_population.png`, `outputs/chart2_smr_and_rolling_forecasts.png`, `outputs/chart3_stratified_and_fame_smr.png`

### 4.3 Clean-Reproduction Checks & Benchmark Distinction
1. **Clean Environment Check:** Build a fresh virtualenv from `requirements.txt` and verify `shasum -a 256 data/wikidata_combined_sl25.csv` matches `59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff`.
2. **Independent Benchmarks Already Available (Frozen Extract, `41,290` rows, `18–99` attained age):**
   - `2026` realized person-years: **`26,453.90`**; observed deaths: **`298`** (`42` aged `18–64`, `256` aged `65–99`; `6` excluded at `100–104`).
   - Primary WHO July rule (`2013–2019 + 2023–2025`) expected: **`301.26`** (`SMR = 0.989`, `95% PI = 260–343`, `p = 0.863`, `42 vs. 45.34` at `18–64`, `256 vs. 255.92` at `65–99`).
   - Ten consecutive years (`2016–2025`) expected: **`310.10`** (`SMR = 0.961`, `p = 0.651`); omit `2020–2021` (`2014–2019 + 2022–2025`) expected: **`298.42`** (`SMR = 0.999`, `p = 0.982`).
   - `23`-year common CRPS benchmarks (`codex/common-year-forecast-scores.csv`): **`10.77`** (WHO July rule), **`10.73`** (`2020–21` omit), **`11.16`** (consecutive), all covering `22/23` targets.
3. **Distinguishing Benchmark Shifts After Data Adjudication:**
   - If **Open Decision 1 keeps Option A** (frozen `wikidata_combined_sl25.csv`), the primary `2026` and `23`-year numbers will match the benchmarks above (modulo minor `age_band` definition `18–29` vs. `0–29` if any `18–29` band split differs, which will be reconciled explicitly).
   - If **Open Decision 1 re-adjudicates the `66` conflicting QIDs** (remembering `0` died in `2026` and `11` died in `2000–2025`), small differences in historical `2000–2025` expected counts/person-years will be logged explicitly against the frozen-CSV benchmarks above.
