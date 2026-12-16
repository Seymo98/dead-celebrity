# Recorded deaths in a Wikidata cohort through 10 December 2026

David Seymour

OPL Advisory Ltd (Independent Researcher), Loughborough, United Kingdom · Correspondence: david@opl-advisory.co.uk

Submission-ready manuscript (fifth revision), 14 December 2026 · Based on tagged release v2.0 (06ac4cc)

## Abstract

**Objective.** To test whether recorded deaths through 10 December 2026 exceeded the number expected for the age distribution of a cohort defined by its coverage across Wikimedia sites.

**Design.** Retrospective cohort study. The 2026 outcome and candidate model spreads were known when the v2 analysis plan was fixed prior to v2 implementation. Among 41,297 people born in 1880–2009 with at least 25 Wikimedia sitelinks on 10 December 2026, 41,290 were eligible across the series. We applied age-specific death rates from the ten most recent prior non-emergency years (excluding 2020–2022 under the World Health Organization COVID-19 emergency rule) to realized person-time at ages 18–99. Four Holm-adjusted primary tests covered overall deaths, a raw sitelink-weighted total, and two age strata (18–64 and 65–99).

**Results.** In 26,454 person-years, 298 deaths were recorded against 301.3 expected (standardised mortality ratio 0.989, 95% confidence interval 0.861–1.136). The approximate 95% prediction interval was 260–343 deaths (two-sided *p* = 0.863). All four Holm-adjusted *p*-values were 1.000. The same extract contains 250 deaths dated to the corresponding 2016 window, against 244.8 expected. The final 30-day comparison was imprecise (19 deaths recorded, 26.0 expected, nominal *p* = 0.222).

**Conclusion.** Through 10 December 2026, the cohort recorded 298 deaths at ages 18–99 against 301.3 expected from recent age-specific rates. Compared with the same period in 2016, the increase in recorded deaths occurred at ages 65–99, where person-time also grew. Retrospective selection and delayed recording limit inference from this single extract.

**Keywords.** Wikidata, mortality, indirect age standardisation, notability, person-time, reporting delay

## Introduction

Public claims that particular calendar years are unusually lethal for prominent people typically rest on unadjusted counts of high-profile deaths and late-year media headlines. Epidemiologically, raw annual counts cannot establish changing mortality risk because four structural mechanisms confound comparisons over time: (1) expansion of the living at-risk pool and shifting birth-cohort weights (within this 1880–2009 snapshot, 37,545 of 41,297 people were born in 1900–1999, alongside 2,705 born in 1880–1899 and 1,047 in 2000–2009; as those cohorts age, more of their observed person-time falls in age groups with higher mortality), (2) cohort ageing as mid-twentieth-century birth cohorts enter ages 65–99, (3) retrospective notability selection when death itself draws encyclopaedic coverage, and (4) look-elsewhere effects when single years or subgroups are scanned without multiplicity control. [1, 2]

We chose 2016 as a historical comparator because it is widely remembered as a benchmark “celebrity death year”. Yet several memorable losses in 2016 occurred after the December snapshot cutoff used here: George Michael died on 25 December and Carrie Fisher on 27 December. Assessing whether 2026 was genuinely unusual therefore requires counting deaths across identical 1 January–10 December windows in every matched comparison year and standardising against each year’s age-specific time at risk. [George Michael](https://www.wikidata.org/wiki/Q130311) · [Carrie Fisher](https://www.wikidata.org/wiki/Q108941)

Wikidata links biographical records to pages across Wikimedia projects, providing an open, timestamped proxy for cross-linguistic notability. Here, coverage on at least 25 Wikimedia sites defines cohort membership. Within a frozen 10 December 2026 extract, we ask whether recorded mortality through 10 December 2026 exceeded recent non-emergency background rates overall (ages 18–99), when weighted by raw sitelink count, or within premature (18–64) and older (65–99) strata. We also document how three AI-assisted methodological reviews—including one initially blinded reanalysis—reshaped our person-time accounting and trend specification from an initial v1 model into the retrospectively fixed v2 protocol. [3–6]

## Methods

### Cohort, hygiene exclusions, and exact attained-age person-time

The archived extract was collected via Wikidata’s public SPARQL service on 10 December 2026 at 23:31 UTC. It comprised 41,297 unique human Wikidata items (`wd:Q5`) born in 1880–2009 with at least 25 Wikimedia sitelinks at extraction (`wikibase:sitelinks`, spanning Wikipedia language editions and sister projects). We excluded six items whose death-date field held an explicit Wikidata unknown-value (`genid`) node rather than an ISO date (in v1, those six affected people contributed 240 erroneous annual risk-set entries across 1980–2025) and one item whose recorded death preceded birth, leaving 41,290 eligible individuals. Remaining undated items were treated as alive in each annual window up to 10 December or their 100th birthday, whichever came first. [3, 4]

Every matched annual comparison was evaluated strictly from 1 January through 10 December inclusive (whereas the secondary World War II control and the explicitly post hoc full-year 2016 sensitivity extended through 31 December). Each eligible person contributed exact calendar days starting from the later of 1 January and their 18th birthday through the earliest of their death date, 10 December, or the day before their 100th birthday (inclusive of the day of death). Deaths dated after 10 December in a target year were censored as alive at 10 December rather than deleting pre-cutoff exposure. Follow-up changed age bands on each calendar birthday, mapping 29 February birthdays to 1 March in non-leap years. The matched window comprised 344 days in common years and 345 days in leap years; person-days were divided by 365.25 to obtain person-years. Primary follow-up spanned attained ages 18–99 across 15 bands: a pooled 12-year starter band (18–29, reflecting sparse young deaths) followed by fourteen five-year bands (30–34 through 95–99). Deaths at ages 100 and above (six recorded in 2026 alongside 22 undated centenarian-aged items) were excluded from primary follow-up and evaluated in sensitivity analysis. [3, 4]

### Transition from v1 and primary WHO July reference rule

An initial v1 release used calendar-year age approximations (`year - birth_year`) across calendar ages 18–110, retained `genid` rows as survivors, omitted post-cutoff censoring, and recycled 1980–2025 age-specific rates into offsets. Through 10 December 2026 it recorded 304 deaths against 318.6 expected under the v1 age-standardised baseline (SMR 0.954) and 335.0 predicted by a global quadratic negative binomial extrapolation (observed-to-predicted ratio 0.907). Independent review demonstrated boundary sensitivity across trend smoothers and identified baseline recycling and age-classification errors. Prior to implementing v2, we fixed a retrospective protocol specifying a one-stage local baseline without outcome recycling, after both the 2026 outcome and candidate model spreads were known. [4–6]

For each target year, the primary baseline selected the ten most recent prior years in which the World Health Organization (WHO) COVID-19 Public Health Emergency of International Concern (PHEIC, active 30 January 2020 to 5 May 2023) was inactive on 1 July. This externally dated rule excludes 2020, 2021, and 2022, yielding 2013–2019 plus 2023–2025 as the 2026 reference set (*df* = 9). Within each reference window, a one-stage unscaled Poisson generalised linear model with log person-years as an offset estimated constant band-specific rates, $\log \text{E}[D_{r,a}] = \alpha_a + \log \text{PY}_{r,a}$. Where cumulative reference deaths in any band fell below five, that band was pooled iteratively with the next older band (or the preceding band at 95–99) using reference counts only. Expected target deaths equalled the sum across bands of realized target person-years multiplied by the estimated reference rate ($E_y = \sum_a \hat{\lambda}_a\,\text{PY}_{y,a}$); a separate sensitivity projected person-time forward from 1 January living headcounts rather than conditioning on realized exposure, supplying a point expectation only. [3, 4, 7, 8]

### Primary endpoints, variance, multiplicity, and two fame tests

Four primary 2026 outcomes were prespecified and controlled via Holm’s step-down procedure: (1) all deaths at ages 18–99, (2) raw sitelink-weighted deaths at ages 18–99 (weighting both deaths and person-years by individual sitelinks, supplemented by `log1p(sitelinks)`, `log2(sitelinks)`, and `sitelinks - 24` scales), (3) premature deaths at ages 18–64, and (4) older deaths at ages 65–99. [3, 4, 9]

In both primary count and weighted models, predictive variance was computed as $\text{Var}_{\text{pred}} = \hat{\phi}(\hat{E} + \hat{E}^2 v)$, where $v = \text{Var}(\log \hat{E})$ is the unscaled Poisson model-based variance of $\log \hat{E}$ and annual Pearson dispersion $\hat{\phi} = \text{max}\!\left(1, \left[\sum_r (O_r - \hat{E}_r)^2 / \hat{E}_r\right] / df\right)$ was estimated across annual reference totals (*df* = 9 for the primary ten-year flat reference) and floored at one. Applying $\hat{\phi}$ once to both sampling and rate-estimation variance terms ensures consistent quasi-Poisson scaling across unweighted and weighted fits. Two-sided tests and 95% prediction intervals used a Student *t* distribution with *df* = 9, and SMR confidence intervals used the log scale. Weighted uncertainty was cross-checked via a 100,000-draw seeded compound-Poisson Monte Carlo simulation (`seed = 20261211`) retaining each individual’s exact weight. [3, 4]

Separately from the total weighted rate, we tested whether 2026 decedents were more famous than living peers (`fame composition`). Conditional on each exact calendar death date and attained-age band, we computed standardised `log1p(sitelinks)` *z*-scores across 2000–2025 from analytical hypergeometric moments for contextual calibration, and obtained the primary 2026 two-sided Monte Carlo *p*-value from 50,000 fixed-margin permutations within each exact death-date attained-age band (`seed = 20261211`). Twenty non-duplicate secondary tests—comprising two bridge strata (18–74, 75–99), five finer age bands, four age-stratified raw sitelink-weighted contrasts (18–64, 65–99, 18–74, 75–99), five unweighted sitelink tiers (25–34, 35–49, 50–99, 100+, 35+), and four non-duplicate raised thresholds (≥ 30, ≥ 40, ≥ 50, ≥ 75)—were controlled jointly using Benjamini–Hochberg false discovery rate (FDR) *q*-values. [3, 4, 10]

### Historical evaluation, positive controls, reporting lag, and power

We evaluated 17 candidate rolling specifications via retrospective one-year holdout comparisons across 2000–2025 (26 target years, alongside 2026), supplemented by five additional 2026-only specifications to give 22 overall 2026 forecasts in the released annual forecast table. In every holdout comparison, each model fitted rates solely from earlier years, while cohort eligibility was reconstructed retrospectively from the December 2026 extract, the v2 rules were fixed with the 2026 outcome known, and expectations used person-time realized during each target year. Targets were scored primarily on the 23 non-emergency years (excluding 2020–2022), alongside 24-year (excluding 2020–2021) and full 26-year target sets, using mean Continuous Ranked Probability Score (CRPS), mean absolute error (MAE), and 95% interval coverage (noting that reference windows overlap across consecutive years). The 17 holdout specifications included 10 consecutive years, 10 years omitting 2020–2021, 15-year log-linear trends, 1980–2025 natural cubic splines ($K \in \{2, 4, 6\}$ equidistant internal knots via `patsy.cr`), a penalised Poisson generalised additive model (`pygam` with `n_splines=10` and keyword UBRE gridsearch after verifying exact exposure scaling), and both 1980+ and 1970+ linear and quadratic negative binomial regressions; the five 2026-only specifications tested post-hoc and pandemic-exclusion variants. Multi-year screening across 2000–2026 (27 years) used Bonferroni and Benjamini–Hochberg adjustments. We calibrated shock detection using 2020 as a pandemic positive control (against 2010–2019 flat and 2005–2019 log-linear baselines) and World War II young-adult mortality (1939–1947 through 31 December, ages 15–44 vs. 1925–1938 with 9-year Bonferroni control). [3, 4, 10, 11]

Data-hygiene and completeness diagnostics tested: (a) the 73-QID union of conflicting birth-date items across decade (66) and subchunk (7) source files (frozen earlier birth date vs. latest candidate birth date vs. exclude all 73), (b) 18–89 (1970+) and 18–90 (1971+) common-support age spans avoiding the 1880 birth-year truncation, (c) excluding 1-January birth/death entries and strict 344-day leap normalisation, (d) trailing reporting windows (1–10 Dec, 21 Nov–10 Dec, 11 Nov–10 Dec, 1 Nov–10 Dec) benchmarked against 1 Jan–31 Oct ratios (ages 18–99, 2010–2025), (e) early cutoffs (30 Nov, 10 Nov, 31 Oct), and (f) an exploratory post-unblinding Fisher exact comparison of `< 35`-sitelink shares in November–December versus January–October. Study precision was quantified by 80%-power Minimum Detectable Excess (MDE) at both nominal (*α* = 0.05) and conservative Holm step-1 (*α* = 0.0125) levels, supplemented by a worked +25-death under-reporting illustration. [3, 4]

## Results

### Recorded deaths through 10 December 2026

Of the 41,290 people eligible across the historical series, 28,239 were recorded as alive and aged 18–99 on 1 January 2026. Allowing for birthdays and deaths, they and cohorts turning 18 during follow-up contributed 26,454 person-years (26,453.90 exact) through 10 December (19,744.1 at ages 18–64; 6,709.8 at ages 65–99). Across the full 1970–2026 archive, recorded annual deaths rose alongside growth in total person-years at risk and progressive ageing of the cohort (Figure 1). In 2026, 298 deaths were recorded at ages 18–99, including 256 (85.9%) at ages 65–99, plus six excluded centenarian deaths at ages 100–104. Table 1 summarises the four primary results. [3]

![Two-panel time-series chart from 1970 to 2026. Panel A shows realized person-years at ages 18 to 99 rising from 12,828 in 1970 to 28,081 in 2016 and easing to 26,454 in 2026. Panel B shows recorded deaths rising alongside one-year-holdout WHO July expected counts and 95 percent prediction intervals, with 298 observed versus 301.3 expected in 2026.](chart1_deaths_vs_population.png)

*Figure 1. Recorded deaths and person-years at risk through 10 December, 1970–2026 (ages 18–99).* **A.** Realized person-years grow from 12,828 in 1970 to 28,081 in 2016 before easing to 26,454 in 2026; 1970–1979 is shaded where the 1880 birth floor truncates ages 90–99. **B.** Annual recorded deaths alongside retrospective one-year-holdout WHO July expected counts and 95% Student-*t* prediction intervals (2000–2025), culminating in 298 observed vs. 301.3 expected in 2026 (*p* = 0.863). [Revised Figure 1 (r5)](https://github.com/Seymo98/dead-celebrity/blob/081b213ead834614e185aff59bb5ccde53e441cb/manuscript/r5/chart1_deaths_vs_population.png) · [Original v2.0 Chart 1 source](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/chart1_deaths_vs_population.png)

**Table 1. Primary outcomes for 1 January–10 December 2026 in the frozen Wikidata cohort**

| Outcome | Observed | Expected | O/E | 95% CI for O/E | 95% PI for outcome | p |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Deaths, ages 18–99 | 298 | 301.3 | 0.989 | 0.861–1.136 | 260–343 | 0.863 |
| Raw sitelink total | 12,236 | 12,499.4 | 0.979 | 0.868–1.104 | 11,011–13,988 | 0.698 |
| Deaths, ages 18–64 | 42 | 45.3 | 0.926 | 0.642–1.336 | 29–61 | 0.648 |
| Deaths, ages 65–99 | 256 | 255.9 | 1.000 | 0.862–1.161 | 218–294 | 0.996 |

*Table note.* Observed totals count people, except in the weighted row, which sums raw Wikimedia sitelinks of those who died at ages 18–99. CI is the confidence interval for the observed-to-expected ratio (O/E). PI is the Student-*t* (*df* = 9) prediction interval for the outcome, rounded to whole units. Two-sided nominal *p*-values use unrounded estimates; all four Holm-adjusted *p*-values were 1.000. For raw sitelinks, a separate 100,000-draw compound-Poisson simulation gave a wider 95% PI of 10,882–14,188 sitelinks (*p* = 0.773). [Primary results](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/v2_2026_primary_and_strata.csv) · [Simulation](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/v2_analysis_summary.json)

### What the weighted and age-specific results measure

Observed year-level Pearson dispersion was 0.70 for all deaths (18–99), 0.30 at ages 18–64, and 0.93 at ages 65–99; the floor of one therefore applied to all three death counts. Premature deaths (18–64: 42 against 45.3 expected, SMR 0.926) carried the widest ratio uncertainty (95% CI 0.642–1.336), whereas older cohort deaths (65–99: 256 against 255.9 expected, SMR 1.000) matched expectation within 0.1 deaths (Figure 2A). Extending the upper limit to include all six centenarians gave 304 deaths against 306.8 expected (SMR 0.991, *p* = 0.885). [3]

![Two-panel standardized mortality ratio chart from 2000 to 2026. Panel A compares annual unweighted SMRs for ages 18 to 64 and ages 65 to 99, with 2026 confidence intervals spanning 1.0. Panel B shows the separate raw-sitelink weighted SMR with its dispersion-calibrated 95 percent prediction band and 2026 ratio 0.979.](chart3_stratified_and_fame_smr.png)

*Figure 2. Premature vs. older-cohort SMRs and separate raw-sitelink fame-weighted SMR, 2000–2026.* **A.** Age-stratified unweighted SMRs under the WHO July rule with 95% SMR confidence intervals in 2026 (18–64: 0.926, *p* = 0.648; 65–99: 1.000, *p* = 0.996). **B.** Separate quasi-Poisson raw-sitelink weighted SMR with its own dispersion-calibrated 95% prediction band (2026: 12,236 vs. 12,499.4, SMR 0.979, *p* = 0.698), plus the exact death-date peer permutation summary. [Release v2.0 Chart 3](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/chart3_stratified_and_fame_smr.png)

For the raw sitelink-weighted outcome, empirical annual dispersion was 31.1 while individual-weight shot-noise dispersion in the simulation was 53.9 (95% PI 10,882–14,188, *p* = 0.773), explaining the slightly wider simulated interval in the Table 1 note (Figure 2B). Alternative logarithmic and shifted weight scales (`log1p`, `log2`, `sitelinks - 24`) yielded nearly identical ratios (0.965–0.990, *p* = 0.696–0.840). Separately, conditional on exact death date and attained-age band (50,000 permutations), the observed `log1p(sitelinks)` sum among 2026 decedents was 0.85 standard deviations below living same-age peers (*p* = 0.401), closely aligned with the 2000–2025 analytical historical mean (*z* = −0.76, SD = 1.16). The ≥ 100-sitelink tier recorded seven deaths against 8.6 expected (SMR 0.816, *p* = 0.714; sparse-band pooling merged 15 → 7 age bands on reference deaths only). Across all 20 non-duplicate secondary strata and sitelink contrasts (including the four age-stratified raw-sitelink checks), Benjamini–Hochberg FDR *q*-values were all 0.981. [3, 10]

### Comparing 2016 and 2026

In the same December 2026 extract, 250 deaths at ages 18–99 were dated between 1 January and 10 December 2016 against 244.8 expected from 2006–2015 (SMR 1.021, 95% CI 0.846–1.233, nominal *p* = 0.808), compared with 298 against 301.3 expected in 2026 (SMR 0.989). Between 2016 and 2026, recorded deaths rose by 48 while the published target expectations rose by 56.4. Because each published expectation applies its own preceding 10-year reference rates—and 2016 itself contributes to the 2026 reference window—that 56.4 difference mixes changes in realized person-time with changes in reference mortality rates (Figure 3). [3]

![Horizontal interval chart comparing recorded and expected deaths from 1 January to 10 December at ages 18 to 99 in 2016 (250 recorded versus 245 expected, 95 percent prediction interval 198 to 291) and 2026 (298 recorded versus 301 expected, interval 260 to 343).](Celebrity-deaths-2016-and-2026.png)

*Figure 3. Recorded and expected deaths in 2016 and 2026, 1 January–10 December, ages 18–99.* Dots show recorded counts, vertical bars show expectations, and shaded bars show 95% Student-*t* prediction intervals (2016: 250 vs. 244.8, SMR 1.021, 28,081 person-years, reference 2006–2015; 2026: 298 vs. 301.3, SMR 0.989, 26,454 person-years, reference 2013–2019 plus 2023–2025). Eligibility was fixed once on 10 December 2026, giving 2016 decedents roughly a decade for post-death sitelink accumulation compared with under a year for 2026. [Annual estimates, v2.0](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/v2_annual_scan_2000_2026_who_july.csv)

Total realized exposure at ages 18–99 eased from 28,081 person-years in 2016 to 26,454 in 2026, reflecting mortality attrition alongside lower recent cohort entry under the fixed December 2026 threshold of 25 sitelinks (as younger living individuals have had less time to accumulate 25 Wikimedia sitelinks; note that birth cohorts excluded by the 2009 ceiling turn 18 only in 2028). Over the same decade, exposure at ages 65–99 expanded from 5,927 to 6,710 person-years (rising from 21.1% to 25.4% of total person-time), while deaths at ages 65–99 rose from 207 to 256 (+49) and deaths at ages 18–64 edged down from 43 to 42 (−1). In a post hoc descriptive check applying the same pooled 2006–2015 age-specific rates (with v2 bands and reference-only pooling) to realized person-time in both years, expected counts were 244.85 in 2016 and 287.47 in 2026—predicting 42.62 additional deaths from changing person-time and age distribution at fixed rates, against the 48 additional deaths observed. [3]

In a post hoc full-calendar-year sensitivity extending both 2016 and its 2006–2015 reference window through 31 December (capturing 25 additional deaths at ages 18–99 from 11–31 December), 275 deaths were recorded against 259.7 expected (SMR 1.059, approximate 95% PI 218–301, nominal *p* = 0.423; all-age totals were 261 through 10 December and 286 through 31 December). [3]

### Historical performance and sensitivity to the reference

Across the 17 specifications assessed in retrospective one-year holdout evaluations (2000–2025), the primary WHO July rule achieved a mean absolute error of 14.52 deaths, mean CRPS of 10.77, and 22/23 (95.7%) prediction-interval coverage on the 23 non-emergency targets (24/26 across all 26 targets, mean CRPS 12.41). Omitting only 2020–2021 gave a virtually indistinguishable non-emergency CRPS of 10.73 (22/23 coverage), whereas ten consecutive years scored slightly worse (CRPS 11.16, 22/23 coverage), providing no predictive basis to prefer omitting 2020–2021 over the externally anchored 2020–2022 rule. [3, 4]

Two historical years exceeded their 95% intervals under the WHO rule (Figure 4A). In 2017—the sole miss among 23 non-emergency years, matching nominal 95% expectation (23 × 0.05 = 1.15)—295 deaths were recorded against 246.8 expected (SMR 1.195, approximate 95% PI 202–291, nominal *p* = 0.037). In 2020, our held-out pandemic positive control, 326 deaths were recorded against 276.3 expected (SMR 1.180, nominal *p* = 0.020 overall; ages 65–99: 285 vs. 232.5, SMR 1.226, *p* = 0.010), attenuating under a 15-year log-linear trend (*p* = 0.101 overall, *p* = 0.034 at ages 65–99). When all 27 years (2000–2026) were screened simultaneously, both 2017 and 2020 had Benjamini–Hochberg *q* = 0.447 (Bonferroni-adjusted *p* = 0.994 for 2017 and 0.527 for 2020), clearing neither 5% threshold. In the historical WWII young-adult control (ages 15–44 through 31 December), wartime mortality excess cleared 9-year Bonferroni adjustment in 1943 (SMR 2.281, Bonferroni-adjusted *p* = 0.030), 1944 (SMR 3.188, Bonferroni-adjusted *p* = 0.0003), and 1945 (SMR 3.360, Bonferroni-adjusted *p* = 0.0001). [3, 10]

![Two-panel sensitivity chart. Panel A plots the 2000 to 2026 annual WHO July SMR series with the 2020 COVID-19 positive control at 1.180 and 2026 at 0.989. Panel B shows 2026 SMRs and 95 percent prediction intervals across ten selected reference windows and smoothers, all enclosing 1.0.](chart2_smr_and_rolling_forecasts.png)

*Figure 4. Historical WHO July SMR series (2000–2026) and sensitivity across ten selected 2026 models.* **A.** Annual observed-to-expected ratios relative to one-year-holdout 95% count prediction intervals (25/27 years inside intervals; 2020 positive control 1.180, *p* = 0.020). **B.** 2026 SMRs and mapped 95% prediction intervals across ten selected rolling rules and smoothers, spanning 287.2 (natural spline *K* = 6) to 334.0 (global 1980+ quadratic NB2). Table S1 includes nine overall forecasts among its 23 numerical rows; across all 22 released overall 2026 forecasts (17 evaluated in one-year holdouts plus five 2026-only specifications in the [released annual forecast CSV](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/v2_annual_forecasts_2000_2026.csv)), expectations span 258.5–334.0 and every 95% prediction interval contains 298. [Release v2.0 Chart 2](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/chart2_smr_and_rolling_forecasts.png)

Across the ten selected sensitivity models plotted in Figure 4B, ten consecutive prior years gave 310.1 expected deaths (*p* = 0.651), omitting only 2020–2021 gave 298.4 (*p* = 0.982), and long-run non-linear trends fitted from 1980 on identical v2 exposure spanned 287.2 to 334.0 (natural splines *K* = 2, 4, 6: 321.1, 294.8, 287.2; penalised Poisson GAM: 296.1, *p* = 0.937; global quadratic negative binomial: 334.0, *p* = 0.181). Including the omitted global linear negative binomial fits (1980+: 275.2, 95% PI 210.4–340.1, *p* = 0.483; 1970+: 258.5, 95% PI 191.3–325.7, *p* = 0.244) and the five additional 2026-only specifications, all 22 released overall 2026 forecasts in the [released annual forecast CSV](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/v2_annual_forecasts_2000_2026.csv) span 258.5–334.0 expected deaths, and every 95% prediction interval contains 298 (Table S1 includes nine of those overall forecasts among its 23 numerical rows). Projecting exposure from 1 January rather than conditioning on realized person-time gave a point expectation of 301.6 deaths (+0.11% shift). [3, 4, 5]

### Date quality and completeness of death recording

At extraction, 22 undated people would have been aged 100 or older if alive, seven of them aged exactly 100 in completed years (contributing person-time only up to the day before their 100th birthday and excluded from primary 18–99 follow-up thereafter). None of the 73 individuals with conflicting birth dates across archived raw files recorded a 2026 death; using their latest candidate birth dates gave 301.29 expected deaths (*p* = 0.862), while excluding all 73 gave 300.80 (*p* = 0.882). Excluding records with 1 January birth (444) or death (60, zero in 2026) dates yielded 293 deaths against 296.4 expected (*p* = 0.855), and strictly matching 344 days in leap years yielded 301.34 expected (*p* = 0.860). [3]

Scaling 2010–2025 trailing windows at ages 18–99 to January–October deaths produced 10 recorded deaths vs. 8.98 expected during 1–10 December (*p* = 0.744), 15 vs. 18.56 during 21 November–10 December (*p* = 0.415), 19 vs. 25.98 during 11 November–10 December (*p* = 0.222), and 30 vs. 33.63 during 1 November–10 December (*p* = 0.643). Cutting all comparison years cleanly at 30 November (288 vs. 292.3, *p* = 0.818), 10 November (279 vs. 276.2, *p* = 0.878), or 31 October (268 vs. 268.0, *p* = 0.999) kept SMRs near 1.00 among already-entered deaths. In an exploratory post-unblinding comparison, 21 of 30 recorded deaths (70.0%) in 1 November–10 December had fewer than 35 sitelinks, compared with 124 of 268 (46.3%) in 1 January–31 October (two-sided Fisher *p* = 0.020), while continuous within-year Spearman correlation between death date and sitelinks was −0.015 (*p* = 0.796). [3]

## Discussion

Through 10 December 2026, this frozen Wikidata cohort recorded 298 deaths at ages 18–99 against 301.3 expected (SMR 0.989), showing no statistically detectable excess overall, by age stratum, or when weighted by Wikimedia sitelinks. Compared with the matched 2016 window, the entire net increase in recorded deaths (250 → 298) occurred at ages 65–99 (207 → 256), where person-time also grew (5,927 → 6,710 person-years, with the 1946 post-war birth cohort reaching age 80 and the 1936 cohort reaching age 90 in 2026). Separately identifying how much of the long-term rise reflects underlying mortality versus changing Wikimedia coverage requires repeated follow-up of this cohort.

### How large an excess could this study detect?

Assuming complete recording in the 10 December extract, the overall 18–99 95% confidence interval (0.861–1.136) represents the range compatible with the recorded cohort under the model. That interval reflects stochastic and rate-estimation uncertainty for deaths already recorded in the extract rather than unrecorded deaths. To illustrate reporting sensitivity without altering exposure or reference rates, adding 25 unrecorded deaths raises 2026 deaths to 323 (SMR 1.072), and scaling the observed-to-expected limits proportionally by 323/298 shifts the upper 95% confidence limit to 1.231 (+23.1%; using the unrounded +24.7 illustrative gap in the released v2.0 report gives SMR 1.071 and upper limit 1.230). The exact count of missing late-2026 deaths remains unknown. [3, 4]

That +25 illustration reflects two empirical comparisons that may overlap: first, decedents with 25–29 sitelinks represented 29.5% (88/298) of 2026 deaths vs. 33.5% in 2016–2025 (binomial *p* = 0.158, implying ~17.7 fewer near-threshold deaths if 30+-sitelink reporting were complete and historical proportions held); second, the final 30 days recorded 19 vs. 26.0 expected deaths (~7 fewer). On formal power across the 4-test × 4-baseline precision matrix, the WHO July design provides 80% power to detect an overall excess of +19.1% at nominal *α* = 0.05 (+24.3% at the conservative Holm step-1 threshold *α* = 0.0125; +26.2% / +33.3% under ten consecutive years), and +49.2% nominal (+62.5% Holm) at ages 18–64. Subtle few-percent shifts, particularly premature mortality changes, therefore remain indistinguishable from ordinary annual variation. [3]

### Who enters this comparison?

Because eligibility was defined retrospectively by having at least 25 sitelinks on 10 December 2026, two selection forces act simultaneously against 2026 relative to historical years: recent 2026 deaths (especially outside English-language media or near the 25-sitelink boundary) may still await Wikidata entry, while decedents from earlier years have had up to decades for posthumous attention to push them above 25 sitelinks. Retrospective snapshot eligibility also enriches historical person-time with pre-web figures whose fame endured to 2026 and includes person-time accrued before individuals first reached 25 sitelinks (even when an item crossed the threshold only after death), leaving the net direction and magnitude of selection bias in historical reference rates uncertain from one snapshot. Truncating left-censored earliest years at 1880 yields virtually unchanged 2026 results on true common-support spans (18–89 from 1970: 217 vs. 222.4, SMR 0.976, *p* = 0.741; 18–90 from 1971: 224 vs. 231.0, SMR 0.970, *p* = 0.674). [2, 3]

Finally, our extract lacks statement-level precision metadata (`psv:`), external vital-registration linkage, and stratification by country, sex, or cause of death. Two scheduled future backfill waves in **March 2027 (+3 months)** and **December 2027 (+12 months)** will each run two distinct queries: (1) re-querying all **41,297** frozen identifiers (`41,290` eligible plus `7` exclusions) to measure delayed death recording dated through 10 December 2026 among archived individuals, and (2) repeating the full birth-decade cohort query (`1880–2009`, `sitelinks >= 25`) to identify newly qualifying items. Attributing newly qualifying entries to posthumous sitelink growth will additionally require dated Wikimedia sitelink revision histories. [3, 4]

### Conclusion

Within the frozen 10 December 2026 Wikidata extract, recorded deaths from 1 January through 10 December fell squarely within expected variation—overall, across premature and older age groups, and weighted by Wikimedia sitelinks. Relative to 2016, the additional 48 recorded deaths occurred entirely at ages 65–99 alongside expanding older-age person-time, while delayed reporting and retrospective snapshot selection limit population-wide inference pending the planned 2027 backfill audits.

## Research transparency

### Artificial intelligence and human contributions

David Seymour framed the question, set the operational requirements (`venv` caching, chunked retry logic, exact 1 January–10 December matching, and core charts), held v1 frozen for comparison, commissioned **three AI-assisted methodological reviews, including one initially blinded reanalysis**, and approved the dated retrospective v2 protocol prior to v2 implementation (`11 December 2026`, `16:57:34 UTC`). David Seymour reports selecting the latest model available to him in each product at the time of use. On **14 December 2026** he recorded **“6.2 Astra”** as the Codex session label for the earlier work, alongside **Gemini 4 Hydrogen**, **Grok 4.7**, and **Claude Fable 5.2**. He reports using **GPT-6.3 Astra** in Codex on **15 December 2026** for two reviews of the manuscript and supplement, covering the initial (`dc1fa41`) and revised (`36319a5`) versions of PR #4. This model transition occurred during subsequent manuscript and supplement review and does not add a fourth methodological reviewer. Gemini in Antigravity carried out the implementation, `v2.0` engineering, manuscript revisions (revisions 4 and 5, dated 14 December 2026, and subsequent PR #4 updates on 15–16 December 2026), Figure 1 regeneration, and Word/PDF preparation, while Grok, Claude, and Codex conducted peer review, verification, and initial manuscript drafting (no per-request execution log spans every review commit). Table 2 summarises each system’s labels, UTC dates of use, access to earlier results, and role; the full vendor announcement chronology, tier availability evidence, and reconciled reference verification log are archived in the linked [AI model chronology supplement](https://github.com/Seymo98/dead-celebrity/blob/081b213ead834614e185aff59bb5ccde53e441cb/manuscript/r5/AI_MODEL_CHRONOLOGY.md). [4–6, 11–16]

**Table 2. Roles, access to prior results, and dated use of contributing AI systems**

| System & reported/session label | Vendor launch (tier) | Study UTC dates & access | Role in study lifecycle |
| :--- | :--- | :--- | :--- |
| **Google Gemini** *(author label `"Gemini 4 Hydrogen"`)* & **Antigravity** *(IDE)* | 12 Nov 2026 (Pro/Ultra in Antigravity) [12] | Pre-10 Dec design; 10 Dec (`23:31 UTC`), data extraction; 11 Dec, `v1.0` commits; 11–14 Dec, PR #2/`v2.0`; 14–16 Dec, r4–r5 & PR #4; full repo | Initial design & prototype; 10 Dec SPARQL pull, `v1.0` (`bced57c`), `RESPONSE_TO_REFEREES.md`, `V2_ANALYSIS_PLAN.md` (`dc4283c`), `v2.0` (`06ac4cc`), revisions 4–5, revised Figure 1, and Word/PDF build. [3–5, 11] |
| **Grok** *(xAI / SpaceXSI; author label `"Grok 4.7"`)* | 21 Sep 2026 (Cursor, Grok Build, API; consumer chat unverified) [13] | 11 Dec 2026; open `v1` repo (`4f12840`) | Referee #2 audit (`v1`), alternative age/baseline checks, penalised Poisson smoother, pandemic rationale discussion, and follow-up clarification (`peer review/referee-2-clarification.md`). [5] |
| **Claude** *(Anthropic; author label `"Claude Fable 5.2"`)* | 9 Nov 2026 (all users, Pro/Team, Code) [14] | 11 Dec 2026 (received CSV and brief, blinded to `v1` findings → unblinded) & 14 Dec 2026 | Blind CSV reanalysis (`0–99`, 15-yr log-linear: 298 vs. 310.7; ex-2020–21: 297.7), post-unblinding contribution to WHO July rule (with Codex in 11 Dec addendum), and two manuscript reviews. [4–6] |
| **OpenAI Codex** *(session label `"6.2 Astra"` recorded 14 Dec; `GPT-6.3 Astra` reported 15 Dec)* | 17 Nov 2026 (`6.2 Astra` in Codex) [15]; 11 Dec 2026 (`GPT-6.3 Astra` in ChatGPT & Codex) [16] | 11–14 Dec (`6.2 Astra`); 15 Dec (`GPT-6.3 Astra`); open `v1`, `v2` & PR #4 repos | **`6.2 Astra`:** Earlier methodological reviews, statistical verification (11 Dec addendum; PR #2/#3 `f8e65f2`, 13 Dec `09:19`), initial manuscript, Figure 3, verification scripts, reviews r1–r4. **`GPT-6.3 Astra`:** Two successive PR #4 manuscript and supplement reviews on 15 Dec (`dc1fa41`, `36319a5`). [4, 5, 11] |

All independent and revised analyses share the same underlying frozen 10 December 2026 Wikidata death records. The human author retains full responsibility for scientific interpretation, declarations, and the submitted manuscript. [3]

### Author declarations

- **Funding.** This research received no specific grant from any funding agency in the public, commercial, or not-for-profit sectors.
- **Competing interests.** The author declares no competing financial or non-financial interests.
- **Ethics.** This study analysed publicly available biographical metadata from Wikimedia/Wikidata (`wikibase:sitelinks >= 25`) and reports aggregate cohort mortality statistics alongside two historical death dates cited for calendar-window illustration (George Michael and Carrie Fisher); no private health records or human-subjects interventions were involved, and institutional ethics review was not required.

### Data and code availability

The frozen input CSV, analysis code, pinned package versions (`requirements.txt`), offline fetcher test suite, and machine-readable outputs are archived publicly at GitHub tag `v2.0` (`06ac4cc07e9600cd3abb1803c0d156e2f3a89b0e`), with the original v1 baseline preserved separately at tag `v1.0` (`bced57c14a1b4ec25ee506200e9627e70d68abb0`). [3] From a clean `v2.0` checkout with dependencies installed, running `python fetch_wikidata.py --audit-conflicts --backfill-qids` followed by `python analyze_mortality.py` reproduces all primary tables, simulations, and v2 charts. The supporting materials (figures, `build_manuscript.py`, `ref_manuscript_template.docx`, `make_manuscript_fig1.py`, `AI_MODEL_CHRONOLOGY.md`, and verification scripts `check_revision_figures.py`, `check_full_year_2016.py`, and `check_common_rate.py`) are archived at [manuscript/r5 supporting materials](https://github.com/Seymo98/dead-celebrity/tree/081b213ead834614e185aff59bb5ccde53e441cb/manuscript/r5), while the complete manuscript and supplement package (including the final `Manuscript.md`, `Manuscript.docx`, `Manuscript.pdf`, and assets) is hosted in [Draft PR #4](https://github.com/Seymo98/dead-celebrity/pull/4). The canonical input (`data/wikidata_combined_sl25.csv`) carries the following SHA-256 digest.

`59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff`

## References

1. Vrandečić D, Krötzsch M. Wikidata. *Communications of the ACM*. 2014; 57(10):78–85. [doi:10.1145/2629489](https://doi.org/10.1145/2629489) · [Wikidata Help:Sitelinks](https://www.wikidata.org/wiki/Help:Sitelinks)

2. Laouenan M, Bhargava P, Eyméoud J-B, Gergaud O, Plique G, Wasmer E. A cross-verified database of notable people, 3500BC–2018AD. *Scientific Data*. 2022; 9(1):290. [doi:10.1038/s41597-022-01369-4](https://doi.org/10.1038/s41597-022-01369-4)

3. Seymour D (Seymo98). Did 2026 Witness Excess Celebrity Mortality? GitHub study, data and analysis code. 2026. Releases v1.0 and v2.0. [Tagged report](https://github.com/Seymo98/dead-celebrity/blob/v2.0/report.md) · [Frozen cohort](https://github.com/Seymo98/dead-celebrity/blob/v2.0/data/wikidata_combined_sl25.csv) · [Code and reproduction instructions](https://github.com/Seymo98/dead-celebrity/tree/v2.0)

4. Seymour D (Seymo98). v2 Analysis Plan: 2026 Wikidata Celebrity Mortality Study. Retrospective specification dated 11 December 2026, commit dc4283c. [Dated protocol](https://github.com/Seymo98/dead-celebrity/blob/dc4283c87c4250764d8d65c15485b34e221f8853/V2_ANALYSIS_PLAN.md) · [Maintainer approval](https://github.com/Seymo98/dead-celebrity/pull/2#issuecomment-7627961164)

5. Seymour D (Seymo98). Formal response to the original repository reviews and records of the unblinded protocol discussion. 2026. [Response to referees](https://github.com/Seymo98/dead-celebrity/blob/v2.0/RESPONSE_TO_REFEREES.md) · [Protocol discussion and additional reviews](https://github.com/Seymo98/dead-celebrity/issues/1)

6. Seymo98 review archive. Claude’s blind analysis and the comparison of independently obtained estimates. 2026. [Blind report and methods](https://github.com/Seymo98/dead-celebrity/blob/v2.0/peer%20review/claude-blind/REPORT.md) · [Comparative account](https://github.com/Seymo98/dead-celebrity/blob/v2.0/peer%20review/claude-review-comparison.md)

7. World Health Organization. Statement on the fifteenth meeting of the IHR (2005) Emergency Committee on the COVID-19 pandemic. 5 May 2023. [WHO statement](https://www.who.int/news/item/05-05-2023-statement-on-the-fifteenth-meeting-of-the-international-health-regulations-(2005)-emergency-committee-regarding-the-coronavirus-disease-(covid-19)-pandemic)

8. Breslow NE, Day NE. Statistical methods in cancer research. Volume II—The design and analysis of cohort studies. *IARC Scientific Publications*. 1987; (82):1–406. [PubMed 3329634](https://pubmed.ncbi.nlm.nih.gov/3329634/)

9. Holm S. A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*. 1979; 6:65–70. [JSTOR 4615733](https://www.jstor.org/stable/4615733)

10. Benjamini Y, Hochberg Y. Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing. *Journal of the Royal Statistical Society Series B: Statistical Methodology*. 1995; 57(1):289–300. [doi:10.1111/j.2517-6161.1995.tb02031.x](https://doi.org/10.1111/j.2517-6161.1995.tb02031.x)

11. Seymour D (Seymo98). Review and verification of the v2 implementation. Pull request 3, December 2026. [Implementation review](https://github.com/Seymo98/dead-celebrity/pull/3) · [Final verification](https://github.com/Seymo98/dead-celebrity/pull/3#issuecomment-7669634133)

12. Google. Introducing Gemini 4 Hydrogen for Agentic Workflows. Google Blog. 12 November 2026. [Google Blog announcement](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-hydrogen/)

13. SpaceX Super Intelligence (xAI). Introducing Grok 4.7. News. 21 September 2026. [SpaceXSI / xAI announcement](https://x.ai/news/grok-4-7)

14. Anthropic. Introducing Claude Fable 5.2 and Claude Mythos 5.2. Anthropic News. 9 November 2026 (footnote amended 11 November 2026). [Anthropic announcement](https://www.anthropic.com/claude-fable-and-mythos-5-2)

15. OpenAI. Introducing GPT-6.2 Astra and Sol. OpenAI Index. 17 November 2026. [OpenAI 6.2 announcement](https://openai.com/index/introducing-gpt-6-2-astra-sol/)

16. OpenAI. Introducing GPT-6.3 Astra. OpenAI Index. 11 December 2026 (dated via OpenAI News listing; verified 14 December 2026). [OpenAI 6.3 announcement](https://openai.com/index/introducing-gpt-6-3-astra/)

## Supplementary material

**Table S1. Sensitivity of the 2026 death count to reference period, cohort definition, data hygiene, and cutoff**

| Analysis | Observed | Expected | O/E | p |
| :--- | ---: | ---: | ---: | ---: |
| **Reference period** |  |  |  |  |
| WHO July rule (primary) | 298 | 301.3 | 0.989 | 0.863 |
| Ten consecutive prior years | 298 | 310.1 | 0.961 | 0.651 |
| Ten prior years omitting 2020 and 2021 | 298 | 298.4 | 0.999 | 0.982 |
| Fifteen prior years, log-linear trend | 298 | 310.0 | 0.961 | 0.644 |
| **Long-run calendar trends using v2 exposure** |  |  |  |  |
| Penalised Poisson model, 1980–2025 | 298 | 296.1 | 1.006 | 0.937 |
| Quadratic negative binomial, 1980–2025 | 298 | 334.0 | 0.892 | 0.181 |
| Quadratic negative binomial, 1970–2025 | 298 | 326.5 | 0.913 | 0.250 |
| Linear negative binomial, 1980–2025 | 298 | 275.2 | 1.083 | 0.483 |
| Linear negative binomial, 1970–2025 | 298 | 258.5 | 1.153 | 0.244 |
| **Age range and common support** |  |  |  |  |
| Include ages 100 and above | 304 | 306.8 | 0.991 | 0.885 |
| Restrict to ages 18–89 (common support from 1970) | 217 | 222.4 | 0.976 | 0.741 |
| Restrict to ages 18–90 (common support from 1971) | 224 | 231.0 | 0.970 | 0.674 |
| **Minimum sitelink count** |  |  |  |  |
| At least 50 sitelinks | 66 | 64.7 | 1.021 | 0.879 |
| At least 75 sitelinks | 14 | 21.9 | 0.638 | 0.142 |
| At least 100 sitelinks | 7 | 8.6 | 0.816 | 0.714 |
| **Data hygiene and exposure rules** |  |  |  |  |
| Exclude 1-January birth or death dates | 293 | 296.4 | 0.988 | 0.855 |
| Strict 344-day window (drop 10 Dec in leap years) | 298 | 301.3 | 0.989 | 0.860 |
| 73-QID conflicts: latest candidate birth date | 298 | 301.3 | 0.989 | 0.862 |
| 73-QID conflicts: exclude all 73 records | 298 | 300.8 | 0.991 | 0.882 |
| 1 January projected-exposure point estimate | 298 | 301.6 | 0.988 | — |
| **Last day of follow-up** |  |  |  |  |
| 31 October | 268 | 268.0 | 1.000 | 0.999 |
| 10 November | 279 | 276.2 | 1.010 | 0.878 |
| 30 November | 288 | 292.3 | 0.985 | 0.818 |

*Table note.* All rows count deaths. The primary outcome covers ages 18–99 from 1 January through 10 December among people with at least 25 sitelinks. Each row changes the element named; earlier cutoffs are applied identically to every comparison year. Two-sided *p*-values are nominal; the 1 January projected-exposure row gives a point estimate without prediction intervals (+0.11% above realized exposure). Table S1 includes nine overall 2026 forecasts among its 23 numerical rows; across all 22 released overall 2026 forecasts (17 evaluated in one-year holdouts plus five 2026-only specifications in the [released annual forecast CSV](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/v2_annual_forecasts_2000_2026.csv)), expectations span 258.5–334.0 and every 95% prediction interval contains 298. The four recent reference periods also have weighted and age-stratified estimates in the released precision matrix. [Forecasts](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/v2_annual_forecasts_2000_2026.csv) · [Strata and age limits](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/v2_2026_primary_and_strata.csv) · [Earlier cutoffs](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/v2_2026_fame_and_lag_checks.csv) · [Precision matrix](https://github.com/Seymo98/dead-celebrity/blob/v2.0/outputs/v2_precision_matrix_4x4.csv)
