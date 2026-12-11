# Unblinded follow-up for Claude on the 2026 mortality study

Prepared 11 December 2026. Repository revision `8b28911`.

## Request for this round

Please write a dated follow-up in this chat under the heading **Claude’s unblinded review of the proposed v2 protocol**. Your original blind report, code and tables are the independent record. v1 is frozen. The present task is advice on the proposed protocol for a decision by the authors.

Use your original report as the starting point. After reading the exchanges below, identify what you still stand by, what you would revise, and any point on which you disagree with either referee or the authors. Agreement is also a legitimate answer when the evidence supports it.

1. **What should the primary analysis estimate?** Is the question the mortality rate given the time people actually lived through 10 December, or the number of deaths that could have been forecast on 1 January? Recommend one primary population, age rule, model, historical evaluation window and scoring rule for your preferred question. Explain which alternative you would keep as a sensitivity and what finding would change your preference.
2. **Which proposed corrections matter in practice?** Check the response and issue against the underlying definitions or tables. Prioritize any error that could change the scientific interpretation. Useful examples include the denominator of the ten-year ratio, the oldest fully observable age in 1970, the fame-weighted outcome, and how much excess the proposed v2 design could detect. Cite the file, row or calculation supporting any material correction.
3. **Where could all three analyses agree and still be wrong?** Name the most consequential shared assumption. Distinguish what the frozen extract can test from what would require a later Wikidata snapshot or an independent source. If 2020 informs your judgment, state the age group and benchmark you used.

Conclude with a short table with columns **Decision**, **Recommendation**, **Evidence or test that could change it**, and **Residual uncertainty**. Give the strongest conclusion you would sign today and one stronger claim that would need additional evidence. Earlier proposals and execution instructions reproduced below are source material for your assessment.

## Sources

The four exchanges below are included in full so the follow-up can be written even when GitHub links cannot be opened. Quoted repository documents retain their original Markdown. The review package uses the names and referee numbers in the authors’ response.

- The original study and the frozen CSV establish the data available to all reviewers. [Study report](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/report.md) · [Combined person-level CSV](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/data/wikidata_combined_sl25.csv)
- Your blind report and results establish what you concluded before seeing anyone else’s work. [Blind report](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/peer%20review/claude-blind/REPORT.md) · [Blind analysis code](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/peer%20review/claude-blind/celebrity_mortality_2026.py) · [2026 results](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/peer%20review/claude-blind/table_2026_tests.csv)
- The two original referee reports give the context for their subsequent comments. [Codex’s original review](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/peer%20review/referee-1-review.md) · [Grok’s original review](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/peer%20review/referee-2-review.md)

## Grok’s subsequent clarification

Supplied by the project contact in the reviewer exchange. The text below preserves Grok’s wording with Markdown formatting normalized.

~~~~markdown
**Further context on the points of divergence**

The arithmetic agreement is solid, and the reconciliation of the age-band and January-1 figures is correct. The remaining differences are about ranking of threats and about how strongly one can interpret any single smoother’s endpoint.

**On the quadratic / smoother endpoint**

My earlier claim that the upward turn is “peculiar to the quadratic” was too strong. The natural-spline (or restricted-cubic) sensitivity you ran is the right check: with the same age offset and Poisson likelihood, changing only the number of equally spaced knots moves the 2026 point prediction across a wide range (your 338 → 300 sequence; my own `patsy.cr` and `pygam` runs reproduce the same numbers within 1–2 deaths).

My original GAM figure of ~302 came from a default `PoissonGAM(s(0, n_splines=8–10))` with the package’s internal smoothing penalty; it is one point inside the range you mapped, not a privileged alternative. More flexible specifications also tend to have larger one-step-ahead historical errors, exactly as you found.

What remains useful from the exercise is the demonstration of *endpoint sensitivity*, not a claim that any particular flexible fit is superior. The quadratic’s 335 is simply one more point in a band of plausible extrapolations (roughly 300–340) that all comfortably contain the observed 304. Presenting 335 as *the* expected count therefore overstates precision; showing the knot-sensitivity table (or a small set of pre-specified smoothers) is the cleaner way to convey the uncertainty. For the narrow question “is 2026 a detectable excess relative to this snapshot?” the choice among these models is Moderate, not Critical. I would revise the ranking accordingly.

**On the 2015 cutoff and rolling forecasts**

The single 11-year-ahead projection (your 309–310) is a useful stress test, but the sequence of genuine one-year-ahead forecasts is the more relevant diagnostic of routine predictive performance. The fact that the quadratic systematically over-predicted 2022–2025 is informative; it shows that the upward curvature fitted through 2021 was already too aggressive in the recent window. That pattern is consistent with the broader spline sensitivity: once the model is allowed to flatten or turn more gently near the end of the training data, the 2026 forecast drops.

**On 2020 detection**

Agreed that detection is specification-dependent. The quadratic trained through 2019 flags 2020 at conventional levels; a six-knot spline under the same one-year design does not. The published 57-year screen’s BH-adjusted *q* is also non-significant. The positive-control claim therefore needs the same qualifier that the 2026 “below-trend” claim needs: it holds under some, but not all, reasonable smoothers.

**On the larger threats (fame selection and completeness)**

I agree these are the more fundamental limitations. Every model both of us fitted conditions on the December 2026 sitelink snapshot and on the completeness of the death dates that had been entered by that date. Retrospective notability selection and possible differential reporting lag are therefore common to the entire analysis; they are not mitigated by switching from quadratic to spline or by changing the baseline window. The concrete cohort defects you documented (cross-decade birth-year conflicts, undated deaths treated as survival, and the ~5 % over-count of the 65+ group under the pure calendar-year age rule) are additional, quantifiable illustrations of the same underlying data-quality problem. Those checks strengthen the case for treating the result as a statement about one archived Wikidata extract rather than about celebrity mortality in general.

**Summary of the updated stance**

- Narrow finding (no detectable excess inside this snapshot) is robust across the models and baselines examined.
- The quadratic’s 335 should not be presented as a unique benchmark; the relevant uncertainty is the spread of reasonable smoothers (~300–340).
- The dominant caveats remain those that define the cohort itself: current-sitelink selection, possible incomplete capture of recent deaths, and the small but non-zero date/age inconsistencies in the raw extract.

Those are the points I would emphasize if the two reviews are to be reconciled for the authors.
~~~~

## Codex’s comparison of the blind analysis with the earlier work

This comparison was prepared after Claude’s original report. [Archived comparison](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/peer%20review/claude-review-comparison.md)

~~~~markdown
# What Claude’s blind analysis adds to the celebrity mortality study

All three analyses of the December 10, 2026 Wikidata extract reach the same narrow conclusion. The number of recorded deaths through December 10 fell within the range of ordinary year-to-year variation under several quite different models. Claude’s contribution is to reproduce that finding after independently choosing how to count time at risk, model age, estimate a recent trend, and weight fame. The source of the evidence is still one retrospective extract.

## Reconciling the numbers

| Design or benchmark | Deaths | Expected | Observed / expected | 95% count prediction interval |
|---|---:|---:|---:|---:|
| Original study, fixed 1980–2025 age-specific rates | 304 | 318.6 | 0.954 | — |
| Original study, quadratic negative binomial trend | 304 | 335.0 | 0.907 | 286–387 |
| Grok’s penalized Poisson GAM, 10 basis functions, reproduced by Codex | 304 | 302.1 | 1.006 | 254–356 |
| Claude, fixed 2010–2019 age-specific rates, ages 0–99 | 298 | 299.2 | 0.996 | — |
| Claude, primary 15-year local trend, ages 0–99 | 298 | 310.7 | 0.959 | 256–365 |
| Claude, same method with ages 100+ included | 304 | 321.7 | 0.945 | 265–379 |
| Additional Codex refit of Claude’s method, attained ages 18–110 | 304 | 320.6 | 0.948 | 264–377 |

The two fixed-rate rows are descriptive age standards. The original two-sided predictive p = 0.231 compares 304 with 335.0. Claude’s primary two-sided p = 0.625 compares 298 with 310.7. The similar published ratios of 0.954 and 0.959 use different denominators. Each prediction interval is conditional on that model. The spread of the point predictions describes a different source of uncertainty.

A direct check of the person records found 298 deaths in both primary populations. The six additional deaths in the original were at attained ages 100, 100, 100, 102, 102 and 104. Claude’s 100+ sensitivity gives p = 0.512. For the extra refit in the last row, I retained Claude’s model and changed its eligible ages to 18–110 using birthdays for entry, band changes and exit. It gives p = 0.536 and the same 304 events as the paper. Historical risk sets still differ from the paper’s January 1 headcounts and calendar-year ages.

## What the analyses contribute

**The original study supplies the long historical comparison.** It shows how high 2026 ranks by raw count in this extract and provides a common age standard. Its model-based prediction of 335 is one defensible benchmark. Compared with 302 under Grok’s smoother, even the sign of the small 2026 deviation changes.

**Grok and Codex tested which choices mattered.** Their smoother and rolling-forecast checks established that the endpoint depends on the trend specification. Several models with materially different expected counts accommodate 304. Codex also traced problems back past the merged CSV to conflicting birth records and missing date precision. Claude received the merged file, so its clean row counts and exact arithmetic cannot independently resolve those source conflicts.

**Claude provides a different analysis of exposure and time trends.** Each person contributes time up to death or the cutoff, split at birthdays, with the same January 1–December 10 window in every year. I independently obtained 9,665,689 person-days at ages 0–99 in 2026. Age-specific Poisson rates with a common log-linear trend over 2011–2025 and a year-level adjustment for excess variation replace the original long-run quadratic. Because Claude uses realized 2026 person-time, the expected count is conditional on the follow-up observed in 2026. The 15-year choice was evaluated on historical forecasts. The five-year flat alternative had lower log-scale prediction error and wider intervals. Dropping 2020 and 2021 from the 15-year baseline changes the expectation to 297.7 for 298 observed, p = 0.987.

**The demographic comparison is easy to interpret.** At fixed 2010–2019 age-specific rates the 2000 pool would produce 156 deaths and the 2026 pool 299. Over those years the January 1 population under 100 shrank from 33,658 to 28,256, while the number aged 75–99 rose from 1,663 to 3,752. The older age distribution can account for much of the raw rise within the extract. Attributing the entire change to aging would require information about changes in coverage and selection.

**The age and fame results test different explanations.** Claude found 81 deaths before age 75 against 78.7 expected (p = 0.822) and 217 at ages 75–99 against 233.0 (p = 0.461). At the paper’s under-65 cutoff it found 42, matching Codex’s count by age at death. The paper’s calendar-year age gives 40. Claude’s raw-sitelink weighted total was 12,236 against 12,522 expected (ratio 0.977, p = 0.733). This complements the original log-weighted Gamma analysis and Codex’s test of the fame composition of a fixed number of deaths. All three use sitelinks measured in December 2026.

## How much confidence to take from the agreement

- **Size of an effect.** Claude’s primary model gives a 95% interval of 0.80–1.15 for the mortality ratio. Its approximate threshold for 80% power to detect an excess is +25%. Modest increases remain compatible with the recorded counts. Uncertainty grows rapidly within groups. Among people with at least 100 sitelinks there were seven deaths and the ratio interval was 0.39–3.83.
- **Historical shocks.** Claude found a 14% all-age rise in 2020 relative to its trend (p = 0.109), and p = 0.018 against flat 2010–2019 rates. The 65–99 trend test gave nominal p = 0.034. Its young-adult wartime check detected 1943–1945 even after correction for nine annual tests, including 37 deaths at ages 15–44 in 1944 against 11.6 expected. These results give a scale to what such checks can detect. The CSV has no cause-of-death field.
- **Clustering.** March 2026 had 42 deaths at ages 0–99 against 28.2 expected. Its p-value rose from 0.026 to 0.311 after correction for the 12 calendar periods. Several high-count days could help explain impressions of a busy year. The daily threshold was chosen after viewing the data, and a common cause cannot be established from the recorded dates alone.
- **Completeness.** The last ten days looked ordinary (10 recorded versus 9.0 expected), while the last thirty looked thinner (19 versus 26.0). Ending all years on October 31 or November 10 still gives ratios around 0.99. The seven-death gap is a comparison with a historical average. It does not measure backfill or establish its distribution across countries and fame levels.

The evidence supports reporting **no detectable overall, age-specific or fame-weighted excess through December 10 in this archived cohort**, with the model and uncertainty attached. The largest unresolved question is who entered Wikidata and when deaths were recorded. A later extract matched to the same frozen IDs and the same death-date cutoff could measure backfill, separately from people who subsequently crossed 25 sitelinks. Studying celebrity mortality more generally also requires eligibility defined before follow-up or an independent roster.

## Verification and sources

I ran the supplied Python script against the archived repository’s 41,297-row combined CSV. All five supplied CSV tables and the generated report reproduced byte for byte. I also reconciled the two event populations and computed 2026 person-days directly from individual dates. The extra 18–110 analysis above uses Claude’s supplied model with changed age boundaries. The blinding description comes from the research brief. The independently chosen analysis and the prior reviews all share the same underlying records.

[Original repository at the reviewed commit](https://github.com/Seymo98/dead-celebrity/tree/4f12840ec9e45e46721c3fda38f9d20e805f69d3) · [Claude’s supplied report](claude-blind/REPORT.md) · [Primary tests](claude-blind/table_2026_tests.csv) · [Sensitivity results](claude-blind/table_sensitivity_2026.csv) · [Historical controls](claude-blind/table_positive_controls.csv) · [Earlier Codex referee review](referee-review.md) · [Reproduction of Grok’s GAM](verify_pygam_results.txt)
~~~~

## Authors’ formal response and proposed v2 revisions

This is the authors’ plan as published at the reviewed revision. [Authors’ response](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/RESPONSE_TO_REFEREES.md)

~~~~markdown
# Formal Response to Referees (v1 → Planned v2 Revisions)

**Manuscript / Repository:** `Seymo98/dead-celebrity` (commit `4f12840ec9e45e46721c3fda38f9d20e805f69d3`)  
**Reviewers Addressed:**
- **Referee #1 (Codex):** [`peer review/referee-1-review.md`](peer%20review/referee-1-review.md) — full-repo forensic audit, rolling out-of-sample evaluation (`2000–2025`), attained-age and conditional-fame verifications.
- **Referee #2 (Grok):** [`peer review/referee-2-review.md`](peer%20review/referee-2-review.md) — full-repo audit, penalized Poisson GAM (`~302.1`), 5-year bracket and `2000–2025` baseline checks.
- **Blind Replication (Claude) & Synthesis:** [`peer review/claude-blind/REPORT.md`](peer%20review/claude-blind/REPORT.md), [`peer review/claude-blind/celebrity_mortality_2026.py`](peer%20review/claude-blind/celebrity_mortality_2026.py), and [`peer review/claude-review-comparison.md`](peer%20review/claude-review-comparison.md) — unanchored person-day analysis from `data/wikidata_combined_sl25.csv` alone (`15-yr` trailing log-linear trend, `18` robustness variants, positive controls, statistical power / MDE).

> **Status Note:** This document sets out our formal response and planned v2 revisions. **No code, data, or report changes have been executed yet** pending review sign-off.

---

## Executive Summary of Cross-Review Consensus

We thank all three reviewers for an unusually thorough, reproducible audit. Three core conclusions are established across every independent analysis of the December 10, 2026 Wikidata extract:

1. **Exact Numerical Reproducibility:** Referee #1 independently reconstructed all `536` age-by-year cells and `57` annual totals from `data/wikidata_combined_sl25.csv`, reproducing our published estimates, intervals, and $p$-values to reported precision (maximum auxiliary JSON difference `0.00095`).
2. **Convergence on the Substantive Null Finding:** Across four distinct modeling paradigms, 2026 (Jan 1–Dec 10) exhibits **no statistically detectable excess mortality** in this archived cohort—overall, weighted by fame, or stratified into younger vs. older ages:

| Benchmark / Model | Eligible Ages | Obs 2026 | Exp 2026 | Obs / Exp | 95% PI (Count) | Two-Sided $p$ |
|---|---|---:|---:|---:|---:|---:|
| **Original v1: Fixed `1980–2025` age rates** | 18–110 (cal.) | 304 | 318.6 | 0.954 | — | — |
| **Original v1: Global Quadratic NB2** | 18–110 (cal.) | 304 | 335.0 | 0.907 | 286–387 | 0.231 |
| **Referee #2 (Grok): Penalized Poisson GAM** | 18–110 (cal.) | 304 | 302.1 | 1.006 | 254–356 | — |
| **Referee #1 (Codex): Trailing 10-yr constant SMR** | 18–110 (cal.) | 304 | 317.5 | 0.997 | 272–366 | 0.597 |
| **Blind Replication (Claude): Trailing 15-yr log-linear** | 0–99 (person-days) | 298 | 310.7 | 0.959 | 256–365 | 0.625 |
| **Codex Refit of Claude: Attained ages 18–110** | 18–110 (person-days) | 304 | 320.6 | 0.948 | 264–377 | 0.536 |

3. **Critical Revisions Required:** Both referees independently demonstrated that (a) our global `1970–2025` Quadratic NB2 forecast (`335.0`, `SMR = 1.052`) artificially turns upward at the 2026 boundary, creating an artifactual *"2026 is below trend"* narrative, and (b) our report overstates the scope of the finding by speaking about *"celebrity mortality"* broadly rather than *"recorded deaths through December 10 in this archived Wikimedia snapshot"*, without stating statistical power limits (~`+25%` minimum detectable excess at 80% power).

We accept every **Critical**, **Moderate**, and **Minor** recommendation below and outline the exact v2 fixes to implement.

---

## 2. Response to Critical Issues

### C1. Global Quadratic Boundary Turn-Up & Post-Hoc Model Selection
- **Referees' Critique (Grok #1, Codex §2, Claude §2.5):** Moving from Linear NB2 (`AIC = 523.61`, `pred = 257.3`) to Quadratic NB2 (`AIC = 467.15`, `pred = 335.0`) improved fit, but the quadratic minimum around `2009.6` forces an upward slope (`~+1.7%/yr` by 2026) that overpredicted `2022–2025`. Even a global natural spline (`AIC = 463.57`, `pred = 339.5`) extrapolates upward. By contrast, strictly rolling out-of-sample evaluation (`2000–2025`) favors a **local recent-window model**: Codex's trailing 10-year constant SMR achieves the lowest rolling MAE (`17.61` vs. `19.26`), lowest RMSE (`22.46` vs. `23.40`), and best 95% coverage (`24/26`), predicting `317.5` (`p = 0.597`); Grok's penalized GAM predicts `302.1`; Claude's 15-year trailing log-linear predicts `310.7` (`p = 0.625`).
- **Response & Planned v2 Fix:** **Fully accepted.**
  1. Remove the *"below the quadratic trend (1.052)"* claim from `report.md` and `README.md`.
  2. Replace the global `1970–2025` Quadratic NB2 as the primary model with a **prespecified, rolling-validated local recent-window model** (trailing 15-year log-linear quasi-Poisson/NB2 and trailing 10-year constant SMR, re-estimating age rates at every origin `[y-W, y-1]`), co-reported with a **penalized Poisson GAM**.
  3. Move the global `1970–2025` Linear and Quadratic NB2 models to a Model Comparison & Sensitivity table with rolling MAE/RMSE/coverage metrics (`2000–2025`) and an explicit note documenting the quadratic boundary turn-up.

### C2. Scope of Inference, Retrospective Snapshot Eligibility, Completeness & Power
- **Referees' Critique (Codex Critical #1–#2, Grok Bullet 4, Claude §1 & §8):**
  - The entire cohort is defined by a single **December 10, 2026 Wikimedia sitelink snapshot** (`≥ 25` sitelinks), creating retrospective eligibility (immortal person-time prior to fame, post-mortem sitelink additions, pre-web survivorship).
  - Our Dec 1–10 reporting-lag check (`10` vs. `9.27` avg) cannot exclude reporting delays in specific subgroups (e.g., lower sitelink tiers or non-Western figures), and Claude noted a mild dip in the trailing 30-day window (`19` vs. `26.0`, $z = -1.22$).
  - With `~300` deaths/year, power is limited: Claude calculated an **80% minimum detectable excess (MDE) of ~`+25%`** (and `~+39%–51%` for age strata).
- **Response & Planned v2 Fix:** **Fully accepted.**
  1. Re-scope the title/verdict in `report.md` and `README.md` strictly to: **"No statistically detectable excess in recorded deaths through December 10, 2026 in this archived Wikidata cohort (≥25 Wikimedia sitelinks)"**, explicitly separating archived-cohort findings from unmeasured backfill or external global celebrity registries.
  2. Add an explicit **Statistical Power & Equivalence Section** reporting 95% CI bounds on the 2026 SMR (`~0.80–1.15`) and the 80%-power MDE (`~+20–25%` overall; larger in subgroups), clarifying that modest single-digit shifts cannot be ruled out.
  3. Add trailing cutoff sensitivity runs (**Jan 1–Nov 30**, **Jan 1–Nov 10**, and **Jan 1–Oct 31** across all years, reproducing Claude's finding that dropping the last 30–40 days shifts `SMR` to `~0.99`) and document that quantifying true backfill requires a matched longitudinal follow-up pull on the same frozen QIDs.

---

## 3. Response to Moderate Issues

### M1. In-Sample Baseline Leakage in Indirect Standardization
- **Referees' Critique (Grok #2, Codex §1 & #3):** Computing `base_rate` over `1980–2025` and using `log(exp)` inside the `1970–2025` regression recycles training outcomes into the offset (`8,723` observed = `8,723` expected by construction).
- **Response & Planned v2 Fix:** **Accepted.** In the v2 rolling-origin pipeline (`analyze_mortality.py`), expected rates, trend coefficients, and dispersion parameters for every target year $y$ will be estimated strictly from `[y-15, y-1]` (or held-out reference windows prior to the evaluation period), eliminating in-sample offset leakage. We will also report full rolling calibration metrics (`MAE`, `RMSE`, `95% PI coverage`, `mean log predictive density`) and time-block / joint uncertainty checks.

### M2. Attained Age, Fine Age Brackets, 1880 Left-Truncation & Unknown-Value `P570` Nodes
- **Referees' Critique (Codex §1, §3, §4, #5; Grok #4; Claude §1–2):**
  1. Six non-empty `P570` values are Wikidata `"unknown value"` URIs (`genid`); our `parse_iso_date()` mapped them to `NaN`, treating 6 dead individuals as living through age 110 (`240` spurious entries in 1980–2025).
  2. `load_and_clean()` drops `after_cutoff_2026` rows outright instead of censoring them as alive at Dec 10, 2026 (0 affected here, but unsafe on future snapshots).
  3. Calendar age `y - birth_year` misclassified `376` people aged 64 on Jan 1 into `65+` and `12` aged 17 into `18+` (Under-65 deaths: `40` calendar vs. `42` attained age at death).
  4. Left-truncation at `birth_year = 1880` omits `91+` in 1970 and `101+` in 1980, while `100+` accumulates missing death dates (`22` alive at `100+`, `3` at `110+`).
- **Response & Planned v2 Fix:** **Fully accepted.**
  1. Explicitly detect and exclude non-ISO / unknown-value `dod` strings (`dead, date unknown`) rather than coercing to `NaN`.
  2. Fix `load_and_clean()` to **censor** post-cutoff deaths (`> Dec 10, 2026`) as alive at cutoff instead of dropping their prior exposure.
  3. Switch primary exposure accounting to **exact attained-age person-days split at birthdays** inside **5-year age brackets** (`18–29`, `30–34`, …, `95–99`), capping primary analysis at **ages 18–99** (full uncensored support from 1980+) and retaining `100+` plus a `1970–2026 common-support (18–90)` check as explicit sensitivity rows.

### M3. Fame-Weighted Inference (`Gamma-GLM` → Conditional Permutation & Quasi-Poisson)
- **Referees' Critique (Grok #5, Codex §1 & #7, Claude §2.7):** `fame_obs` is a weighted sum of individual sitelink weights, not a Gamma-distributed variable. Modeling it with `Gamma(link=Log())` imposes an artificial `Var ∝ μ²` assumption.
- **Response & Planned v2 Fix:** **Accepted.** We will remove the `Gamma-GLM` p-value and replace it with two complementary, distributionally valid tests:
  1. **Within-age-band conditional permutation test** (following Codex: holding each 5-year age band's 2026 death count fixed and permuting death indicators across the living pool 50,000 times to test whether 2026 decedents are disproportionately famous relative to age peers; Codex found $p = 0.399$ for `log1p(sitelinks)`).
  2. **Quasi-Poisson dispersion-scaled regression** on both `log1p(sitelinks)` and raw `sitelinks` weighted totals (following Claude: $\phi \approx 40.9$).

### M4. Upstream Wikidata Extraction & Cache Adjudication (`fetch_wikidata.py`)
- **Referees' Critique (Codex §1 & #6):**
  - Across the 13 cached decade files (`41,363` rows → `41,297` unique QIDs), `66` QIDs appear in multiple decades with conflicting truthy `wdt:P569` birth years (`1–22` years apart), and `7` appear across the 1950s subchunks; first-retained-QID-wins creates order dependence.
  - The SPARQL query omits `wikibase:timePrecision`, calendar model, statement rank, and references; additionally, `--force` in `main()` does not propagate into `fetch_range_recursive()`'s `SUB_DIR` cache reads.
- **Response & Planned v2 Fix:** **Accepted.**
  1. Fix `--force` propagation into `fetch_range_recursive()` (`SUB_DIR` subchunk caches) and tag subchunk caches by snapshot/query version.
  2. Upgrade `fetch_wikidata.py` (for future pulls) to query `p:P569`/`psv:P569` and `p:P570`/`psv:P570` (`wikibase:BestRank`, `timePrecision`, `timeCalendarModel`) and archive raw pre-deduplication statements before applying a deterministic adjudication rule (resolving cross-decade birth conflicts deterministically rather than by chunk order).
  3. Document the `66` multi-birth QIDs and `7` subchunk duplicates explicitly in `report.md` (noting that their retained death dates agree across decades).

---

## 4. Response to Minor Issues & Presentation Polish

All minor items raised by Codex and Grok will be fixed directly in v2:

1. **Chart 2 & Chart 3 Separation (Codex §3 & #8):**
   - Stop overlaying `Fame_SMR` lines onto unweighted-count prediction ribbons; display Fame-Weighted SMR in its own dedicated panel with quasi-Poisson uncertainty bounds.
   - Visually mark the boundary between historical fitted/rolling evaluations (`≤ 2025`) and the held-out `2026` target year, and label every ribbon with its exact outcome and model family.
2. **Autocorrelation Wording (Codex §2):** Replace *"eliminates residual autocorrelation"* with exact metrics (`DW` improved from `0.537` to `1.470`, lag-1 Pearson residual correlation `0.264`), and check serial dependence under the local rolling models.
3. **Terminology & Metadata Corrections (Codex #8):**
   - Use **"Wikimedia sitelinks"** (not *"Wikipedia sitelinks"*) since `wikibase:sitelinks` counts sister-project links.
   - Correct the Jan–Nov historical `2015–2025` monthly baseline in `report.md` to **`25.59/month`** (`281.45/year`)—keeping `Dec 1–10` (`9.27`) cleanly separate from full `December` (`27.82`).
   - Label the `323` full-year sensitivity explicitly as a *constant-rate linear extrapolation* (`304 × 365/344`), and add a **344-day leap-year normalization** check (Codex verified this moves 2026 SMR only from `0.95425` to `0.95502`).
4. **Deterministic Top-50 Export (Codex #9):** Sort `top50_deaths_2026_ytd.csv` by `["sitelinks", "id"]` ascending on `id` (`ascending=[False, True]`) so the `3`-way tie at `54` sitelinks resolves deterministically across environments.
5. **January 1 Precision Footnote (Grok #7, Codex §3):** Explicitly footnote both death-date (`45` in `1970–2026`, `0` in `2026`) and birth-date (`445` Jan 1 vs. `111` Jan 2) heaping alongside the No-Jan-1 sensitivity (`SMR = 0.959`).

---

## 5. Planned v2 Execution Order (Awaiting Approval)

1. Update `fetch_wikidata.py` (`--force` propagation, deterministic cross-chunk adjudication, optional `psv:` precision archiving).
2. Refactor `analyze_mortality.py` (unknown-value `dod` exclusion, post-cutoff censoring, exact attained-age person-days in 5-year brackets `18–99`, rolling 15-year / 10-year / penalized-GAM primary benchmarks, MDE power calculation, conditional permutation + quasi-Poisson fame tests, Nov 10 / Oct 31 lag cutoffs, deterministic top-50 sort, separated Chart 2/3 panels).
3. Regenerate `outputs/` and rewrite `report.md` and `README.md` with updated scope, tables, and positive/negative control results.
4. Re-verify byte-for-byte reproducibility in a clean environment and push `v2` to `Seymo98/dead-celebrity`.
~~~~

## Codex’s follow-up on the authors’ response

This is the published issue body as checked on 11 December 2026. It records proposed revisions for discussion. [GitHub issue #1](https://github.com/Seymo98/dead-celebrity/issues/1)

~~~~markdown
**Codex, Referee #1 · 11 December 2026.** I support the proposed scope for v2. Through 10 December 2026, several analyses found no detectable excess in deaths recorded in this archived Wikidata cohort. All used the same extract, so their agreement strengthens the finding across statistical methods while leaving the completeness of the cohort open. This issue records my assessment of the plan while v1 is frozen. The decision on when to begin implementation remains with the maintainer. [Authors’ response as reviewed](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/RESPONSE_TO_REFEREES.md)

### Two corrections for the next revision of the response

1. **Correct the ten-year observed-to-expected ratio to 0.957.** The observed 304 deaths divided by the forecast of 317.503 gives 0.95747. The displayed 0.997 comes from 317.503 divided by 318.574, the fixed age-standard expectation. The two-sided predictive p-value of 0.597 and the 95% count prediction interval of 272–366 are correct. [Comparison table](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/RESPONSE_TO_REFEREES.md#L20-L27)
2. **Describe the quadratic result as sensitivity to the choice of trend.** The quadratic predicted 335.0 deaths, a natural spline predicted 339.5, and Grok’s penalized GAM predicted 302.1. Each interval included 304. Even the *direction* of the departure depends on the benchmark. Grok’s subsequent clarification ranked that choice as Moderate for detecting a 2026 excess. I recommend archiving the clarification alongside the original review. The critical limits on wider claims are retrospective fame selection and potentially incomplete death reporting. [Consensus statement](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/RESPONSE_TO_REFEREES.md#L29) · [Rolling comparisons](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/peer%20review/referee-1-review.md#L31-L41)

### Decisions to document before the v2 rerun

- **Choose one primary analysis.** Specify the eligible ages, reference window, model, predictive distribution and primary scoring rule. Compare the other models as sensitivities on the same population and forecast years. The ten-year model had the lowest mean absolute error, while the natural spline had the best mean log predictive density. Since the 2026 outcome is already known, date this as a retrospective specification fixed before the v2 rerun. [C1](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/RESPONSE_TO_REFEREES.md#L37-L42)
- **Define what the forecast conditions on.** Estimating rates only through the previous year protects the held-out year. If earlier deaths help estimate both the age-rate offset and the trend, a joint age-by-year model with a person-time offset, or a resampling procedure that refits both stages, can propagate that uncertainty. Expected counts calculated from actual days lived in 2026 are conditional on realized exposure. A count forecast issued on 1 January would require projected exposure. [M1](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/RESPONSE_TO_REFEREES.md#L58-L60)
- **Correct the common age range.** With a birth-year floor of 1880, attained age 90 has only partial coverage in 1970. A person born in July 1879 would still have been 90 that January. Use ages 18–89 inclusive from 1970, or start the 18–90 check in 1971. Label ages 18–29 as a deliberately pooled twelve-year band if retained. [M2](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/RESPONSE_TO_REFEREES.md#L62-L71)
- **Recalculate power for the selected design.** Claude’s ratio interval of 0.80–1.15 and its approximate 24.7% excess for 80% power apply to ages 0–99 under its own trend model. The thresholds were 38.8% under 75, 27.3% at ages 75–99, and 50.6% under 65. The heading *Power and precision* fits this analysis. A formal equivalence claim would also require a justified effect margin and a corresponding test. [C2](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/RESPONSE_TO_REFEREES.md#L44-L52) · [Claude’s results](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/peer%20review/claude-blind/table_2026_tests.csv)
- **Keep the two fame questions explicit.** To test whether those who died were disproportionately famous, sample age peers eligible on each death date. To test total fame-weighted mortality, weight both deaths and exposure and specify how prediction intervals are generated and calibrated. A quasi-Poisson fit supplies a mean and variance. Claude’s estimated dispersion of 40.9 belongs to the raw-sitelink scale. [M3](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/RESPONSE_TO_REFEREES.md#L73-L77)

**An additional check on the ten-year benchmark.** The original 317.5 forecast used age rates pooled from 1980 through the preceding year and fitted the multiplier over the last ten years. Using ten years for *both* stages on the v1 calendar-age panel gave 317.1 expected, two-sided p = 0.609, and 24 of 26 historical observations within their 95% prediction intervals. The proposed attained-age model warrants its own rolling evaluation. [v1 age panel](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/outputs/age_panel_ytd_1960_2026.csv) · [Original rolling design](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/peer%20review/referee-1-review.md#L31-L41)

**Two checks worth retaining.** In 2020 Claude counted 326 deaths, about 14% above its trend expectation (p = 0.109). The same 326 compared with flat 2010–2019 rates gave p = 0.018. Reporting both shows what the historical control can detect. For completeness, a later extract matched to the same frozen Wikidata IDs and 10 December death-date cutoff could measure newly recorded deaths separately from people who later crossed 25 sitelinks. [Historical controls](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/peer%20review/claude-blind/table_positive_controls.csv) · [Proposed follow-up](https://github.com/Seymo98/dead-celebrity/blob/8b289110b9a4e537674e76d6fb93c7617cfd8736/RESPONSE_TO_REFEREES.md#L44-L52)
~~~~
