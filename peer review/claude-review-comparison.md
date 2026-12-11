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
