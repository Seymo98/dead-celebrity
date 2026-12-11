# Is 2026 an anomalous year for celebrity deaths?

Analysis of `wikidata_combined_sl25.csv` (Wikidata humans born 1880-2009 with 25 or more Wikipedia sitelinks, snapshot of 10 December 2026). Every number in this report is written by `celebrity_mortality_2026.py`.

## Verdict

**2026 is not anomalous.** Between 1 January and 10 December 2026 the cohort recorded **298 deaths** at ages 0-99 against **311 expected** from the age structure of the at-risk pool and the trend of the 15 preceding years (95% prediction interval 256-365). The standardised mortality ratio (SMR) is **0.96** (95% CI 0.80-1.15; two-sided p = 0.625; one-sided p for an excess = 0.687).

- **Fame-weighted** (each death weighted by sitelinks): SMR 0.98 (0.85-1.13), p = 0.733.
- **Premature deaths (under 75)**: 81 observed vs 78.7 expected, SMR 1.03 (0.78-1.35), p = 0.822.
- **Older deaths (75-99)**: 217 observed vs 233.0 expected, SMR 0.93 (0.76-1.14), p = 0.461.
- **Robustness**: across 18 specifications (baselines, trend shapes, calendar windows, exclusions) the all-age SMR stays between 0.91 and 1.01 (smallest p = 0.368); raising the fame threshold to 30-100 sitelinks gives SMRs of 0.64-1.22 (smallest p = 0.165). No age stratum or fame tier has p below 0.31 before any multiplicity correction.
- **What the data can and cannot exclude**: with only about 300 deaths a year, chance variation is large. The upper confidence limit rules out an excess above 15%; an excess would need to reach about +25% to be detected with 80% power. A modest shift of a few per cent in either direction cannot be distinguished from chance.
- **Demography explains the high raw count**: 298 deaths is the 4th-highest 1 January-10 December count of the 57 years since 1970, but only because the pool has aged. At constant 2010-2019 age-specific rates the pool of 2026 would produce 299 deaths, against 156 for the pool of 2000.

## 1. Data audit

| Check | Value | Handling |
|---|---|---|
| Rows / columns in file | 41297 / 10 |  |
| Duplicate ids | 0 |  |
| Birth dates not in ISO form | 0 |  |
| Rows with a death date | 13325 |  |
| Death date is a Wikidata 'unknown value' node (dead, date unknown) | 6 | excluded |
| Date strings disagreeing with year/month/day columns (birth / death) | 0 / 0 |  |
| Birth year outside 1880-2009 | 0 |  |
| Sitelinks below 25 | 0 |  |
| Deaths or births dated after the snapshot (2026-12-10) | 0 |  |
| Death before birth | 1 | excluded |
| Analysis cohort (persons) | 41290 |  |
|   of whom with a dated death | 13318 |  |
| Birth dates on 1 January (year-precision fallback) | 444 observed vs 113 expected | kept (age error < 1 y) |
| Death dates on 1 January, all years | 60 observed vs 36 expected | kept; sensitivity run excludes |
| Death dates on 1 January 2026 | 0 |  |
| Deaths on the 1st of any month, 1970+ (month-precision fallback) | 404 vs 353 mean for days 2-28 | kept |
| Deaths at age 100+ / 110+ | 198 / 26 | ages 100+ excluded |
| No death date but aged 100+ / 110+ at snapshot | 22 / 3 | ages 100+ excluded |
| Deaths before age 15 | 14 |  |
| Share with no death date, born 1880s / 1900s / 1920s / 1930s | 0.0% / 0.1% / 2.6% / 27.2% |  |

The file has no date-precision column, so year-only and month-only dates can be seen only as heaping on 1 January and on the 1st of a month. The heaping is small for deaths and absent in 2026. Six people are recorded as dead with an unknown date; leaving them in as living would add implausible person-time at ages 111-121, so they are removed. People with no death date at implausible ages (three would be 110 or older) show that a few deaths are missing from Wikidata; capping the analysis at age 99 removes them.

**Reporting lag.** Deaths in the last days before the snapshot, relative to deaths from 1 January to 31 October of the same year, compared with 2010-2025:

| Window | Deaths 2026 | Expected from prior years' ratio | z | Prior years (of 16) with a lower ratio |
|---|---|---|---|---|
| 1-10 Dec (last 10 days) | 10 | 9.0 | +0.33 | 12 |
| 21 Nov-10 Dec (last 20 days) | 15 | 18.6 | -0.81 | 4 |
| 11 Nov-10 Dec (last 30 days) | 19 | 26.0 | -1.22 | 0 |
| 1 Nov-10 Dec (last 40 days) | 30 | 33.6 | -0.46 | 6 |

The last 10 days are complete-looking (10 deaths vs 9.0). The last 30 days are on the low side (19 vs 26.0, z = -1.22), which is compatible with chance or with a lag of roughly 7 deaths. Adding that many deaths would move the SMR from 0.96 to 0.98; cutting every year at 10 November or 31 October instead gives the SMRs in section 6.

## 2. Method and why

1. **Open cohort with exact person-days.** Each person is at risk from birth to the day of death, or to 10 December 2026. Person-days are split at each birthday, so exposure and deaths are tabulated by calendar year and single year of age, then grouped into 13 age bands (0-29, 30-39, 40-49, then 5-year bands to 95-99).
2. **Like-for-like calendar window.** 2026 covers 344 of 365 days. Instead of scaling 2026 up, every year is cut at 10 December: deaths and person-days outside 1 January-10 December are dropped in all years. This removes any assumption about seasonality. (In this file 5.7% of 2010-2025 deaths fall on 11-31 December against 5.7% of days, so pro-rata scaling happens to agree; see section 6.)
3. **Ages 0-99 only.** The 1880 birth floor left-truncates old ages in early years (in 1970 nobody older than 90 can be in the file). Ages 0-99 are fully observed from 1980, the first year used by the main models (the wartime control uses ages 15-44, fully observed from 1925). Ages 100+ are dropped because many centenarians are in Wikidata for their age, and because missing death dates accumulate there.
4. **Indirect age standardisation by regression.** Expected deaths for a target year come from a Poisson model fitted to the 15 preceding years only: log(deaths) = log(person-years) + age-band effect + linear calendar trend. The age-band effects absorb cohort ageing and pool growth; the trend absorbs slow drift in age-specific rates, which in this file is partly an artefact of selecting people on today's sitelink count. Applying the fitted rates to the target year's person-years gives the expected count; observed divided by expected is the SMR.
5. **Why 15 years and a log-linear trend.** Age-specific rates fell until about 2005 and have been flat or slowly rising since, so a single long trend is misspecified and a short flat mean lags behind drift. Candidate specifications were scored on one-step-ahead forecasts for 2000-2025 (2020-2021 excluded from scoring, 2026 never used):

| Baseline years | Trend | Bias % | RMSE of log(O/E) | SD of z | 95% PI coverage | PI half-width % |
|---|---|---|---|---|---|---|
| 5 | flat | -0.9 | 0.085 | 0.95 | 100% | 26 |
| 10 | flat | -2.1 | 0.097 | 1.04 | 96% | 21 |
| 15 | flat | -4.0 | 0.116 | 1.08 | 96% | 21 |
| 10 | loglinear | +0.4 | 0.102 | 1.15 | 100% | 22 |
| 15 | loglinear | +1.2 | 0.098 | 1.17 | 96% | 19 |
| 20 | loglinear | +2.8 | 0.102 | 1.21 | 88% | 19 |
| 15 | quadratic | +0.2 | 0.110 | 1.09 | 96% | 22 |

The 15-year log-linear model has the smallest error among the trend models, a small bias and the narrowest interval that still covers 96% of past years, with 13 degrees of freedom to estimate dispersion. The flat means forecast about as well, but the 10- and 15-year ones are biased low when rates drift and the 5-year one leaves only 4 degrees of freedom. All are reported in section 6.
6. **Overdispersion and prediction intervals.** Yearly totals vary somewhat more than Poisson (year-level dispersion up to about 1.8). A year-level Pearson dispersion, floored at 1, inflates both the sampling variance of the target count and the covariance of the fitted coefficients. The predictive standard deviation therefore combines count noise, overdispersion and the uncertainty of the extrapolated trend; z = (observed - expected) / SD is referred to a t distribution with 13 degrees of freedom. A negative-binomial simulation of the same predictive distribution gives matching p-values for counts (column `p_two_nb_sim`).
7. **Fame weighting.** Each death and each person-day is weighted by the person's sitelink count, and the same model is fitted to the weighted series. Its dispersion (about 40) reflects the spread of sitelinks. Unweighted fits within fame tiers and above higher thresholds are given as checks.
8. **Age strata.** 'Premature' is death before 75, the usual public-health cut-off; under 75 and 75-99 are each fitted separately with their own trend, as are five finer strata.
9. **Multiplicity.** The 2026 question has four pre-specified tests (all, fame-weighted, under 75, 75-99), adjusted by Holm. All 16 rows of the 2026 table are also adjusted by Benjamini-Hochberg. When all 32 years 1995-2026 are scanned, p-values are adjusted by Bonferroni and Benjamini-Hochberg within each series.
10. **Calibration.** The same one-step-ahead procedure applied to every year 1995-2025 (excluding 2020-2021) gives z-scores with mean +0.04 and SD 1.17; 93% of years fall inside their 95% prediction interval. The intervals are therefore slightly too narrow, which makes a null result for 2026 conservative.

## 3. The at-risk pool

| Year | Alive 1 Jan (age <100) | Median age | Aged 75+ | Person-years in window | of which age 75-99 | Deaths 1 Jan-10 Dec | under 75 | 75-99 | Expected at 2010-19 rates | SMR vs 2010-19 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1970 | 21052 | 25 | 541 | 19993 | 515 | 120 | 71 | 49 | 58 | 2.08 |
| 1980 | 25071 | 27 | 800 | 23886 | 772 | 139 | 78 | 61 | 82 | 1.70 |
| 1990 | 30379 | 27 | 1159 | 28850 | 1107 | 149 | 63 | 86 | 113 | 1.32 |
| 2000 | 33658 | 30 | 1663 | 31873 | 1604 | 139 | 47 | 92 | 156 | 0.89 |
| 2010 | 32878 | 37 | 2609 | 30855 | 2468 | 208 | 73 | 135 | 220 | 0.95 |
| 2015 | 31644 | 41 | 2898 | 29676 | 2754 | 242 | 77 | 165 | 250 | 0.97 |
| 2019 | 30506 | 44 | 3212 | 28599 | 3063 | 271 | 71 | 200 | 272 | 1.00 |
| 2020 | 30211 | 45 | 3297 | 28381 | 3126 | 326 | 98 | 228 | 275 | 1.18 |
| 2021 | 29848 | 45 | 3328 | 27956 | 3154 | 314 | 83 | 231 | 276 | 1.14 |
| 2022 | 29503 | 46 | 3402 | 27653 | 3265 | 267 | 81 | 186 | 281 | 0.95 |
| 2023 | 29214 | 47 | 3545 | 27370 | 3364 | 284 | 66 | 218 | 287 | 0.99 |
| 2024 | 28903 | 47 | 3611 | 27164 | 3456 | 283 | 78 | 205 | 293 | 0.97 |
| 2025 | 28586 | 48 | 3700 | 26780 | 3509 | 306 | 86 | 220 | 296 | 1.03 |
| 2026 | 28256 | 49 | 3752 | 26463 | 3546 | 298 | 81 | 217 | 299 | 1.00 |

The pool peaks in 2003 (33841 people) and then shrinks, because the file contains no one born after 2009 while deaths continue. It keeps ageing, though: the number aged 75 or older has more than doubled since 2000, and that alone roughly doubles expected deaths. The last column uses one fixed set of rates (2010-2019) for all years; 1970-1979 are shown for context only because ages 90-99 are incomplete there. The high ratios before 1995 reflect real mortality decline and the selection artefact described in section 8.

## 4. Results for 2026

| Analysis | Observed | Expected | 95% prediction interval | SMR (95% CI) | z | p (two-sided) | p (excess) | Holm p (4 main tests) | BH q (16 rows) | Excess detectable at 80% power |
|---|---|---|---|---|---|---|---|---|---|---|
| All deaths, ages 0-99 (primary) | 298 | 310.7 | 256-365 | 0.96 (0.80-1.15) | -0.50 | 0.625 | 0.687 | 1.000 | 0.922 | +25% |
| Fame-weighted (sitelinks), ages 0-99 | 12236 | 12521.6 | 10750-14293 | 0.98 (0.85-1.13) | -0.35 | 0.733 | 0.633 | 1.000 | 0.922 | +20% |
| Premature: ages under 75 | 81 | 78.7 | 57-100 | 1.03 (0.78-1.35) | +0.23 | 0.822 | 0.411 | 1.000 | 0.922 | +39% |
| Older: ages 75-99 | 217 | 233.0 | 188-278 | 0.93 (0.76-1.14) | -0.76 | 0.461 | 0.770 | 1.000 | 0.922 | +27% |
| Ages under 50 | 18 | 18.9 | 8-30 | 0.95 (0.54-1.69) | -0.19 | 0.856 | 0.572 |  | 0.922 | +79% |
| Ages 50-64 | 24 | 28.1 | 15-41 | 0.86 (0.52-1.41) | -0.66 | 0.518 | 0.741 |  | 0.922 | +66% |
| Ages 65-74 | 39 | 32.1 | 13-51 | 1.22 (0.70-2.12) | +0.78 | 0.451 | 0.225 |  | 0.922 | +84% |
| Ages 75-84 | 81 | 95.9 | 56-136 | 0.84 (0.54-1.31) | -0.81 | 0.432 | 0.784 |  | 0.922 | +58% |
| Ages 85-99 | 136 | 137.3 | 108-166 | 0.99 (0.80-1.23) | -0.09 | 0.927 | 0.537 |  | 0.927 | +30% |
| Ages under 65 | 42 | 46.9 | 30-64 | 0.90 (0.61-1.31) | -0.62 | 0.543 | 0.728 |  | 0.922 | +51% |
| Fame-weighted, ages under 75 | 3086 | 3003.5 | 1983-4024 | 1.03 (0.73-1.44) | +0.17 | 0.864 | 0.432 |  | 0.922 | +48% |
| Fame-weighted, ages 75-99 | 9150 | 9560.3 | 8150-10971 | 0.96 (0.82-1.11) | -0.63 | 0.541 | 0.730 |  | 0.922 | +21% |
| Sitelinks 25-34 | 145 | 168.8 | 120-218 | 0.86 (0.63-1.17) | -1.05 | 0.314 | 0.843 |  | 0.922 | +41% |
| Sitelinks 35-49 | 87 | 80.6 | 58-103 | 1.08 (0.82-1.42) | +0.62 | 0.546 | 0.273 |  | 0.922 | +39% |
| Sitelinks 50-99 | 59 | 56.1 | 38-75 | 1.05 (0.76-1.45) | +0.34 | 0.739 | 0.370 |  | 0.922 | +46% |
| Sitelinks 100+ | 7 | 5.7 | 0-13 | 1.22 (0.39-3.83) | +0.38 | 0.708 | 0.354 |  | 0.922 | +173% |

For the fame-weighted rows 'observed' and 'expected' are sums of sitelinks. Fame tiers use the sitelink count at the snapshot.

![Observed and expected deaths by year](fig1_observed_vs_expected.png)

Figure 1. Deaths between 1 January and 10 December of each year (grey points), the expectation forecast from the 15 preceding years (blue line) and its 95% prediction interval (band), 1995-2026; 2026 in orange. a, all deaths at ages 0-99. b, the same deaths weighted by sitelinks. c, ages under 75. d, ages 75-99. Unit of observation: one person; cohort of 41290 people; each year's expectation uses earlier years only.

![2026 standardised mortality ratios](fig2_smr_2026_forest.png)

Figure 2. Observed divided by expected deaths in 2026 with 95% confidence intervals, for the four main tests (a), finer age strata (b) and fame tiers (c). The dashed line marks observed equal to expected. Each row is fitted separately; counts are in the table above.

## 5. Year scan and positive controls

All-age series, one-step-ahead test for each year 1995-2026 (years with nominal p < 0.10, plus 2020, 2021, 2025 and 2026):

| Year | Baseline | Observed | Expected | SMR (95% CI) | z | p | Bonferroni p | BH q |
|---|---|---|---|---|---|---|---|---|
| 1999 | 1984-1998 | 125 | 156.3 | 0.80 (0.64-0.99) | -2.17 | 0.049 | 1.000 | 0.477 |
| 2006 | 1991-2005 | 197 | 164.9 | 1.19 (0.99-1.44) | +2.12 | 0.054 | 1.000 | 0.477 |
| 2011 | 1996-2010 | 231 | 196.4 | 1.18 (0.99-1.40) | +2.04 | 0.062 | 1.000 | 0.477 |
| 2017 | 2002-2016 | 295 | 257.2 | 1.15 (0.98-1.34) | +1.94 | 0.075 | 1.000 | 0.477 |
| 2020 | 2005-2019 | 326 | 285.7 | 1.14 (0.96-1.35) | +1.72 | 0.108 | 1.000 | 0.496 |
| 2021 | 2006-2020 | 314 | 302.9 | 1.04 (0.86-1.24) | +0.43 | 0.674 | 1.000 | 0.952 |
| 2022 | 2007-2021 | 267 | 322.3 | 0.83 (0.70-0.98) | -2.35 | 0.035 | 1.000 | 0.477 |
| 2025 | 2010-2024 | 306 | 308.5 | 0.99 (0.83-1.19) | -0.10 | 0.923 | 1.000 | 0.952 |
| 2026 | 2011-2025 | 298 | 310.7 | 0.96 (0.80-1.15) | -0.50 | 0.625 | 1.000 | 0.952 |

No year survives multiplicity control (smallest BH q = 0.48). 2026 ranks 11 of 32 by z-score (1 = lowest).

**COVID-19 (expected from pre-pandemic baselines):**

| Series | Year(s) | Observed | Expected (2005-19 trend) | SMR | p | Expected (2010-19 mean rates) | SMR  | p  |
|---|---|---|---|---|---|---|---|---|
| All ages 0-99 | 2020 | 326 | 286 | 1.14 | 0.108 | 275 | 1.18 | 0.018 |
| All ages 0-99 | 2021 | 314 | 288 | 1.09 | 0.307 | 276 | 1.14 | 0.056 |
| All ages 0-99 | 2020-2021 | 640 | 574 | 1.11 | 0.106 | 551 | 1.16 | 0.008 |
| Ages 65-99 (a-priori COVID-vulnerable band) | 2020 | 285 | 237 | 1.20 | 0.034 | 233 | 1.23 | 0.010 |
| Ages 65-99 (a-priori COVID-vulnerable band) | 2021 | 267 | 238 | 1.12 | 0.191 | 233 | 1.15 | 0.061 |
| Ages 65-99 (a-priori COVID-vulnerable band) | 2020-2021 | 552 | 475 | 1.16 | 0.036 | 465 | 1.19 | 0.005 |
| Ages 0-64 | 2020 | 41 | 49 | 0.84 | 0.367 | 43 | 0.95 | 0.784 |
| Ages 0-64 | 2021 | 47 | 50 | 0.94 | 0.749 | 43 | 1.09 | 0.570 |
| Ages 0-64 | 2020-2021 | 88 | 98 | 0.90 | 0.447 | 86 | 1.02 | 0.840 |
| Fame-weighted, ages 0-99 | 2020 | 12930 | 11932 | 1.08 | 0.331 | 11513 | 1.12 | 0.093 |
| Fame-weighted, ages 0-99 | 2021 | 12123 | 12118 | 1.00 | 0.997 | 11594 | 1.05 | 0.503 |
| Fame-weighted, ages 0-99 | 2020-2021 | 25053 | 24051 | 1.04 | 0.544 | 23108 | 1.08 | 0.117 |

The pandemic is visible but only partly significant. For all ages 2020 runs 14% above expectation (p = 0.108 against the trend baseline, 0.018 against 2010-2019 mean rates). In the band where COVID-19 mortality concentrated, ages 65-99, 2020 is 20% above expectation (p = 0.034 and 0.010), and 2020-2021 pooled is 16% above (p = 0.036). So the method detects a real shock of about 15-20% when it is aimed at the affected ages, and is borderline for the all-age annual total.

**Second World War (ages 15-44, baseline 1925-1938 mean rates, full calendar years):**

| Year | Observed | Expected | SMR | z | p | Bonferroni p (9 years) |
|---|---|---|---|---|---|---|
| 1939 | 6 | 10.7 | 0.56 | -1.20 | 0.253 | 1.000 |
| 1940 | 12 | 11.0 | 1.09 | +0.26 | 0.801 | 1.000 |
| 1941 | 12 | 11.1 | 1.08 | +0.22 | 0.826 | 1.000 |
| 1942 | 22 | 11.2 | 1.96 | +2.66 | 0.019 | 0.175 |
| 1943 | 26 | 11.4 | 2.28 | +3.58 | 0.003 | 0.030 |
| 1944 | 37 | 11.6 | 3.19 | +6.16 | <0.001 | <0.001 |
| 1945 | 39 | 11.6 | 3.36 | +6.65 | <0.001 | <0.001 |
| 1946 | 13 | 11.8 | 1.10 | +0.28 | 0.780 | 1.000 |
| 1947 | 8 | 12.0 | 0.67 | -0.95 | 0.357 | 1.000 |

A large shock is detected unambiguously: 1943-1945 remain significant after Bonferroni correction.

## 6. Sensitivity of the 2026 result

| Variant | All: expected | All: SMR | p | Under 75: SMR | p  | 75-99: SMR | p   | Fame-weighted: SMR | p    |
|---|---|---|---|---|---|---|---|---|---|
| Primary: 15-year log-linear trend (2011-2025) | 311 | 0.96 | 0.63 | 1.03 | 0.82 | 0.93 | 0.46 | 0.98 | 0.73 |
| 10-year log-linear (2016-2025) | 302 | 0.99 | 0.91 | 1.04 | 0.77 | 0.97 | 0.78 | 1.01 | 0.87 |
| 20-year log-linear (2006-2025) | 319 | 0.93 | 0.45 | 0.95 | 0.73 | 0.93 | 0.40 | 0.95 | 0.49 |
| 15-year quadratic trend | 294 | 1.01 | 0.88 | 1.01 | 0.95 | 1.02 | 0.83 | 1.01 | 0.86 |
| 5-year mean rates, no trend (2021-2025) | 304 | 0.98 | 0.81 | 1.02 | 0.87 | 0.96 | 0.74 | 0.99 | 0.82 |
| 10-year mean rates, no trend (2016-2025) | 310 | 0.96 | 0.66 | 0.98 | 0.87 | 0.96 | 0.63 | 0.96 | 0.54 |
| 15-year log-linear, 2020-2021 dropped from baseline | 298 | 1.00 | 0.99 | 1.06 | 0.63 | 0.98 | 0.77 | 1.00 | 1.00 |
| Pre-pandemic 2005-2019 log-linear, extrapolated 7 years | 327 | 0.91 | 0.37 | 0.85 | 0.39 | 0.94 | 0.57 | 0.90 | 0.34 |
| Pre-pandemic 2015-2019 mean rates | 302 | 0.99 | 0.87 | 0.99 | 0.91 | 0.99 | 0.88 | 0.97 | 0.65 |
| Post-pandemic 2022-2025 mean rates | 295 | 1.01 | 0.89 | 1.04 | 0.78 | 1.00 | 0.99 | 1.00 | 0.91 |
| 15-year log-linear, separate slopes under/over 75 | 312 | 0.96 | 0.62 |  |  |  |  | 0.97 | 0.71 |
| Window 1 Jan-30 Nov in all years (drops last 10 days) | 300 | 0.96 | 0.60 | 1.03 | 0.83 | 0.93 | 0.44 | 0.96 | 0.53 |
| Window 1 Jan-10 Nov in all years (drops last 30 days) | 282 | 0.99 | 0.89 | 1.08 | 0.59 | 0.96 | 0.61 | 1.00 | 0.96 |
| Window 1 Jan-31 Oct in all years (drops last 40 days) | 272 | 0.99 | 0.84 | 1.06 | 0.67 | 0.96 | 0.63 | 1.00 | 0.96 |
| Full-calendar-year baseline rates applied to 344 days of 2026 | 314 | 0.95 | 0.56 | 1.02 | 0.88 | 0.92 | 0.41 | 0.96 | 0.62 |
| Persons with a 1-January birth or death date removed | 307 | 0.95 | 0.59 | 1.02 | 0.90 | 0.93 | 0.45 | 0.97 | 0.68 |
| All ages including 100+ | 322 | 0.94 | 0.51 |  |  |  |  |  |  |
| Ages 0-89 only | 232 | 0.93 | 0.53 |  |  |  |  |  |  |
| Fame threshold raised to >= 30 sitelinks | 204 | 1.03 | 0.73 | 1.19 | 0.30 | 0.98 | 0.79 |  |  |
| Fame threshold raised to >= 35 sitelinks | 142 | 1.08 | 0.44 | 1.27 | 0.30 | 1.01 | 0.90 |  |  |
| Fame threshold raised to >= 40 sitelinks | 104 | 1.08 | 0.50 | 1.20 | 0.43 | 1.04 | 0.77 |  |  |
| Fame threshold raised to >= 50 sitelinks | 62 | 1.07 | 0.63 | 0.99 | 0.98 | 1.10 | 0.57 |  |  |
| Fame threshold raised to >= 75 sitelinks | 22 | 0.64 | 0.16 |  |  |  |  |  |  |
| Fame threshold raised to >= 100 sitelinks | 6 | 1.22 | 0.71 |  |  |  |  |  |  |
| Fame weight = log2(sitelinks) |  |  |  |  |  |  |  | 0.96 | 0.65 |
| Fame weight = sitelinks above the threshold (sitelinks - 24) |  |  |  |  |  |  |  | 1.00 | 0.98 |

Nothing changes the conclusion. The smallest p-value in the whole table is 0.16. The largest positive departures are for people under 75 above 30-40 sitelinks (SMR about 1.2-1.3, p about 0.3); the largest negative one is for 75+ sitelinks (14 deaths against 22 expected).

## 7. Exploratory: months and days within 2026

| Month | Observed 2026 | Expected | Ratio | p (two-sided) | Holm p (12 periods) |
|---|---|---|---|---|---|
| Jan | 22 | 32.7 | 0.67 | 0.079 | 0.870 |
| Feb | 27 | 27.3 | 0.99 | 1.000 | 1.000 |
| Mar | 42 | 28.2 | 1.49 | 0.026 | 0.311 |
| Apr | 23 | 27.6 | 0.83 | 0.470 | 1.000 |
| May | 21 | 26.4 | 0.80 | 0.373 | 1.000 |
| Jun | 31 | 25.8 | 1.20 | 0.375 | 1.000 |
| Jul | 29 | 30.2 | 0.96 | 0.928 | 1.000 |
| Aug | 28 | 25.2 | 1.11 | 0.637 | 1.000 |
| Sep | 21 | 25.9 | 0.81 | 0.428 | 1.000 |
| Oct | 24 | 26.1 | 0.92 | 0.798 | 1.000 |
| Nov | 20 | 25.6 | 0.78 | 0.342 | 1.000 |
| Dec 1-10 | 10 | 9.8 | 1.02 | 1.000 | 1.000 |

March 2026 has 42 deaths against 28.2 expected (nominal p = 0.026), the highest monthly count in the series from 1980 (next: 41 in 2015-01), but it does not survive correction for 12 periods (Holm p = 0.311) and is offset by low counts in January, May, September and November. For scale, March 2020, the first COVID-19 wave, shows 40 against 26.6 (Holm p = 0.305): single months are too noisy to test.

2026 has 4 days with five or more deaths (2026-02-28 (6 deaths, ages 61, 64, 65, 70, 85, 86); 2026-07-11 (5 deaths, ages 25, 71, 86, 86, 89); 2026-09-02 (5 deaths, ages 61, 70, 77, 92, 99); 2026-10-28 (6 deaths, ages 59, 80, 85, 86, 95, 96)) where a Poisson process would give 0.7 (unadjusted p = 0.005). This statistic was chosen after looking at the data, 2015 shows 3 such days (p = 0.003), and days with four or more deaths are about as frequent in 2026 (7) as in 2020 (6) and 2021 (7). The 28 February cluster coincides with the US-Israeli strikes on Tehran in which Iran's Supreme Leader was killed, according to AFP and AP year-end obituary lists (external information, not in the CSV; the CSV has no names). These four days account for 22 deaths and leave the annual total inside expectation.

## 8. Caveats and biases

- **Selection on today's fame.** People are in the file because they have 25 or more sitelinks in December 2026, not because they were famous when at risk. Person-time before someone became notable is 'immortal' (they could not have died and still be in the file), which depresses apparent death rates, most of all at young ages and in earlier decades. The trailing baseline and trend absorb the smooth part of this, not all of it.
- **Death changes sitelinks.** A death prompts new Wikipedia articles, so some people cross the threshold only after dying, and those who died long ago have had longer to do so. The newest deaths are therefore probably under-counted relative to earlier years. This biases 2026 downwards by an unknown amount. The pattern in the fame tiers (a deficit at 25-34 sitelinks, small surpluses above) is compatible with it. Even the surplus seen above 35 sitelinks (SMR about 1.08) is far from significant.
- **Reporting lag and missing deaths.** The last 30 days look slightly thin (section 1). Some deaths are never recorded in Wikidata: three people with no death date would be 110 or older.
- **Low power.** With roughly 300 deaths a year the design detects only large shocks. It cannot tell a normal year from one that is 5-10% high or low.
- **Date precision is not in the file.** Year-only dates appear as 1 January. They are few for deaths and none are in 2026, and removing all 1-January dates changes nothing.
- **Sitelinks are a proxy.** They measure breadth of Wikipedia coverage, which favours athletes, politicians and people from countries with many language editions, and says nothing about cause of death.
- **One pooled global population.** Country, sex and occupation are not in the file, so shifts in the mix of who is notable are not adjusted for beyond age.
- **Calibration.** Historical z-scores are slightly wider than nominal, so the p-values here are, if anything, too small.

