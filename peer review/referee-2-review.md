**Code & Mathematical Audit**

`build_panel()` (lines 87–150 of `analyze_mortality.py`) reconstructs an annual age-stratified person-year panel with YTD (Jan 1–Dec 10) death counts. The alive mask `(birth_year < y) & (death_year.isna() | death_year >= y)` correctly includes decedents of year *y* in the denominator and excludes those already dead before *y*. The subsequent `died_mask` applies the calendar cutoff via month/day, which is consistent across leap and non-leap years (Dec 10 is always the same civil date; the 344/365 vs 345/366 difference is negligible and not implemented via day-of-year).  

Age is the pure calendar approximation `age = y - birth_year`. This is a standard demographic shortcut but systematically misclassifies individuals born late in the year into the next higher bracket for most of the calendar year. With the given bins (`18–34`, `35–44`, …, `95+`) the bias is small in aggregate but non-zero at the 65 and 85 boundaries where mortality rises steeply. The 5-year re-analysis below quantifies the practical effect.  

Duplicate/precision handling is performed upstream in `clean_raw_df()` (`fetch_wikidata.py` lines 170–227). Multiple statements are collapsed by preferring non-1-January death dates; the combined file contains zero residual ID duplicates. January 1 deaths are only 0.46 % of all recorded deaths, so the year-only fallback artifact is minor (the report’s No-Jan-1 sensitivity is consistent with this).  

`fit_nb_and_intervals()` (lines 185–366) fits an NB2 (or Poisson boundary) GLM with log-offset on the 1970–2025 series. The offset itself is the age-specific rate computed from the 1980–2025 subset of the *same* series (`BASELINE_START/END` and the merge in `build_panel`). This is classic indirect standardization, so the baseline-period aggregate SMR is identically 1 by construction (verified: 8723 observed = 8723 expected). It is not independent out-of-sample information for the training years. The 2026 prediction is properly out-of-sample relative to the baseline window, but the trend coefficients are estimated on data that already contributed to the rates.  

The Gamma-log GLM on `fame_obs` (sum of `log1p(sitelinks)` over decedents) is a quasi-likelihood device. The response is a sum of heterogeneous continuous weights, not a Gamma-distributed count; the shape estimate and Monte Carlo *p*-values are therefore approximate. The Monte Carlo prediction intervals correctly incorporate parameter uncertainty via multivariate-normal draws on the coefficients plus the NB2 (or Poisson) sampling distribution, which is appropriate for the 2026 forecast.  

**Model-Selection & Extrapolation Critique**

The move from linear NB2 (AIC 523.6, DW 0.54, 2026 predicted SMR 0.808) to quadratic NB2 (AIC 467.2, DW 1.47, 2026 predicted SMR 1.052) is driven by a large AIC gain and improved residual autocorrelation. The fitted quadratic (`β₂ ≈ +0.052` per decade²) reaches its minimum near 2009–2010 and is already rising by 2020–2026. Consequently the 2026 point (observed SMR 0.954, 304 deaths) lies *below* the extrapolated trend (predicted 335 deaths).  

A Poisson GAM with a natural cubic spline on the same time index and the same offset predicts ≈ 302 deaths for 2026 (AIC comparable to or better than the quadratic). A cubic polynomial extrapolates even higher (≈ 344). An out-of-sample quadratic fit on 1970–2015 predicts 309 deaths for 2026 (ratio 0.98). The upward curvature at the 2026 boundary is therefore an artifact of the global quadratic; a smoother or more recent training window does not produce the same “below-trend” narrative. The 2020 COVID positive control remains detectable under all of these specifications.  

**Data & Epidemiological Biases**

- The `wikibase:sitelinks >= 25` filter is applied to the December 2026 snapshot. Notability is time-invariant by construction. Post-mortem sitelink inflation and differential survival of lasting fame (especially pre-Wikipedia cohorts) select the historical pool. This is a structural feature of any current-notability celebrity mortality study and limits causal interpretation of long-run secular trends.  
- Left-truncation at birth year 1880 removes the oldest ages in the earliest calendar years (by 1970 the maximum attainable age is 90). The 1980–2025 baseline mitigates but does not eliminate the effect on the earliest SMRs.  
- Age brackets are coarse (especially 18–34 and the open 95+). Within-bracket aging of the large 1924–1946 cohorts can still shift composition.  
- The December 1–10 lag check (10 vs 9.3) and the broader monthly comparison are reassuring for the high-notability tail, but they cannot rule out differential lag among the lower end of the ≥25 sitelink distribution or among non-Western subjects who may be slower to appear in Wikidata.  

**Independent Verification**

Re-running the panel construction on `data/wikidata_combined_sl25.csv` with alternative specifications yields:

- 2000–2025 baseline, original bins: 2026 SMR = 1.012 (304 vs 300.5).  
- 5-year age brackets, 1980–2025 baseline: 2026 SMR = 0.940 (304 vs 323.5).  
- 5-year brackets, 2000–2025 baseline: 2026 SMR = 0.999.  
- GAM spline (original bins/baseline): 2026 predicted deaths ≈ 302.  
- Out-of-sample quadratic (train ≤2015): 2026 predicted ≈ 309.  

In every case the 2026 observation remains inside conventional prediction intervals and the stratified under-65 / 65+ contrast does not reverse. The null (no statistical anomaly) is robust to these changes; the precise numerical claim that 2026 lies “slightly below the quadratic trend of 1.052” is not.  

**Actionable Verdict & Ranked Revisions**

**Critical**  
1. Post-hoc quadratic boundary turn-up. The AIC-preferred quadratic forces an upward extrapolation after ~2010 that is not reproduced by a spline/GAM or by a rolling out-of-sample fit. This is the primary mechanism that makes the observed 0.954 appear “below trend.”  
   *Fix*: Report the GAM/spline (or a restricted cubic spline with knots placed only inside the training window) as co-primary or as the preferred smoother; place the quadratic in a sensitivity appendix. Do not treat the 1.052 prediction as the unique benchmark.  

**Moderate**  
2. In-sample baseline leakage. Expected deaths for 1980–2025 are computed from the same years later used to fit the trend.  
   *Fix*: Compute baseline rates on a held-out window (e.g., 1980–2009 or 1990–2019) or use direct age standardization / age-period-cohort models that do not recycle the outcome into the offset.  
3. Current-sitelink selection. The entire cohort is defined by a 2026 notability snapshot.  
   *Fix*: Add a sensitivity that freezes sitelinks at an earlier date (if historical dumps exist) or stratifies by decade of first major notability; explicitly caveat long-run trend interpretation.  
4. Coarse age brackets + calendar-year age.  
   *Fix*: Re-estimate with 5-year brackets (already shown to move the 2026 SMR by ~0.01–0.02) and, if birth month/day are retained, use a mid-year or exact-age person-year exposure.  
5. Gamma-log GLM on summed continuous weights.  
   *Fix*: Treat the fame-weighted analysis as descriptive; if a formal test is required, use a quasi-Poisson or sandwich variance on the weighted sum, or model the individual-level data.  

**Minor**  
6. Leap-year and exact YTD fraction are ignored (acceptable at current precision).  
7. January 1 precision artifact is small but should be footnoted with the exact count (45–61 depending on window).  
8. Prediction-interval Monte Carlo is correctly implemented; the in-sample intervals should be labeled as such so readers do not interpret them as proper residual diagnostics.  

The data and code are reproducible and the central numerical results (304 deaths, age-standardized SMR ≈ 0.95 under the authors’ baseline, 2020 positive control) are correctly computed. The null conclusion survives the alternatives examined here, but it is sensitive to the particular quadratic extrapolation chosen after seeing the AIC numbers. The revisions above would make that sensitivity transparent.