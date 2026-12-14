# Formal Response to Referees (v1 → Planned v2 Revisions)

**Manuscript / Repository:** `Seymo98/dead-celebrity` (commit `4f12840ec9e45e46721c3fda38f9d20e805f69d3`)  
**Reviewers Addressed:**
- **Referee #1 (Codex):** [`peer review/referee-1-review.md`](peer%20review/referee-1-review.md) — full-repo forensic audit, rolling out-of-sample evaluation (`2000–2025`), attained-age and conditional-fame verifications.
- **Referee #2 (Grok):** [`peer review/referee-2-review.md`](peer%20review/referee-2-review.md) — full-repo audit, penalized Poisson GAM (`~302.1`), 5-year bracket and `2000–2025` baseline checks.
- **Blind Replication (Claude) & Synthesis:** [`peer review/claude-blind/REPORT.md`](peer%20review/claude-blind/REPORT.md), [`peer review/claude-blind/celebrity_mortality_2026.py`](peer%20review/claude-blind/celebrity_mortality_2026.py), and [`peer review/claude-review-comparison.md`](peer%20review/claude-review-comparison.md) — unanchored person-day analysis from `data/wikidata_combined_sl25.csv` alone (`15-yr` trailing log-linear trend, `18` robustness variants, positive controls, statistical power / MDE).

> **Status Note (Updated 11 December 2026):** This v1→v2 response record is preserved from the frozen `v1` baseline. Following acceptance of the dated retrospective v2 protocol ([`V2_ANALYSIS_PLAN.md`](https://github.com/Seymo98/dead-celebrity/blob/dc4283c87c4250764d8d65c15485b34e221f8853/V2_ANALYSIS_PLAN.md), commit `dc4283c87c4250764d8d65c15485b34e221f8853`, [`#2`](https://github.com/Seymo98/dead-celebrity/pull/2)), the full v2 pipeline has been implemented and reproduced on the frozen CSV, and the typographical error in row 4 of the table below (`0.997` → `0.957` for `304 / 317.503`) has been corrected. See [`report.md`](report.md) for the complete v2 results.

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
| **Referee #1 (Codex): Trailing 10-yr constant SMR** | 18–110 (cal.) | 304 | 317.5 | 0.957 | 272–366 | 0.597 |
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
